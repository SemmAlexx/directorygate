"""Send actual tenant-scoped HTTP provisioning requests for synthetic demo people."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlparse

import httpx

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser()
parser.add_argument(
    "action",
    choices=["list", "deactivate", "reactivate", "remove-access", "grant-access"],
)
parser.add_argument("--tenant", choices=["northstar", "arbor"], default="northstar")
parser.add_argument("--person", default="alice")
args = parser.parse_args()
runtime = ROOT / ".artifacts/runtime"
config = json.loads((runtime / "config.json").read_text())
accounts = json.loads((runtime / "demo-accounts.json").read_text())[args.tenant]
if urlparse(config["app_url"]).hostname != "127.0.0.1":
    parser.error("Demo credentials may only be sent to the configured loopback server.")
with httpx.Client(
    base_url=config["app_url"] + f"/scim/{args.tenant}/v2/",
    headers={
        "Authorization": "Bearer " + accounts["scim_token"],
        "Content-Type": "application/scim+json",
    },
    timeout=10,
) as client:
    if args.action == "list":
        response = client.get("Users")
        response.raise_for_status()
        print(
            json.dumps(
                {
                    "users": [
                        {
                            "id": u["id"],
                            "userName": u["userName"],
                            "active": u["active"],
                        }
                        for u in response.json()["Resources"]
                    ]
                },
                indent=2,
            )
        )
    else:
        person = accounts["people"].get(args.person)
        if not person:
            parser.error("Unknown synthetic person in this organization.")
        if args.action in {"deactivate", "reactivate"}:
            path = "Users/" + person["resource_id"]
            operations = [
                {
                    "op": "replace",
                    "path": "active",
                    "value": args.action == "reactivate",
                }
            ]
        else:
            path = "Groups/" + accounts["app_group"]
            operations = (
                [
                    {
                        "op": "add",
                        "path": "members",
                        "value": [{"value": person["resource_id"]}],
                    }
                ]
                if args.action == "grant-access"
                else [
                    {
                        "op": "remove",
                        "path": f'members[value eq "{person["resource_id"]}"]',
                    }
                ]
            )
        current = client.get(path)
        current.raise_for_status()
        response = client.patch(
            path,
            headers={"If-Match": current.headers["etag"]},
            json={
                "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
                "Operations": operations,
            },
        )
        response.raise_for_status()
        print(
            json.dumps(
                {
                    "action": args.action,
                    "tenant": args.tenant,
                    "person": args.person,
                    "http_status": response.status_code,
                    "version": response.headers["etag"],
                }
            )
        )
