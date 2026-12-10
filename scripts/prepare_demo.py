"""Create only owned synthetic realms and private local credentials."""

import json
import secrets
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from directorygate.protocol import CORE
from directorygate.store import Store, digest


def prepare(root, app_port=8798, idp_port=8898):
    root = Path(root).resolve()
    artifacts = root / ".artifacts"
    artifacts.mkdir(mode=0o700, exist_ok=True)
    artifacts.chmod(0o700)
    runtime = artifacts / "runtime"
    runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
    config_path = runtime / "config.json"
    if config_path.exists():
        config = json.loads(config_path.read_text())
        if config["app_url"] != f"http://127.0.0.1:{app_port}":
            raise RuntimeError(
                "Existing demo uses another app port; preserve it or choose an independent runtime directory."
            )
        return config
    config = {
        "app_url": f"http://127.0.0.1:{app_port}",
        "cookie_key": secrets.token_urlsafe(48),
        "tenants": {},
    }
    accounts = {}
    store = Store(runtime / "app")
    kc = root / ".artifacts" / "keycloak" / "keycloak-26.8.2"
    imports = kc / "data" / "import"
    imports.mkdir(parents=True, exist_ok=True)
    for tenant, label, people in [
        (
            "northstar",
            "Northstar Labs",
            [
                ("maya", "Maya Chen", True),
                ("alice", "Alice Rivera", False),
                ("leo", "Leo Martin", False),
            ],
        ),
        ("arbor", "Arbor Studio", [("sam", "Sam Brooks", True)]),
    ]:
        token = secrets.token_urlsafe(40)
        config["tenants"][tenant] = {
            "label": label,
            "issuer": f"http://127.0.0.1:{idp_port}/realms/dg-{tenant}",
            "token_sha256": digest(token),
        }
        accounts[tenant] = {"scim_token": token, "people": {}}
        realm = {
            "realm": "dg-" + tenant,
            "enabled": True,
            "sslRequired": "none",
            "registrationAllowed": False,
            "resetPasswordAllowed": False,
            "users": [],
            "clients": [
                {
                    "clientId": "directorygate",
                    "enabled": True,
                    "publicClient": True,
                    "standardFlowEnabled": True,
                    "directAccessGrantsEnabled": False,
                    "redirectUris": [config["app_url"] + f"/auth/{tenant}/callback"],
                    "webOrigins": [config["app_url"]],
                    "attributes": {"pkce.code.challenge.method": "S256"},
                }
            ],
        }
        ids = []
        admins = []
        for username, name, admin in people:
            subject = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    "directorygate-synthetic/" + tenant + "/" + username,
                )
            )
            password = secrets.token_urlsafe(22)
            realm["users"].append(
                {
                    "id": subject,
                    "username": username,
                    "enabled": True,
                    "email": username + "@" + tenant + ".example",
                    "emailVerified": True,
                    "firstName": name.split()[0],
                    "lastName": name.split()[1],
                    "credentials": [
                        {"type": "password", "value": password, "temporary": False}
                    ],
                }
            )
            user = store.mutate(
                tenant,
                "Users",
                "POST",
                {
                    "schemas": [CORE + "User"],
                    "userName": username + "@" + tenant + ".example",
                    "displayName": name,
                    "externalId": subject,
                    "active": True,
                },
                actor="bootstrap",
            )
            ids.append({"value": user["id"]})
            if admin:
                admins.append({"value": user["id"]})
            accounts[tenant]["people"][username] = {
                "username": username,
                "password": password,
                "subject": subject,
                "resource_id": user["id"],
            }
        group = store.mutate(
            tenant,
            "Groups",
            "POST",
            {
                "schemas": [CORE + "Group"],
                "displayName": "Workspace members",
                "members": ids,
            },
            actor="bootstrap",
        )
        admin_group = store.mutate(
            tenant,
            "Groups",
            "POST",
            {
                "schemas": [CORE + "Group"],
                "displayName": "Directory administrators",
                "members": admins,
            },
            actor="bootstrap",
        )
        with store.db() as db:
            db.execute(
                "INSERT INTO policies VALUES(?,?,?)",
                (tenant, group["id"], admin_group["id"]),
            )
        accounts[tenant]["app_group"] = group["id"]
        accounts[tenant]["admin_group"] = admin_group["id"]
        target = imports / f"dg-{tenant}-realm.json"
        target.write_text(json.dumps(realm))
        target.chmod(0o600)
    for path, value in [
        (config_path, config),
        (runtime / "demo-accounts.json", accounts),
    ]:
        path.write_text(json.dumps(value, indent=2))
        path.chmod(0o600)
    return config


if __name__ == "__main__":
    prepare(Path(__file__).resolve().parent.parent)
    print(
        "Synthetic realms prepared. Credentials are in .artifacts/runtime/demo-accounts.json (private)."
    )
