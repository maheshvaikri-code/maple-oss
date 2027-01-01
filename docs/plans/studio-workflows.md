# Implementation and acceptance

Keep the existing Builder interface for Workbench. Wire Workflows to its scoped submission queue and route reviewers directly to it when available. Add bounded undo, templates, strict import, step feedback, comparison and copy. Use studio-workflows.mjs for the full author and reviewer path and existing Studio tests for regression checks. No new dependency. Graphify unavailable, traced routes and mounts directly.
