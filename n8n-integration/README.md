# MAPLE n8n integration

This companion project contains three TypeScript node definitions, a
credential form and three sample workflows. **All three nodes import
`../../lib/MAPLEClient`, which is missing from this checkout.** You can
inspect the workflows locally. Building and executing the nodes requires
the missing client and a compatible host.

## Local development

The [package manifest](package.json) declares Node.js 16+ and npm 8+.
To inspect the examples from the repository root, use Node.js alone.

```bash
cd n8n-integration
node -e 'for (const file of process.argv.slice(1)) {
  const workflow = JSON.parse(require("fs").readFileSync(file, "utf8"))
  console.log(file, workflow.nodes.map(n => n.name).join(", "))
}' workflows/*.json
```

1. Locate a trigger and its target nodes in the output.
2. Inspect the corresponding JSON `connections` to trace branches. The
   printed order follows the node list and may differ from execution order.
3. Match operation names and inputs to the sources below. Parsing checks
   JSON syntax only. The package's `validate` script runs lint, Jest and
   the build in sequence. Installing npm dependencies alone cannot resolve
   the missing relative import.

## Nodes

| Source | Intended operations | What to check |
| --- | --- | --- |
| [Agent](nodes/MAPLEAgent/MAPLEAgent.node.ts) | Send messages, create agents, execute tasks, query status and request resources | Item JSON becomes the message payload. Retrying a send may repeat work. |
| [Coordinator](nodes/MAPLECoordinator/MAPLECoordinator.node.ts) | Create and execute workflows, coordinate agents and monitor execution | Compare sequential handoff with parallel task submission. |
| [Resource Manager](nodes/MAPLEResourceManager/MAPLEResourceManager.node.ts) | Request allocations and simulate release via a message | Monitoring, optimization, availability and negotiation include mock or randomized data. |

## Architecture

```mermaid
flowchart TD
    W[Workflow JSON] --> N[n8n node definitions]
    C[mapleApi credential form] --> N
    N --> A[Agent]
    N --> O[Coordinator]
    N --> R[Resource Manager]
    A -.-> M[Missing MAPLEClient]
    O -.-> M
    R -.-> M
    M -.-> H[External broker or bridge required]
```

The [credential form](credentials/MAPLEApi.credentials.ts) describes
WebSocket, Python bridge and hybrid settings. The host must supply
authentication, authorization, TLS, tenant isolation and auditing. Keep
real credentials out of exported workflows.

## Sample workflows

- [AI research assistant](workflows/ai-research-assistant.json) combines coordination, resource monitoring and an agent status check.
- [Content creation pipeline](workflows/content-creation-pipeline.json) starts on a schedule and includes a CMS publishing step.
- [Customer service bot](workflows/customer-service-bot.json) routes technical, billing and general requests for review and response.

The sequence shows the Agent's intended `sendMessage` path once the client
is available. A connection failure stops execution before item processing.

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
            A->>A: Retry eligible failures or record outcome
        end
        A->>C: Disconnect on normal completion
        A-->>W: Output items
    end
```

After retries, the node returns an error item if continue-on-fail is
enabled. Otherwise it throws and can exit before disconnecting.

## Documentation

Use the [detailed integration guide](docs/README-DETAILED.md) and
[launch guide](LAUNCH-GUIDE.md) as design background. Verify assumptions
against the [Core README](../README.md), [API reference](../docs/api-reference.md)
and [best practices](../docs/best-practices.md).

## Release boundary

`@maple/n8n-nodes-maple` has its own version, 1.1.1, independent of Python
Core. Production launch, deployment and publication scripts require
separate approval under the [external-phase plan](../docs/plans/maple-publication-website-cloud-registry.md).
The manifest does not establish npm availability.

## Changelog

The [project changelog](../CHANGELOG.md) records Apache-2.0 adoption for
Core and the n8n companion. See the package [license](LICENSE) and
[notice](NOTICE) for terms and creator attribution.
