# MAPLE interface standard

For every browser surface and every agent editing one, use the 26 design
references pinned in [the lockfile](design/ui-references.json). Run
`python -m tools.design_references --install` once, then verify offline
with `python -m tools.design_references`. Use --root for an alternate
agent reference directory. The default is ~/.codex/skills. Load Markdown
as design guidance only. No third-party code, hooks or remote design services
are required. The original user manifest was unavailable. These SHA-256 values
were recorded after checking upstream Git blob IDs at the supplied revisions.

1. Taste, revision bada7b70. Read taste-skill/SKILL.md, its operations
   subskill, references/kit.md, writing.md and interactions.md.
2. Impeccable 4.13.16, revision 46fe6de8. Use Operate mode, craft-floor,
   new-work, critique-rubric, typeset, layout and clarify. Audit every state,
   adapt, harden, optimize and polish. Keep controls quiet and predictable.
3. Emil Kowalski, revision 82d613b2. Use emil-design-eng and choreograph.
   Transition only meaningful changes. Keep frequent operations immediate.
4. Run the pinned Playwright in apps/maple-web with Chrome. Inspect light
   and dark screenshots at 1280 and 1440, narrow mobile and 200% zoom.
   Exercise keyboard, focus return, reduced motion, empty, loading, stale,
   failure, retry and actual data. Recheck after corrections.

## Shared visual language

Use system sans, tabular values and restrained monospace for IDs. Prefer
a cool mist canvas #f4f6f9, white work surfaces, midnight ink #132439,
secondary #536379 and teal #006b60. Use #102238 for the navigation rail,
#0e1825 for the dark canvas, #172638 for dark surfaces and #61dfca for
dark accent. Amber denotes attention, red denotes failure, and every state
has a text label. Use a four-pixel spacing rhythm, compact table rows,
clear section titles, restrained corners and visible keyboard focus.
Respect established brand marks and specialized visualization colors.
Keep values and actions together, label data provenance and units, preserve
drafts on failure, and distinguish missing evidence from zero.

## Management Studio, Workspace and Graph Designer palette

The website concept supplies the Studio theme requested on 27 December 2026. Use off-white #f8f7f2 and white panels in light mode, charcoal #141415 and #1e1e1f panels in dark mode, and red-orange #ff4a26 with charcoal text for primary actions. Accent text uses #b42a0d or #ff785d to retain contrast. Use muted green only for positive states, amber for attention and a separate danger color for destructive actions. Keep status labels visible. Use this same primary palette in every Workspace profile, including Enterprise and Runtime, from sign-in through recovery. Keep the red-orange primary action unchanged across themes. The standalone Graph Designer uses the same horizontal logo on charcoal and the same primary palette in both system themes. Retain distinct semantic node colors. The embedded designer follows Studio’s theme control. Other applications retain the shared visual language above.
