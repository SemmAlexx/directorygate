import json

import pytest

from directorygate.protocol import CORE, MESSAGE, ScimError
from directorygate.store import Store


def user(name="alice", subject="synthetic-subject"):
    return {
        "schemas": [CORE + "User"],
        "userName": name + "@example.test",
        "externalId": subject,
        "active": True,
        "displayName": name.title(),
    }


def group(name, members):
    return {
        "schemas": [CORE + "Group"],
        "displayName": name,
        "members": [{"value": m} for m in members],
    }


def patch(ops):
    return {"schemas": [MESSAGE + "PatchOp"], "Operations": ops}


def base(tenant="alpha"):
    return "/scim/" + tenant + "/v2/"


def headers(tokens, tenant="alpha", **extra):
    return {"Authorization": "Bearer " + tokens[tenant], **extra}


def seed(store, tenant="alpha"):
    u = store.mutate(tenant, "Users", "POST", user())
    g = store.mutate(tenant, "Groups", "POST", group("Workspace", [u["id"]]))
    a = store.mutate(tenant, "Groups", "POST", group("Administrators", [u["id"]]))
    with store.db() as db:
        db.execute("INSERT INTO policies VALUES(?,?,?)", (tenant, g["id"], a["id"]))
    return u, g, a


def test_real_scim_crud_headers_and_persistence(setup, tmp_path):
    client, store, tokens = setup
    created = client.post(base() + "Users", json=user(), headers=headers(tokens))
    assert created.status_code == 201
    body = created.json()
    rid = body["id"]
    assert created.headers["etag"] == 'W/"1"'
    assert created.headers["location"].endswith(rid)
    assert body["meta"]["resourceType"] == "User"
    assert (
        Store(tmp_path).get("alpha", "Users", rid)["userName"] == "alice@example.test"
    )
    assert client.get(base() + "Users/" + rid, headers=headers(tokens)).json() == body
    replacement = user("renamed")
    replacement.pop("displayName")
    put = client.put(
        base() + "Users/" + rid,
        json=replacement,
        headers=headers(tokens, **{"If-Match": 'W/"1"'}),
    )
    assert put.status_code == 200
    assert put.json()["meta"]["version"] == 'W/"2"' and "displayName" not in put.json()
    assert (
        client.delete(base() + "Users/" + rid, headers=headers(tokens)).status_code
        == 204
    )
    assert (
        client.get(base() + "Users/" + rid, headers=headers(tokens)).status_code == 404
    )


def test_unique_values_are_tenant_scoped(setup):
    client, _, tokens = setup
    assert (
        client.post(base() + "Users", json=user(), headers=headers(tokens)).status_code
        == 201
    )
    assert (
        client.post(
            base() + "Users", json=user("ALICE"), headers=headers(tokens)
        ).status_code
        == 409
    )
    assert (
        client.post(
            base("beta") + "Users", json=user(), headers=headers(tokens, "beta")
        ).status_code
        == 201
    )


def test_etag_prevents_lost_update_and_patch_is_atomic(setup):
    client, store, tokens = setup
    u = store.mutate("alpha", "Users", "POST", user())
    url = base() + "Users/" + u["id"]
    changed = client.patch(
        url,
        json=patch([{"op": "replace", "path": "active", "value": False}]),
        headers=headers(tokens, **{"If-Match": 'W/"1"'}),
    )
    assert changed.status_code == 200
    assert (
        client.patch(
            url,
            json=patch([{"op": "replace", "path": "active", "value": True}]),
            headers=headers(tokens, **{"If-Match": 'W/"1"'}),
        ).status_code
        == 412
    )
    bad = patch(
        [
            {"op": "replace", "path": "active", "value": True},
            {"op": "replace", "path": "password", "value": "rejected"},
        ]
    )
    assert client.patch(url, json=bad, headers=headers(tokens)).status_code == 400
    assert store.get("alpha", "Users", u["id"])["active"] is False
    assert store.get("alpha", "Users", u["id"])["meta"]["version"] == 'W/"2"'


def test_filtered_lookup_pagination_and_count_zero(setup):
    client, store, tokens = setup
    for name in ["alice", "bob", "cora"]:
        store.mutate("alpha", "Users", "POST", user(name, name))
    result = client.get(
        base() + "Users",
        params={"filter": 'userName eq "ALICE@example.test"'},
        headers=headers(tokens),
    ).json()
    assert (
        result["totalResults"] == 1
        and result["Resources"][0]["userName"] == "alice@example.test"
    )
    result = client.get(
        base() + "Users", params={"startIndex": 2, "count": 1}, headers=headers(tokens)
    ).json()
    assert (
        result["totalResults"] == 3
        and result["itemsPerPage"] == 1
        and result["Resources"][0]["userName"] == "bob@example.test"
    )
    result = client.get(
        base() + "Users", params={"count": 0}, headers=headers(tokens)
    ).json()
    assert result["totalResults"] == 3 and result["Resources"] == []
    assert (
        client.get(
            base() + "Users",
            params={"filter": "active eq true"},
            headers=headers(tokens),
        ).json()["scimType"]
        == "invalidFilter"
    )
    assert (
        client.get(
            base() + "Users", params={"sortBy": "userName"}, headers=headers(tokens)
        ).status_code
        == 400
    )


def test_deactivation_revokes_existing_session_and_reactivation_needs_new_login(setup):
    _, store, _ = setup
    u, _, _ = seed(store)
    sid = store.login("alpha", "synthetic-subject")
    assert store.session(sid)["admin"] is True
    store.mutate(
        "alpha",
        "Users",
        "PATCH",
        patch([{"op": "replace", "path": "active", "value": False}]),
        u["id"],
    )
    with pytest.raises(ScimError):
        store.session(sid)
    with pytest.raises(ScimError):
        store.login("alpha", "synthetic-subject")
    store.mutate(
        "alpha",
        "Users",
        "PATCH",
        patch([{"op": "replace", "path": "active", "value": True}]),
        u["id"],
    )
    with pytest.raises(ScimError):
        store.session(sid)
    assert (
        store.session(store.login("alpha", "synthetic-subject"))["user"]["id"]
        == u["id"]
    )
    assert any(e["detail"].get("revoked_sessions") == 1 for e in store.audit("alpha"))


def test_group_removal_and_group_delete_revoke_access(setup):
    _, store, _ = setup
    u, g, _ = seed(store)
    sid = store.login("alpha", "synthetic-subject")
    store.mutate(
        "alpha",
        "Groups",
        "PATCH",
        patch([{"op": "remove", "path": f'members[value eq "{u["id"]}"]'}]),
        g["id"],
    )
    with pytest.raises(ScimError):
        store.session(sid)
    store.mutate(
        "alpha",
        "Groups",
        "PATCH",
        patch([{"op": "add", "path": "members", "value": [{"value": u["id"]}]}]),
        g["id"],
    )
    fresh = store.login("alpha", "synthetic-subject")
    store.mutate("alpha", "Groups", "DELETE", rid=g["id"])
    with pytest.raises(ScimError):
        store.session(fresh)


def test_admin_removal_takes_effect_without_new_login(setup):
    client, store, _ = setup
    u, _, a = seed(store)
    sid = store.login("alpha", "synthetic-subject")
    client.cookies.set("dg_session", sid)
    assert client.get("/api/workspace").json()["users"]
    store.mutate(
        "alpha",
        "Groups",
        "PATCH",
        patch([{"op": "replace", "path": "members", "value": []}]),
        a["id"],
    )
    assert store.session(sid)["admin"] is False
    assert client.get("/api/workspace").json().get("member") is True
    assert client.get("/api/evidence").status_code == 403


def test_subject_change_and_user_delete_end_sessions(setup):
    _, store, _ = setup
    u, _, _ = seed(store)
    sid = store.login("alpha", "synthetic-subject")
    store.mutate(
        "alpha",
        "Users",
        "PATCH",
        patch([{"op": "replace", "path": "externalId", "value": "new-subject"}]),
        u["id"],
    )
    with pytest.raises(ScimError):
        store.session(sid)
    fresh = store.login("alpha", "new-subject")
    store.mutate("alpha", "Users", "DELETE", rid=u["id"])
    with pytest.raises(ScimError):
        store.session(fresh)
    assert all(not g["members"] for g in store.listing("alpha", "Groups")[1])


def test_tenant_token_cannot_read_or_reference_another_directory(setup):
    client, store, tokens = setup
    u, _, _ = seed(store, "beta")
    assert (
        client.get(base("beta") + "Users", headers=headers(tokens)).status_code == 401
    )
    assert (
        client.get(base() + "Users/" + u["id"], headers=headers(tokens)).status_code
        == 404
    )
    assert (
        client.post(
            base() + "Groups", json=group("foreign", [u["id"]]), headers=headers(tokens)
        ).status_code
        == 404
    )
    assert (
        client.get(base() + "Groups", headers=headers(tokens)).json()["totalResults"]
        == 0
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"active": "false"},
        {"password": "refused"},
        {"userName": ""},
        {"emails": [{"value": "a", "primary": True}, {"value": "b", "primary": True}]},
        {"schemas": ["wrong"]},
        {"displayName": "\ud800"},
    ],
)
def test_bad_resource_does_not_persist(setup, changes):
    client, store, tokens = setup
    doc = user()
    doc.update(changes)
    assert (
        client.post(
            base() + "Users",
            content=json.dumps(doc),
            headers=headers(tokens, **{"Content-Type": "application/json"}),
        ).status_code
        == 400
    )
    assert store.listing("alpha", "Users")[0] == 0


def test_payload_origin_csrf_and_host_boundaries(setup):
    client, store, tokens = setup
    u, _, _ = seed(store)
    sid = store.login("alpha", "synthetic-subject")
    client.cookies.set("dg_session", sid)
    url = "/api/resources/Users/" + u["id"]
    doc = patch([{"op": "replace", "path": "active", "value": False}])
    assert client.patch(url, json=doc).status_code == 403
    csrf = client.get("/api/me").json()["csrf"]
    assert (
        client.patch(
            url,
            json=doc,
            headers={"X-CSRF-Token": csrf, "Origin": "https://foreign.example"},
        ).status_code
        == 403
    )
    assert client.get("/api/me", headers={"Host": "foreign.example"}).status_code == 400
    assert (
        client.post(
            base() + "Users",
            content="x" * 128001,
            headers=headers(tokens, **{"Content-Type": "application/json"}),
        ).status_code
        == 413
    )
    assert (
        client.post(
            base() + "Users",
            content="bad",
            headers=headers(tokens, **{"Content-Type": "application/json"}),
        ).status_code
        == 400
    )
    assert (
        client.post(base() + "Users", content="{}", headers=headers(tokens)).status_code
        == 415
    )


def test_discovery_and_no_secret_exports(setup):
    client, store, tokens = setup
    seed(store)
    sid = store.login("alpha", "synthetic-subject")
    client.cookies.set("dg_session", sid)
    config = client.get(
        base() + "ServiceProviderConfig", headers=headers(tokens)
    ).json()
    assert config["patch"]["supported"] and not config["bulk"]["supported"]
    assert (
        client.get(base() + "ResourceTypes", headers=headers(tokens)).json()[
            "totalResults"
        ]
        == 2
    )
    output = client.get("/api/evidence")
    assert output.status_code == 200
    assert (
        all(token not in output.text for token in tokens.values())
        and "csrf" not in output.text
    )
    assert all(token not in client.get("/api/config").text for token in tokens.values())


def test_logout_and_unmapped_identity(setup):
    client, store, _ = setup
    seed(store)
    with pytest.raises(ScimError):
        store.login("alpha", "unknown")
    sid = store.login("alpha", "synthetic-subject")
    client.cookies.set("dg_session", sid)
    csrf = store.session(sid)["csrf"]
    assert client.post("/api/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
    with pytest.raises(ScimError):
        store.session(sid)


def test_missing_state_callback_does_not_create_session(setup):
    client, _, _ = setup
    response = client.get(
        "/auth/alpha/callback?code=untrusted&state=missing", follow_redirects=False
    )
    assert (
        response.status_code == 303
        and response.headers["location"] == "/?signin=failed"
    )
    assert "dg_session" not in response.cookies
