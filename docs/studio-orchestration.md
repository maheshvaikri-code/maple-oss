# Phase 20 • Runtime orchestration

Use this checkout tool to exercise scheduler failure, workload placement and quota policy before connecting real agents. The local command starts a fresh Python child for each synthetic task. Host names are logical placement targets. They never trigger DNS, SSH or cloud provisioning.

## Run a batch

From the checkout with MAPLE dependencies installed, use a fresh private directory on a local disk.

```sh
lab=$(mktemp -d)
cat >"$lab/input.json" <<'JSON'
{
  "policy": {
    "hosts": {
      "east": {"tenant":"red","skill":"square","slots":1},
      "west": {"tenant":"red","skill":"square","slots":1}
    },
    "quotas":{"red":2},
    "attempts":2
  },
  "jobs":[
    {"id":"first","tenant":"red","skill":"square","value":7},
    {"id":"second","tenant":"red","skill":"square","value":8},
    {"id":"third","tenant":"red","skill":"square","value":9}
  ]
}
JSON
python -m tools.studio_orchestration "$lab/state.db" <"$lab/input.json"
python -m tools.studio_orchestration "$lab/state.db" --status
```

Expect three verified completions and zero running tasks. Scale follows demand in waves of two, one and zero. To drain east for a new exercise use a fresh state file and add `--drain east` to the run command. Drain applies at admission and never kills work.

## Controls and recovery

- Use a trusted local account with an owner-only directory (0700), single-link ledger (0600), stable clock and enough free space. Keep each ledger with its original input under the same access controls. Store synthetic data only.
- Use 1–16 hosts and tenants. Each host serves one tenant and one skill, with 1–8 slots. Quotas allow 1–32 concurrent assignments per tenant. Names begin with a lowercase ASCII letter and contain up to 24 lowercase letters, digits or underscores.
- Supply up to 256 unique jobs. Only square and double of integers 0–999 are supported. A child receives just its skill and value. The controller independently checks its answer. A failed or missing answer quarantines that host for this exercise. Attempts include the first dispatch and are limited to 1–3.
- Inspect queued work for missing capacity, mismatched skills, drained hosts or quarantine. Failed work has exhausted its budget. No automatic quarantine reset. Preserve evidence and reconcile before starting a new exercise.
- Stop a controller to interrupt the run. Inspect status, wait for lease expiry (60 seconds from renewal) and submit the same policy and ordered jobs against the same file. The successor treats incomplete reservations as lost and fences old writes. Completed jobs stay complete. Changing input requires a fresh file.
- State includes task inputs, assignments and outcomes. Reports contain counts only. The file is the single authority. Never clone it into competing controllers or use network storage.

```mermaid
sequenceDiagram
    participant C as Controller
    participant L as Private ledger
    participant W as Admitted slots
    C->>L: Acquire epoch and read revision
    loop Work can be placed
        C->>L: Commit reservations if epoch and revision match
        C->>W: Send skill and bounded integer
        W-->>C: Return result
        C->>C: Verify and quarantine failed hosts
        C->>L: Renew and settle under original epoch
    end
```

## Qualification boundary

Scheduler leadership covers processes sharing one local ledger. It does not provide replicated storage, host fencing or exactly-once execution. Quotas bound admitted work. Disconnected children may outlive their leader. Child interpreters share the local OS identity and are unsuitable for untrusted code. Studio reporting access confers no scheduling rights. Physical workers require a separately authorized harness with pinned channels and resource limits. See [architecture](adr/238-studio-orchestration.md).

The input limit is 65,536 UTF-8 bytes. Exit 0 means the batch finished successfully or status was read. Exit 1 means queued or failed work remains. Exit 2 means invalid input, storage or leadership trouble. Status reflects the last committed wave, including possibly abandoned reservations. A stopped or finished controller leaves its lease in place until expiry. Up to 16 children execute concurrently even when a larger wave is reserved.

For automatic takeover, run a second local process with `--standby` once the first reservation is visible. Use the same input, ledger and drain flags. Each invocation sets its own admission list, so repeat any drains explicitly. The standby follows the current batch for up to 65 one-second waits, returns the report when work stops, or takes over after expiry. It exits with code 2 if the lease stays busy. Only follow local synthetic runs this way. Each queued thread rechecks the epoch and revision before admission.
