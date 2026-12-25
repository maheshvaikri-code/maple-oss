# Independent business reader reviews

[Qualification](../qa/connect-phase5.md) · [Decision](../adr/207-connect-business.md)

The CISO and Head of Data co-signed ADR 207 for the private synthetic trial. Compliance passed 3c49ac7 within that boundary. No security exception. The operator owns audit retention and deletion under ADR 202. Reopen by 2027-01-25 or before any live use.

Code review passed 33665bc with one minor routing question. The fixed Mailchimp authority matches the [documented API root](https://mailchimp.com/developer/marketing/api-concepts/api-structure/) and [quick start](https://mailchimp.com/developer/marketing/guides/quick-start/). Confirm routing with an authorized account before live use. The guide flags legacy commerce access constraints.

Independent QA passed 33665bc and reported 736 passing Connect tests. In addition to the repository tests, QA checked an isolated installation, malformed responses, alias and component limits and mismatched identifiers. Business Central environment and company, commercetools project and Ecwid store depend on the configured path and credential scope. Require the operator to verify those scopes before approval. Approval callbacks should reject unknown aliases before credential lookup.

Security found no apparent secrets in the targeted diff and history scan. A synthetic Basic credential was the only candidate. No dependency changes. The reviewer initially held sign-off for audit evidence, then independently confirmed the 13-package base closure and reran the offline audit. Security approved 3c49ac7. That commit only changes documentation and a reference in a docstring. See the QA record for the exact wheel and final reruns.
