# G5 security review · NATS agent construction

Security Reviewer · 2026-12-22 · [Plan](../plans/nats-agent-construction.md)

## Verdict

**Pass for the construction change after remediation.** The initial review
found URL userinfo in refusal messages and connection diagnostics. I
rechecked the updated staged diff. Display URLs strip userinfo, the
connection callback logs the error class, and cluster information and
registry metadata use sanitized endpoints. Treat the original configuration
and the exception's raw broker_url attribute as sensitive. The display
helper covers userinfo only. Keep secrets out of URL paths and queries.

## Construction boundary

The existing configuration selects the destination. The factory preserves
the supplied server for mixed-case schemes. The preflight checks the same
three policy flags as the post-construction check. It refuses unsupported
controls before loop allocation and preserves missing-driver precedence.
No new parser, shell, file operation, TLS override or dependency was added.

A pattern scan for common key formats, private key headers and URLs with
passwords found zero staged matches and zero outgoing commits at review.
Tracked matches were two example.test fixtures and the AWS example key.

## Local verification

```text
Before remediation
$ python -m pytest -o addopts= -q tests/broker/test_nats_agent_construction.py --tb=no
4 failed, 3 passed in 0.03s

After remediation
$ python -m pytest -o addopts= -q tests/broker/test_nats_agent_construction.py --tb=no
7 passed in 0.03s
```

## Dependency audit

The full Python 3.9 verification environment includes packaging tools,
development tools and optional integrations. No finding names nats-py
or a direct core requirement. The findings below remain open for a
separate environment refresh. Upgrade pip and setuptools on a supported
interpreter, refresh black, filelock, pytest, anyio, requests and urllib3
to patched versions, then repeat the audit before release. This review
does not approve release of the audited environment.

```text
$ pip-audit --path /tmp/maple-oss-check-27461/lib/python3.9/site-packages --progress-spinner off
/private/tmp/maple-g5audit-27461/lib/python3.9/site-packages/urllib3/__init__.py:35: NotOpenSSLWarning: urllib3 v2 only supports OpenSSL 1.1.1+, currently the 'ssl' module is compiled with 'LibreSSL 2.8.3'. See: https://github.com/urllib3/urllib3/issues/3020
  warnings.warn(
Found 55 known vulnerabilities in 8 packages
Name       Version ID                  Fix Versions
---------- ------- ------------------- ------------
anyio      4.12.1  PYSEC-2026-4025     4.14.2
anyio      4.12.1  PYSEC-2026-4024     4.14.2
black      25.11.0 PYSEC-2026-2121     26.3.1
black      25.11.0 PYSEC-2026-2120     26.3.0
black      25.11.0 GHSA-cg8m-r9f2-5wm2 26.10.1
filelock   3.19.1  PYSEC-2026-1375     3.20.1
filelock   3.19.1  PYSEC-2026-1374     3.20.3
filelock   3.19.1  GHSA-8mx5-7m5m-r77g 4.2.1
filelock   3.19.1  GHSA-69hj-f68j-2879 4.2.1
filelock   3.19.1  GHSA-v72p-9mx4-gh3c 4.3.0
filelock   3.19.1  GHSA-qg3h-xpfc-449f 4.3.0
filelock   3.19.1  GHSA-qhq2-c99f-cqjv 4.3.0
filelock   3.19.1  GHSA-q5j8-xrw5-8mhf 4.3.0
filelock   3.19.1  GHSA-jw9g-h6rh-jp8v 4.3.0
filelock   3.19.1  GHSA-x3f4-g3q6-f985 4.3.0
filelock   3.19.1  GHSA-vggp-mrgc-7g8j 4.3.0
filelock   3.19.1  GHSA-f65c-c2qh-wf3m 4.3.0
filelock   3.19.1  GHSA-7mx6-8qvh-pvc4 4.3.0
filelock   3.19.1  GHSA-cx2x-xp53-fq3w 4.3.0
filelock   3.19.1  GHSA-jcqr-c9r9-vgjh 4.3.0
filelock   3.19.1  GHSA-22wc-j8c9-7gxg 4.3.0
filelock   3.19.1  GHSA-6w8w-m5rc-xhvp 4.3.0
filelock   3.19.1  GHSA-j77v-qg7h-37qr 4.3.0
filelock   3.19.1  GHSA-hjx8-83j4-9x3q 4.3.0
filelock   3.19.1  GHSA-c7vg-7rqj-fjhq 4.3.0
filelock   3.19.1  GHSA-fff3-xpx8-wvvv 4.3.0
filelock   3.19.1  GHSA-386w-3w6q-9c53 4.2.12
filelock   3.19.1  GHSA-8gxc-gmm5-cjc4 4.3.0
filelock   3.19.1  GHSA-h4mc-mqxc-5vrm 4.3.0
filelock   3.19.1  GHSA-6hxh-7x44-pwfg 4.3.0
filelock   3.19.1  GHSA-f37p-fqrx-f498 4.3.0
filelock   3.19.1  GHSA-57mc-wxv7-332q 4.3.0
filelock   3.19.1  GHSA-fmp2-7mgr-gp5h 4.3.0
filelock   3.19.1  GHSA-5qxg-3g64-7g62 4.3.0
filelock   3.19.1  GHSA-gqj6-5294-r46r 4.3.0
filelock   3.19.1  GHSA-8f2v-28m2-26xx 4.3.0
pip        21.2.4  PYSEC-2023-228      23.3
pip        21.2.4  PYSEC-2026-196      26.1.2
pip        21.2.4  PYSEC-2026-1795     25.3
pip        21.2.4  PYSEC-2026-1796     26.0
pip        21.2.4  PYSEC-2026-2875     26.1
pip        21.2.4  PYSEC-2026-2876     26.1
pip        21.2.4  PYSEC-2026-3721     26.2
pytest     8.4.2   PYSEC-2026-1845     9.0.3
requests   2.32.5  PYSEC-2026-2275     2.33.0
setuptools 58.0.4  PYSEC-2022-43012    65.5.1
setuptools 58.0.4  PYSEC-2025-49       78.1.1
setuptools 58.0.4  PYSEC-2026-1918     70.0.0
setuptools 58.0.4  PYSEC-2026-3447     83.0.0
setuptools 58.0.4  GHSA-xmj3-9gf7-h52w 84.1.0
urllib3    2.6.3   PYSEC-2026-142      2.7.0
urllib3    2.6.3   PYSEC-2026-141      2.7.0
urllib3    2.6.3   PYSEC-2026-4177     2.8.0
urllib3    2.6.3   PYSEC-2026-4176     2.8.0
urllib3    2.6.3   PYSEC-2026-4175     2.8.0
```
