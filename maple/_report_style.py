# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Inline theme shared by standalone reports without an asset server."""

THEME = """
:root {
  color-scheme:light;
  --ink:#132439; --quiet:#536379; --wash:#f4f6f9; --surface:#fff;
  --mint:#006b60; --blue:#2355b6; --line:#d7e0e9; --track:#e2e9f0;
  --error:#ad243e; --warning:#834500;
  color:var(--ink); background:var(--wash);
  font:1rem/1.5 system-ui,sans-serif; font-variant-numeric:tabular-nums;
}
@media screen and (prefers-color-scheme:dark) {
  :root {
    color-scheme:dark;
    --ink:#edf4fc; --quiet:#b5c5d8; --wash:#0e1825; --surface:#172638;
    --mint:#61dfca; --blue:#94bdff; --line:#34475c; --track:#304256;
    --error:#ff99a6; --warning:#ffca78;
  }
}
body { margin:0 }
header { background:#102238; color:white }
:focus-visible { outline:3px solid var(--blue); outline-offset:2px }
::selection { background:#b9f3ea; color:#132439 }
input { caret-color:var(--mint) }
"""
