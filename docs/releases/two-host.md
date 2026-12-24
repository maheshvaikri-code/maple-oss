# Private two-host evaluation · 28cd905

Project Reviewer accepts K1–K4 of the [brief](../briefs/two-host.md)
for private evaluation. [Evidence](../qa/two-host.md) covers matching
toolchains, independent logins and replay, authenticated Linux restart,
resource accounting and teardown. The [history](../qa/two-host-history.md)
includes every incomplete attempt. [Open risks](../qa/enterprise-coverage.md)
block enterprise sign-off.

Release Manager verified the additive development build with 38 checked
manifest entries and a fresh offline wheel install. Version stamping was
limited to a clean build copy. Source is archived at 28cd905, with separate
guide and QA documents through f75e9e6. No tag, deployment, publication,
registry verification or release branch. An unrelated README edit remains
outside the build. A pytest-asyncio fixture scope warning remains.

```text
matching wheel, sdist and revision (build version normalized) 135 Python files
site tools and changed tests match frozen revision
MAPLE v2.3.0.dev0+g28cd905
57 passed in 5.77s
0b8de768c576f0855558c1f8178fb6e8f80e78d9c46e282212629435d07946e1  dist/MAPLE-pair-28cd905.zip
d433f025e8da87f0bfb6e8f0f1804f9140ef088647895cb076e2e52724f897a2  dist/2.3.0.dev0+g28cd905/maple_oss-2.3.0.dev0+g28cd905-py3-none-any.whl
No errors detected in compressed data of dist/MAPLE-pair-28cd905.zip.
```

To retire the trial, discontinue the optional tools and retain the
matched evidence and credentials policy. The transient database is gone.
Use the previous c73aa56 kit only for its documented PostgreSQL 17
exercise. Never roll back a live authority from an unreconciled snapshot.
