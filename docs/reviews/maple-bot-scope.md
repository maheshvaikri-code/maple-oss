# MAPLE Bot scope review · 24 December 2026

**Project Reviewer decision — approve G6 entry for the local preview.** Reviewed `a064ce5..e069716` against the [brief](../briefs/maple-bot.md) and [plan](../plans/maple-bot.md). This decision covers local use with trusted directories and stable files. It grants no publication approval.

## Acceptance evidence

1. I ran the installed demo with `--ask "What is the returns policy?"`, then piped `pickup hours`, `international shipping` and `/quit` to the sample file. Both runs named the selected source. [QA](../qa/maple-bot.md) also exercised multiple files and interactive prompts.
2. The five quoted lines below match the sample. The second question returned the fallback. [G4](maple-bot.md) closed the missed-passage defect at `5de966f` and QA reproduced the corrected citations. Only documentation changed afterward.
3. I paired the sample with a missing file and captured exit status, stdout and stderr below. QA also checked byte limits, unreadable files and malformed batches. [Security](../qa/maple-bot-security.md) signed off on terminal controls and the file trust boundary.
4. QA measured 1.185 seconds for cached offline installation and first demo on Python 3.12.16. The integration owner reported 48 targeted passes each on Python 3.10.22 and 3.11, clean formatting, lint and strict typing on the five Python files, and the full regression result below. See the [integration report](../qa/maple-bot-integration.md).

```text
Sources: demo.md
[demo.md:1-1]
Returns policy: You can return unused items within 30 days.
Sources: pickup.md
[pickup.md:1-5]
# North Street Books

Pickup hours are 10 am to 6 pm, Monday through Saturday.
Bring your order number to the front desk.
We hold orders for seven days.
No match. Try words from your sources or ask the document owner.
```

```text
2 b'' b'maple-bot: Cannot read a selected file. Check paths and permissions.\n'
```

Integration owner’s result

```text
3342 passed, 15 skipped, 5 subtests passed in 315.04s (0:05:15)
```

## Scope and records

The separate package, sample, tests, guide and unreleased changelog follow [ADR 189](../adr/189-local-bot.md). Core and protocol files are unchanged. No server, model, credentials, persistent logs, agent actions or deferred features entered the diff. The guide explains the passage limit and possible missed matches. No open major findings or waivers. At review start, `git status --short` and `git diff --check a064ce5..e069716` produced no output. The release owner still needs to commit the final records and confirm a clean tree.
