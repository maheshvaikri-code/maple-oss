# Report theme verification

The four rendered documents use inline Studio artwork and the shared system theme. Chrome ran through the Playwright installed in apps/maple-web against generated Python fixtures. The Connect console used an intercepted same-origin snapshot with a synthetic operator. No external service was contacted.

Light and dark captures at 1280, 1440, 390 and 640 CSS pixels used reduced motion. The 640 width approximates 200% reflow on a 1280 display. This was a viewport check, not browser zoom. Screenshot inspection caught an SVG selector shrinking the Connect metric icons. Lowering its specificity restored the icon sizing. Rechecked the full matrix and inspected the narrow dark snapshot.

Keyboard checks covered visible initial focus, search reset, Escape from the policy dialog and return to the invoking button. A simulated 503 hid the previous snapshot. Refresh recovered first to an empty registry and then to a populated registry. No real policy was changed. Screen readers and production authentication were outside this check.

```text
python -m tools.design_references
26 design references verified
python -m pytest -o addopts= -q tests/test_report_theme.py tests/test_interface_brand.py::test_offline_report_brand tests/connect/test_{admin_dashboard,console_ui}.py tests/observe/test_dashboard.py tests/operations/test_health_report.py
................................                                         [100%]
32 passed in 0.04s
```

Black, mypy with silent imported modules and the local Chrome harness reported the following for the five changed Python modules and report regression test.

```text
6 files would be left unchanged.
Success: no issues found in 6 source files
32 captures, no overflow or page errors, keyboard focus, dialog cancel, error and recovery passed
```
