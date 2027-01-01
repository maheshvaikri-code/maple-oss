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

Use the Management Studio visual identity across every MAPLE browser surface, including embedded and standalone tools, extensions and HTML reports. Use the red knot and lowercase wordmark from the approved horizontal artwork in `tools/studio/index.html`. Keep the artwork inline in independently packaged offline pages and reports. Workspace uses the two theme-specific PNGs in `assets/`. Never require the website checkout or a network request for branding.

| Role | Light | Dark |
| --- | --- | --- |
| Canvas | #f8f7f2 | #141415 |
| Panel | #ffffff | #1e1e1f |
| Primary action | #ff4a26 with #141415 text | #ff4a26 with #141415 text |
| Accent text and focus on panels | #b42a0d | #ff785d |
| Header and rail with light wordmark | #141415 | #141415 |

Preserve existing manual theme controls and system appearance behavior. The embedded Graph Designer inherits Studio’s choice. Use system sans, tabular values and restrained monospace for IDs. Use a four-pixel spacing rhythm, compact tables, clear headings, restrained corners and visible keyboard focus. Keep actions beside the data they affect. Retain semantic visualization colors, green for success, amber for attention and a distinct danger color. Label every state in text. Distinguish missing evidence from zero and preserve drafts on failure.

Run `python -m pytest -o addopts= -q tests/test_interface_brand.py tests/test_report_theme.py` to catch drift in packaged artwork and palette values. Inspect actual browser captures for contrast, interaction and layout. Include any new standalone packaging root in the guard.
