# Messaging phase retrospective

WhatsApp and Telegram belong in the same inventory and verification matrix as the other fifteen. Keep one row per provider independent of dynamic MCP discovery. Separate inventory from authorization so enabling an SDK import cannot accidentally grant an agent access.

Provider tests can verify payload construction while missing errors in the underlying HTTP client. Preserve the second layer that captures the serialized request, checks the actual destination and proves one dispatch through the Core registry. In-memory captures cannot verify account permissions or provider delivery.
