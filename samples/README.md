Saved searches
==============

Hosted model runs
-----------------

[GitHub Actions run 49226894109](https://github.com/AnshulDas007/Marketwise/actions/runs/49226894109) ran Qwen3 4B on two GitHub-hosted CPU runners. Each used the actual LangChain tool with a cached page of 50 Adzuna ads captured on 14 December 2026. The model supplied the query, reviewed the ads and selected the focus of the brief. Both free-form drafts failed validation on each run. The model then returned a structured editorial choice. Python rendered the final sentences from the verified facts. The files below preserve the workflow output.

| Request | Route | Matches | Downloads |
| --- | --- | ---: | --- |
| Data Analyst, Bangalore | No questions | 10 | [Markdown](generated/clear/brief.md) · [JSON](generated/clear/brief.json) · [Tool trace](generated/clear/run.json) · [Ads](evidence/bangalore.json) |
| Engineer, Texas | Two questions about discipline and location. The test replied “Software engineer” and “Austin” on the same thread. | 13 | [Markdown](generated/ambiguous/brief.md) · [JSON](generated/ambiguous/brief.json) · [Questions and tool trace](generated/ambiguous/run.json) · [Ads](evidence/austin.json) |

The Bangalore run took 238 seconds and used 3,789 input and 1,119 output tokens. Austin took 294 seconds and used 4,734 input and 1,429 output tokens. These timings include CPU inference. The test made no new Adzuna network requests.

Read the skill counts with care. The five Bangalore skills tie at one mention each. In Austin, “Oracle PD” refers to an intern programme in two ads. I would leave it out of the job description. A literal text match can still be a poor recommendation. Bangalore had one comparable annual pay range and Austin had none, so neither brief proposes a salary band.

Offline tests
-------------

Two requests produce four briefs. They replay Adzuna listings captured on 12 December 2026. The role filters and skill list are scripted. These files test the graph, the pause and the calculations. They cannot establish how accurately a hosted model selects ads.

| Request | Clarification | Matches | Downloads |
| --- | --- | --- | --- |
| Data analyst in London, UK | None | 15 | [Markdown](offline/clear/brief.md) · [JSON](offline/clear/brief.json) |
| Engineer in Texas | Software engineering in Austin | 25 | [Markdown](offline/ambiguous/brief.md) · [JSON](offline/ambiguous/brief.json) |
| Engineer in Texas | Civil engineering in Houston | 5 | [Markdown](offline/houston/brief.md) · [JSON](offline/houston/brief.json) |
| Engineer in Texas | Mechanical engineering in Dallas | 1 | [Markdown](offline/dallas/brief.md) · [JSON](offline/dallas/brief.json) |

To check a figure, find its `posting_ids` in the JSON brief and look up those IDs in the corresponding [London](offline/clear/search.json) or [Texas](offline/ambiguous/search.json) capture. The JSON also maps IDs to source links. Ads may expire.

The Texas request asks “Which engineering specialty and city should the search cover?” All three answers use the same Texas capture file. Dallas returns the same IDs across all three windows. The graph keeps one matching ad and reports the shortfall.
