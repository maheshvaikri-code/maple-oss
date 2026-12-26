# ADR 222 · Offline checks before external advisory checks

Accepted for local implementation. Security governance requires minimal permissions, secret-free diagnostics and no silent exemptions. Treat Git objects, dependency metadata and tool reports as untrusted. Scan the exact candidate and outgoing commits before installing project dependencies. Use standard library checks for high-confidence credential patterns and locked inputs. Keep npm and pip advisory lookup as separate hosted checks. Never send source to a scanner. Avoid logging raw scanner output or uploading source excerpts. No advisory exceptions.

A hosted platform scanner alone cannot provide local evidence. Lock inventories describe qualification inputs only. They cannot attest installed packages, historical cleanliness or provenance. Repository checks depend on trusted review of workflow changes. Require independent platform controls before release.

## Security governance review

CISO G1 co-sign for local controls. Extend pattern coverage to the wheel and source distribution before their upload. Read members without extracting them, bound size, deny links and fail on an incomplete pair. Never print filenames or contents. A known public AWS documentation example used in the state-plane test is an exact fixture match. No path-wide exclusions or risk waivers. Do not publish raw Bandit snippets. Keep release decisions with the maintainer.
