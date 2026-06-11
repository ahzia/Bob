#!/usr/bin/env bash
# Deploy BOB agent-service to Google Cloud Run.
#
# Prerequisites: gcloud installed + logged in. Run ./scripts/setup_gcp.sh once.
#
# Usage (from agent-service/):
#   ./scripts/deploy_cloud_run.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -x "$ROOT/.venv/bin/python3" ]]; then
  PYTHON="$ROOT/.venv/bin/python3"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="python3"
else
  echo "ERROR: python3 not found"
  exit 1
fi

if ! command -v gcloud >/dev/null 2>&1; then
  echo "ERROR: gcloud not found. Install: https://cloud.google.com/sdk/docs/install"
  exit 1
fi

if [[ ! -f .env ]]; then
  echo "Create agent-service/.env from .env.example first"
  exit 1
fi

# Do NOT `source .env` — MongoDB URIs contain & which bash treats as background jobs.
read_env() {
  "$PYTHON" -c "
from dotenv import dotenv_values
from pathlib import Path
e = dotenv_values(Path('.env'))
print(e.get('$1', '') or '')
"
}

PROJECT_ID="$(read_env GCP_PROJECT_ID)"
if [[ -z "$PROJECT_ID" ]]; then
  PROJECT_ID="$(read_env GOOGLE_CLOUD_PROJECT)"
  PROJECT_ID="${PROJECT_ID#projects/}"
fi

REGION="$(read_env GCP_REGION)"
REGION="${REGION:-us-central1}"
SERVICE="${CLOUD_RUN_SERVICE:-bob-agent}"
REPO="bob"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/${SERVICE}"

if [[ -z "$PROJECT_ID" ]]; then
  echo "Set GCP_PROJECT_ID in .env (your GCP project ID, e.g. bob-agent-499013)"
  exit 1
fi

MONGODB_URI="$(read_env MONGODB_URI)"
GOOGLE_API_KEY="$(read_env GOOGLE_API_KEY)"
GOOGLE_CLOUD_PROJECT_VAL="$(read_env GOOGLE_CLOUD_PROJECT)"

if [[ -z "$MONGODB_URI" ]]; then
  echo "MONGODB_URI must be set in .env"
  exit 1
fi

if [[ -z "$GOOGLE_API_KEY" && -z "$GOOGLE_CLOUD_PROJECT_VAL" ]]; then
  echo "Set GOOGLE_API_KEY or GOOGLE_CLOUD_PROJECT in .env"
  exit 1
fi

echo "==> Project: $PROJECT_ID | Region: $REGION | Service: $SERVICE"

echo "==> Generating Cloud Run env file from .env"
"$PYTHON" scripts/generate_cloudrun_env.py

echo "==> Building and pushing image (Cloud Build)..."
gcloud builds submit \
  --tag "$IMAGE" \
  --project "$PROJECT_ID" \
  --timeout=1200 \
  .

echo "==> Deploying to Cloud Run..."
gcloud run deploy "$SERVICE" \
  --image "$IMAGE" \
  --platform managed \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --allow-unauthenticated \
  --port 8080 \
  --memory 1Gi \
  --cpu 1 \
  --timeout 300 \
  --min-instances 0 \
  --max-instances 5 \
  --env-vars-file .env.cloudrun.yaml

SERVICE_URL=$(gcloud run services describe "$SERVICE" \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --format='value(status.url)')

RESULT_FILE="$ROOT/DEPLOY_RESULT.txt"
cat > "$RESULT_FILE" <<EOF
BOB backend deployed
==================
URL: ${SERVICE_URL}
Health: ${SERVICE_URL}/health
MongoDB status: ${SERVICE_URL}/api/mongodb/status?refresh_mcp=true
Slack events: ${SERVICE_URL}/api/channels/slack/events

Frontend (Vercel):
  NEXT_PUBLIC_API_URL=${SERVICE_URL}

After Vercel deploy, add your Vercel URL to CORS_ORIGINS in .env and re-run this script.
EOF

echo ""
cat "$RESULT_FILE"
echo ""
echo "Saved to $RESULT_FILE"
