# Marketwise requirements

Marketwise helps a customer success manager turn a hiring request into a client brief. A reviewer should be able to clone the public repository, run a new role and location, inspect each number’s evidence and explain how the graph made its decisions.

| Phase | Deliverable | Acceptance check |
| --- | --- | --- |
| 1. Intake and retrieval | Typed LangGraph state, clarification, model-bound Adzuna search tool | A clear request skips the pause. An ambiguous request asks 1–3 targeted questions and resumes on the same thread. |
| 2. Evidence and reporting | Deduplication, relevance checks, bounded broadening, batch analysis and Pydantic brief | At most two broadened searches. Every insight has a support count and confidence. More than 200 postings fit into bounded batches. JSON and Markdown represent the same brief. |
| 3. Submission | README, environment template, two real sample runs, one-page write-up and narrated walkthrough | Samples include the exact request, questions, answers and both output formats. Reviewers can access the public links and follow a 2–3 minute explanation. |

## Analysis requirements

Report the number and recency of relevant postings and the leading employers. Report median pay, the middle 50% and salary disclosure coverage with a stated currency and period. Merge spelling variants and count each skill once per posting. Recommend a title, pay band where supported and skills for the job description. Include one hiring outlook, its rationale and any assumptions. Record thin evidence and distinguish missing salary from zero.

## Constraints

Use real postings and build the analysis from them. Support vague answers, sparse results, timeouts, rate limits and malformed model output. Keep credentials and the assessment document out of version control. API spend requires approval. An optional web interface, hosted deployment and other stretch features follow verified core behavior.

## Requirements audit · 12 December 2026

| Assessment item | Verified status |
| --- | --- |
| Intake, typed state, clarity decision | Implemented. The clear guided request goes straight to retrieval. Optional details remain in the original request and are passed to review. The live planner's interpretation has yet to be evaluated. |
| Human clarification and same-thread resume | Implemented and browser-tested. Questions render before any fetch. Blank answers and stale forms are rejected. Persistently vague answers end with an explanation. |
| Plan, model-bound search, deduplication and bounded retries | Implemented; tests check tool selection contracts, ID deduplication and the two wider windows. Live Adzuna retrieval verified independently. Live model selection of a search is outstanding. |
| Demand, employers, recency, median, middle 50%, pay coverage and skills | Implemented and exercised on captured data. Counts refer to the relevant sample. Salary comparisons require positive, comparable non-predicted pay. Skill mentions are deduplicated per posting. |
| Evidence and final brief | Pydantic record exports as JSON and Markdown with summary, confidence, counts, recommendations, one provisional outlook and run notes. A posting sample cannot directly establish candidate supply. |
| Edge cases | Suite covers 205 rows, sparse data, two clarification rounds, salary exclusions, HTTP 429, network timeout, malformed tool calls, partial review failures and unreadable jobs responses. |
| Public repository, README and environment template | Available. Local credentials, tracker, environment and assessment PDF are excluded. |
| Two samples in both formats with questions | Published guided runs on real job data. Repeat with a real hosted model to demonstrate the complete AI requirement. |
| One-page write-up and demo | Published Markdown write-up plus narrated guided screen recording. The applicant should be prepared to explain the implementation in person. |
| Optional features | Browser UI handles the clarification interrupt. Model output retry is bounded. Public deployment, second plan-approval interrupt, parallel Send batches and cross-run preference memory are outstanding. |

Submission readiness depends on a real hosted model. Exercise both sample paths using the chosen provider, inspect relevance and skill quality, record latency and token use, and review evidence before submitting.
