# Outbound text qualification · local only

[Brief](../briefs/connect-messaging.md) · [Plan](../plans/connect-messaging.md) · [ADR](../adr/203-connect-messaging.md) · [Guide](../connect.md#whatsapp-and-telegram)

2dc6a61 defined the contracts. 031bf51 implemented both senders. f74410e exercised the provider boundaries. 2cb2921 and e4ae4f6 hardened negative and nonboolean responses. bf611bc exported the SDK and documented the host setup. No new dependency. The demo CLI remains read-only for connector calls.

The provider tests patch HTTPSConnection and use synthetic tokens and recipients. Tests cover both request formats, per-call approval, wrong tenant, recipient changes, rejection, payload limits, redaction, redirects, broken responses, throttling, timeouts, duplicate keys and single-attempt behavior. No live API or messaging account was used. Guide examples ran under a Python audit hook restricting socket connections and name resolution to loopback. No actual delivery, account setup or provider certification is claimed.

Source and installed results on Python 3.12.16

```text
40 passed in 0.26s
147 passed in 0.52s
Success: no issues found in 14 source files
All guide examples passed
........................................................................ [ 48%]
........................................................................ [ 97%]
...                                                                      [100%]
147 passed in 0.54s
776ec8064893cc2746056e5d0a226b9247d557f7adc3d24bbcd2f2772f35e9e9  maple_oss-2.3.0.dev0+connect.bf611bc-py3-none-any.whl
```

Black, isort and Flake8 passed on the checked Connect code. The isolated wheel target lacked the repository pytest configuration. Four pre-existing async tests initially reported "async def functions are not natively supported." Applying the repository setting --asyncio-mode=auto enabled all four without changing tests. The existing pytest-asyncio fixture scope deprecation warning remains. These are focused checks. No repository-wide release run or online dependency audit was attempted.
