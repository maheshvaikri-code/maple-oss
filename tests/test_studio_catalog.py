"""Coverage, route safety and isolation of the Studio inventory."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tools._studio_catalog import catalog

_ROOT = Path(__file__).resolve().parents[1]
_NAMES = (
    "Core, Protocol, Agent Runtime, Broker, Discovery, Communication, Mailbox, "
    "Resources, Agents SDK, Autonomy, Agent Harness, LLM, Model Gateway, "
    "Prompt Engine, "
    "Tool SDK, Middleware, Structured Generation, Agent Patterns, Memory, Knowledge, "
    "Retrieval, Advanced RAG, State, Context and Sessions, Workflows, Graph, "
    "Graph Designer, Orchestrator, Durable, Time Travel, Scheduler, Agent Pools, "
    "Task Management, Distributed Runtime, Connect, Adapters, MCP, Messaging Channels, "
    "Skills Hooks and Plugins, Bot, Workspace, Web, Web Network, Observe, Evals, "
    "Test Harness, Monitoring and Operations, Security and Identity, "
    "Governance Guardrails and HITL, Management Studio"
).split(", ")


@pytest.mark.parametrize("role", ["administrator", "Author", "", "author\n"])
def test_reject_unknown_role(role: str) -> None:
    with pytest.raises(ValueError):
        catalog(role, True, True)


@pytest.mark.parametrize(
    "role,control,lab", [(1, True, True), ("author", 1, True), ("author", True, 1)]
)
def test_reject_coercion(role: str, control: bool, lab: bool) -> None:
    with pytest.raises(ValueError):
        catalog(role, control, lab)


def test_standalone_entries_are_local_files_or_known_help_commands() -> None:
    rows = catalog("author", True, True)
    for entry in rows:
        value = entry["standalone"]
        if value.startswith("python "):
            assert value in {
                "python -m maple.connect --help",
                "python -m maple.designer --help",
                "python -m maple.observe --help",
                "python -m maple.operations --help",
                "python -m tools.management_studio --help",
            }
        else:
            assert re.fullmatch(r"(maple|apps|tools)/[a-z_0-9/-]+\.(py|js|ts)", value)
            assert (_ROOT / value).is_file()


@pytest.mark.parametrize("role", ["author", "reader", "reviewer"])
@pytest.mark.parametrize("lab", [False, True])
@pytest.mark.parametrize("control", [False, True])
def test_inventory(role: str, lab: bool, control: bool) -> None:
    rows = catalog(role, control, lab)
    assert len(rows) == len({row["id"] for row in rows}) == 50
    assert [row["name"] for row in rows] == _NAMES
    assert {row["group"] for row in rows} == {
        "Build",
        "Intelligence",
        "Execution",
        "Integrations",
        "Applications",
        "Quality",
        "Operations",
        "Governance",
    }
    assert json.loads(json.dumps(rows)) == rows
    panels = {row["panel"] for row in rows if row["panel"]}
    if lab and role == "author":
        assert panels == {
            "intelligence",
            "placement",
            "protocol",
            "team",
            "travel",
            "connectors",
            "applications",
            "recovery",
            "settings",
        }
    elif lab and role == "reviewer":
        assert panels == {"settings"}
    else:
        assert not panels
    targets = {row["target"] for row in rows}
    assert ("Control Center" in targets) == control
    assert "bench:Run history" in targets
    assert "bench:Connect" in targets
    author_views = {
        "bench:Builder",
        "bench:Graph lab",
        "bench:Routes",
        "bench:Eval lab",
    }
    if role == "author":
        assert author_views <= targets
    else:
        assert author_views.isdisjoint(targets)
    shell = (_ROOT / "tools/studio/studio.js").read_text("utf-8")
    pages = shell.split("const pages = [", 1)[1].split("];", 1)[0]
    bench = (_ROOT / "tools/studio/workbench.js").read_text("utf-8")
    for row in rows:
        assert set(row) == {
            "name",
            "id",
            "summary",
            "standalone",
            "target",
            "mode",
            "panel",
            "group",
        }
        assert all(type(value) is str for value in row.values())
        assert row["summary"].strip()
        assert row["id"] == row["name"].lower().replace(" ", "-")
        assert re.fullmatch("[a-z]+(-[a-z]+)*", row["id"])
        target = row["target"]
        if target.startswith("bench:"):
            assert json.dumps(target[6:]) in bench
        elif target:
            assert json.dumps(target) in pages
        if row["panel"]:
            assert row["mode"] == "lab"
        elif target:
            assert row["mode"] == "studio"
        else:
            assert row["mode"] in {"standalone", "setup"}


def test_untrusted_changes_do_not_affect_other_calls() -> None:
    first = catalog("author", True, True)
    first[0]["target"] = "https://example.invalid"
    assert catalog("author", True, True)[0]["target"] != first[0]["target"]


def test_author_lab_panel_assignments() -> None:
    panels = {row["id"]: row["panel"] for row in catalog("author", False, True)}
    for name, areas in {
        "placement": [
            "resources",
            "scheduler",
            "agent-pools",
            "task-management",
            "distributed-runtime",
        ],
        "protocol": ["core", "protocol", "broker", "communication", "discovery"],
        "intelligence": [
            "autonomy",
            "middleware",
            "structured-generation",
            "advanced-rag",
            "state",
            "context-and-sessions",
        ],
        "connectors": ["adapters"],
    }.items():
        assert all(panels[area] == name for area in areas)
