# Pool trial security review

[ROLE: Security Reviewer] · Class L · G5 · Enterprise and startup profiles

**Disposition.** No blocking design issue found for the bounded T2 lab exercise under the operator controls below. The reviewed scripts alone leave the cause of the failed login unverified. T1 promotion, independent fencing and release approval are outside this review.

## Scope and evidence

Static review of the trial brief and six temporary operator files. No remote connection, credential inspection, host inspection or execution of trial code. SHA-256 prefixes from the reviewed snapshot, in order for bootstrap, controller.py, exercise.py, pair.py, client.py and worker.py, were

```text
b20e63856b03
e24ea35d6ffb
2a6b07b7e8a1
b04d62b32c2e
cb2c5b1c8785
eb13ae27fb08
```

- The bootstrap checks non-root execution, CPU, memory, process and filesystem limits before extracting the payload. The database runs inside a private temporary directory. The pair uses loopback forwarding and requires TLS with SCRAM for sender and runner. Local owner access relies on directory isolation. All three processes share an OS identity, so this assumes trusted worker code.
- Passwords are generated per trial and provisioned with bound parameters and quoted SQL identifiers and literals. The final log check covers both literal passwords in the PostgreSQL log at that instant. It cannot attest to other streams or subsequent log writes.
- The controller pins the application wheel and hashes the transfer. The loader executes operator code and extracts all staged wheels. Verify the staging directory, auxiliary wheel provenance, remote command prefix, unit and SSH configuration independently. No new project dependency was proposed. No dependency audit or repository-wide secrets scan was run in this limited review.

## Findings and verification conditions

1. **Medium.** In client.py lines 9–12, a generic database availability error also covers connection failures. Corroborate rejection with a sanitized server-side authentication failure for the sender and a successful valid login. Otherwise report only that the invalid attempt failed.
2. **Medium.** Several assertions perform protocol reads and worker startup. Use normal Python with assertions enabled. The controller's final process timeout does not bound earlier blocking reads. Verify the external deadline and teardown independently, including termination of the transient unit and tunnel. A missing database PID file proves neither.
3. **Low.** A worker remaining discoverable after a 32-second pause supports renewal across the interval if the configured lifetime is shorter. This does not demonstrate an observed disappearance, an in-flight drain, or independent machine failover.
