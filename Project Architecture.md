# Marketwise architecture

## Proposed execution flow

```mermaid
flowchart TD
    Intake -->|Clear| Plan
    Intake -->|Ambiguous| Clarify
    Clarify -->|Resume with answers| Plan
    Plan --> Fetch
    Fetch --> Filter[Deduplicate and assess relevance]
    Filter -->|Too few and retries available| Broaden
    Broaden --> Fetch
    Filter -->|Enough or limit reached| Analyse
    Analyse --> Brief[Pydantic brief]
    Brief --> JSON
    Brief --> Markdown
```

A Python CLI drives a LangGraph StateGraph. State carries the original request, clarification history, plan, search attempts, posting evidence, warnings and final brief. A checkpointer associates each clarification interrupt with a thread ID. A model selects arguments for a LangChain tool that queries the Adzuna listings endpoint. Credentials stay inside the tool boundary. Bound search broadening separately from transport retries so a quota error cannot trigger a wider search.

Use the model for language tasks such as resolving ambiguous titles and identifying skill mentions. Aggregate counts and salary distributions in Python so every statistic can be reproduced. Derive both output formats from one validated record. Record weak evidence and missing data explicitly. Posting demand alone cannot measure candidate supply or time to hire.

## Current status

This design describes the implementation target. Live model selection and provider-backed sample runs are pending.
