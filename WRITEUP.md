Marketwise
==========

A hiring manager looking for a software engineer in Austin might see a median salary of USD 152,000 and use it to set a budget. In the saved search, just two of the 25 matching ads supplied comparable annual pay. The brief puts that warning next to the figure.

Architecture
------------

Flask gives each request a LangGraph thread. The typed state holds the original request, answers, search plan, queries, posting IDs and results. Keeping the search history in the graph makes it possible to explain why a search covered 90 days when it started at 14.

With a chat model supplied, intake proposes titles and a market. The model calls the bound Adzuna tool, and Python checks the arguments before spending a request. The graph reviews new ads in batches of 12 and counts relevant IDs before deciding whether to widen the search. This matters when a page contains many unrelated titles. A shortfall can trigger two more searches, at 30 and 90 days.

Python computes salary midpoints, quartiles and counts. The model writes a Pydantic brief. If the figures change, it gets one more attempt. One validated record supplies both downloads.

Where the user decides
----------------------

“Engineer in Texas” leaves the discipline and location open. A separate node calls `interrupt()` before retrieval. Flask submits the answers through `Command(resume=answers)` on the same thread. Intake sees the original request and the answers together. A clear request skips this step. Two unresolved rounds end the run.

Where it can go wrong
---------------------

One employer may advertise under several names. A short excerpt can omit a required skill or the pay period. A high count tells us how often something appeared in this sample. It says little about candidate supply. I use fewer than 10 supporting ads as a warning, 10 to 29 as partial evidence and 30 or more as a stronger signal. These thresholds are judgement calls.

The published examples use saved Adzuna responses and scripted decisions. Tests exercise the model interface with substitutes. A fresh hosted run remains unverified.

Next check
----------

Run a clear Bangalore request and an ambiguous Texas request with a hosted model. Compare the selected ads and skills with a manual review, trace pay back to the listings, and record latency and token use. I would also save checkpoints across restarts so a user could return to an unfinished brief.
