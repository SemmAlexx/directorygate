import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from directorygate.protocol import ScimError
from test_lifecycle import patch, seed


def test_concurrent_conditional_writes_have_one_winner(setup):
    _, store, _ = setup
    u, _, _ = seed(store)

    def change(value):
        try:
            store.mutate(
                "alpha",
                "Users",
                "PATCH",
                patch([{"op": "replace", "path": "displayName", "value": value}]),
                u["id"],
                'W/"1"',
            )
            return 200
        except ScimError as exc:
            return exc.status

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(change, ["One", "Two"]))
    assert sorted(results) == [200, 412]
    assert store.get("alpha", "Users", u["id"])["meta"]["version"] == 'W/"2"'


def test_group_add_deduplicates_and_audit_cannot_be_updated(setup):
    _, store, _ = setup
    u, g, _ = seed(store)
    store.mutate(
        "alpha",
        "Groups",
        "PATCH",
        patch(
            [
                {
                    "op": "add",
                    "path": "members",
                    "value": [{"value": u["id"]}, {"value": u["id"]}],
                }
            ]
        ),
        g["id"],
    )
    assert len(store.get("alpha", "Groups", g["id"])["members"]) == 1
    with pytest.raises(sqlite3.IntegrityError), store.db() as db:
        db.execute("UPDATE audit SET actor='changed'")
    with pytest.raises(sqlite3.IntegrityError), store.db() as db:
        db.execute("DELETE FROM audit")


def test_unsupported_filter_is_rejected_even_in_empty_directory(setup):
    _, store, _ = setup
    with pytest.raises(ScimError) as error:
        store.listing("alpha", "Users", 'userName co "a"')
    assert error.value.kind == "invalidFilter"


def test_members_and_admin_rights_are_rechecked_from_stable_group_ids(setup):
    _, store, _ = setup
    _, g, _ = seed(store)
    sid = store.login("alpha", "synthetic-subject")
    store.mutate(
        "alpha",
        "Groups",
        "PATCH",
        patch([{"op": "replace", "path": "displayName", "value": "Renamed workspace"}]),
        g["id"],
    )
    assert store.session(sid)["admin"]


def test_expired_session_and_case_insensitive_bearer_scheme(setup):
    client, store, tokens = setup
    seed(store)
    sid = store.login("alpha", "synthetic-subject")
    with store.db() as db:
        db.execute("UPDATE sessions SET expires=0")
    with pytest.raises(ScimError):
        store.session(sid)
    assert (
        client.get(
            "/scim/alpha/v2/Users",
            headers={"Authorization": "bearer " + tokens["alpha"]},
        ).status_code
        == 200
    )
    response = client.get("/scim/alpha/v2/Users")
    assert response.status_code == 401 and response.headers[
        "www-authenticate"
    ].startswith("Bearer")
