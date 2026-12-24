# Distribution review · 97c1680

The owner selected Apache-2.0 for MAPLE across the repository. The root
[license](../../LICENSE) matches the [official text](https://www.apache.org/licenses/LICENSE-2.0.txt)
with SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`.
[NOTICE](../../NOTICE) preserves the original credit. The independently
packaged n8n project carries byte-identical copies.

The [checks](../qa/apache-adoption.md) cover local artifacts only. Test builds
retain the original version numbers. Do not reuse previously published
versions. Existing tags, agreements, external registries and earlier kits
were left untouched. Review any external contributor rights and applicable
agreements before publication. Repository authorship is evidence of credit,
not proof of title.

For the next release, build from a fresh checkout with a new version.
Inspect both Python archives and the npm tarball, then rebuild any offline
kits containing earlier wheels. Keep the project file-based license field
while legacy build backends are supported. The current setuptools warns
that this field and the corresponding classifier are deprecated. Plan a
metadata migration with the Python support policy and release test update.
