import json
from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel
from langgraph.types import Command

from .adzuna import jobs_tool
from .graph import build_graph
from .report import MarketBrief


def read_answer(question: str) -> str:
    while True:
        answer = input(question + " ").strip()
        if 1 <= len(answer) <= 1000:
            return answer
        print("Enter between 1 and 1,000 characters.")


def run(model: BaseChatModel, request: str, output: Path = Path("runs"), target: int = 25) -> Path:
    """Ask follow-up questions in the terminal and save both formats together."""
    if not 1 <= target <= 250:
        raise ValueError("Choose a target from 1 to 250 postings.")
    load_dotenv()
    thread_id = uuid4().hex
    config = {"configurable": {"thread_id": thread_id}}
    with httpx.Client() as client:
        graph = build_graph(model, jobs_tool(client))
        state = graph.invoke({"request": request, "target": target}, config)
        while state.get("__interrupt__"):
            questions = state["__interrupt__"][0].value
            answers = [read_answer(question) for question in questions]
            state = graph.invoke(Command(resume=answers), config)
    if "brief" not in state:
        raise ValueError(" ".join(state["warnings"]))
    brief = MarketBrief.model_validate(state["brief"])
    directory = output / thread_id
    directory.mkdir(parents=True)
    (directory / "brief.json").write_text(
        json.dumps(brief.model_dump(), indent=2) + "\n", encoding="utf-8"
    )
    (directory / "brief.md").write_text(brief.markdown(), encoding="utf-8")
    return directory
