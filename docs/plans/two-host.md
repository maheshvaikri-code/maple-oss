# Two-host plan

[Brief](../briefs/two-host.md) · [ADR](../adr/180-two-host.md).

1. K1 tools/site_preflight.py, tests/test_site_preflight.py and
   docs/site-preflight.md only. Retain existing 17 path when both exist.
   Detect 18 in standard paths, check consistency of all binaries,
   reject mismatched reports. Run on Mac with simulated profiles.
2. K2 tools/site_exchange.py, tests/durable/test_site_exchange.py and
   docs/site-exchange.md only. python -m tools.site_exchange with commands
   send, reply, verify and shared flags --exercise (32 lowercase hex),
   --client sender --worker runner. Workspace site_ plus exercise. Key is
   exercise. Send returns JSON with request_id. Reply and verify require
   --request-id and return matching request_id. Repeated send after reply
   must return original ID. Caller provisions Exchange and continuity_mail
   worker grants for both logins. Use only synthetic payloads, bounded
   diagnostics and explicit checks. No SQL changes.
3. K3 and K4. Operator runs the tested kit in an isolated transient lab,
   records timings, compares independent evidence and checks teardown.
   Other agents work locally only. Roll back by ending the disposable
   unit and closing the tunnel. No persistent changes to remote services.
