Saved searches
==============

Two requests produce four briefs. They replay Adzuna listings captured on 12 December 2026. The role filters and skill list are scripted. These files test the graph, the pause and the calculations. They cannot establish how accurately a hosted model selects ads.

| Request | Clarification | Matches | Downloads |
| --- | --- | --- | --- |
| Data analyst in London, UK | None | 15 | [Markdown](offline/clear/brief.md) · [JSON](offline/clear/brief.json) |
| Engineer in Texas | Software engineering in Austin | 25 | [Markdown](offline/ambiguous/brief.md) · [JSON](offline/ambiguous/brief.json) |
| Engineer in Texas | Civil engineering in Houston | 5 | [Markdown](offline/houston/brief.md) · [JSON](offline/houston/brief.json) |
| Engineer in Texas | Mechanical engineering in Dallas | 1 | [Markdown](offline/dallas/brief.md) · [JSON](offline/dallas/brief.json) |

To check a figure, find its `posting_ids` in the JSON brief and look up those IDs in the corresponding [London](offline/clear/search.json) or [Texas](offline/ambiguous/search.json) capture. The JSON also maps IDs to source links. Ads may expire.

The Texas request asks “Which engineering specialty and city should the search cover?” All three answers use the same Texas capture file. Dallas returns the same IDs across all three windows. The graph keeps one matching ad and reports the shortfall.

The requested hosted runs for Bangalore and Texas are still pending.
