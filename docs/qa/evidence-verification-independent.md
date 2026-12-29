# Phase 42 independent QA

**G5 QA decision — pass for the local focused scope.** QA Engineer, 2026-12-28. Reviewed `a093d9fd..9733739e` against the brief, frozen plan and ADR 254 on Python 3.12.16 with the staged 2.2.0 pair. No critical, high, medium or low defects observed. The pytest-asyncio plugin warned about its unset default fixture loop scope on both runs.

## Checks and boundaries

1. The statement parsed and reproduced byte for byte as compact sorted JSON. I compared four direct file digests, normalized the lock inventory CLI output and reconstructed the v1 manifest from installation mode, connector declarations and graph serialization. The focused tests also exercised runtime drift, extra files, legal changes, metadata, duplicate paths, symlinks, size limits and RECORD changes.
2. I signed the CLI statement in memory using a separate disposable key and a 64-character run. I submitted it to fresh verifier processes with a changed revision, a shortened run, a 65-character run, a Unicode run and receipts of 0, 127, 129 and 1,000,000 bytes. Every refusal had empty stdout.
3. The real trial required matching controls and three refusals. The workflow test and CI diff place it before installation and upload. Hosted execution, full regression and security sign-off remain separate from this local check.
4. The offline guide describes caller-supplied labels, independent key custody, replay controls, incomplete source comparisons and the limits on certification and release claims. I did not install or extract the submitted pair.

## Captured output

`python -m pytest -o addopts= -p no:cacheprovider -q tests/test_build_subjects.py tests/test_evidence_{signature,statement,trial}.py tests/test_supply_chain_workflow.py` ran twice.

~~~text
151 passed in 0.56s
151 passed in 0.42s
~~~

`python -m tools.evidence_trial $(git rev-parse HEAD) rehearsal-1`

~~~text
{"negative_checks":3,"release_ready":false,"verified":true}
~~~

Independent Python checks using the statement, inventory and verifier CLIs. The receipt rows show case, exit code, stdout and stderr.

~~~text
statement canonical, four file digests matched
valid 0 b'{"release_ready":false,"verified":true}\n' b''
revision 1 b'' b'Evidence verification failed\n'
run 1 b'' b'Evidence verification failed\n'
long 1 b'' b'Evidence verification failed\n'
unicode 1 b'' b'Evidence verification failed\n'
empty 1 b'' b'Evidence verification failed\n'
short 1 b'' b'Evidence verification failed\n'
newline 1 b'' b'Evidence verification failed\n'
large 1 b'' b'Evidence verification failed\n'
inventory and reconstructed v1 manifest matched
~~~
