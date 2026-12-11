# Roster

**Current release: [Roster 1.2.0](https://github.com/SemmAlexx/roster/releases/tag/v1.2.0).** People directory: intersecting filters, inline identity details and actual session revocation. [Current product captures](https://semmalexx.github.io/roster/) · [Design checks](design-qa.md) · [Name and compatibility](docs/NAME_CHANGE.md).

The full application runs locally. Public pages contain actual captures and a clearly labelled historical 1.0 recording. Documented SCIM subset, two synthetic realms and development H2/SQLite stores. No full SCIM certification, SAML, external IdP compatibility, global provider logout or hosted identity-service claim.


**Local product release 1.2** · [Watch the real product](https://semmalexx.github.io/roster/) · [Download release](https://github.com/SemmAlexx/roster/releases/tag/v1.2.0) · [User guide](docs/USER_GUIDE.md) · [Released scope](docs/RELEASE_SCOPE.md)

The public walkthrough contains actual screens and a real local recording. Install the full application on your own machine with the prerequisite check, installer and launcher in the user guide.

**A working identity lifecycle reference with real local Keycloak sign-in and a documented SCIM 2.0 subset.** Provision a person, grant access through a group, then revoke an existing application session by deactivating the directory identity.

![Roster running after actual Keycloak sign-in](docs/images/directory.png)

Original portfolio project by [SemmAlexx](https://github.com/SemmAlexx). The app, protocol implementation, tests and fixtures are original. All organizations and people in the demonstration are synthetic. The browser signs in through an actual **Keycloak 26.8.2** process; it does not use a simulated login page or a bypassed application session.

## Implemented workflow

- Two independent organizations with separate Keycloak realms and directory-scoped provisioning credentials.
- Real OIDC authorization code flow with **PKCE S256**, state and nonce through Authlib. Signed provider identity is mapped by configured issuer and subject, rather than an email match.
- SCIM-shaped Users and Groups CRUD, atomic ordered PATCH, equality lookup, pagination, structured errors and conditional ETag writes.
- Direct group memberships, active/inactive users, server-generated resource IDs and tenant-scoped uniqueness.
- Server-side application sessions checked against current directory access on every protected request. Deactivation, identity unmapping/change, deletion or required-group removal revokes affected sessions inside the mutation transaction.
- Re-enabling a user or restoring membership does not revive old sessions: a fresh sign-in is required. Administrator-group changes take effect on the next protected request.
- An authenticated operator workspace with search, identity review, confirmed deactivation/reactivation, group membership controls, audit events and JSON evidence export.

The supported profile and explicit exceptions are in [SCIM_SUPPORT.md](docs/SCIM_SUPPORT.md). This is **not a full SCIM conformance implementation or an Okta/Entra-certified connector**. It does not implement SAML, MFA configuration, global provider logout or revocation in other applications.

## Run the actual local demonstration

Verified with Python **3.13.7**, Node **26.7.0**, npm **11**, OpenJDK **25** and Chromium. From this repository:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip==26.3.1
.venv/bin/python -m pip install --require-hashes -r requirements.lock
.venv/bin/python scripts/bootstrap_tools.py
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python scripts/demo_stack.py
```

On Apple Silicon macOS, the bootstrap downloads a pinned Temurin JRE and Keycloak archive, verifies their SHA-256 values and extracts them under the ignored `.artifacts/` directory. Other platforms need an existing **OpenJDK 25** installation supplied by `JAVA_HOME`. Linux x64 is also verified by the GitHub workflow. The first download is approximately **230 MB on Apple Silicon**, or **174 MB with an existing Java installation**. No Java or Keycloak package is installed system-wide.

Open **http://127.0.0.1:8798**, choose **Northstar Labs**, and sign in as `maya` using the generated password in `.artifacts/runtime/demo-accounts.json`. This private file also contains Alice's synthetic credentials for the revocation walkthrough. Every fresh setup generates new passwords and provisioning credentials; no reusable secrets are checked into this repository.

Keycloak runs on **127.0.0.1:8898**. The launch script checks both ports and refuses to modify an existing service. Press Ctrl+C to stop the application and its owned Keycloak child. The local database and synthetic realms persist for the next run.

## Prove session revocation

1. In one browser context, sign in as Maya to inspect the directory.
2. In a separate browser context, sign in as Alice. The protected member workspace becomes available.
3. Send a real provisioning request using the bundled local client:

```sh
.venv/bin/python scripts/scim_client.py deactivate --person alice
```

4. Alice's next protected request is refused: her old application session has been deleted.
5. Reactivate her:

```sh
.venv/bin/python scripts/scim_client.py reactivate --person alice
```

6. The old session remains invalid. Alice must start a new sign-in through Keycloak.

The same demonstration supports `remove-access`, `grant-access` and `list`. These commands read the private tenant credential and send actual loopback HTTP requests; they do not edit the database directly. In the operator UI, Activity records the mutation and the number of revoked application sessions.

## Verification

**24 Python checks** cover resource lifecycle, concurrency, ETags, atomic failure, tenant isolation, uniqueness, filters, pagination, validation, memberships, session expiry/revocation, CSRF and host boundaries, persistence, logout and protected exports.

**15 native Chromium workflows** use the actual Keycloak process and HTTP SCIM endpoint: PKCE/state/nonce parameters, administrator/member sign-in, blocked inactive identities, live session revocation, fresh-sign-in recovery, group removal, second-realm isolation, operator changes, evidence downloads, logout, responsive layouts and screenshots.

```sh
.venv/bin/python -m pytest -q
npm --prefix frontend run check
npm --prefix frontend run build
cd frontend
npx playwright install chromium
npm run test:e2e
```

Stop any manual demo run before the browser suite. Its harness starts and gracefully stops its own services. Native viewports: **320 / 390 / 768 / 1440 px**. Browser retries: **0**. The GitHub workflow repeats the Python checks, build and actual Keycloak/Chromium integration on Ubuntu 24.04.

The inspected Python and frontend dependency trees have **0 known vulnerabilities** at the recorded check time. This package audit does not cover every Java/Keycloak component or constitute an independent security assessment. See [verification](docs/VERIFICATION.md), [security boundaries](SECURITY.md), [architecture](docs/ARCHITECTURE.md), [market context](docs/MARKET_FIT.md) and [dependency notices](docs/THIRD_PARTY.md).

## Scope

This is a loopback reference application using synthetic data, SQLite and Keycloak's development H2 database. It is not a hosted workforce identity service. Production deployment, TLS, managed keys, provisioning credential rotation, distributed sessions, an independent security review and actual customer IdP compatibility require separate work. No paid client deployment, compliance certification or commercial outcome is claimed.

MIT for original application code; dependencies retain their licenses. Keycloak, Okta and Microsoft names are third-party trademarks. This project is independent and is not endorsed by them.
