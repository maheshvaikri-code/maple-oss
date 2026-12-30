# Independent Workspace QA · Phase 49

**G5 QA passed at `8bb8d9df` on 30 December 2026.** The initial check returned to G3 for duplicate work after an interrupted response. Candidate `fea7e6c8..b250b192`, 29 December 2026. Security has a separate report.

## Interrupted request

Start with an empty author account in Chrome against the two-process enterprise lab. In Playwright intercept the first work request with `await page.route('**/work', async route => { await route.fetch(); await route.abort() }, {times: 1})`. This allows the gateway to commit before the browser loses the response. Enter “Can I return an order?” and press Enter. Follow the refresh instruction. The original text is still in the composer. Press Enter again. The observed output was

```text
Couldn’t confirm the latest state. Refresh before continuing.
after refresh Can I return an order? 1 of 1 conversation Workspace refreshed.
after retry 2 of 2 conversations
```

The retry creates a second conversation and repeats work against the tenant's limited budget. Commit `cf43023c` reconciles the committed result during refresh and adds browser regression coverage.

## Other checks

| Brief | Evidence | Result |
|---|---|---|
| 1 | Identity and enterprise tests exercise signed synthetic claims, callback races, expiry, revocation, roles and isolation. Chrome used key mode. | Passed including the additional in-flight revocation checks after correction. |
| 2 | Chrome author and reviewer on separate processes, prior-turn search, inbox, archive and restore. Gateway tests include restart and competing decisions. | Passed |
| 3 | Agent and gateway tests exercise real local MCP discovery, denial, attachment replay, grounding, budget refusal and fencing. | Passed after the browser fix |
| 4 | Keyboard actions, reduced motion, failed refresh with draft recovery, filtered agent results and two Studio writers. Inspected light and dark Workspace and Studio captures at 1440, 1280, 640 and 360 pixels. Also inspected a 200% CSS zoom capture. | Passed sampled layouts. No screen reader session. |

An independent browser import of the served SDK submitted UTF-8 documents with two-byte characters, long questions and matching thread and run ID lengths. Only six valid operations appeared. An unsupported path rejected, as did requests with an aborted signal or closed client. On logout keyboard focus returned to the key field.

```text
  mode: false,
  empty: 0,
  doc4097: 400,
  doc4096: 'accepted',
  doc4095: 'accepted',
  q499: 'accepted',
  q500: 'accepted',
  q501: 400,
  id63: 'accepted',
  id64: 'accepted',
  id65: 400,
  invalid: 'Error',
  abort: 'AbortError',
  count: 6,
  closed: 'AbortError'
}
zoom [ 1280, 1280, 'subject' ]
after logout focus key
```

## Regression evidence

Chrome 159.0.8154.113, repository Playwright, Python 3.12. Initial focused run and `node apps/maple-web/tests/workspace-enterprise.mjs` on the candidate

```text
26 design references verified
26 passed in 4.44s
Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.
```

The broader run overlapped new SSO tests in the working tree (`1 failed, 165 passed, 6 skipped in 7.44s`, expected 403 and received 200). A partial test export lacked the maple package and assets. Repeated on a complete isolated git archive of b250b192 with a disposable PostgreSQL cluster, MAPLE_TEST_POSTGRES=1 and `python -m pytest -o addopts= -q -p no:cacheprovider tests/test_workspace*.py`

```text
172 passed in 8.14s
```

The original candidate's tests exclude the new revocation case. Both issues were rechecked below.

## Final verification

Repeated the isolated Workspace suite at `cf43023c` (`172 passed in 8.35s`) and again on the complete archive of `8bb8d9df` with a fresh local disposable cluster. The final tests include revoked sessions before dispatch and after specialist work, incompatible login modes, conflicting subject assignments and a matching peer. Repeated the SDK probe with identical results and inspected the new Playwright 1.61.1 Chrome captures. The updated browser suite covers Studio reader refresh, stale policy recovery, file retention, inactive drafts and response loss. The independent interrupted-request reproduction now finds an empty composer and exactly one conversation after pressing Enter again.

```text
Couldn’t confirm the latest state. Refresh before continuing.
after refresh  1 of 1 conversation Workspace refreshed.
after retry 1 of 1 conversation
172 passed in 9.39s
Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.
```

QA sign-off covers the Workspace tests and local browser scope. Repository-wide checks and security sign-off are separate.
