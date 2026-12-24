# Agent pools · private Mac kit

Project Reviewer accepts P1–P4 for [local evaluation](../briefs/agent-pools.md).
[QA and work history](../qa/agent-pools.md) · [Guide](../agent-pools.md).
Release Manager verified the additive preview 2.3.0.dev0+gf29a873 with
guide and reports through f31cd94. All 48 manifest entries verified.
The pool module matched the frozen revision byte for byte in both the
wheel and source distribution. A fresh environment ran the offline
quickstart from the extracted ZIP.

```text
23 passed in 0.35s
8902b37a4cce97ec0010b01919c7b7bd729dd416d9077ee6fdcf86d00b71b465  dist/MAPLE-pools-f29a873-mac-arm64.zip
fa49183756cbbf4a3d2c6131424ca22841bd86886874b4d2fa89f2d42ff9e1d7  dist/2.3.0.dev0+gf29a873/maple_oss-2.3.0.dev0+gf29a873-py3-none-any.whl
```

The bundled dependency wheels target ARM64 macOS and CPython 3.12 only.
No publication, tag, remote trial or production authorization. The working
README edit is excluded. To retire the preview, drain each pool, reconcile
outstanding effects and resume supervised single workers only after
checking ownership. Preserve original receipts. No schema rollback.
