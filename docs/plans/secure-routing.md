# Phase 7 verification
1. Add SQL function and internal helper in maple/durable/registry.py,
   _route_live(registry, agent_id, incarnation, peer, capability) -> bool.
   Validate both principals match their names, active grants, workspace,
   expiry and own token atomically. Allow self for health checks.
2. Internal maple/broker/_secure_agent.py class SecureAgentBroker(channel,
   registry, capability) wraps SecureNats and Registry. Bind agent config,
   subscribe before registering, refresh and withdraw. Expose discover()
   returning sorted tuple of authorized outbound peer IDs. Require live
   checks on send and receipt and reject unsupported operations.
3. Separate disposable broker rotation drill proves session eviction,
   refusal of retired credentials and delivery after rotation.
4. Integration with real Agent pairs and authority in tests/broker/test_secure_agent_live.py.
   Run independent code, security and QA checks, local suite and private
   cross-host verification where equipment permits.
