# MAPLE Connect Phase 3 · engineering status

Use this release to give an agent a scoped view of a repository, project, build, deployment or package. The SDK includes 25 developer and DevOps providers. Together with the [17 messaging operations](connect-phase2.md) and [three snapshot readers](connect.md), Phase 3 covers **45 built-in connectors**. [Phase 4](connect-phase4.md) adds 50 data and cloud operations. Dynamic MCP tools are counted separately.

## Explore offline

Run from the checkout or a Python environment with the preview installed.

```sh
python -m maple.connect devops
python -m maple.connect devops kubernetes
python -m maple.connect devops delivery
```

These commands list supported operations and the required configuration. They do not inspect your accounts or enable a connector. To list what a particular agent may call, use Gateway.search with the tenant and actor authenticated by your host.

## Try a denial without credentials

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import Gateway, SQLiteAudit, developer

with TemporaryDirectory() as directory:
    audit = SQLiteAudit(Path(directory) / "events.sqlite")
    operation = developer("github", {"service": ("example", "demo")})
    gateway = Gateway(
        [operation],
        [("lab", "reviewer", operation.name)],
        audit=audit,
        approve=lambda *_: False,
    )
    registry = gateway.registry("lab", "reviewer")
    assert [tool.name for tool in registry.list_tools()] == ["github.read"]
    assert registry.execute("github.read", {"resource": "service"}).is_err()
    assert audit.recent("lab")[0]["event"] == "denied"
    assert gateway.search("lab", "other") == []
```

The host chooses the provider and maps local aliases to resource tuples. The caller supplies only the alias. For example, the tuple above describes an owner and a repository. The approval callback receives the alias. **Display the resolved target, account and requested operation** using the same pinned host configuration before deciding. A grant covers all aliases installed for that operation. Separate gateways are required when actors need access to different sets of resources under the same provider.

## Architecture

```mermaid
flowchart LR
    Admin[Trusted host] -->|Resource aliases| Profile[Provider configuration]
    Admin -->|Explicit grants| Gateway
    Agent -->|resource only| Core[Core registry] --> Gateway
    Gateway --> Journal[(Audit journal)]
    Gateway -->|Approval| Operator
    Gateway -->|Credential alias| Resolver
    Gateway --> Profile
    Profile --> Request[One HTTPS GET]
    Request --> Check[Check status and JSON]
    Check --> Project[Select metadata fields]
    Project --> Agent
```

```mermaid
sequenceDiagram
    participant Agent
    participant Gateway
    participant Operator
    participant Connector
    participant Provider
    Agent->>Gateway: Request provider.read with an alias
    Gateway->>Gateway: Record start and verify grant
    Gateway->>Operator: Review this request
    alt Denied
        Gateway-->>Agent: Denied with no provider request
    else Approved
        Gateway->>Connector: Invoke with host credential if required
        Connector->>Connector: Resolve exact alias
        Connector->>Provider: GET pinned resource
        Provider-->>Connector: JSON
        Connector->>Connector: Validate and select metadata
        Connector-->>Gateway: Summary or bounded error
        Gateway->>Gateway: Record terminal event
        Gateway-->>Agent: Return result
    end
```

## Operator controls

Configure one gateway for each credential boundary. Use a dedicated read-only identity and grant access only to required projects or namespaces. A credential alias defaults to the provider slug for authenticated profiles. The [host resolver](connect.md#credentials-and-audit) owns all tokens and maps aliases by tenant. Public profiles send no credential. No token goes in agent arguments or CLI flags.

Provider metadata is untrusted and may itself be sensitive. Keep results out of public logs. Never execute text found in a result. The existing [audit journal](adr/202-connect.md#data-contract-and-inventory-v1) records identifiers and outcomes only. The default preview uses synthetic fixtures. No live endpoints, account permissions or private resource access were qualified.

This release does not clone repositories, run builds, execute commands, apply Terraform plans, inspect secrets, download package contents or modify clusters. Operators must separately authorize and qualify any live use.

## Provider matrix

Pass the values in the second column as a tuple in the order shown. A one-element tuple needs a trailing comma. Identifiers are case sensitive. Use the exact spelling returned by the service. Supply the site's DNS authority for self-hosted profiles. The offline CLI shows which profiles require a host.

### Source and project tracking

| Profile | Resource tuple | Returned metadata |
|---|---|---|
| github | owner, repository | Private and archived flags |
| gitlab | Numeric project ID | Archived flag |
| bitbucket | Workspace, repository slug | Private flag |
| jira | Issue key | Status category |
| azuredevops | Organization, lowercase project UUID | Project state |
| gitea | Owner, repository | Private and archived flags |
| forgejo | Owner, repository | Private and archived flags |
| redmine | Numeric issue ID | Completion percentage |

[Source profiles and API references](../maple/connect/devops/source.py)

### Delivery

| Profile | Resource tuple | Returned metadata |
|---|---|---|
| jenkins | Top-level job, build number | Building flag and result |
| buildkite | Organization, pipeline, build number | Build state |
| circleci | Workflow ID | Workflow status |
| travisci | Build ID | Build state |
| teamcity | Build ID | State and available status |
| drone | Owner, repository, build number, numeric repository ID | Build status |
| argocd | Application name | Sync status |
| vercel | Deployment ID | Readiness state |

Drone uses the final ID to check the response locally. Jenkins requires a root-mounted service. Use only the approved job. Argo CD reads application status without triggering a refresh.

[Delivery profiles and API references](../maple/connect/devops/delivery.py)

### Infrastructure and packages

| Profile | Resource tuple | Returned metadata |
|---|---|---|
| kubernetes | Namespace, deployment | Observed replicas from the scale subresource |
| docker | Docker Hub namespace, repository | Repository pull count |
| terraform | HCP Terraform workspace ID | Workspace lock flag |
| grafana | Namespace, dashboard ID | Resource generation |
| sentry | Organization slug, project slug | Project visibility |
| npm | Unscoped package | Latest version |
| pypi | Project name, version | Version and yanked flag |
| crates | Crate name, version | Version and yanked flag |
| rubygems | Gem name | Version |

Docker reads Docker Hub metadata without accessing a local daemon. Terraform reads workspace status without downloading state. No local cluster credentials or configuration files are loaded.

[Platform profiles and API references](../maple/connect/devops/platform.py)

## API and limits

Use developer(provider, resources, *, host=None, credential=None). The provider slug is the part before .read in developer_inventory(). The inventory accepts an optional case-insensitive query. Each entry identifies the parameter order, authentication scheme and required host. Where host is null, provide a trusted DNS name with optional port such as ci.example.org:8443. Omit the URL scheme, paths and user information. Only HTTPS with system certificate verification is supported. Fixed hosts cannot be overridden.

Supply 1–256 aliases. Aliases and tuple components start with an ASCII letter or digit and contain at most 128 letters, digits, periods, underscores or hyphens. Use single-resource tuples, never path fragments. For example, configure GitLab with {"service": ("123",)} or Kubernetes with {"service": ("default", "demo")} and a trusted cluster host. These narrow profiles exclude scoped npm names, nested Jenkins folders and version strings containing plus signs.

For Basic authentication resolve the raw username:token pair. For Jira use the account email and API token. Jenkins uses the username and API token. All other authenticated profiles take a raw token without a prefix. The host is responsible for acquiring and rotating access. The GitLab, CircleCI and Redmine profiles set dedicated headers. The public package readers reject credential configuration. The transport has a ten-second socket timeout, a 1 MiB response limit and no redirects, proxies or automatic retries. The timeout applies to each blocking operation. The caller must separately bound total execution time.

Configuration errors raise ConnectError with code invalid. A missing grant or approval returns denied. Reject unknown aliases in the approval callback. If the host approves an unknown alias, the gateway may resolve a credential, then reports failed without contacting the provider. Failure to authenticate, validate a response or complete the request produces failed through the gateway. A failed journal write returns audit_unavailable. No error includes a raw provider response. Use the [Core integration guide](connect.md) for audit ownership and callback contracts.
