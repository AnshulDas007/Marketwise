import json
import os
import unittest
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from test_workflow import advert

from marketwise.adzuna import jobs_tool
from marketwise.web import create_app


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(os.environ, {"ADZUNA_APP_ID": "test", "ADZUNA_APP_KEY": "test"}, clear=True)
        )
        self.enterContext(patch("marketwise.web.load_dotenv"))
        folder = self.enterContext(TemporaryDirectory())
        factory = partial(jobs_tool, cache_path=Path(folder) / "jobs.db")
        self.enterContext(patch("marketwise.web.jobs_tool", factory))
        self.queries = []
        self.steps = []
        self.enterContext(patch.object(httpx.HTTPTransport, "handle_request", self.reply))

    def start_app(self):
        self.client = create_app().test_client()
        page = self.client.get("/new")
        self.assertEqual(page.status_code, 200)
        with self.client.session_transaction() as session:
            self.csrf = session["csrf"]
        return self.client.get("/health").json

    def post(self, url, **fields):
        return self.client.post(url, data={"csrf": self.csrf, **fields}, follow_redirects=True)

    def reply(self, request):
        if request.url.host == "api.adzuna.com":
            self.assertNotIn("authorization", request.headers)
            self.queries.append(
                (request.url.path, request.url.params["what"], request.url.params["where"])
            )
            rows = [{**advert(i), "title": request.url.params["what"]} for i in range(25)]
            return httpx.Response(200, json={"results": rows})
        self.assertEqual(str(request.url), "https://inference.example.org/api/chat")
        self.assertEqual(request.headers.get("authorization"), "Bearer example-token")
        data = json.loads(request.content)
        self.assertEqual(data["model"], "test-model")
        stage = data.get("format", {}).get("title", "search_jobs")
        self.steps.append(stage)
        msg = {"role": "assistant", "content": ""}
        args = json.loads(data["messages"][-1]["content"])
        if stage == "Intake":
            prompt, history = args
            ambiguous = prompt == "Engineer, Texas" and not history
            if history:
                self.assertEqual(history[0]["answers"], ["Software engineer in Austin"])
            msg["content"] = json.dumps(
                {
                    "title": self.title,
                    "location": self.city,
                    "country": self.country,
                    "variants": [],
                    "questions": ["Which discipline and city?"] if ambiguous else [],
                }
            )
        elif stage == "search_jobs":
            self.assertEqual(data["tools"][0]["function"]["name"], "search_jobs")
            query = {k: args[k] for k in ("location", "country", "days", "pages")}
            query["title"] = args["allowed_titles"][0]
            msg["tool_calls"] = [{"function": {"name": "search_jobs", "arguments": query}}]
        elif stage == "Review":
            msg["content"] = json.dumps(
                {"matches": [{"id": r["id"], "skills": ["Postgres"]} for r in args[-1]]}
            )
        elif stage == "Brief":
            msg["content"] = json.dumps(
                {
                    **args["facts"],
                    "summary": f"Employers advertise {self.title} roles in {self.city}. Review the salary sample.",
                    "hiring_outlook": "Competitive",
                    "outlook_reason": "The listings show hiring activity.",
                }
            )
        else:
            self.fail(stage)
        return httpx.Response(
            200, json={"model": data["model"], "message": msg, "done": True, "done_reason": "stop"}
        )

    def test_startup_uses_real_sdk_with_simulated_http(self):
        os.environ.update(
            MARKETWISE_OLLAMA_URL="https://inference.example.org",
            MARKETWISE_OLLAMA_MODEL="test-model",
            MARKETWISE_OLLAMA_TOKEN="example-token",
        )
        for prompt, title, city, country in [
            ("Data Analyst, Bangalore", "Data Analyst", "Bangalore", "in"),
            ("Engineer, Texas", "Software engineer", "Austin", "us"),
            ("Senior Data Engineer, Manchester, UK", "Senior Data Engineer", "Manchester", "gb"),
        ]:
            with self.subTest(prompt=prompt):
                self.title, self.city, self.country = title, city, country
                self.queries.clear()
                self.steps.clear()
                health = self.start_app()
                self.assertEqual(health["mode"], "agent")
                self.assertTrue(health["hosted_model_configured"])
                self.assertNotIn("example-token", str(health))
                self.assertFalse(self.steps)
                page = self.post("/start", scenario="live", request=prompt)
                if country == "us":
                    self.assertIn("Which discipline and city?", page.text)
                    self.assertFalse(self.queries)
                    self.assertEqual(self.steps, ["Intake"])
                    with self.client.session_transaction() as session:
                        key = session["run"]
                    page = self.post(
                        "/resume", run_id=key, version="1", answer0="Software engineer in Austin"
                    )
                self.assertEqual(page.status_code, 200)
                self.assertEqual(
                    self.steps,
                    ["Intake"] * (2 if country == "us" else 1)
                    + ["search_jobs", "Review", "Review", "Review", "Brief"],
                )
                self.assertEqual(
                    self.queries,
                    [(f"/v1/api/jobs/{country}/search/1", title.lower(), city.lower())],
                )
                brief = self.client.get("/brief.json").json
                self.assertEqual(brief["run_notes"]["postings_analysed"], 25)
                self.assertEqual(brief["priority_skills"], ["postgresql"])
                self.assertEqual(brief["recommended_title"], title)
                self.assertIn(title, self.client.get("/brief.md").text)

    def test_jobs_only_requires_confirmation_and_reuses_cache(self):
        self.assertEqual(self.start_app()["mode"], "listings")
        for prompt, title, location, country in [
            ("Data Analyst, Bangalore", "Data Analyst", "Bangalore", "in"),
            ("Engineer in Texas", "Engineer", "Texas", "us"),
            ("Senior Data Engineer, Manchester, UK", "Senior Data Engineer", "Manchester", "gb"),
        ]:
            page = self.post("/start", scenario="live", request=prompt)
            self.assertEqual(page.status_code, 200)
            self.assertIn(f'value="{title}"', page.text)
            self.assertIn(f'value="{location}"', page.text)
            self.assertIn("Check the search", page.text)
            if country == "gb":
                self.assertIn('value="gb" selected', page.text)
        self.assertFalse(self.queries)
        form = {"title": "Data Analyst", "location": "Bangalore", "country": "in"}
        self.assertEqual(self.post("/listings", **{**form, "country": "invalid"}).status_code, 400)
        self.assertFalse(self.queries)
        for _ in range(2):
            response = self.post("/listings", **form)
            self.assertIn("25 unique listings", response.text)
            self.assertNotIn("Download JSON", response.text)
        self.assertEqual(len(self.queries), 1)
        self.assertFalse(self.steps)
        self.assertEqual(self.client.get("/brief.json").status_code, 404)

    def test_incomplete_or_insecure_model_setup(self):
        os.environ["MARKETWISE_OLLAMA_MODEL"] = "example"
        for url in [
            "",
            "http://models.example.org",
            "https://user:pw@example.org",
            "https://localhost",
        ]:
            os.environ["MARKETWISE_OLLAMA_URL"] = url
            status = self.start_app()
            self.assertFalse(status["hosted_model_configured"])
            self.assertTrue(status["setup_error"])
            self.assertNotIn("pw", str(status))
        self.assertFalse(self.steps)
        self.assertFalse(self.queries)

    def test_provider_failure_never_substitutes_saved_data(self):
        os.environ.update(
            MARKETWISE_OLLAMA_URL="https://inference.example.org",
            MARKETWISE_OLLAMA_MODEL="test-model",
        )
        self.assertEqual(self.start_app()["mode"], "agent")
        with patch.object(
            httpx.HTTPTransport,
            "handle_request",
            return_value=httpx.Response(401, text="private-token"),
        ) as send:
            page = self.post("/start", scenario="live", request="Data Analyst, Bangalore")
        self.assertEqual(send.call_count, 1)
        self.assertIn("Search stopped", page.text)
        self.assertNotIn("private-token", page.text)
        self.assertNotIn("Download JSON", page.text)
        self.assertEqual(self.client.get("/brief.md").status_code, 404)

    def test_listings_api_limit_and_new_search(self):
        self.start_app()
        form = {"title": "Civil engineer", "location": "Houston", "country": "us"}
        self.post("/start", scenario="clear")
        self.assertEqual(self.client.get("/brief.json").status_code, 200)
        with patch.object(httpx.HTTPTransport, "handle_request", return_value=httpx.Response(429)):
            page = self.post("/listings", **form)
        self.assertEqual(page.status_code, 502)
        self.assertIn("HTTP 429", page.text)
        self.assertNotIn("app_key", page.text)
        self.assertEqual(self.post("/listings", **form).status_code, 200)
        self.assertEqual(self.client.get("/brief.json").status_code, 404)

    def test_results_prioritise_title_hits_and_escape_raw_ad_text(self):
        self.start_app()
        rows = [
            {**advert(1), "title": "Finance controller"},
            {**advert(2), "title": "Senior DATA Analyst <script>"},
            {**advert(2), "title": "Senior DATA Analyst <script>"},
        ]
        with patch.object(
            httpx.HTTPTransport,
            "handle_request",
            return_value=httpx.Response(200, json={"results": rows}),
        ):
            page = self.post("/listings", title="Data Analyst", location="Hyderabad", country="in")
        self.assertIn("2 unique listings", page.text)
        self.assertIn("Other results (1)", page.text)
        self.assertLess(
            page.text.index("Senior DATA Analyst &lt;script&gt;"),
            page.text.index("Finance controller"),
        )
