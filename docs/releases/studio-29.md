# Studio 29 · Local integration

[User guide](../studio-29.md) · [Scope review](../reviews/studio-29-scope.md) · [Local QA](../qa/studio-29.md)

Unreleased development increment on feat/studio-enterprise-inventory. No SDK version, dependency, migration, hosted service or production authority changes. Keep the private server and its UI assets together. Existing runtime readers need two additional optional read columns for Incidents. The lab supplies them only on its own database. Standard Studio does not enable synthetic submissions.

**Local rehearsal** requires an unprivileged POSIX account, Python with the durable extra and local PostgreSQL tools. Use the Workbench profile to inspect trends, incident evidence and host declarations. Use a separate submissions profile with only synthetic drafts and isolated browser sessions. Confirm the final state and completed nodes after approval. Never use a production credential in a lab.

**Rollback** by ending lab input, closing private sessions and starting the earlier complete checkout at 539a171. This loses in-memory proposals, decisions and lab runs. Keep any required synthetic evidence separately before closing. No production database, production credential, client package or durable scheduler needs rollback.

**Release gates** remain separate. No tag, push, merge, public publication or deployment requested. Require a clean release candidate, current dependency advisories, hosted tests on the exact release commit and explicit authorization for any external release. Native zoom, screen readers, physical devices and production identity custody are outside this local evidence.
