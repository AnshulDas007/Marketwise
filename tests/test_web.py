import json
import os
import unittest
from unittest.mock import patch

import httpx
from test_workflow import advert, mock_provider

from marketwise.adzuna import jobs_tool
from marketwise.examples import AMBIGUOUS, ANSWER, CLEAR, QUESTION
from marketwise.web import SAMPLES, create_app


class WebTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch("marketwise.web.load_dotenv"))
        self.app = create_app()
        self.client = self.app.test_client()
        self.client.get("/")
        with self.client.session_transaction() as session:
            self.csrf = session["csrf"]

    def post(self, path, **form):
        if path == "/resume" and "run_id" not in form:
            with self.client.session_transaction() as session:
                form["run_id"] = session.get("run", "")
        return self.client.post(path, data={"csrf": self.csrf, **form}, follow_redirects=True)

    def test_home_requires_explicit_offline_selection(self):
        page = self.client.get("/")
        self.assertIn(b'<select id="scenario"', page.data)
        self.assertIn(f'<option value="clear">{CLEAR}</option>'.encode(), page.data)
        self.assertIn(f'<option value="ambiguous">{AMBIGUOUS}</option>'.encode(), page.data)
        self.assertNotIn(b"built-in method", page.data)
        self.assertNotIn(b'<select id="market"', page.data)
        self.assertIn(b"Live research is unavailable", page.data)
        page = self.post("/start", scenario="ambiguous")
        self.assertIn(b'<select id="market"', page.data)
        self.assertIn(b'<label for="market"', page.data)
        self.assertIn(QUESTION.encode(), page.data)
        for city in [b"Austin", b"Houston", b"Dallas"]:
            self.assertIn(city, page.data)
        self.assertEqual(self.client.get("/brief.json").status_code, 404)
        self.assertIn(b"Download Markdown", self.post("/resume", version="1", answer0=ANSWER).data)

    def test_saved_brief_keeps_paused_search_and_downloads_separate(self):
        self.post("/start", scenario="ambiguous")
        self.assertIn(b"London", self.client.get("/samples/clear").data)
        data = self.client.get("/samples/clear/brief.json").json
        self.assertEqual(data["run_notes"]["location"], "London")
        self.assertEqual(self.client.get("/brief.json").status_code, 404)
        self.post("/resume", version="1", answer0=ANSWER)
        self.assertEqual(self.client.get("/brief.json").json["run_notes"]["location"], "Austin")
        self.assertEqual(self.client.get("/samples/unknown").status_code, 404)

    def test_old_download_link_cannot_return_a_new_brief(self):
        self.post("/start", scenario="clear")
        with self.client.session_transaction() as session:
            old_run = session["run"]
        self.post("/start", scenario="ambiguous")
        self.post("/resume", version="1", answer0=ANSWER)
        self.assertEqual(self.client.get(f"/brief.json?run={old_run}").status_code, 409)

    def test_expired_run_cannot_resume(self):
        self.post("/start", scenario="ambiguous")
        with patch("marketwise.web.monotonic", return_value=float("inf")):
            response = self.post("/resume", version="1", answer0=ANSWER)
        self.assertEqual(response.status_code, 409)

    def test_clear_and_downloads(self):
        page = self.post("/start", scenario="clear")
        self.assertIn(b"Download Markdown", page.data)
        self.assertEqual(
            self.client.get("/brief.json").json,
            json.loads((SAMPLES / "clear" / "brief.json").read_text(encoding="utf-8")),
        )
        self.assertEqual(
            self.client.get("/brief.md").get_data(as_text=True),
            (SAMPLES / "clear" / "brief.md").read_text(encoding="utf-8"),
        )
        self.assertEqual(self.app.test_client().get("/brief.json").status_code, 404)

    def test_pause_blank_resume_repeat_and_export(self):
        self.assertIn(b"Clarify the request", self.post("/start", scenario="ambiguous").data)
        self.assertEqual(self.client.get("/brief.json").status_code, 404)
        self.assertEqual(self.post("/resume", version="1", answer0="  ").status_code, 400)
        self.assertIn(b"Download JSON", self.post("/resume", version="1", answer0=ANSWER).data)
        self.assertEqual(self.post("/resume", version="1", answer0=ANSWER).status_code, 409)
        self.assertEqual(
            self.client.get("/brief.json").json,
            json.loads((SAMPLES / "ambiguous" / "brief.json").read_text(encoding="utf-8")),
        )

    def test_saved_texas_answers_use_the_selected_market(self):
        for answer, title, city in [
            ("Civil engineering in Houston, Texas", "Civil engineer", "Houston"),
            ("Mechanical engineering in Dallas, Texas", "Mechanical engineer", "Dallas"),
        ]:
            with self.subTest(city=city):
                form = self.post("/start", scenario="ambiguous")
                self.assertIn(answer.encode(), form.data)
                self.post("/resume", version="1", answer0=answer)
                brief = self.client.get("/brief.json").json
                self.assertEqual(brief["recommended_title"], title)
                self.assertEqual(brief["run_notes"]["clarifications"][0]["answers"], [answer])
                self.assertEqual({s["location"] for s in brief["run_notes"]["searches"]}, {city})
                self.assertGreater(len(brief["evidence"]), 0)
                path = f"/samples/{city.lower()}"
                self.assertIn(path.encode(), self.client.get("/new").data)
                self.assertIn(title.encode(), self.client.get(path).data)
                self.assertEqual(self.client.get(f"{path}/brief.json").json, brief)
                self.assertEqual(
                    self.client.get(f"{path}/brief.md").data, self.client.get("/brief.md").data
                )

    def test_old_tab_cannot_resume_new_run(self):
        self.post("/start", scenario="ambiguous")
        with self.client.session_transaction() as session:
            old_run = session["run"]
        self.post("/start", scenario="ambiguous")
        self.assertEqual(
            self.post("/resume", version="1", answer0=ANSWER, run_id=old_run).status_code, 409
        )
        self.assertEqual(self.client.get("/brief.json").status_code, 404)

    def test_still_vague_ends_without_search(self):
        self.post("/start", scenario="ambiguous")
        self.assertIn(
            b"Clarify the request", self.post("/resume", version="1", answer0="Still unsure").data
        )
        self.assertIn(
            b"Request remains ambiguous",
            self.post("/resume", version="2", answer0="Still unsure").data,
        )
        self.assertEqual(self.client.get("/brief.json").status_code, 404)

    @patch.dict("os.environ", {"ADZUNA_APP_ID": "test", "ADZUNA_APP_KEY": "test"})
    def test_injected_provider_accepts_free_text(self):
        model, _ = mock_provider(ambiguous=True)

        def handler(request):
            return httpx.Response(200, json={"results": [advert(i) for i in range(25)]})

        with httpx.Client(transport=httpx.MockTransport(handler)) as transport:
            with patch(
                "marketwise.web.jobs_tool", return_value=jobs_tool(transport, cache_path=None)
            ):
                app = create_app(model)
            self.client = app.test_client()
            self.assertIn(b"Run live search", self.client.get("/").data)
            with self.client.session_transaction() as session:
                self.csrf = session["csrf"]
            started = self.post("/start", scenario="live", request="Analyst")
            self.assertIn(b"Which role?", started.data)
            self.assertIn(
                b"Download JSON",
                self.post("/resume", version="1", answer0="Data analyst in London").data,
            )
            self.assertEqual(
                self.client.get("/brief.json").json["run_notes"]["postings_analysed"], 25
            )

    def test_mode_and_request_validation(self):
        self.assertFalse(self.client.get("/health").json["hosted_model_configured"])
        self.assertEqual(self.post("/start", scenario="live", request="Analyst").status_code, 503)
        self.assertEqual(self.post("/start", scenario="live", request="  ").status_code, 400)
        self.assertEqual(self.client.post("/start", data={"scenario": "clear"}).status_code, 403)
        self.assertEqual(
            self.post("/resume", version="1", answer0=ANSWER, run_id="expired").status_code, 409
        )
