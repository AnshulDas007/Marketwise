How Marketwise builds a hiring brief
===================================

Marketwise turns a hiring request into a brief on demand, pay and skills. In the [Austin search](samples/offline/ambiguous/brief.md), 25 ads matched the role, but only two disclosed comparable annual pay. Their median midpoint was USD 152,000. I’d ask for more evidence before using that figure to set a budget.

Architecture
------------

Flask gives each request a LangGraph thread. Its [typed state](marketwise/graph.py#L41-L59) keeps the request, answers, search plan and findings together. The graph tracks every ad it has seen separately from those it accepts. That way, a page of duplicates can’t satisfy the search target.

The live workflow expects a chat model to propose a query for the [Adzuna tool](marketwise/adzuna.py#L99-L116). Python checks the query against the plan. The model reviews new ads in batches of 12 for relevance and skills. If too few qualify, the graph widens the window from 14 to 30 days, then to 90.

Python calculates pay and counts each skill once per ad. If the model changes a figure, the [brief writer](marketwise/graph.py#L334-L376) gives it one more attempt without fetching the ads again. One [Pydantic record](marketwise/report.py#L14-L35) supplies both JSON and Markdown.

Human in the loop
-----------------

“Engineer in Texas” could mean a civil engineer in Houston or a software engineer in Austin. The graph calls `interrupt()` before fetching ads so the user can choose a discipline and city. An in-memory checkpoint saves the thread. Flask sends the answer back with [`Command(resume=answers)`](marketwise/web.py#L179-L199). Intake reads it alongside the original request. “Data analyst in London, UK” skips the pause.

Failure modes
-------------

In [Dallas](samples/offline/dallas/brief.md), neither retry added a new ID. The brief flags the shortfall and withholds a salary band because only one ad matched. A rate limit stops further calls. If no matches survive review, the graph stops without predicting an outlook.

I assign low confidence when fewer than 10 ads support a finding, medium for 10–29 and high for 30 or more. These cutoffs flag thin samples. Even a large sample says little about candidate supply. A truncated listing can also hide an hourly rate and distort the annual median.

What’s next
-----------

The [published examples](samples/README.md) replay saved Adzuna listings with scripted decisions. The tests use substitutes for the model. I’d run “Data Analyst, Bangalore” and “Engineer, Texas” with a hosted model, check its selections against a manual review and record latency and token use.
