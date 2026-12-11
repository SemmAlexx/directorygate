import hmac
import json
from pathlib import Path

import httpx
from authlib.integrations.starlette_client import OAuth, OAuthError
from joserfc.errors import JoseError
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .protocol import CORE, MESSAGE, FIELDS, ScimError
from .store import Store, digest


def create_app(config, data_dir, serve_frontend=True):
    app = FastAPI(title="Roster", version="1.2.0", docs_url=None, redoc_url=None)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )
    app.add_middleware(
        SessionMiddleware,
        secret_key=config["cookie_key"],
        session_cookie="dg_login",
        max_age=300,
        same_site="lax",
    )
    store = Store(data_dir)
    app.state.store = store
    oauth = OAuth()
    for tenant, settings in config["tenants"].items():
        oauth.register(
            tenant,
            client_id="directorygate",
            server_metadata_url=settings["issuer"]
            + "/.well-known/openid-configuration",
            client_kwargs={
                "scope": "openid profile email",
                "code_challenge_method": "S256",
                "token_endpoint_auth_method": "none",
            },
        )

    @app.exception_handler(ScimError)
    async def scim_error(request, exc):
        return JSONResponse(
            exc.body(),
            status_code=exc.status,
            media_type="application/scim+json",
            headers={"WWW-Authenticate": 'Bearer realm="DirectoryGate"'}
            if exc.status == 401
            else {},
        )

    @app.middleware("http")
    async def boundaries(request, call_next):
        if request.method in {
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        } and not request.url.path.startswith("/scim/"):
            if (
                request.headers.get("origin") not in {None, config["app_url"]}
                or request.headers.get("sec-fetch-site") == "cross-site"
            ):
                return JSONResponse(
                    {"detail": "Same-origin writes only."}, status_code=403
                )
        response = await call_next(request)
        response.headers.update(
            {
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            }
        )
        return response

    def tenant_settings(tenant):
        if tenant not in config["tenants"]:
            raise ScimError(404, "Directory not found.")
        return config["tenants"][tenant]

    def service_auth(request, tenant):
        expected = tenant_settings(tenant)["token_sha256"]
        authorization = request.headers.get("authorization", "")
        if not authorization.lower().startswith("bearer ") or not hmac.compare_digest(
            digest(authorization[7:]), expected
        ):
            raise ScimError(401, "A directory-scoped bearer credential is required.")

    async def body(request):
        if request.headers.get("content-type", "").split(";")[0] not in {
            "application/scim+json",
            "application/json",
        }:
            raise ScimError(415, "Use a JSON or SCIM JSON content type.")
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 128000:
                raise ScimError(413, "Request exceeds 128 KB.")
        try:
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError()
            return result
        except (ValueError, UnicodeError, RecursionError):
            raise ScimError(400, "Malformed JSON object.", "invalidSyntax") from None

    def present(request, tenant, kind, resource):
        resource["meta"]["location"] = (
            config["app_url"] + f"/scim/{tenant}/v2/{kind}/{resource['id']}"
        )
        return resource

    def reply(resource, status=200):
        return JSONResponse(
            resource,
            status_code=status,
            media_type="application/scim+json",
            headers={
                "ETag": resource["meta"]["version"],
                "Location": resource["meta"]["location"],
            },
        )

    @app.get("/api/health")
    def health():
        return {"status": "ready"}

    @app.get("/api/config")
    def public_config():
        return {
            "tenants": [
                {"id": name, "label": s["label"], "issuer": s["issuer"]}
                for name, s in config["tenants"].items()
            ],
            "mode": "Local Keycloak + SCIM reference",
        }

    @app.get("/auth/{tenant}/login")
    async def login(request: Request, tenant: str):
        tenant_settings(tenant)
        return await oauth.create_client(tenant).authorize_redirect(
            request, config["app_url"] + f"/auth/{tenant}/callback", prompt="login"
        )

    @app.get("/auth/{tenant}/callback")
    async def callback(request: Request, tenant: str):
        settings = tenant_settings(tenant)
        try:
            token = await oauth.create_client(tenant).authorize_access_token(
                request,
                claims_options={
                    "iss": {"essential": True, "value": settings["issuer"]}
                },
                leeway=5,
            )
            info = token.get("userinfo")
            if not info or info.get("iss") != settings["issuer"]:
                raise ScimError(401, "Verified OIDC identity is missing.")
            session = store.login(tenant, info["sub"])
        except (OAuthError, JoseError, httpx.HTTPError):
            return RedirectResponse("/?signin=failed", status_code=303)
        except ScimError:
            return RedirectResponse("/?signin=denied", status_code=303)
        request.session.clear()
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(
            "dg_session", session, httponly=True, samesite="lax", max_age=1200, path="/"
        )
        return response

    def human(request, admin=False, write=False):
        who = store.session(request.cookies.get("dg_session"))
        if admin and not who["admin"]:
            raise ScimError(403, "Directory administrator access is required.")
        if write and not hmac.compare_digest(
            request.headers.get("x-csrf-token", ""), who["csrf"]
        ):
            raise ScimError(403, "Refresh the workspace before writing.")
        return who

    @app.get("/api/me")
    def me(request: Request):
        return human(request)

    @app.post("/api/logout")
    def logout(request: Request):
        human(request, write=True)
        store.logout(request.cookies.get("dg_session"))
        response = JSONResponse({"signed_out": True})
        response.delete_cookie("dg_session")
        return response

    @app.get("/api/workspace")
    def workspace(request: Request):
        who = human(request)
        if not who["admin"]:
            return {
                "member": True,
                "message": "Your directory grants access to the project workspace.",
            }
        tenant = who["tenant"]
        return {
            "users": store.listing(tenant, "Users")[1],
            "groups": store.listing(tenant, "Groups")[1],
            "audit": store.audit(tenant),
            "sessions": session_count(tenant),
            "base_url": config["app_url"] + f"/scim/{tenant}/v2",
        }

    def session_count(tenant):
        with store.db() as db:
            return db.execute(
                "SELECT count(*) FROM sessions WHERE tenant=? AND expires>strftime('%s','now')",
                (tenant,),
            ).fetchone()[0]

    @app.patch("/api/resources/{kind}/{rid}")
    async def operator_patch(request: Request, kind: str, rid: str):
        who = human(request, True, True)
        if kind not in FIELDS:
            raise ScimError(404, "Resource type not found.")
        resource = store.mutate(
            who["tenant"],
            kind,
            "PATCH",
            await body(request),
            rid,
            request.headers.get("if-match"),
            "operator",
        )
        return resource

    @app.get("/api/evidence")
    def evidence(request: Request):
        who = human(request, True)
        return JSONResponse(
            {
                "tenant": who["tenant"],
                "audit": store.audit(who["tenant"]),
                "note": "Synthetic local demonstration. No access tokens or passwords are exported.",
            },
            headers={
                "Content-Disposition": 'attachment; filename="roster-evidence.json"'
            },
        )

    @app.get("/scim/{tenant}/v2/ServiceProviderConfig")
    def discovery(request: Request, tenant: str):
        service_auth(request, tenant)
        return JSONResponse(
            {
                "schemas": [CORE + "ServiceProviderConfig"],
                "patch": {"supported": True},
                "bulk": {"supported": False, "maxOperations": 0, "maxPayloadSize": 0},
                "filter": {"supported": True, "maxResults": 200},
                "changePassword": {"supported": False},
                "sort": {"supported": False},
                "etag": {"supported": True},
                "authenticationSchemes": [
                    {
                        "type": "oauthbearertoken",
                        "name": "Directory-scoped bearer",
                        "description": "Generated locally; scoped to one directory",
                        "primary": True,
                    }
                ],
            },
            media_type="application/scim+json",
        )

    @app.get("/scim/{tenant}/v2/ResourceTypes")
    def resource_types(request: Request, tenant: str):
        service_auth(request, tenant)
        resources = [
            {
                "schemas": [CORE + "ResourceType"],
                "id": k[:-1],
                "name": k[:-1],
                "endpoint": "/" + k,
                "schema": CORE + k[:-1],
            }
            for k in FIELDS
        ]
        return list_response(resources, len(resources), 1)

    def list_response(resources, total, start):
        return JSONResponse(
            {
                "schemas": [MESSAGE + "ListResponse"],
                "totalResults": total,
                "startIndex": start,
                "itemsPerPage": len(resources),
                "Resources": resources,
            },
            media_type="application/scim+json",
        )

    @app.api_route("/scim/{tenant}/v2/{kind}", methods=["GET", "POST"])
    async def collection(request: Request, tenant: str, kind: str):
        service_auth(request, tenant)
        if kind not in FIELDS:
            raise ScimError(404, "Resource type not found.")
        if request.method == "POST":
            return reply(
                present(
                    request,
                    tenant,
                    kind,
                    store.mutate(tenant, kind, "POST", await body(request)),
                ),
                201,
            )
        unsupported = set(request.query_params) - {"filter", "startIndex", "count"}
        if unsupported:
            raise ScimError(
                400, "Only filter, startIndex and count are supported.", "invalidValue"
            )
        try:
            start = max(1, int(request.query_params.get("startIndex", "1")))
            count = min(200, max(0, int(request.query_params.get("count", "100"))))
        except ValueError:
            raise ScimError(400, "Invalid pagination value.", "invalidValue") from None
        total, resources = store.listing(
            tenant, kind, request.query_params.get("filter"), start, count
        )
        return list_response(
            [present(request, tenant, kind, r) for r in resources], total, start
        )

    @app.api_route(
        "/scim/{tenant}/v2/{kind}/{rid}", methods=["GET", "PUT", "PATCH", "DELETE"]
    )
    async def resource(request: Request, tenant: str, kind: str, rid: str):
        service_auth(request, tenant)
        if kind not in FIELDS:
            raise ScimError(404, "Resource type not found.")
        if request.method == "GET":
            return reply(present(request, tenant, kind, store.get(tenant, kind, rid)))
        result = store.mutate(
            tenant,
            kind,
            request.method,
            None if request.method == "DELETE" else await body(request),
            rid,
            request.headers.get("if-match"),
        )
        return (
            Response(status_code=204)
            if result is None
            else reply(present(request, tenant, kind, result))
        )

    frontend = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if serve_frontend and frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True))
    return app
