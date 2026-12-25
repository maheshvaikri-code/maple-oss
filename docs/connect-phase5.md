# MAPLE Connect Phase 5 · business metadata

Use the 50 business readers to answer a narrow question about a configured resource. Each service exposes one read operation. The host chooses the resource and decides whether to authorize each call. No business reader submits orders, changes customer records or transfers money.

The Phase 5 catalog covers 145 built-in integrations including the [previous 95](connect-phase4.md). [Phase 6](connect-phase6.md) adds 50 workplace readers. This count excludes tools discovered at runtime through MCP. The private preview uses synthetic provider responses. Live compatibility, permissions and account setup remain unverified.

## Explore offline

```sh
python -m maple.connect business
python -m maple.connect business crm
python -m maple.connect business erp
python -m maple.connect business finance
```

The optional search string matches any part of a provider name, operation or category, ignoring case. For an exact category filter use the category field. Inventory is public configuration information. Use Gateway.search to see the operations assigned to one authenticated actor.

## Check every approval boundary locally

This example creates temporary synthetic bindings and refuses each request before credential resolution. The dummy values only illustrate parameter order. Run from the installed preview with the MAPLE dependencies available.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import Gateway, SQLiteAudit, business_inventory, business_reader

rows = business_inventory()
assert len(rows) == 50
with TemporaryDirectory() as directory:
    journal = SQLiteAudit(Path(directory) / "audit.sqlite")
    for row in rows:
        name = row["operation"]
        provider = name.split(".")[0]
        parts = tuple("sample" for _ in row["parameters"])
        operation = business_reader(
            provider, {"review": parts},
            host=None if row["host"] else "office.example",
        )
        gateway = Gateway(
            [operation], [("lab", "auditor", name)],
            audit=journal, approve=lambda *_: False,
        )
        registry = gateway.registry("lab", "auditor")
        assert registry.execute(name, {"resource": "review"}).is_err()
        assert journal.recent("lab")[0]["event"] == "denied"
        assert not gateway.search("another", "auditor")
```

## Configuration and data handling

Bind 1–256 aliases to tuples of identifiers in the order shown below. Even a one-element value needs a trailing comma, such as `("item123",)`. Each component and alias starts with an ASCII letter or digit, followed by at most 127 ASCII letters, digits, periods, underscores or hyphens. Other identifiers are unsupported. Use the exact canonical spelling. The gateway accepts only a single string argument named `resource`. Keep reserved identifiers and personal data out of aliases and journal principal names.

Use a separate gateway per tenant, account and access policy. An operation grant covers all its configured aliases. Authenticate the actor externally. In the approval callback, look up the alias in the same trusted configuration and display the destination, account, operation and target before confirmation. Refuse unknown aliases. Withdraw old registries when changing access.

For a configurable host, the operator supplies the approved DNS name and optional port without URL scheme, path or credentials. A fixed host rejects overrides. The host must enforce TLS trust, DNS and outbound policy. Bind credentials through a tenant-scoped resolver. Its lookup key defaults to the provider slug and can be overridden with the credential keyword. Use a least-privileged read-only identity. Basic uses a username and password separated by a colon. Bearer and named headers take a raw token. Do not include credentials in prompts, source, traces or commands.

```mermaid
flowchart LR
    A[Agent] --> R[Scoped Core registry]
    R --> G[Connect gateway]
    G --> J[Metadata audit]
    G --> P{Granted and approved?}
    P -- No --> D[Denied]
    P -- Yes --> H[Host credential resolver]
    H --> M[Configured alias lookup]
    M --> C[Fixed HTTPS GET]
    C --> V[Validate identity and fields]
    V --> O[Selected metadata]
    V --> F[Generic failure]
```

```mermaid
sequenceDiagram
    participant Agent
    participant Gateway
    participant Host
    participant Reader
    participant Service
    Agent->>Gateway: operation and alias
    Gateway->>Gateway: Record start and check grant and arguments
    Gateway->>Host: Request approval
    alt Refused
        Gateway-->>Agent: Record and return denied
    else Approved
        Gateway->>Host: Resolve scoped credential
        Gateway->>Reader: Invoke with alias and credential
        alt Unknown alias
            Reader-->>Gateway: Fail before transport
        else Configured
            Reader->>Service: One GET
            Service-->>Reader: JSON response
            Reader-->>Gateway: Checked metadata or failure
        end
        Gateway-->>Agent: Record outcome and return
    end
```

Invalid configuration raises ConnectError with code `invalid`. Direct gateway calls report `denied` for missing grants or refused approval. An approved unknown alias may resolve a credential but fails before network access. The gateway reports `failed` for this case, resolver failures, transport errors and invalid responses. It does not expose service error text. The reader expects HTTP 200 with a JSON object of at most 1 MiB. The socket timeout is ten seconds per operation. No automatic retries or redirects.

Treat projected metadata as sensitive and untrusted. A service may send additional fields to the trusted host in memory. Disable request and response logging. The [local journal](adr/202-connect.md) stores operational events without arguments, results or credentials. Retire the synthetic workspace at the end of the trial or within 24 hours, whichever comes first. Live data requires separate security and privacy review.

## Which reader fits the workflow?

| Workflow | What to verify before granting access |
|---|---|
| Customer support | Match the support account and ticket or conversation. A status field does not grant access to the transcript. |
| Sales operations | Check canonical stage, opportunity or object identifiers. Keep account selection separate from the alias shown to the agent. |
| Inventory and commerce | Confirm the company, store, tenant or project bound to the token. Scope the credential to one store when the response omits the store ID. |
| Finance and subscriptions | Use a separate read-only principal for each merchant. A provider status is a point-in-time observation. Never treat it as proof of settlement or authorization for a payment. |

## Verify the preview

Use the synthetic cases in [the Connect tests](../tests/connect) to exercise successful responses without contacting providers. The fixture tuples show example inputs in provider order. The gateway tests serialize HTTPS requests into memory and check requests and projected fields. Do not replace synthetic values with live records.

```sh
python -m pytest -o addopts= -q tests/connect/test_business_*.py
```

### Compatibility limits

The [Shopify REST Admin API](https://shopify.dev/docs/api/admin-rest) profile targets eligible existing integrations. New public apps require a different interface. [ShipStation V1](https://docs.shipstation.com/authentication) uses legacy credentials. Where a service cannot provide an appropriately scoped identity, keep its operation disabled. The GET restriction limits the reader itself, without reducing the privileges of a credential issued by a service.

## Reading a result

The following synthetic examples illustrate separate grants. The host installs each reader with only the listed alias and tuple. The calling agent passes the alias as the value of `resource`.

| Operation | Alias | Host configuration tuple | Selected result | Interpretation |
|---|---|---|---|---|
| salesforce.read | renewal | `("006000000000001AAA",)` | `{"closed": true}` | The opportunity is closed. This alone does not indicate a win. |
| businesscentral.read | widget | `("Production", "00000000-0000-4000-8000-000000000004", "00000000-0000-4000-8000-000000000007")` | `{"blocked": false}` | The item is unblocked. Availability requires additional evidence. |
| stripe.read | subscription | `("prod_1",)` | `{"active": true}` | The product is active. Customer subscription status is outside this read. |

## Reader reference

Use the slug before `.read` for the provider. Each route below shows the HTTPS authority and path template. Numbered positions refer to the parameters from left to right starting at zero. The last column is the single returned key. See the source modules linked below for first-party references, fixed headers, credential conventions and recognized status values. An unknown status or missing required field fails closed.

### [CRM and customer operations](../maple/connect/business/crm.py)

| Operation | GET target | Parameters | Credential | Result |
|---|---|---|---|---|
| brevo.read | `api.brevo.com/v3/emailCampaigns/{0}` | campaign | header:api-key | type |
| campaignmonitor.read | `api.createsend.com/api/v3.3/lists/{0}.json` | list | basic | confirmed_opt_in |
| customerio.read | `api.customer.io/v1/campaigns/{0}` | campaign | bearer | active |
| dynamics365.read | `configurable/api/data/v9.2/opportunities({0})?$select=opportunityid,statecode` | opportunity | bearer | statecode |
| freshdesk.read | `configurable/api/v2/tickets/{0}` | ticket | basic | priority |
| gorgias.read | `configurable/api/tickets/{0}` | ticket | basic | spam |
| helpscout.read | `api.helpscout.net/v2/conversations/{0}` | conversation | bearer | threads |
| hubspot.read | `api.hubapi.com/crm/v3/owners/{0}` | owner | bearer | archived |
| intercom.read | `api.intercom.io/conversations/{0}` | conversation | bearer | open |
| kit.read | `api.kit.com/v5/broadcasts/{0}` | broadcast | header:X-Kit-Api-Key | public |
| mailchimp.read | `api.mailchimp.com/3.0/campaigns/{0}?fields=id,status` | campaign | bearer | status |
| mailerlite.read | `connect.mailerlite.com/api/campaigns/{0}` | campaign | bearer | status |
| pipedrive.read | `configurable/api/v2/stages/{0}` | stage | header:x-api-token | order_nr |
| salesforce.read | `configurable/services/data/v64.0/sobjects/Opportunity/{0}?fields=Id,IsClosed` | opportunity | bearer | closed |
| surveymonkey.read | `api.surveymonkey.com/v3/surveys/{0}` | survey | bearer | questions |
| typeform.read | `api.typeform.com/forms/{0}` | form | bearer | public |
| zendesk.read | `configurable/api/v2/groups/{0}` | group | bearer | default |

### [ERP and commerce](../maple/connect/business/erp.py)

| Operation | GET target | Parameters | Credential | Result |
|---|---|---|---|---|
| akeneo.read | `configurable/api/rest/v1/products/{0}` | identifier | bearer | enabled |
| businesscentral.read | `api.businesscentral.dynamics.com/v2.0/{0}/api/v2.0/companies({1})/items({2})` | environment, company_id, item_id | bearer | blocked |
| commercetools.read | `configurable/{0}/products/{1}` | project_key, product_id | bearer | published |
| ebay.read | `api.ebay.com/sell/inventory/v1/offer/{0}` | offer_id | bearer | status |
| ecwid.read | `app.ecwid.com/api/v3/{0}/products/{1}` | store_id, product_id | bearer | enabled |
| erpnext.read | `configurable/api/resource/Item/{0}` | item_name | bearer | disabled |
| katana.read | `api.katanamrp.com/v1/products/{0}` | product_id | bearer | sellable |
| magento.read | `configurable/rest/default/V1/products/{0}` | sku | bearer | enabled |
| printful.read | `api.printful.com/sync/products/{0}` | sync_product_id | bearer | ignored |
| printify.read | `api.printify.com/v1/shops/{0}/products/{1}.json` | shop_id, product_id | bearer | visible |
| shipstation.read | `ssapi.shipstation.com/warehouses/{0}` | warehouse_id | basic | default |
| shopify.read | `configurable/admin/api/2026-07/locations/{0}.json` | location_id | header:X-Shopify-Access-Token | active |
| snipeit.read | `configurable/api/v1/hardware/{0}` | asset_id | bearer | requestable |
| squarespace.read | `api.squarespace.com/v2/commerce/products/{0}` | product_id | bearer | visible |
| swell.read | `api.swell.store/products/{0}` | product_id | basic | active |
| woocommerce.read | `configurable/wp-json/wc/v3/products/{0}` | product_id | basic | featured |

### [Finance and billing](../maple/connect/business/finance.py)

| Operation | GET target | Parameters | Credential | Result |
|---|---|---|---|---|
| adyen.read | `management-live.adyen.com/v3/merchants/{0}` | merchant_id | header:X-API-Key | status |
| dodopayments.read | `live.dodopayments.com/products/{0}` | product_id | bearer | is_recurring |
| flutterwave.read | `api.flutterwave.com/v3/payment-plans/{0}` | plan_id | bearer | interval |
| freshbooks.read | `api.freshbooks.com/accounting/account/{0}/invoices/invoices/{1}` | account_id, invoice_id | bearer | status |
| gocardless.read | `api.gocardless.com/payments/{0}` | payment_id | bearer | status |
| lago.read | `api.getlago.com/api/v1/plans/{0}` | plan_code | bearer | pay_in_advance |
| lemonsqueezy.read | `api.lemonsqueezy.com/v1/products/{0}` | product_id | bearer | status |
| mollie.read | `api.mollie.com/v2/payments/{0}` | payment_id | bearer | status |
| orb.read | `api.withorb.com/v1/plans/{0}` | plan_id | bearer | status |
| paddle.read | `api.paddle.com/products/{0}` | product_id | bearer | status |
| paypal.read | `api-m.paypal.com/v1/billing/plans/{0}` | plan_id | bearer | status |
| paystack.read | `api.paystack.co/plan/{0}` | plan_code | bearer | send_invoices |
| polar.read | `api.polar.sh/v1/products/{0}` | product_id | bearer | is_archived |
| razorpay.read | `api.razorpay.com/v1/payments/{0}` | payment_id | basic | captured |
| square.read | `connect.squareup.com/v2/locations/{0}` | location_id | bearer | status |
| stripe.read | `api.stripe.com/v1/products/{0}` | product_id | bearer | active |
| wise.read | `api.wise.com/2026Q4/transfers/{0}` | transfer_id | bearer | status |
