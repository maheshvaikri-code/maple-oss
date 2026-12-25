# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read-only database and search metadata. Use credentials scoped to the target.

Bearer API tokens for Neon, Supabase management, CockroachDB Cloud, InfluxDB
OSS v2, Meilisearch and Weaviate (single-vector collections).
https://neon.com/docs/reference/api/projects/get-project
https://supabase.com/docs/reference/api/v1-get-project
https://docs.cockroachlabs.com/docs/cockroachcloud/cloud-api
https://docs.influxdata.com/influxdb/v2/api/buckets/
https://www.meilisearch.com/docs/reference/api/indexes/get-index
https://github.com/weaviate/weaviate/blob/main/openapi-specs/schema.json

Bearer OAuth access tokens for Google services and Atlas service accounts.
https://cloud.google.com/bigquery/docs/reference/rest/v2/datasets/get
https://cloud.google.com/firestore/docs/reference/rest/v1/projects.databases/get
https://cloud.google.com/sql/docs/mysql/admin-api/rest/v1/instances/get
https://www.mongodb.com/docs/api/doc/atlas-admin-api-v2/operation/operation-getgroup

Basic username:password on operator-configured HTTPS installations.
https://docs.couchdb.org/en/stable/api/database/common.html
https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-cluster-health
https://docs.opensearch.org/latest/api-reference/cluster-api/info/

Raw API keys in Api-Key (Pinecone) or X-TYPESENSE-API-KEY (Typesense).
https://docs.pinecone.io/reference/api/2025-10/control-plane/describe_index
https://typesense.org/docs/29.0/api/collections.html
"""

import re
from typing import Dict

from ..devops.profile import Data, Parts, Profile, field, require


def _identify(data: Data, parts: Parts, *paths: str) -> None:
    require("error" not in data and "errors" not in data)
    require(tuple(field(data, path, str) for path in paths) == parts)


def _count(data: Data, key: str) -> int:
    value = field(data, key, int)
    require(0 <= value < 2**63)
    return value


def _choice(data: Data, key: str, allowed: str) -> str:
    value = field(data, key, str)
    require(value in allowed.split())
    return value


def _neon(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "project.id")
    version = _count(data, "project.pg_version")
    require(0 < version < 100)
    return {"pg_version": version}


def _supabase(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "ref")
    return {
        "status": _choice(
            data,
            "status",
            "INACTIVE ACTIVE_HEALTHY ACTIVE_UNHEALTHY COMING_UP UNKNOWN GOING_DOWN "
            "INIT_FAILED REMOVED RESTORING UPGRADING PAUSING RESTORE_FAILED "
            "RESTARTING PAUSE_FAILED RESIZING PROMOTING RIGHTSIZING",
        )
    }


def _bigquery(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "datasetReference.projectId", "datasetReference.datasetId")
    value = field(data, "creationTime", str)
    require(re.fullmatch(r"[0-9]{1,19}", value) is not None)
    created = int(value)
    require(created < 2**63)
    return {"created_ms": created}


def _firestore(data: Data, parts: Parts) -> Data:
    _identify(data, ("projects/{0}/databases/{1}".format(*parts),), "name")
    return {"type": _choice(data, "type", "FIRESTORE_NATIVE DATASTORE_MODE")}


def _sql(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "project", "name")
    return {
        "state": _choice(
            data,
            "state",
            "RUNNABLE SUSPENDED PENDING_DELETE PENDING_CREATE MAINTENANCE FAILED "
            "ONLINE_MAINTENANCE REPAIRING",
        )
    }


def _cockroach(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "id")
    return {
        "state": _choice(
            data, "state", "CREATING CREATED CREATION_FAILED DELETED LOCKED"
        )
    }


def _couch(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "db_name")
    return {"documents": _count(data, "doc_count")}


def _influx(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "id")
    return {"type": _choice(data, "type", "user system")}


def _pinecone(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "name")
    return {"ready": field(data, "status.ready", bool)}


def _meili(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "uid")
    require("primaryKey" in data)
    if data["primaryKey"] is not None:
        field(data, "primaryKey", str)
    return {"has_primary_key": data["primaryKey"] is not None}


def _typesense(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "name")
    return {"documents": _count(data, "num_documents")}


def _weaviate(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "class")
    return {"vector_index": _choice(data, "vectorIndexType", "hnsw flat dynamic")}


def _elastic(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "cluster_name")
    require(not field(data, "timed_out", bool))
    return {"nodes": _count(data, "number_of_nodes")}


def _opensearch(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "cluster_uuid")
    require(field(data, "version.distribution", str) == "opensearch")
    version = field(data, "version.number", str)
    require(re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}", version) is not None)
    return {"version": version}


def _atlas(data: Data, parts: Parts) -> Data:
    _identify(data, parts, "id")
    return {"clusters": _count(data, "clusterCount")}


PROFILES: Dict[str, Profile] = {
    "neon": Profile(
        "Neon project",
        "console.neon.tech",
        ("project_id",),
        "/api/v2/projects/{0}",
        "bearer",
        _neon,
    ),
    "supabase": Profile(
        "Supabase project",
        "api.supabase.com",
        ("ref",),
        "/v1/projects/{0}",
        "bearer",
        _supabase,
    ),
    "bigquery": Profile(
        "Google BigQuery dataset",
        "bigquery.googleapis.com",
        ("project", "dataset"),
        "/bigquery/v2/projects/{0}/datasets/{1}"
        "?datasetView=METADATA&fields=datasetReference,creationTime",
        "bearer",
        _bigquery,
    ),
    "firestore": Profile(
        "Google Firestore named database",
        "firestore.googleapis.com",
        ("project", "database"),
        "/v1/projects/{0}/databases/{1}?fields=name,type",
        "bearer",
        _firestore,
    ),
    "cloudsql": Profile(
        "Google Cloud SQL instance",
        "sqladmin.googleapis.com",
        ("project", "instance"),
        "/v1/projects/{0}/instances/{1}?fields=project,name,state",
        "bearer",
        _sql,
    ),
    "cockroachdb": Profile(
        "CockroachDB Cloud cluster",
        "cockroachlabs.cloud",
        ("cluster_id",),
        "/api/v1/clusters/{0}",
        "bearer",
        _cockroach,
    ),
    "couchdb": Profile(
        "Apache CouchDB database", "", ("database",), "/{0}", "basic", _couch
    ),
    "influxdb": Profile(
        "InfluxDB OSS v2 bucket",
        "",
        ("bucket_id",),
        "/api/v2/buckets/{0}",
        "bearer",
        _influx,
    ),
    "pinecone": Profile(
        "Pinecone index",
        "api.pinecone.io",
        ("index",),
        "/indexes/{0}",
        "header:Api-Key",
        _pinecone,
        headers=(("X-Pinecone-Api-Version", "2025-10"),),
    ),
    "meilisearch": Profile(
        "Meilisearch index", "", ("index",), "/indexes/{0}", "bearer", _meili
    ),
    "typesense": Profile(
        "Typesense collection",
        "",
        ("collection",),
        "/collections/{0}",
        "header:X-TYPESENSE-API-KEY",
        _typesense,
    ),
    "weaviate": Profile(
        "Weaviate single-vector collection",
        "",
        ("collection",),
        "/v1/schema/{0}",
        "bearer",
        _weaviate,
    ),
    "elasticsearch": Profile(
        "Elasticsearch cluster health",
        "",
        ("cluster_name",),
        "/_cluster/health",
        "basic",
        _elastic,
    ),
    "opensearch": Profile(
        "OpenSearch cluster information",
        "",
        ("cluster_uuid",),
        "/",
        "basic",
        _opensearch,
    ),
    "mongodb_atlas": Profile(
        "MongoDB Atlas project",
        "cloud.mongodb.com",
        ("project_id",),
        "/api/atlas/v2/groups/{0}",
        "bearer",
        _atlas,
        headers=(("Accept", "application/vnd.atlas.2026-12-09+json"),),
    ),
}
