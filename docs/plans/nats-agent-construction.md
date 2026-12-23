# NATS agent construction · G2

Tier 1.1, Class M. Apply ADRs 157, 161 and 164 to the path from Agent
through ProductionBrokerManager to NATSBrokerSync. Graphify unavailable,
so the call chain was inspected directly. No new enforcement or API change.

1. Refuse unsupported policies before starting a loop. Preserve broker name,
   controls and missing-driver priority. Test with test_refusal_starts_no_loop
   and test_missing_driver_precedes_policy. Check capabilities before allocation
   to avoid depending on successful cleanup of a rejected broker.
2. Preserve the configured server for every scheme casing. Reuse the broker's
   URL handling instead of parsing twice. Test with test_configured_server.

Run the construction tests without network access, then the default suite
and CI static checks. The live suite remains a separate integration gate.

Security follow-up during G5. Forwarding mixed-case URLs also forwards
userinfo. Keep credentials out of construction error text and connection
logs. Exercise both connection outcomes with a local driver double in
test_connection_logs_omit_credentials. Preserve typed error codes.
