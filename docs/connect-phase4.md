# MAPLE Connect Phase 4 · databases, storage and cloud

Phase 4 adds 50 read-only service and database connectors. The Phase 4 catalog contains **95 connectors** including [25 engineering readers](connect-phase3.md), [17 messaging operations](connect-phase2.md) and [three local snapshot readers](connect.md). Counts describe service integrations, not enabled accounts. Multiple services from one vendor count separately where their APIs and target resources differ. Dynamic MCP tools are separate. [Phase 5](connect-phase5.md) adds 50 business readers.

## Explore without credentials

```sh
python -m maple.connect data
python -m maple.connect data storage
python -m maple.connect data postgresql
python -m maple.connect data s3
```

The inventory displays operation names, categories, credential conventions, host requirements and tuple parameter order. It does not connect to providers. For an authenticated agent’s granted tools use Gateway.search instead.

## Configure an operation

Each call to data_reader returns one Operation. Map local aliases to immutable tuples in the order returned by data_inventory(). Configure 1–256 aliases per operation. Each alias and ordinary tuple component starts with an ASCII letter or digit and contains at most 128 ASCII letters, digits, periods, underscores or hyphens. Use the canonical spelling of provider identifiers. The caller supplies only the resource alias.

The following example uses a temporary local journal, declines every request and never opens a service connection.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import Gateway, SQLiteAudit, data_inventory, data_reader

assert len(data_inventory()) == 50
with TemporaryDirectory() as directory:
    journal = SQLiteAudit(Path(directory) / "audit.sqlite")
    objects = data_reader("s3", {"release": ("demo-bucket", "us-east-1", "demo.zip")})
    gateway = Gateway(
        [objects],
        [("lab", "reviewer", objects.name)],
        audit=journal,
        approve=lambda *_: False,
    )
    registry = gateway.registry("lab", "reviewer")
    assert registry.execute("s3.read", {"resource": "release"}).is_err()
    assert journal.recent("lab")[0]["event"] == "denied"
    assert not gateway.search("other", "reviewer")
```

## Trust boundaries

```mermaid
flowchart LR
    Config[Trusted operator] --> Targets[Alias to resource mapping]
    Agent --> Registry[Scoped Core registry] --> Gateway
    Gateway --> Journal[(Audit journal)]
    Gateway --> Approval{Approve this read}
    Approval -->|Deny| Stop[No provider call]
    Approval -->|Allow| Resolve[Resolve tenant credential]
    Resolve --> Targets
    Targets --> API[HTTPS metadata GET]
    Targets --> SQL[Fixed catalog query]
    Targets --> S3[Object HEAD]
    API --> Result[Checked scalar metadata]
    SQL --> Result
    S3 --> Result
```

```mermaid
sequenceDiagram
    participant Agent
    participant Gateway
    participant Operator
    participant Reader
    participant Provider
    Agent->>Gateway: provider.read with alias
    Gateway->>Gateway: Record start and verify grant
    Gateway->>Operator: Review exact destination and scope
    alt Refused
        Gateway-->>Agent: Denied
    else Approved
        Gateway->>Reader: Invoke with resolved credential
        Reader->>Reader: Require configured alias
        Reader->>Provider: One metadata read
        Provider-->>Reader: Response
        Reader->>Reader: Check type, identity and bounds
        Reader-->>Gateway: Selected fields or failure
        Gateway->>Gateway: Persist outcome
        Gateway-->>Agent: Return result
    end
```

Use one gateway per tenant, credential and resource policy. A grant covers every alias installed under that operation. Display the resolved target and account before approving, and refuse unknown aliases. Retire old registries after changing grants. The host owns DNS, TLS trust, credential rotation, driver settings and access restrictions. Use a dedicated read-only identity. Never grant direct access to a handler, resolver or DB-API connection.

The gateway records operation names and opaque identifiers in the [existing journal](adr/202-connect.md#data-contract-and-inventory-v1). It omits arguments, credentials and results. Treat returned metadata as sensitive and untrusted. Keep tracing disabled for URLs, database statements, headers and payloads. Test data expires at the end of the private run or after 24 hours, whichever comes first. No live credentials, cloud resources or customer data were used for this preview.

## Relational database catalogs

Supply connect= with a trusted callable accepting the resolved credential string. Return a new dedicated DB-API connection bound to the intended account and database. The adapter closes its cursor and connection on completion. The host must enforce read-only permissions, TLS verification, connection and statement timeouts. Do not hand the adapter an active transaction or a shared connection. Drivers are supplied by the host.

All five readers accept a tuple of schema and table name and return only column_count. The catalog can include views. Counts reflect columns visible to the current database principal. Use exact stored identifier case, including uppercase where applicable. A missing, ambiguous or inaccessible target fails closed. No table rows, SQL fragments, database addresses or passwords are accepted from the agent.

| Connector | Catalog | Binding style |
|---|---|---|
| postgresql | [information_schema.columns](https://www.postgresql.org/docs/current/infoschema-columns.html) | %s with pg8000 or compatible driver |
| mysql | [information_schema.columns](https://dev.mysql.com/doc/refman/8.4/en/information-schema-columns-table.html) | %s |
| sqlserver | [INFORMATION_SCHEMA.COLUMNS](https://learn.microsoft.com/en-us/sql/relational-databases/system-information-schema-views/columns-transact-sql) | ? with an ODBC driver |
| oracle | [ALL_TAB_COLUMNS](https://docs.oracle.com/en/database/oracle/oracle-database/19/refrn/ALL_TAB_COLUMNS.html) | :1 and :2 |
| snowflake | [INFORMATION_SCHEMA.COLUMNS](https://docs.snowflake.com/en/sql-reference/info-schema/columns) | %s with the default Python connector binding |

## Amazon S3

Configure one alias with a general-purpose bucket name, AWS region and object key. The resolver supplies a short-lived [presigned URL](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html) specifically for [HeadObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_HeadObject.html). It must match the configured HTTPS bucket, region and key exactly. Use a regional virtual-hosted endpoint, a DNS-compatible bucket without dots and a key containing only simple path components. Keep the complete URL secret. Never paste it into prompts, guides, command lines or logs.

The result contains only size_bytes from the Content-Length header. S3 verifies the signature and expiration. MAPLE neither signs URLs nor stores AWS access keys. It does not list buckets, download object bodies, return user metadata, follow redirects or automatically retry.

## HTTPS service reference

Use the operation name without the final `.read` as the provider argument. A configurable host is an operator-supplied DNS authority with optional port. For Basic provide `username:password`. For Bearer or a named header supply just the token. Result keys reflect success fixtures.

See provider references and supported variants for [databases](../maple/connect/data/databases.py), [storage](../maple/connect/data/storage.py) and [cloud services](../maple/connect/data/cloud.py). Scope credentials to the intended account and resource, particularly for account-scoped APIs such as R2. Check the configured API version before enabling any route.

### Database

| Operation | Host | Parameters in order | Credential | Result |
|---|---|---|---|---|
| bigquery.read | bigquery.googleapis.com | project, dataset | bearer | created_ms |
| cloudsql.read | sqladmin.googleapis.com | project, instance | bearer | state |
| cockroachdb.read | cockroachlabs.cloud | cluster_id | bearer | state |
| couchdb.read | configurable | database | basic | documents |
| elasticsearch.read | configurable | cluster_name | basic | nodes |
| firestore.read | firestore.googleapis.com | project, database | bearer | type |
| influxdb.read | configurable | bucket_id | bearer | type |
| meilisearch.read | configurable | index | bearer | has_primary_key |
| mongodb_atlas.read | cloud.mongodb.com | project_id | bearer | clusters |
| neon.read | console.neon.tech | project_id | bearer | pg_version |
| opensearch.read | configurable | cluster_uuid | basic | version |
| pinecone.read | api.pinecone.io | index | header:Api-Key | ready |
| supabase.read | api.supabase.com | ref | bearer | status |
| typesense.read | configurable | collection | header:X-TYPESENSE-API-KEY | documents |
| weaviate.read | configurable | collection | bearer | vector_index |

### Storage

| Operation | Host | Parameters in order | Credential | Result |
|---|---|---|---|---|
| azuredisks.read | management.azure.com | subscription, group, disk | bearer | size_gb |
| azurestorage.read | management.azure.com | subscription, group, account | bearer | https_only |
| box.read | api.box.com | file | bearer | size_bytes |
| cinder.read | configurable | volume | header:X-Auth-Token | size_gib |
| digitaloceanvolumes.read | api.digitalocean.com | volume | bearer | size_gib |
| gcs.read | storage.googleapis.com | bucket | bearer | metageneration |
| googledrive.read | www.googleapis.com | file | bearer | trashed |
| hetznervolumes.read | api.hetzner.cloud | volume | bearer | size_gb |
| linodevolumes.read | api.linode.com | volume | bearer | size_gib |
| onedrive.read | graph.microsoft.com | item | bearer | size_bytes |
| r2.read | api.cloudflare.com | account, bucket | bearer | storage_class |
| scalewayblock.read | api.scaleway.com | zone, volume | header:X-Auth-Token | size_bytes |
| sharepoint.read | graph.microsoft.com | hostname, collection, web | bearer | personal |
| vultrblock.read | api.vultr.com | block | bearer | size_gb |

### Cloud

| Operation | Host | Parameters in order | Credential | Result |
|---|---|---|---|---|
| azurevm.read | management.azure.com | subscription, resource_group, vm | bearer | state |
| cloudflare.read | api.cloudflare.com | zone_id | bearer | paused |
| cloudtasks.read | cloudtasks.googleapis.com | project, location, queue | bearer | state |
| droplet.read | api.digitalocean.com | droplet_id | bearer | vcpus |
| fastly.read | api.fastly.com | service_id | header:Fastly-Key | paused |
| gce.read | compute.googleapis.com | project, zone, instance | bearer | deletion_protection |
| gcpproject.read | cloudresourcemanager.googleapis.com | project_number | bearer | state |
| heroku.read | api.heroku.com | app_id | bearer | maintenance |
| hetzner.read | api.hetzner.cloud | server_id | bearer | locked |
| linode.read | api.linode.com | instance_id | bearer | vcpus |
| netlify.read | api.netlify.com | site_id | bearer | force_ssl |
| nova.read | configurable | server_id | header:X-Auth-Token | state |
| pubsub.read | pubsub.googleapis.com | project, topic | bearer | state |
| render.read | api.render.com | service_id | bearer | type |
| scaleway.read | api.scaleway.com | zone, server_id | header:X-Auth-Token | state |
