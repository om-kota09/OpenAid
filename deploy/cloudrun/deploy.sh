#!/usr/bin/env bash
# Build OpenAid with Cloud Build and deploy the staging preview to Cloud Run (D-034).
#   gcloud config set project <project-id>
#   bash deploy/cloudrun/deploy.sh
# Secrets live in Secret Manager and are never passed on the command line; create them first
# (docs/OPERATIONS.md, "Staging on Cloud Run"): openaid-database-url, openaid-basic-auth,
# openaid-rate-limit-salt, and optionally openaid-assistant-key.
set -euo pipefail
cd "$(dirname "$0")/../.."
PROJECT=$(gcloud config get-value project 2>/dev/null)
REGION=${REGION:-us-central1}
SERVICE=${SERVICE:-openaid-staging}
REPO=${REPO:-openaid}
# demo: synthetic data behind the password gate (D-020). production: the public site, real data only.
MODE=${MODE:-demo}
# Sign-in (optional): the Supabase project ref and its publishable key. Without them, accounts
# are reported unavailable and the directory, plans and Ask still work.
SUPABASE_REF=${SUPABASE_REF:-}
SUPABASE_PUBLIC_KEY=${SUPABASE_PUBLIC_KEY:-}
ASSISTANT_MODEL=${ASSISTANT_MODEL:-}
[ -n "$PROJECT" ] || { echo "set a project: gcloud config set project <id>" >&2; exit 1; }
IMAGE="$REGION-docker.pkg.dev/$PROJECT/$REPO/openaid:$(git rev-parse --short HEAD)"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com
if ! gcloud artifacts repositories describe "$REPO" --location "$REGION" >/dev/null 2>&1; then
  gcloud artifacts repositories create "$REPO" --repository-format docker --location "$REGION"
fi
# Keep only the three newest images so storage stays inside the free allowance.
policy=$(mktemp)
printf '[{"name":"keep-3","action":{"type":"Keep"},"mostRecentVersions":{"keepCount":3}},{"name":"delete-rest","action":{"type":"Delete"},"condition":{"tagState":"any"}}]' > "$policy"
gcloud artifacts repositories set-cleanup-policies "$REPO" --location "$REGION" \
  --policy "$policy" --no-dry-run >/dev/null

# The runtime service account may read only the secrets this service uses.
SA="$(gcloud projects describe "$PROJECT" --format 'value(projectNumber)')-compute@developer.gserviceaccount.com"
secrets="OPENAID_DATABASE_URL=openaid-database-url:latest,OPENAID_RATE_LIMIT_SALT=openaid-rate-limit-salt:latest"
used="openaid-database-url openaid-rate-limit-salt"
# A preview sits behind the basic-auth gate; the public site (production) does not.
if [ "$MODE" != production ]; then
  secrets="$secrets,STAGING_BASIC_AUTH=openaid-basic-auth:latest"
  used="$used openaid-basic-auth"
fi
for s in $used; do
  gcloud secrets add-iam-policy-binding "$s" --member "serviceAccount:$SA" \
    --role roles/secretmanager.secretAccessor >/dev/null
done
assistant="OPENAID_ASSISTANT_PROVIDER=extractive"
if [ -n "$ASSISTANT_MODEL" ] && gcloud secrets describe openaid-assistant-key >/dev/null 2>&1; then
  gcloud secrets add-iam-policy-binding openaid-assistant-key --member "serviceAccount:$SA" \
    --role roles/secretmanager.secretAccessor >/dev/null
  secrets="$secrets,OPENAID_ASSISTANT_API_KEY=openaid-assistant-key:latest"
  assistant="OPENAID_ASSISTANT_PROVIDER=openai_compatible,OPENAID_ASSISTANT_MODEL=$ASSISTANT_MODEL,OPENAID_ASSISTANT_REASONING_EFFORT=${REASONING_EFFORT:-low}"
fi

auth=""
if [ -n "$SUPABASE_REF" ]; then
  base="https://$SUPABASE_REF.supabase.co/auth/v1"
  auth=",OPENAID_AUTH_JWKS_URL=$base/.well-known/jwks.json,OPENAID_AUTH_ISSUER=$base,OPENAID_AUTH_AUDIENCE=authenticated,OPENAID_AUTH_PUBLIC_KEY=$SUPABASE_PUBLIC_KEY"
fi

gcloud builds submit --config deploy/cloudrun/cloudbuild.yaml --substitutions "_IMAGE=$IMAGE" .

# One hop of proxies in front of each process: Google's front end before the web app, and the
# web app before the API (D-022).
# Production refuses to start without an explicit https CORS origin. On the very first deploy the
# service address is not known yet, so start from SITE_URL or the existing address and fix it below.
current=$(gcloud run services describe "$SERVICE" --region "$REGION" --format 'value(status.url)' 2>/dev/null || true)
origin="${SITE_URL:-${current:-https://pending.invalid}}"
env="OPENAID_MODE=$MODE,OPENAID_VISIBLE_DATASETS=$([ "$MODE" = demo ] && echo demo || echo real),OPENAID_TRUSTED_PROXY_HOPS=1,WEB_TRUSTED_PROXY_HOPS=1,OPENAID_CORS_ORIGINS=$origin$([ "$MODE" = production ] && echo ",SITE_URL=$origin"),$assistant$auth"

# Migrate and load the dataset once per deploy, as a job, before the new revision takes traffic.
# Instances then start only the API and the web app, which keeps a cold start short.
JOB="$SERVICE-setup"
verb=create
gcloud run jobs describe "$JOB" --region "$REGION" >/dev/null 2>&1 && verb=update
# Git Bash on Windows would otherwise rewrite /app/start.sh into a Windows path.
MSYS2_ARG_CONV_EXCL="--command=" gcloud run jobs "$verb" "$JOB" --image "$IMAGE" --region "$REGION" \
  --command=/app/start.sh --args setup --memory 1Gi --cpu 1 --max-retries 0 --task-timeout 600 \
  --set-secrets "$secrets" --set-env-vars "$env" >/dev/null
gcloud run jobs execute "$JOB" --region "$REGION" --wait

# No traffic until the API answers through the web app: both start at once (start.sh), and this
# check, not the first open port, decides when the instance is ready.
MSYS2_ARG_CONV_EXCL="--startup-probe=" gcloud run deploy "$SERVICE" --image "$IMAGE" --region "$REGION" \
  --allow-unauthenticated \
  --startup-probe=httpGet.path=/api/health/ready,httpGet.port=8080,initialDelaySeconds=4,periodSeconds=1,timeoutSeconds=1,failureThreshold=240 \
  --execution-environment gen1 --port 8080 --memory 1Gi --cpu 1 --cpu-boost --min-instances 0 --max-instances 2 --timeout 120 \
  --set-secrets "$secrets" --set-env-vars "$env"
# Send all traffic to this revision even if an earlier no-traffic or tagged deploy pinned it elsewhere.
gcloud run services update-traffic "$SERVICE" --region "$REGION" --to-latest >/dev/null
URL=$(gcloud run services describe "$SERVICE" --region "$REGION" --format 'value(status.url)')
# Only when the address was not known before the deploy (the first one): another revision means
# another cold start.
if [ "$URL" != "$origin" ]; then
  gcloud run services update "$SERVICE" --region "$REGION" --update-env-vars "OPENAID_CORS_ORIGINS=$URL$([ "$MODE" = production ] && echo ",SITE_URL=${SITE_URL:-$URL}")" >/dev/null
fi
# The public site: ask for the readiness check every 10 minutes, inside the roughly 15 idle minutes
# after which Cloud Run stops an instance, so visitors rarely wait for a cold start. Cloud Scheduler
# allows three free jobs per billing account. KEEP_WARM=0 removes the job.
if [ "$MODE" = production ]; then
  KJOB="$SERVICE-keepwarm"
  if [ "${KEEP_WARM:-1}" = 1 ]; then
    gcloud services enable cloudscheduler.googleapis.com
    kverb=create
    gcloud scheduler jobs describe "$KJOB" --location "$REGION" >/dev/null 2>&1 && kverb=update
    gcloud scheduler jobs "$kverb" http "$KJOB" --location "$REGION" --schedule "*/10 * * * *" \
      --time-zone UTC --http-method GET --uri "${SITE_URL:-$URL}/api/health/ready" \
      --attempt-deadline 60s --max-retry-attempts 0 >/dev/null
  else
    gcloud scheduler jobs delete "$KJOB" --location "$REGION" --quiet >/dev/null 2>&1 || true
  fi
fi
echo "$URL"
