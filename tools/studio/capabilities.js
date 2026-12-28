// A map of entry points, never a claim that a provider is connected or healthy.
export function capabilities({ role, control }) {
  const fleet = control ? "Control Center" : "";
  const policy = role === "author" ? "Draft grants and rules for independent review." : "Inspect published grants and rules.";
  const review = role === "reviewer" ? "Approve or reject pending policy changes." : "Inspect proposals and their review status.";
  return [
    ["Agents", "Agent registry", "Find agents by ID, advertised capability or lease status.", "Agents"],
    ["Workflows", "Run history", "Inspect execution stages, approval queues and older runs.", "Workbench"],
    ["Operations", "Workspace monitoring", "Investigate health, incidents and monitoring sources.", "Operations"],
    ["Observe", "Traces and usage", "Inspect retained spans, tokens and cost when a ledger is configured.", "Operations"],
    ["Governance", "Access policy", policy, "Access policy"],
    ["Governance", "Human review", review, "Review inbox"],
    ["Governance", "Decision audit", "Inspect retained policy decisions and export aggregate evidence.", "Audit"],
    ["Operations", "Fleet monitoring", "Compare cluster history and service targets in a fleet session.", fleet, "Fleet session"],
    ["Operations", "Notification delivery", "Check alerts and delivery history with the delivery profile.", fleet, "Fleet session"],
    ["Agents", "Placement and quotas", "Inspect scheduler capacity when a scheduler is configured.", fleet, "Fleet session"],
    ["Agents", "Pool lifecycle", "Check controller leases and reviewed pool changes in lifecycle mode.", fleet, "Fleet session"],
    ["Identity", "Organizations and users", "Manage membership, roles and approvals in Directory administration.", "", "Directory session"],
    ["Identity", "Sign-in and provisioning", "Configure MFA, OIDC and SCIM with the identity and directory tools."],
    ["Core", "Agent communication", "Use the SDK for messages, capabilities, routing and resource coordination."],
    ["Core", "Mailbox protocol", "Check structured AgentInbox and WorkBox addresses.", "Workbench"],
    ["Core", "Transport and discovery", "Configure brokers, NATS, registration and secure transport in the runtime."],
    ["Core", "Shared state", "Use state and persistence APIs for agent memory and recovery."],
    ["Workflows", "Workflow submission", "Submit durable workflows with a client and retain the receipt."],
    ["Workflows", "Graph design", "Build and validate workflow graphs in Graph Designer.", role === "author" ? "Workbench" : ""],
    ["Workflows", "Runtime guardrails", "Attach policy checks to execution boundaries in the runtime."],
    ["Harness", "Scenario testing", "Test agent output, approvals and costs with Harness fixtures. Hosts configure skills and hooks separately.", role === "author" ? "Workbench" : ""],
    ["Observe", "Agent and workflow evaluation", "Inspect recorded scores, latency, cost and usage.", "Workbench"],
    ["Connect", "Connector catalog", "Search built-in Connect operations and approval requirements.", "Workbench"],
    ["Connect", "Messaging channels", "Use the WhatsApp and Telegram adapters with approved channel configuration."],
    ["Bot", "Site assistants", "Try the built-in sample corpus if MAPLE Bot is installed.", role === "author" ? "Workbench" : ""],
    ["Web", "Browser agents", "Inspect a local MAPLE Web Observe export.", "Workbench"],
    ["Integrations", "Models and tools", "Configure LLM providers and MCP bridges in their respective runtimes."],
    ["Operations", "Backup and restore", "Compare two recovery manifests with independent digests.", "Workbench"],
    ["Recovery", "Gateway and writer failure", "Exercise disposable PostgreSQL clusters with studio_recovery_drill.", "", "Lab only"],
    ["Recovery", "Multi-site handoff", "Rehearse supervised fencing and replica recovery with studio_multisite_drill.", "", "Lab only"],
  ].map(([area, name, description, target, other = "Separate tool"]) => ({
    area, name, description, target, scope: !target ? other : (target === "Control Center" && name !== "Fleet monitoring") || area === "Observe" ? "Check setup" : "In Studio",
  }));
}
