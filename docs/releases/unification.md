# Studio ecosystem local handoff

The [guide](../studio-ecosystem.md) and [qualification report](../qa/unification.md) cover a source checkout through dbcfae10. The approved scope is limited to local authenticated synthetic work. No new package, database migration, production permission, cloud service or dependency is required. The application and CLI share the same host, roles, limits and evidence.

- Verify launch from a private unprivileged account. Keep the launcher output private. Confirm role, tenant, workspace and disposable status before entering synthetic data.
- Inspect the last workspace result after a connection problem. Refresh retains edited fields in the current view only. Leaving the view or closing the tab discards the draft.
- Revert the offline slot to undo staging. End the lab to remove all disposable state. To return to the prior implementation, use the previous checkout at 7e9c7fd1 in a separate worktree. No production rollback is required.
- No tag, push, publication or deployment. A separate release decision, dependency advisory review and environment qualification remain necessary for distribution. The lab is not an installation controller.
