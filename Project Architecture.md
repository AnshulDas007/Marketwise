How Marketwise builds a brief
==============================

[Flask startup](marketwise/web.py) reads the project environment once. It checks job credentials separately from the [remote chat model](marketwise/hosted.py). An explicitly supplied LangChain model takes precedence. The optional Ollama connector uses a dedicated HTTPS server, timeouts and no redirects. Startup and health checks spend no API quota.

With only job credentials, [the listings view](marketwise/listings.py) splits the request into editable fields. A person confirms the role, location and country before a single 14-day Adzuna search. The view removes duplicate IDs and groups ads by whether the search phrase occurs in their title. It makes no claim about relevance and produces no market brief. A model failure during an agent run stops that run or records partial results. It never changes the run into a replay.

An agent or replay search belongs to one LangGraph thread. Flask keeps a signed cookie with a run identifier and a form token. The graph holds the request and the listings in server memory.

```mermaid
flowchart TD
    A[Intake] -->|Clear, review off| F[Call the jobs tool and deduplicate]
    A -->|Clear, review on| P[Interrupt for plan review]
    P -->|Approve or edit| F
    P -->|Cancel| S
    A -->|Ambiguous| Q[Interrupt for clarification]
    Q -->|Resume the same thread| A
    A -->|Still unclear after two answers| S[Explain why the search stopped]
    F -->|Up to 200 new IDs| D[One worker reviews batches of 12]
    F -->|More than 200| E[Send each batch to a worker]
    D --> M[Merge verified IDs]
    E --> M
    M -->|Below target and attempts remain| F
    M -->|Target met, exhausted or stopped| B[Check evidence]
    F -->|No valid tool call| B
    B -->|No matches| S
    B -->|Matches| W[Calculate figures and validate the brief]
    W -->|Invalid twice| S
    W -->|Valid| R[Show brief and offer JSON and Markdown]
```

State at a checkpoint
---------------------

| Field | Purpose |
| --- | --- |
| `request` | Original wording, including seniority, work arrangement or other constraints. |
| `plan` | Role, location, country, alternative titles and questions from intake. |
| `questions`, `question_source`, `history` | The questions, whether intake validation supplied them, and previous exchanges. A broad role with no specialty must trigger clarification even if the model guesses a title. |
| `review_plan`, `approved_plan` | Ask before retrieval if requested. Keep the confirmed role, location, country and target for the brief. |
| `preference_id` | Hash of a random browser identifier for a saved target. The exported brief excludes this field. |
| `fresh`, `deferred`, `batch_results` | Candidates for this attempt, title variants reserved for a wider search, and the workers’ matches and missed counts. Keeping the variants prevents deduplication from dropping the same ID on a later page. |
| `target` | Desired number of relevant ads. The model path defaults to 25. Saved searches use five. |
| `searches` | Tool arguments, number returned and new IDs for each attempt. The length determines the next window. |
| `seen`, `accepted` | IDs already encountered and a dictionary of matches keyed by ID. An ad that reappears in a wider search counts once. |
| `warnings`, `stop` | Reasons to qualify the output or stop searching. A stopped search may still have a useful partial sample. |
| `mode`, `as_of` | How the run obtained its data and the reference time for recency. Replays use the original capture time. |
| `brief` | Full `MarketBrief` report for the browser and both downloads. Absent during a pause or after a failed run. |

Follow a request
----------------

1. [Intake and routing](marketwise/graph.py). The model returns an `Intake` object. `after_intake` sends a complete plan to the optional approval node or directly to retrieval. If a detail could change the search, it routes to `clarify`. A missing role, location or supported market also triggers a question.
2. [Answering](marketwise/web.py). The clarification node calls `interrupt(questions)`. Isolating this call prevents the previous model request from running again when the node restarts. Flask checks the form version and run ID under a lock, then invokes the graph with `Command(resume=answers)`. The node appends the exchange to history. Intake can now refine the plan. If the user requested review, `approve` pauses with a structured proposal. Accepting a different title drops the old variants. A cancellation ends the run before any jobs call.
3. [Retrieval](marketwise/adzuna.py). `bind_tools` gives the model one search tool. It selects an allowed title and supplies the market, page count and window. The graph rejects calls outside the plan before dispatch. A local SQLite transaction lets concurrent identical searches share a download. This simple design can make unrelated cache misses wait. An unavailable cache stops retrieval to protect the request budget.
4. [Review](marketwise/graph.py). Adzuna can return an engineer ad because it mentions a data analyst in the description. On the first attempt the title must contain the requested role as a phrase. The later windows also accept title variants. This reduces false matches and may miss unconventional names. The graph sends candidate titles and excerpts to the reviewer in groups of 12. The model identifies skills. The graph rejects unquoted terms, occupation labels and the employer’s name. This check can still admit vague phrases. Above 200 new IDs in one attempt, LangGraph `Send` dispatches each batch separately with up to four workers. Smaller sets use one worker to control request pressure. The reducer appends results, then `merge` reconstructs the original API order before deciding whether to retry. A failed batch leaves a partial brief and stops expansion. It keeps relevant IDs from that batch, checks each proposed skill against the text and merges aliases such as Postgres and PostgreSQL. `after_search` looks at accepted IDs. A shortfall widens the window from 14 to 30 and then 90 days. A provider error stops the loop.
5. [Evidence](marketwise/report.py). Demand uses unique IDs. Recency counts timestamps within seven days of observation. Employer names stay as recorded. Disclosure counts ads with a positive, non-estimated bound. The median and inclusive quartiles use midpoints of complete, ordered ranges. The pay filter checks the title and excerpt for shorter periods, including “p/h”, “per shift” and “a week”. It assumes the remaining ranges are annual and in the market’s currency. A missing unit can skew the result. One salary can give a median. A band requires at least two. Each finding records its supporting IDs. Percentages use the whole sample as their denominator.
6. [Output](marketwise/graph.py). The writer receives the calculated findings and the demand label. Thirty or more relevant ads across ten or more named employers give “Hard to fill”. Smaller sets use a provisional “Competitive” label. The data cannot establish spare candidate capacity, so the workflow does not infer “Favourable” from low volume alone. `with_structured_output(Brief)` limits its reply to a summary, outlook and reason. An earlier model run failed when asked to repeat computed fields verbatim. The current graph checks the narrative and combines it with the calculations, evidence and run notes in a `MarketBrief`. Extra fields in the model response fail validation. A failed validation gets one more attempt without another jobs request. After two invalid drafts, the graph asks for an `EvidenceChoice` instead. The model selects the lead topic and outlook evidence, then Python writes the sentences from counts and employer names. The run notes record this fallback. A failed choice or zero matches ends the run without a hiring prediction.

What the replay exercises
-------------------------

[Recorded decisions](marketwise/examples.py) stand in for the model and the jobs service. They use title filters and a fixed skill list. The graph still handles both decisions, interrupts, retries and evidence calculations. The offline outlook uses the same demand thresholds.

The [terminal runner](marketwise/runner.py) accepts an injected model and writes each completed run to its own directory. The browser takes its dropdown labels and values from the native select. JavaScript adds the glass menu and keyboard controls. Without JavaScript the select handles the same form submission. Opening a published brief reads its JSON without replacing the active thread. Starting another request replaces the current run. Runs expire an hour after the last graph step. Restarting Flask discards in-memory checkpoints and the signing key. The separate jobs cache lasts up to 24 hours.

Storage and deployment
----------------------

`SqliteStore` holds only an opt-in target per browser and mode. The graph reads that value when it prepares the plan and writes it after approval. A random HTTP-only browser cookie identifies the preference for 90 days. Forget saved targets removes both values. Losing that cookie prevents retrieval and leaves the old value in the local database. Unfinished graph threads use a separate in-memory checkpointer.

The [integration workflow](.github/workflows/model-check.yml) checks the two requests on separate GitHub-hosted CPU runners. Each starts an isolated Qwen model and passes it to the same graph. Each run gets a temporary jobs cache seeded with one previously retrieved Adzuna page. A search that misses the cache fails because the runner has no jobs credentials. The workflow records the model's tool calls and checks the evidence IDs before proposing a results branch for review.

The [public replay](https://anshuldas007.github.io/Marketwise/) serves prebuilt HTML, assets and downloads. The [builder](scripts/build_pages.py) validates briefs and uses relative links. The browser displays saved answers and a plan preview. It has no API access or server-side state. The [walkthrough player](marketwise/templates/walkthrough.html) streams the finished MP4 directly from the same site. A WebVTT track supplies English captions. Chapter buttons seek within the video. The build excludes the source recording and intermediate audio.
