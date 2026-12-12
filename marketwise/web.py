import json
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
from time import monotonic

import httpx
from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    abort,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from langchain_core.language_models import BaseChatModel
from langgraph.types import Command

from .adzuna import jobs_tool
from .examples import (
    EXAMPLE_MODE,
    SCENARIOS,
    TEXAS_MARKETS,
    ExampleDecisions,
    recorded_tool,
)
from .graph import build_graph
from .report import Brief

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


@dataclass
class Run:
    graph: object
    slug: str
    state: dict = field(default_factory=dict)
    version: int = 0
    touched: float = field(default_factory=monotonic)
    lock: Lock = field(default_factory=Lock)


def create_app(model: BaseChatModel | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        MAX_CONTENT_LENGTH=16_384,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_HTTPONLY=True,
    )
    runs: dict[str, Run] = {}
    registry_lock = Lock()
    load_dotenv()

    def render(error=None, status=200):
        run = runs.get(session.get("run"))
        state = run.state if run else {}
        pauses = state.get("__interrupt__", [])
        brief = Brief.model_validate(state["brief"]) if state.get("brief") else None
        session.setdefault("csrf", secrets.token_urlsafe(24))
        return render_template(
            "index.html",
            run=run,
            state=state,
            error=error,
            brief=brief,
            live=model is not None,
            requests=SCENARIOS,
            markets=TEXAS_MARKETS,
            questions=pauses[0].value if pauses else [],
        ), status

    @app.before_request
    def check_form():
        if request.method == "POST" and (
            not session.get("csrf")
            or not secrets.compare_digest(request.form.get("csrf", ""), session["csrf"])
        ):
            abort(403)

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/health")
    def health():
        return {"status": "ok", "hosted_model_configured": model is not None}

    @app.get("/")
    def home():
        if session.get("run") not in runs:
            return start_run("ambiguous", show_page=True)
        return render()

    @app.post("/start")
    def start():
        return start_run(request.form.get("scenario", ""))

    def start_run(slug: str, show_page: bool = False):
        if slug in SCENARIOS:
            snapshot = json.loads((SAMPLES / slug / "search.json").read_text())
            graph = build_graph(ExampleDecisions(), recorded_tool(snapshot))
            inputs = dict(
                request=SCENARIOS[slug], as_of=snapshot["as_of"], target=5, mode=EXAMPLE_MODE
            )
        elif slug == "live" and model is not None:
            prompt = request.form.get("request", "").strip()
            if not 3 <= len(prompt) <= 2000:
                return render("Enter a hiring request between 3 and 2,000 characters.", 400)
            graph = build_graph(model, live_jobs)
            inputs = {"request": prompt, "mode": "Hosted model and live Adzuna"}
        else:
            return render("Choose an available request.", 400)
        key = secrets.token_urlsafe(24)
        run = Run(graph, slug)
        with registry_lock:
            for stale in [
                k for k, r in runs.items() if monotonic() - r.touched > 3600 and not r.lock.locked()
            ]:
                runs.pop(stale)
            if len(runs) >= 128:
                return render("The server is at capacity. Try again later.", 503)
            runs.pop(session.get("run"), None)
            runs[key] = run
            session["run"] = key
        return advance(key, run, inputs, show_page=show_page)

    def advance(key, run, inputs, show_page=False):
        try:
            run.state = run.graph.invoke(inputs, {"configurable": {"thread_id": key}})
        except Exception as exc:
            app.logger.warning("Graph invocation failed (%s)", type(exc).__name__)
            run.state = {"warnings": ["The run could not finish. Start a new request to retry."]}
        run.version += 1
        run.touched = monotonic()
        return render() if show_page else redirect(url_for("home"), code=303)

    @app.post("/resume")
    def resume():
        key = session.get("run")
        run = runs.get(key)
        if run is None:
            return render("This run expired. Start the request again.", 409)
        with run.lock:
            pauses = run.state.get("__interrupt__", [])
            if (
                not pauses
                or request.form.get("run_id") != key
                or str(run.version) != request.form.get("version")
            ):
                return render(
                    "This question has already been answered. Refresh to see the latest state.", 409
                )
            answers = [
                request.form.get(f"answer{i}", "").strip() for i in range(len(pauses[0].value))
            ]
            if any(not a or len(a) > 1000 for a in answers):
                return render("Enter an answer of up to 1,000 characters for each question.", 400)
            return advance(key, run, Command(resume=answers))

    @app.get("/brief.<fmt>")
    def download(fmt):
        run = runs.get(session.get("run"))
        if fmt not in {"md", "json"} or not run or "brief" not in run.state:
            abort(404)
        brief = Brief.model_validate(run.state["brief"])
        body = brief.markdown() if fmt == "md" else brief.model_dump_json(indent=2)
        return Response(
            body,
            mimetype="text/markdown" if fmt == "md" else "application/json",
            headers={"Content-Disposition": f'attachment; filename="marketwise-brief.{fmt}"'},
        )

    if model is not None:
        live_jobs = jobs_tool(httpx.Client())
    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8765, debug=False)
