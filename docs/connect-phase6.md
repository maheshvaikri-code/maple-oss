# MAPLE Connect Phase 6 · workplace readers

The workplace catalog adds 50 services to the [145 existing integrations](connect-phase5.md). Each operation answers one question about an approved resource. The private preview uses synthetic fixtures and local HTTPS. Live account permissions and provider behavior remain unverified.

## Find a service offline

```sh
python -m maple.connect workplace
python -m maple.connect workplace productivity
python -m maple.connect workplace collaboration
python -m maple.connect workplace hr
python -m maple.connect workplace itsm
```

The CLI returns JSON without contacting providers. A case-insensitive substring search matches category, operation or title. No matches return an empty list. A query longer than 128 characters returns `invalid` with exit status 3. Use an exact category comparison in Python for reporting. The inventory describes available profiles. Discover authorized tools with `Gateway.search` on the authenticated tenant and actor.

## Check the approval boundary

This example installs all 50 readers with synthetic bindings. It exercises denials without resolving any credentials or contacting providers.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.connect import Gateway, SQLiteAudit, workplace_inventory, workplace_reader

rows = workplace_inventory()
assert len(rows) == 50
operations = []
for row in rows:
    slug = row["operation"].split(".")[0]
    parts = tuple("sample" for _ in row["parameters"])
    operations.append(workplace_reader(
        slug, {"review": parts},
        host=None if row["host"] else "office.example",
    ))

with TemporaryDirectory() as directory:
    journal = SQLiteAudit(Path(directory) / "audit.sqlite")
    gateway = Gateway(
        operations,
        [("lab", "auditor", op.name) for op in operations],
        audit=journal,
        approve=lambda *_: False,
    )
    registry = gateway.registry("lab", "auditor")
    assert not gateway.search("other", "auditor")
    for op in operations:
        assert registry.execute(op.name, {"resource": "review"}).is_err()
        assert journal.recent("lab")[0]["event"] == "denied"
```

## Configure the host

Use one gateway per account and authorization policy. Each grant covers all aliases for its operation. Bind 1–256 aliases to tuples of exact provider identifiers, in the order shown in the reference. A single value needs a trailing comma, as in `("123",)`. Each alias and component begins with an ASCII letter or digit and contains up to 128 ASCII letters, digits, periods, underscores or hyphens. Other identifier formats are unsupported.

Only the host supplies a configurable DNS authority with optional port. Omit the scheme, path and credentials. Fixed authorities reject overrides. Enforce DNS and network policy, TLS verification, account selection and minimal token permissions outside the agent. The resolver receives the tenant and a credential alias, defaulting to the provider slug. Override this alias with the `credential` keyword. Supply a raw token for Bearer or named headers and a colon-separated username and password for Basic.

Authenticate the actor before creating a registry. Resolve aliases in the approval callback against the same trusted mapping. Show the account, operation and target to the reviewer. Reject unknown aliases before credential lookup. Remove stale registries after policy changes. Avoid personal data in aliases, principal IDs and logs.

```mermaid
flowchart LR
    A[Agent] --> R[Scoped registry]
    R --> G[Connect gateway]
    G --> J[Local event journal]
    G --> P{Grant and approval}
    P -->|Refused| D[Denied]
    P -->|Confirmed| H[Host resolver]
    H --> T[Configured target]
    T --> S[Single HTTPS GET]
    S --> V{Identity and field checks}
    V -->|Valid| M[One scalar]
    V -->|Invalid| F[Generic failure]
```

```mermaid
sequenceDiagram
    participant Agent
    participant Gateway
    participant Host
    participant Reader
    participant Service
    Agent->>Gateway: Operation and resource alias
    Gateway->>Gateway: Record start and verify grant and arguments
    Gateway->>Host: Request approval
    alt Refused
        Gateway-->>Agent: Record and return denied
    else Approved
        Gateway->>Host: Resolve tenant credential
        Gateway->>Reader: Invoke with alias and credential
        alt Unknown alias
            Reader-->>Gateway: Fail before HTTP
        else Configured
            Reader->>Service: Fixed GET
            Service-->>Reader: Response
            Reader-->>Gateway: Checked scalar or failure
        end
        Gateway-->>Agent: Record outcome and return
    end
```

Invalid configuration raises ConnectError with code `invalid`. Missing grants and refused calls return `denied` through Gateway.call. An approved unknown alias may resolve a credential before the reader fails with `failed`. Resolution, network, decoding and projection errors also produce `failed`. Expect HTTP 200 with a JSON object of at most 1 MiB. Each socket operation has a ten-second timeout. No retries or redirects.

## Privacy limits

A single status can reveal sensitive information. Grant HR access only to authorized reviewers. Employee and candidate lookups, raw documents and free-text results are outside the contract. The trusted host may receive additional fields in memory, so keep payload and header logging disabled. The [journal](adr/202-connect.md) records operational events without arguments, results or secrets. Retire synthetic trial data at completion or within 24 hours, whichever comes first. Reassess data flows and provider permissions before using live accounts.

## Repeat the checks

From the checkout with MAPLE and test dependencies available, run the following. The standalone trial requires an OpenSSL executable on PATH. It creates a temporary self-signed certificate, binds to loopback, verifies rejection before trust and exercises every configurable host through the gateway. Fixed hosts use the in-memory serializer tests. No system trust settings are changed.

```sh
python -m pytest -q -o addopts= tests/connect/test_workplace_*.py
PYTHONPATH="$PWD" python tests/connect/workplace_tls_trial.py
```

## Try a successful ticket lookup offline

The example below substitutes one synthetic response for the network connection. The trusted host binds the alias `printer` to a single ticket. The agent sees its numeric priority. The private description is discarded. The approval callback models a decision for this one fixture only. A deployed host must obtain a fresh decision for each call.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from maple.connect import Gateway, SQLiteAudit, workplace_reader

operation = workplace_reader(
    "freshservice", {"printer": ("9",)}, host="desk.example",
    credential="support",
)
grant = ("lab", "reviewer", operation.name)
args = {"resource": "printer"}
with TemporaryDirectory() as directory, patch("maple.connect.devops.HTTPSConnection") as https:
    journal = SQLiteAudit(Path(directory) / "events.sqlite")
    response = https.return_value.getresponse.return_value
    response.status = 200
    response.getheader.side_effect = lambda key, default=None: {
        "Content-Type": "application/json"
    }.get(key, default)
    response.read.return_value = b'{"ticket":{"id":9,"priority":3,"description":"private"}}'
    gateway = Gateway(
        [operation], [grant], audit=journal,
        approve=lambda *request: request == (*grant, args),
        resolve=lambda tenant, alias: {("lab", "support"): "fixture:X"}[tenant, alias],
    )
    result = gateway.registry("lab", "reviewer").execute(operation.name, args).unwrap()
    assert result == {"priority": 3}
    assert journal.recent("lab")[0]["event"] == "success"
```

### Resource and account checks

An identifier match within a response does not establish account ownership. For example, bind the Instatus component to its exact page in the approval policy. Prefer a dedicated read-only account. Where a suitable scope is unavailable, leave the reader disabled. Avoid substituting a broader permission or trimming identifiers to fit.

| Reader | Operator check | Limits of the answer |
|---|---|---|
| Google Calendar | Bind the event to the delegated account’s primary calendar. | An event status says nothing about a particular attendee’s response. |
| Google Tasks | Confirm both list and task. The reply identifies only the task. | A completion status does not verify the work independently. |
| Microsoft To Do and OneNote | Bind the delegated identity behind `/me`. Keep canonical identifiers unchanged. | Identifiers with unsupported punctuation or padding cannot be used. |
| Microsoft Planner | Confirm the plan and tenant before allowing a task. | A value from 0 to 100 reports recorded progress. |
| Google Forms | Ensure the quiz setting is returned. | An omitted setting fails validation. |
| Smartsheet | Restrict access to the intended sheet. | The host may receive a row even though the agent sees only a count. |
| Freshservice | For Basic authentication, use the API key as username and X as password. | Priority is a number from 1 through 4. |
| PagerDuty | Use a scoped OAuth token with service read access. | The result describes the service, not individual responders. |
| Basecamp | Verify the account together with the project ID. | The reply identifies only the project. |
| Google Meet | Use the canonical space identifier. | A meeting code is not a substitute for the canonical ID. |
| Confluence Cloud | Bind the approved site and use Basic email and API token. | Scope the grant to the specified space. |
| OpenProject | Use the literal username apikey and a dedicated token. | Scope the grant to the approved project. |
| WordPress | Use an application password for the intended site. | The post body is excluded from the requested fields. |
| Check | Use only a synthetic pay schedule. The configured host is the provider’s sandbox. | A frequency conveys neither a salary nor a payment instruction. |
| LearnUpon | Verify the course in the correct portal. | Zero or multiple returned courses fail validation. |
| Frappe HR | Use an exact leave type name that fits the identifier grammar. | The result describes the type, never a particular leave request. |

## Service reference

Pass the slug before `.read` to `workplace_reader`. Substitute parameters from left to right at the numbered positions. A configurable authority belongs to the host. The result column names the only key passed back to the caller. The linked modules include provider references, version headers and recognized status values. Unknown values fail validation.

### [Productivity](../maple/connect/workplace/productivity.py)

| Operation | GET target | Parameters | Credential | Result |
|---|---|---|---|---|
| asana.read | `app.asana.com/api/1.0/projects/{0}?opt_fields=gid,archived` | project_gid | bearer | archived |
| googlecalendar.read | `www.googleapis.com/calendar/v3/calendars/primary/events/{0}?fields=id,status` | event_id | bearer | status |
| googledocs.read | `docs.googleapis.com/v1/documents/{0}?fields=documentId,suggestionsViewMode` | document_id | bearer | suggestions_view |
| googleforms.read | `forms.googleapis.com/v1/forms/{0}?fields=formId,settings/quizSettings/isQuiz` | form_id | bearer | quiz |
| googlesheets.read | `sheets.googleapis.com/v4/spreadsheets/{0}?fields=spreadsheetId,properties/autoRecalc` | spreadsheet_id | bearer | recalculation |
| googleslides.read | `slides.googleapis.com/v1/presentations/{0}?fields=presentationId,slides/objectId` | presentation_id | bearer | slide_count |
| googletasks.read | `tasks.googleapis.com/tasks/v1/lists/{0}/tasks/{1}?fields=id,status` | list_id, task_id | bearer | status |
| microsofttodo.read | `graph.microsoft.com/v1.0/me/todo/lists/{0}` | list_id | bearer | shared |
| onenote.read | `graph.microsoft.com/v1.0/me/onenote/notebooks/{0}` | notebook_id | bearer | default |
| planner.read | `graph.microsoft.com/v1.0/planner/tasks/{0}` | task_id | bearer | percent_complete |
| smartsheet.read | `api.smartsheet.com/2.0/sheets/{0}?pageSize=1` | sheet_id | bearer | row_count |
| taiga.read | `configurable/api/v1/projects/{0}` | project_id | bearer | private |

### [Collaboration](../maple/connect/workplace/collaboration.py)

| Operation | GET target | Parameters | Credential | Result |
|---|---|---|---|---|
| basecamp.read | `3.basecampapi.com/{0}/projects/{1}.json` | account_id, project_id | bearer | status |
| blogger.read | `www.googleapis.com/blogger/v3/blogs/{0}?fields=id,posts/totalItems` | blog_id | bearer | post_count |
| canva.read | `api.canva.com/rest/v1/designs/{0}` | design_id | bearer | page_count |
| canvaslms.read | `configurable/api/v1/courses/{0}` | course_id | bearer | state |
| coda.read | `coda.io/apis/v1/folders/{0}` | folder_id | bearer | editable |
| confluence.read | `configurable/wiki/api/v2/spaces/{0}` | space_id | basic | status |
| googleclassroom.read | `classroom.googleapis.com/v1/courses/{0}?fields=id,courseState` | course_id | bearer | state |
| googlemeet.read | `meet.googleapis.com/v2/spaces/{0}?fields=name,config/accessType` | space_id | bearer | access |
| notion.read | `api.notion.com/v1/pages/{0}` | page_id | bearer | in_trash |
| openproject.read | `configurable/api/v3/projects/{0}` | project_id | basic | active |
| webflow.read | `api.webflow.com/v2/sites/{0}` | site_id | bearer | data_collection |
| wordpress.read | `configurable/wp-json/wp/v2/posts/{0}?_fields=id,status` | post_id | basic | status |

### [HR, scheduling and training](../maple/connect/workplace/hr.py)

| Operation | GET target | Parameters | Credential | Result |
|---|---|---|---|---|
| calcom.read | `api.cal.com/v2/schedules/{0}` | schedule | bearer | default |
| calendly.read | `api.calendly.com/event_types/{0}` | event_type | bearer | active |
| checkhq.read | `sandbox.checkhq.com/pay_schedules/{0}` | schedule | bearer | frequency |
| deputy.read | `configurable/api/v1/my/location/{0}` | location | bearer | active |
| frappehr.read | `configurable/api/resource/Leave%20Type/{0}` | leave_type | bearer | unpaid |
| freshteam.read | `configurable/api/job_postings/{0}` | posting | bearer | remote |
| hubstaff.read | `api.hubstaff.com/v2/projects/{0}` | project | bearer | billable |
| kimai.read | `configurable/api/projects/{0}` | project | bearer | visible |
| learnupon.read | `configurable/api/v1/courses?course_id={0}` | course | basic | cataloged |
| lever.read | `api.lever.co/v1/postings/{0}` | posting | bearer | state |
| toggl.read | `api.track.toggl.com/api/v9/workspaces/{0}/projects/{1}` | workspace, project | basic | active |
| workable.read | `configurable/spi/v3/jobs/{0}` | shortcode | bearer | confidential |

### [IT service management](../maple/connect/workplace/itsm.py)

| Operation | GET target | Parameters | Credential | Result |
|---|---|---|---|---|
| betterstack.read | `incidents.betterstack.com/api/v8/status-pages/{0}` | page | bearer | published |
| chatwoot.read | `app.chatwoot.com/api/v1/accounts/{0}/conversations/{1}` | account, conversation | bearer | status |
| freescout.read | `configurable/api/conversations/{0}` | conversation | header:X-FreeScout-API-Key | status |
| freshservice.read | `configurable/api/v2/tickets/{0}` | ticket | basic | priority |
| front.read | `api2.frontapp.com/conversations/{0}` | conversation | bearer | is_private |
| incidentio.read | `api.incident.io/v2/incidents/{0}` | incident | bearer | has_debrief |
| instatus.read | `api.instatus.com/v2/{0}/components/{1}` | page, component | bearer | status |
| ohdear.read | `ohdear.app/api/monitors/{0}` | monitor | bearer | status |
| pagerduty.read | `api.pagerduty.com/services/{0}` | service | bearer | status |
| rootly.read | `api.rootly.com/v1/incidents/{0}` | incident | bearer | private |
| servicenow.read | `configurable/api/now/table/incident/{0}?sysparm_fields=sys_id,active` | sys_id | basic | active |
| statuscake.read | `api.statuscake.com/v1/uptime/{0}` | test | bearer | paused |
| youtrack.read | `configurable/api/admin/projects/{0}?fields=id,archived` | project | bearer | archived |
| zammad.read | `configurable/api/v1/tickets/{0}` | ticket | bearer | article_count |
