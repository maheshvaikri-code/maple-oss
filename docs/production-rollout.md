# Onboard applications and promote one workspace at a time

Use a pilot and a wider cohort of **separate workspaces in the same PostgreSQL authority**. Each workspace keeps its own approvals, runs and worker credentials. Operators choose which work enters the pilot. This tool does not redistribute requests from an existing application.

## Choose a profile

| Profile | Application host | Evidence before promotion |
| --- | --- | --- |
| answer | [Bot and Workspace](production-dialog.md), [Fleet and Network](production-web-host.md) | Independently graded, signed Observe batches for the baseline and candidate |
| triage | [Agent Harness, Mailbox and A2A](production-tasks.md) | Local checks of the registered validator and classifier against fixed synthetic tasks |

Keep a separate private directory outside the checkout for each campaign. Start with a POSIX account, a reviewed checkout, Python 3.11+ and the dependencies from the [runtime guide](production-runtime.md). Select one version that has never carried traffic in any target workspace.

~~~sh
umask 077
mkdir "$HOME/maple-triage-r7"
export PLAN="$HOME/maple-triage-r7/plan.json"
cat > "$PLAN" <<'JSON'
{
  "schema": 1,
  "tenant": "northstar",
  "version": "r7",
  "profile": "triage",
  "applications": ["agent-harness", "mailbox", "a2a"],
  "workspaces": ["pilot", "orders"],
  "minimum_completed": 3
}
JSON
python -m tools.production_rollout --plan "$PLAN" prepare
~~~

Prepare creates an owner-only manifest per workspace. It can be repeated with identical inputs. A mismatching existing file stops the operation. Review the generated capability, application list, workspace order and per-workspace fingerprints. Retain the campaign pin through a separate trusted channel. The pin binds the declared plan and the generated releases. Independently verify the source build, provider and host session resolver.

Install each manifest with the existing **owner** command and grant only the required roles as described in the [production runbook](production-runtime.md#2-install-and-grant). Start the corresponding worker before proposing. Give the rollout operator and approver separate logins. They need status visibility on prior workspaces to verify progress. A graph observer grant for the exact prior capability is sufficient. Keep installation credentials out of both processes.

The application list records the intended host bindings and rejects incompatible profiles. Connect only the listed trusted host integrations to each generated manifest. The host still authenticates the sender, maps its project and enforces its own access rules. An application list alone cannot restrict direct PostgreSQL clients.

## Advance

Before **each** decision, the operator and approver must independently compare their campaign pin with the same trusted record and verify the current release revision. PostgreSQL records the deployment fingerprint and revision. The campaign pin stays on the host. Two campaigns can share a deployment fingerprint even when their minimum completion counts differ. Retain the reviewed plan, campaign pin, stage fingerprints and decision evidence together. These examples assume a new graph at revision zero. Run the proposal and approval in independently authenticated environments.

~~~sh
python -m tools.production_rollout --plan "$PLAN" check --pin "$PIN" --workspace pilot
python -m tools.production_rollout --plan "$PLAN" propose --pin "$PIN" --workspace pilot --revision 0
python -m tools.production_rollout --plan "$PLAN" approve --pin "$PIN" --workspace pilot --revision 1
~~~

Route a bounded set of synthetic tasks through the pilot. Wait for the minimum number of completions and check the quality of the actual outputs. Only then repeat the sequence with orders. Every attempt rechecks earlier workspaces. Stop when an earlier release is paused, lacks a worker, has an alert or has insufficient completions. A failed check does not change admission. A lost acknowledgement calls for checking status and revision before taking another action.

The campaign command is an opt-in host workflow. The database remains authoritative for grants, release revisions, active pins and independent approval. Existing individual release commands and Studio sessions do not enforce campaign policy. Reserve them for separately governed releases and emergency actions. Restrict access to those logins through the site's service manager.

## Stop or roll back

Stop new submissions and schedules for the affected workspace. Pause that capability using the current revision. Have an independent checker reject any remaining unwanted proposal. Pause does not stop already accepted work. Reconcile uncertain external effects before proceeding. Return to an earlier verified version through a new independent proposal and approval. Previously promoted workspaces stay unchanged until an operator explicitly acts on them.

## Require signed model evidence

For text releases, prepare a campaign like the following under a fresh, private directory. Replace the model, dataset, provider endpoint and policy numbers with reviewed values. The cost ceiling here is for **the complete candidate evaluation batch** in nanoUSD. It is independent of daily worker reservations.

~~~json
{
  "schema": 1,
  "tenant": "northstar",
  "version": "r8",
  "profile": "answer",
  "applications": ["bot", "workspace", "web-network", "web-fleet"],
  "workspaces": ["pilot", "orders"],
  "minimum_completed": 10,
  "endpoint": "http://127.0.0.1:6930/v1",
  "model": "qwen3-8b",
  "quality": {
    "producer": "judge",
    "dataset": "support",
    "cases": ["returns", "escalation"],
    "baseline": "stable",
    "minimum_bp": 9000,
    "maximum_drop_bp": 200,
    "maximum_cost_nusd": 1000000,
    "max_age_seconds": 86400
  }
}
~~~

Use the [Observe release evidence format](observe-ai-controls.md). The approved judge must label the candidate release with the **campaign pin** printed by prepare. It must label the baseline release with the independently declared baseline ID. Emit a priced model event and a paired evaluation for every named case in each batch. Use the configured model name for candidate events. Set event times from a synchronized clock. Keep the key and evidence files private and out of source control.

~~~sh
python -m tools.production_rollout --plan "$PLAN" verify --pin "$PIN" \
  --key-file "$JUDGE_KEY" --baseline-file "$BEFORE" --candidate-file "$AFTER"
~~~

Supply the same three evidence options to check, propose and approve. They verify the evidence again. Protect the verification process because the Observe shared key also permits signing. Run it under a trusted service supervisor with restricted argument and file access. Do not issue this key to application or browser users. A valid signature cannot establish judge calibration, truthful pricing or the representativeness of test questions. Retain the independent source data and release decision.
