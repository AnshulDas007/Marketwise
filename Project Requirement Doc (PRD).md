Marketwise requirements and acceptance checks
=============================================

A customer success manager needs to advise a hiring team on a job title, a salary band and the skills to mention first. A reader should be able to trace each finding to the job ads behind it.

Scope
-----

The workflow accepts a role, a location and optional constraints. It covers India, the UK and the US, using one local currency per search. Job ads show hiring activity. They cannot tell us how many candidates are available or how long a hire will take.

A clear request should skip clarification. A user can still ask to review the plan. A broad one should stop for one to three questions before using the jobs budget. With only Adzuna configured, users can review their query and fetch one page of live listings. Generating a new market brief requires a hosted model. The offline menu offers “Engineer in Texas” and “Data analyst in London, UK”. The sample table should open the London brief and all three Texas outcomes directly. An unfamiliar role at interview requires a connected model.

Core workflow
-------------

| Phase | Acceptance check | Evidence and gaps |
| --- | --- | --- |
| Intake | Typed state keeps the original request and the evolving plan. | Python `StateGraph` and `TypedDict` are in [graph.py](marketwise/graph.py). Startup tests exercise the LangChain client with simulated HTTP for all three interview prompts. |
| Clarification | Pause, persist the question and resume the same thread. Skip the pause for a clear request. | `interrupt()`, `InMemorySaver` and `Command(resume=...)` work through the web form. Tests cover vague replies, stale forms, expiry and an attempted search for a guessed specialty. |
| Search | Offer a bound jobs tool, validate the plan, deduplicate and retry at most twice. | Both conditional edges and the LangChain tool are present. Manual browser tests retrieved real Adzuna listings for Bangalore, Austin and Manchester. Repeat lookups reused the cache. A GitHub-hosted model chose the arguments for both saved Adzuna queries. The jobs tool served the previously captured pages from its cache. |
| Analysis | Count demand, recency, employers and distinct skill mentions. Calculate comparable pay and disclosure. | Tests cover 205 ads, aliases, incomplete pay, missing results and provider failures. An ad with a short-term rate counts towards disclosure and stays out of annual pay statistics. Model relevance and extraction accuracy still need a live comparison with human judgements. |
| Brief | Produce a short summary, findings with confidence and counts, recommendations, one outlook and run notes in both formats. | Pydantic validates the output. Replays use calculated text. Tests cover changed figures, invalid summaries and an empty market. |
| Delivery | A reviewer can clone the public repository, launch the app, read the write-up and watch the walkthrough. | Each replay matches its published JSON and Markdown. The 2:33 video covers the graph, code and design decisions. The job search accepts new roles when Adzuna is configured. Both hosted model checks used cached data. An unfamiliar interview request still needs a connected model and Adzuna in the running app. |

Submission files
----------------

- [Setup and limitations](README.md) and [blank environment template](.env.example)
- [Samples and provenance](samples/README.md), including the recorded questions and answers
- [One-page write-up](WRITEUP.md) and [narrated walkthrough](https://anshuldas007.github.io/Marketwise/walkthrough.html) with [downloadable MP4](walkthrough.mp4)

Optional features
-----------------

| Feature | Check |
| --- | --- |
| Clarification UI | The Flask form keeps the thread, checks its version and rejects stale answers. |
| Deployment | The [public demo](https://anshuldas007.github.io/Marketwise/) replays saved results. The Python agent runs separately. Public live inference remains outside this deployment. |
| Plan review | Opt in at intake. The graph must wait for approval or edits before it calls the jobs tool. Cancel ends the run. |
| Parallel review | A 205-ad test uses a barrier to confirm overlapping workers, a four-worker limit and stable evidence order. A failed batch leaves the other results intact. |
| Malformed output | A validation failure triggers one more attempt. After two rejected drafts the model can select which facts to feature. The formatter uses the existing evidence without another Adzuna search. |
| Cross-run memory | A saved target survives an app restart in SQLite through LangGraph Store. Tests verify browser isolation and deletion. |

Release checks
--------------

Run the tests from a fresh Python 3.13 environment. Confirm that the keys, local tracker, job cache and private assessment stay outside Git. Before replacing published results, repeat the [model checks](.github/workflows/model-check.yml), verify the raw tool calls, check both exports against the job IDs and review each recommendation. Record model cost, latency and token usage. Any paid service needs approval.
