import json
import os
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from marketwise.adzuna import jobs_tool

QUERY = {"title": "Data Analyst", "location": "Bangalore", "country": "in", "days": 14}


@patch.dict(os.environ, {"ADZUNA_APP_ID": "private-id", "ADZUNA_APP_KEY": "private-key"})
class CacheTests(unittest.TestCase):
    def test_disk_hit_reuses_page_across_clients_until_expiry(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "jobs.sqlite"
            calls = []

            def reply(request):
                calls.append(request)
                return httpx.Response(
                    200,
                    json={
                        "results": [
                            {
                                "id": "1",
                                "title": "Data Analyst",
                                "redirect_url": "https://jobs.example/1?app_key=private-key",
                            }
                        ]
                    },
                )

            def fetch(query):
                with httpx.Client(transport=httpx.MockTransport(reply)) as client:
                    return jobs_tool(client, path).invoke(query)

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(fetch, [QUERY, QUERY]))
            self.assertEqual(results[0], results[1])
            self.assertEqual(len(calls), 1)
            self.assertEqual(fetch({**QUERY, "title": "data analyst"}), results[0])
            self.assertEqual(len(calls), 1)
            with closing(sqlite3.connect(path)) as db, db:
                key, data = db.execute("SELECT query, data FROM pages").fetchone()
                for secret in ("private-id", "private-key"):
                    self.assertNotIn(secret, key + data)
                self.assertEqual(json.loads(data)["jobs"][0]["url"], "https://jobs.example/1")
                db.execute("UPDATE pages SET saved = 0")
            fetch(QUERY)
            self.assertEqual(len(calls), 2)

    def test_bad_metadata_does_not_discard_a_page(self):
        rows = [
            {
                "id": "1",
                "title": "Analyst",
                "company": {"display_name": ["bad"]},
                "redirect_url": "https://[broken",
            },
            {"id": "2", "title": "Analyst"},
        ]

        def reply(request):
            return httpx.Response(200, json={"results": rows})

        with httpx.Client(transport=httpx.MockTransport(reply)) as client:
            page = jobs_tool(client, cache_path=None).invoke(QUERY)
        self.assertIsNone(page["error"])
        self.assertEqual(len(page["jobs"]), 2)
        self.assertIsNone(page["jobs"][0]["company"])
        self.assertIsNone(page["jobs"][0]["url"])

    def test_partial_search_only_retries_missing_page(self):
        with TemporaryDirectory() as folder:
            calls = []

            def reply(request):
                number = int(request.url.path.split("/")[-1])
                calls.append(number)
                if number == 2 and calls.count(2) == 1:
                    return httpx.Response(429)
                rows = (
                    [{"id": str(i), "title": "Analyst"} for i in range(50)] if number == 1 else []
                )
                return httpx.Response(200, json={"results": rows})

            with httpx.Client(transport=httpx.MockTransport(reply)) as client:
                search = jobs_tool(client, Path(folder) / "jobs.sqlite")
                self.assertIn("429", search.invoke({**QUERY, "pages": 2})["error"])
                self.assertIsNone(search.invoke({**QUERY, "pages": 2})["error"])
            self.assertEqual(calls, [1, 2, 2])
