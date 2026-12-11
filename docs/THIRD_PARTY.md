# Third-party components and source provenance

Original Roster code, protocol subset, CSS/React interface, scripts, tests, synthetic identity definitions, documentation and screenshots are MIT. No private V5, trading, ScrapeFlow or customer source/data is included. Reusable original portfolio setup patterns were used for local tooling and test configuration.

Python and frontend dependencies are fetched at setup, not vendored. Their inspected declarations are recorded in `python-dependencies.json` (29 distributions, including installer tooling) and `frontend-dependencies.json` (53 lockfile entries including optional platforms). All have a resolved license identification. ItsDangerous's BSD-3-Clause license was identified from its installed three-clause license file, since package metadata gives only a generic BSD classifier.

Notable separate licenses include certifi and Lightning CSS **MPL-2.0**, cryptography and other packages' declared alternative/permissive licenses, Authlib/JOSE dependencies' upstream licenses, and the normal React/Vite/TypeScript/Playwright licenses. The repository MIT license does not relicense those packages. Preserve upstream notices when redistributing installed dependencies or compiled bundles.

The optional bootstrap downloads official **Keycloak 26.8.2** (Apache-2.0 with separately licensed dependencies) and **Eclipse Temurin OpenJDK/JRE 25** (GPLv2 with Classpath Exception and bundled notices) into ignored private tooling directories. No Java, Keycloak or third-party binary is committed or included in the source ZIP. Their upstream license/notice files remain with the extracted tools. Keycloak's development database and generated realm files are private runtime data, not redistributable demo assets.

References: [Keycloak](https://github.com/keycloak/keycloak), [Eclipse Temurin](https://adoptium.net/), [Authlib](https://github.com/authlib/authlib), [RFC 7643](https://www.rfc-editor.org/rfc/rfc7643), [RFC 7644](https://www.rfc-editor.org/rfc/rfc7644). Protocol behavior was independently implemented from the referenced standards and is explicitly bounded in SCIM_SUPPORT.md; no standards text or upstream implementation is copied as original application code.

All screenshots were captured from the running synthetic local setup. Keycloak and other vendor trademarks are used descriptively and do not imply certification, partnership or endorsement.

The generated concept in `docs/design/selected-concept.png` is a labelled design reference. Paired design comparisons combine that reference with actual browser captures. Public walkthrough and `docs/images/` use actual synthetic application captures; the reference is never presented as a running-product screenshot. Font stacks reference system fonts without bundling font files. The 1.2 redesign adds no dependency or third-party binary.

## Current 1.2 presentation

Current product screenshots are actual captures of original synthetic local workflows. Generated images under docs/design are labelled visual targets and are not product screenshots or browser evidence. System fonts are not redistributed. Locked dependency versions remain unchanged relative to the previous main release. Original dependency licenses and notices remain applicable.
