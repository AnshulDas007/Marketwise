import unittest
from unittest.mock import patch

import httpx
from langchain_core.messages import AIMessage
from test_workflow import advert, mock_provider

from marketwise.adzuna import jobs_tool
from marketwise.graph import build_graph


@patch.dict("os.environ", {"ADZUNA_APP_ID": "test", "ADZUNA_APP_KEY": "test"})
class FailureTests(unittest.TestCase):
    def execute(self, model, handler):
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            return build_graph(model, jobs_tool(client)).invoke(
                {"request": "Data analyst in London"}, {"configurable": {"thread_id": "failure"}}
            )

    def test_bad_tool_call_retries_before_fetch(self):
        model, _ = mock_provider()
        caller = model.bind_tools.return_value
        caller.invoke.side_effect = None
        caller.invoke.return_value = AIMessage(content="invalid")

        def unexpected_fetch(request):
            self.fail("Invalid arguments reached the jobs provider")

        state = self.execute(model, unexpected_fetch)
        self.assertEqual(caller.invoke.call_count, 2)
        self.assertIn("invalid search plan", str(state["warnings"]))

    def test_review_failure_retains_completed_batch(self):
        model, reviewer = mock_provider()
        review = reviewer.invoke.side_effect

        def intermittent(messages):
            if reviewer.invoke.call_count > 1:
                raise ValueError("invalid structured response")
            return review(messages)

        reviewer.invoke.side_effect = intermittent
        state = self.execute(
            model, lambda r: httpx.Response(200, json={"results": [advert(i) for i in range(16)]})
        )
        self.assertEqual(len(state["accepted"]), 12)
        self.assertEqual(len(state["searches"]), 1)
        self.assertIn("partial", str(state["warnings"]))

    def test_timeout_or_bad_payload_ends_search(self):
        def timeout(request):
            raise httpx.ReadTimeout("simulated")

        for handler in [timeout, lambda r: httpx.Response(200, json={"results": None})]:
            model, _ = mock_provider()
            state = self.execute(model, handler)
            self.assertEqual(len(state["searches"]), 1)
            self.assertEqual(len(state["brief"]["evidence"]), 0)
            self.assertIn("Adzuna request failed", str(state["warnings"]))
