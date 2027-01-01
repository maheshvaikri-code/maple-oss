# 290 · Use the Studio identity across offline and embedded MAPLE interfaces

The standalone editor drifted from the Studio shell because each page packages its own assets. Adopt [DESIGN.md](../../DESIGN.md) for every surface. Keep the approved artwork in the existing asset boundaries so reports work offline, extension permissions remain unchanged and signed network bundles have no new requests.

The Studio header is the SVG reference. The browser regression compares the knot and letter paths and checks the linked palette in each package. Workspace keeps the two existing theme-specific PNG assets. The report generator supplies a single inline mark and shared CSS. Use rendered browser checks to catch layout or contrast issues that asset comparisons cannot detect. Independent pages continue to honor their manual or system theme controls.
