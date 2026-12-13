Saved searches
==============

Both examples replay Adzuna listings captured on 12 December 2026. The role filters and skill list are scripted. These files test the graph, the pause and the calculations. They cannot establish how accurately a hosted model selects ads.

| Request | Clarification | Matches | Downloads |
| --- | --- | --- | --- |
| Data analyst in London, UK | None | 15 | [Markdown](offline/clear/brief.md) · [JSON](offline/clear/brief.json) |
| Engineer in Texas | Which engineering specialty and city should the search cover? Software engineering in Austin, Texas. | 25 | [Markdown](offline/ambiguous/brief.md) · [JSON](offline/ambiguous/brief.json) |

To check a figure, find its `posting_ids` in the JSON brief and look up those IDs in the corresponding [London](offline/clear/search.json) or [Texas](offline/ambiguous/search.json) capture. The JSON also maps IDs to source links. Ads may expire.

The Texas recording includes Houston and Dallas as alternative answers. Dallas returns the same IDs across all three windows. The graph keeps one matching ad and reports the shortfall.

The requested hosted runs for Bangalore and Texas are still pending.
