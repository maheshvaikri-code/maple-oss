# 286 · Scoped offline workflow releases

Extend the private unified lab /api/submissions under the existing role, project, policy and review-key checks. Require explicit scope. Use Home and Store for definitions only. Fresh approval after restart. No user code. Graphify unavailable, traced the router, submissions and project home directly.

## Frozen internal contract

tools._studio_workflow_plan.validate(plan) -> None raises ValueError. execute(plan, value) -> JSON object {status:"completed"|"failed",output:scalar|null,trace:[{step,handler,attempt,status,output,...}]}. Input value type string (max 128 ASCII printable) or integer (-1000000..1000000). Plan exact shape
```
{name, inputType:"string"|"integer", outputType:"string"|"integer", output:"stepName", trigger:"manual"|"event"|"schedule", event:"invoice", interval:60, steps:[{name,handler:"identity"|"uppercase"|"length"|"double"|"agent-triage"|"flaky"|"slow"|"fail",source:"input"|earlierStepName,group:"",when:"", retries:0, timeout:100, onError:"stop"|"continue"}]}
```
Valid identifiers [A-Za-z][A-Za-z0-9_]{0,62}, step input reserved. 1–64 unique steps. Nonempty group names consecutive parallel batches, sources only from earlier batches. when empty or string equals source rendered as text. retries 0–3, timeout 1–5000 ms simulated clock, interval 1–86400 seconds. identity/flaky/slow/fail preserve type, uppercase string, length string to integer, double integer, agent-triage accepts either and emits string. Validate mapping types and output. Simulated slow costs 500 ms, flaky fails first attempt. Missing source skipped. Missing final output fails. Bound intermediate values. No external calls.

tools._studio_workflow_library.Library(home,tenant,workspace,environment).request(role,body,policy) under submissions lock, policy is str. Caller verifies review key and strips key for decide. All requests include op:"workflow", action, plus fields below. All responses return full scoped snapshot {persistent:bool,items:[{id:string, label:string,revision:int,archived:bool,versions:[{draft:{name,steps:[strings],budget:string},plan:object|null,at:ISOstring}],active:int|null,pending:int|null,due:int|null}],runs:[{id:string,label,version:int,at:ISOstring,kind:string,status,output,trace}],audit:[{at,role,action,label,version}],now:int}. Version numbers 1-based. due/now epoch seconds. Optional result for preview or replay. Reviewer sees only submitted release plans and runs (redact unsubmitted versions as null, omit unsubmitted items). Action fields
- list (both)
- save id (empty creates),revision (0 creates),label,draft,plan (null to save incomplete, otherwise validate and require step names and name match draft). Label unique identifier. Increment revision on every item mutation. Versions append on save only.
- archive or unarchive id,revision. Block pending or active. 
- propose id,revision,version for deployment or rollback. decide id,revision,approve:boolean (reviewer only, wire also key). Reject stale policy. deactivate id,revision clears active, prevent pending.
- preview plan,value (author), returns result. run id,revision,value,kind:"manual"|"event"|"schedule",event:string,nonce:unique identifier. Manual allowed always, event must match, schedule only when due. Deduplicate. replay runId (both) returns recorded result without executing.
Bound data and evidence. ValueError invalid, Conflict stale/unavailable, DurableError FORBIDDEN wrong role. No key persistence.
