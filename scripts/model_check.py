"""Exercise the agent on a GitHub-hosted CPU runner using two archived Adzuna pages."""

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import httpx
from langchain_core.callbacks import BaseCallbackHandler
from langchain_ollama import ChatOllama
from langgraph.types import Command

from marketwise.adzuna import jobs_tool
from marketwise.graph import build_graph
from marketwise.report import MarketBrief

MODEL = "qwen3:4b"
ROOT = Path(__file__).resolve().parents[1]


class ToolTrace(BaseCallbackHandler):
    def __init__(self):
        self.calls = []
        self.steps = 0
        self.tokens = {"input_tokens": 0, "output_tokens": 0}

    def on_llm_end(self, response, **kwargs):
        self.steps += 1
        message = response.generations[0][0].message
        self.calls.extend(message.tool_calls)
        for key in self.tokens:
            self.tokens[key] += (message.usage_metadata or {}).get(key, 0)


def restore_page(path: Path, location: str) -> dict:
    saved = json.loads((ROOT / "samples/evidence" / f"{location}.json").read_text())
    key = json.dumps([saved["url"], saved["params"]], sort_keys=True)
    # Only this temporary test database treats the archived page as a cache hit.
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE pages (query TEXT PRIMARY KEY, saved REAL, data TEXT)")
        db.execute("INSERT INTO pages VALUES (?, unixepoch(), ?)", (key, json.dumps(saved["page"])))
    return saved


def check(kind: str, prompt: str, location: str):
    start = monotonic()
    trace = ToolTrace()
    model = ChatOllama(
        model=MODEL,
        temperature=0,
        reasoning=False,
        num_ctx=6144,
        seed=37,
        base_url="http://127.0.0.1:11434",
        client_kwargs={"timeout": 300.0},
    )
    config = {"configurable": {"thread_id": kind}, "callbacks": [trace]}
    mode = f"GitHub-hosted integration run with {MODEL} and archived Adzuna data."
    with TemporaryDirectory() as tmp, httpx.Client() as client:
        cache = Path(tmp) / "test.sqlite"
        source = restore_page(cache, location)
        graph = build_graph(model, jobs_tool(client, cache_path=cache))
        state = graph.invoke(
            {"request": prompt, "target": 5, "as_of": source["as_of"], "mode": mode}, config
        )
        if kind == "ambiguous":
            assert state.get("__interrupt__") and not any(
                call["name"] == "search_jobs" for call in trace.calls
            ), "Expected a pause before retrieval"
            questions = state["__interrupt__"][0].value
            assert 1 <= len(questions) <= 3
            # Supply a consistent test answer on the paused thread.
            answers = []
            for question in questions:
                wording = question.lower()
                asks_role = any(
                    word in wording for word in ("discipline", "special", "type of", "field")
                )
                asks_place = any(
                    word in wording for word in ("statewide", "city", "location", "region")
                )
                if asks_role and not asks_place:
                    answers.append("Software engineer")
                elif asks_place and not asks_role:
                    answers.append("Austin")
                else:
                    answers.append("Software engineer in Austin")
            state = graph.invoke(Command(resume=answers), config)
        if state.get("__interrupt__") or "brief" not in state:
            details = {
                "paused": bool(state.get("__interrupt__")),
                "warnings": state.get("warnings"),
                "attempts": len(state.get("searches", [])),
                "matches": len(state.get("accepted", {})),
                "model_responses": trace.steps,
                "tool_calls": len(trace.calls),
                "archive_match": [
                    s["title"].casefold() == source["params"]["what"]
                    and s["location"].casefold() == source["params"]["where"]
                    for s in state.get("searches", [])
                ],
            }
            print(f"::error title={kind}::" + json.dumps(details))
            raise AssertionError("The agent stopped before producing a brief.")
        brief = MarketBrief.model_validate(state["brief"])
    ids = {row["id"] for row in source["page"]["jobs"]}
    assert set(brief.evidence) and set(brief.evidence) <= ids
    assert len(brief.evidence) >= 5 and len(state["searches"]) == 1
    assert not any("partial" in message for message in state["warnings"])
    assert bool(brief.run_notes["clarifications"]) == (kind == "ambiguous")
    for search in state["searches"]:
        assert any(
            call["name"] == "search_jobs"
            and all(search[key] == value for key, value in call["args"].items())
            for call in trace.calls
        )
    assert trace.calls and state["searches"][0]["returned"] == len(ids)
    output = ROOT / "runs" / kind
    output.mkdir(parents=True, exist_ok=True)
    provenance = {
        "request": prompt,
        "model": MODEL,
        "generated_at": datetime.now(UTC).isoformat(),
        "workflow": f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}",
        "revision": os.environ["GITHUB_SHA"],
        "evidence": f"samples/evidence/{location}.json",
        "model_responses": trace.steps,
        "usage": trace.tokens,
        "evidence_choice": brief.run_notes.get("evidence_choice"),
        "model_tool_calls": trace.calls,
        "clarifications": brief.run_notes["clarifications"],
        "answer_source": "integration test input" if kind == "ambiguous" else None,
        "elapsed_seconds": round(monotonic() - start, 2),
    }
    for filename, content in [("brief", brief.model_dump()), ("run", provenance)]:
        (output / f"{filename}.json").write_text(
            json.dumps(content, ensure_ascii=False, indent=2) + "\n"
        )
    (output / "brief.md").write_text(brief.markdown())
    print(kind, len(brief.evidence), "verified IDs,", trace.steps, "model responses")


if __name__ == "__main__":
    if os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("This integration check runs only on GitHub-hosted runners.")
    if os.getenv("ADZUNA_APP_ID") or os.getenv("ADZUNA_APP_KEY"):
        raise SystemExit("The archived-data check must not receive API credentials.")
    try:
        if os.environ["SCENARIO"] == "clear":
            check("clear", "Data Analyst, Bangalore", "bangalore")
        elif os.environ["SCENARIO"] == "ambiguous":
            check("ambiguous", "Engineer, Texas", "austin")
        else:
            raise ValueError("Select a known integration scenario.")
    except Exception as error:
        import traceback

        line = traceback.extract_tb(error.__traceback__)[1].lineno
        print(f"::error file=scripts/model_check.py,line={line}::{type(error).__name__}")
        raise
