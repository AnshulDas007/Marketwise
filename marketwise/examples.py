"""Two bounded examples for exploring a real graph without a hosted LLM."""
import json
import re

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import tool

from .adzuna import Search
from .graph import Intake, Match, Review

CLEAR = "Data analyst in London, UK"
AMBIGUOUS = "Engineer in Texas"
QUESTION = "Which engineering specialty and city should the search cover?"
ANSWER = "Software engineering in Austin, Texas"
SCENARIOS = {"clear": CLEAR, "ambiguous": AMBIGUOUS}
SKILLS = ("Python", "SQL", "Excel", "Tableau", "Power BI", "Java", "C++", "JavaScript",
          "TypeScript", "Go", "AWS", "PostgreSQL", "Postgres", "Snowflake", "React")
EXAMPLE_MODE = "Guided example with scripted model decisions and saved Adzuna search data"


class ExampleDecisions:
    """A deterministic substitute limited to the two disclosed example requests."""

    def with_structured_output(self, schema):
        if schema is Intake:
            def intake(messages):
                request, history = json.loads(messages[-1][1])
                if request == CLEAR:
                    return Intake(title="Data analyst", location="London", country="gb",
                                  variants=[], questions=[])
                if request != AMBIGUOUS:
                    raise ValueError("Choose one of the two recorded requests.")
                resolved = history and history[-1]["answers"] == [ANSWER]
                return Intake(title="Software engineer" if resolved else "Engineer",
                              location="Austin" if resolved else "Texas", country="us",
                              variants=[], questions=[] if resolved else [QUESTION])
            return RunnableLambda(intake)
        if schema is not Review:
            raise ValueError("Unknown example output schema.")

        def review(messages):
            request, _, rows = json.loads(messages[-1][1])
            pattern = r"data analy(st|tics)" if request == CLEAR else r"software (engineer|develop)"
            matches = []
            for row in rows:
                if re.search(pattern, row["title"], re.I):
                    skills = [s for s in SKILLS if re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)",
                                                               row["text"], re.I)]
                    matches.append(Match(id=row["id"], skills=skills))
            return Review(matches=matches)
        return RunnableLambda(review)

    def bind_tools(self, tools):
        def choose(messages):
            plan = json.loads(messages[-1][1])
            args = {k: plan[k] for k in ("location", "country", "days", "pages")}
            args["title"] = plan["allowed_titles"][0]
            return AIMessage(content="", tool_calls=[{"name": tools[0].name, "id": "example", "args": args}])
        return RunnableLambda(choose)


def recorded_tool(snapshot: dict):
    @tool(args_schema=Search)
    def search_jobs(title: str, location: str, country: str, days: int, pages: int = 1) -> dict:
        """Read the exact saved result for a guided example query."""
        for item in snapshot["responses"]:
            if item["query"] == dict(title=title, location=location, country=country, days=days, pages=pages):
                return {"jobs": item["jobs"], "error": None}
        raise ValueError("This query has no recorded search result.")
    return search_jobs
