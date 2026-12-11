# Roster 1.0 — user guide

A local identity lifecycle workspace with actual Keycloak sign-in, scoped SCIM provisioning and immediate application-session revocation.

## Install and start

Requirements: Node.js 26.7+ and npm 11+, Python 3.13. Use the source ZIP from the release, or clone the repository. Open a terminal in that project directory.

```sh
node scripts/product.mjs check
node scripts/product.mjs install
node scripts/product.mjs start
```

Open **http://127.0.0.1:8798**. The installer restores the committed dependency locks and builds the original frontend/backend; it does not replace the backend with a browser simulation. First installation needs internet access. No paid provider account or runtime API key is required for the included synthetic examples. The launcher does not install or modify system-wide PostgreSQL/.NET services. Existing occupied ports are refused by the owned stack.

Use PRODUCT_PYTHON to select an installed Python 3.13 executable. The original detailed setup route remains in the root README. Supported/verified operating-system conditions are described in [VERIFICATION.md](VERIFICATION.md).

## Access

Generated synthetic passwords and local provisioning credentials are in .artifacts/runtime/demo-accounts.json. The user guide explains the two-browser revocation walkthrough.

## Complete the workflow

1. Start the actual local Keycloak process and choose a synthetic organization.
2. Sign in through OIDC authorization code + PKCE using a generated local identity.
3. Change access through the operator UI or the bundled SCIM HTTP client.
4. Verify that deactivation or required-group removal revokes the existing application session.

## Stop, keep and recover work

Use Ctrl-C in the terminal that owns the app. After stopping the stack, retain the private .artifacts/runtime configuration and Keycloak data together. Do not publish generated realm credentials, bearer tokens or databases.

Retain private state outside Git and public releases. Do not delete or replace it to fix a startup error. Read the visible error, confirm required versions and free ports, then retry. The launcher never automatically resets a working database. After a crash, follow the existing recovery semantics in the root README and architecture record.

## Release boundary

Documented SCIM subset, two synthetic realms and development H2/SQLite stores. No full SCIM certification, SAML, external IdP compatibility, global provider logout or hosted identity-service claim.

This is an original self-initiated product developed with AI assistance. Public examples are synthetic. No customer deployment, paid contract, customer usage or commercial outcome is claimed.

## Evidence and handover

[24 Python checks and 15 native Keycloak/Chromium workflows](VERIFICATION.md) are described with their actual conditions and limits. The public release walkthrough presents actual captures and a real local recording. It is separate from the locally installed application.

Read [release scope](RELEASE_SCOPE.md), [architecture](ARCHITECTURE.md), the root README and SECURITY.md before adapting the product to other environments. Application code and original synthetic examples use MIT; third-party packages keep their upstream licenses and notices.

## Current 1.2 release

**Roster 1.2.0** uses a distinct working interface: People directory: intersecting filters, inline identity details and actual session revocation. Current captures come from the actual local application. [Paired design QA](../design-qa.md) and [implementation CI](https://github.com/SemmAlexx/roster/actions/runs/48813152557) record the observations; the original verification below remains historical evidence. The retained 1.0 video shows the earlier name/interface.

24 domain/contract checks and 16 browser scenarios passed on the implementation commit. Documented SCIM subset, two synthetic realms and development H2/SQLite stores. No full SCIM certification, SAML, external IdP compatibility, global provider logout or hosted identity-service claim.
