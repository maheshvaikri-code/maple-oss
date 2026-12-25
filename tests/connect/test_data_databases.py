# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Offline database metadata contracts."""

from typing import Dict, Tuple

import pytest

from maple.connect.contract import ConnectError
from maple.connect.data.databases import PROFILES
from maple.connect.devops.profile import Data, Parts

CASES: Dict[str, Tuple[Parts, Data]] = {
    "neon": (("demo",), {"project": {"id": "demo", "pg_version": 17}}),
    "supabase": (("ref1",), {"ref": "ref1", "status": "ACTIVE_HEALTHY"}),
    "bigquery": (
        ("lab", "events"),
        {
            "datasetReference": {"projectId": "lab", "datasetId": "events"},
            "creationTime": "1700000000000",
        },
    ),
    "firestore": (
        ("lab", "events"),
        {"name": "projects/lab/databases/events", "type": "FIRESTORE_NATIVE"},
    ),
    "cloudsql": (("lab", "db"), {"project": "lab", "name": "db", "state": "RUNNABLE"}),
    "cockroachdb": (("cr1",), {"id": "cr1", "state": "CREATED"}),
    "couchdb": (("orders",), {"db_name": "orders", "doc_count": 0}),
    "influxdb": (("b1",), {"id": "b1", "type": "user"}),
    "pinecone": (("idx",), {"name": "idx", "status": {"ready": False}}),
    "meilisearch": (("movies",), {"uid": "movies", "primaryKey": "movie_id"}),
    "typesense": (("films",), {"name": "films", "num_documents": 3}),
    "weaviate": (("Movie",), {"class": "Movie", "vectorIndexType": "hnsw"}),
    "elasticsearch": (
        ("lab",),
        {"cluster_name": "lab", "number_of_nodes": 2, "timed_out": False},
    ),
    "opensearch": (
        ("c1",),
        {
            "cluster_uuid": "c1",
            "version": {"distribution": "opensearch", "number": "2.19.0"},
        },
    ),
    "mongodb_atlas": (("group1",), {"id": "group1", "clusterCount": 1}),
}

EXPECTED: Dict[str, Tuple[str, Data]] = {
    "neon": ("/api/v2/projects/demo", {"pg_version": 17}),
    "supabase": ("/v1/projects/ref1", {"status": "ACTIVE_HEALTHY"}),
    "bigquery": (
        "/bigquery/v2/projects/lab/datasets/events"
        "?datasetView=METADATA&fields=datasetReference,creationTime",
        {"created_ms": 1700000000000},
    ),
    "firestore": (
        "/v1/projects/lab/databases/events?fields=name,type",
        {"type": "FIRESTORE_NATIVE"},
    ),
    "cloudsql": (
        "/v1/projects/lab/instances/db?fields=project,name,state",
        {"state": "RUNNABLE"},
    ),
    "cockroachdb": ("/api/v1/clusters/cr1", {"state": "CREATED"}),
    "couchdb": ("/orders", {"documents": 0}),
    "influxdb": ("/api/v2/buckets/b1", {"type": "user"}),
    "pinecone": ("/indexes/idx", {"ready": False}),
    "meilisearch": ("/indexes/movies", {"has_primary_key": True}),
    "typesense": ("/collections/films", {"documents": 3}),
    "weaviate": ("/v1/schema/Movie", {"vector_index": "hnsw"}),
    "elasticsearch": ("/_cluster/health", {"nodes": 2}),
    "opensearch": ("/", {"version": "2.19.0"}),
    "mongodb_atlas": ("/api/atlas/v2/groups/group1", {"clusters": 1}),
}


def test_database_inventory() -> None:
    assert CASES.keys() == EXPECTED.keys() == PROFILES.keys()
    assert len(CASES) == 15


@pytest.mark.parametrize("slug", CASES)
def test_database_contract(slug: str) -> None:
    profile = PROFILES[slug]
    parts, raw = CASES[slug]
    path, projected = EXPECTED[slug]
    assert len(parts) == len(profile.params)
    assert profile.path.format(*parts) == path
    assert profile.project(dict(raw, extra="private"), parts) == projected
    for index in range(len(parts)):
        wrong = parts[:index] + ("wrong",) + parts[index + 1 :]
        with pytest.raises(ConnectError):
            profile.project(raw, wrong)
    for key in (*raw, "error", "errors"):
        with pytest.raises(ConnectError):
            profile.project({**raw, key: []}, parts)
        with pytest.raises(ConnectError):
            profile.project({**raw, key: True}, parts)


@pytest.mark.parametrize(
    "slug,key",
    [
        ("couchdb", "doc_count"),
        ("elasticsearch", "number_of_nodes"),
        ("typesense", "num_documents"),
        ("mongodb_atlas", "clusterCount"),
        ("bigquery", "creationTime"),
    ],
)
def test_count_bounds(slug: str, key: str) -> None:
    parts, raw = CASES[slug]
    project = PROFILES[slug].project
    for bad in (-1, 2**63):
        with pytest.raises(ConnectError):
            project({**raw, key: str(bad) if slug == "bigquery" else bad}, parts)
    limit = 2**63 - 1
    assert (
        limit
        in project(
            {**raw, key: str(limit) if slug == "bigquery" else limit}, parts
        ).values()
    )


@pytest.mark.parametrize(
    "slug,invalid",
    [
        ("pinecone", {"status": {"ready": 1}}),
        ("neon", {"project": {"id": "demo", "pg_version": True}}),
        ("opensearch", {"version": {"number": "2.19.0", "distribution": "other"}}),
        (
            "opensearch",
            {"version": {"number": "https://invalid", "distribution": "opensearch"}},
        ),
        ("bigquery", {"creationTime": "1.0"}),
        ("supabase", {"status": "private"}),
        ("weaviate", {"vectorIndexType": "unknown"}),
    ],
)
def test_bad_metadata(slug: str, invalid: Data) -> None:
    parts, raw = CASES[slug]
    with pytest.raises(ConnectError):
        PROFILES[slug].project({**raw, **invalid}, parts)


def test_unset_primary_key() -> None:
    parts, raw = CASES["meilisearch"]
    assert PROFILES["meilisearch"].project(dict(raw, primaryKey=None), parts) == {
        "has_primary_key": False
    }
    with pytest.raises(ConnectError):
        PROFILES["meilisearch"].project({"uid": "movies"}, parts)
