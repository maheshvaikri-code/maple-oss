# MAPLE n8n integration guide

Use this guide to review the three workflow exports before connecting any endpoint. The [node package](../README.md) is separate from Core. The required `lib/MAPLEClient` implementation is absent, so execution against an n8n host remains unverified.

## Requirements

- Node.js 16 or newer.
- npm 8 or newer.
- An n8n instance for installing and exercising the built nodes.
- A MAPLE host and credentials configured by the operator.

## Build and test

Follow the [local inventory check](../README.md#local-development) from the repository root. A complete build would require the client, dependencies and a compatible n8n host. The [manifest](../package.json) defines `validate` as lint, tests and build. JSON inspection alone cannot verify node execution.

## Architecture

The [research workflow](../workflows/ai-research-assistant.json) connects a single coordinator output to three branches. The completion branch has no incoming dependency on the other two. Treat completion as a response to coordination, without assuming either check has finished.

```mermaid
flowchart TD
    Request["Research Request"] --> Coordinator["MAPLE Coordinator"]
    Coordinator --> Monitor["Monitor Resources"]
    Coordinator --> Status["Check Agent Status"]
    Coordinator --> Response["Research Complete"]
```

## Nodes

The package declares three nodes:

| Node | Purpose |
| --- | --- |
| MAPLE Agent | Submit an operation to a MAPLE endpoint. |
| MAPLE Coordinator | Coordinate workflow-level operations. |
| MAPLE Resource Manager | Expose resource-management actions. |

Implementation and credential boundaries:

- nodes/MAPLEAgent/MAPLEAgent.node.ts
- nodes/MAPLECoordinator/MAPLECoordinator.node.ts
- nodes/MAPLEResourceManager/MAPLEResourceManager.node.ts
- credentials/MAPLEApi.credentials.ts

## Sample workflows

- [AI research assistant](../workflows/ai-research-assistant.json)
- [Content creation pipeline](../workflows/content-creation-pipeline.json)
- [Customer service bot](../workflows/customer-service-bot.json)

Review the [content pipeline](../workflows/content-creation-pipeline.json) with outbound effects disabled. Each of the three branches points directly to the publishing node. There is no explicit merge step. This diagram traces connections, without assuming scheduling order or reporting a live publication.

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

Before enabling a workflow, verify the following in an isolated test instance.

1. Count every route into an action. The customer service export reaches the response step both directly from quality assurance and through satisfaction tracking.
2. Decide whether an action requires one combined input or one effect per branch. Check retries against a test receiver that records duplicate identifiers.
3. Review credentials, destinations and retention. Keep schedule and publishing nodes disabled until the operator approves their effects.

## Local launch helpers

Review the package scripts before invoking them. Demo output does not demonstrate host connectivity. Production launch, deployment and publication are separate operator actions.

## Security and release boundaries

The n8n package is an integration surface, not an authorization or tenancy
boundary. The host remains responsible for authentication, authorization,
TLS, endpoint allowlisting, secret storage, auditing, rate limits, and
network exposure.

Example configuration and test tokens are placeholders. Do not copy them into
production. Do not report the demo performance text in legacy launch files as
a measured benchmark.

For the core runtime's capability and limitation matrix, see the [root
README](../../README.md), [API reference](../../docs/api-reference.md), and
[agent-framework parity ledger](../../docs/agent-framework-parity.md).

## Further reading

- [Integration README](../README.md)
- [Launch guide](../LAUNCH-GUIDE.md)
- [Core best practices](../../docs/best-practices.md)
- [External-phase plan](../../docs/plans/maple-publication-website-cloud-registry.md)
- [2.0.0 release checklist](../../docs/releases/v2.0.0.md)

## Changelog

This guide now traces the exported branches and identifies the missing client. The workflows and package version are unchanged. See the [repository changelog](../../CHANGELOG.md#unreleased).
