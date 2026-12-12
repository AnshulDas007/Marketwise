import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from statistics import median, quantiles
from typing import Literal

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from .adzuna import CURRENCIES


class Insight(BaseModel):
    finding: str
    confidence: Literal["Low", "Medium", "High"]
    posting_ids: list[str]
    support: int


class Brief(BaseModel):
    summary: str
    insights: list[Insight]
    recommended_title: str
    salary_band: str
    priority_skills: list[str]
    hiring_outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str
    run_notes: SkipJsonSchema[dict] = Field(default_factory=dict)
    evidence: SkipJsonSchema[dict[str, str | None]] = Field(default_factory=dict)
    source: str = "The Adzuna API — https://www.adzuna.co.uk/"

    def markdown(self) -> str:
        notes = self.run_notes
        lines = [
            f"# {self.recommended_title} market brief",
            "",
            self.summary,
            "",
            "What the postings show",
            "----------------------",
            "",
        ]
        for finding in self.insights:
            lines.append(
                f"- {finding.finding} ({finding.confidence.lower()} confidence, n={finding.support})"
            )
        lines.extend(
            [
                "",
                "Hiring recommendations",
                "----------------------",
                "",
                f"- Suggested title: {self.recommended_title}",
                f"- Annual pay: {self.salary_band}",
                f"- Skills to highlight: {', '.join(self.priority_skills) or 'Too little evidence'}",
                "",
                f"Hiring outlook: {self.hiring_outlook}. {self.outlook_reason}",
                "",
                "About this search",
                "-----------------",
                "",
                f"Request: {notes['request']}",
                "",
                notes["mode"],
                f"\nObserved on {notes['as_of'][:10]}. Reviewed {notes['postings_analysed']} relevant postings.",
            ]
        )
        for exchange in notes["clarifications"]:
            for question, answer in zip(exchange["questions"], exchange["answers"]):
                lines.extend(["", f"Question: {question}", f"\nAnswer: {answer}"])
        if not notes["clarifications"]:
            lines.extend(["", "The role and location were clear. No follow-up was needed."])
        for search in notes["searches"]:
            lines.append(
                f"\n- {search['title']} in {search['location']}, last {search['days']} days: "
                f"{search['returned']} returned, {search['new_ids']} new IDs."
            )
        lines.extend(["", *notes["warnings"], *notes["assumptions"], "", self.source])
        return "\n".join(lines) + "\n"


def midpoint(job: dict) -> float | None:
    if str(job.get("predicted")) != "0":
        return None
    # Hourly and monthly amounts would skew the annual pay band.
    if re.search(
        r"\b(hourly|daily|weekly|monthly|per (hour|day|week|month))\b|/\s*(?:hr|hour|day|week|month)\b",
        job["title"] + " " + job["text"],
        re.I,
    ):
        return None
    try:
        low, high = float(job["min"]), float(job["max"])
    except (TypeError, ValueError):
        return None
    if 0 < low <= high and math.isfinite(high):
        return (low + high) / 2
    return None


def report(state: dict) -> Brief:
    plan, jobs = state["plan"], state["accepted"]
    ids = list(jobs)
    insights = []

    def add(finding: str, support: list[str]) -> None:
        n = len(support)
        level = "High" if n >= 30 else "Medium" if n >= 10 else "Low"
        insights.append(Insight(finding=finding, posting_ids=support, support=n, confidence=level))

    count = len(jobs)
    add(f"{count} distinct postings matched the role.", ids)
    recent = []
    now = (
        datetime.fromisoformat(state["as_of"]) if state.get("as_of") else datetime.now(timezone.utc)
    )
    for key, job in jobs.items():
        try:
            posted = datetime.fromisoformat(job["created"])
            if now - timedelta(days=7) <= posted <= now:
                recent.append(key)
        except (TypeError, ValueError):
            pass
    add(f"{len(recent)} postings dated within the past seven days.", recent)
    employers = Counter(job["company"] for job in jobs.values() if job["company"])
    for name, n in employers.most_common(3):
        add(
            f"{name} appears on {n} postings.", [k for k, j in jobs.items() if j["company"] == name]
        )
    pay = {k: value for k, j in jobs.items() if (value := midpoint(j)) is not None}
    unit = CURRENCIES[plan["country"]]
    band = "Insufficient comparable pay evidence"
    disclosed = [
        k
        for k, j in jobs.items()
        if str(j["predicted"]) == "0"
        and any(isinstance(x, (int, float)) and x > 0 for x in (j["min"], j["max"]))
    ]
    if count:
        add(
            f"{len(disclosed)}/{count} ({len(disclosed) / count:.0%}) disclose employer-provided pay.",
            ids,
        )
    coverage = f"{len(pay)}/{count}" if count else "0/0 (no sample)"
    add(f"Comparable employer-provided annual pay coverage: {coverage}.", ids)
    if pay:
        values = list(pay.values())
        add(f"Median annual advertised midpoint: {unit} {median(values):,.0f}.", list(pay))
        if len(values) >= 2:
            low, _, high = quantiles(values, n=4, method="inclusive")
            band = f"{unit} {low:,.0f}–{high:,.0f} annually"
            add(f"Middle 50% of advertised midpoints: {band}.", list(pay))
    skill_ids: dict[str, list[str]] = {}
    for key, job in jobs.items():
        for skill in sorted(set(job["skills"])):
            skill_ids.setdefault(skill, []).append(key)
    skills = sorted(skill_ids, key=lambda name: (-len(skill_ids[name]), name))[:5]
    for skill in skills:
        add(f"{skill} appears in {len(skill_ids[skill])} postings.", skill_ids[skill])
    outlook = "Hard to fill" if count >= 30 and len(employers) >= 10 else "Competitive"
    reason = (
        "At least ten employers are recruiting across thirty or more relevant adverts."
        if outlook == "Hard to fill"
        else "These ads show employers are hiring. They tell us little about how many candidates are available."
    )
    if not count:
        reason = "Unrated in practice: no relevant postings were established. Competitive is the schema default."
    if state["warnings"]:
        reason += " Evidence is incomplete."
    return Brief(
        summary=f"The search found {count} postings matching {plan['title']} in {plan['location']}. "
        f"{len(pay)} supplied comparable annual pay.",
        insights=insights,
        recommended_title=plan["title"],
        salary_band=band,
        priority_skills=skills,
        hiring_outlook=outlook,
        outlook_reason=reason,
        run_notes={
            "mode": state.get("mode", "Configured chat model"),
            "request": state["request"],
            "clarifications": state["history"],
            "searches": state["searches"],
            "postings_analysed": count,
            "warnings": state["warnings"],
            "as_of": now.isoformat(),
            "assumptions": [
                "One country and local currency per brief.",
                "Pay figures use the midpoint of advertised annual ranges. Hourly and estimated pay are excluded.",
                "The outlook reflects demand in these postings. Candidate supply is unknown.",
            ],
        },
        evidence={k: j["url"] for k, j in jobs.items()},
    )
