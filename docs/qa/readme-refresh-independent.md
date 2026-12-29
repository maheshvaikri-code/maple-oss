# Independent QA for the README refresh

**G5 QA pass** for the Class L documentation diff `6c9774e4..3dd6407a` on 29 December 2026. Python 3.12.16 and Node v24.24.0. Security review is separate.

## Acceptance checks

1. Both tracked logo files identified as 3276 × 1120 RGBA PNGs. The comparison and attribution remain in the root. The language test verified the translated links and install commands. The doctor reported `"network": false, "ready": true`. Executing the first Python block directly printed `worker Hello, MAPLE!`. The harness matched all five cases including denied approval, budget exhaustion, tool error and wrong output.
2. The root retains the eight planned headings, distinguishes the release baseline from checkout capabilities and points to the Phase 45 results, outstanding release gates and longer runtime recipes. The local link scan resolved paths against the tracked tree, including image sources. It checked heading fragments in both directions with no unresolved targets. All nine READMEs contain flowcharts and sequences. Chrome via Playwright with requests blocked rendered the Mermaid blocks extracted from the changed Markdown using cached Mermaid 11.12.2.

   ```text
   guides 10 local links 447 incoming anchors 32 total fragments 121 diagrams 29
   29 SVGs rendered
   ```

3. Ran each companion's first shell block from the root with synthetic data. Output excerpts follow. For the adapter demo, pytest used the same options as the regression command below.

| Guide | Observed output |
| --- | --- |
| Launch | `Ready to run full test suite: YES` and `ALL IMPORTS SUCCESSFUL!` |
| Examples | `{worker,requester}` and `{submit,status,work}` |
| Demo | `3 passed in 0.01s` |
| Demo package | `'maple_available': True` and `'status': 'live_measurement'` |
| Bot | `Returns policy: You can return unused items within 30 days.` |
| Web | `@maple/web 0.2.0-dev.0 >=22 npm run build && node serve.mjs` |
| n8n | `5 Research Request`, `6 Daily Content Schedule`, `10 Customer Support Request` |
| n8n detailed | `Publish to CMS 3`, `General Support Agent 2`, `Quality Assurance Check 3`, `Send Customer Response 2` |

## Focused regression

```sh
python -m pytest -o addopts= -p no:cacheprovider -q tests/test_quickstart_languages.py tests/test_release_workflows.py tests/harness/test_{runner,guardrails}.py tests/adapters/test_crewai_adapter.py
```

```text
........................................................................ [100%]
72 passed in 0.14s
```

pytest-asyncio warned about unset fixture loop scope. No documentation defects found. This offline check excludes external URLs, fresh dependency installation, live services and the full product suite.
