Marketwise
==========

Marketwise turns a hiring request into a brief about demand, pay and skills. It uses Flask for the browser, LangGraph for clarification and routing, and the Adzuna listings API for job data.

Run locally
-----------

Install Python 3.13 and Git. From a terminal, clone the project and enter its directory.

```sh
git clone https://github.com/AnshulDas007/Marketwise.git
cd Marketwise
```

Choose the commands for your system. They run Python from the project’s virtual environment, so you can skip activation.

**macOS and Linux**

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m marketwise.web
```

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m marketwise.web
```

Open [Marketwise](http://127.0.0.1:8765/). The startup command serves the interface with live research marked unavailable until a hosted model is supplied. To try the workflow without credentials, select a request under Offline test mode. Texas asks you to choose a specialty and city. London opens its saved brief directly.

Live research and offline tests
-------------------------------

The live graph accepts a LangChain chat model through `marketwise.web.create_app(model)` or `marketwise.runner.run(model, request)`. It calls the model for intake, tool arguments, posting review and the final structured brief. Python calculates salary statistics, pay disclosure and support counts and checks the model’s returned figures. A hosted provider still needs to be connected and tested. The checkout includes no verified Gemini integration or live model-backed samples.

Fresh Adzuna retrieval needs the two variables from `.env.example` set in the ignored local `.env`. Successful pages are cached in `.cache/adzuna.sqlite3` for 24 hours. The cache key includes the market, query, window and page. A failed page can be retried while previously downloaded pages remain available. [Adzuna API terms](https://developer.adzuna.com/docs/terms_of_service)

The recordings in [samples/offline](samples/offline/) use real Adzuna postings and scripted decisions. The London recording has 15 matches. The Austin recording has 25, but only two ads supply comparable annual salaries. Neither recording establishes how well a hosted model performs.

Run the tests
-------------

Open a second terminal in the project directory.

**macOS and Linux**

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip check
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
```

Tests use model doubles and simulated HTTP responses. They cover both graph routes, checkpoint resume, pay exclusions, malformed output, disk caching and a 205-posting search. The health check is `/health`. Restarting the Flask process clears unfinished threads. A public deployment would need a production web server and durable checkpoints.

Project files
-------------

- [Sample status](samples/README.md) and [one-page write-up](WRITEUP.md)
- [Graph walkthrough and state fields](<Project Architecture.md>) and [assessment checklist](<Project Requirement Doc (PRD).md>)
- [Earlier video of the offline workflow](walkthrough.mp4), with synthetic narration
