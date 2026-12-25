# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Cloud metadata GETs. Use resource IDs, not aliases, with read-only tokens.

Bearer authentication, including Heroku Platform API v3 and Google/Azure
OAuth access tokens. GCE requires a project ID, Resource Manager a number.
https://docs.digitalocean.com/reference/api/reference/droplets/
https://techdocs.akamai.com/linode-api/reference/get-linode-instance
https://docs.hetzner.cloud/reference/cloud
https://api-docs.render.com/reference/retrieve-service
https://open-api.netlify.com/
https://developers.cloudflare.com/api/resources/zones/methods/get/
https://devcenter.heroku.com/articles/platform-api-reference
https://cloud.google.com/compute/docs/reference/rest/v1/instances/get
https://learn.microsoft.com/en-us/rest/api/compute/virtual-machines/get
https://cloud.google.com/resource-manager/reference/rest/v3/projects/get
https://cloud.google.com/pubsub/docs/reference/rest/v1/projects.topics/get
https://cloud.google.com/tasks/docs/reference/rest/v2/projects.locations.queues/get

Raw Keystone token for a host exposing Nova at /v2.1, Scaleway secret key
and Fastly API token respectively, each in its named header.
https://docs.openstack.org/api-ref/compute/
https://www.scaleway.com/en/developers/api/instance/
https://www.fastly.com/documentation/reference/api/services/service/
"""

from typing import Callable, Dict

from ..devops.profile import Data, Parts, Profile, field, require

_GCE = "/compute/v1/projects/{0}/zones/{1}/instances/{2}"
_VM = (
    "/subscriptions/{0}/resourceGroups/{1}/providers/"
    "Microsoft.Compute/virtualMachines/{2}"
)
_PROJECT = "projects/{0}"
_TOPIC = "projects/{0}/topics/{1}"
_QUEUE = "projects/{0}/locations/{1}/queues/{2}"


def _identify(
    data: Data, parts: Parts, path: str = "id", numeric: bool = False
) -> None:
    require("error" not in data and "errors" not in data)
    if numeric:
        value = field(data, path, int)
        require(0 < value < 2**63 and (str(value),) == parts)
    else:
        require((field(data, path, str),) == parts)


def _cpus(data: Data, path: str) -> Data:
    count = field(data, path, int)
    require(0 < count < 2**31)
    return {"vcpus": count}


def _droplet(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "droplet.id", numeric=True)
    return _cpus(data, "droplet.vcpus")


def _linode(data: Data, parts: Parts) -> Data:
    _identify(data, parts, numeric=True)
    return _cpus(data, "specs.vcpus")


def _hetzner(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "server.id", numeric=True)
    return {"locked": field(data, "server.locked", bool)}


def _render(data: Data, parts: Parts) -> Data:
    _identify(data, parts)
    kind = field(data, "type", str)
    require(
        kind
        in (
            "static_site",
            "web_service",
            "private_service",
            "background_worker",
            "cron_job",
        )
    )
    return {"type": kind}


def _flag(key: str) -> Callable[[Data, Parts], Data]:
    def project(data: Data, parts: Parts) -> Data:
        _identify(data, parts)
        return {key: field(data, key, bool)}

    return project


def _cloudflare(data: Data, parts: Parts) -> Data:
    require(
        "error" not in data
        and field(data, "success", bool)
        and field(data, "errors", list) == []
    )
    return _flag("paused")(field(data, "result", dict), parts)


def _gce(data: Data, parts: Parts) -> Data:
    require("error" not in data and "errors" not in data)
    path = _GCE.format(*parts)
    require(
        field(data, "selfLink", str)
        in (
            "https://www.googleapis.com" + path,
            "https://compute.googleapis.com" + path,
        )
    )
    return {"deletion_protection": field(data, "deletionProtection", bool)}


def _state(data: Data, path: str, *states: str) -> Data:
    state = field(data, path, str)
    require(state in states)
    return {"state": state}


def _azure(data: Data, parts: Parts) -> Data:
    _identify(data, (_VM.format(*parts),))
    return _state(
        data,
        "properties.provisioningState",
        "Creating",
        "Updating",
        "Deleting",
        "Succeeded",
        "Failed",
        "Canceled",
        "Migrating",
    )


def _nova(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "server.id")
    return _state(
        data,
        "server.status",
        "ACTIVE",
        "BUILD",
        "DELETED",
        "ERROR",
        "HARD_REBOOT",
        "MIGRATING",
        "PASSWORD",
        "PAUSED",
        "REBOOT",
        "REBUILD",
        "RESCUE",
        "RESIZE",
        "REVERT_RESIZE",
        "SHELVED",
        "SHELVED_OFFLOADED",
        "SHUTOFF",
        "SOFT_DELETED",
        "SUSPENDED",
        "UNKNOWN",
        "VERIFY_RESIZE",
    )


def _scaleway(data: Data, parts: Parts) -> Data:
    _identify(data, parts[1:], "server.id")
    require(field(data, "server.zone", str) == parts[0])
    return _state(
        data,
        "server.state",
        "running",
        "stopped",
        "stopped in place",
        "starting",
        "stopping",
        "locked",
    )


def _google(name: str, *states: str) -> Callable[[Data, Parts], Data]:
    def project(data: Data, parts: Parts) -> Data:
        _identify(data, (name.format(*parts),), "name")
        return _state(data, "state", *states)

    return project


PROFILES: Dict[str, Profile] = {
    "droplet": Profile(
        "DigitalOcean Droplet",
        "api.digitalocean.com",
        ("droplet_id",),
        "/v2/droplets/{0}",
        "bearer",
        _droplet,
    ),
    "linode": Profile(
        "Akamai Linode instance",
        "api.linode.com",
        ("instance_id",),
        "/v4/linode/instances/{0}",
        "bearer",
        _linode,
    ),
    "hetzner": Profile(
        "Hetzner Cloud server",
        "api.hetzner.cloud",
        ("server_id",),
        "/v1/servers/{0}",
        "bearer",
        _hetzner,
    ),
    "render": Profile(
        "Render service",
        "api.render.com",
        ("service_id",),
        "/v1/services/{0}",
        "bearer",
        _render,
    ),
    "netlify": Profile(
        "Netlify site",
        "api.netlify.com",
        ("site_id",),
        "/api/v1/sites/{0}",
        "bearer",
        _flag("force_ssl"),
    ),
    "cloudflare": Profile(
        "Cloudflare zone",
        "api.cloudflare.com",
        ("zone_id",),
        "/client/v4/zones/{0}",
        "bearer",
        _cloudflare,
    ),
    "heroku": Profile(
        "Heroku app",
        "api.heroku.com",
        ("app_id",),
        "/apps/{0}",
        "bearer",
        _flag("maintenance"),
        headers=(("Accept", "application/vnd.heroku+json; version=3"),),
    ),
    "gce": Profile(
        "Google Compute Engine instance",
        "compute.googleapis.com",
        ("project", "zone", "instance"),
        _GCE + "?fields=selfLink,deletionProtection",
        "bearer",
        _gce,
    ),
    "azurevm": Profile(
        "Azure virtual machine",
        "management.azure.com",
        ("subscription", "resource_group", "vm"),
        _VM + "?api-version=2025-04-01",
        "bearer",
        _azure,
    ),
    "nova": Profile(
        "OpenStack Nova server",
        "",
        ("server_id",),
        "/v2.1/servers/{0}",
        "header:X-Auth-Token",
        _nova,
    ),
    "scaleway": Profile(
        "Scaleway instance",
        "api.scaleway.com",
        ("zone", "server_id"),
        "/instance/v1/zones/{0}/servers/{1}",
        "header:X-Auth-Token",
        _scaleway,
    ),
    "fastly": Profile(
        "Fastly service",
        "api.fastly.com",
        ("service_id",),
        "/service/{0}",
        "header:Fastly-Key",
        _flag("paused"),
    ),
    "gcpproject": Profile(
        "Google Cloud Resource Manager project",
        "cloudresourcemanager.googleapis.com",
        ("project_number",),
        "/v3/" + _PROJECT + "?fields=name,state",
        "bearer",
        _google(_PROJECT, "ACTIVE", "DELETE_REQUESTED"),
    ),
    "pubsub": Profile(
        "Google Cloud Pub/Sub topic",
        "pubsub.googleapis.com",
        ("project", "topic"),
        "/v1/" + _TOPIC + "?fields=name,state",
        "bearer",
        _google(_TOPIC, "ACTIVE", "INGESTION_RESOURCE_ERROR"),
    ),
    "cloudtasks": Profile(
        "Google Cloud Tasks queue",
        "cloudtasks.googleapis.com",
        ("project", "location", "queue"),
        "/v2/" + _QUEUE + "?fields=name,state",
        "bearer",
        _google(_QUEUE, "RUNNING", "PAUSED", "DISABLED"),
    ),
}
