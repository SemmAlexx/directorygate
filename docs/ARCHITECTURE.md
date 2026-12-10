# Architecture and access decision

```mermaid
flowchart LR
  K[Actual local Keycloak realm] -->|OIDC code + PKCE| A[Authlib callback verification]
  A -->|issuer + subject| D[Scoped directory access decision]
  C[SCIM HTTP client] -->|scoped bearer| M[Atomic resource mutation]
  M --> S[(SQLite resources / memberships / sessions)]
  M --> R[Revoke affected application sessions]
  S --> D
  D -->|active + required group| P[Protected application session]
  P --> U[React operator or member workspace]
```

Each directory has its own issuer, provisioning credential hash and resources. The Keycloak realm import supplies matching synthetic subject IDs; login does not auto-provision or match by email. A successful OIDC callback creates a random application session only after the provisioned directory record grants access.

The provisioning API and human operator API call the same independently written resource engine. The external client and browser integration tests use actual HTTP provisioning requests; operator mutations are explicitly recorded as `operator` rather than misrepresented as an external IdP event. There is no live Okta/Entra adapter or fake identity provider.

SQLite stores normalized SCIM subset resources, pinned group policy IDs, hashed sessions and append-only audit rows. A mutation begins an immediate transaction, checks a supplied ETag, applies all operations to a copy, validates tenant-scoped uniqueness and memberships, persists the new version, removes invalid sessions and appends an audit event. A failed operation rolls back the complete transaction. Concurrent conditional writes with the same version have one winner.

Every protected request reloads the session and rechecks active status and group membership. Operator access is an additional group check; removing the admin group immediately limits the session to member behavior. The signed identity alone never grants directory-administrator access. Old session identifiers cannot become valid again after reactivation.

FastAPI serves the compiled React application on the same origin. Private runtime files and databases are under `.artifacts/`. The bootstrap downloads verified official archives without changing system Java installations. The process owner starts a separate Keycloak process group, waits for the real discovery endpoint, starts the application and stops its child during normal shutdown. The browser harness requests graceful SIGTERM shutdown; forcibly killing a process cannot guarantee child cleanup.

Limitations include a documented protocol subset, single-process SQLite, fixed local issuer configuration and development HTTP/H2. These choices make the example reproducible; they do not establish production security or full protocol conformance.
