# 251 · Qualify fixed local connectors in disposable workers

Accepted for offline qualification. Chief Architect and CISO G1 co-sign for the boundaries below.

The existing declaration check in tools/_enterprise_delivery.py intentionally cannot invoke supplied handlers. Retain it and check the shipped declarations again inside each isolated interpreter. The trusted source checkout or installed wheel supplies all code. A fixed worker creates only the selected fixture in its own empty working directory. The supervisor validates the complete receipt and suppresses raw streams. A separate Docker run uses the installed wheel, a read-only root, bounded ephemeral scratch space, no external network, no capabilities and a non-root identity. Do not change existing Kubernetes smoke semantics.

Threats include accidental exposure of environment secrets, inherited descriptors, unexpected output, a stuck lookup and false positives from declaration-only checks. Pass no ambient environment, close unrelated descriptors, bound output and time, and reject any drift. Local processes still share the operator's OS permissions and network. Neither path admits hostile code. The trusted runner, interpreter, dependencies and repository remain prerequisites. No exception. Connect maintainers review this boundary on any change to executable selection or data sources.
