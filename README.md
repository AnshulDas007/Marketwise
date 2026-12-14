Marketwise
==========

Marketwise turns a hiring request into a short brief on hiring demand, advertised pay and skills. Each finding lists how many ads support it. Download the Markdown for a client or use the JSON to trace a figure to the original postings.

Startup checks the local configuration. With Adzuna credentials you can search real job ads. With a compatible remote model as well, the agent can review the ads and write a brief. Without credentials you can replay the saved examples. The recorded demonstration uses offline mode.

[Open the interactive replay](https://anshuldas007.github.io/Marketwise/) · [Watch the 2:33 walkthrough](https://anshuldas007.github.io/Marketwise/walkthrough.html) · [Read the one-page write-up](WRITEUP.md) · [Inspect the samples](samples/README.md)

Verified model samples
----------------------

The [Bangalore brief](samples/generated/clear/brief.md) went straight through. The [Texas run](samples/generated/ambiguous/run.json) paused for a discipline and location before searching Austin. The hosted Qwen model called the bound Adzuna tool against archived pages. Both runs used the constrained writing fallback. See [the two traces and review notes](samples/README.md) for timing, token use and a skill the model misclassified.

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

Select **Review the search plan first** for a second pause before retrieval. You can approve the plan, change the target or cancel. Live plans also allow a different title, location or country. Offline searches cover fixed markets.

**Remember this target** saves the number for future plans on this browser. It also selects plan review by default. Live and offline plans have separate targets. Use **Forget saved targets** to delete both. The server stores these preferences in `.cache/preferences.sqlite3` through LangGraph Store.

The table opens saved briefs directly. Use the dropdown above it to run the offline graph.

Reading the numbers
-------------------

| Offline search | Matching ads | Comparable annual salaries | Median midpoint | Middle 50% |
| --- | ---: | ---: | ---: | ---: |
| Data analyst in London | 15 | 10 | GBP 48,408 | GBP 40,375–68,750 |
| Software engineer in Austin | 25 | 2 | USD 152,000 | USD 133,500–170,500 |
| Civil engineer in Houston | 5 | 0 | Unavailable | Unavailable |
| Mechanical engineer in Dallas | 1 | 1 | USD 115,000 | Unavailable |

An ad that says “£30 p/h” counts towards pay disclosure. Its hourly rate stays out of the annual median and middle 50%. The calculation assumes a complete range is annual and in local currency unless the listing indicates a shorter pay period. A truncated ad can hide that detail.

The data was captured on 12 December 2026. The Austin and Dallas samples are too small to set a pay budget. Job ads also say little about the number of candidates available. Confidence measures the number of supporting ads in this sample.

How a request moves through the app
-----------------------------------

Flask starts a LangGraph thread. The graph decides whether to ask for details and whether to widen the search. It reviews new IDs in batches of 12. For more than 200 new IDs in a single attempt, LangGraph `Send` distributes the batches across up to four workers. Python calculates the counts and salary statistics. The model returns the summary, outlook and reason under the `Brief` schema. Python combines those fields with the evidence in a `MarketBrief` for the browser and both downloads. If two drafts fail validation, the model chooses which verified facts to feature. Python writes the summary and reason in that case. The run notes identify this fallback.

An early run accepted 48 of 50 Bangalore results, including roles unrelated to data analysis. The first pass now requires the requested role in the job title before the model reviews it. Title variants become eligible on a wider search. This can miss jobs with unusual names. A separate intake check stops a generic request like “Engineer, Texas” before retrieval even if the model guesses the specialty. The run record identifies where each question came from.

The model path accepts a LangChain chat model through `marketwise.web.create_app(model)` or `marketwise.runner.run(model, request)`. The model handles intake, tool calls, review and structured writing. See how the code validates each step in the [graph walkthrough](<Project Architecture.md>).

Configuration and costs
-----------------------

Keep private values in the project’s `.env`. Use [.env.example](.env.example) as a reference. Restart the app after changing a setting. Existing process variables take precedence.

- Set `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` for job searches. A confirmed listings search requests one page at most. The tool reuses successful pages from `.cache/adzuna.sqlite3` for 24 hours. An agent plan requests a page per 50 target matches, up to five pages per attempt. The maximum target of 250 can use 15 requests over three attempts. The [Adzuna evaluation tier](https://developer.adzuna.com/docs/terms_of_service) requires no payment details. Limits depend on the account.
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

The [model integration check](.github/workflows/model-check.yml) runs on a standard [GitHub-hosted runner](https://docs.github.com/en/billing/concepts/product-billing/github-actions) for this public repository. It tests the two requests in parallel. Each runner starts Qwen3 4B and uses a temporary cache containing one archived Adzuna response. It needs no user keys, makes no new job searches over the network and shuts down with the runner. You can repeat it from **Actions → Model integration check → Run workflow**. Successful checks send six output files to a separate branch for review. Compare each run with its source page before copying the files into `samples/generated/`.

The 47 local tests include checks that reconstruct the saved findings from posting IDs. The startup tests exercise the actual LangChain connector against simulated HTTP responses. They cover Bangalore, Texas and Manchester. The local graph tests use model substitutes and recorded listings. They cover a search with 205 ads, invalid responses, partial results, empty markets, cache reuse, stale forms and downloads.

Walkthrough
-----------

[Watch the video with English captions](https://anshuldas007.github.io/Marketwise/walkthrough.html) or [download the MP4](walkthrough.mp4). The narration uses a synthetic voice based on my own recording.

- **0:17** — Follow the two branches in the graph and see what the thread keeps.
- **0:33** — In the offline example, I clarify the Texas request, change the target to three and approve the plan.
- **1:02** — Inspect the model’s Austin tool call and see why the two GitHub Actions runs used cached listings.
- **1:47** — Both drafts failed validation in each run. I show how the fallback works and why a single Bangalore salary cannot support a recommended band.

GitHub Pages
------------

[The public demo](https://anshuldas007.github.io/Marketwise/) replays saved questions, a search plan and downloadable briefs. It works without sign-in. [GitHub Pages serves static files](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages). To run a fresh search, use the Python app above.

From the repository root, use the virtual environment's Python to build into an empty folder. Flask supports the byte ranges a browser needs to jump between video chapters.

```sh
python -m scripts.build_pages runs/site
python -c "from flask import Flask; Flask('preview', static_folder='runs/site', static_url_path='').run(port=8000)"
```

Open the [replay](http://127.0.0.1:8000/index.html) or the [video](http://127.0.0.1:8000/walkthrough.html). For publication, copy only the generated contents, including `.nojekyll`, to a clean checkout of the `gh-pages` branch. Review the changes, commit and push that branch. Pages serves its root directory. The builder refuses to mix existing files into the export.

Operating limits
----------------

The [public interface](https://anshuldas007.github.io/Marketwise/) serves saved results. GitHub Actions starts a temporary model only for the integration tests. It does not provide the Flask app with a running model. A new interview search requires working Adzuna credentials and a separate inference server. Restarting Flask clears unfinished threads. Public hosting of the agent would require a production server, shared checkpoints and controls on API spend. See the [acceptance checks](<Project Requirement Doc (PRD).md>) for the remaining work.
