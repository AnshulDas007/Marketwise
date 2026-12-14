import json
import unittest
from unittest.mock import Mock, patch

import httpx
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langgraph.types import Command

from marketwise.adzuna import jobs_tool
from marketwise.graph import Intake, Match, Review, build_graph, supported_skills
from marketwise.report import Brief, MarketBrief, midpoint


def mock_provider(ambiguous=False):
    model, intake, reviewer, caller = Mock(), Mock(), Mock(), Mock()
    details = Intake(
        title="Data analyst", location="London", country="gb", variants=[], questions=[]
    )
    intake.invoke.side_effect = (
        [details.model_copy(update={"questions": ["Which role?"]}), details]
        if ambiguous
        else [details]
    )

    def review(messages):
        rows = json.loads(messages[-1][1])[-1]
        return Review(
            matches=[Match(id=r["id"], skills=["Postgres", "PostgreSQL", "imagined"]) for r in rows]
        )

    reviewer.invoke.side_effect = review

    def choose(messages):
        plan = json.loads(messages[-1][1])
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "search_jobs",
                    "id": "test-call",
                    "args": {
                        "title": plan["allowed_titles"][0],
                        "location": plan["location"],
                        "country": plan["country"],
                        "days": plan["days"],
                        "pages": plan["pages"],
                    },
                }
            ],
        )

    caller.invoke.side_effect = choose
    model.bind_tools.return_value = caller

    def write(messages):
        return Brief.model_validate(
            {
                "summary": "Data analyst jobs in London are advertised. Hiring demand is uncertain.",
                "outlook_reason": "Candidate availability is unknown.",
                "hiring_outlook": "Competitive",
            }
        )

    writer = Mock()
    writer.invoke.side_effect = write
    model.with_structured_output.side_effect = {
        Intake: RunnableLambda(intake.invoke),
        Review: RunnableLambda(reviewer.invoke),
        Brief: writer,
    }.__getitem__
    return model, reviewer


def advert(i):
    return {
        "id": str(i),
        "title": "Data analyst",
        "company": {"display_name": "Example"},
        "description": "Know Postgres and PostgreSQL",
        "salary_min": 30000,
        "salary_max": 40000,
        "salary_is_predicted": 0,
        "redirect_url": None,
        "created": "2025-01-04T00:00:00Z",
    }


@patch.dict("os.environ", {"ADZUNA_APP_ID": "test", "ADZUNA_APP_KEY": "test"})
class WorkflowTests(unittest.TestCase):
    def execute(self, rows, ambiguous=False, status=200, target=25):
        responses = []

        def handler(request):
            responses.append(request)
            page = int(request.url.path.rsplit("/", 1)[1])
            return httpx.Response(status, json={"results": rows[(page - 1) * 50 : page * 50]})

        model, reviewer = mock_provider(ambiguous)
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            graph = build_graph(model, jobs_tool(client, cache_path=None))
            config = {"configurable": {"thread_id": "sample"}}
            state = graph.invoke(
                {
                    "request": "Engineer" if ambiguous else "Data analyst in London",
                    "target": target,
                },
                config,
            )
            if ambiguous:
                self.assertEqual(state["__interrupt__"][0].value, ["Which role?"])
                self.assertFalse(responses)
                state = graph.invoke(Command(resume=["Data analyst in London"]), config)
        return state, responses, reviewer

    def test_occupation_and_employer_are_not_skills(self):
        job = {
            "title": "Intern Conversion - Software Engineer",
            "text": "Acme uses Java and Postgres",
            "company": "Acme",
        }
        result = supported_skills(
            job, ["Intern Conversion", "Software Engineer", "Acme", "Java", "Postgres"]
        )
        self.assertEqual(result, {"java", "postgresql"})

    def test_clear_and_batched(self):
        state, calls, reviewer = self.execute([advert(i) for i in range(205)], target=205)
        brief = MarketBrief.model_validate(state["brief"])
        self.assertEqual(len(calls), 5)
        self.assertEqual(reviewer.invoke.call_count, 18)
        self.assertEqual(len(brief.evidence), 205)
        self.assertEqual(brief.priority_skills, ["postgresql"])
        self.assertIn("35,000", brief.salary_band)
        self.assertEqual(brief.run_notes["clarifications"], [])

    def test_an_ad_mentioning_the_role_cannot_inflate_the_count(self):
        unrelated = {
            **advert(2),
            "title": "Senior Software Engineer",
            "description": "Work with a data analyst",
        }
        senior = {**advert(3), "title": "Senior Data Analyst"}
        state, _, reviewer = self.execute([advert(1), unrelated, senior], target=2)
        self.assertEqual(set(state["brief"]["evidence"]), {"1", "3"})
        self.assertEqual(state["searches"][0]["returned"], 3)
        self.assertEqual(reviewer.invoke.call_count, 1)

    def test_variant_seen_in_first_page_is_eligible_after_widening(self):
        model, reviewer = mock_provider()
        intake = Intake(
            title="Data analyst",
            location="London",
            country="gb",
            variants=["Analytics specialist"],
            questions=[],
        )
        original = model.with_structured_output.side_effect
        model.with_structured_output.side_effect = lambda schema: (
            RunnableLambda(lambda _: intake) if schema is Intake else original(schema)
        )
        role = {**advert(1), "title": "Analytics specialist"}

        def repeat(request):
            return httpx.Response(200, json={"results": [role]})

        with httpx.Client(transport=httpx.MockTransport(repeat)) as client:
            graph = build_graph(model, jobs_tool(client, cache_path=None))
            state = graph.invoke(
                {"request": "Data analyst in London", "target": 1},
                {"configurable": {"thread_id": "repeat"}},
            )
        self.assertEqual([s["new_ids"] for s in state["searches"]], [1, 0])
        self.assertEqual(list(state["brief"]["evidence"]), ["1"])
        self.assertEqual(reviewer.invoke.call_count, 1)

    def test_broad_role_pauses_even_if_model_guesses_a_specialty(self):
        model, _ = mock_provider()
        with httpx.Client(
            transport=httpx.MockTransport(lambda _: self.fail("early search"))
        ) as client:
            graph = build_graph(model, jobs_tool(client, cache_path=None))
            state = graph.invoke(
                {"request": "Engineer, Texas"}, {"configurable": {"thread_id": "broad"}}
            )
        self.assertIn("Texas", state["__interrupt__"][0].value[0])
        self.assertEqual(state["question_source"], "intake validation")
        model.bind_tools.return_value.invoke.assert_not_called()

    def test_pause_and_sparse_search(self):
        state, calls, _ = self.execute([advert(1), advert(1)], ambiguous=True)
        brief = MarketBrief.model_validate(state["brief"])
        self.assertEqual([c.url.params["max_days_old"] for c in calls], ["14", "30", "90"])
        self.assertEqual(len(brief.evidence), 1)
        self.assertTrue(brief.run_notes["warnings"])
        self.assertIn("Which role?", brief.markdown())

    def test_rate_limit(self):
        state, calls, _ = self.execute([], status=429)
        self.assertEqual(len(calls), 1)
        self.assertIn("HTTP 429", str(state["warnings"]))
        self.assertNotIn("brief", state)

    def test_empty_market_stops_without_guessing_an_outlook(self):
        state, calls, _ = self.execute([])
        self.assertEqual(len(calls), 3)
        self.assertNotIn("brief", state)
        self.assertIn("No matching ads", str(state["warnings"]))

    def test_disclosure_is_independent_of_annual_pay(self):
        rows = [
            {**advert(1), "salary_min": "30000", "salary_max": "40000"},
            {**advert(2), "description": "Paid per hour"},
            {**advert(3), "salary_is_predicted": 1},
            {**advert(4), "salary_max": None},
        ]
        state, _, _ = self.execute(rows, target=4)
        notes = state["brief"]["run_notes"]
        self.assertEqual(notes["pay_disclosures"], 3)
        self.assertEqual(notes["comparable_salaries"], 1)
        self.assertEqual(notes["median_pay"], "GBP 35,000")
        self.assertIn("Insufficient", state["brief"]["salary_band"])

    def test_short_pay_periods_count_as_disclosures_only(self):
        rates = [
            ("£30 p/h", 30),
            ("£30 ph", 30),
            ("£30 p.h.", 30),
            ("£30 / h", 30),
            ("£200 a day", 200),
            ("£200 per shift", 200),
            ("£900 a week", 900),
            ("£900 p.w.", 900),
            ("£900/wk", 900),
            ("£3,500 a month", 3500),
            ("£3,500 pm", 3500),
        ]
        rows = [
            {**advert(i), "description": rate, "salary_min": amount, "salary_max": amount}
            for i, (rate, amount) in enumerate(rates)
        ]
        rows.append(
            {**advert(len(rows)), "description": "Annual salary. Weekly meetings at 3 p.m."}
        )
        state, _, _ = self.execute(rows, target=len(rows))
        brief = state["brief"]
        self.assertEqual(brief["run_notes"]["pay_disclosures"], len(rows))
        self.assertEqual(brief["run_notes"]["comparable_salaries"], 1)
        self.assertEqual(brief["run_notes"]["median_pay"], "GBP 35,000")
        self.assertIn("Insufficient", brief["salary_band"])

    def test_exclude_incomparable_salary(self):
        row = {"predicted": "0", "title": "Role", "text": "Pay per hour", "min": 20, "max": 25}
        for changes in [
            {},
            {"text": "", "predicted": 1},
            {"text": "", "min": None},
            {"text": "", "min": 100},
            {"text": "", "max": "nan"},
            {"text": "Paid $20/hr"},
            {"text": "", "min": True},
        ]:
            self.assertIsNone(midpoint({**row, **changes}))
