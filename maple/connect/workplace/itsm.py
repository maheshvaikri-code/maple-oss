# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read one service desk, incident or uptime property.

Bind Instatus components to their owning page at approval time. The reply
identifies only the component. Use Freshservice API key:X, ServiceNow basic
integration credentials and PagerDuty scoped OAuth (services.read).

https://betterstack.com/docs/uptime/api/get-a-single-status-page/
https://developers.chatwoot.com/api-reference/conversations/conversation-details
https://api-docs.freescout.net/
https://api.freshservice.com/v2/
https://dev.frontapp.com/reference/get-conversation-by-id
https://dev.frontapp.com/reference/conversations
https://docs.incident.io/api-reference/incidents-v2/show
https://instatus.com/help/api
https://help.instatus.com/help/api/components
https://ohdear.app/docs/api/monitors
https://docs.pagerduty.com/developer/api/reference/rest/services/get-service
https://docs.pagerduty.com/developer/oauth-functionality
https://docs.rootly.com/api-reference/incidents/retrieves-an-incident
https://www.servicenow.com/docs/r/api-reference/rest-apis/c_TableAPI.html
https://developers.statuscake.com/api/
https://www.jetbrains.com/help/youtrack/devportal/resource-api-admin-projects.html
https://www.jetbrains.com/help/youtrack/devportal/api-usecase-get-project-and-organization-data.html
https://docs.zammad.org/en/latest/api/ticket/
https://docs.zammad.org/en/latest/api/intro.html
"""

from typing import Dict

from ..devops.profile import Data, Parts, Profile, field, require


def _number(data: Data, path: str, expected: str) -> None:
    value = field(data, path, int)
    require(0 < value < 2**63 and str(value) == expected)


def _status(data: Data, path: str, allowed: Parts) -> Data:
    status = field(data, path, str)
    require(status in allowed)
    return {"status": status}


def _betterstack(data: Data, parts: Parts) -> Data:
    require(field(data, "data.id", str) == parts[0])
    require(field(data, "data.type", str) == "status_page")
    return {"published": field(data, "data.attributes.published", bool)}


def _chatwoot(data: Data, parts: Parts) -> Data:
    _number(data, "account_id", parts[0])
    _number(data, "id", parts[1])
    return _status(data, "status", ("open", "resolved", "pending"))


def _freescout(data: Data, parts: Parts) -> Data:
    _number(data, "id", parts[0])
    return _status(data, "status", ("active", "pending", "closed", "spam"))


def _freshservice(data: Data, parts: Parts) -> Data:
    _number(data, "ticket.id", parts[0])
    priority = field(data, "ticket.priority", int)
    require(1 <= priority <= 4)
    return {"priority": priority}


def _front(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {"is_private": field(data, "is_private", bool)}


def _incidentio(data: Data, parts: Parts) -> Data:
    require(field(data, "incident.id", str) == parts[0])
    return {"has_debrief": field(data, "incident.has_debrief", bool)}


def _instatus(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[1])
    return _status(
        data,
        "status",
        (
            "OPERATIONAL",
            "UNDERMAINTENANCE",
            "DEGRADEDPERFORMANCE",
            "PARTIALOUTAGE",
            "MAJOROUTAGE",
        ),
    )


def _ohdear(data: Data, parts: Parts) -> Data:
    _number(data, "id", parts[0])
    return _status(
        data,
        "summarized_check_result",
        ("succeeded", "warning", "failed", "pending"),
    )


def _pagerduty(data: Data, parts: Parts) -> Data:
    require(field(data, "service.id", str) == parts[0])
    return _status(
        data,
        "service.status",
        ("active", "warning", "critical", "maintenance", "disabled"),
    )


def _rootly(data: Data, parts: Parts) -> Data:
    require(field(data, "data.id", str) == parts[0])
    require(field(data, "data.type", str) == "incidents")
    return {"private": field(data, "data.attributes.private", bool)}


def _servicenow(data: Data, parts: Parts) -> Data:
    require(field(data, "result.sys_id", str) == parts[0])
    active = field(data, "result.active", str)
    require(active in ("true", "false"))
    return {"active": active == "true"}


def _statuscake(data: Data, parts: Parts) -> Data:
    require(field(data, "data.id", str) == parts[0])
    return {"paused": field(data, "data.paused", bool)}


def _youtrack(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {"archived": field(data, "archived", bool)}


def _zammad(data: Data, parts: Parts) -> Data:
    _number(data, "id", parts[0])
    count = field(data, "article_count", int)
    require(0 <= count < 2**31)
    return {"article_count": count}


PROFILES: Dict[str, Profile] = {
    "betterstack": Profile(
        "Better Stack status page",
        "incidents.betterstack.com",
        ("page",),
        "/api/v8/status-pages/{0}",
        "bearer",
        _betterstack,
    ),
    "chatwoot": Profile(
        "Chatwoot support conversation",
        "app.chatwoot.com",
        ("account", "conversation"),
        "/api/v1/accounts/{0}/conversations/{1}",
        "bearer",
        _chatwoot,
    ),
    "freescout": Profile(
        "FreeScout conversation",
        "",
        ("conversation",),
        "/api/conversations/{0}",
        "header:X-FreeScout-API-Key",
        _freescout,
    ),
    "freshservice": Profile(
        "Freshservice ticket",
        "",
        ("ticket",),
        "/api/v2/tickets/{0}",
        "basic",
        _freshservice,
    ),
    "front": Profile(
        "Front support conversation",
        "api2.frontapp.com",
        ("conversation",),
        "/conversations/{0}",
        "bearer",
        _front,
    ),
    "incidentio": Profile(
        "incident.io incident",
        "api.incident.io",
        ("incident",),
        "/v2/incidents/{0}",
        "bearer",
        _incidentio,
    ),
    "instatus": Profile(
        "Instatus component",
        "api.instatus.com",
        ("page", "component"),
        "/v2/{0}/components/{1}",
        "bearer",
        _instatus,
        (("Content-Type", "application/json"),),
    ),
    "ohdear": Profile(
        "Oh Dear monitor",
        "ohdear.app",
        ("monitor",),
        "/api/monitors/{0}",
        "bearer",
        _ohdear,
    ),
    "pagerduty": Profile(
        "PagerDuty service",
        "api.pagerduty.com",
        ("service",),
        "/services/{0}",
        "bearer",
        _pagerduty,
        (("Accept", "application/vnd.pagerduty+json;version=2"),),
    ),
    "rootly": Profile(
        "Rootly incident",
        "api.rootly.com",
        ("incident",),
        "/v1/incidents/{0}",
        "bearer",
        _rootly,
    ),
    "servicenow": Profile(
        "ServiceNow incident",
        "",
        ("sys_id",),
        "/api/now/table/incident/{0}?sysparm_fields=sys_id,active",
        "basic",
        _servicenow,
    ),
    "statuscake": Profile(
        "StatusCake uptime check",
        "api.statuscake.com",
        ("test",),
        "/v1/uptime/{0}",
        "bearer",
        _statuscake,
    ),
    "youtrack": Profile(
        "YouTrack helpdesk project",
        "",
        ("project",),
        "/api/admin/projects/{0}?fields=id,archived",
        "bearer",
        _youtrack,
    ),
    "zammad": Profile(
        "Zammad ticket",
        "",
        ("ticket",),
        "/api/v1/tickets/{0}",
        "bearer",
        _zammad,
    ),
}
