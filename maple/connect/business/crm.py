# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Single-resource CRM, support and marketing metadata GETs.

Use the organization's endpoint for Dynamics, Salesforce, Pipedrive,
Zendesk, Freshdesk and Gorgias. Basic credentials are API key:X for
Freshdesk and Campaign Monitor, username:API key for Gorgias.

https://developers.brevo.com/reference/get-email-campaign
https://www.campaignmonitor.com/api/v3-3/lists/
https://docs.customer.io/integrations/api/app/tag/automations/getcampaigns/
https://learn.microsoft.com/en-us/dynamics365/developer/reference/entities/opportunity
https://developers.freshdesk.com/api/#view_a_ticket
https://developers.gorgias.com/reference/get-ticket
https://developers.gorgias.com/reference/the-ticket-object
https://developer.helpscout.com/mailbox-api/endpoints/conversations/get/
https://developers.hubspot.com/docs/api-reference/legacy/crm/owners/guide
https://developers.intercom.com/docs/references/rest-api/api.intercom.io/conversations/retrieveconversation
https://developers.kit.com/api-reference/v5/broadcasts/get-a-broadcast
https://mailchimp.com/developer/marketing/api/campaigns/get
https://developers.mailerlite.com/api/campaigns
https://developers.pipedrive.com/docs/api/v1/Stages
https://pipedrive.readme.io/docs/pipedrive-api-v2-migration-guide
https://developer.salesforce.com/docs/platform/api-rest/guide/resources-sobject-retrieve-get.html
https://api.surveymonkey.com/v3/docs
https://www.typeform.com/developers/create/reference/retrieve-form/
https://developer.zendesk.com/api-reference/ticketing/groups/groups/
"""

from typing import Callable, Dict

from ..devops.profile import Data, Parts, Profile, field, require


def _identify(
    data: Data, parts: Parts, path: str = "id", *, numeric: bool = False
) -> None:
    require("error" not in data and "errors" not in data)
    if numeric:
        value = field(data, path, int)
        require(0 < value < 2**63 and (str(value),) == parts)
    else:
        require((field(data, path, str),) == parts)


def _flag(
    key: str, path: str, identity: str = "id", *, numeric: bool = False
) -> Callable[[Data, Parts], Data]:
    def project(data: Data, parts: Parts) -> Data:
        _identify(data, parts, identity, numeric=numeric)
        return {key: field(data, path, bool)}

    return project


def _brevo(data: Data, parts: Parts) -> Data:
    _identify(data, parts, numeric=True)
    kind = field(data, "type", str)
    require(kind in ("classic", "trigger"))
    return {"type": kind}


def _dynamics(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "opportunityid")
    state = field(data, "statecode", int)
    require(state in (0, 1, 2))
    return {"statecode": state}


def _freshdesk(data: Data, parts: Parts) -> Data:
    _identify(data, parts, numeric=True)
    priority = field(data, "priority", int)
    require(1 <= priority <= 4)
    return {"priority": priority}


def _helpscout(data: Data, parts: Parts) -> Data:
    _identify(data, parts, numeric=True)
    threads = field(data, "threads", int)
    require(0 <= threads < 2**31)
    return {"threads": threads}


def _mailchimp(data: Data, parts: Parts) -> Data:
    _identify(data, parts)
    status = field(data, "status", str)
    require(status in ("save", "paused", "schedule", "sending", "sent"))
    return {"status": status}


def _mailerlite(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "data.id")
    status = field(data, "data.status", str)
    require(status in ("draft", "sent", "ready"))
    return {"status": status}


def _pipedrive(data: Data, parts: Parts) -> Data:
    require(field(data, "success", bool))
    _identify(data, parts, "data.id", numeric=True)
    order = field(data, "data.order_nr", int)
    require(0 <= order < 2**31)
    return {"order_nr": order}


def _surveymonkey(data: Data, parts: Parts) -> Data:
    _identify(data, parts)
    questions = field(data, "question_count", int)
    require(0 <= questions < 2**31)
    return {"questions": questions}


PROFILES: Dict[str, Profile] = {
    "brevo": Profile(
        "Brevo email campaign",
        "api.brevo.com",
        ("campaign",),
        "/v3/emailCampaigns/{0}",
        "header:api-key",
        _brevo,
    ),
    "campaignmonitor": Profile(
        "Campaign Monitor list",
        "api.createsend.com",
        ("list",),
        "/api/v3.3/lists/{0}.json",
        "basic",
        _flag("confirmed_opt_in", "ConfirmedOptIn", "ListID"),
    ),
    "customerio": Profile(
        "Customer.io campaign",
        "api.customer.io",
        ("campaign",),
        "/v1/campaigns/{0}",
        "bearer",
        _flag("active", "campaign.active", "campaign.id", numeric=True),
    ),
    "dynamics365": Profile(
        "Dynamics 365 opportunity",
        "",
        ("opportunity",),
        "/api/data/v9.2/opportunities({0})?$select=opportunityid,statecode",
        "bearer",
        _dynamics,
    ),
    "freshdesk": Profile(
        "Freshdesk ticket", "", ("ticket",), "/api/v2/tickets/{0}", "basic", _freshdesk
    ),
    "gorgias": Profile(
        "Gorgias ticket",
        "",
        ("ticket",),
        "/api/tickets/{0}",
        "basic",
        _flag("spam", "spam", numeric=True),
    ),
    "helpscout": Profile(
        "Help Scout conversation",
        "api.helpscout.net",
        ("conversation",),
        "/v2/conversations/{0}",
        "bearer",
        _helpscout,
    ),
    "hubspot": Profile(
        "HubSpot owner",
        "api.hubapi.com",
        ("owner",),
        "/crm/v3/owners/{0}",
        "bearer",
        _flag("archived", "archived"),
    ),
    "intercom": Profile(
        "Intercom conversation",
        "api.intercom.io",
        ("conversation",),
        "/conversations/{0}",
        "bearer",
        _flag("open", "open"),
        (("Intercom-Version", "2.19"),),
    ),
    "kit": Profile(
        "Kit broadcast",
        "api.kit.com",
        ("broadcast",),
        "/v5/broadcasts/{0}",
        "header:X-Kit-Api-Key",
        _flag("public", "broadcast.public", "broadcast.id", numeric=True),
    ),
    "mailchimp": Profile(
        "Mailchimp campaign",
        "api.mailchimp.com",
        ("campaign",),
        "/3.0/campaigns/{0}?fields=id,status",
        "bearer",
        _mailchimp,
    ),
    "mailerlite": Profile(
        "MailerLite campaign",
        "connect.mailerlite.com",
        ("campaign",),
        "/api/campaigns/{0}",
        "bearer",
        _mailerlite,
    ),
    "pipedrive": Profile(
        "Pipedrive stage",
        "",
        ("stage",),
        "/api/v2/stages/{0}",
        "header:x-api-token",
        _pipedrive,
    ),
    "salesforce": Profile(
        "Salesforce opportunity",
        "",
        ("opportunity",),
        "/services/data/v64.0/sobjects/Opportunity/{0}?fields=Id,IsClosed",
        "bearer",
        _flag("closed", "IsClosed", "Id"),
    ),
    "surveymonkey": Profile(
        "SurveyMonkey survey",
        "api.surveymonkey.com",
        ("survey",),
        "/v3/surveys/{0}",
        "bearer",
        _surveymonkey,
    ),
    "typeform": Profile(
        "Typeform form",
        "api.typeform.com",
        ("form",),
        "/forms/{0}",
        "bearer",
        _flag("public", "settings.is_public"),
    ),
    "zendesk": Profile(
        "Zendesk group",
        "",
        ("group",),
        "/api/v2/groups/{0}",
        "bearer",
        _flag("default", "group.default", "group.id", numeric=True),
    ),
}
