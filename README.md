# Marketwise

Marketwise turns a hiring request into a talent market brief about demand, pay and skills. A typed Python LangGraph workflow asks for clarification when needed, searches Adzuna through a model-bound tool, reviews postings in batches, and creates JSON and Markdown from one Pydantic brief.

## Setup and tests

Use Python 3.13. From the project directory, run the following on macOS or Linux.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp -n .env.example .env
.venv/bin/python -m unittest discover -s tests -v
```

For live data, enter the Adzuna application ID and key in the ignored local environment file. The [Adzuna API](https://developer.adzuna.com/overview) supplies vacancy data. Its free evaluation key requires no payment details. Check account quotas and [attribution and licensing terms](https://developer.adzuna.com/docs/terms_of_service) before publishing results.

## Usage

The library entry point is `marketwise.runner.run(model, request)`. Supply a configured hosted LangChain chat model supporting tool calls and structured output. The runner reads follow-up answers from standard input and returns the directory containing the JSON and Markdown brief. The hosted provider adapter, credentials and live verification are pending. No local model runtime is required.

## Scope and results

The offline suite uses a scripted model and simulated HTTP transport. It exercises same-thread resume, direct routing, bounded retries, duplicate IDs, batches above 200 rows, pay exclusions and quota errors. The current country mappings cover India, the UK and the US. Results describe the sampled postings, and missing or predicted salaries are excluded from comparable pay. An in-memory checkpoint expires on process exit. There is no hosted deployment. Live samples and the recorded walkthrough are pending.

Read the [one-page technical write-up](WRITEUP.md), [architecture](<Project Architecture.md>) and [requirements](<Project Requirement Doc (PRD).md>).

A live Adzuna smoke test returned 50 listings for a London data analyst query with a 14-day window. The graph tests use fixtures and can be repeated without credentials.
