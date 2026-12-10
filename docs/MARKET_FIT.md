# Market context, not a promise of earnings

Read-only Upwork research on 2026-12-10 found actual requests for corporate identity integrations and ongoing migration work. The purpose of this project is to add a distinct identity/provisioning engineering example to the existing portfolio, rather than reuse its cost-analysis or workflow applications.

| Observed posting | Posted terms and scope |
| --- | --- |
| [OKTA Integration Specialist](https://www.upwork.com/jobs/~022122006388339538893?utm_campaign=LLM_chatgpt_MCP_jobpost&utm_content=jobpost&utm_medium=LLM&utm_source=chatgpt) | 25–40 USD/hour; 20–50 proposals; asks for SAML/OIDC, SCIM lifecycle integration and Okta-specific experience |
| [Okta Identity Consultant](https://www.upwork.com/jobs/~022103160738595940669?utm_campaign=LLM_chatgpt_MCP_jobpost&utm_content=jobpost&utm_medium=LLM&utm_source=chatgpt) | 20–85 USD/hour; 20–50 proposals; an identity health check, with provisioning explicitly deferred to a later phase |
| [Experienced Okta Engineer for Ongoing Migration](https://www.upwork.com/jobs/~022113782361166709559?utm_campaign=LLM_chatgpt_MCP_jobpost&utm_content=jobpost&utm_medium=LLM&utm_source=chatgpt) | No rate returned; fewer than 5 proposals in the snapshot; an older post with a hire recorded, not evidence of a currently open low-competition opportunity |

These are title-keyword samples with verified client payment and newest-first sorting, not a census of demand or qualified providers. Searches whose titles contained SCIM or SAML returned no matches under those criteria; this does not establish absence of such work in other titles. Proposal counts are application tiers, not the number of available specialists. High demand, provider scarcity, expected contract value and probable earnings for this user were **not established**.

DirectoryGate demonstrates a smaller, independently tested slice: actual local Keycloak OIDC sign-in, a documented SCIM subset, directory-scoped resource management and application-session revocation. It does not demonstrate paid Okta work, a real Entra tenant integration, SAML, formal certification, production deployment or the full scope of any referenced job.

Defensible positioning: “Built and tested a local identity lifecycle application against a real Keycloak provider, with conditional SCIM subset writes and active-session revocation.” For a client, first establish their IdP, exact SCIM behavior, claim/subject mapping, lifecycle ownership, MFA/logout expectations, production access constraints and acceptance tests. A reference repository does not substitute for that provider-specific validation.

Technical sources: [Keycloak OpenJDK setup](https://www.keycloak.org/getting-started/getting-started-zip), [realm import behavior](https://www.keycloak.org/server/importExport), [Authlib Starlette OIDC client](https://docs.authlib.org/en/v1.7.0/oauth2/client/web/starlette.html), [RFC 7643](https://www.rfc-editor.org/rfc/rfc7643), [RFC 7644](https://www.rfc-editor.org/rfc/rfc7644). These guide implementation; the verification document distinguishes documentation review from actual tests.
