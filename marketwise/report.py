import math
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from statistics import median, quantiles
from typing import Literal

from pydantic import BaseModel, Field

from .adzuna import CURRENCIES


class Insight(BaseModel):
    finding: str
    confidence: Literal["Low", "Medium", "High"]
    posting_ids: list[str]
    support: int = Field(ge=0)


class Brief(BaseModel, extra="forbid"):
    """The model writes only these fields. All numbers are attached from evidence."""

    summary: str
    hiring_outlook: Literal["Favourable", "Competitive", "Hard to fill"]
    outlook_reason: str


class EvidenceChoice(BaseModel, extra="forbid"):
    lead: Literal["employers", "skills", "pay"]
    outlook_basis: Literal["hiring activity", "employer count"]


class MarketBrief(Brief):
    insights: list[Insight]
    recommended_title: str
    salary_band: str
    priority_skills: list[str]
    run_notes: dict
    evidence: dict[str, str | None]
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
        for insight in self.insights:
            lines.append(
                f"- {insight.finding} ({insight.confidence.lower()} confidence, n={insight.support})"
            )
        skills = ", ".join(skill_label(name) for name in self.priority_skills)
        lines.extend(
            [
                "",
                "Hiring recommendations",
                "----------------------",
                "",
                f"- Suggested title: {self.recommended_title}",
                f"- Salary band: {self.salary_band}",
                f"- Skills to highlight: {skills or 'Too little evidence'}",
                "",
                f"Hiring outlook: {self.hiring_outlook}. {self.outlook_reason}",
                "",
                "Search notes",
                "------------",
                "",
                f"Request: {notes['request']}",
                "",
                notes["mode"],
                "",
                f"Observation date: {notes['as_of'][:10]}",
                "",
                f"Relevant postings analysed: {notes['postings_analysed']}",
            ]
        )
        if approved := notes.get("approved_plan"):
            lines.extend(
                [
                    "",
                    (
                        f"Approved search: {approved['title']} in {approved['location']} "
                        f"({approved['country'].upper()}), target {approved['target']} postings."
                    ),
                ]
            )
        for exchange in notes["clarifications"]:
            for question, answer in zip(exchange["questions"], exchange["answers"]):
                lines.extend(["", f"Question: {question}", "", f"Answer: {answer}"])
        if not notes["clarifications"]:
            lines.extend(["", "The request needed no clarification."])
        lines.append("")
        for search in notes["searches"]:
            lines.append(
                f"- {search['title']} in {search['location']} over {search['days']} days: "
                f"{search['returned']} results, {search['new_ids']} new IDs."
            )
        for note in notes["warnings"] + notes["assumptions"]:
            lines.extend(["", note])
        return "\n".join([*lines, "", self.source, ""])


def evidence_summary(brief: MarketBrief, jobs: dict, choice: EvidenceChoice) -> MarketBrief:
    """Give the model a narrower editorial choice if free wording fails validation."""
    notes = brief.run_notes
    count = len(jobs)
    names = Counter(row["company"] for row in jobs.values() if row.get("company"))
    employers = " and ".join(name for name, _ in names.most_common(2))
    scope = f"{brief.recommended_title} in {notes['location']}"
    opening = f"The search for {scope} found {posting_count(count)}."
    if choice.lead == "employers" and employers:
        opening = f"The {scope} sample includes ads from {employers}."
    elif choice.lead == "skills" and brief.priority_skills:
        skill = skill_label(brief.priority_skills[0])
        opening = f"In the {scope} sample, {skill} was among the most frequently mentioned skills."
    elif choice.lead == "pay":
        opening = f"For {scope}, employers disclosed pay in {notes['pay_disclosures']} of {posting_count(count)}."
    pay = notes["comparable_salaries"]
    if pay == 0:
        detail = "None of the ads gave a comparable annual range, so the sample cannot support a salary band."
    elif pay == 1:
        detail = f"Only one ad supplied a comparable salary midpoint ({notes['median_pay']}), too little to set a band."
    else:
        detail = (
            f"The median salary midpoint was {notes['median_pay']} across {pay} comparable ads."
        )
    reason = brief.outlook_reason
    if names and choice.outlook_basis == "employer count":
        label = "employer" if len(names) == 1 else "employers"
        reason = (
            f"The sample includes {posting_count(count)} and {len(names)} distinct named {label}."
        )
    return MarketBrief.model_validate(
        {
            **brief.model_dump(),
            "summary": f"{opening} {detail}",
            "outlook_reason": reason,
            "run_notes": {
                **notes,
                "evidence_choice": choice.model_dump(),
                "mode": notes.get("mode", "Agent run")
                + " After validation failed, the model selected the focus and Python rendered the wording from verified figures.",
            },
        }
    )


def skill_label(name: str) -> str:
    labels = {
        "power bi": "Power BI",
        "postgresql": "PostgreSQL",
        "javascript": "JavaScript",
        "typescript": "TypeScript",
        "node.js": "Node.js",
        "autocad": "AutoCAD",
        "solidworks": "SolidWorks",
        "civil 3d": "Civil 3D",
        "matlab": "MATLAB",
    }
    if name in {"aws", "sql", "hvac", "fea", "pe", "api", "html", "css"}:
        return name.upper()
    return labels.get(name, name.capitalize())


def positive_amount(raw: object) -> float | None:
    if isinstance(raw, bool):
        return None
    try:
        amount = float(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    return amount if amount > 0 and math.isfinite(amount) else None


def midpoint(job: dict) -> float | None:
    if str(job.get("predicted")) != "0":
        return None
    # Exclude shorter pay periods without rejecting phrases like "weekly meetings".
    if re.search(
        r"\bhourly\b|\b(?:daily|weekly|monthly)\s+(?:pay|rate|salary|wage|compensation)\b"
        r"|\b(?:paid|pay|salary|wage|rate)\s+(?:hourly|daily|weekly|monthly)\b"
        r"|(?:\bper\s+|/\s*)(?:hour|hr|day|shift|week|wk|month|mo)\b"
        r"|\d\s*(?:hourly|daily|weekly|monthly|an\s+hour|a\s+(?:day|shift|week|month))\b"
        r"|\d\s*(?:/\s*h|p[./]?(?:h|hr|d|w|wk)|p/m)\b"
        r"|[£$₹]\s*\d[\d,.]*\s*p\.?m\b",
        job["title"] + " " + job["text"],
        re.IGNORECASE,
    ):
        return None
    low, high = positive_amount(job.get("min")), positive_amount(job.get("max"))
    if low is None or high is None or high < low:
        return None
    return low / 2 + high / 2


def posting_count(count: int) -> str:
    return f"{count} posting" if count == 1 else f"{count} postings"


def report(state: dict) -> MarketBrief:
    plan, jobs = state["plan"], state["accepted"]
    ids = list(jobs)
    count = len(ids)
    if not count:
        raise ValueError("A hiring outlook requires at least one matching posting.")
    insights = []

    def add(finding: str, support: list[str]) -> None:
        n = len(support)
        level = "High" if n >= 30 else "Medium" if n >= 10 else "Low"
        insights.append(Insight(finding=finding, posting_ids=support, support=n, confidence=level))

    add(f"{posting_count(count)} matched the role after removing duplicate IDs.", ids)
    recent = []
    now = datetime.fromisoformat(state["as_of"]) if state.get("as_of") else datetime.now(UTC)
    for key, job in jobs.items():
        try:
            posted = datetime.fromisoformat(job["created"])
            if now - timedelta(days=7) <= posted <= now:
                recent.append(key)
        except (TypeError, ValueError):
            continue
    add(f"Ads posted in the past seven days: {len(recent)} of {count}.", recent)
    employers = Counter(job["company"] for job in jobs.values() if job["company"])
    for name, n in employers.most_common(3):
        add(
            f"{name} appears in {posting_count(n)}.",
            [key for key, job in jobs.items() if job["company"] == name],
        )

    unit = CURRENCIES[plan["country"]]
    disclosed = [
        key
        for key, job in jobs.items()
        if str(job["predicted"]) == "0"
        and any(positive_amount(job[field]) for field in ("min", "max"))
    ]
    pay = {key: value for key, job in jobs.items() if (value := midpoint(job)) is not None}
    add(
        f"Employers disclosed pay in {len(disclosed)} of {posting_count(count)} ({len(disclosed) / count:.0%}).",
        ids,
    )
    add(f"Comparable annual ranges: {len(pay)} of {posting_count(count)}.", ids)
    band = "Insufficient comparable pay evidence"
    median_pay = None
    if pay:
        values = list(pay.values())
        median_pay = f"{unit} {median(values):,.0f}"
        add(f"The median annual salary midpoint was {median_pay}.", list(pay))
        if len(values) >= 2:
            low, _, high = quantiles(values, n=4, method="inclusive")
            band = f"{unit} {low:,.0f}–{high:,.0f} annually"
            add(f"The middle 50% of salary midpoints fell within {band}.", list(pay))

    skill_ids: dict[str, list[str]] = {}
    for key, job in jobs.items():
        for skill in sorted(set(job["skills"])):
            skill_ids.setdefault(skill, []).append(key)
    skills = sorted(skill_ids, key=lambda name: (-len(skill_ids[name]), name))[:5]
    for skill in skills:
        mentions = skill_ids[skill]
        add(f"{skill_label(skill)} appears in {posting_count(len(mentions))}.", mentions)

    strong_demand = count >= 30 and len(employers) >= 10
    outlook = "Hard to fill" if strong_demand else "Competitive"
    reason = (
        "At least ten employers are recruiting across thirty or more ads."
        if strong_demand
        else "The sample shows open roles, but candidate availability is unknown."
    )
    warnings = list(state["warnings"])
    if 0 < len(pay) < 10:
        warnings.append(
            f"Only {posting_count(len(pay))} supplied comparable pay. "
            "Check more listings before setting a salary."
        )
    return MarketBrief(
        summary=(
            f"The search for “{plan['title']}” in {plan['location']} found {posting_count(count)}. "
            f"Employers listed comparable annual pay in {len(pay)} of {posting_count(count)}."
        ),
        insights=insights,
        recommended_title=plan["title"],
        salary_band=band,
        priority_skills=skills,
        hiring_outlook=outlook,
        outlook_reason=reason,
        run_notes={
            "mode": state.get("mode", "Configured chat model"),
            "request": state["request"],
            **({"approved_plan": state["approved_plan"]} if state.get("approved_plan") else {}),
            "clarifications": state["history"],
            "searches": state["searches"],
            "postings_analysed": count,
            "location": plan["location"],
            "target": state.get("target"),
            "pay_disclosures": len(disclosed),
            "comparable_salaries": len(pay),
            "median_pay": median_pay,
            "warnings": warnings,
            "as_of": now.isoformat(),
            "assumptions": [
                *(
                    []
                    if "Offline test mode" in state.get("mode", "")
                    else [
                        "The first pass requires the role phrase in the title. Wider searches also allow the plan's title variants."
                    ]
                ),
                f"The search uses local pay in {unit}. No currency conversion was applied.",
                "Each annual range contributes its midpoint. Estimates and shorter pay periods are excluded.",
                "The outlook uses demand in this sample. The ads provide no measure of candidate supply.",
            ],
        },
        evidence={key: job["url"] for key, job in jobs.items()},
    )
