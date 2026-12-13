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

TEXAS_MARKETS = {
    ANSWER: ("Software engineer", "Austin", r"software (engineer|develop)"),
    "Civil engineering in Houston, Texas": (
        "Civil engineer",
        "Houston",
        r"civil (engineer|design)",
    ),
    "Mechanical engineering in Dallas, Texas": (
        "Mechanical engineer",
        "Dallas",
        r"mechanical (engineer|design)",
    ),
}
SCENARIOS = {"clear": CLEAR, "ambiguous": AMBIGUOUS}
SKILLS = (
    "Python",
    "SQL",
    "Excel",
    "Tableau",
    "Power BI",
    "Java",
    "C++",
    "JavaScript",
    "TypeScript",
    "Go",
    "AWS",
    "PostgreSQL",
    "Postgres",
    "Snowflake",
    "React",
    "AutoCAD",
    "Civil 3D",
    "SolidWorks",
    "HVAC",
    "Revit",
    "MATLAB",
    "FEA",
    "PE",
)
EXAMPLE_MODE = "Offline test mode. This run uses saved Adzuna listings and scripted decisions."


class ExampleDecisions:
    """Replay the two recorded requests without a model or network access."""

    def with_structured_output(self, schema):
        if schema is Intake:

            def intake(messages):
                request, history = json.loads(messages[-1][1])
                if request == CLEAR:
                    return Intake(
                        title="Data analyst",
                        location="London",
                        country="gb",
                        variants=[],
                        questions=[],
                    )
                if request != AMBIGUOUS:
                    raise ValueError("Choose one of the two recorded requests.")
                answer = history[-1]["answers"][0] if history else None
                if answer in TEXAS_MARKETS:
                    title, location, _ = TEXAS_MARKETS[answer]
                    return Intake(
                        title=title, location=location, country="us", variants=[], questions=[]
                    )
                return Intake(
                    title="Engineer",
                    location="Texas",
                    country="us",
                    variants=[],
                    questions=[QUESTION],
                )

            return RunnableLambda(intake)
        if schema is not Review:
            raise ValueError("This replay only supports intake and posting review.")

        def review(messages):
            request, history, rows = json.loads(messages[-1][1])
            pattern = (
                r"data analy(st|tics)"
                if request == CLEAR
                else TEXAS_MARKETS[history[-1]["answers"][0]][2]
            )
            matches = []
            for row in rows:
                if re.search(pattern, row["title"], re.IGNORECASE):
                    skills = [
                        s
                        for s in SKILLS
                        if re.search(
                            r"(?<!\w)" + re.escape(s) + r"(?!\w)", row["text"], re.IGNORECASE
                        )
                    ]
                    matches.append(Match(id=row["id"], skills=skills))
            return Review(matches=matches)

        return RunnableLambda(review)

    def bind_tools(self, tools):
        def choose(messages):
            plan = json.loads(messages[-1][1])
            args = {k: plan[k] for k in ("location", "country", "days", "pages")}
            args["title"] = plan["allowed_titles"][0]
            return AIMessage(
                content="", tool_calls=[{"name": tools[0].name, "id": "example", "args": args}]
            )

        return RunnableLambda(choose)


def recorded_tool(snapshot: dict):
    @tool(args_schema=Search)
    def search_jobs(title: str, location: str, country: str, days: int, pages: int = 1) -> dict:
        """Return the recorded page for this title, location and search window."""
        for item in snapshot["responses"]:
            if item["query"] == {
                "title": title,
                "location": location,
                "country": country,
                "days": days,
                "pages": pages,
            }:
                return {
                    "jobs": item["jobs"],
                    "error": None,
                    "as_of": item.get("as_of", snapshot["as_of"]),
                }
        raise ValueError("This query has no recorded search result.")

    return search_jobs
