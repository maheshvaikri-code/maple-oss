"""Closed delegation boundary and optional isolated PostgreSQL round trip."""

import os
import unittest
from unittest.mock import Mock
from uuid import uuid4

import delegation as web

from maple.durable import Database, DurableClient, DurableError

ID = "67fa520e-168f-4ace-96fa-e6c31517f281"
OFFER = dict(cents=100, days=2, approved=True)
REQUEST = dict(budgetCents=100, maxDays=2, offers=[OFFER])
BODY: dict[str, object] = dict(id=ID, request=REQUEST)


class DelegationTests(unittest.TestCase):
    def test_invalid_submissions_never_reach_core(self) -> None:
        client = Mock(spec=DurableClient)
        invalid: list[dict[str, object]] = [
            {},
            dict(BODY, workflow="order"),
            dict(BODY, id=ID.upper()),
            dict(BODY, id=ID.replace("4ace", "1ace")),
            dict(BODY, id=None),
            *[
                dict(BODY, request=req)
                for req in [
                    {},
                    dict(REQUEST, name="hidden"),
                    dict(REQUEST, offers=[]),
                    dict(REQUEST, offers=[OFFER] * 33),
                    dict(REQUEST, offers=None),
                    dict(REQUEST, budgetCents=True),
                    dict(REQUEST, maxDays=366),
                    dict(REQUEST, budgetCents=100_000_001),
                    dict(REQUEST, maxDays=0),
                ]
            ],
            *[
                dict(BODY, request=dict(REQUEST, offers=[OFFER, item]))
                for item in [
                    None,
                    {},
                    dict(OFFER, name="hidden"),
                    dict(OFFER, approved=1),
                    dict(OFFER, days=False),
                    dict(OFFER, days=366),
                    dict(OFFER, cents=-1),
                    dict(OFFER, cents=1.5),
                    dict(OFFER, cents=100_000_001),
                ]
            ],
        ]
        for body in invalid:
            with self.subTest(body=body), self.assertRaises(ValueError):
                web.submit(client, body)
        self.assertEqual(client.mock_calls, [])

    def test_fixed_plan_and_maximum_request(self) -> None:
        client = Mock(spec=DurableClient)
        receipt = str(uuid4())
        client.submit.return_value = dict(run_id=receipt, principal="private")
        request = dict(
            budgetCents=100_000_000,
            maxDays=365,
            offers=[dict(cents=100_000_000, days=365, approved=False)] * 32,
        )
        self.assertEqual(
            web.submit(client, dict(id=ID, request=request)), {"receipt": receipt}
        )
        client.submit.assert_called_once_with(
            ID, web.WORKFLOW, web.VERSION, request, web.plan()
        )

    def test_receipt_requires_valid_id_and_matching_metadata(self) -> None:
        client = Mock(spec=DurableClient)
        for body in [{}, dict(receipt="bad"), dict(receipt=ID, workflow="other")]:
            with self.assertRaises(ValueError):
                web.status(client, body)
        self.assertEqual(client.mock_calls, [])
        for wf, ver in [("other", web.VERSION), (web.WORKFLOW, "2")]:
            client.status.return_value = dict(
                workflow=wf, version=ver, state="succeeded"
            )
            with self.assertRaises(ValueError):
                web.status(client, dict(receipt=ID))
        client.result.assert_not_called()

    def test_comparison_filters_and_breaks_ties_by_days_then_order(self) -> None:
        rejected = [
            dict(OFFER, cents=1, approved=False),
            dict(OFFER, days=3, cents=1),
            dict(OFFER, cents=101),
        ]
        self.assertIsNone(web._compare(dict(REQUEST, offers=rejected), {}, ""))
        best = dict(OFFER, cents=90, days=1)
        offers = rejected + [dict(OFFER, days=1), dict(OFFER, cents=90), best, best]
        self.assertEqual(web._compare(dict(REQUEST, offers=offers), {}, ""), 5)
        with self.assertRaises(ValueError):
            web._compare(dict(REQUEST, offers=[dict(OFFER, name="private")]), {}, "")

    def test_invalid_plan_prevents_worker_registration(self) -> None:
        db = Mock(spec=Database)
        db.call.return_value = False
        with self.assertRaisesRegex(DurableError, "PLAN_MISMATCH"):
            web.worker(db, "web", "agent")

    def test_unavailable_core_propagates(self) -> None:
        client = Mock(spec=DurableClient)
        client.submit.side_effect = DurableError("OVERLOADED")
        client.status.side_effect = DurableError("DATABASE_ERROR")
        with self.assertRaisesRegex(DurableError, "OVERLOADED"):
            web.submit(client, BODY)
        with self.assertRaisesRegex(DurableError, "DATABASE_ERROR"):
            web.status(client, dict(receipt=ID))

    def test_bad_worker_output_fails_closed(self) -> None:
        client = Mock(spec=DurableClient)
        client.status.return_value = dict(
            workflow=web.WORKFLOW, version=web.VERSION, state="succeeded"
        )
        for value in [True, -1, 32, "private", {}]:
            client.result.return_value = {"compare": value}
            with self.assertRaises(DurableError):
                web.status(client, dict(receipt=ID))

    @unittest.skipUnless(
        os.getenv("MAPLE_TEST_WEB_PG") == "1", "requires disposable PostgreSQL"
    )
    def test_durable_restart_replay_and_conflict(self) -> None:
        db = Database(
            user=os.environ["MAPLE_PG_USER"],
            database=os.environ["MAPLE_PG_DATABASE"],
            unix_sock=os.environ["MAPLE_PG_SOCKET"],
        )
        self.assertTrue(db.unix_sock)
        workspace = "web_" + uuid4().hex
        db.install()
        db.define(workspace, web.WORKFLOW, web.VERSION, web.plan())
        db.grant(db.user, workspace, "submitter")
        db.grant(db.user, workspace, "worker", f"{web.WORKFLOW}@{web.VERSION}")
        client = DurableClient(db, workspace)
        receipt = web.submit(client, BODY)
        with self.assertRaises(ValueError):
            web.status(DurableClient(db, workspace + "_other"), receipt)
        restarted = DurableClient(db, workspace)
        self.assertEqual(web.submit(restarted, BODY), receipt)
        with self.assertRaises(ValueError):
            web.submit(restarted, dict(BODY, request=dict(REQUEST, maxDays=1)))
        self.assertEqual(
            web.status(restarted, receipt), dict(status="queued", winner=None)
        )
        with web.worker(db, workspace, "web-agent") as agent:
            self.assertTrue(agent.run_once())
            self.assertFalse(agent.run_once())
        self.assertEqual(
            web.status(restarted, receipt), dict(status="succeeded", winner=0)
        )
        self.assertEqual(web.submit(restarted, BODY), receipt)
        db.define(workspace, "other", web.VERSION, web.plan())
        other = client.submit("other", "other", web.VERSION, REQUEST, web.plan())
        with self.assertRaises(ValueError):
            web.status(restarted, dict(receipt=other["run_id"]))
