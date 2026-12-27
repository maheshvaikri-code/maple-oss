# Independent G5 QA — Management Studio

**Targeted QA passed at f30433b.** Initial range 824ab76..85cf50b.
The coordinator owns full regression and the security reviewer signs separately.
Used the local lab environment, system Chrome, Node 24 and Python 3.12.

## Acceptance evidence

| Brief | Executed checks | Result |
|---|---|---|
| 1, 4 | Design reference and workflow tests, both design browser suites | Passed for the surfaces listed below. |
| 2 | Disposable PostgreSQL, two workspaces, staged workflow, live registrations, aggregate download | Correct workspace and stage data. No private payload in the projection or downloaded JSON. |
| 3 | Author rule draft, offboarding, submit conflict and retry, independent approval, stale proposal rejection | Correct new rule and subject removal. Wrong confirmation, wrong role and replay refused. |
| 4 | Chrome with both themes, narrow and desktop viewports, CSS zoom, keyboard, reduced motion, delayed, empty, partial and failed data | Passed. The Studio run omitted optional screenshot writes to expose timing issues. |
| 5 | Owner, role and tenant mismatch, invalid headers and bodies, local request monitoring, error redaction | Passed for the exercised paths. |

Spot-checked existing synthetic screenshots of Studio and Enterprise in narrow
dark mode and Observe in narrow light mode. The Observe full-page capture
repeated its top section. A fresh 375px Chrome DOM check returned
`[ 1, 1, 1941 ]` for header count, overview heading occurrences and scroll
height. This appears confined to capture. No screen reader session conducted.

## Findings and recheck

With screenshot output disabled, the first Studio run stopped at the theme
assertion with `'light' !== 'dark'`. The test now waits for the theme update.
During editing the new integer regression initially returned
`E       At index 0 diff: 200 != 422`. Rechecked both fixes at f30433b.
The Web suite requires the application working directory for deploy.mjs.

## Local test excerpts

Ran `python -m pytest -o addopts= -q tests/{test_management_studio,test_design_references,test_gate_workflows,durable/test_studio_data}.py -rs`
and `node apps/maple-web/tests/management-studio.mjs`. Pytest also warned
about the unset asyncio fixture loop scope.

~~~text
12 passed in 0.60s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
~~~

Ran `node tests/design-core.mjs` and `node tests/design-web.mjs` from
the Web app or with its path prefixed for the core suite. Neither suite's
target surfaces changed in the Studio correction.

~~~text
index.html#token=sample light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
observe light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
operations light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
admin light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
console light/dark, 1280/1440/375, 200% CSS zoom, reduced motion, keyboard
supplier-observe light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
widget light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
platform light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
enterprise light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
network light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
live light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
popup light/dark, 1280/1440/375, 200% CSS zoom, keyboard, reduced motion
~~~

## Additional boundary checks

Extended the disposable Studio lab via Registry, PolicyChanges and
DurableClient. Columns show inserted registration count, visible registrations,
visible proposals and visible runs. Inserted proposal count matched registration
count and runs numbered 49, 50 and 51 respectively.

~~~text
99 99 99 49
100 100 100 50
101 100 100 50
~~~

Posted whitespace-padded snapshot requests around one MiB and exercised
integer responses at the browser precision boundary. A full oversize upload
hit `BrokenPipeError: [Errno 32] Broken pipe` while writing because the server
rejects the declared size before consuming the body. Sending just the
oversize declaration confirmed HTTP 400.

~~~text
1048575 200
1048576 200
declared length 1048577 400
9007199254740991 200
9007199254740992 422
9007199254740993 422
~~~

## Final browser sign-off — ac94dc8

**PASS.** I reran all three Playwright suites without optional captures at
0fc7aae (same code as f73b308). Each exited 0. The only subsequent changes
through ac94dc8 affect screenshot tests. I checked the coordinator's final
capture run and independently exercised the corrected capture helper in Chrome.

The first 70 rows of 20 Web and 12 core images repeated 87 pixels above the
bottom. A shorter 768px viewport moved the issue to row 681. Padding the
native Chrome window preserved the emulated viewport. On a 1,999px gradient,
I checked rows 0, 812, 813 and 899 at three scroll positions and confirmed
the helper restored scroll position 123. Each tuple records scroll offset,
viewport and image heights, then red-channel samples.

~~~text
375 [[0,900,900,254,151,151,140],[900,900,900,140,36,36,25],[1099,900,900,115,11,11,0]] 123
1280 [[0,900,900,254,151,151,140],[900,900,900,140,36,36,25],[1099,900,900,115,11,11,0]] 123
1440 [[0,900,900,254,151,151,140],[900,900,900,140,36,36,25],[1099,900,900,115,11,11,0]] 123
~~~

Final capture log excerpt and independent pixel scan (folder, PNG count,
repeated non-flat header count, matches) follow. Narrow Enterprise, Observe
and Studio spot checks also showed the expected content.

~~~text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
wfit 124 0 []
cfit 66 0 []
sfit 13 0 []
~~~
