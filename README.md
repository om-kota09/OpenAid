# OpenAid

[![CI](https://github.com/om-kota09/OpenAid/actions/workflows/ci.yml/badge.svg)](https://github.com/om-kota09/OpenAid/actions/workflows/ci.yml)

**Live site:** https://openaid-meec5w4bua-uc.a.run.app

OpenAid is a directory and question-answering app for immigrants and newcomers in the Chicago area (Cook, DuPage, Kane and Will counties). Someone can search for help with a specific need, such as legal aid, health care, jobs, English classes, housing, food, public benefits or safety, and see whether a provider actually serves their area, which languages its staff speak, what it costs, and where each fact came from.

The interface is in English, Spanish, French and Arabic (right-to-left). The live site serves a hand-curated dataset of 101 real services from 55 organizations (`data/real/`), where each record cites the provider pages it was written from, with verbatim excerpts. Run locally, it uses a synthetic demo dataset by default. Signing in is optional: members can save their plan with an emailed link, and staff use the same sign-in for the editor.

![Search results near ZIP 60608, with topic chips, filters and a result card showing coverage and how help is given](docs/screenshots/search-results.png)

| A listing and where its facts come from | Ask: answers quoted from listings, with sources |
|---|---|
| ![Listing page](docs/screenshots/listing.png) | ![Ask page](docs/screenshots/ask.png) |

In Arabic the layout runs right to left, and "محامي" (lawyer) finds English listings through the vocabulary table:

![Arabic search results](docs/screenshots/arabic-results.png)

Screenshots are from a local run with the real dataset; `apps/web/scripts/screenshots.mjs` retakes them.

## How it works

**Search.** Listings live in PostgreSQL and are searched with its full-text search, using English and Spanish stemming plus a language-neutral pass. Hard filters come first (category, service area, provider language, in-person/remote, cost), then results are ranked by text relevance with bonuses for county-specific coverage, a language match and a listing checked in the last 180 days. Every card explains why it was shown, using the same fields that ranked it.

A few things make search work for the people it's meant for:

- **Unknown is not "no".** If a listing doesn't say what it costs or who it serves, it is labelled unknown instead of shown as free or as covering everyone. Unknowns are hidden unless the person asks to include them.
- **Offices don't imply coverage.** An office in Kane County that only serves Cook County residents is not a Kane result. Distance (from a ZIP code or a town's Census point, computed in SQL) can reorder results but never adds one.
- **Cross-language vocabulary.** A small hand-written table maps French, Arabic and Spanish words ("avocat", "محامي", "abogado") to the English terms listings use, so non-English searches find English records.
- **Forgiving input.** Typos are corrected against words that actually appear in published listings (and the correction is shown). Everyday sentences fall back to partial matches, labelled as such, instead of an empty page. ZIP codes resolve to counties through a table built from the Census ZCTA-county relationship file.

**Measured results.** `scripts/run_benchmarks.py` runs 138 hand-labelled queries against the current code and writes [data/eval/RESULTS.md](data/eval/RESULTS.md). On the latest run:

- Ask found an average of 0.898 of each question's relevant services in its top 5 over the 77 answerable questions, and 0.921 over the 42 held-out ones. These figures come from the demo fixture of 24 fictional services, answered by the local quoting provider, not from the real dataset.
- Directory search over the real data had Recall@10 of 0.81 (dev) and 0.82 (held-out).
- With the live model the public site uses (`openai/gpt-oss-120b` on Groq) and the search-word fallback described below, Ask reached the right outcome (answer, ask which need, or decline) on all 108 Ask questions in the last full run (2026-12-13), declined all 31 that the listings can't answer, and every one of its 133 citations checked out. That run predates the short written answer Ask now opens with (D-060), which was checked on 18 targeted questions instead (18 right, no outcome changed): a full run takes about 118 model calls, and the provider now allows 100 a day. Per-query output is in `data/eval/results/`.

The query sets were written for this project and haven't been reviewed by anyone outside it. What didn't work, such as a multilingual embedding model that couldn't tell unanswerable questions from real ones, is in [docs/DECISIONS.md](docs/DECISIONS.md).

**Ask.** `/ask` answers a plain-language question from published listings only. Retrieval is lexical over per-section chunks of each listing, tagged with the listing's version so an edited or withdrawn listing is never quoted. The answer provider sits behind a strict validator: every cited source must come from the retrieved set, every quote must appear verbatim in its passage, and links or markup are rejected. If validation fails twice, the matched services are shown instead of an answer, and if the LLM service is busy or over its daily limits (calls and tokens, enforced in PostgreSQL), the answer is built from quotes of the closest listings instead. Questions like "do I qualify?" get services and a note that OpenAid can't decide eligibility. Two answer providers plug into that validator: a deterministic one that quotes the best passages (the local default, used in tests and benchmarks), and an OpenAI-compatible client that sends only the question and the retrieved passages to an LLM (Groq, JSON mode, temperature 0), which the public site uses. When no listing shares a word with the question ("the government wants to send me back"), the LLM is asked only for a few directory search words, the search runs once more, and the answer says it searched with related words. The LLM provider counts against daily call and token caps reserved atomically in PostgreSQL, and the Ask page tells people when their question goes to an outside service.

**Plans.** Visitors can build a checklist from a listing's own requirements without an account (stored in the browser tab only). Members sign in with an emailed link and get a saved plan with private notes, export and deletion. Each saved item remembers the listing version and warns when the listing changed.

**Editing and data.** Staff sign in to an editor with optimistic locking (a stale save gets a 409 and the current version), revision history and an audit trail. Imports are idempotent and never overwrite a human-reviewed record. `scripts/check_sources.py` re-checks every stored excerpt and phone number against the live provider pages; a GitHub Actions job runs it every Monday and fails when a provider page has changed.

**Also in the repo, off by default:** a document explainer that pulls dates and requests out of an uploaded letter inside a resource-limited sandbox (with Tesseract OCR for images), and an SMS/WhatsApp webhook through Twilio that answers "food pantry 60505" with three listings.

**Privacy choices.** Search words are sent by POST and never appear in URLs or logs. Rate limits use a salted hash of the client address. Nothing asks about immigration status.

## Stack

- API: Python, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, PyJWT (JWKS validation; Supabase Auth as the default identity provider)
- Deployment: one Docker container on Google Cloud Run (`deploy/cloudrun/`), PostgreSQL on Supabase, secrets in Secret Manager
- Web: Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS 4
- Contracts: the OpenAPI document in `packages/api-client` generates the TypeScript types, and CI fails if either drifts
- Tests: pytest against a real PostgreSQL, Vitest, Playwright with axe accessibility checks, run in GitHub Actions

```
apps/api              FastAPI service, migrations, tests
apps/web              Next.js app and Playwright journeys
packages/api-client   OpenAPI document and generated TypeScript types
data/                 demo fixture, real dataset and its source registry, evaluation sets
docs/                 design decisions, operations, verification notes
scripts/              setup, run, check, data tools
```

## Running it

Needs Python 3.11 to 3.13, Node 22 and PostgreSQL 16.

```bash
createdb openaid && createdb openaid_test
scripts/setup.sh      # virtualenv, npm ci, migrations, demo data
scripts/start.sh      # production build at http://localhost:3000, API docs at http://localhost:8000/docs
scripts/dev.sh        # same, with live reload
```

To browse the real dataset instead of the demo one, see "Data import" in [docs/OPERATIONS.md](docs/OPERATIONS.md). On Windows, run the scripts from Git Bash.

## Tests

```bash
scripts/check.sh                    # ruff, mypy, pytest, contract check, eslint, prettier, tsc, Vitest, next build
(cd apps/web && npx playwright test)  # browser journeys and accessibility checks
python scripts/run_benchmarks.py <url of an empty database>   # evaluation sets, writes data/eval/RESULTS.md
```

## Status and limits

The Spanish, French and Arabic text is an unreviewed draft. The real dataset has not been reviewed by a person, and providers' terms of use haven't been checked, so it isn't ready to point real people at yet. Known gaps are listed in [docs/VERIFICATION.md](docs/VERIFICATION.md).

Security reports: see [SECURITY.md](SECURITY.md). Released under the [MIT License](LICENSE).
