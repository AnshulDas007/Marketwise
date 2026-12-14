import unittest
from unittest.mock import Mock, patch

import httpx
from langchain_core.messages import AIMessage
from test_workflow import advert, mock_provider

from marketwise.adzuna import jobs_tool
from marketwise.graph import build_graph
from marketwise.report import Brief, EvidenceChoice


@patch.dict("os.environ", {"ADZUNA_APP_ID": "test", "ADZUNA_APP_KEY": "test"})
class FailureTests(unittest.TestCase):
    def execute(self, model, handler):
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            return build_graph(model, jobs_tool(client, cache_path=None)).invoke(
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

    def test_brief_validation_retries_without_fetching_again(self):
        for recover in (True, False):
            with self.subTest(recover=recover):
                model, _ = mock_provider()
                writer = model.with_structured_output(Brief)
                write = writer.invoke.side_effect

                def draft(messages, write=write, writer=writer, recover=recover):
                    brief = write(messages)
                    if writer.invoke.call_count == 1:
                        return brief.model_copy(update={"salary_band": "unsupported pay"})
                    return brief if recover else None

                writer.invoke.side_effect = draft
                state = self.execute(
                    model,
                    lambda r: httpx.Response(200, json={"results": [advert(i) for i in range(25)]}),
                )
                self.assertEqual(len(state["searches"]), 1)
                self.assertEqual(writer.invoke.call_count, 2)
                if recover:
                    self.assertIn("35,000", state["brief"]["salary_band"])
                else:
                    self.assertNotIn("brief", state)
                    self.assertIn(
                        "The model could not produce a validated brief.", state["warnings"]
                    )

    def test_rejects_demand_claims_without_enough_support(self):
        model, _ = mock_provider()
        writer = model.with_structured_output(Brief)
        write = writer.invoke.side_effect

        def draft(messages):
            result = write(messages)
            return result.model_copy(
                update={"outlook_reason": "Strong hiring demand across the market"}
            )

        writer.invoke.side_effect = draft
        rows = [advert(i) for i in range(25)]
        state = self.execute(model, lambda r: httpx.Response(200, json={"results": rows}))
        self.assertNotIn("brief", state)
        self.assertEqual(writer.invoke.call_count, 2)
        self.assertEqual(len(state["searches"]), 1)

    def test_constrained_writer_can_recover_without_more_searches(self):
        model, _ = mock_provider()
        writer = model.with_structured_output(Brief)
        writer.invoke.side_effect = ValueError("Invalid summary")
        select = model.with_structured_output.side_effect
        picker = Mock()
        picker.invoke.return_value = EvidenceChoice(lead="skills", outlook_basis="employer count")
        model.with_structured_output.side_effect = lambda schema: (
            picker if schema is EvidenceChoice else select(schema)
        )
        rows = [advert(i) for i in range(25)]
        state = self.execute(model, lambda r: httpx.Response(200, json={"results": rows}))
        self.assertEqual(len(state["searches"]), 1)
        self.assertEqual(writer.invoke.call_count, 2)
        self.assertEqual(picker.invoke.call_count, 1)
        self.assertIn("PostgreSQL", state["brief"]["summary"])
        self.assertIn("35,000", state["brief"]["summary"])
        self.assertIn("evidence_choice", state["brief"]["run_notes"])

    def test_invalid_summary_retries(self):
        model, _ = mock_provider()
        writer = model.with_structured_output(Brief)
        write = writer.invoke.side_effect

        def draft(messages):
            result = write(messages)
            if writer.invoke.call_count == 1:
                return result.model_copy(update={"summary": "Data analyst in London."})
            return result

        writer.invoke.side_effect = draft
        state = self.execute(model, lambda r: httpx.Response(200, json={"results": [advert(1)]}))
        self.assertIn("brief", state)
        self.assertEqual(writer.invoke.call_count, 2)

    def test_timeout_or_bad_payload_ends_search(self):
        def timeout(request):
            raise httpx.ReadTimeout("simulated")

        for handler in [timeout, lambda r: httpx.Response(200, json={"results": None})]:
            model, _ = mock_provider()
            state = self.execute(model, handler)
            self.assertEqual(len(state["searches"]), 1)
            self.assertNotIn("brief", state)
            self.assertIn("Adzuna request failed", str(state["warnings"]))
