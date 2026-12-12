How Marketwise runs a search
============================

Flask starts one LangGraph thread for each hiring request. The browser keeps a signed session cookie with a run ID. Questions, answers and postings stay on the server.

```mermaid
flowchart TD
    A[Intake] -->|Clear| F[Fetch and review]
    A -->|Needs detail| C[Ask the user]
    C -->|Resume with answers| A
    A -->|Still unclear after two rounds| S[Stop]
    F -->|Too few matches and retries left| F
    F -->|Enough matches or search finished| B[Build brief]
    B --> JSON
    B --> Markdown
```

What the graph remembers
------------------------

| Fields | Why they are there |
| --- | --- |
| request, target | Keep the hiring manager’s original wording and the desired number of matches. |
| plan, questions, history | Keep the role, location and alternative titles alongside the questions and answers that led to them. |
| searches, seen | Record tool arguments and returned counts. Track IDs already reviewed so a wider search can reuse earlier work. |
| accepted | Store the matching ads and their employer, pay, date, source and skills. |
| warnings, stop | Explain shortfalls or provider failures and decide when to finish. |
| mode, as_of, brief | Identify the data source and observation date, then keep the final Pydantic output for both downloads. |

Search and resume
-----------------

Clarification has its own node so resuming a thread can pick up the answer without repeating the previous model call. The web form includes the run ID and question version. A lock prevents two submissions from answering the same question twice.

The fetch node checks each tool call against the plan before contacting Adzuna. It retrieves only new IDs for review in batches of 12. The usual target is 25 matches. The saved examples use five, which also demonstrates how a thin market behaves after both retries. Python calculates counts and pay statistics from the accepted records.

Saved and live runs
-------------------

The examples pair scripted decisions with captured listings. A Texas answer selects both a query and a title filter for that market. Recency uses the observation date stored with the data. The web app also accepts a hosted chat model and live Adzuna tool. That combination still needs a full live test.

In-memory checkpoints keep local setup simple. Restarting the server loses unfinished runs. A shared deployment would need durable checkpoints or a single worker that retains each session.
