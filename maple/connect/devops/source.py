# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Fixed GET lookups using canonical, case-sensitive resource identifiers.

GitHub bearer token (metadata read)
https://docs.github.com/en/rest/repos/repos#get-a-repository
GitLab PRIVATE-TOKEN (read_api, numeric project ID)
https://docs.gitlab.com/api/projects/
Bitbucket Cloud bearer access token (repository read)
https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/
Jira Cloud Basic email:API-token (site host, issue key)
https://developer.atlassian.com/cloud/jira/platform/rest/v3/api-group-issues/
Azure DevOps Entra bearer token (organization slug and project UUID)
https://learn.microsoft.com/en-us/rest/api/azure/devops/core/projects/get
Gitea and Forgejo Authorization token (read:repository)
https://docs.gitea.com/api/1.24/
https://forgejo.org/docs/latest/user/api/usage/
Redmine X-Redmine-API-Key (numeric issue ID)
https://www.redmine.org/projects/redmine/wiki/Rest_Issues
"""

from typing import Dict
from uuid import UUID

from ..contract import ConnectError
from .profile import Data, Parts, Profile, field, require


def _success(data: Data) -> None:
    require(
        type(data) is dict
        and not data.keys() & {"error", "errors", "message", "errorMessages"}
    )


def _repository(data: Data, parts: Parts) -> Data:
    _success(data)
    require(field(data, "full_name", str) == "/".join(parts))
    return {
        "private": field(data, "private", bool),
        "archived": field(data, "archived", bool),
    }


def _bitbucket(data: Data, parts: Parts) -> Data:
    _success(data)
    require(field(data, "full_name", str) == "/".join(parts))
    return {"private": field(data, "is_private", bool)}


def _gitlab(data: Data, parts: Parts) -> Data:
    _success(data)
    project_id = field(data, "id", int)
    require(0 < project_id < 2**63 and str(project_id) == parts[0])
    return {"archived": field(data, "archived", bool)}


def _jira(data: Data, parts: Parts) -> Data:
    _success(data)
    require(field(data, "key", str) == parts[0])
    category = field(data, "fields.status.statusCategory.key", str)
    require(category in ("new", "indeterminate", "done"))
    return {"category": category}


def _azure(data: Data, parts: Parts) -> Data:
    _success(data)
    organization, project_id = parts
    require(field(data, "id", str) == project_id)
    try:
        require(str(UUID(project_id)) == project_id)
    except ValueError as exc:
        raise ConnectError("failed") from exc
    # Azure returns either a modern or a legacy organization URL.
    suffix = f"/_apis/projects/{project_id}"
    require(
        field(data, "url", str)
        in (
            f"https://dev.azure.com/{organization}{suffix}",
            f"https://{organization}.visualstudio.com{suffix}",
        )
    )
    state = field(data, "state", str)
    require(
        state
        in ("deleting", "new", "wellFormed", "createPending", "unchanged", "deleted")
    )
    return {"state": state}


def _redmine(data: Data, parts: Parts) -> Data:
    _success(data)
    issue_id = field(data, "issue.id", int)
    require(0 < issue_id < 2**63 and str(issue_id) == parts[0])
    ratio = field(data, "issue.done_ratio", int)
    require(0 <= ratio <= 100)
    return {"done_ratio": ratio}


PROFILES: Dict[str, Profile] = {
    "github": Profile(
        "GitHub",
        "api.github.com",
        ("owner", "repo"),
        "/repos/{0}/{1}",
        "bearer",
        _repository,
        headers=(("Accept", "application/vnd.github+json"),),
    ),
    "gitlab": Profile(
        "GitLab",
        "gitlab.com",
        ("project_id",),
        "/api/v4/projects/{0}",
        "private-token",
        _gitlab,
    ),
    "bitbucket": Profile(
        "Bitbucket Cloud",
        "api.bitbucket.org",
        ("workspace", "repo_slug"),
        "/2.0/repositories/{0}/{1}",
        "bearer",
        _bitbucket,
    ),
    "jira": Profile(
        "Jira Cloud",
        "",
        ("issue_key",),
        "/rest/api/3/issue/{0}?fields=status",
        "basic",
        _jira,
    ),
    "azuredevops": Profile(
        "Azure DevOps",
        "dev.azure.com",
        ("organization", "project_id"),
        "/{0}/_apis/projects/{1}?api-version=7.1",
        "bearer",
        _azure,
    ),
    "gitea": Profile(
        "Gitea", "", ("owner", "repo"), "/api/v1/repos/{0}/{1}", "token", _repository
    ),
    "forgejo": Profile(
        "Forgejo", "", ("owner", "repo"), "/api/v1/repos/{0}/{1}", "token", _repository
    ),
    "redmine": Profile(
        "Redmine", "", ("issue_id",), "/issues/{0}.json", "x-redmine-api-key", _redmine
    ),
}
