# Marketwise

Marketwise turns a role and location into a talent market brief. The Python application uses LangGraph for routing and human input, LangChain for model-bound Adzuna search, Pydantic for reports, and Flask for its browser interface.

## Run the web interface

From a fresh checkout with Python 3.13 on macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m marketwise.web
```

Open [the local research desk](http://127.0.0.1:8765). Choose **Engineer in Texas**, select the Austin software engineering answer, then **Resume research**. Inspect the questions and search history, or download either brief format. Choose **Data analyst in London** to see the direct route. The example workflow requires no keys, makes no external calls and has no service fees.

## Data and inference

The two [guided samples](samples/) use search data captured from the Adzuna API and scripted intake, tool choices and review. The same LangGraph nodes, checkpoint, evidence calculations and export schemas run in both modes. The saved snapshots retain listing identifiers, titles, employer, dates, pay fields, source links and selected skill mentions. The condensed text field retains only review evidence. Briefs use the snapshot timestamp so recency remains reproducible. The guided target is five relevant ads and the default for a live run is 25.

For arbitrary hiring requests the application accepts a configured hosted LangChain chat model through `marketwise.web.create_app(model)` or `marketwise.runner.run(model, request)`. It must support tool binding and Pydantic output. A hosted provider connection has yet to be integrated and tested. The browser exposes free-form requests only when a model instance is provided. Gemini has made zero calls in verification.

For fresh Adzuna retrieval, copy `.env.example` to an ignored `.env` and enter the app ID and key there. The [Adzuna API](https://developer.adzuna.com/overview) is the source of vacancies and pay. Evaluation keys require no payment details. Account quotas and commercial licensing are governed by the [provider terms](https://developer.adzuna.com/docs/terms_of_service).

## Verification

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip check
```

The suite checks both routes, checkpoint resume, repeated vague answers, stale submissions, isolated downloads, both export formats, sparse results, rate limits, timeouts, unreadable payloads, partial model failure, and 205 postings across five pages. A browser walkthrough exercised the ambiguous flow. The captured London and Austin examples retained 15 and 25 relevant postings respectively. These are sample counts from bounded searches.

## Deliverables and limitations

- [One-page technical write-up](WRITEUP.md) and [graph design and state fields](<Project Architecture.md>).
- [PDF requirements audit and outstanding items](<Project Requirement Doc (PRD).md>).
- [Clear brief](samples/clear/brief.md) and [ambiguous brief with clarification history](samples/ambiguous/brief.md). Each folder includes matching JSON.
- [Narrated walkthrough](walkthrough.mp4) of the guided browser run and graph code. Narration uses a synthetic voice.

The app runs on localhost, in one process. Its in-memory checkpoints expire on restart. The health endpoint is `/health`. Public deployment would need a production WSGI server, access controls and a shared checkpoint store or single-worker session routing. No deployment service has been provisioned. Country mappings cover India, the UK and the US. Ad snippets may omit skills, employer aliases may differ, and posting data cannot directly measure candidate supply. Live hosted-model accuracy, token consumption, latency and costs remain unmeasured.
