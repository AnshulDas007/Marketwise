Marketwise: from a hiring request to a brief
============================================

How the graph works
-------------------

The graph makes two decisions. First, is the role and location clear enough to search? Second, after removing duplicate IDs and reviewing the ads, are there enough relevant postings? A short search starts at 14 days. If too few ads match, the graph tries 30 days and then 90. It records each query so a reader can see how wide the search became.

With a hosted model connected, the model picks a title from the search plan and requests the Adzuna tool. Python checks the arguments before fetching. The model reviews new postings in batches of 12. Python counts employers and skills, calculates salary quartiles and renders both downloads from one Pydantic record. This keeps the numbers in the JSON and Markdown in sync.

Where the person comes in
-------------------------

“Engineer in Texas” leaves both the discipline and the city open. The graph calls `interrupt()` before retrieving any ads. After the user answers, Flask sends `Command(resume=answers)` with the original thread ID. The brief keeps the question and answer alongside the search history. The saved example offers three markets with recorded data. A connected model can ask an open-ended question.

Where the brief can mislead
---------------------------

The Austin sample has 25 matching postings, but only two usable annual salaries. That makes the middle 50% a weak basis for a pay decision. Salary estimates and hourly figures are excluded. Skill counts also depend on what appears in the ad snippet. Confidence reflects how many ads support a finding: fewer than 10 is low, 10–29 is medium and 30 or more is high. A larger sample can still miss part of the market.

What comes next
---------------

The guided runs use real job data and scripted decisions. The next check is to run the same requests with a hosted model, compare its selections with a manual review, and measure latency and token use. Persistent checkpoints would let someone close the app and finish a brief the next day.

Verification status
-------------------

The model path requests the final brief through a Pydantic output schema and checks the findings against Python’s counts and pay calculations. If the output changes those figures, the writer retries once. The Adzuna tool caches successful pages on disk for a day so debugging can reuse listings. These checks have been exercised with test doubles. The Bangalore and Texas hosted-model runs remain outstanding. The published recordings are offline tests.
