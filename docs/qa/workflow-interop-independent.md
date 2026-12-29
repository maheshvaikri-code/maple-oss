# Independent G5 QA · Phase 41

**Pass for focused local verification** of `d9fd1d30..ca79e4b0` on macOS with Python 3.12.16 and Node v24.24.0, using the existing Web build. Security, full regression and hosted results are separate.

## Acceptance checks

1. The guide's sample produced a sorted Core fork to price and stock with review as join. The Web output required both predecessors at review. I independently enumerated all subsets of 12 non-self directed edges on four distinct IDs. The only allowed sets were permutations of a chain or a diamond. I tested 15–17 nodes, widths 7–9, ID lengths 57–59 and space-padded inputs of 65,535–65,537 bytes. The upper value of each triple was refused. Empty input, an unknown private field, 60,000 opening brackets and invalid UTF-8 each produced the same exit code, stdout and stderr.
2. The paired runtime checks covered six synthetic cases, including repeated forks, dependency barriers, terminal output and blocked joins after failure. Both suites exercised drift.
3. The original linear regression checks passed. The diff leaves Core, Web SDK sources and the legacy checker unchanged. The hosted Applications workflow invokes `bash tools/check_applications.sh`, which now runs the parity test after npm test. I verified this wiring locally. I confirmed the documentation-only follow-up in `f6eefd2f` names the hosted workflow and script alongside the local commands.

## Observed output

Independent Python enumeration and CLI probes reported

```text
4096 directed graphs, 36 accepted, 0 mismatches
12 boundary checks passed
1 b'' b'Workflow migration failed\n'
1 b'' b'Workflow migration failed\n'
1 b'' b'Workflow migration failed\n'
1 b'' b'Workflow migration failed\n'
```

Focused regression results, excerpted. pytest-asyncio warned that the default fixture loop scope was unset.

```text
$ python -m pytest -q tests/test_workflow_{migrate,parity}.py tests/test_enterprise_delivery.py -k 'workflow or reject_graph or translate_unordered_chain'
======================= 80 passed, 7 deselected in 5.67s =======================
$ python -m tools.workflow_parity
{"cases":6,"failed_branch_blocked":true,"passed":true,"rejected":8}
$ (cd apps/maple-web && node --test tests/workflow-parity.mjs)
✔ reject migration drift even for SDK-valid networks (1.431458ms)
✔ a failed synthetic branch prevents the SDK join (0.559542ms)
✔ Core and Web SDK runs honor the same dependency barriers (193.840958ms)
ℹ tests 3
ℹ suites 0
ℹ pass 3
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 225.676625
```
