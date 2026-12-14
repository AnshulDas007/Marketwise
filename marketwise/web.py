import hashlib
import json
import os
import secrets
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock, RLock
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
from langchain_core.tools import BaseTool
from langgraph.store.base import BaseStore
from langgraph.store.sqlite import SqliteStore
from langgraph.types import Command

from .adzuna import jobs_tool
from .examples import (
    EXAMPLE_MODE,
    SCENARIOS,
    TEXAS_MARKETS,
    ExampleDecisions,
    recorded_tool,
)
from .graph import PlanEdit, build_graph
from .hosted import hosted_model
from .listings import listings
from .report import Brief, skill_label

SAMPLES = Path(__file__).resolve().parents[1] / "samples" / "offline"


@dataclass
class Run:
    graph: object
    slug: str
    state: dict = field(default_factory=dict)
    version: int = 0
    touched: float = field(default_factory=monotonic)
    lock: Lock = field(default_factory=Lock)


def preference_store(path: Path) -> SqliteStore:
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    store = SqliteStore(sqlite3.connect(path, check_same_thread=False, isolation_level=None))
    store.setup()
    return store


def create_app(model: BaseChatModel | None = None, *, store: BaseStore | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_hex(32),
        MAX_CONTENT_LENGTH=16_384,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_HTTPONLY=True,
    )
    runs: dict[str, Run] = {}
    registry_lock = RLock()

    def preferences():
        nonlocal store
        with registry_lock:
            if store is None:
                store = preference_store(SAMPLES.parents[1] / ".cache" / "preferences.sqlite3")
        return store

    model, live_jobs, setup_error = services(model)
    live = model is not None and live_jobs is not None

    app.add_template_filter(skill_label)
    saved = {
        slug: Brief.model_validate_json((SAMPLES / slug / "brief.json").read_bytes())
        for slug in ("clear", "ambiguous", "houston", "dallas")
    }

    def current_run():
        run = runs.get(session.get("run"))
        if run and (run.lock.locked() or monotonic() - run.touched <= 3600):
            return run
        return None

    def preference_id():
        token = request.cookies.get("mw_preferences") or session.get("profile")
        if not token:
            return None
        return hashlib.sha256(token.encode()).hexdigest()

    def render(error=None, status=200, *, fresh=False, sample=None):
        run = None if fresh or sample else current_run()
        state = run.state if run else {}
        pauses = state.get("__interrupt__", [])
        brief = Brief.model_validate(state["brief"]) if state.get("brief") else saved.get(sample)
        session.setdefault("csrf", secrets.token_urlsafe(24))
        pause = pauses[0].value if pauses else []
        profile = preference_id()
        remembered = (
            {
                mode: bool(profile and preferences().get(("preferences", profile, mode), "target"))
                for mode in ("offline", "agent")
            }
            if not run
            else {}
        )
        return render_template(
            "index.html",
            run=run,
            state=state,
            error=error,
            brief=brief,
            sample=sample,
            saved=saved,
            live=live,
            can_search=live_jobs is not None,
            setup_error=setup_error,
            requests=SCENARIOS,
            markets=TEXAS_MARKETS,
            questions=pause if isinstance(pause, list) else [],
            proposal=pause if isinstance(pause, dict) else None,
            remembered=remembered,
        ), status

    @app.before_request
    def check_form():
        if request.method == "POST" and (
            not session.get("csrf")
            or not request.form.get("csrf", "").isascii()
            or not secrets.compare_digest(request.form.get("csrf", ""), session["csrf"])
        ):
            return render("This form expired. Refresh the page and try again.", 403)

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "hosted_model_configured": model is not None,
            "adzuna_configured": live_jobs is not None,
            "mode": "agent" if live else "listings" if live_jobs else "offline",
            "setup_error": setup_error,
        }

    @app.get("/")
    def home():
        return render()

    @app.get("/new")
    def new_request():
        return render(fresh=True)

    @app.get("/samples/<slug>")
    def sample_brief(slug):
        if slug not in saved:
            abort(404)
        return render(sample=slug)

    @app.errorhandler(404)
    def missing_page(error):
        return render(
            "We couldn't find that page or brief. Start a new search below.", 404, fresh=True
        )

    @app.post("/start")
    def start():
        slug = request.form.get("scenario", "")
        review = request.form.get("review_plan") == "yes"
        memory = preferences() if review else None
        if slug in SCENARIOS:
            snapshot = json.loads((SAMPLES / slug / "search.json").read_text(encoding="utf-8"))
            graph = build_graph(
                ExampleDecisions(), recorded_tool(snapshot), offline=True, store=memory
            )
            inputs = {
                "request": SCENARIOS[slug],
                "as_of": snapshot["as_of"],
                "target": 5,
                "mode": EXAMPLE_MODE,
            }
        elif slug == "live":
            prompt = request.form.get("request", "").strip()
            if not 3 <= len(prompt) <= 2000:
                return render("Enter a request between 3 and 2,000 characters.", 400, fresh=True)
            if not live:
                return listings(live_jobs, prompt)
            graph = build_graph(model, live_jobs, store=memory)
            inputs = {
                "request": prompt,
                "mode": "Hosted model with Adzuna listings (cached for up to 24 hours).",
            }
        else:
            return render("Choose an available request.", 400)
        if review:
            session.setdefault("profile", secrets.token_urlsafe(32))
            inputs.update(review_plan=True, preference_id=preference_id())
        key = secrets.token_urlsafe(24)
        run = Run(graph, slug)
        with registry_lock:
            for stale in [
                k for k, r in runs.items() if monotonic() - r.touched > 3600 and not r.lock.locked()
            ]:
                runs.pop(stale)
            if len(runs) >= 128 and session.get("run") not in runs:
                return render("The server is at capacity. Try again later.", 503)
            runs.pop(session.get("run"), None)
            runs[key] = run
            session["run"] = key
        with run.lock:
            return advance(key, run, inputs)

    def advance(key, run, inputs):
        try:
            run.state = run.graph.invoke(inputs, {"configurable": {"thread_id": key}})
        except (ValueError, RuntimeError, OSError, KeyError, TypeError) as exc:
            app.logger.warning("Graph invocation failed (%s)", type(exc).__name__)
            run.state = {"warnings": ["The run could not finish. Start a new request to retry."]}
        run.version += 1
        run.touched = monotonic()
        return redirect(url_for("home"), code=303)

    @app.post("/resume")
    def resume():
        key = session.get("run")
        run = current_run()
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
            proposal = pauses[0].value
            if isinstance(proposal, dict) and proposal.get("kind") == "plan":
                if request.form.get("decision") == "cancel":
                    return advance(key, run, Command(resume="cancel"))
                if request.form.get("decision") != "approve":
                    return render("Approve the plan to begin the search.", 400)
                try:
                    edit = PlanEdit.model_validate(request.form.to_dict())
                    edit.check_scope(proposal, run.slug != "live")
                except ValueError:
                    return render("Check the role, location, country and posting target.", 400)
                response = advance(key, run, Command(resume=edit.model_dump()))
                if edit.remember and "approved_plan" in run.state:
                    response.set_cookie(
                        "mw_preferences",
                        request.cookies.get("mw_preferences") or session["profile"],
                        httponly=True,
                        secure=request.is_secure,
                        samesite="Strict",
                        max_age=90 * 86400,
                    )
                return response
            answers = [
                request.form.get(f"answer{i}", "").strip() for i in range(len(pauses[0].value))
            ]
            if any(not a or len(a) > 1000 for a in answers):
                return render("Enter an answer of up to 1,000 characters for each question.", 400)
            return advance(key, run, Command(resume=answers))

    @app.post("/forget")
    def forget_preferences():
        if profile := preference_id():
            for mode in ("agent", "offline"):
                preferences().delete(("preferences", profile, mode), "target")
        session.pop("profile", None)
        response = redirect(url_for("new_request"), code=303)
        response.delete_cookie("mw_preferences")
        return response

    @app.get("/samples/<slug>/brief.<fmt>")
    @app.get("/brief.<fmt>")
    def download(fmt, slug=None):
        if fmt not in {"md", "json"}:
            abort(404)
        if slug is not None:
            if slug not in saved:
                abort(404)
            brief = saved[slug]
        else:
            run = current_run()
            if not run or "brief" not in run.state:
                abort(404)
            if request.args.get("run", session["run"]) != session["run"]:
                return render("A newer request replaced this brief. Open the latest result.", 409)
            brief = Brief.model_validate(run.state["brief"])
        body = brief.markdown() if fmt == "md" else brief.model_dump_json(indent=2)
        return Response(
            body,
            mimetype="text/markdown" if fmt == "md" else "application/json",
            headers={"Content-Disposition": f'attachment; filename="marketwise-brief.{fmt}"'},
        )

    @app.post("/listings")
    def confirmed_search():
        response = listings(live_jobs)
        if response[1] == 200:
            with registry_lock:
                runs.pop(session.pop("run", None), None)
        return response

    return app


def services(
    model: BaseChatModel | None,
) -> tuple[BaseChatModel | None, BaseTool | None, str | None]:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    error = None
    if model is None:
        try:
            model = hosted_model()
        except (ValueError, httpx.InvalidURL):
            error = "Check the remote model settings. Model analysis is unavailable."
    has_jobs = all(os.getenv(k, "").strip() for k in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY"))
    if not has_jobs:
        error = "Live search needs both Adzuna credentials."
    tool = jobs_tool(httpx.Client(trust_env=False)) if has_jobs else None
    return model, tool, error


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=8765, debug=False)
