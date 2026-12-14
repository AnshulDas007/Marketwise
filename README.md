Marketwise
==========

Marketwise turns a hiring request into a short brief on hiring demand, advertised pay and skills. Each finding lists how many ads support it. Download the Markdown for a client or use the JSON to trace a figure to the original postings.

Startup checks the local configuration. With Adzuna credentials you can search real job ads. With a compatible remote model as well, the agent can review the ads and write a brief. Without credentials you can replay the saved examples. The recorded demonstration uses offline mode.

[Watch the walkthrough](walkthrough.mp4) · [Read the one-page write-up](WRITEUP.md) · [Inspect the samples](samples/README.md)

Run locally
-----------

Install Git and Python 3.13, then open a terminal.

```sh
git clone https://github.com/AnshulDas007/Marketwise.git
cd Marketwise
```

**macOS and Linux**

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m marketwise.web
```

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m marketwise.web
```

Open [Marketwise](http://127.0.0.1:8765/new). Check [the current mode](http://127.0.0.1:8765/health) if the controls differ from the recording.

| Mode | What to do | What to expect |
| --- | --- | --- |
| `listings` | Enter a title and location, click **Review search**, confirm the role, city and country, then click **Search Adzuna**. | Up to 50 ads from the past 14 days. Titles containing the search phrase appear first. This view provides raw listings without a model review or generated brief. |
| `agent` | Enter a hiring request and click **Run live search**. Answer any questions and resume. | The graph calls the model and jobs tool. A successful run produces a brief with JSON and Markdown downloads. |
| `offline` | Choose a saved request and click **Start research**. | Scripted decisions and recorded listings exercise the graph. No network calls are needed. |

To follow the video when search is enabled, expand **Offline test mode** under the search form. Reopen it after **New request**.

- **Engineer in Texas** pauses before the search. Choose a role and city, then select **Resume research**. Austin shows how a small salary sample affects confidence. Dallas demonstrates both retries.
- **Data analyst in London, UK** goes straight to the brief. Open the evidence section to check the support for each finding.

The table opens four saved briefs directly. Three come from different answers to the Texas question. The fourth covers London. Use the dropdown above the table to run the graph.

Reading the numbers
-------------------

| Saved search | Matching ads | Comparable annual salaries | Median midpoint | Middle 50% |
| --- | ---: | ---: | ---: | ---: |
| Data analyst in London | 15 | 10 | GBP 48,408 | GBP 40,375–68,750 |
| Software engineer in Austin | 25 | 2 | USD 152,000 | USD 133,500–170,500 |
| Civil engineer in Houston | 5 | 0 | Unavailable | Unavailable |
| Mechanical engineer in Dallas | 1 | 1 | USD 115,000 | Unavailable |

An ad that says “£30 p/h” counts towards pay disclosure. Its hourly rate stays out of the annual median and middle 50%. The calculation assumes a complete range is annual and in local currency unless the listing indicates a shorter pay period. A truncated ad can hide that detail.

The data was captured on 12 December 2026. The Austin and Dallas samples are too small to set a pay budget. Job ads also say little about the number of candidates available. Confidence measures the number of supporting ads in this sample.

How a request moves through the app
-----------------------------------

Flask starts a LangGraph thread. The graph decides whether to ask for details and whether to widen the search. It reviews new IDs in batches of 12. Python calculates the counts and salary statistics. A single Pydantic record supplies the web view and both downloads.

The model path accepts a LangChain chat model through `marketwise.web.create_app(model)` or `marketwise.runner.run(model, request)`. The model handles intake, tool calls, review and structured writing. See how the code validates each step in the [graph walkthrough](<Project Architecture.md>).

Configuration and costs
-----------------------

Keep private values in the project’s `.env`. Use [.env.example](.env.example) as a reference. Restart the app after changing a setting. Existing process variables take precedence.

- Set `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` for job searches. A confirmed listings search requests one page at most. The tool reuses successful pages from `.cache/adzuna.sqlite3` for 24 hours. Wider agent searches may spend more requests. The [Adzuna evaluation tier](https://developer.adzuna.com/docs/terms_of_service) requires no payment details. Limits depend on the account.
- The optional model connector expects an authorised, organisation-hosted Ollama server over HTTPS with [tool calling](https://docs.ollama.com/api/chat) and [structured outputs](https://docs.ollama.com/capabilities/structured-outputs). Set `MARKETWISE_OLLAMA_URL` to the server base URL and `MARKETWISE_OLLAMA_MODEL` to its deployed model name. Only set `MARKETWISE_OLLAMA_TOKEN` for a server that requires its own bearer token. No local inference process starts. Access, quotas and costs depend on the server operator.
- Health reports configuration only. It makes no calls to either service. The app sends the hiring request, clarifications and job excerpts to the configured model during agent runs. Keep personal and confidential information out of these prompts.

Verification
------------

Open a second terminal in the project directory.

**macOS and Linux**

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip check
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

The startup tests exercise the actual LangChain connector against simulated HTTP responses. They cover Bangalore, Texas and Manchester. The other tests use model substitutes and recorded listings. They cover a search with 205 ads, invalid responses, partial results, empty markets, cache reuse, stale forms and downloads. The [walkthrough](walkthrough.mp4) uses synthetic narration and shows the offline workflow alongside the Python code.

Operating limits
----------------

The current setup runs locally. An end-to-end model run against a real inference server remains unverified. A restart clears unfinished threads. Public hosting would require a production server, shared checkpoints and controls on API spend. Hosted model quality, latency and cost still need verification. See the [acceptance checks](<Project Requirement Doc (PRD).md>) for the remaining work.
