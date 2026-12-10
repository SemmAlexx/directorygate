import copy
import json
import re

CORE = "urn:ietf:params:scim:schemas:core:2.0:"
MESSAGE = "urn:ietf:params:scim:api:messages:2.0:"
FIELDS = {
    "Users": {"userName", "externalId", "displayName", "active", "name", "emails"},
    "Groups": {"displayName", "externalId", "members"},
}


class ScimError(Exception):
    def __init__(self, status, detail, kind=None):
        self.status, self.detail, self.kind = status, detail, kind

    def body(self):
        return {
            "schemas": [MESSAGE + "Error"],
            "status": str(self.status),
            "detail": self.detail,
            **({"scimType": self.kind} if self.kind else {}),
        }


def clean_text(value, required=False):
    if (
        not isinstance(value, str)
        or len(value) > 256
        or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value)
        or (required and not value.strip())
    ):
        raise ScimError(
            400, "Expected nonempty text of at most 256 characters.", "invalidValue"
        )
    return value


def validate(kind, document):
    if not isinstance(document, dict):
        raise ScimError(400, "Expected a resource object.", "invalidValue")
    if set(document) - (FIELDS[kind] | {"schemas", "id", "meta", "groups"}):
        raise ScimError(
            400,
            "An attribute or extension is outside the supported schema.",
            "invalidValue",
        )
    expected = CORE + ("User" if kind == "Users" else "Group")
    if document.get("schemas") != [expected]:
        raise ScimError(
            400, "Supply the supported core resource schema.", "invalidValue"
        )
    result = {k: copy.deepcopy(v) for k, v in document.items() if k in FIELDS[kind]}
    required = "userName" if kind == "Users" else "displayName"
    clean_text(result.get(required), True)
    for field in {"userName", "displayName", "externalId"} & set(result):
        clean_text(result[field], field == required)
    if kind == "Users":
        result.setdefault("active", True)
        if type(result["active"]) is not bool:
            raise ScimError(400, "active must be a JSON boolean.", "invalidValue")
        if "name" in result:
            if not isinstance(result["name"], dict) or set(result["name"]) - {
                "givenName",
                "familyName",
            }:
                raise ScimError(400, "Unsupported name structure.", "invalidValue")
            for value in result["name"].values():
                clean_text(value)
        if "emails" in result:
            if not isinstance(result["emails"], list) or len(result["emails"]) > 3:
                raise ScimError(
                    400, "At most three emails are supported.", "invalidValue"
                )
            for email in result["emails"]:
                if not isinstance(email, dict) or set(email) - {
                    "value",
                    "type",
                    "primary",
                }:
                    raise ScimError(400, "Unsupported email structure.", "invalidValue")
                clean_text(email.get("value"), True)
                if "type" in email:
                    clean_text(email["type"])
                if "primary" in email and type(email["primary"]) is not bool:
                    raise ScimError(
                        400, "Email primary must be boolean.", "invalidValue"
                    )
            if sum(e.get("primary", False) for e in result["emails"]) > 1:
                raise ScimError(
                    400, "Only one primary email is permitted.", "invalidValue"
                )
    else:
        result.setdefault("members", [])
        if not isinstance(result["members"], list) or len(result["members"]) > 500:
            raise ScimError(
                400, "At most 500 direct user members are supported.", "invalidValue"
            )
        members = []
        for member in result["members"]:
            if not isinstance(member, dict) or set(member) - {
                "value",
                "display",
                "$ref",
            }:
                raise ScimError(400, "Unsupported member structure.", "invalidValue")
            value = clean_text(member.get("value"), True)
            if value not in [m["value"] for m in members]:
                members.append({"value": value})
        result["members"] = members
    result["schemas"] = [expected]
    return result


def patch(kind, old, document):
    if (
        not isinstance(document, dict)
        or document.get("schemas") != [MESSAGE + "PatchOp"]
        or set(document) - {"schemas", "Operations"}
    ):
        raise ScimError(400, "Expected a PatchOp document.", "invalidSyntax")
    operations = document.get("Operations")
    if not isinstance(operations, list) or not 1 <= len(operations) <= 20:
        raise ScimError(400, "Supply one to twenty operations.", "invalidValue")
    result = copy.deepcopy(old)
    for operation in operations:
        if not isinstance(operation, dict) or set(operation) - {"op", "path", "value"}:
            raise ScimError(400, "Malformed operation.", "invalidSyntax")
        op, path = str(operation.get("op", "")).lower(), operation.get("path")
        if op not in {"add", "replace", "remove"}:
            raise ScimError(400, "Unsupported operation.", "invalidSyntax")
        if path is None:
            if op == "remove" or not isinstance(operation.get("value"), dict):
                raise ScimError(
                    400, "A pathless operation needs an object value.", "invalidPath"
                )
            changes = operation["value"]
        else:
            if not isinstance(path, str):
                raise ScimError(400, "Invalid path.", "invalidPath")
            member_match = re.fullmatch(r'members\[value eq "([^"\\]+)"\]', path)
            if kind == "Groups" and member_match and op == "remove":
                target = member_match[1]
                result["members"] = [
                    m for m in result.get("members", []) if m["value"] != target
                ]
                continue
            if (
                path.startswith("name.")
                and kind == "Users"
                and path[5:] in {"givenName", "familyName"}
            ):
                result.setdefault("name", {})
                if op == "remove":
                    result["name"].pop(path[5:], None)
                else:
                    result["name"][path[5:]] = operation.get("value")
                continue
            changes = {path: operation.get("value")}
        for key, value in changes.items():
            if key not in FIELDS[kind]:
                raise ScimError(
                    400, "Unsupported or read-only attribute path.", "invalidPath"
                )
            if op == "remove":
                if key in {
                    "userName",
                    "active",
                    "displayName" if kind == "Groups" else "userName",
                }:
                    raise ScimError(
                        400,
                        "Required or safety-sensitive attribute cannot be removed.",
                        "mutability",
                    )
                result.pop(key, None)
            elif kind == "Groups" and key == "members" and op == "add":
                if not isinstance(value, list):
                    raise ScimError(400, "members must be an array.", "invalidValue")
                result["members"] = result.get("members", []) + value
            else:
                result[key] = copy.deepcopy(value)
    return validate(kind, result)


def matches(resource, expression, kind):
    if not expression:
        return True
    if len(expression) > 600:
        raise ScimError(400, "Filter too long.", "invalidFilter")
    found = re.fullmatch(
        r'\s*(id|userName|externalId|displayName)\s+eq\s+("(?:[^"\\]|\\.)*")\s*',
        expression,
        re.I,
    )
    if not found:
        raise ScimError(
            400,
            "Supported filter: id, userName, externalId or displayName eq a JSON string.",
            "invalidFilter",
        )
    key = next(
        (k for k in ["id", *FIELDS[kind]] if k.casefold() == found[1].casefold()), None
    )
    if key is None:
        raise ScimError(
            400, "Filter attribute is not supported for this resource.", "invalidFilter"
        )
    try:
        value = json.loads(found[2])
    except ValueError:
        raise ScimError(400, "Malformed filter value.", "invalidFilter") from None
    actual = str(resource.get(key, ""))
    return (
        actual == value
        if key in {"id", "externalId"}
        else actual.casefold() == value.casefold()
    )
