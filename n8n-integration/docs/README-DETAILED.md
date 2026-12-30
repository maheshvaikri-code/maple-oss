# MAPLE n8n integration guide

Use this review to find actions that could run more than once or respond
before other work finishes. Start with the [workflow inventory](../README.md#local-development),
then inspect the incoming routes below. The examples read local files only.

## Requirements

For offline review, use Node.js 16+ and a shell that expands wildcards from
the repository root. Leave credentials, schedules and network services off.

For a future host test, the [manifest](../package.json) declares npm 8+.
You would also need the missing `lib/MAPLEClient`, package dependencies,
a compatible n8n instance and an isolated MAPLE endpoint with test credentials.

## Build and test

Count incoming connections by destination. This command prints only nodes
with multiple incoming routes. It follows every output of each source,
including both outcomes of a condition.

```sh
node -e 'for (const file of process.argv.slice(1)) {
  const {connections} = JSON.parse(require("fs").readFileSync(file, "utf8"))
  const incoming = new Map()
  for (const [source, outputs] of Object.entries(connections)) {
    for (const {node} of outputs.main.flat()) {
      if (!incoming.has(node)) incoming.set(node, [])
      incoming.get(node).push(source)
    }
  }
  console.log(file)
  for (const [target, sources] of incoming) {
    if (sources.length > 1) console.log(target, sources.length, sources.join(", "))
  }
}' n8n-integration/workflows/*.json
```

| Export | Expected destinations and incoming route counts |
| --- | --- |
| [Research](../workflows/ai-research-assistant.json) | Filename only |
| [Content](../workflows/content-creation-pipeline.json) | Publish to CMS (3) |
| [Support](../workflows/customer-service-bot.json) | General Support Agent (2), Quality Assurance Check (3), Send Customer Response (2) |

These counts measure graph edges. Actual calls depend on conditions, input
items, host scheduling and retries. The package's `validate` script runs
lint, Jest and the build in order. Both the [integration test](../tests/integration.test.js)
and the node sources depend on the absent client, so this offline check
cannot establish that validation would pass.

## Architecture

The research export illustrates a different risk. One coordinator output
feeds three destinations, including the webhook response. Neither resource
usage nor agent status is a prerequisite for that response.

```mermaid
flowchart LR
    Request[Research Request] --> Coordinator[MAPLE Coordinator]
    Coordinator --> Monitor[Monitor Resources]
    Coordinator --> Status[Check Agent Status]
    Coordinator --> Response[Research Complete]
```

If callers need both checks in the answer, design an explicit join and
decide how a missing check should affect the response.

## Nodes

Follow an operation from the export's `parameters.operation` into its
TypeScript source. These are implementation details to check against a
future client and host.

| Source | What to verify |
| --- | --- |
| [Agent](../nodes/MAPLEAgent/MAPLEAgent.node.ts) | `sendMessage` takes the receiver from the node's agent ID and copies the item JSON into the payload. Remove sensitive fields upstream. |
| [Coordinator](../nodes/MAPLECoordinator/MAPLECoordinator.node.ts) | `orchestrateAgents` selects sequential, parallel or pipeline coordination. Trace the result into each downstream node independently. |
| [Resource Manager](../nodes/MAPLEResourceManager/MAPLEResourceManager.node.ts) | `monitorUsage` can generate random values even when a successful reply omits usage. Exclude these values from capacity and billing decisions. |

The Agent connects before processing items. With recovery enabled and the
default three retries, an item can get four attempts with waits of one,
two and four seconds. The node forwards a supplied `correlationId`.
Verify duplicate handling at the receiver before relying on retries.

## Sample workflows

**Content publishing.** The schedule reaches three paths through the
coordinator. Each leads to the same HTTP request. The diagram shows
possible routes only. The export has no explicit merge before publication.

```mermaid
sequenceDiagram
    participant D as Daily schedule
    participant C as Pipeline coordinator
    participant I as Image step
    participant S as Social posts
    participant M as Resource monitor
    participant P as CMS node
    D->>C: Start scheduled workflow
    par Image path
        C->>I: Generate image
        I->>P: Route output
    and Social path
        C->>S: Generate posts
        S->>P: Route output
    and Monitoring path
        C->>M: Inspect resources
        M->>P: Route output
    end
```

**Customer support.** The classifier feeds both the technical and billing
conditions. Each false output reaches General Support Agent. A request
matching neither condition can therefore reach general support twice.
Quality assurance also routes to the response directly and via satisfaction
tracking.

Before enabling either workflow in an isolated test instance, decide which
branch owns the final action. Replace external destinations with a test
receiver. Check a synthetic request that matches neither support condition,
then simulate a repeated item and count the resulting actions per request.

## Local launch helpers

Review the [package scripts](../package.json) before use. The integration
suite attempts to start demo services. The `demo` script references
`demo/run-demo.js`, which is absent. The `cleanup` script stops processes
and removes files. None of these scripts is needed for JSON review.

## Security and release boundaries

Store keys in the host's credential store and inspect the
[credential form](../credentials/MAPLEApi.credentials.ts) before configuring
URLs. The operator owns endpoint allowlisting, authentication, authorization,
TLS, tenant isolation, audit logs, retention and rate limits. Keep example
tokens and real customer data out of tests.

The [launch guide](../LAUNCH-GUIDE.md) provides historical context. Its
performance claims need independent measurements. Production launch,
deployment and publishing require [separate approval](../../docs/plans/maple-publication-website-cloud-registry.md).

## Further reading

- [Integration overview](../README.md) for the intended message sequence
- [Core README](../../README.md) and [API reference](../../docs/api-reference.md) for the Python runtime
- [Core best practices](../../docs/best-practices.md) and [parity ledger](../../docs/agent-framework-parity.md) for operational limits

## Changelog

This revision adds a reproducible route count and identifies where retries
and branch outputs can duplicate actions. The workflow files and companion
version remain unchanged. See the [repository changelog](../../CHANGELOG.md#unreleased).
