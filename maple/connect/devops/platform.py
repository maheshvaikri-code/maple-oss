# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Single-resource platform GET contracts. Identity uses exact provider spelling.

Bearer tokens for Kubernetes deployment scale, Docker Hub (issued access
token), HCP Terraform, Grafana service accounts and Sentry projects.
https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/
https://docs.docker.com/reference/api/hub/latest/
https://developer.hashicorp.com/terraform/cloud-docs/api-docs/workspaces
https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/
https://docs.sentry.io/api/projects/retrieve-a-project/

Anonymous registry reads. npm supports unscoped names. PyPI and crates.io
require a specific version to avoid downloading the entire release history.
https://github.com/npm/registry/blob/main/docs/REGISTRY-API.md
https://docs.pypi.org/api/json/
https://github.com/rust-lang/crates.io/blob/main/src/controllers/version/metadata.rs
https://guides.rubygems.org/rubygems-org-api/
"""

import re
from typing import Dict

from .profile import Data, Parts, Profile, field, require


def _identify(data: Data, parts: Parts, *paths: str) -> None:
    require("error" not in data and "errors" not in data)
    require(tuple(field(data, path, str) for path in paths) == parts)


def _count(data: Data, path: str, bits: int = 63) -> int:
    count = field(data, path, int)
    require(0 <= count < 2**bits)
    return count


def _scale(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "metadata.namespace", "metadata.name")
    require(data.get("kind") == "Scale" and data.get("apiVersion") == "autoscaling/v1")
    return {"replicas": _count(data, "status.replicas", 31)}


def _repository(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "namespace", "name")
    return {"pull_count": _count(data, "pull_count")}


def _workspace(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "data.id")
    require(field(data, "data.type", str) == "workspaces")
    return {"locked": field(data, "data.attributes.locked", bool)}


def _dashboard(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "metadata.namespace", "metadata.name")
    require(
        data.get("kind") == "Dashboard"
        and data.get("apiVersion") == "dashboard.grafana.app/v1"
    )
    return {"generation": _count(data, "metadata.generation")}


def _project(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "organization.slug", "slug")
    return {"is_public": field(data, "isPublic", bool)}


def _latest(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "name")
    version = field(data, "version", str)
    require(re.fullmatch(r"[0-9][0-9A-Za-z.+-]{0,127}", version) is not None)
    return {"version": version}


def _release(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "info.name", "info.version")
    return {"version": parts[1], "yanked": field(data, "info.yanked", bool)}


def _crate(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "version.crate", "version.num")
    return {"version": parts[1], "yanked": field(data, "version.yanked", bool)}


PROFILES: Dict[str, Profile] = {
    "kubernetes": Profile(
        "Kubernetes deployment scale",
        "",
        ("namespace", "deployment"),
        "/apis/apps/v1/namespaces/{0}/deployments/{1}/scale",
        "bearer",
        _scale,
    ),
    "docker": Profile(
        "Docker Hub repository",
        "hub.docker.com",
        ("namespace", "repository"),
        "/v2/namespaces/{0}/repositories/{1}",
        "bearer",
        _repository,
    ),
    "terraform": Profile(
        "HCP Terraform workspace",
        "app.terraform.io",
        ("workspace_id",),
        "/api/v2/workspaces/{0}",
        "bearer",
        _workspace,
        headers=(("Content-Type", "application/vnd.api+json"),),
    ),
    "grafana": Profile(
        "Grafana dashboard",
        "",
        ("namespace", "dashboard"),
        "/apis/dashboard.grafana.app/v1/namespaces/{0}/dashboards/{1}",
        "bearer",
        _dashboard,
    ),
    "sentry": Profile(
        "Sentry project",
        "sentry.io",
        ("organization", "project"),
        "/api/0/projects/{0}/{1}/",
        "bearer",
        _project,
    ),
    "npm": Profile(
        "npm package",
        "registry.npmjs.org",
        ("package",),
        "/{0}/latest",
        "none",
        _latest,
    ),
    "pypi": Profile(
        "PyPI release",
        "pypi.org",
        ("project", "version"),
        "/pypi/{0}/{1}/json",
        "none",
        _release,
    ),
    "crates": Profile(
        "crates.io release",
        "crates.io",
        ("crate", "version"),
        "/api/v1/crates/{0}/{1}",
        "none",
        _crate,
    ),
    "rubygems": Profile(
        "RubyGems gem",
        "rubygems.org",
        ("gem",),
        "/api/v1/gems/{0}.json",
        "none",
        _latest,
    ),
}
