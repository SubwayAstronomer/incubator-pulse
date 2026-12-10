# incubator-pulse

An incubator with a hundred startups gets a hundred monthly update emails, written a hundred
ways. Nobody reads all of them, so the startup that is three months from running out of cash
is noticed late. incubator-pulse reads every update, turns it into a monthly time series
(revenue, burn, cash, team), flags who needs attention, and matches each founder's ask
("we need a backend engineer", "intros to hotel procurement") to a mentor who can help.

## How it works

1. **Read.** Updates arrive from a Gmail label (or a folder of exports). A Gemini agent
   (Pydantic AI) extracts a typed `UpdateReading`: month, metrics, highlights, asks.
2. **Quote every number.** Each metric carries the founder's exact words, and a validator
   checks them against the email with numbers matched exactly, so "Rs 3.6 lakh" cannot be
   stored as 36 lakh. Updates that give only a percentage ("revenue grew 3.2%") are resolved
   with the `previous_months` tool, never guessed.
3. **Store.** One row per company, month and metric in PostgreSQL. A corrected update for the
   same month revises the value and logs the change.
4. **Flag.** Deterministic rules in `data/flag_rules.yaml`: runway under 6 months (cash /
   3-month average burn), revenue down 20% in a month, revenue flat for 3 months, burn growing
   faster than revenue for 3 months, no update for 45 days. Each flag states the numbers behind it.
5. **Match.** Asks are matched to `data/mentors.yaml` by expertise, sector and wording, within
   each mentor's monthly capacity. A programme manager approves or declines each suggestion;
   approving produces a drafted intro email. Nothing is sent automatically.

Rules decide what counts as a problem; the model only reads. That keeps every flag
explainable and repeatable.

## Measuring it

`app/evals/run_eval.py` reports, against labelled updates:

- extraction accuracy per metric (within 1%), plus values stored that the update never stated
- flag precision and recall per company against an expected-flags file

The fixtures in `data/fixtures/updates` are 33 invented updates from six fictional startups,
each built to show one pattern (steady growth, runway crunch, flat revenue, sudden drop,
silence, burn outpacing revenue). The `_SYNTHETIC` label files describe them. They prove the
pipeline works end to end; they say nothing about accuracy on real founder emails, which
need their own labels.

## Run it

```bash
cp .env.example .env
docker compose up --build          # Postgres, Redis, API, Celery worker + beat, dashboard
open http://localhost:3000         # press "Read new updates"
```

Without Docker: `cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload`,
then `cd web && npm install && npm run dev`.

## Tests

```bash
cd backend && python -m pytest -q
```

A replay model answers each fixture update with its label, so the real agent loop, validators
and tool calls run offline. Tests cover: the full portfolio run flagging exactly the seeded
problems, a tenfold misread sent back by the validator, a model outage on one update while the
rest continue, a corrected update revising a metric, intro approval and double-approval, and
each flag rule on its own.

## Layout

```
backend/app/
  agent.py        extraction agent, previous_months tool, quote validator
  flags.py        attention rules over the time series
  matching.py     ask-to-mentor matching with capacity
  pulse.py        ingest, revise, flag, suggest intros, decide
  sources.py      Gmail label or folder input
  worker.py       hourly Celery beat job
  main.py         FastAPI
  evals/          extraction and flag evaluation
web/              Next.js: portfolio table, company page with charts, intro approvals
data/             flag rules, fictional mentors and companies, fixtures, labels
```

## Limits

- Plain-text email only; PDF or deck updates are not read yet.
- Metrics are monthly. Weekly updates would need a period field.
- Matching is lexical; with a large mentor network, embeddings would match better.
