# Distributed agents · G2

Graphify unavailable. Direct inspection traced Agent.request through send,
NATS presence and subscriptions, Agent._handle_message and _process_message.
Keep transport and wire formats unchanged.

1. AC1 · test_nats_send_queues_until_capacity_before_connection and
   test_preconnect_messages_drain_in_order replace the obsolete refusal
   expectation with human approval.
2. AC2–4 · exercise startup failures, concurrent correlation, timeout and
   cancellation in tests/agent/test_distributed_requests.py. Use the existing
   memory broker path unchanged where temporary handlers exist.
3. AC3–5 · run the example in independent processes in the live NATS suite.
   Verify exact reply identity and content against a loopback server.
4. Run full offline and live suites, format, lint, types and independent
   review. Hold external publication.
