# MAPLE Connect Phase 2 · messaging

Class L, enterprise and startup. Include WhatsApp and Telegram alongside the original 15, for 17 distinct messaging providers. Keep partner systems offline.
1. Implement outbound email for Gmail, Outlook, SendGrid, Postmark and Resend.
2. Implement workplace chat for Slack, Teams, Discord, Google Chat and Webex.
3. Implement notifications for LINE, Pushover, Pushbullet, ntfy and Expo.
4. All 17 use exact host allowlists, scoped grants, per-call approval, a runtime credential alias, no implicit sends or retries and minimal receipts. Exercise provider request formats, refusal, malformed response, cross-tenant scope and transport failures with synthetic tests only.
5. Expose a searchable offline inventory, a setup guide, and verify the installed preview. No account onboarding, live traffic, inboxes, broadcasts, public deployment or new dependencies.
