# Independent distribution and provenance review

G5 · 2026-12-24 · Enterprise and startup profiles active.
Reviewed the tracked snapshot based on 4a18029. The staged diff digest
from `git diff --cached | shasum -a 256` was

```text
0575384a3e617917fa29d1caf04436c4044f1326368df68a6443578b4e0dc524  -
```

## Compliance review

No conflicting first-party terms found. The legacy terms search returned 185 files at the baseline.
The sole remaining tracked match is the generic dependency review rule
in `.Doctrine/standards/dependency-policy.md`. The historical ADR and brief
still describe the earlier decision. COMMERCIAL_LICENSE.md preserves
existing agreements and refers readers to the terms supplied with older
versions. No dependency or personal data processing changes found.

Local provenance signals from `git shortlog -sn HEAD` were

```text
   705	Mahesh VAIKRI
   165	Mahesh Vaikri
    70	maheshvaikri
    10	Mahesh Vaijainthymala Krishnamoorthy
```

NOTICE retains the credited name and year. The commit trailers sampled by
search showed Claude co-author credits. Repository records alone cannot
establish ownership or the terms of private agreements. This review covers
distribution consistency only.

## QA evidence

In a temporary tracked-file copy with Python 3.12.16, the initial
`python -m build --no-isolation` failed with
`ModuleNotFoundError: No module named 'setuptools'`. Exposing cached
setuptools 84.2.1 and wheel 0.48.0 through PYTHONPATH resolved this.
Output excerpts from `python tools/check_license_headers.py`,
`python -m pytest -q tests/test_license_distribution.py -o addopts=''`,
`npm pack --offline --ignore-scripts --silent --pack-destination ..`
inside n8n-integration and the Python build follow.

```text
All 144 files have proper license headers
1 passed in 0.01s
maple-n8n-nodes-maple-1.1.1.tgz
Successfully built maple_oss-2.2.0.tar.gz and maple_oss-2.2.0-py3-none-any.whl
```

Python zipfile and tarfile checks asserted byte equality of both files
against their root counterparts. Archive inspection output included

```text
['maple_oss-2.2.0.dist-info/licenses/LICENSE']
['maple_oss-2.2.0.dist-info/licenses/NOTICE']
maple_oss-2.2.0.dist-info/METADATA ['Classifier: License :: OSI Approved :: Apache Software License']
['maple_oss-2.2.0/LICENSE']
['maple_oss-2.2.0/NOTICE']
maple_oss-2.2.0/PKG-INFO ['Classifier: License :: OSI Approved :: Apache Software License']
['package/LICENSE']
['package/NOTICE']
package/package.json ['"license": "Apache-2.0",']
```

Appending one newline to the npm NOTICE only in the temporary copy
correctly caused the same regression test to reject the divergence.

```text
tests/test_license_distribution.py:24: AssertionError
=========================== short test summary info ============================
FAILED tests/test_license_distribution.py::test_distribution_terms_match - As...
1 failed in 0.02s
```

**Verdict** — Pass for the scoped distribution and attribution checks.
Full regression and security results are separate. No publishing performed.
