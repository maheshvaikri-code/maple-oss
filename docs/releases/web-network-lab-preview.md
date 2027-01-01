# Web Network · private development record

[Scope review](../reviews/web-network-lab-scope.md) approved entry for private development. [QA](../qa/web-network-lab.md) records the local runs and limits. [Launch instructions](../../apps/maple-web/NETWORK-LAB.md) use an ordinary POSIX account, a disposable browser profile and a private terminal.

- Existing SDK versions and exports remain unchanged. The private engine and Studio launcher stay in the checkout.
- A rollback in this lab changes future synthetic team selections. Existing jobs retain the original version. A job with unknown effects cannot be reclaimed.
- End the session with Return at the launcher. Its temporary host journals disappear. Browser storage and downloaded events have separate lifetimes. Keep the profile private and dispose of the synthetic data according to local policy.
- To withdraw the feature, stop the launcher and use the previous checkout. No shared database migration or extension permission change was introduced.

No public release, deployment or external trust has been approved. Production work would need its own threat model, hardware and browser matrix, durable recovery policy, real identity provisioning, operator monitoring and separate authorization. The Web Fleet Firefox gate remains outstanding.
