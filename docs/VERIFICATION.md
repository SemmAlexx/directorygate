# Verified behavior and limits

Local verification: Python 3.13.7, Node 26.7.0, npm 11, Keycloak 26.8.2, Temurin JRE 25.0.5.1+2 on Apple Silicon, and actual Chromium. Verification uses only synthetic organizations and users.

| Check | Result |
| --- | --- |
| Python engine / API suite | 24 passed |
| Actual Keycloak + Chromium workflows | 15 passed, 0 retries |
| TypeScript / production build | Passed |
| Responsive layouts | 320, 390, 768, 1440 px; no page overflow |
| Python environment audit | 0 known vulnerabilities in 29 distributions |
| npm full dependency audit | 0 known vulnerabilities |

Python checks verify CRUD, metadata/ETags, atomic PATCH failure, conditional concurrency with one winning writer, tenant-scoped credentials/resources, equality filtering and pagination, duplicate membership handling, subject mapping, session expiry, old-session revocation after reactivation, group deletion, administrator privilege removal, CSRF/host/content/body boundaries, persistence through a second Store instance, logout, safe evidence export and callback state refusal.

The browser suite starts the actual local Keycloak server. It verifies authorization code requests contain S256 PKCE, state and nonce; signs in through Keycloak's real login form; grants member/operator access; deactivates Alice through a separate authenticated SCIM HTTP client; confirms her old cookie is refused; reactivates Alice; confirms the old cookie remains invalid; then performs a fresh successful sign-in. A second scenario proves required-group removal revokes an active session. Other checks cover inactive identities, organization isolation, operator changes, downloads, logout and actual screenshots.

The first repeated-login test encountered Keycloak's password-only reauthentication form. The helper now uses Keycloak's visible Restart login control before selecting the identity; the final complete suite passes without retries. Two upstream transport deprecation warnings are emitted by Authlib/Starlette's current HTTPX integrations; they are not suppressed.

The GitHub workflow runs the same backend and real Keycloak/browser checks on Ubuntu 24.04 with OpenJDK 25. The disposable GitHub-hosted runner uses Playwright's default Chromium launch isolation setting because of the runner's user-namespace restrictions; local runs retain Chromium process isolation. The browser harness gracefully stops its owned application and provider processes.

This is not an independent cryptographic review, a SCIM conformance certification, a test of every OIDC failure mode, or a production load/availability benchmark. Okta, Entra, SAML, MFA policies and cross-application/global provider logout were not implemented or tested. Dependency audits cover the stated Python/npm trees, not all JVM/native components. No production security, real customer deployment or commercial success is inferred from the checks.

## Current 1.2 release

**Roster 1.2.0** uses a distinct working interface: People directory: intersecting filters, inline identity details and actual session revocation. Current captures come from the actual local application. [Paired design QA](../design-qa.md) and [implementation CI](https://github.com/SemmAlexx/roster/actions/runs/48813152557) record the observations; the original verification below remains historical evidence. The retained 1.0 video shows the earlier name/interface.

24 domain/contract checks and 16 browser scenarios passed on the implementation commit. Documented SCIM subset, two synthetic realms and development H2/SQLite stores. No full SCIM certification, SAML, external IdP compatibility, global provider logout or hosted identity-service claim.
