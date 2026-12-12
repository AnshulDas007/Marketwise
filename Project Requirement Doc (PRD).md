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

## Verification status

The offline graph suite covers both routes, same-thread resume, sparse results, deduplication, a quota error, batches above 200 records and incomparable pay. Live service integration, real sample briefs and the demo remain open.
