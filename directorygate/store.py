import hashlib
import json
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from .protocol import ScimError, matches, patch, validate


def now():
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Store:
    def __init__(self, directory):
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = directory / "directory.sqlite3"
        with self.db() as db:
            db.executescript("""
              CREATE TABLE IF NOT EXISTS resources(tenant TEXT,kind TEXT,id TEXT,body TEXT,version INTEGER,created TEXT,modified TEXT,PRIMARY KEY(tenant,kind,id));
              CREATE TABLE IF NOT EXISTS policies(tenant TEXT PRIMARY KEY,app_group TEXT,admin_group TEXT);
              CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,tenant TEXT,user_id TEXT,expires REAL,csrf TEXT);
              CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY AUTOINCREMENT,tenant TEXT,at TEXT,actor TEXT,action TEXT,resource_id TEXT,detail TEXT);
              CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'append only'); END;
              CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'append only'); END;
            """)
        self.path.chmod(0o600)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def _resource(self, db, tenant, kind, rid):
        row = db.execute(
            "SELECT * FROM resources WHERE tenant=? AND kind=? AND id=?",
            (tenant, kind, rid),
        ).fetchone()
        if row is None:
            raise ScimError(404, "Resource not found.")
        body = json.loads(row["body"])
        body.update(
            id=rid,
            meta={
                "resourceType": kind[:-1],
                "created": row["created"],
                "lastModified": row["modified"],
                "version": f'W/"{row["version"]}"',
            },
        )
        if kind == "Users":
            body["groups"] = [
                {"value": g["id"], "display": g["displayName"], "type": "direct"}
                for g in self._list(db, tenant, "Groups")
                if rid in [m["value"] for m in g["members"]]
            ]
        return body

    def _list(self, db, tenant, kind):
        return [
            dict(json.loads(r["body"]), id=r["id"])
            for r in db.execute(
                "SELECT id,body FROM resources WHERE tenant=? AND kind=? ORDER BY rowid",
                (tenant, kind),
            )
        ]

    def get(self, tenant, kind, rid):
        with self.db() as db:
            return self._resource(db, tenant, kind, rid)

    def listing(self, tenant, kind, expression=None, start=1, count=100):
        with self.db() as db:
            # Parse even on an empty directory so malformed filters never silently succeed.
            matches({"id": ""}, expression, kind)
            ids = [
                r["id"]
                for r in self._list(db, tenant, kind)
                if matches(r, expression, kind)
            ]
            return len(ids), [
                self._resource(db, tenant, kind, rid)
                for rid in ids[start - 1 : start - 1 + count]
            ]

    def _rights(self, db, tenant, rid):
        try:
            user = self._resource(db, tenant, "Users", rid)
        except ScimError:
            return False, False
        policy = db.execute(
            "SELECT * FROM policies WHERE tenant=?", (tenant,)
        ).fetchone()
        groups = {g["value"] for g in user["groups"]}
        active = bool(user["active"] and policy and policy["app_group"] in groups)
        return active, bool(active and policy["admin_group"] in groups)

    def mutate(
        self, tenant, kind, method, document=None, rid=None, etag=None, actor="scim"
    ):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            old = self._resource(db, tenant, kind, rid) if rid else None
            if etag and (
                old is None or (etag != "*" and etag != old["meta"]["version"])
            ):
                raise ScimError(412, "The resource changed. Refresh before writing.")
            if method == "PATCH":
                body = patch(kind, old, document)
            elif method in {"POST", "PUT"}:
                body = validate(kind, document)
            else:
                body = None
            rid = rid or str(uuid.uuid4())
            if body is not None:
                for resource in self._list(db, tenant, kind):
                    if resource["id"] == rid:
                        continue
                    unique = "userName" if kind == "Users" else "displayName"
                    if resource[unique].casefold() == body[unique].casefold() or (
                        body.get("externalId")
                        and body["externalId"] == resource.get("externalId")
                    ):
                        raise ScimError(
                            409,
                            "Unique attribute already exists in this directory.",
                            "uniqueness",
                        )
                if kind == "Groups":
                    for member in body["members"]:
                        self._resource(db, tenant, "Users", member["value"])
                if old:
                    db.execute(
                        "UPDATE resources SET body=?,version=version+1,modified=? WHERE tenant=? AND kind=? AND id=?",
                        (json.dumps(body), now(), tenant, kind, rid),
                    )
                else:
                    if (
                        db.execute(
                            "SELECT count(*) FROM resources WHERE tenant=?", (tenant,)
                        ).fetchone()[0]
                        >= 2000
                    ):
                        raise ScimError(413, "Demo directory limit reached.")
                    db.execute(
                        "INSERT INTO resources VALUES(?,?,?,?,?,?,?)",
                        (tenant, kind, rid, json.dumps(body), 1, now(), now()),
                    )
            else:
                db.execute(
                    "DELETE FROM resources WHERE tenant=? AND kind=? AND id=?",
                    (tenant, kind, rid),
                )
                if kind == "Users":
                    for group in self._list(db, tenant, "Groups"):
                        if rid in [m["value"] for m in group["members"]]:
                            gid = group.pop("id")
                            group["members"] = [
                                m for m in group["members"] if m["value"] != rid
                            ]
                            db.execute(
                                "UPDATE resources SET body=?,version=version+1,modified=? WHERE tenant=? AND kind='Groups' AND id=?",
                                (json.dumps(group), now(), tenant, gid),
                            )
            revoked = 0
            for session in db.execute(
                "SELECT token,user_id FROM sessions WHERE tenant=?", (tenant,)
            ).fetchall():
                active, _ = self._rights(db, tenant, session["user_id"])
                identity_changed = (
                    kind == "Users"
                    and session["user_id"] == rid
                    and old
                    and body
                    and old.get("externalId") != body.get("externalId")
                )
                if not active or identity_changed:
                    revoked += db.execute(
                        "DELETE FROM sessions WHERE token=?", (session["token"],)
                    ).rowcount
            self._audit(
                db,
                tenant,
                actor,
                f"{method} {kind}",
                rid,
                {
                    "revoked_sessions": revoked,
                    "version": old["meta"]["version"] if old else None,
                },
            )
            return self._resource(db, tenant, kind, rid) if body is not None else None

    def _audit(self, db, tenant, actor, action, rid, detail):
        db.execute(
            "INSERT INTO audit(tenant,at,actor,action,resource_id,detail) VALUES(?,?,?,?,?,?)",
            (tenant, now(), actor, action, rid, json.dumps(detail)),
        )

    def login(self, tenant, subject):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            user = next(
                (
                    u
                    for u in self._list(db, tenant, "Users")
                    if u.get("externalId") == subject
                ),
                None,
            )
            if not user or not self._rights(db, tenant, user["id"])[0]:
                raise ScimError(
                    403,
                    "Identity verified, but the directory has not granted application access.",
                )
            token = secrets.token_urlsafe(32)
            csrf = secrets.token_urlsafe(24)
            db.execute(
                "INSERT INTO sessions VALUES(?,?,?,?,?)",
                (digest(token), tenant, user["id"], time.time() + 1200, csrf),
            )
            self._audit(db, tenant, "oidc", "session created", user["id"], {})
            return token

    def session(self, token):
        if not token:
            raise ScimError(401, "Sign in to the workspace.")
        with self.db() as db:
            row = db.execute(
                "SELECT * FROM sessions WHERE token=? AND expires>?",
                (digest(token), time.time()),
            ).fetchone()
            if not row:
                raise ScimError(401, "Session ended. Sign in again.")
            active, admin = self._rights(db, row["tenant"], row["user_id"])
            if not active:
                raise ScimError(403, "Application access has been removed.")
            return {
                "tenant": row["tenant"],
                "user": self._resource(db, row["tenant"], "Users", row["user_id"]),
                "admin": admin,
                "csrf": row["csrf"],
                "expires": row["expires"],
            }

    def logout(self, token):
        with self.db() as db:
            db.execute("DELETE FROM sessions WHERE token=?", (digest(token or ""),))

    def audit(self, tenant):
        with self.db() as db:
            return [
                dict(r, detail=json.loads(r["detail"]))
                for r in db.execute(
                    "SELECT * FROM audit WHERE tenant=? ORDER BY seq DESC LIMIT 200",
                    (tenant,),
                )
            ]
