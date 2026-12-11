# Roster · people directory design QA

final result: passed

## Selected visual and paired evidence

The chosen autonomous reference is `docs/design/selected-concept.png`, 1487 × 1058. The same default directory state appears beside the actual application in `comparison-final.jpg` and `comparison-focused.jpg`. Both contain three active synthetic Northstar people and the empty inspector. The workspace has x12/292/1149 columns; the working region starts at y278 versus reference y275. Actual session count and subject/version values are read from the preserved local workspace.

## Design review

The horizontal masthead, narrow book serif wordmark and People heading, mint organization/filter rail, broad people list and right lifecycle inspector replace the previous dark-sidebar/KPI dashboard. Native comparison corrected the serif width, reordered identity mapping/membership columns and fixed a floated legend that displaced the first status filter. The organization is shown as factual text rather than a false organization-switch dropdown. Real status radios and a group selector replace ambiguous decorative filters in the reference. Small spacing/type differences and the retained Refresh directory action are P3. No P0/P1/P2 issue remains in the checked flow.

## Actual identity and lifecycle verification

Signed in through the real local Keycloak authorization flow as Maya. Verified inactive-empty state, administrator-group filtering, combined search and reset, and Alice's actual provisioned ID, OIDC subject, ETag and membership in the inspector. No user data was invented for the screenshots.

Signed into the same native browser as synthetic Alice and successfully made a protected request. Sent a real tenant-scoped SCIM deactivation through the documented local endpoint using the existing private generated provisioning credential. Alice's next protected request showed “Session ended. Sign in again.” Restoring her directory record did not restore the revoked session after reload. Signed back in as Maya, used the UI's explicit confirmation to deactivate Alice, filtered the inactive identity, then confirmed reactivation. The actual event ledger recorded the SCIM revocation of one existing session and the separate operator changes. Passwords, bearer credentials and session cookies were never printed or published.

## Layout, errors and checks

All four application sections passed native checks at 320, 390, 768 and 1440 CSS pixels; the selected person panel also passed at 390. All seventeen combinations fit the page without document overflow; tables scroll inside their own containers. Final browser warning/error logs were empty. Python suite: 24 passed (two upstream deprecation warnings). TypeScript/build passed and npm audit reported zero vulnerabilities. The new intersecting-filter regression and the existing real Keycloak/session/SCIM browser suite run in GitHub CI before release.

## Public materials

The distinct public directory dossier uses actual directory, person, active-member and revoked-session captures. Its event image is explicitly a top crop of the actual longer event ledger. Native browser checks passed four public viewport sizes, loaded images, session-evidence navigation and copied-command confirmation without browser warnings/errors. Historical 1.0 recording is labelled with the previous DirectoryGate name and interface. The generated image is only a labelled design target; it is not used as a product capture.

## Boundary

Two synthetic realms, documented SCIM subset, local Keycloak and development H2/SQLite. Application-session revocation is separate from global identity-provider logout. No external IdP integration, general SCIM certification, SAML or hosted production identity service is claimed.

## CI follow-up

The first 1.2 CI run passed 14/16 browser scenarios, including the new filter intersection. It caught an ambiguous shortened People heading selector and a timing-sensitive reauthentication-form check in the existing login helper. The selector now requests the exact heading; the helper waits for the actual Keycloak form before checking Restart login. All session, SCIM and privacy assertions are retained. Release remains gated on the complete rerun.
