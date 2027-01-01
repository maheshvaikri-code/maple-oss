# Production runtime · Class L

Enable governed production execution from a trusted installation. No live account, remote host, credential creation, network deployment or publishing. Local disposable PostgreSQL and synthetic test data for qualification.

1. Register trusted versioned deployments, check readiness, require separate operator and approver for activation and rollback. Pause new runs while allowing in-flight work to drain. Direct submissions must respect the same gate.
2. Load immutable project manifests, run supervised workers, support host-provided agents, models and tools with typed mappings, timed and event submissions, and repeat-safe delivery.
3. Expose production state under Studio Settings → Environments and registered submissions in Build → Workflows. Keep install rights, code, secret values and live release decisions outside browser authority.
4. Verify role isolation, worker loss, recovery, audit, rollback and continuity on disposable PostgreSQL. Document setup and qualification gaps by component. Do not make a blanket production certification.
