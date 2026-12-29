# MAPLE n8n integration

Explore how three n8n workflows use MAPLE agents, coordination and resource
requests. **You can inspect the exports offline.** All three TypeScript
nodes import `../../lib/MAPLEClient`, which is missing from this checkout.
Installing dependencies alone cannot make the nodes run.

## Local development

From the repository root, use Node.js 16+ and a shell that expands wildcards.
This command reads JSON using Node's built-in file system module. It needs
no npm installation, n8n instance, API keys or running services.

```sh
node -e 'for (const file of process.argv.slice(1)) {
  const {nodes} = JSON.parse(require("fs").readFileSync(file, "utf8"))
  console.log(file, nodes.length, nodes[0].name)
}' n8n-integration/workflows/*.json
```

Expect three rows. Match the counts and first node names below. The
array order describes the export. Follow `connections` to determine which
nodes receive each output.

## Sample workflows

| Export | Nodes | First node | What to inspect |
| --- | ---: | --- | --- |
| [AI research assistant](workflows/ai-research-assistant.json) | 5 | Research Request | The coordinator can route directly to Research Complete without waiting for monitoring or status. |
| [Content creation pipeline](workflows/content-creation-pipeline.json) | 6 | Daily Content Schedule | Each of three branches feeds Publish to CMS. |
| [Customer service bot](workflows/customer-service-bot.json) | 10 | Customer Support Request | Two paths reach Send Customer Response. |

Use the [offline route check](docs/README-DETAILED.md#build-and-test) to
list those incoming paths before considering an import. Keep triggers and
outbound actions disabled during review.

## Architecture

The [package manifest](package.json) registers three compiled nodes and one
credential type. Dashed arrows mark the missing connection between the
node sources and a host.

```mermaid
flowchart LR
    W[Workflow JSON] --> N[n8n]
    C[mapleApi credentials] --> N
    N --> A[Agent]
    N --> O[Coordinator]
    N --> R[Resource Manager]
    A -.-> M[Missing MAPLEClient]
    O -.-> M
    R -.-> M
    M -.-> H[Broker or Python bridge]
```

The [credential form](credentials/MAPLEApi.credentials.ts) offers WebSocket,
Python bridge and hybrid settings. Keep secrets out of exported workflows.
The host must enforce authorization, tenant isolation, TLS and auditing.

## Nodes

| Source | Intended operations | Limit to check |
| --- | --- | --- |
| [Agent](nodes/MAPLEAgent/MAPLEAgent.node.ts) | Send messages, create agents, execute tasks, query status and request resources | A send forwards the entire item JSON. Retries may repeat work. |
| [Coordinator](nodes/MAPLECoordinator/MAPLECoordinator.node.ts) | Create, run and monitor workflows or coordinate agent tasks | An internal coordination strategy does not merge downstream n8n branches. |
| [Resource Manager](nodes/MAPLEResourceManager/MAPLEResourceManager.node.ts) | Request allocations and send release requests | Monitoring, optimization, availability and negotiation can return synthetic values. |

### Message sequence

The Agent source describes this intended `sendMessage` path. The missing
client prevents a live check.

```mermaid
sequenceDiagram
    participant W as n8n
    participant A as Agent node
    participant C as Required client
    W->>A: Supply input items and mapleApi credentials
    A->>C: Connect
    alt Connection fails
        A-->>W: NodeOperationError
    else Connected
        loop Each input item
            A->>C: Send header, payload and metadata
            C-->>A: Result or error
            A->>A: Retry or record outcome
        end
        A->>C: Disconnect on normal completion
        A-->>W: Output items
    end
```

If an item exhausts its attempts, continue-on-fail produces an error item.
Otherwise the node throws and can exit before disconnecting.

## Documentation

- [Detailed guide](docs/README-DETAILED.md) covers branch review, retry behavior and build blockers.
- [MAPLE overview](../README.md) and [Core API reference](../docs/api-reference.md) cover the Python runtime.
- [Launch guide](LAUNCH-GUIDE.md) contains historical design and deployment material. Its claims need independent verification.

## Release boundary

The manifest declares `@maple/n8n-nodes-maple` version 1.1.1 and npm 8+.
This version is independent of Python Core. Registry availability and host
compatibility remain unverified. Production launch, deployment and publication
require separate approval under the [external-phase plan](../docs/plans/maple-publication-website-cloud-registry.md).

## Changelog

The [project changelog](../CHANGELOG.md) records Apache-2.0 adoption for
Core and this companion. See the package [license](LICENSE) and
[notice](NOTICE) for terms and creator attribution. This guide adds an
offline inventory check without changing the exports or package version.
