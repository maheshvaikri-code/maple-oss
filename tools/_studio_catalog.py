"""Static workspace entry points. No discovery, command execution or health probes."""

from __future__ import annotations

from typing import NamedTuple


class _Area(NamedTuple):
    name: str
    group: str
    summary: str
    standalone: str
    target: str = ""
    panel: str = ""


_AREAS = (
    _Area(
        "Core",
        "Build",
        "Use shared message, result and execution types.",
        "maple/core/__init__.py",
        panel="protocol",
    ),
    _Area(
        "Protocol",
        "Build",
        "Encode and decode MAPLE messages.",
        "maple/core/serialization.py",
        panel="protocol",
    ),
    _Area(
        "Agent Runtime",
        "Build",
        "Inspect registered agents and their leases.",
        "maple/agent/agent.py",
        "Agents",
    ),
    _Area(
        "Broker",
        "Build",
        "Choose a broker and configure message routing in the runtime.",
        "maple/broker/broker.py",
        panel="protocol",
    ),
    _Area(
        "Discovery",
        "Build",
        "Find registered agents by advertised capability.",
        "maple/discovery/registry.py",
        "Agents",
        panel="protocol",
    ),
    _Area(
        "Communication",
        "Build",
        "Use request and response, streaming or publish and subscribe APIs.",
        "maple/communication/__init__.py",
        panel="protocol",
    ),
    _Area(
        "Mailbox",
        "Build",
        "Validate AgentInbox and WorkBox addresses.",
        "maple/core/mailbox/__init__.py",
        "bench:Mailbox",
    ),
    _Area(
        "Resources",
        "Build",
        "Manage resource allocations and leases with the runtime API.",
        "maple/resources/manager.py",
        panel="placement",
    ),
    _Area(
        "Agents SDK",
        "Build",
        "Compose an agent with a model and tools.",
        "maple/agents/__init__.py",
        panel="intelligence",
    ),
    _Area(
        "Autonomy",
        "Build",
        "Configure agent execution and step limits in the runtime.",
        "maple/autonomy/agent.py",
        panel="intelligence",
    ),
    _Area(
        "Agent Harness",
        "Build",
        "Coordinate a team and hold its output for review.",
        "maple/agent_harness/__init__.py",
        panel="team",
    ),
    _Area(
        "LLM",
        "Intelligence",
        "Use provider interfaces or try a simulated response in the lab.",
        "maple/llm/provider.py",
        panel="intelligence",
    ),
    _Area(
        "Model Gateway",
        "Intelligence",
        "Select a model by alias. Lab aliases use simulated models.",
        "maple/agents/_runtime.py",
        panel="intelligence",
    ),
    _Area(
        "Prompt Engine",
        "Intelligence",
        "Version a prompt template and restore a prior revision.",
        "maple/agents/_context.py",
        panel="intelligence",
    ),
    _Area(
        "Tool SDK",
        "Intelligence",
        "Inspect registered tools and their approval requirements.",
        "maple/autonomy/tools.py",
        "bench:Extensions",
        "intelligence",
    ),
    _Area(
        "Middleware",
        "Intelligence",
        "Attach checks before dispatch and after output validation.",
        "maple/agents/_runtime.py",
        panel="intelligence",
    ),
    _Area(
        "Structured Generation",
        "Intelligence",
        "Validate model responses against an output schema.",
        "maple/agents/_runtime.py",
        panel="intelligence",
    ),
    _Area(
        "Agent Patterns",
        "Intelligence",
        "Choose a researcher, planner or critic.",
        "maple/agents/_compose.py",
        panel="intelligence",
    ),
    _Area(
        "Memory",
        "Intelligence",
        "Store and recall notes for a session.",
        "maple/agents/_context.py",
        panel="intelligence",
    ),
    _Area(
        "Knowledge",
        "Intelligence",
        "Add text, JSON or CSV to a searchable collection.",
        "maple/agents/_context.py",
        panel="intelligence",
    ),
    _Area(
        "Retrieval",
        "Intelligence",
        "Find matching passages and check their sources.",
        "maple/autonomy/retrieval.py",
        panel="intelligence",
    ),
    _Area(
        "Advanced RAG",
        "Intelligence",
        "Combine lexical and vector search with reranking in the SDK.",
        "maple/autonomy/retrieval.py",
        panel="intelligence",
    ),
    _Area(
        "State",
        "Execution",
        "Manage shared state and synchronization through the SDK.",
        "maple/state/store.py",
        panel="intelligence",
    ),
    _Area(
        "Context and Sessions",
        "Intelligence",
        "Use the sessions API to scope conversation context.",
        "maple/autonomy/sessions.py",
        panel="intelligence",
    ),
    _Area(
        "Workflows",
        "Execution",
        "Build and simulate a workflow path as an author.",
        "maple/autonomy/workflow.py",
        "bench:Builder",
    ),
    _Area(
        "Graph",
        "Execution",
        "Validate a graph definition and estimate its cost as an author.",
        "maple/autonomy/graph.py",
        "bench:Graph lab",
    ),
    _Area(
        "Graph Designer",
        "Execution",
        "Design conditional routes as an author or open the separate designer.",
        "python -m maple.designer --help",
        "bench:Routes",
    ),
    _Area(
        "Orchestrator",
        "Execution",
        "Inspect execution stages across workflow runs.",
        "maple/autonomy/orchestrator.py",
        "Workflows",
    ),
    _Area(
        "Durable",
        "Execution",
        "Review run history, approvals and uncertain effects.",
        "maple/durable/client.py",
        "bench:Run history",
    ),
    _Area(
        "Time Travel",
        "Execution",
        "Replay a checkpoint and compare a branch with the original run.",
        "maple/timetravel/__init__.py",
        panel="travel",
    ),
    _Area(
        "Scheduler",
        "Execution",
        "Check placement capacity in a fleet session with scheduling enabled.",
        "tools/studio_scheduler.py",
        "Control Center",
        panel="placement",
    ),
    _Area(
        "Agent Pools",
        "Execution",
        "Inspect pool lifecycle in a fleet session with a controller.",
        "maple/durable/pool.py",
        "Control Center",
        panel="placement",
    ),
    _Area(
        "Task Management",
        "Execution",
        "Search for tasks in workflow records. Manage queues through the SDK.",
        "maple/task_management/task_queue.py",
        "Workflows",
        panel="placement",
    ),
    _Area(
        "Distributed Runtime",
        "Execution",
        "Inspect distributed connector state when configured.",
        "maple/connect/distributed.py",
        "bench:Distributed",
        panel="placement",
    ),
    _Area(
        "Connect",
        "Integrations",
        "Browse connector operations and approval requirements.",
        "python -m maple.connect --help",
        "bench:Connect",
        "connectors",
    ),
    _Area(
        "Adapters",
        "Integrations",
        "Translate messages between frameworks in the host runtime.",
        "maple/adapters/__init__.py",
        panel="connectors",
    ),
    _Area(
        "MCP",
        "Integrations",
        "Check tool mappings locally. Configure live bridges separately.",
        "maple/connect/mcp.py",
        panel="connectors",
    ),
    _Area(
        "Messaging Channels",
        "Integrations",
        "Inspect channel requirements without sending messages.",
        "maple/connect/messaging.py",
        panel="connectors",
    ),
    _Area(
        "Skills Hooks and Plugins",
        "Integrations",
        "Review host declarations and build a manifest without activating it.",
        "tools/_studio_extensions.py",
        "bench:Extensions",
    ),
    _Area(
        "Bot",
        "Applications",
        "Test cited answers with the sample corpus when Bot is installed.",
        "apps/maple-bot/src/maple_bot/__init__.py",
        "bench:Eval lab",
        "applications",
    ),
    _Area(
        "Workspace",
        "Applications",
        "Use the browser SDK for conversation state and runtime streams.",
        "apps/maple-workspace/workspace-sdk.js",
        panel="applications",
    ),
    _Area(
        "Web",
        "Applications",
        "Inspect a browser agent report from a local export.",
        "apps/maple-web/src/sdk.ts",
        "bench:Web report",
        "applications",
    ),
    _Area(
        "Web Network",
        "Applications",
        "Define routes and handoffs in a separate browser network.",
        "apps/maple-web/src/network.ts",
        panel="applications",
    ),
    _Area(
        "Observe",
        "Quality",
        "Inspect recorded spans and usage when a ledger is configured.",
        "python -m maple.observe --help",
        "Operations",
    ),
    _Area(
        "Evals",
        "Quality",
        "Compare recorded scores and execution costs.",
        "maple/autonomy/evaluation.py",
        "bench:Evals & Observe",
    ),
    _Area(
        "Test Harness",
        "Quality",
        "Run built-in scenarios against a cost limit as an author.",
        "maple/harness/runner.py",
        "bench:Graph lab",
    ),
    _Area(
        "Monitoring and Operations",
        "Operations",
        "Inspect workspace health and incidents. Rehearse recovery in the lab.",
        "python -m maple.operations --help",
        "Operations",
        "recovery",
    ),
    _Area(
        "Security and Identity",
        "Governance",
        "Inspect access rules. Directory administration requires a separate session.",
        "tools/studio_directory.py",
        "Access policy",
    ),
    _Area(
        "Governance Guardrails and HITL",
        "Governance",
        "Inspect proposals. Independent reviewers decide policy changes.",
        "maple/security/governance.py",
        "Review inbox",
    ),
    _Area(
        "Management Studio",
        "Operations",
        "Review the workspace overview and session scope.",
        "python -m tools.management_studio --help",
        "Overview",
        "settings",
    ),
)

_AUTHOR_VIEWS = {"bench:Builder", "bench:Graph lab", "bench:Routes", "bench:Eval lab"}


def catalog(role: str, control: bool, lab: bool) -> list[dict[str, str]]:
    """Project navigation for an authenticated session. Destinations enforce access."""
    if type(role) is not str or role not in ("author", "reviewer", "reader"):
        raise ValueError("Invalid workspace role")
    if type(control) is not bool or type(lab) is not bool:
        raise ValueError("Invalid workspace configuration")

    rows = []
    for area in _AREAS:
        target = area.target
        if (target in _AUTHOR_VIEWS and role != "author") or (
            target == "Control Center" and not control
        ):
            target = ""
        panel = ""
        if lab and (
            role == "author" or (role == "reviewer" and area.panel == "settings")
        ):
            panel = area.panel
        mode = "setup" if area.target else "standalone"
        if panel:
            mode = "lab"
        elif target:
            mode = "studio"
        rows.append(
            {
                "id": area.name.lower().replace(" ", "-"),
                "name": area.name,
                "group": area.group,
                "summary": area.summary,
                "target": target,
                "standalone": area.standalone,
                "mode": mode,
                "panel": panel,
            }
        )
    return rows
