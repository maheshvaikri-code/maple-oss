"""Closed web catalog, including optional disposable PostgreSQL verification."""

import os
import unittest
from dataclasses import replace
from unittest.mock import Mock
from uuid import uuid4

import platform_core as core

from maple.durable import Database, DurableClient, DurableError

KEY = "67fa520e-168f-4ace-96fa-e6c31517f281"
SUMMARY = dict(id=KEY, kind="summary", input=dict(values=[-4, 2, 8]))
COMPARE = dict(
    id=KEY,
    kind="compare",
    input=dict(budgetCents=5, maxDays=2, offers=[dict(cents=3, days=2, approved=True)]),
)


class PlatformTests(unittest.TestCase):
    def test_rejected_inputs_never_call_core(self) -> None:
        client = Mock(spec=DurableClient)
        for job in [
            {},
            dict(SUMMARY, id=KEY.upper()),
            dict(SUMMARY, kind=[]),
            dict(SUMMARY, kind="other"),
            dict(SUMMARY, principal="other"),
            dict(SUMMARY, input=dict(values=[1], extra=0)),
            dict(COMPARE, input=dict(offers=[])),
            *[
                dict(SUMMARY, input=dict(values=values))
                for values in [
                    [],
                    None,
                    [0] * 257,
                    [True],
                    [1.5],
                    ["0"],
                    [-1000001],
                    [1000001],
                ]
            ],
        ]:
            with self.subTest(job=job), self.assertRaises(ValueError):
                core.submit(client, job)
        for query in [
            {},
            dict(receipt=KEY, kind="unknown"),
            dict(receipt=KEY.upper(), kind="summary"),
            dict(receipt=KEY, kind="summary", workspace="x"),
        ]:
            with self.assertRaises(ValueError):
                core.status(client, query)
        self.assertEqual(client.mock_calls, [])

    def test_worker_refuses_unpinned_plan(self) -> None:
        db = Mock(spec=Database)
        db.call.return_value = False
        with self.assertRaisesRegex(DurableError, "PLAN_MISMATCH"):
            core.process(db, "web", "worker", "summary")

    def test_summary_extremes_and_reduction(self) -> None:
        for values in [
            [0],
            [1_000_000] * 256,
            [-1_000_000] * 256,
            list(range(-128, 128)),
        ]:
            payload = {"values": values}
            prior = {
                "sum": core._total(payload, {}, ""),
                "range": core._extrema(payload, {}, ""),
            }
            self.assertEqual(
                core._combine(payload, prior, ""),
                {"sum": sum(values), "min": min(values), "max": max(values)},
            )

    def test_status_rejects_wrong_plan_version_and_malformed_output(self) -> None:
        client = Mock(spec=DurableClient, db=Database("alice", "test"), workspace="web")
        query = dict(kind="summary", receipt=KEY)
        run = dict(
            workspace="web",
            principal="alice",
            workflow="web.summary",
            version="1",
            state="succeeded",
            stage=1,
            tasks=[dict(name="summary", policy="pure")],
        )
        client.status.return_value = dict(run, version="2")
        with self.assertRaises(ValueError):
            core.status(client, query)
        for invalid in [
            dict(run, stage=0),
            dict(run, tasks=[]),
            dict(run, state="unknown"),
        ]:
            client.status.return_value = invalid
            with self.assertRaises(DurableError):
                core.status(client, query)
        client.result.assert_not_called()
        client.status.return_value = run
        valid = dict(min=1, max=2, sum=3)
        for output in [
            {},
            {"summary": dict(valid, extra="secret")},
            {"summary": dict(valid, min=True)},
            {"summary": dict(valid, sum=256_000_001)},
            {"summary": dict(valid, max=0)},
        ]:
            client.result.return_value = output
            with self.assertRaises(DurableError):
                core.status(client, query)
        for state in ("running", "cancelled", "failed"):
            client.status.return_value = dict(run, state=state)
            self.assertEqual(core.status(client, query), dict(state=state, result=None))

    @unittest.skipUnless(
        os.getenv("MAPLE_TEST_WEB_PG") == "1", "requires disposable PostgreSQL"
    )
    def test_isolation_restart_replay_and_both_workflows(self) -> None:
        db = Database(
            user=os.environ["MAPLE_PG_USER"],
            database=os.environ["MAPLE_PG_DATABASE"],
            unix_sock=os.environ["MAPLE_PG_SOCKET"],
        )
        db.install()
        workspace = "web_" + uuid4().hex
        alice, bob, worker = [replace(db, user="p_" + uuid4().hex) for _ in range(3)]
        with db._transaction() as cur:
            for login in (alice, bob, worker):
                cur.execute(f'CREATE ROLE "{login.user}" LOGIN')
        core.install(db, workspace, alice.user, worker.user)
        db.grant(bob.user, workspace, "submitter")
        db.grant(alice.user, workspace + "_other", "submitter")
        client = DurableClient(alice, workspace)
        second = DurableClient(bob, workspace)
        receipt = core.submit(client, SUMMARY)
        query = dict(kind="summary", **receipt)
        self.assertEqual(core.status(client, query), dict(state="queued", result=None))
        with self.assertRaises(ValueError):
            core.submit(client, COMPARE)
        with self.assertRaises(ValueError):
            core.submit(client, dict(SUMMARY, input=dict(values=[1])))
        with self.assertRaises(ValueError):
            core.status(client, dict(query, kind="compare"))
        self.assertTrue(core.process(worker, workspace, "processor", "summary"))
        self.assertFalse(core.process(worker, workspace, "processor", "summary"))
        self.assertEqual(
            core.status(client, query),
            dict(state="succeeded", result=dict(sum=6, min=-4, max=8)),
        )
        self.assertEqual(core.submit(DurableClient(alice, workspace), SUMMARY), receipt)
        for other in [second, DurableClient(alice, workspace + "_other")]:
            with self.assertRaisesRegex(DurableError, "FORBIDDEN"):
                other.status(receipt["receipt"])
            with self.assertRaises(ValueError):
                core.status(other, query)
        db.grant(bob.user, workspace, "operator")
        with self.assertRaises(ValueError):
            core.status(second, query)
        comparison = core.submit(second, COMPARE)
        self.assertNotEqual(receipt, comparison)
        self.assertTrue(core.process(worker, workspace, "processor", "compare"))
        self.assertEqual(
            core.status(second, dict(kind="compare", **comparison)),
            dict(state="succeeded", result=dict(winner=0)),
        )
