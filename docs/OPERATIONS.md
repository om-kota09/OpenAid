# Operations

## Local setup

Requirements: Python 3.11–3.13, Node 22+, PostgreSQL 16 with a role that can create databases.

```bash
createdb openaid && createdb openaid_test      # once
scripts/setup.sh                               # venv, npm ci, migrations, synthetic demo data (idempotent)
scripts/start.sh                               # API :8000, web :3000, production build: fast, for browsing and demos
scripts/dev.sh                                 # same ports with live reload, for editing code
scripts/check.sh                               # lint, format, types, unit + integration tests, contracts, build
(cd apps/web && npx playwright test)           # browser journeys + axe (API and web must be buildable)
```

Open http://localhost:3000. The API docs are at http://localhost:8000/docs.

`scripts/dev.sh` runs `next dev`, which compiles each page the first time it is visited (several seconds per page, longer on Windows) and serves every page several times slower than a production build. If the site feels slow, stop it and run `scripts/start.sh`; it builds once (about a minute) and then pages load in tens of milliseconds. `SKIP_BUILD=1 scripts/start.sh` restarts without rebuilding when the web code has not changed.

On Windows, run the scripts from Git Bash; they find the venv under `.venv/Scripts`. Set `PYTHON` if the default `python3` is newer than 3.13 (pinned wheels are not built for it yet), and `API_PORT=8001 scripts/dev.sh` (or `scripts/start.sh`) if port 8000 is taken. The document sandbox needs POSIX rlimits, so extraction refuses with `sandbox_unavailable` on Windows and those tests are skipped there.

Configuration: see `.env.example`. The API reads `OPENAID_*` variables (or `apps/api/.env`). The web app reads `API_ORIGIN` on the server only. On a public deployment the web app also needs `SITE_URL` (its https address): without it, `robots.txt` asks search engines not to index the site and the sitemap is empty. `deploy/cloudrun/deploy.sh` sets it in production mode.

## Modes

| Mode | Data | Guard |
|---|---|---|
| demo | `demo` dataset (synthetic) | refuses the `real` dataset; UI shows a demo banner |
| development | any local dataset | not for public exposure |
| production | `real` only | refuses demo/perf data, non-https or wildcard CORS, localhost DB (startup error) |

## Data import

```bash
cd apps/api
python -m openaid_api.cli import path/to/file.json --dry-run --errors-csv errors.csv
python -m openaid_api.cli import path/to/file.json
```

CSV files use the columns in `data/templates/services.csv` (list cells separated by `|`, empty cells mean unknown) and need `--dataset`:

```bash
python -m openaid_api.cli import services.csv --dataset real --dry-run --errors-csv errors.csv
```

The file declares its `dataset` (`real`, `demo`, `perf`). Rows are keyed by `external_id`; re-importing is safe. Human-reviewed records are never overwritten. Exit code 1 if any row is invalid.

Real data lives in `data/real/` with its source registry (`data/real/SOURCES.md`, D-029). To browse it locally, import it and run the API in development mode:

```bash
python -m openaid_api.cli import ../../data/real/chicagoland.json
OPENAID_MODE=development OPENAID_VISIBLE_DATASETS=real uvicorn openaid_api.main:app --port 8000
python ../../scripts/check_sources.py ../../data/real/chicagoland.json   # live excerpt check (every 90 days)
```

## Assistant

- `POST /v1/assistant/ask` answers from published records only, with citations. It uses the deterministic local provider (`OPENAID_ASSISTANT_PROVIDER=extractive`); `none` turns answers off while search keeps working. No model provider or paid API is configured.
- Chunks are rebuilt automatically on import and editor writes. After restoring a database or upgrading from a schema before migration 0004, run `python -m openaid_api.cli reindex`.
- Evaluation (the local quoting provider unless `OPENAID_ASSISTANT_PROVIDER=openai_compatible` is set, in which case it calls the live model and spends the same daily allowance as the public site, about 118 calls for all five sets): `python -m openaid_api.cli eval-assistant ../../data/eval/assistant_v1.json --out results.json` against a database with the demo fixture. Recorded results are in docs/VERIFICATION.md.
- Budget usage for billable providers is in `provider_usage` (per provider and UTC day).

## Documents (off by default)

- `OPENAID_DOCUMENTS_ENABLED=true` turns on `/v1/documents` for signed-in members (needs the identity provider). Production mode refuses to start with it on (D-025).
- Files go to `OPENAID_DOCUMENTS_STORAGE_DIR` (default `var/documents`, mode 0700, files 0600, random names). Nothing in it is served directly.
- Worker: `python -m openaid_api.cli document-worker` (loops; `--once` drains and exits). Run several for throughput; leases make that safe. A killed worker's job is picked up again after 120 s.
- Sweep: `python -m openaid_api.cli document-sweep` every few minutes (cron or a scheduler). It expires jobs past their retention (at most 24 h), finishes interrupted deletions and removes stored files no job references (after a 10-minute grace).
- Parsing runs in a child process with CPU, memory, open-file and zero file-size limits and an empty environment. Network isolation needs a network-less worker container; it is not provided by the code.
- Images are read by Tesseract inside the same sandbox when `tesseract` is installed and `OPENAID_DOCUMENTS_OCR_LANGUAGES` is set (default `eng+spa`; `apt-get install tesseract-ocr tesseract-ocr-spa`). Pages read this way carry `ocr: true`. Without it, images end as `failed` with `ocr_unavailable`. The API image does not install Tesseract yet; add it to the worker image when documents are hosted (D-031).

## Text and WhatsApp (off by default, D-039)

People text what they need and where ("food pantry in Aurora", "abogado 60120") and get up to three listings back, each with its phone number and a link. The reply is TwiML in the webhook response, so OpenAid never sends a message on its own. Message text and phone numbers are not stored or logged; the sender is only a salted hash in the rate-limit table.

- Try it locally without Twilio: `python -m openaid_api.cli text "lawyer in Kane County"`.
- To turn it on (needs a Twilio account and number, which cost money):
  1. In Twilio, point the number's "A message comes in" webhook (HTTP POST) at `https://<api-host>/v1/texting/twilio`. For WhatsApp, use the same URL for the WhatsApp sender or sandbox.
  2. Set `OPENAID_TEXTING_ENABLED=true`, `OPENAID_TWILIO_AUTH_TOKEN=<auth token>` (a secret) and `OPENAID_TEXTING_WEBHOOK_URL` to exactly the URL from step 1. Requests without a valid `X-Twilio-Signature` for that URL get 403.
  3. Set `OPENAID_PUBLIC_SITE_URL=https://<site>` so replies link to listings. Without it, replies carry names and phone numbers only.
- `OPENAID_TEXTING_RATE_PER_HOUR` (default 20) limits replies per sender. Past it, the webhook answers with an empty response, so nothing is sent or billed.
- STOP, START and HELP opt-outs for SMS are handled by Twilio's Advanced Opt-Out. OpenAid also answers "help", "ayuda" and "aide" with instructions.

## Roles and staff sign-in

Editors and admins are granted on the server only, and every change is written to `admin_audit_events`:

```bash
python -m openaid_api.cli grant-role <identity-provider-user-id> editor --operator "<your name>"
```

Staff sign in at `/en/sign-in` (linked in the footer when accounts are configured) and work in `/en/editor`: the record queue, a record page (edit, field-by-field history, mark reviewed, publish, move to draft, withdraw) and correction reports. Staff pages are English-only and not indexed.

**With Supabase:** create a project, add staff under Authentication → Users (email and password), then set `OPENAID_AUTH_JWKS_URL=https://<project>.supabase.co/auth/v1/.well-known/jwks.json`, `OPENAID_AUTH_ISSUER=https://<project>.supabase.co/auth/v1`, `OPENAID_AUTH_AUDIENCE=authenticated` and `OPENAID_AUTH_PUBLIC_KEY=<anon key>`. Grant roles with the user's UUID.

**Without a project (local development only):**

```bash
OPENAID_MODE=development OPENAID_DEV_AUTH_ENABLED=true OPENAID_DEV_AUTH_PASSWORD='<12+ chars>' uvicorn openaid_api.main:app
python -m openaid_api.cli grant-role dev:you@example.org editor --operator "<your name>"
```

Any email then signs in with that password; the subject is `dev:<email>`. The API refuses to start with this on outside development mode.

## Member accounts (D-037)

Members sign in from `/<locale>/account` with an emailed one-time link. In Supabase: allow new users to sign up (Authentication → Sign In / Providers), and add each site's `/<locale>/auth/callback` (or the site origin with a wildcard) under Authentication → URL Configuration → Redirect URLs. Locally with the stand-in, the link appears in the API console as `DEV SIGN-IN LINK`.

## Rate limits

Stored in PostgreSQL (`rate_limit_buckets`), shared by all API instances. Configure with `OPENAID_SEARCH_RATE_PER_MINUTE`, `OPENAID_CORRECTION_RATE_PER_HOUR`, `OPENAID_TEXTING_RATE_PER_HOUR` and `OPENAID_TRUSTED_PROXY_HOPS` (see `.env.example`).

## Migrations

Alembic owns the schema (`apps/api/migrations`). `alembic upgrade head` to apply, `alembic check` to verify models and migrations agree. Never reset a shared or production database; use expand/migrate/contract for risky changes.

## Backup and restore

```bash
scripts/backup.sh openaid backups/openaid-$(date +%F).dump     # pg_dump custom format
createdb openaid_restored && scripts/restore.sh backups/openaid-YYYY-MM-DD.dump openaid_restored
```

`restore.sh` refuses a database that already contains OpenAid tables, so it cannot overwrite live data. Rehearsed on the local demo database (see docs/VERIFICATION.md). Nothing takes production backups on a schedule yet; take one by hand before a release that adds a migration.

## Health

- `GET /health/live`: process is up.
- `GET /health/ready`: database reachable (503 otherwise). Optional integrations will not affect readiness.

## Staging on Cloud Run (D-034)

One-time secrets (type the values yourself; they are read from stdin, never from the command line):

```powershell
$env:CLOUDSDK_CORE_PROJECT = "<your GCP project id>"
function New-OpenAidSecret($name, $prompt) {
  # Written without a trailing newline (piping Read-Host into gcloud would add one), then deleted.
  $file = Join-Path $env:TEMP "openaid-secret.txt"
  [IO.File]::WriteAllText($file, (Read-Host $prompt))
  gcloud secrets create $name --replication-policy=automatic --data-file=$file
  Remove-Item $file
}
# Supabase > Connect > Session pooler, password filled in, scheme postgresql+psycopg://
New-OpenAidSecret openaid-database-url "Database URL"
New-OpenAidSecret openaid-basic-auth "Staging login as user:password"
New-OpenAidSecret openaid-rate-limit-salt "Random string for hashing client addresses"
New-OpenAidSecret openaid-assistant-key "Groq API key"
```

Deploy the public site (from Git Bash): `MODE=production SERVICE=openaid CLOUDSDK_CORE_PROJECT=<project id> ASSISTANT_MODEL=<groq model id> SUPABASE_REF=<ref> SUPABASE_PUBLIC_KEY=<publishable key> bash deploy/cloudrun/deploy.sh`. Without `MODE` and `SERVICE` the script deploys the password-gated demo preview, `openaid-staging`. The Supabase values are optional (sign-in). Without `ASSISTANT_MODEL`, Ask uses the local quoting provider.

Each deploy runs the migrations and loads the dataset once, in a Cloud Run job named `<service>-setup` (`start.sh setup`), before the new revision takes traffic. Instances then start only the API and the web app, side by side; Cloud Run sends no traffic until `/api/health/ready` answers through the web app. Measured on four fresh instances on 2026-12-09, an instance was ready 8.4 to 10.4 seconds after it started: our script runs within half a second, Python loading the API takes 5 to 7 seconds, and the first database answer about 2 more. The first-generation and second-generation execution environments measured the same, so the service uses the first. A visit that has to wait for a new instance can take longer than this when Cloud Run also has to fetch the image onto a new machine (about 20 seconds in one case on 2026-12-08). The service scales to zero after about 15 minutes without visitors, so the first visit after a quiet spell pays this wait. To avoid that, a production deploy also creates a Cloud Scheduler job, `<service>-keepwarm`, that requests `/api/health/ready` every 10 minutes (set up 2026-12-09; a deploy with `KEEP_WARM=0` added to the production command above removes it; without `MODE=production SERVICE=openaid` the script targets `openaid-staging` instead). Each ping also touches the database. Cloud Run can still replace an instance now and then, so an occasional slow first visit remains possible. Re-run the job on its own with `gcloud run jobs execute <service>-setup --region us-central1 --wait`.

After a deploy, check it with `STAGING_URL=<url> EXPECT_MODE=production scripts/staging_smoke.sh` (add `STAGING_BASIC_AUTH=user:password` while the preview is gated). It checks health, pages in several languages, search, security headers, robots.txt and the rate limit.

## Live answers with Groq (D-033)

Set `OPENAID_ASSISTANT_PROVIDER=openai_compatible`, `OPENAID_ASSISTANT_MODEL=<model id>` and `OPENAID_ASSISTANT_API_KEY` (in `apps/api/.env` locally, or the Secret Manager secret above). The Ask page then tells people their question is sent to Groq.

The public site runs this since 2026-12-09 with `openai/gpt-oss-120b` (D-033 has the measurements). Deploy with `ASSISTANT_MODEL=openai/gpt-oss-120b` to keep it on; a deploy without `ASSISTANT_MODEL` switches Ask back to the extractive answers.

## Staging preview (synthetic data only)

```bash
cp deploy/staging.env.example deploy/staging.env     # fill in every value; the file is gitignored
docker compose -f deploy/compose.staging.yaml --env-file deploy/staging.env up -d --build
STAGING_URL=http://localhost:3000 STAGING_BASIC_AUTH=user:password scripts/staging_smoke.sh
```

- Runs in `demo` mode; the migrate job applies migrations and loads `data/fixtures/demo.json`. Never point staging at a production database or load real documents or member data.
- Every page and the `/api` proxy require the `STAGING_BASIC_AUTH` credentials. Share them only with reviewers.
- Set `WEB_TRUSTED_PROXY_HOPS` to the number of proxies or load balancers in front of the web container (0 when browsers connect directly). The API always trusts one hop, the web container.
- On a hosting platform, set the same variables in its secret manager instead of a file.
- Update: pull, then run the same `up -d --build`; migrations run first and the web container waits for a healthy API. Roll back by checking out the previous commit and running `up -d --build` again. Migrations are forward-only, so take a backup first (`scripts/backup.sh`) if a release adds one.
- Stop: `docker compose -f deploy/compose.staging.yaml --env-file deploy/staging.env down` (add `-v` to delete the staging database).

CI job `containers` builds this stack and runs the smoke test on every push.

## Not yet in place

Scheduled backups of the production database (run `scripts/backup.sh` against it by hand before a release that adds a migration), a scheduled document sweep and a network-less document worker container, and the document web UI. Documents stay off on Cloud Run (D-025).
