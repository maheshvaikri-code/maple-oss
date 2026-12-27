# Phase 24 private site evidence • G5 • 2026-12-27

**Security sign-off and QA pass limited to one recorded synthetic KVM handoff.**
I compared the supplied private controller, bootstrap, guest, verifier, fence and
standby files with pre3, during3, trial3, post3, aroora3 and the matching witness.
No host access, rerun or additional promotion. The guest UUID matches the witness
filename, the verifier matches its controller pin, and both guest image pins agree.
The witness begins with `claimed` and records the same ordered steps as trial3.

## Evidence

- Pre/post both report `capacity-ok`. The controller requires successful preflight
  and both launchers check cgroup limits. Primary and standby limits were
  1 CPU / 768 MiB / 64 tasks and 0.5 CPU / 512 MiB / 48 tasks with swap disabled.
  During3 shows `RuntimeMaxUSec=3min 45s` and `DynamicUser=yes` on the standby.
  Both cleanup records show `'clean': True` and `'oom': 0`.
- Trial3 reports `synchronous streaming with TLS confirmed`. Three receipts
  reached the frozen flush position `0/30AC600` before and after fencing.
  The controller checks cluster identity, disabled logins, absent client sessions
  and the digest of all MAPLE tables on both sides of promotion.
- The sole initial blocker was `FENCE_UNCONFIRMED`. VM identity, disk absence,
  pause, process exit, monitor removal and port refusal preceded the empty blocker
  list. Separate host checks ran before fencing, after fencing and after promotion.
  The connection refusal falls between guest cleanup and the first absence check.
  The standby rechecked readiness and authorization before promotion.
- Selected trial3 and aroora3 output follows.

```text
{'promoted': 2, 'parent': 1, 'fork': '0/30AC600'}
{'retired_refused': True}
{'done': 12, 'retried': 1, 'epoch': 2}
empty discovery, 3 runs, 3 tasks, 15 events
{'confirmed_success': 3}
trial complete 60.703
guest-and-scope-absent
```

## Limits

The verifier independently checks the VM on the same host account. It echoes
caller-supplied database labels. Database checks depend on separate controller
and standby queries. The operator controls the authorization file and executable
payloads. This assumes trusted operator, hosts and transport. The witness records
stages, while the transcript supplies outcomes. Monitoring samples cannot establish
continuous health. The gateway summary alone cannot verify outstanding-answer
transfer or stale gateway denial. Retired login refusal is a database check.
No independent build provenance, dependency audit, full regression, repeat
handoff, production fencing, geographic availability or soak claim follows from
this evidence. Repository-wide G5 remains separate.
