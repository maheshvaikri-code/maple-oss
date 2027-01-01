# Studio navigation · G5 security review

**Signed off for the local navigation change since 848702a3.** No open security findings. Scope includes the new browser test. This review covers the change in browser behavior and assumes the existing host enforces authorization on each action.

## Authority and rendering

- Workspace routes come from fixed entries. Directory administration keeps its separate render path. Non-authors get catalog views for Builder, Routes and Graph lab. Infrastructure without fleet access shows connection guidance.
- The ecosystem checks tenant, workspace and role before rendering. Only authors see a writable projected panel. The action list narrows the host panel. No API, credential handling, session persistence or authorization code changed on the server.
- Search compares text locally. Scope values and route labels are escaped, the pending count is a filtered array length and shortcut labels are static. The session page shows the method and origin. No credential is rendered. Review of added lines and the outgoing plan commit found no embedded secrets or unsafe execution paths. The test uses a disposable lab with argument-array process launch.
- **Resolved during review.** A simulated missing component initially selected the first unrelated panel. The focused filter now requires the exact component and shows an unavailable state. All 25 referenced component IDs were present for each workspace role in the local catalog.

## Evidence

Local Playwright with Chrome mounted the updated ecosystem module against synthetic role, tenant and missing-component responses. Output after correction follows.

```text
reviewer demo agents-sdk [ '', 'Agents SDK' ] 0 forms
author other agents-sdk [ 'Could not confirm workspace state. Refresh before continuing.' ] 0 forms
author demo missing [ '', 'Component unavailable' ] 0 forms
```

No dependency manifests or lockfiles changed. The offline audit only covers locally available advisory information. No external queries were made.

```text
$ cd apps/maple-web && npm audit --offline
found 0 vulnerabilities
```
