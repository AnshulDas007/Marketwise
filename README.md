Marketwise
==========

A hiring manager asks for an engineer in Texas. Before looking at salaries, it helps to know whether they mean a software engineer in Austin or a civil engineer in Houston. Marketwise asks for that detail, then puts the matching job ads, pay ranges and common skills into a short brief.

Try it on your Mac
------------------

From the project folder, use Python 3.13 to start the Flask app.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m marketwise.web
```

Open [Marketwise](http://127.0.0.1:8765/). The home page opens the Texas request at its clarification step. Pick a specialty and city from the Role and city dropdown. The London sample in the sidebar opens a data analyst brief straight away. Austin, Houston and Dallas each have their own saved search. Choose Resume research to see the results, then download the brief as Markdown or JSON.

Where the numbers come from
---------------------------

The examples replay real Adzuna searches. A small set of rules handles the model’s part of the demo, so replay works offline without a key. The sample files keep posting IDs, source links, pay fields and the skill words used in the analysis. Each brief measures recency from the date of its saved search.

A fresh search needs Adzuna credentials in the local `.env`. Copy `.env.example` to get the variable names. For free-form hiring requests, the app also needs a hosted LangChain model that supports tool calls and structured output. Pass that model to `marketwise.web.create_app(model)` for the browser or `marketwise.runner.run(model, request)` for the terminal. A live hosted-model run is still outstanding. [Adzuna API access and terms](https://developer.adzuna.com/docs/terms_of_service)

What to check
-------------

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip check
```

The tests cover clarification and resume, the two search retries, incomplete salaries, provider errors, a 205-posting search, and the contents of both downloads. The saved London run matched 15 postings. Austin matched 25, but only two had comparable annual pay. Treat a salary recommendation based on two ads cautiously.

The app runs locally in one Flask process. Restarting it clears unfinished requests. The health check is `/health`. A public deployment would need a production server and a way to retain checkpoints across restarts. The supported markets are India, the UK and the US.

Project files
-------------

- [Clear sample](samples/clear/brief.md) and [sample with clarification](samples/ambiguous/brief.md)
- [One-page write-up](WRITEUP.md) and [narrated walkthrough](walkthrough.mp4) (synthetic voice)
- [Graph and state fields](<Project Architecture.md>) and [assessment checklist](<Project Requirement Doc (PRD).md>)
