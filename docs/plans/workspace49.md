# Phase 49 · frozen private lab contracts

Base fea7e6c8. Python 3.11+, existing durable and security extras. Use PATH=/tmp/maple48/labenv/bin:$PWD/.venv/bin:/tmp/maple48/pg/bin:$PATH PYTHONPATH=$PWD:/tmp/maple48/deps TMPDIR=/tmp. Black, isort, flake8, python -m pytest -o addopts= -q. No worker commits. Read the brief and ADR 262.

## Identity

Only tools/_workspace_identity.py and tests/test_workspace_identity.py. Provide Identity(config: dict[str,dict[str,str]]) keyed by red.alice, red.bob, red.robin, blue.alice etc (nonempty subset). Values are exact Studio OIDC config objects. Reuse tools._studio_oidc.OIDC, require HTTPS 127.0.0.1 endpoints, single trusted issuer, unique subject mappings. Identity.begin(origin:str,body:dict) accepts exactly {account,binding} returning {url}. Identity.finish(origin,body) accepts exactly {account,binding,code,state} returning {key} with a new 15 minute random opaque bearer. Identity.resolve(key:str)->str returns account, Identity.logout(key:str)->None revokes immediately. Bound memory and synchronize. Deny failed authorization via PermissionError, malformed input ValueError. Test success, replay, expiry, revocation, mapping and failure using synthetic provider only.

## Agent workflow

Only tools/_workspace_agents.py and tests/test_workspace_agents.py. Provide catalog(port:int|None)->list[str] (displayable allowed tool names), execute(tenant:str,actor:str,question:str,history:list[dict],document:str,port:int|None,step:Callable[[str],None])->tuple[str,str,list[dict]]. History like Team.turn. Return draft max 1500 and source max 100 (empty source for a miss), and steps. Three deterministic specialists named router, researcher, evaluator in that order. Each calls step(name) before its work, hands structured results to the next and emits one dict exactly {agent:str,detail:str,tokens:int,passed:bool}. Detail is content-free fixed display text, tokens are actual lexical input token counts for that agent (max 8192 per step, enforce, raise OverflowError). Route to governed Connect handbook with follow-up context, or retrieve from provided plain text document (max 4096 UTF-8 bytes) using MAPLE retrieval, or use real dynamic Connect MCP discovery and invocation if operator provides loopback port and question starts with /mcp . Pin one safe read-only synthetic tool, document its contract. Evaluate grounding and withhold ungrounded answers. No remote services or model. Test positive and negative, actual local MCP, handoffs and bounds.

## Browser

Only apps/maple-workspace/enterprise.{html,css,js}, apps/maple-workspace/workspace-sdk.js and apps/maple-web/tests/workspace-enterprise.mjs. Parent serves / as enterprise.html plus /enterprise.css /enterprise.js /workspace-sdk.js and both existing logo paths. Same CSP. GET /mode returns {persistent:true,team:true,enterprise:true,sso:boolean}. Key login or SSO account field. SSO POST /auth/begin and /auth/finish as above without bearer. Use random hex binding 64 characters and account in sessionStorage only during login, remove on callback, consume /auth/callback?code=...&state=... (same HTML, immediately replace URL), never store key. POST /logout {} authenticated. All other POST JSON with bearer. /state {} and /decision (existing exact body) and /work {threadId,runId,question,document,parentRunId?} (document string <=4096 UTF-8 bytes, question <=500) return normal team state plus tools:string[], activity:[{agent,runId,threadId}] (authors only), archiveDays:number, each item adds archived:boolean, steps:[{agent,detail,tokens,passed}]. /archive {threadId,revision,archived:boolean} author completed only returns same state. Poll /state every 2s and during work to see active specialist. No actions on stale revisions. Preserve unsent edits. Include search of visible history, pending inbox, interactive generated form/table/chart from steps and state, file input, tool discovery. Reusable private same-origin browser client and component actually used. Test via python -m tests.workspace_enterprise_lab printing same array as tests.workspace_team_lab, Enter closes. Parent supplies launcher. Follow DESIGN.md. Test both themes, keyboard, mobile, zoom, failure, stale, actual state.

## Parent

Integrate after workers, implement PostgreSQL activity and admission, replay binding document hash, reversible retention, Studio controls and verification. /work is the only enterprise turn path. Keep earlier modes unchanged. Run full regressions, independent G4/G5 and scope audit.

## Integration and failure matrix

| Brief | Test | Boundary to verify |
|---|---|---|
| 1 | test_workspace_identity.py and test_workspace_enterprise.py | Signed MFA claim, tab, issuer, nonce, role, expiry, logout, no key fallback in SSO mode |
| 2 | test_workspace_enterprise.py and workspace-enterprise.mjs | Search within visible state, current submission only, retain unsent edit, completed receipt across restart, automatic age threshold, restore without destroying evidence |
| 3 | test_workspace_agents.py and test_workspace_enterprise.py | Actual loopback tool discovery, no unrestricted invocation, unsupported question, changed attachment on retry, budget and lease races, rollback |
| 4 | workspace-enterprise.mjs and Studio verification | Real server workflows, narrow width, themes, keyboard, zoom, failures and no raw conversation in Studio |

Use tenant row locks for admission and final commit only. Keep retrieval and MCP I/O outside transactions. A reservation must fence late results after expiry, and exact retries must bind both the question and attachment. Bound in-flight work per tenant and prevent duplicate concurrent tool calls on the same run. Track synthetic agent usage independently of model provider charges. Include a known-good handoff, an unsupported query and a tool refusal in the evaluation set.

For integration use a fresh temporary cluster on a private socket. Run the browser and two independent gateway processes, then close stdin for cleanup. Re-run Workspace, Studio and repository regressions from the integrated candidate. No active Qwen service required.

## Approved amendment

The operator approved synthetic tenant budget changes and reversible archiving only. Studio writers must use a separate, tenant-specific budget capability with an exact policy revision. No deletion, production effects or changes to earlier reader keys. The same-origin SDK contract is public at version 1.0.0 without registry publication. Document its exports and test against the gateway.
