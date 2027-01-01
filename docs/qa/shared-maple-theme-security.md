# Shared MAPLE theme · G5 Security Reviewer

**APPROVE for source integration** of `75e578ae..62684ad9` against [the brief](../briefs/shared-maple-theme.md). No blocking findings in this diff.

Private reports and authenticated Studio views could leak data if branding introduced remote requests or executable markup. The added SVG uses static local artwork. Studio references its own `#brand` symbol. The four Python renderers insert a fixed logo constant without changing data interpolation. No new script, event handler, CSS import or remote asset appeared in production additions.

The extension manifest and permissions are unchanged. Widget styling stays under `maple-bot`. Studio preserves the initially hidden logout button and its ID. The added Playwright evaluations set literal zoom values. The Python guard reads local files using stylesheet basenames.

## Local checks

Pattern scan of added lines for credential assignments, key prefixes, private key headers and URLs with credentials produced the following output.

```text
log -p 75e578ae..62684ad9 0 credential matches
diff 75e578ae 0 credential matches
```

No dependency manifest or lockfile changed. In `apps/maple-web`, `npm audit --offline` printed

```text
found 0 vulnerabilities
```

Offline results cannot establish current advisory coverage. No live advisory lookup was performed and `pip-audit` was unavailable. This verdict covers the source changes only. Browser verification and release checks remain separate.
