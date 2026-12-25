# Messaging contracts

1. messaging.py exports whatsapp(phone_number_id, version, recipients, *, credential="whatsapp") and telegram(recipients, *, credential="telegram"). Return Operation with fields ("recipient","text"), approval mandatory. Fixed Graph and Bot API HTTPS hosts. Inject no endpoints. Frozen recipient set. WhatsApp international digits without plus, Telegram signed numeric chat IDs. Plain text up to 1024 characters. Reject invalid controls. Validate acceptance, return {"status":"accepted","message_id":string}. Exceptions become ConnectError. No network at import or registration.
2. tests/connect/test_messaging.py validates both through Gateway, stubbing HTTPSConnection only. Negative grants, approval, invalid recipient, malformed response, transport interruption, redaction and no retries.
3. Integration owner updates guide, exports, changelog and private wheel. Independent QA and security review before handoff. No live endpoints in tests.
