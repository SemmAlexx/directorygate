# Roster 1.0 — released scope

## Delivered product

A local identity lifecycle workspace with actual Keycloak sign-in, scoped SCIM provisioning and immediate application-session revocation.

This release completes the documented local workflow below. Version 1.0 identifies this declared scope, not unlimited features or production certification.

- Start the actual local Keycloak process and choose a synthetic organization.
- Sign in through OIDC authorization code + PKCE using a generated local identity.
- Change access through the operator UI or the bundled SCIM HTTP client.
- Verify that deactivation or required-group removal revokes the existing application session.

## Installation and delivery

- Original application and backend, committed dependency locks, readable source and MIT application license.
- Prerequisite check, explicit installation/production build and local launch through `node scripts/product.mjs`.
- [User guide](USER_GUIDE.md), persistence/recovery notes, security boundary and architecture.
- Public release walkthrough using actual screenshots and a real local recording. No hosted backend is implied by that page.
- Source release archive with generated credentials, private workspaces, models, SDKs, node_modules, database files and build caches excluded.

## Acceptance and limits

The verification record documents 24 Python checks and 15 native Keycloak/Chromium workflows. Read [the actual record](VERIFICATION.md) for native/CI differences, bounded fixtures and retained limitations. Automated checks are not an independent audit or a guarantee for all possible inputs.

Documented SCIM subset, two synthetic realms and development H2/SQLite stores. No full SCIM certification, SAML, external IdP compatibility, global provider logout or hosted identity-service claim.

Original self-initiated portfolio work developed with AI assistance. All public example data is synthetic; customer contracts, revenue and external deployment are not fabricated.

## Current 1.2 release

**Roster 1.2.0** uses a distinct working interface: People directory: intersecting filters, inline identity details and actual session revocation. Current captures come from the actual local application. [Paired design QA](../design-qa.md) and [implementation CI](https://github.com/SemmAlexx/roster/actions/runs/48813152557) record the observations; the original verification below remains historical evidence. The retained 1.0 video shows the earlier name/interface.

24 domain/contract checks and 16 browser scenarios passed on the implementation commit. Documented SCIM subset, two synthetic realms and development H2/SQLite stores. No full SCIM certification, SAML, external IdP compatibility, global provider logout or hosted identity-service claim.
