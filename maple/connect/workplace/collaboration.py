# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read a single collaboration setting, state or count.

Use canonical IDs, not aliases or meeting codes. Bind the Basecamp account
during approval (only the project ID is echoed). Use Confluence site Basic
email:API-token, OpenProject apikey:token and WordPress application passwords.
Use authenticated access even for potentially public sites or courses.

https://developers.google.com/workspace/meet/api/reference/rest/v2/spaces/get
https://developers.google.com/workspace/classroom/reference/rest/v1/courses/get
https://raw.githubusercontent.com/basecamp/bc3-api/master/sections/projects.md
https://raw.githubusercontent.com/basecamp/bc3-api/master/README.md
https://developers.notion.com/reference/retrieve-a-page
https://developers.notion.com/reference/page
https://developer.atlassian.com/cloud/confluence/rest/v2/api-group-space/
https://developer.atlassian.com/cloud/confluence/basic-auth-for-rest-apis/
https://coda.io/developers/apis/v1
https://www.canva.dev/docs/connect/api-reference/designs/get-design/
https://developerdocs.instructure.com/services/canvas/resources/courses
https://developerdocs.instructure.com/services/canvas/oauth2/file.oauth
https://www.openproject.org/docs/api/endpoints/projects/
https://www.openproject.org/docs/api/introduction/
https://developer.wordpress.org/rest-api/reference/posts/
https://developer.wordpress.org/rest-api/using-the-rest-api/authentication/
https://developers.google.com/blogger/docs/3.0/reference/blogs/get
https://developers.google.com/blogger/docs/3.0/reference/blogs
https://developers.webflow.com/data/reference/sites/get
"""

from typing import Dict

from ..devops.profile import Data, Parts, Profile, field, require


def _numeric_id(data: Data, expected: str) -> None:
    value = field(data, "id", int)
    require(0 < value < 2**63 and str(value) == expected)


def _enum(data: Data, path: str, allowed: Parts) -> str:
    value = field(data, path, str)
    require(value in allowed)
    return value


def _meet(data: Data, parts: Parts) -> Data:
    require(field(data, "name", str) == "spaces/" + parts[0])
    return {
        "access": _enum(data, "config.accessType", ("OPEN", "TRUSTED", "RESTRICTED"))
    }


def _classroom(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    states = ("ACTIVE", "ARCHIVED", "PROVISIONED", "DECLINED", "SUSPENDED")
    return {"state": _enum(data, "courseState", states)}


def _basecamp(data: Data, parts: Parts) -> Data:
    _numeric_id(data, parts[1])
    return {"status": _enum(data, "status", ("active", "archived", "trashed"))}


def _notion(data: Data, parts: Parts) -> Data:
    require(field(data, "object", str) == "page")
    require(field(data, "id", str) == parts[0])
    return {"in_trash": field(data, "in_trash", bool)}


def _confluence(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {"status": _enum(data, "status", ("current", "archived"))}


def _coda(data: Data, parts: Parts) -> Data:
    require(field(data, "type", str) == "folder")
    require(field(data, "id", str) == parts[0])
    return {"editable": field(data, "canEdit", bool)}


def _canva(data: Data, parts: Parts) -> Data:
    require(field(data, "design.id", str) == parts[0])
    count = field(data, "design.page_count", int)
    require(1 <= count <= 10000)
    return {"page_count": count}


def _canvas(data: Data, parts: Parts) -> Data:
    _numeric_id(data, parts[0])
    states = ("unpublished", "available", "completed", "deleted")
    return {"state": _enum(data, "workflow_state", states)}


def _openproject(data: Data, parts: Parts) -> Data:
    _numeric_id(data, parts[0])
    return {"active": field(data, "active", bool)}


def _wordpress(data: Data, parts: Parts) -> Data:
    _numeric_id(data, parts[0])
    statuses = ("publish", "future", "draft", "pending", "private")
    return {"status": _enum(data, "status", statuses)}


def _blogger(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    count = field(data, "posts.totalItems", int)
    require(0 <= count <= 1000000)
    return {"post_count": count}


def _webflow(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {"data_collection": field(data, "dataCollectionEnabled", bool)}


PROFILES: Dict[str, Profile] = {
    "googlemeet": Profile(
        "Google Meet space",
        "meet.googleapis.com",
        ("space_id",),
        "/v2/spaces/{}?fields=name,config/accessType",
        "bearer",
        _meet,
    ),
    "googleclassroom": Profile(
        "Google Classroom course",
        "classroom.googleapis.com",
        ("course_id",),
        "/v1/courses/{}?fields=id,courseState",
        "bearer",
        _classroom,
    ),
    "basecamp": Profile(
        "Basecamp project",
        "3.basecampapi.com",
        ("account_id", "project_id"),
        "/{}/projects/{}.json",
        "bearer",
        _basecamp,
    ),
    "notion": Profile(
        "Notion page",
        "api.notion.com",
        ("page_id",),
        "/v1/pages/{}",
        "bearer",
        _notion,
        (("Notion-Version", "2026-03-11"),),
    ),
    "confluence": Profile(
        "Confluence Cloud space",
        "",
        ("space_id",),
        "/wiki/api/v2/spaces/{}",
        "basic",
        _confluence,
    ),
    "coda": Profile(
        "Coda folder", "coda.io", ("folder_id",), "/apis/v1/folders/{}", "bearer", _coda
    ),
    "canva": Profile(
        "Canva design",
        "api.canva.com",
        ("design_id",),
        "/rest/v1/designs/{}",
        "bearer",
        _canva,
    ),
    "canvaslms": Profile(
        "Canvas LMS course", "", ("course_id",), "/api/v1/courses/{}", "bearer", _canvas
    ),
    "openproject": Profile(
        "OpenProject project",
        "",
        ("project_id",),
        "/api/v3/projects/{}",
        "basic",
        _openproject,
        (("Accept", "application/hal+json"),),
    ),
    "wordpress": Profile(
        "WordPress post",
        "",
        ("post_id",),
        "/wp-json/wp/v2/posts/{}?_fields=id,status",
        "basic",
        _wordpress,
    ),
    "blogger": Profile(
        "Blogger blog",
        "www.googleapis.com",
        ("blog_id",),
        "/blogger/v3/blogs/{}?fields=id,posts/totalItems",
        "bearer",
        _blogger,
    ),
    "webflow": Profile(
        "Webflow site",
        "api.webflow.com",
        ("site_id",),
        "/v2/sites/{}",
        "bearer",
        _webflow,
    ),
}
