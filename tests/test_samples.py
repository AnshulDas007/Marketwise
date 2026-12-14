import json
import unittest
from pathlib import Path

from marketwise.adzuna import Search
from marketwise.graph import SKILL_ALIASES, supported_skills
from marketwise.report import MarketBrief, report, skill_label

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class ModelSamples(unittest.TestCase):
    def test_clear_bangalore(self):
        self.check_sample("clear", "bangalore", "Data Analyst, Bangalore", "in")

    def test_texas_after_clarification(self):
        self.check_sample("ambiguous", "austin", "Engineer, Texas", "us")

    def check_sample(self, kind, city, prompt, country):
        folder = SAMPLES / "generated" / kind
        trace = load(folder / "run.json")
        brief = MarketBrief.model_validate(load(folder / "brief.json"))
        notes = brief.run_notes
        self.assertEqual(brief.markdown(), (folder / "brief.md").read_text(encoding="utf-8"))
        self.assertEqual(trace["request"], prompt)
        self.assertEqual(notes["request"], prompt)
        self.assertEqual(trace["clarifications"], notes["clarifications"])
        self.assertEqual(len(trace["clarifications"]), int(kind == "ambiguous"))
        for exchange in trace["clarifications"]:
            self.assertTrue(1 <= len(exchange["questions"]) <= 3)
            self.assertEqual(len(exchange["questions"]), len(exchange["answers"]))
            self.assertIn("Austin", " ".join(exchange["answers"]))
            self.assertIn("Software engineer", " ".join(exchange["answers"]))

        source = load(SAMPLES / "evidence" / f"{city}.json")
        self.assertEqual(trace["evidence"], f"samples/evidence/{city}.json")
        self.assertEqual(notes["as_of"], source["as_of"])
        rows = {row["id"]: row for row in source["page"]["jobs"]}
        self.assertEqual(len(notes["searches"]), 1)
        search = notes["searches"][0]
        self.assertEqual(search["returned"], len(rows))
        self.assertEqual(search["days"], source["params"]["max_days_old"])
        self.assertEqual(search["country"], country)
        self.assertEqual(search["location"].lower(), city)
        self.assertEqual(search["title"].lower(), source["params"]["what"])
        self.assertTrue(
            any(
                call["name"] == "search_jobs"
                and Search.model_validate(call["args"]) == Search.model_validate(search)
                for call in trace["model_tool_calls"]
            )
        )
        self.assertGreaterEqual(trace["model_responses"], 4 + int(kind == "ambiguous"))
        self.assertGreaterEqual(len(brief.evidence), notes["target"])
        self.assertTrue(set(brief.evidence) <= rows.keys())

        # Rebuild the published counts using only linked ads and the cited skill mentions.
        accepted = {key: {**rows[key], "skills": []} for key in brief.evidence}
        for skill in brief.priority_skills:
            insight = next(
                i
                for i in brief.insights
                if i.finding.startswith(skill_label(skill) + " appears in ")
            )
            variants = [skill, *(k for k, v in SKILL_ALIASES.items() if v == skill)]
            for key in insight.posting_ids:
                self.assertIn(skill, supported_skills(accepted[key], variants))
                accepted[key]["skills"].append(skill)
        expected = report(
            {
                "request": prompt,
                "plan": {
                    "title": brief.recommended_title,
                    "location": notes["location"],
                    "country": country,
                },
                "accepted": accepted,
                "as_of": source["as_of"],
                "mode": notes["mode"],
                "history": notes["clarifications"],
                "searches": notes["searches"],
                "warnings": [],
                "target": notes["target"],
            }
        )
        if selection := trace.get("evidence_choice"):
            self.assertEqual(selection, notes["evidence_choice"])
        self.assertEqual(
            expected.run_notes, {k: v for k, v in notes.items() if k != "evidence_choice"}
        )
        self.assertEqual(brief.hiring_outlook, expected.hiring_outlook)
        self.assertEqual(brief.evidence, expected.evidence)
        self.assertEqual(brief.salary_band, expected.salary_band)
        self.assertEqual(brief.priority_skills, expected.priority_skills)
        self.assertCountEqual(brief.insights, expected.insights)
