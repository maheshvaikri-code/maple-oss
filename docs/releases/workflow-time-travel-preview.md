# Workflow Time Travel local preview

- [Scope acceptance](../reviews/workflow-time-travel-scope.md) and [qualification](../qa/workflow-time-travel.md) apply to the trusted synthetic lab only. Code and tests at 563d387c passed the corrected regression. The guide and changelog cover the additive Python API.
- The wheel built under the existing version is for local verification only. Reserve a new minor version for an authorized release and rerun CI against its final commit. No tag, upload, hosting change, SDK change or public deployment.
- Use the [registered workflow guide](../workflow-time-travel.md). A PostgreSQL owner installs the separate travel_v2 schema in a dedicated lab. Never point this at a production database.
- To roll back, stop launching the new client, preserve the journal and its reservations for investigation, and return to the previous checkout at b32fb75f. Existing Studio and procurement profiles require no migration. Do not drop the schema or reset pending keys.
