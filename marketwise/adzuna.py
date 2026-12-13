import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

import httpx
from langchain_core.tools import tool
from pydantic import BaseModel, Field

Country = Literal["gb", "us", "in"]
CURRENCIES = {"gb": "GBP", "us": "USD", "in": "INR"}
CACHE_FILE = Path(__file__).resolve().parents[1] / ".cache" / "adzuna.sqlite3"
CACHE_SECONDS = 24 * 60 * 60


class Search(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    location: str = Field(min_length=2, max_length=120)
    country: Country
    days: int = Field(ge=1, le=90)
    pages: int = Field(default=1, ge=1, le=5)


def listing_link(value: object) -> str | None:
    """Keep the public listing path even when Adzuna adds tracking parameters."""
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.scheme not in {"https", "http"} or not parts.hostname or parts.username:
        return None
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def jobs_tool(client: httpx.Client, cache_path: Path | None = CACHE_FILE):
    def fetch_page(url, params):
        response = client.get(url, params=params, timeout=12.0)
        response.raise_for_status()
        rows = response.json()["results"]
        if not isinstance(rows, list):
            raise TypeError("Expected a list of postings")
        jobs = []
        for row in rows:
            if not isinstance(row, dict) or not row.get("id") or not row.get("title"):
                continue
            company = row.get("company")
            name = company.get("display_name") if isinstance(company, dict) else None
            jobs.append(
                {
                    "id": str(row["id"]),
                    "title": str(row["title"])[:240],
                    "company": name.strip() if isinstance(name, str) else None,
                    "text": str(row.get("description") or "")[:1200],
                    "created": row.get("created"),
                    "min": row.get("salary_min"),
                    "max": row.get("salary_max"),
                    "predicted": row.get("salary_is_predicted"),
                    "url": listing_link(row.get("redirect_url")),
                }
            )
        return {"jobs": jobs, "last_page": len(rows) < 50}

    def page(url, query):
        def download():
            credentials = {
                name: os.getenv(env)
                for name, env in (("app_id", "ADZUNA_APP_ID"), ("app_key", "ADZUNA_APP_KEY"))
            }
            if not all(credentials.values()):
                raise PermissionError("Missing Adzuna credentials.")
            return fetch_page(url, {**query, **credentials})

        if cache_path is None:
            return download()
        cache_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        cache_key = json.dumps([url, query], sort_keys=True)
        with closing(sqlite3.connect(cache_path, timeout=30)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS pages (query TEXT PRIMARY KEY, saved REAL, data TEXT)"
            )
            # A second request for this page waits for the first download to finish.
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM pages WHERE saved < ?", (time.time() - CACHE_SECONDS,))
            hit = db.execute("SELECT data FROM pages WHERE query = ?", (cache_key,)).fetchone()
            if hit:
                return json.loads(hit[0])
            result = download()
            db.execute(
                "INSERT INTO pages VALUES (?, ?, ?)", (cache_key, time.time(), json.dumps(result))
            )
            return result

    @tool(args_schema=Search)
    def search_jobs(title: str, location: str, country: str, days: int, pages: int = 1) -> dict:
        """Search Adzuna for a job title in one location within the last N days."""
        query = {
            "what": title.strip().casefold(),
            "where": location.strip().casefold(),
            "max_days_old": days,
            "results_per_page": 50,
            "sort_by": "date",
        }
        jobs = []
        error = None
        for number in range(1, pages + 1):
            try:
                result = page(
                    f"https://api.adzuna.com/v1/api/jobs/{country}/search/{number}", query
                )
                jobs.extend(result["jobs"])
                if result["last_page"]:
                    break
            except httpx.HTTPStatusError as exc:
                error = f"Adzuna returned HTTP {exc.response.status_code}."
                break
            except PermissionError:
                error = "Check the Adzuna credentials and cache permissions."
                break
            except (httpx.RequestError, ValueError, KeyError, TypeError):
                error = "The Adzuna request failed or the response contained invalid data."
                break
            except (sqlite3.Error, OSError):
                error = "The Adzuna cache is unavailable. Check disk permissions before retrying."
                break
        return {"jobs": jobs, "error": error}

    return search_jobs
