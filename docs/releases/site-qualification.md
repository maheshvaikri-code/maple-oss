# Three-host qualification kit · local evaluation

Project Reviewer approves S1–S4 for the local synthetic exercise.
[Requirements](../briefs/site-qualification.md) · [QA](../qa/site-qualification.md)
· [Operator guide](../site-qualification.md).

Release Manager verified all 25 manifest entries and checked the tools
and guide against c73aa56. The archive module and Harness drill matched
that revision in the wheel, sdist and source archive. The temporary build
version 2.3.0.dev0+gc73aa56 identifies the additive preview. The working
README edit is excluded. No publication, tag or deployment.

```text
f486a960b85842bf03119c2bb982ecfc7b04b0a41fccbe3d5a3ed896ea452b14  dist/MAPLE-site-c73aa56.zip
b75e4f3e4f33973e8a31978ce46fe2a8dabbf85db3895ec0590872fb5865e418  dist/2.3.0.dev0+gc73aa56/maple_oss-2.3.0.dev0+gc73aa56-py3-none-any.whl
No errors detected in compressed data of dist/MAPLE-site-c73aa56.zip.
```

Retire the optional commands by stopping their use and retaining the
matching software and evidence. Keep any former writer isolated. Do
not remove staging files or archives during rollback. Site access,
independent-host testing, recovery of redundancy, archive power-loss
behavior and the deferred full-rate soak remain outstanding.
