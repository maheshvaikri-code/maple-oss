# Phase 41 · Migrate a portable workflow

Use a trusted checkout with Python 3.10 or later and MAPLE's runtime dependencies. The source converter reads one UTF-8 JSON document from standard input. It writes a Core graph and a Web network for review. It does not invoke handlers, contact a service or install the result.

~~~sh
python -m tools.workflow_migrate <<'JSON'
{"version":1,"nodes":["start","stock","price","review"],"edges":[["start","stock"],["start","price"],["stock","review"],["price","review"]]}
JSON
~~~

~~~mermaid
flowchart LR
    start --> price
    start --> stock
    price --> review
    stock --> review
~~~

In the output, `core.nodes.start` forks to `price` and `stock` and joins at `review`. The corresponding Web review step depends on both checks. The converter sorts parallel IDs so reordering equivalent declarations does not change the result.

## Compatibility

| Input property | Rule |
| --- | --- |
| Envelope | Exactly version, nodes and edges. Version is integer 1. At most 65,536 input bytes. Duplicate fields fail. |
| Identifiers | 1–16 distinct IDs. Start with a lowercase ASCII letter, then use lowercase ASCII letters or digits. Maximum 58 characters. |
| Dependencies | Each edge is an ordered pair of known IDs. No duplicates, self edges, cycles, bypasses or disconnected nodes. |
| Shape | A single step, a chain or groups of 2–8 independent steps. Each group starts after one step and ends at one common join. A join may itself start the next group. |
| Core | GraphDefinition v1 with empty state and inputs. Handlers must be supplied separately. |
| Web | [Web Network graph](../apps/maple-web/NETWORKS.md). Capability names start with `trial-`. The step limit equals the node count. The test budget is 16 tokens and 5,000 milliseconds. |

A failed conversion returns exit 1 with a generic diagnostic. Resolve unsupported semantics before retrying. Do not strip state, conditions, retries, approvals, compensation or side effects from a richer workflow to make it fit. This input describes topology only. It is not a parser for a vendor project or a running workflow's history. The original enterprise acceptance fixture still checks its own linear format separately.

Review both definitions and retain the original source. Treat outputs as private because they contain the submitted IDs. Do not automatically map a capability name to a privileged handler. A host must independently authorize any bindings, limits and deployment. To withdraw a proposed migration, discard the candidate definitions under your retention policy and continue using the original workflow. The converter changes no live configuration.

## Compare the runtimes

With Node 22 or later and the same Python environment, run these commands from the repository root.

~~~sh
python -m tools.workflow_parity
(
  cd apps/maple-web
  npm ci --ignore-scripts --no-audit --no-fund
  npm run build
  node --test tests/workflow-parity.mjs
)
~~~

The hosted [Application checks](../.github/workflows/applications.yml) run [tools/check_applications.sh](../tools/check_applications.sh), which calls the parity test after the Node suite. See [engineering gates](engineering-gates.md) for the full hosted prerequisites.

Set `PYTHON` to an absolute interpreter path if the Web tests should use a different environment. The comparison uses fixed synthetic workflows only. The Python command checks Core execution. The Node test obtains the fixed vectors from Python and checks the built [Web SDK](../apps/maple-web/NETWORKS.md). Both check that failure in a branch prevents the join.

~~~mermaid
sequenceDiagram
    participant T as Parity test
    participant C as Core
    participant W as Web SDK
    T->>C: Convert fixed corpus and run synthetic handlers
    C-->>T: Expected waves and Web definitions
    T->>T: Compare independent expected plans
    T->>W: Validate and run with trial capabilities
    W-->>T: Events, result, step and token counts
    T->>T: Check dependency barriers and final step
~~~

Order within a parallel group may differ. These checks establish topology and synthetic execution behavior. They do not establish equal latency, cancellation, state durability or external effects. See the [verification record](qa/workflow-interop.md) for coverage.
