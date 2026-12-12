# Marketwise architecture

## Execution flow

```mermaid
flowchart TD
    Start --> Intake
    Intake -->|Clear| Fetch
    Intake -->|Ambiguous| Clarify
    Intake -->|Still vague after two rounds| Stop
    Clarify -->|Resume with answers| Intake
    Fetch["Select tool arguments, fetch, deduplicate and review in batches"] -->|Too few and attempts remain| Fetch
    Fetch -->|Enough, error or retries exhausted| Brief
    Brief --> JSON
    Brief --> Markdown
```

## Implemented components

The graph runs as a library. Intake and clarification are separate nodes so resuming a checkpoint avoids repeating a model call. The fetch node validates the selected tool arguments, pages through the bounded job search and reviews fresh IDs before routing. The reporting node computes statistics from the retained records. Each invocation uses an in-memory checkpointer. The interactive runner exports both formats under a unique run directory.

Offline tests exercise both routing decisions, a 205-posting retrieval over five pages, pay exclusions and a quota failure. A configured hosted model and live Adzuna data are required for end-to-end validation.

## Browser flow and state fields

Flask accepts a request and starts one graph per run. The signed browser session carries a random run identifier. The checkpoint stays in server memory. A response containing an interrupt renders a form. On submit the server checks the run identifier and question version, then invokes the same graph with a resume command. Each completed run can download one validated brief in either format.

| State field | Purpose |
| --- | --- |
| request, target | Original hiring request including optional constraints, and desired number of relevant ads |
| mode, as_of | Provenance and capture time for reproducible examples |
| plan, questions, history | Extracted role, market, equivalent titles, outstanding questions and the answer transcript |
| searches, seen | Executed tool arguments, result counts and unique posting IDs for deduplication |
| accepted | Relevant evidence keyed by posting ID, including pay, dates, employer and extracted skills |
| warnings, stop | Missing evidence, interrupted providers and conditions ending retrieval |
| brief | Serializable Pydantic output, shared by UI, JSON and Markdown |

Guided mode injects deterministic decisions and a recorded jobs tool. The same graph accepts a hosted chat model and the live Adzuna tool through the web app factory. The sample adapter represents only its two documented scenarios. Recency uses capture time. The UI uses a capability-limited session per browser and a per-run lock to serialize duplicate answers. A process restart drops in-flight work. No cross-run preference store is configured.
