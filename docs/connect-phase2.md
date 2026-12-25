# MAPLE Connect Phase 2 · messaging

The original fifteen providers and the two requested additions share one approval flow. The SDK exposes **17 outbound operations**. The separate CSV, JSON and SQLite readers bring the Phase 2 inventory to 20. [Phase 3](connect-phase3.md) adds 25 developer and DevOps connectors. Dynamically discovered MCP tools are counted separately.

## Explore without credentials

```sh
python -m maple.connect messaging
python -m maple.connect messaging email
python -m maple.connect messaging telegram
```

The command lists supported providers without creating a workspace, loading tokens or enabling sends. The existing catalog command still shows the three local readers available to the demo principal. Use Gateway.search for the operations actually granted to an authenticated agent.

## Register and test a refusal

This example uses synthetic addresses, a private journal and an approval callback that always declines. Run it without any provider credentials.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import ConnectError, Gateway, SQLiteAudit, resend, slack

with TemporaryDirectory() as folder:
    journal = SQLiteAudit(Path(folder) / "audit.sqlite")
    operations = [
        resend("sender@example.org", "Test digest", ["reader@example.org"]),
        slack(["C0123456789"]),
    ]
    gateway = Gateway(
        operations,
        [("demo", "writer", op.name) for op in operations],
        audit=journal,
        approve=lambda *_: False,
    )
    tools = gateway.registry("demo", "writer")
    assert len(tools.list_tools()) == 2
    assert tools.execute("slack.send", {
        "recipient": "C0123456789", "text": "Synthetic draft"
    }).is_err()
    assert journal.recent("demo")[0]["event"] == "denied"
    assert gateway.search("demo", "visitor") == []
```

## Authorization and failure handling

Each factory returns one Operation. Email factories accept sender_address, subject and recipients. Chat and notification factories take recipients. WhatsApp also requires the sender phone number ID and Graph version. Supply recipients as an iterable of exact string identifiers. The optional credential keyword selects a logical alias, defaulting to the factory name. Agents supply only recipient and text. They cannot specify a sender, subject, API endpoint, token, arbitrary headers or attachment.

Use a separate gateway per tenant, provider identity and recipient policy. Bind each alias through the [host resolver](connect.md#credentials-and-audit). Grant only the required operation to each principal. Before deciding, display the complete message, resolved destination, sender and any configured subject. A channel, topic, group or room may notify many people. A single destination does not guarantee a single reader. The host must verify membership, consent, content restrictions and cost before enabling any live dispatch. Never make a model the approval authority.

```mermaid
flowchart LR
    Catalog[Offline provider inventory] --> Host[Operator configuration]
    Host --> Gateway[Scoped gateway]
    Agent[Core registry] --> Gateway
    Gateway --> Audit[(Local journal)]
    Gateway --> Review{Operator decision}
    Review -->|Decline| Stop[No dispatch]
    Review -->|Approve| Secret[Resolve alias]
    Secret --> Check[Validate destination and payload]
    Check --> Email[Email]
    Check --> Chat[Workplace chat]
    Check --> Push[Notifications]
    Check --> Mobile[WhatsApp and Telegram]
```

```mermaid
sequenceDiagram
    participant Agent
    participant Gateway
    participant Operator
    participant Sender
    participant Provider
    Agent->>Gateway: Operation, recipient and text
    Gateway->>Gateway: Record start and verify exact grant
    Gateway->>Operator: Request approval for this call
    alt Refused
        Gateway-->>Agent: Denied
    else Approved
        Gateway->>Sender: Resolve credential and validate inputs
        Sender->>Provider: One HTTPS POST
        alt Valid provider acceptance
            Provider-->>Sender: Provider response
            Sender-->>Gateway: Accepted with optional identifier
        else Timeout or invalid response
            Sender-->>Gateway: Bounded failure
        end
        Gateway->>Gateway: Record outcome
        Gateway-->>Agent: Return receipt or error
    end
```

The transport uses a ten-second socket timeout per blocking operation and caps replies at 64 KiB. It does not follow redirects or retry. A success result contains status accepted and may include message_id. A provider ticket or request identifier is not evidence of delivery. If a POST or final audit write fails, check the sender’s records before deciding whether to submit again. There is no cross-call deduplication guarantee.

Keep message text, recipient IDs, device tokens and credentials out of logs. Disable HTTP tracing. Use opaque operation and actor names in the audit journal. Treat all provider data as untrusted. Treat provider receipt IDs as sensitive. Google Chat resource names can include the destination space ID. The host controls any separate reconciliation record. Follow the [local data lifetime](adr/202-connect.md#data-contract-and-inventory-v1). This preview does not receive inbound events, verify delivery, provision OAuth consent, manage provider retention or send automatically.

## Provider configuration

Each row references the provider’s API contract. The host must obtain the appropriate account permissions separately. Supply a raw credential without a header prefix.

| Factory | Destination | Credential and configuration |
|---|---|---|
| [gmail](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/send) | One email address | OAuth access token for the sender, gmail.send |
| [outlook](https://learn.microsoft.com/en-us/graph/api/user-sendmail) | One email address | Microsoft Graph delegated Mail.Send token for the signed-in sender |
| [sendgrid](https://www.twilio.com/docs/sendgrid/api-reference/mail-send/mail-send) | One email address | SendGrid API key, global endpoint, verified sender |
| [postmark](https://postmarkapp.com/developer/api/email-api) | One email address | Server token and verified sender |
| [resend](https://resend.com/docs/api-reference/emails/send-email) | One email address | API key and authorized sender |
| [slack](https://docs.slack.dev/reference/methods/chat.postMessage/) | Channel ID beginning with C or G | Token with posting permission in the chosen channel |
| [teams](https://learn.microsoft.com/en-us/graph/api/chat-post-messages) | Microsoft Teams chat ID beginning with 19: | Delegated Graph chat send token |
| [discord](https://docs.discord.com/developers/resources/message#create-message) | Decimal channel ID | Bot token |
| [googlechat](https://developers.google.com/workspace/chat/api/reference/rest/v1/spaces.messages/create) | Space ID without the spaces/ prefix | Google Chat access token |
| [webex](https://developer.webex.com/docs/api/v1/messages/create-a-message) | Room ID | Webex access token |
| [line](https://developers.line.biz/en/reference/messaging-api/#send-push-message) | User ID beginning with U and 32 lowercase hexadecimal digits | Channel access token |
| [pushover](https://pushover.net/api) | User key | App token. Verify the target is a user, as group keys can look identical. |
| [pushbullet](https://docs.pushbullet.com/) | Device ID | Access token |
| [ntfy](https://docs.ntfy.sh/publish/) | Topic on ntfy.sh | Access token. Restrict topic subscribers before any live use. |
| [expo](https://docs.expo.dev/push-notifications/sending-notifications/) | ExpoPushToken or ExponentPushToken including brackets | Expo access token with push security enabled |
| [whatsapp](https://www.postman.com/meta/whatsapp-business-platform/request/8gvd47s/send-text-message) | International number without plus | Graph access token and [configured sender](connect.md#whatsapp-and-telegram) |
| [telegram](https://core.telegram.org/bots/api#sendmessage) | Signed numeric chat ID | Bot token. Treat request paths as secrets. |

Use simple ASCII mailbox addresses, a fixed single-line subject and the correct authorized sender. Avoid display names and lists. These operations send plain text. Provider-specific clients may interpret links or formatting. Never depend on the recipient client to enforce the host’s policy.
