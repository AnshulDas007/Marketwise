"""User-confirmed Adzuna lookups when the reasoning service is unavailable."""

import re

from flask import render_template, request
from langchain_core.tools import BaseTool
from pydantic import ValidationError

from .adzuna import Search

MARKETS = {"in": "India", "us": "United States", "gb": "United Kingdom"}
COUNTRIES = {
    "uk": "gb",
    "usa": "us",
    **{k: k for k in MARKETS},
    **{name.lower(): k for k, name in MARKETS.items()},
}


def search_fields(prompt: str) -> dict[str, str]:
    parts = [
        part.strip() for part in re.split(r",|\s+in\s+", prompt, flags=re.IGNORECASE, maxsplit=1)
    ]
    title, location = parts[0], parts[-1] if len(parts) > 1 else ""
    place, sep, suffix = location.rpartition(",")
    country = COUNTRIES.get(suffix.strip().casefold(), "") if sep else ""
    return {
        "title": title,
        "location": place.strip() if country else location,
        "country": country,
    }


def listings(tool: BaseTool | None, prompt: str | None = None):
    def render(status=200, error=None, jobs=None, hits=0):
        return render_template(
            "index.html", lookup=fields, markets_by_code=MARKETS, jobs=jobs, hits=hits, error=error
        ), status

    fields = (
        search_fields(prompt)
        if prompt is not None
        else {key: request.form.get(key, "").strip() for key in ("title", "location", "country")}
    )
    if tool is None:
        return render_template(
            "index.html",
            error="Adzuna credentials are missing. Open New request for saved examples.",
            lookup=fields,
            unavailable=True,
        ), 503
    if prompt is not None:
        return render()
    try:
        query = Search.model_validate({**fields, "days": 14, "pages": 1})
    except ValidationError:
        return render(400, "Check the job title and location, then choose a country.")
    result = tool.invoke(query.model_dump())
    if result["error"]:
        return render(502, result["error"])
    unique = {job["id"]: job for job in result["jobs"]}
    # Adzuna can match the description even when the title is unrelated.
    phrase = " ".join(query.title.casefold().split())
    exact, others = [], []
    for job in unique.values():
        title = " ".join(job["title"].casefold().split())
        if phrase in title:
            exact.append(job)
        else:
            others.append(job)
    return render(jobs=exact + others, hits=len(exact))
