# Studio navigation · Independent G5 QA

QA Engineer · local working tree since 848702a3 · disposable PostgreSQL lab, Chrome and repository Playwright. The corrected studio.js blob was 7566ef5dbe15956e730351a5dd72736931eee45a.

## Result

Pass for the tested navigation scope. Security review is separate. No screen reader or real cloud testing was performed.

The navigation run checked 10 groups, 59 destinations in each workspace role, current-page markers, keyboard search, no matches, mobile Escape focus return, reduced motion, theme changes and layout. I inspected both themes at 1440, 1280, 640 and 390 pixels and Organizations at 200% CSS zoom. The organization screen showed northstar and procurement with a separate administrator requirement. A 1,000-emoji query followed by Enter kept focus on the input and left Overview intact.

Original and corrected runs of `node apps/maple-web/tests/studio-navigation.mjs` emitted

```text
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
```

Before the lease correction, `node apps/maple-web/tests/management-studio.mjs` emitted

```text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
```

Independent browser probes printed the viewport width, mobile toggle visibility and document width, followed by search persistence on Authentication across refresh, aborted snapshot and retry. The last number counts retry controls.

```text
879 true 879
880 true 880
881 false 881
320 true 320
after refresh ret Authentication
after error ret Authentication 1
after retry ret Authentication 0
```

## Regression found and verified

Running Agents initially allowed selecting All, showing three expired registrations under the active-lease description. After correction, the lease selector stays locked, searching for expired Elm returns zero results, clearing restores only active records, and the Agents shortcut restores all records and enables filtering. The navigation suite now checks the locked scope and reset behavior. The independent retest printed

```text
locked true 4 of 7 agents
expired search 0 of 7 agents
cleared Active 4 of 7 agents
all true 7 of 7 agents
```
