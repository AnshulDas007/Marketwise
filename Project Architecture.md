How Marketwise builds a brief
==============================

[Flask startup](marketwise/web.py) reads the project environment once. It checks job credentials separately from the [remote chat model](marketwise/hosted.py). An explicitly supplied LangChain model takes precedence. The optional Ollama connector uses a dedicated HTTPS server, timeouts and no redirects. Startup and health checks spend no API quota.

With only job credentials, [the listings view](marketwise/listings.py) splits the request into editable fields. A person confirms the role, location and country before a single 14-day Adzuna search. The view removes duplicate IDs and groups ads by whether the search phrase occurs in their title. It makes no claim about relevance and produces no market brief. A model failure during an agent run stops that run or records partial results. It never changes the run into a replay.

An agent or replay search belongs to one LangGraph thread. Flask keeps a signed cookie with a run identifier and a form token. The graph holds the request and the listings in server memory.

```mermaid
flowchart TD
    A[Intake] -->|Clear| F[Choose a query, fetch ads and review new IDs]
    A -->|Ambiguous| Q[Interrupt for clarification]
    Q -->|Resume the same thread| A
    A -->|Still unclear after two answers| S[Explain why the search stopped]
    F -->|Too few matches and another window available| F
    F -->|Target met, windows exhausted or retrieval stopped| B[Check evidence]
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
| `questions`, `history` | Pending questions and the ordered pairs of questions and answers from previous rounds. |
| `target` | Desired number of relevant ads. The model path defaults to 25. Saved searches use five. |
| `searches` | Tool arguments, number returned and new IDs for each attempt. The length determines the next window. |
| `seen`, `accepted` | IDs already encountered and a dictionary of matches keyed by ID. An ad that reappears in a wider search counts once. |
| `warnings`, `stop` | Reasons to qualify the output or stop searching. A stopped search may still have a useful partial sample. |
| `mode`, `as_of` | How the run obtained its data and the reference time for recency. Replays use the original capture time. |
| `brief` | Validated report for the browser and both downloads. Absent during a pause or after a failed run. |

Follow a request
----------------

1. [Intake and routing](marketwise/graph.py). The model returns an `Intake` object. `after_intake` sends a complete plan to retrieval. If a detail could change the search, it routes to `clarify`. A missing role, location or supported market also triggers a question.
2. [Answering](marketwise/web.py). The clarification node calls `interrupt(questions)`. Isolating this call prevents the previous model request from running again when the node restarts. Flask checks the form version and run ID under a lock, then invokes the graph with `Command(resume=answers)`. The node appends the exchange to history. Intake can now refine the plan.
3. [Retrieval](marketwise/adzuna.py). `bind_tools` gives the model one search tool. It selects an allowed title and supplies the market, page count and window. The graph rejects calls outside the plan before dispatch. A local SQLite transaction lets concurrent identical searches share a download. This simple design can make unrelated cache misses wait. An unavailable cache stops retrieval to protect the request budget.
4. [Review](marketwise/graph.py). The graph sends new titles and excerpts to the reviewer in groups of 12. It keeps relevant IDs from that batch, checks each proposed skill against the text and merges aliases such as Postgres and PostgreSQL. `after_search` looks at accepted IDs. A shortfall widens the window from 14 to 30 and then 90 days. A provider error stops the loop.
5. [Evidence](marketwise/report.py). Demand uses unique IDs. Recency counts timestamps within seven days of observation. Employer names stay as recorded. Disclosure counts ads with a positive, non-estimated bound. The median and inclusive quartiles use midpoints of complete, ordered ranges. The pay filter checks the title and excerpt for shorter periods, including “p/h”, “per shift” and “a week”. It assumes the remaining ranges are annual and in the market’s currency. A missing unit can skew the result. One salary can give a median. A band requires at least two. Each finding records its supporting IDs. Percentages use the whole sample as their denominator.
6. [Output](marketwise/graph.py). The writer receives the calculated findings and returns a structured `Brief`. Python checks the title, pay, skills, source and findings, then attaches the original evidence and run notes. A failed validation gets one more attempt without another jobs request. Zero matches end the run without a hiring prediction.

What the replay exercises
-------------------------

[Recorded decisions](marketwise/examples.py) stand in for the model and the jobs service. They use title filters and a fixed skill list. The graph still handles both decisions, interrupts, retries and evidence calculations. The offline outlook uses a demand heuristic. Thirty matches across at least ten employer names trigger “Hard to fill”. Smaller samples receive “Competitive”. This assumption cannot measure candidate supply.

The [terminal runner](marketwise/runner.py) accepts an injected model and writes each completed run to its own directory. The browser takes its dropdown labels and values from the native select. JavaScript adds the glass menu and keyboard controls. Without JavaScript the select handles the same form submission. Opening any of the four published briefs reads its JSON without replacing the active thread. Starting another request replaces the current run. Runs expire an hour after the last graph step. Restarting Flask discards in-memory checkpoints and the signing key. The separate jobs cache lasts up to 24 hours.
