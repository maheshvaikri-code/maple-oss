# MAPLE website assets

This directory tracks the handoff notes for the historical static site.
A fresh checkout contains only this README here. For the runnable browser
pilot, see [MAPLE Web](../apps/maple-web/README.md).

## Documentation page

Check the inventory from the repository root before planning a rebuild.

```bash
git ls-files website
git check-ignore website/public_html/docs.html
```

The first command lists `website/README.md`. The second shows that the
generated page is [ignored](../.gitignore). The generator, site-specific
Markdown, HTML shell, media and ZIP bundle must come from a separate
workspace or archive. This checkout alone cannot rebuild or preview them.

## Architecture

The historical 2.1.0 handoff described 19 pages in seven sections. Its
generator embedded Markdown so readers could open the page offline. The
diagram records that design for recovery. Verify it against the recovered
assets before relying on the inventory.

```mermaid
flowchart TD
    A[Tracked repository reference docs] --> G[Local build_docs_page.py]
    N[Local docs-src narratives] --> G
    T[Page list in TREE] --> G
    G --> H[Generated public_html/docs.html]
    H --> V[Local browser preview]
    S[Local site shell and media] --> V
```

### Superseded files

The historical viewer read reference pages from the repository's
[docs directory](../docs/). Older Markdown copies under
`public_html/docs/` may be stale. Check the generator's source map before
editing any recovered copy. Git cannot restore ignored assets.

## Source of truth

Use the [API reference](../docs/api-reference.md) and
[best practices](../docs/best-practices.md) for reference text. Check
claims against the [root README](../README.md), [architecture decisions](../docs/adr/)
and [QA records](../docs/qa/). Treat the old 2.0.0 and 2.1.0 capability
indexes as snapshots.

## Website checklist

1. Confirm the owner, source archive and intended domain. Preserve the
   original archive and review a local copy.
2. Reconcile installation, version, features and limitations. Edit the
   narrative sources or canonical references and inspect `TREE` before
   regenerating the page.
3. Open the local preview. Check links, headings, keyboard navigation,
   images, examples and offline reading. Record any gaps.
4. Follow the [external-phase plan](../docs/plans/maple-publication-website-cloud-registry.md)
   for a separate deployment decision. A preview grants no publishing authority.

```mermaid
sequenceDiagram
    participant E as Editor
    participant G as Recovered generator
    participant V as Local browser
    E->>G: Review sources and rebuild locally
    G-->>E: Generated docs.html
    E->>V: Open local page offline
    V-->>E: Render embedded content
    E->>E: Compare with release evidence and record gaps
```

## Changelog

The [2.2.0 release checklist](../docs/releases/v2.2.0.md) documents
single-host multi-process messaging and configuration changes that
postdate the historical site. Keep the [changelog](../CHANGELOG.md)
Unreleased features, including MAPLE Web and Observe previews, separate
from versioned claims. No deployment is recorded here.
