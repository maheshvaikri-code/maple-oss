# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read-only delivery status profiles. Return only recognized states.

Provider references and credential conventions (Bearer unless indicated):
Jenkins (Basic user:API-token, root installation, top-level job):
https://www.jenkins.io/doc/book/using/remote-access-api/
https://javadoc.jenkins.io/hudson/model/Run.html
Buildkite: https://buildkite.com/docs/apis/rest-api/builds
CircleCI (Circle-Token): https://circleci.com/docs/api/v2/index.html
Travis CI (Authorization token):
https://docs.travis-ci.com/user/triggering-builds/
https://github.com/travis-ci/travis-api/blob/master/lib/travis/api/v3/routes.rb
TeamCity: https://www.jetbrains.com/help/teamcity/rest/build.html
Drone: https://docs.drone.io/api/builds/build_info/
The response identifies the repository by numeric ID only. Configure that
ID alongside the path slugs so a renamed or replaced repo fails closed.
Argo CD (default application namespace):
https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/
Vercel (deployment ID, default token scope):
https://vercel.com/docs/rest-api/reference/endpoints/deployments/get-a-deployment-by-id-or-url
"""

from typing import Dict
from urllib.parse import urlsplit

from ..contract import ConnectError
from .profile import Data, Parts, Profile, field, require


def _state(data: Data, key: str, allowed: str) -> str:
    require(data.get("error") in (None, "") and not data.get("errors"))
    value = field(data, key, str)
    require(value in allowed.split())
    return value


def _number(data: Data, key: str, expected: str) -> None:
    value = field(data, key, int)
    require(value > 0 and str(value) == expected)


def _jenkins(data: Data, parts: Parts) -> Data:
    job, number = parts
    _number(data, "number", number)
    try:
        url = urlsplit(field(data, "url", str))
    except ValueError:
        raise ConnectError("failed") from None
    require(url.scheme == "https" and bool(url.hostname))
    require(url.path == f"/job/{job}/{number}/")
    building = field(data, "building", bool)
    if building and "result" in data and data["result"] is None:
        require(data.get("error") in (None, "") and not data.get("errors"))
        return {"building": True}
    result = _state(data, "result", "SUCCESS UNSTABLE FAILURE NOT_BUILT ABORTED")
    return {"building": building, "result": result}


def _buildkite(data: Data, parts: Parts) -> Data:
    org, pipeline, number = parts
    _number(data, "number", number)
    require(
        field(data, "url", str) == f"https://api.buildkite.com/v2/organizations/{org}"
        f"/pipelines/{pipeline}/builds/{number}"
    )
    return {
        "state": _state(
            data,
            "state",
            "scheduled running passed failing failed blocked canceled canceling "
            "skipped not_run waiting waiting_failed",
        )
    }


def _circleci(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {
        "status": _state(
            data,
            "status",
            "success running not_run failed error failing "
            "on_hold canceled unauthorized",
        )
    }


def _travisci(data: Data, parts: Parts) -> Data:
    _number(data, "id", parts[0])
    return {
        "state": _state(
            data,
            "state",
            "created received queued started passed failed errored canceled",
        )
    }


def _teamcity(data: Data, parts: Parts) -> Data:
    _number(data, "id", parts[0])
    state = _state(data, "state", "queued running finished")
    if state == "queued" and "status" not in data:
        return {"state": state}
    return {
        "state": state,
        "status": _state(data, "status", "SUCCESS FAILURE UNKNOWN ERROR"),
    }


def _drone(data: Data, parts: Parts) -> Data:
    _number(data, "number", parts[2])
    _number(data, "repo_id", parts[3])
    return {
        "status": _state(
            data,
            "status",
            "blocked declined pending running success failure "
            "killed error waiting skipped",
        )
    }


def _argocd(data: Data, parts: Parts) -> Data:
    require(field(data, "metadata.name", str) == parts[0])
    return {"sync": _state(data, "status.sync.status", "Synced OutOfSync Unknown")}


def _vercel(data: Data, parts: Parts) -> Data:
    require(field(data, "id", str) == parts[0])
    return {
        "readyState": _state(
            data, "readyState", "QUEUED BUILDING INITIALIZING READY ERROR CANCELED"
        )
    }


PROFILES: Dict[str, Profile] = {
    "jenkins": Profile(
        "Jenkins",
        "",
        ("job", "number"),
        "/job/{0}/{1}/api/json?tree=number,building,result,url",
        "basic",
        _jenkins,
    ),
    "buildkite": Profile(
        "Buildkite",
        "api.buildkite.com",
        ("org", "pipeline", "number"),
        "/v2/organizations/{0}/pipelines/{1}/builds/{2}?exclude_jobs=true",
        "bearer",
        _buildkite,
    ),
    "circleci": Profile(
        "CircleCI",
        "circleci.com",
        ("workflow_id",),
        "/api/v2/workflow/{0}",
        "circle-token",
        _circleci,
    ),
    "travisci": Profile(
        "Travis CI",
        "api.travis-ci.com",
        ("build_id",),
        "/build/{0}",
        "token",
        _travisci,
        headers=(("Travis-API-Version", "3"),),
    ),
    "teamcity": Profile(
        "TeamCity",
        "",
        ("build_id",),
        "/app/rest/builds/id:{0}?fields=id,state,status",
        "bearer",
        _teamcity,
    ),
    "drone": Profile(
        "Drone",
        "",
        ("owner", "repo", "number", "repo_id"),
        "/api/repos/{0}/{1}/builds/{2}",
        "bearer",
        _drone,
    ),
    "argocd": Profile(
        "Argo CD", "", ("application",), "/api/v1/applications/{0}", "bearer", _argocd
    ),
    "vercel": Profile(
        "Vercel",
        "api.vercel.com",
        ("deployment_id",),
        "/v13/deployments/{0}",
        "bearer",
        _vercel,
    ),
}
