# Verification log

Evidence of checks actually run. "Local" means the build container, not a production-like environment.

## 2026-09-29 (first slice, commit on branch `main`, local only)

Environment: Linux container, 4 vCPU, 15 GB RAM, PostgreSQL 16.13, Python 3.11.15, Node 22.22.2, Chromium from Playwright 1.56.1.

| Check | Command | Result |
|---|---|---|
| API lint/format | `ruff check .` / `ruff format --check .` | pass |
| API types | `mypy openaid_api` | pass (10 files) |
| API integration tests (real PostgreSQL) | `pytest -q` | 26 passed |
| Migration drift | `alembic check` | no drift |
| Import idempotency | import demo.json twice | 24 created, then 24 unchanged |
| OpenAPI to TypeScript contract | `npm run contracts` + `git diff --exit-code` | no diff |
| Web lint / format / types | `npm run lint`, `format:check`, `typecheck` | pass |
| Web unit tests | `npm test` (Vitest) | 4 passed |
| Production build | `npm run build` | pass |
| Browser journeys + axe (wcag2a/aa, 21aa; serious and critical) | `npx playwright test` at 1440px and 375px against the real API and database | 18 passed |
| Server values in client bundle | grep `.next/static` for API origin and `OPENAID_` | none found |

Acceptance scenarios covered: A02, A03, A04, A05 (unit and browser), A18 (config guard unit tests), A19 partial (import cannot mint human review; DB constraint), A01 locally (scripts, not yet run in a clean CI).

### Browser review (screenshots inspected)

Home, results (Aurora ambiguous-county notice, Kane County legal + Spanish), empty results with relaxations, Spanish detail and a detail with unknown fields, at 320, 375, 768 and 1440px. No horizontal scrolling detected at any width.
Fixed during review: county names starting lowercase in Spanish lists; undersized checkbox; filter checkboxes lagging behind clicks (now update immediately, URL follows); English provider content in Spanish pages now marked `lang="en"`.
Not yet done: 200% text zoom check, manual screen reader pass, Arabic RTL (no Arabic UI yet).

### Not run / blocked

- CI on GitHub: run 1 on commit 3544851 (2026-09-29) passed api, web and e2e jobs: https://github.com/om-kota09/OpenAid/actions/runs/36520088240
- Real source retrieval: provider and government sites are blocked by this container's egress policy.
- Performance profiling (5,000 synthetic records): not started.
- Live integrations: none exist yet; nothing billable was called.

### Contrast

Measured values are in docs/DESIGN.md.

## 2026-09-29 (second slice: CSV import, rate limits, identity boundary, editor API)

| Check | Result |
|---|---|
| `pytest -q` (real PostgreSQL) | 48 passed |
| `ruff`, `mypy`, `alembic check` (3 migrations) | clean |
| Web lint, format, typecheck, Vitest (4), contracts regenerated with no drift | clean |
| Playwright journeys + axe, run 5 times in a row | 18/18 passed each run |

Acceptance covered in this slice: A08 (missing, valid, expired, forged signature, tampered payload, wrong audience, wrong issuer, missing expiry, HS256, role claims ignored, insufficient role) through the real validation code with a locally generated ES256 key; A09 (stale `expected_version` gets 409 and the first edit is kept); A10 directory part (archived service leaves search and detail; saved-plan warning is future work); A19 (review events from editors are human; imports cannot mint them; imports do not overwrite editor changes).

Flakiness found and fixed: the axe check occasionally ran while Next.js was still streaming the page `<title>` after a client navigation (`document-title` violation). The test now waits for a non-empty title and no `aria-busy` region before scanning. This was a test timing issue, not a missing title: the title is present once the navigation settles.

Not yet verified: live Supabase tokens (no project), true multi-process concurrency for A09 (the compare-and-set is a single conditional UPDATE, tested sequentially), editor UI (not built).

## 2026-09-29 (third slice: navigator and guest plan)

| Check | Result |
|---|---|
| Vitest | 7 passed (plan model: steps only from provider facts, no duplicates, reorder, remove) |
| Playwright journeys + axe at 1440px and 375px | 22 passed, three consecutive runs |
| Web lint, format, typecheck, build | clean |

New browser journeys: navigator to filtered results (focus moves to each question heading, review screen, no status questions); guest plan add, check off, survives reload, changed-listing and withdrawn-listing warnings, confirmed clear-session empties storage.
Accessibility issue found by axe and fixed: the navigator review list put a button directly inside `<dl>` groups (`definition-list`, `dlitem`).
Screens inspected: navigator (es, 1440px) and plan (es, 375px). Changed after review: completed steps no longer use strikethrough, which made long provider text hard to read; the checkbox carries the state.
A10 partial: plan warnings verified with a simulated version change and an archived listing.

## 2026-09-29 (search performance, synthetic perf dataset)

Dataset: 5,000 deterministic synthetic services (`data/perf/generate_perf.py`, seed 20260929, 4,758 published) in a separate `openaid_perf` database, never the public dataset. Import of 5,000 rows: 35 s.
Setup: same container as above (4 vCPU shared by PostgreSQL, API and load generator), uvicorn with 2 workers, rate limits raised for the test, `scripts/perf_search.py` mixing 9 query shapes (filters, ambiguous city, text search, pagination). Localhost numbers; not a production estimate.

| Condition | Requests | Errors | p50 | p95 | p99 |
|---|---|---|---|---|---|
| Cold start, concurrency 1 | 100 | 0 | 36.0 ms | 50.7 ms | 227.5 ms |
| Warm, concurrency 1 | 600 | 0 | 34.1 ms | 46.2 ms | 88.4 ms |
| Warm, concurrency 10 | 600 | 0 | 164.1 ms | 277.6 ms | 318.3 ms (64 req/s) |

In-process timing (count + page, warm): 13 to 22 ms per search depending on filters. `EXPLAIN ANALYZE` of text + coverage search: 7.5 ms; sequential scan on `services` (planner's choice at 38% selectivity on 5,000 rows), index-only scan on `ix_service_areas_code`, top-N heapsort for the page. Related rows load with `selectinload` (3 extra queries per page, no N+1).
Observations: at concurrency 10 latency is dominated by CPU contention on this 4-vCPU box. Candidates if real traffic needs it, in order: drop the separate count query for deep pages, add a partial index on published rows, cache the public count per filter set. No new infrastructure is justified by these numbers.

## 2026-09-29 (French and Arabic preview, RTL)

Playwright: 24 passed, two consecutive runs (adds an Arabic RTL test: `dir`/`lang`, preview notice, isolated provider text, locale list separators, axe, no horizontal scroll at 375 and 1440px).
Screens inspected: Arabic results (1440px) and Arabic detail (375px), French results. Fixed after review: English provider sentences in the RTL page showed their final period on the wrong side (now `dir="auto"`); street number jumped to the end of the address (now isolated with `<bdi>`); list separators were Latin commas in Arabic (now `Intl.ListFormat`); the call button lost the space between label and number because flex items trim whitespace (now `gap`).
Not verified: translation quality (no human review), screen reader pronunciation of mixed Arabic and English.

## 2026-09-29 (backup and restore rehearsal, synthetic data)

`scripts/backup.sh openaid` then `scripts/restore.sh` into a new empty database: services 24/24, revisions 24/24, Alembic head 0003/0003. A second restore into the now-populated database was refused (exit 1) as designed. Dump size 52 KB. Test database dropped afterwards.

## 2026-09-29 (staging packaging, branch `staging-config`)

| Check | Command | Result |
|---|---|---|
| API image | `docker build -f apps/api/Dockerfile .` (local build trusted this sandbox's proxy CA through a throwaway Dockerfile copy; the committed Dockerfile is unchanged) | built |
| Web image | `docker build -f apps/web/Dockerfile --build-arg API_ORIGIN=http://api:8000 .` (same note) | built |
| Compose stack | `docker compose -f deploy/compose.staging.yaml --env-file deploy/staging.env up -d` with random throwaway secrets | db, api, web healthy; migrate exited 0 (24 demo records) |
| Staging smoke test | `scripts/staging_smoke.sh` | 15 checks pass: 401 without or with wrong credentials (pages and `/api`), readiness through the proxy, 7 pages incl. `/es` and `/ar`, demo mode and banner, search and a detail page, spoofed `X-Forwarded-For` still rate limited |
| Rate-limit bypass (found and fixed here) | spoofed `X-Forwarded-For` through `/api`, before the middleware change | every spoofed request got 200 past the limit; after the fix they hit 429 |
| Web unit tests | `npm test` | 14 passed |
| Browser journeys + axe | `npx playwright test` | 24 passed |

Not verified: a hosted preview (no hosting account).

## 2026-09-29 (assistant API slice, branch `assistant-api`)

| Check | Command | Result |
|---|---|---|
| API lint / format / types | `ruff check .`, `ruff format --check .`, `mypy openaid_api` | pass |
| API tests (real PostgreSQL) | `pytest -q` | 83 passed (35 new in `test_assistant.py`) |
| Migration 0004 | `alembic upgrade head`, `downgrade 0003`, `upgrade head`, `alembic check` | clean, no drift |
| Contracts | OpenAPI export + `npm run contracts` | regenerated |

Acceptance coverage (deterministic local and scripted test providers only; no live model):
- A11: fabricated source IDs, quotes missing from the cited source, links, markup and foreign resources are rejected; one repair attempt then `answer_not_verified`; no evidence gives `insufficient_evidence`.
- A12: injected instructions in a published record or in the question produce no links, no foreign sources and no change to the draft record; a provider that obeys the injection is rejected.
- A13: timeout, provider 429, missing provider and exhausted budget give `temporarily_unavailable` with the retrieved services.
- A21: 20 parallel reservations against a cap of 5 calls give exactly 5; token caps and settlement enforced; the repair attempt counts against the budget.

### Assistant evaluation `assistant_v1` (40 queries, not human reviewed)

Deterministic `extractive-local` provider on the synthetic demo fixture, this container (4 vCPU). Denominators are in `apps/api/openaid_api/assistant/evaluate.py`. Full per-query output: `data/eval/results/assistant_v1_extractive.json`.

| Split | Recall@5 (n) | Outcome accuracy | Abstention accuracy (n) | Citation validity (citations) | Withdrawn leaks | Latency p50 / p95 |
|---|---|---|---|---|---|---|
| dev | 0.929 (16) | 1.00 | 1.00 (4) | 1.00 (40) | 0 | 19 / 33 ms |
| held-out | 0.917 (16) | 0.85 | 0.50 (4) | 1.00 (39) | 0 | 18 / 27 ms |

- The held-out split was also measured once before the last retrieval change (counting a named category toward relevance, found from dev misses): Recall@5 0.792, outcome accuracy 0.80, abstention 0.50. The change was not tuned on held-out queries.
- Known failures: French and Arabic questions against English provider text (q20 0.2, q31 0.0; needs multilingual embeddings); Spanish questions miss English-only records (q03, q23); "tax preparation help" and "housing assistance" are answered with unrelated services instead of abstaining (q36, q37). The held-out abstention result of 0.50 is below what a public release needs.
- Claim support beyond verbatim quote presence was not measured. Tokens used: 0 (no model). These are fixture results, not live-provider results.

## 2026-09-29 (Ask page, branch `assistant-web`)

| Check | Command | Result |
|---|---|---|
| Web lint / types / unit | `npm run lint`, `npx tsc --noEmit`, `npx vitest run` | pass, 14 unit tests |
| Web build | `npm run build` | pass |
| Browser journeys (real API + PostgreSQL, demo fixture) | `npx playwright test` | 34 passed (10 new in `e2e/ask.spec.ts`, desktop 1440 and mobile 375) |

Covered in the browser: a Spanish question gets quoted answers with service links and next steps and the question does not appear in the URL (A11 path); a ZIP code asks for a county and picking one answers; an off-topic question shows the no-answer state; a vague question offers category links; Arabic renders right to left. axe finds no serious or critical WCAG 2.1 AA issues on these states.

## 2026-09-29 (fresh assistant held-out set, branch `assistant-abstain`)

`python -m openaid_api.cli eval-assistant data/eval/assistant_v2_heldout.json` (extractive-local, demo fixture). Full output: `data/eval/results/assistant_v2_heldout_extractive.json`.

| Split | Recall@5 (n) | Outcome accuracy | Abstention accuracy (n) | Citation validity (citations) | Withdrawn leaks |
|---|---|---|---|---|---|
| heldout2 | 0.803 (11) | 0.90 | 0.889 (9) | 1.00 (24) | 0 |

Misses: h02 "my boss did not pay my wages" (no answer; listing says "unpaid wages"), h03 and h04 partial recall, h15 "divorce lawyer" answered with immigration services. A rejected IDF-weighted rule is recorded in DECISIONS.md D-024. API tests: 84 passed; ruff, format and mypy clean. Agent-authored queries, not human reviewed.

## 2026-09-29 (document explainer backend, branch `documents-backend`)

| Check | Command | Result |
|---|---|---|
| API lint / format / types | `ruff check .`, `ruff format --check .`, `mypy openaid_api` | pass |
| API tests (real PostgreSQL) | `pytest -q` | 113 passed (29 new in `test_documents.py`) |
| Migration 0005 | `alembic upgrade head`, `downgrade 0004`, `upgrade head`, `alembic check` | clean, no drift |
| Contracts | OpenAPI export + `npm run contracts`, `tsc --noEmit` | regenerated, types pass |

- A14: spoofed types (PNG as PDF, PDF as PNG), HTML and SVG as text, zip and executable signatures, unsupported declared types, non-UTF-8 text, oversize body, oversize image dimensions and empty files are rejected before storage; malformed, encrypted and over-page-limit PDFs fail in the sandbox with their own codes; another user gets 404 for view, delete and list; stored files are 0600 in a 0700 directory with random names; the sandbox limits stop file writes.
- A15: deleting while a worker holds the job revokes access at once, removes the file and content, and the worker's later result is dropped; delete is idempotent; cancel during explanation prevents output.
- A16: a job whose lease expired is claimed by a second worker with a new token; the first worker's late result is dropped, so one result is saved; errors retry with backoff and fail after 3 attempts; the sweep expires jobs, removes old orphaned files and leaves fresh ones.
- Not verified: network isolation of the parser (needs a worker container), behaviour on a real host, OCR, any model interpretation. The feature is off by default and refused in production mode.

## 2026-09-29 (multilingual search, branch `multilingual-search`)

| Check | Command | Result |
|---|---|---|
| API lint / format / types | `ruff check .`, `ruff format --check .`, `mypy openaid_api` | pass |
| API tests (real PostgreSQL) | `pytest -q` | 147 passed (32 new in `test_lexicon.py` and `test_assistant.py`) |
| Browser journeys | `npx playwright test` (1440 and 375 px) | 38 passed (1 new: French and Arabic directory search, axe clean) |
| Web lint / types | `npm run lint`, `tsc --noEmit` | pass |

Directory, before → after (demo fixture): avocat 0 → 6, محامي 0 → 6, médecin 0 → 5, طبيب 0 → 5, cours d'anglais 0 → 3, emploi 0 → 5, divorce lawyer 0 → 0.

Assistant (`eval-assistant`, extractive-local; full output in `data/eval/results/`):

| Set | Recall@5 before → after | Outcome accuracy before → after | Abstention before → after |
|---|---|---|---|
| v1 dev | 0.929 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| v1 held-out | 0.917 → 1.00 | 0.85 → 0.90 | 0.50 → 0.50 |
| v2 held-out | 0.803 → 0.803 | 0.90 → 0.90 | 0.889 → 0.889 |
| v3 multilingual (new, regression only) | 0.303 → 1.00 | 0.50 → 1.00 | 1.00 → 1.00 |

The v3 set and the vocabulary were written together, and the French and Arabic wording has not been reviewed by a fluent speaker (DECISIONS D-026).

## 2026-09-29 (place names in every language, branch `place-names`)

| Check | Command | Result |
|---|---|---|
| API lint / format / types | `ruff check .`, `ruff format --check .`, `mypy openaid_api` | pass |
| API tests (real PostgreSQL) | `pytest -q` | 175 passed (28 new in `test_geo.py` and `test_assistant.py`) |
| Browser journeys | `npx playwright test` (1440 and 375 px) | 42 passed (2 new: Spanish and Arabic county names in the area box; Arabic Ask suggestion with a county) |
| Web lint / format / types | `npm run lint`, `prettier --check`, `tsc --noEmit` | pass |
| Assistant eval (all three sets) | `eval-assistant` | per-query outcomes and recall identical to the recorded results |

Area box, before → after: "Condado de Kane", "Comté de Kane", "مقاطعة كين", "شيكاغو", "St Charles", "kane co", "Cook County, Illinois" all went from `unknown_area` to the right counties; "Springfield", "Kane Street" and ZIP codes still ask for a county.

## 2026-09-29 (spelling correction, branch `spelling`)

| Check | Command | Result |
|---|---|---|
| API lint / format / types | `ruff check .`, `ruff format --check .`, `mypy openaid_api` | pass |
| API tests (real PostgreSQL) | `pytest -q` | 187 passed (12 new in `test_spelling.py` and `test_lexicon.py`) |
| Browser journeys | `npx playwright test` (1440 and 375 px) | 44 passed (1 new: misspelled search with the notice, axe clean) |
| Web lint / format / types / unit | `npm run lint`, `prettier --check`, `tsc --noEmit`, `vitest run` | pass |
| Contracts | OpenAPI export + `npm run contracts` | regenerated (`corrected_query`) |
| Assistant eval (all three sets) | `eval-assistant` | per-query outcomes and recall identical to the recorded results |

Before → after: imigration 0 → 4, abogao 0 → 6, englsh classes 0 → 3, asilum 0 → 1, trabaho 0 → 5, avocta 0 → 6, helth insurance 0 → 3. Unchanged at 0: divorce lawyer, xyzzy plumbing. Changed from 6 to 0: محامي طلاق.

## 2026-09-30 (dense retrieval experiment, branch `dense-retrieval`)

Local Windows machine, demo fixture, `extractive-local` provider. Results in `data/eval/results/assistant_v4_*_lexical.json`.

| Set | Recall@5 (n) | Outcome accuracy | Abstention (n) |
|---|---|---|---|
| v4 paraphrase dev (new, tuning) | 0.438 (8) | 0.50 | 0.50 (4) |
| v4 paraphrase held-out (new) | 0.644 (15) | 0.818 | 1.00 (7) |
| v1 dev / held-out, v2 held-out, v3 multilingual | unchanged from the 2026-09-29 entries | | |

The multilingual MiniLM embedding experiment (D-032) was run offline on the dev set only and not adopted, so no after numbers exist and the held-out set is still clean.

