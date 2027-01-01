# Independent G5 QA · Studio agent builder

QA Engineer · 2026-12-31 · local candidate `8f4063ab..a84cfb18` · macOS, Python 3.12.16 and Chrome

**Pass for the tested offline builder.** Security sign-off is separate. No defects reproduced in the checks below.

| Brief | Verification | Result |
|---|---|---|
| 1 | Edited instructions, knowledge, reference, refusal and byte limits. Exercised lookup precedence, guard refusal, output cutoff and malformed settings. | Pass |
| 2 | Added and removed cases by keyboard and pointer. Previewed an incorrect warranty assertion, corrected it and previewed again. Confirmed saved version and evidence remained unchanged during edits. | Pass |
| 3 | Checked failed suite followed by successful single test, missing evidence after save, review invalidation and stage, submit and promote refusal. Exercised legacy fleet tests. | Pass |
| 4 | Checked stale revisions, insufficient quota before execution, reviewer redaction, restore and clone. Inspected 24 screenshots covering definition, mismatch and qualified states in both themes at 390, 1280, 1440 and 1280 with 200% CSS zoom. | Pass |

The browser ran with reduced motion and checked keyboard focus on the case heading. Recovery covered correcting a failed assertion. I did not inject a network outage or test a screen reader.

## Local execution

```text
$ python -m tools.design_references
26 design references verified
$ python -m pytest -q tests/test_studio_builder*.py
============================== 39 passed in 3.39s ==============================
$ python -m pytest -q --no-cov tests/test_studio*{fleet,builder}*.py
============================== 76 passed in 4.03s ==============================
$ node apps/maple-web/tests/studio-agent-builder.mjs
Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile
```

The second Python run includes the first 39 tests. An independent in-memory sweep of validate() used the builder runtime fixture at one below, exactly at and one above each maximum for instructions, reference, input, output, case name, topic, assertion, term count, case count and term length. Only the above-limit inputs were rejected. Separate probes rejected NUL, DEL, U+0085 and U+009F in references.

```text
30 upper boundary probes passed
```
