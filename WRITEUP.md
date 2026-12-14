How Marketwise builds a hiring brief
===================================

Ten [Bangalore data analyst ads](samples/generated/clear/brief.md) matched the request. Only one gave a comparable annual salary. Its midpoint was INR 1,450,000. I’d ask for more evidence before recommending a salary band.

Architecture
------------

Flask starts a LangGraph thread. The [typed state](marketwise/graph.py#L77-L99) keeps the request, search plan and results together. The graph tracks every ID it sees separately from those it accepts. Duplicate ads cannot inflate the count.

On [GitHub Actions](https://github.com/AnshulDas007/Marketwise/actions/runs/49226894109), Qwen3 4B called the [Adzuna tool](marketwise/adzuna.py) against archived pages. The graph checked the query against the plan. It filtered titles before sending batches of 12 ads to the model for relevance and skills. Above 200 new ads, LangGraph Send distributes work across up to four workers.

Python calculates the figures and counts each skill once per ad. Both runs rejected two model drafts. The model then chose the focus and Python wrote the sentences from verified figures. One [Pydantic record](marketwise/report.py) supplies both downloads.

Human in the loop
-----------------

Bangalore skipped clarification. For [“Engineer, Texas”](samples/generated/ambiguous/run.json), the model asked about the discipline and location. The graph called `interrupt()` before searching. An in-memory checkpoint kept the thread. The test resumed it with `Command(resume=...)` and the answers “Software engineer” and “Austin”. The [web app](marketwise/web.py) also offers plan review, cancellation and an optional saved target.

Failure modes
-------------

When too few ads match, the graph widens the window from 14 days to 30, then 90. A rate limit stops further calls. Zero matches means no outlook. Fewer than ten supporting ads gives low confidence, ten to 29 medium and 30 or more high. These thresholds flag thin samples. Ads cannot establish candidate supply.

What’s next
-----------

In Austin the model mistook “Oracle PD”, an internal programme, for a skill. The phrase appeared in two ads, so literal verification missed the error. I’d compare role and skill decisions with independent human reviews. The [public demo](https://anshuldas007.github.io/Marketwise/) shows saved searches. A fresh interview run needs a connected model.
