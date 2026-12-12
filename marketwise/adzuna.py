import os
from typing import Literal

import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, Field

Country = Literal["gb", "us", "in"]
CURRENCIES = {"gb": "GBP", "us": "USD", "in": "INR"}


class Search(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=120)
    country: Country
    days: int = Field(ge=1, le=90)
    pages: int = Field(default=1, ge=1, le=5)


def jobs_tool(client: httpx.Client):
    @tool(args_schema=Search)
    def search_jobs(title: str, location: str, country: Country, days: int, pages: int = 1) -> dict:
        """Search Adzuna for a job title in one location within the last N days."""
        app_id, key = os.getenv("ADZUNA_APP_ID"), os.getenv("ADZUNA_APP_KEY")
        if not app_id or not key:
            return {"error": "Missing Adzuna credentials.", "jobs": []}
        params = {
            "app_id": app_id,
            "app_key": key,
            "what": title,
            "where": location,
            "max_days_old": days,
            "results_per_page": 50,
            "sort_by": "date",
        }
        rows = []
        error = None
        for page in range(1, pages + 1):
            try:
                url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
                response = client.get(url, params=params, timeout=12.0)
                response.raise_for_status()
                batch = response.json()["results"]
                if not isinstance(batch, list):
                    raise ValueError("Expected a list")
                rows.extend(batch)
                if len(batch) < 50:
                    break
            except httpx.HTTPStatusError as exc:
                error = f"Adzuna returned HTTP {exc.response.status_code}."
                break
            except (httpx.RequestError, ValueError, KeyError, TypeError):
                error = "Adzuna request failed or returned unreadable data."
                break
        jobs = []
        for row in rows:
            if not isinstance(row, dict) or not row.get("id") or not row.get("title"):
                continue
            company = row.get("company")
            jobs.append(
                {
                    "id": str(row["id"]),
                    "title": str(row["title"])[:240],
                    "company": company.get("display_name") if isinstance(company, dict) else None,
                    "text": str(row.get("description") or "")[:1200],
                    "created": row.get("created"),
                    "min": row.get("salary_min"),
                    "max": row.get("salary_max"),
                    "predicted": row.get("salary_is_predicted"),
                    "url": row.get("redirect_url"),
                }
            )
        return {"jobs": jobs, "error": error}

    return search_jobs
