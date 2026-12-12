Marketwise requirements
=======================

A customer success manager needs to explain what employers are offering for a role in a particular market. The brief should be short enough to hand to a client and detailed enough to trace a number back to the ads behind it.

Scope
-----

Accept a hiring request with a role, location and any optional constraints. Ask one to three questions when those details leave the search ambiguous. Use the Adzuna listings API for evidence. Keep keys and the assessment PDF out of Git. Any paid service needs approval.

Build and acceptance checks
---------------------------

| Phase | What should happen | Current evidence |
| --- | --- | --- |
| Intake and clarification | A clear request proceeds. An ambiguous one pauses, records the answers and resumes on the same thread. | London takes the direct route. The Texas request waits for a market selection. Tests cover blank answers, vague replies and old forms. |
| Retrieval | Use a typed LangGraph state, bind the jobs tool to the model, deduplicate the results and broaden at most twice. | The graph and tool are implemented. Live Adzuna retrieval and the two routing decisions have been tested. The model decision has been tested with a stand-in. |
| Analysis | Count relevant postings, recency, leading employers and skills. Report median pay, the middle 50% and disclosure coverage in a consistent currency and period. | Both samples include supporting IDs. Tests exercise mixed pay data, thin results, five pages of ads and provider failures. |
| Brief | Produce JSON and Markdown from a Pydantic model. Include a summary, confidence and support for each insight, hiring recommendations, one outlook and run notes. | The browser exports both formats. Regression tests compare the saved examples with a new replay. |
| Submission | Publish a public repo, README, safe environment template, two sample runs, one-page write-up and a 2–3 minute walkthrough. | The files are published. Both sample runs use scripted model decisions. Two live hosted-model runs are still needed to verify the full workflow. |

Optional work
-------------

The browser handles the clarification pause. Invalid model output has a bounded retry. Public deployment, a separate search-plan approval step, parallel review with LangGraph Send and long-term preference storage are still open.

Latest verification scope
-------------------------

Live-mode code uses a bound jobs tool, model batch reviews and a structured final brief, with exact statistics checked in Python. Offline tests cover these contracts. The final acceptance checks require a verified hosted provider, two genuine sample runs, and a live assessment of output quality and latency. The published replay files are separately labelled under samples/offline.
