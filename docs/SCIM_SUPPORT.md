# Deliberately bounded SCIM 2.0 profile

Base URL: `/scim/{directory}/v2`. Each base has an independent bearer credential. Requests and errors use `application/scim+json`; JSON request bodies are also accepted.

| Area | Implemented behavior |
| --- | --- |
| Users, Groups | GET collection / resource, POST, PUT, PATCH, DELETE |
| Discovery | ServiceProviderConfig and ResourceTypes |
| User attributes | userName, externalId, displayName, active, name.givenName / familyName, up to three emails |
| Group attributes | displayName, externalId, direct User members by resource ID |
| Membership view | User groups is computed, read-only |
| Filtering | One `eq` predicate on id, userName, externalId or displayName; no compound or value-path filters |
| Pagination | 1-based startIndex; count 0–200; totalResults and itemsPerPage |
| PATCH | 1–20 ordered operations in one transaction; add / replace attributes, supported removals, group member additions and `members[value eq "id"]` removal |
| Versions | Weak ETags; If-Match rejected with 412 when stale; conditional writes are atomic |
| Identity | IDs assigned by server; externalId uniquely identifies an optional OIDC subject within a directory |
| Uniqueness | userName and Group displayName are case-insensitive and unique within the directory; nonempty externalId is case-sensitive and unique |
| Deletion | Hard delete; user references removed from Groups; affected application sessions revoked |

For this reference, use the exact attribute spellings shown in the examples. UserName/displayName equality comparison is case-insensitive; resource IDs and externalId compare exactly. Duplicate member additions count once. Repeated removal of an already absent member is a no-op. The full SCIM attribute-name case-folding, `/Schemas` discovery, attribute selection/exclusion, POST search, compound filters, sorting, bulk, nested groups, custom schema extensions, password changes, federation, large directories and a full conformance suite are **not implemented**.

The service advertises unsupported bulk, sort and password changes as disabled and rejects unsupported query options. It is a tested subset, not a claim of RFC-wide conformance, Okta OIN approval, Microsoft Entra compatibility certification or a managed identity product. Core metadata and structured errors follow the documented profile; clients requiring additional features must be tested and extended explicitly.

Minimal create-user body:

```json
{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "userName": "example@northstar.example",
  "displayName": "Example Person",
  "externalId": "subject-from-the-configured-issuer",
  "active": true
}
```

Deactivation body:

```json
{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [{"op": "replace", "path": "active", "value": false}]
}
```

Use the resource's current ETag in If-Match for conditional mutations. Never put a real credential into a README, URL, screenshot or source file.

References: [RFC 7643](https://www.rfc-editor.org/rfc/rfc7643), [RFC 7644](https://www.rfc-editor.org/rfc/rfc7644). The implementation is independently written and does not reproduce a standards document or another project's code.
