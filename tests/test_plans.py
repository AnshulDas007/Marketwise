import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Lock
from unittest.mock import patch

import httpx
from langgraph.types import Command
from test_workflow import advert, mock_provider

from marketwise.adzuna import jobs_tool
from marketwise.examples import ANSWER
from marketwise.graph import build_graph
from marketwise.web import create_app, preference_store


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch("marketwise.web.load_dotenv"))
        self.path = Path(self.enterContext(TemporaryDirectory())) / "store.sqlite"
        self.client = self.browser()

    def browser(self):
        store = preference_store(self.path)
        self.addCleanup(store.conn.close)
        client = create_app(store=store).test_client()
        client.get("/new")
        return client

    def submit(self, path, **fields):
        with self.client.session_transaction() as session:
            fields.update(csrf=session["csrf"], run_id=session.get("run", ""))
        return self.client.post(path, data=fields, follow_redirects=True)

    def test_second_interrupt_rejects_stale_and_out_of_scope_changes(self):
        page = self.submit("/start", scenario="ambiguous", review_plan="yes")
        self.assertIn(b"Clarify the request", page.data)
        page = self.submit("/resume", answer0=ANSWER, version="1")
        self.assertIn(b"Review the search plan", page.data)
        self.assertEqual(self.client.get("/brief.json").status_code, 404)
        edit = {
            "title": "Software engineer",
            "location": "Austin",
            "country": "us",
            "target": "3",
            "decision": "approve",
        }
        self.assertEqual(self.submit("/resume", version="1", **edit).status_code, 409)
        for wrong in [{"target": 6}, {"location": "London"}, {"target": 0}, {"country": "xx"}]:
            self.assertEqual(self.submit("/resume", version="2", **(edit | wrong)).status_code, 400)
        self.assertEqual(self.client.get("/brief.json").status_code, 404)
        self.submit("/resume", version="2", **edit)
        notes = self.client.get("/brief.json").json["run_notes"]
        self.assertEqual(notes["approved_plan"]["target"], 3)
        self.assertEqual(notes["clarifications"][0]["answers"], [ANSWER])
        self.assertIn(b"Approved search", self.client.get("/brief.md").data)
        self.assertEqual(self.submit("/resume", version="2", **edit).status_code, 409)

    def test_browser_isolation_restart_and_deletion(self):
        self.submit("/start", scenario="clear", review_plan="yes")
        self.submit(
            "/resume",
            version="1",
            title="Data analyst",
            country="gb",
            location="London",
            target="2",
            decision="approve",
            remember="yes",
        )
        profile = self.client.get_cookie("mw_preferences")
        self.assertTrue(profile.http_only)
        self.client = self.browser()
        self.assertNotIn(b"Forget saved targets", self.client.get("/new").data)
        self.client.set_cookie("mw_preferences", profile.value)
        self.assertIn(b"Forget saved targets", self.client.get("/new").data)
        page = self.submit("/start", scenario="clear", review_plan="yes")
        self.assertIn(b'name="target" value="2"', page.data)
        self.assertIn(
            b"Search cancelled", self.submit("/resume", version="1", decision="cancel").data
        )
        self.assertEqual(self.client.get("/brief.json").status_code, 404)
        self.submit("/forget")
        self.assertIsNone(self.client.get_cookie("mw_preferences"))
        self.client.set_cookie("mw_preferences", profile.value)
        page = self.submit("/start", scenario="clear", review_plan="yes")
        self.assertIn(b'name="target" value="5"', page.data)

    def test_edited_plan_is_used_by_bound_tool(self):
        model, _ = mock_provider()
        calls = []

        def record(request):
            calls.append(request.url)
            return httpx.Response(200, json={"results": []})

        with (
            patch.dict(os.environ, ADZUNA_APP_ID="test", ADZUNA_APP_KEY="test"),
            httpx.Client(transport=httpx.MockTransport(record)) as client,
        ):
            agent = build_graph(model, jobs_tool(client, cache_path=None))
            config = {"configurable": {"thread_id": "plan"}}
            state = agent.invoke({"request": "Data analyst in London", "review_plan": True}, config)
            self.assertEqual(state["__interrupt__"][0].value["kind"], "plan")
            self.assertFalse(calls)
            model.bind_tools.return_value.invoke.assert_not_called()
            state = agent.invoke(
                Command(
                    resume={
                        "title": "Data engineer",
                        "location": "Austin",
                        "country": "us",
                        "target": 4,
                    }
                ),
                config,
            )
            self.assertEqual([s["days"] for s in state["searches"]], [14, 30, 90])
            self.assertTrue(
                all(
                    x.params["where"] == "austin"
                    and x.params["what"] == "data engineer"
                    and "/us/" in x.path
                    for x in calls
                )
            )
            self.assertEqual(len(calls), 3)


@patch.dict(os.environ, ADZUNA_APP_ID="test", ADZUNA_APP_KEY="test")
class ParallelTests(unittest.TestCase):
    def test_large_review_overlaps_workers_and_merges_in_source_order(self):
        self.check_batches(False)
        self.check_batches(True)

    def check_batches(self, fail):
        model, reviewer = mock_provider()
        review = reviewer.invoke.side_effect
        barrier, lock = Barrier(2, timeout=5), Lock()
        active = peak = 0

        def concurrent(messages):
            nonlocal active, peak
            first = json.loads(messages[-1][1])[-1][0]["id"]
            with lock:
                active += 1
                peak = max(peak, active)
            try:
                if first in {"0", "12"}:
                    barrier.wait()
                if fail and first == "24":
                    raise ValueError("Malformed batch")
                return review(messages)
            finally:
                with lock:
                    active -= 1

        reviewer.invoke.side_effect = concurrent

        def page(request):
            offset = (int(request.url.path.rsplit("/", 1)[-1]) - 1) * 50
            rows = [advert(i) for i in range(offset, min(offset + 50, 205))]
            return httpx.Response(200, json={"results": rows})

        with httpx.Client(transport=httpx.MockTransport(page)) as client:
            graph = build_graph(model, jobs_tool(client, cache_path=None))
            result = graph.invoke(
                {"request": "Data analyst in London", "target": 205},
                {"configurable": {"thread_id": "batch"}},
            )
        self.assertGreaterEqual(peak, 2)
        self.assertLessEqual(peak, 4)
        self.assertEqual(len(result["searches"]), 1)
        self.assertEqual(
            list(result["brief"]["evidence"]),
            [str(i) for i in range(205) if not fail or not 24 <= i < 36],
        )
        self.assertEqual("partial" in str(result["warnings"]), fail)
