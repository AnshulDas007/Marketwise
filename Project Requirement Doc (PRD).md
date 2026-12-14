Marketwise requirements and acceptance checks
=============================================

A customer success manager needs to advise a hiring team on a job title, a salary band and the skills to mention first. A reader should be able to trace each finding to the job ads behind it.

Scope
-----

The workflow accepts a role, a location and optional constraints. It covers India, the UK and the US, using one local currency per search. Job ads show hiring activity. They cannot tell us how many candidates are available or how long a hire will take.

A clear request should go straight to retrieval. A broad one should stop for one to three questions before using the jobs budget. With only Adzuna configured, users can review their query and fetch one page of live listings. Generating a new market brief requires a hosted model. The offline hiring request menu should show “Engineer in Texas” and “Data analyst in London, UK”. The sample table should open the London brief and all three Texas outcomes directly. An unfamiliar role at interview requires a connected model.

Core workflow
-------------

| Phase | Acceptance check | Evidence and gaps |
| --- | --- | --- |
| Intake | Typed state keeps the original request and the evolving plan. | Python `StateGraph` and `TypedDict` are in [graph.py](marketwise/graph.py). Startup tests exercise the LangChain client with simulated HTTP for all three interview prompts. |
| Clarification | Pause, persist the question and resume the same thread. Skip the pause for a clear request. | `interrupt()`, `InMemorySaver` and `Command(resume=...)` work through the web form. Tests cover vague replies, stale forms and expiry. |
| Search | Offer a bound jobs tool, validate the plan, deduplicate and retry at most twice. | Both conditional edges and the LangChain tool are present. Manual browser tests retrieved real Adzuna listings for Bangalore, Austin and Manchester. Repeat lookups reused the cache. A hosted model has yet to choose and execute a real query in this build. |
| Analysis | Count demand, recency, employers and distinct skill mentions. Calculate comparable pay and disclosure. | Tests cover 205 ads, aliases, incomplete pay, missing results and provider failures. An ad with a short-term rate counts towards disclosure and stays out of annual pay statistics. Model relevance and extraction accuracy still need a live comparison with human judgements. |
| Brief | Produce a short summary, findings with confidence and counts, recommendations, one outlook and run notes in both formats. | Pydantic validates the output. Replays use calculated text. Tests cover changed figures, invalid summaries and an empty market. |
| Delivery | A reviewer can clone the public repository, launch the app, read the write-up and watch the walkthrough. | All four replays match the published JSON and Markdown. The job search accepts new roles when Adzuna is configured. The two requested hosted-model runs and a fresh model-led interview search remain open. |

Submission files
----------------

- [Setup and limitations](README.md) and [blank environment template](.env.example)
- [Samples and provenance](samples/README.md), including the recorded questions and answers
- [One-page write-up](WRITEUP.md) and [narrated walkthrough](walkthrough.mp4)

Optional features
-----------------

The browser handles clarification. Malformed structured responses receive one retry. Checkpoints live in memory and batches run sequentially. Public hosting, a separate approval step for the plan, parallel review with LangGraph Send and preference storage across runs are outside this build.

Release checks
--------------

Run the tests from a fresh Python 3.13 environment. Confirm that the keys, local tracker, job cache and private assessment stay outside Git. Before relying on the hosted workflow, run “Data Analyst, Bangalore” and “Engineer, Texas”, capture both exports and the clarification exchange, and compare them with the underlying ads. Record model cost, latency and token usage. Any paid service needs approval.
