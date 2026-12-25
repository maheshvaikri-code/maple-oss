# Private policy desk handoff · 25 December 2026

- [x] Project Reviewer passed local G6 entry at 0f1d5f5 after independent hash verification. [Review](../reviews/web-live.md) and [test evidence](../qa/web-live.md) cover the signed 6e59ece preview. Later changes are documentation only.
- [x] Verify the local launcher against the signed snapshot. The pinned HTTPS response for the running desk matched the signed live.html byte for byte.
- [x] Retain the public pin outside the site. Check the three delivery digests against the QA record. The SDK and site archives exclude private signing material.
- [x] Keep the environment disposable. Close the private Chrome window or interrupt the launcher to stop. The previous offline site still verifies.
- [x] Restrict handoff to local use. No public release, partner access or production deployment.

## Restart from the checkout

From apps/maple-web with the existing build and dependencies, run

```sh
kit=dist/live-preview-6e59ece
(cd "$kit" && shasum -a 256 -c SHA256SUMS) &&
  npm run lab -- "$kit/site" --public "$kit/public.pem" --open --qwen
```

Omit --qwen for policy reads alone. See the [operator guide](../../apps/maple-web/NETWORKS.md#private-https-policy-desk) for a fresh build. The signed site archive needs the checkout launcher for connected operation.
