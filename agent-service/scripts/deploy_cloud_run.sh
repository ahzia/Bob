#!/usr/bin/env bash
# Deploy BOB agent service to Cloud Run (requires gcloud + Docker).
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:-}"
REGION="${GCP_REGION:-us-central1}"
SERVICE="${CLOUD_RUN_SERVICE:-bob-agent}"
IMAGE="gcr.io/${PROJECT_ID}/${SERVICE}"

if [[ -z "$PROJECT_ID" ]]; then
  echo "Set GCP_PROJECT_ID (e.g. export GCP_PROJECT_ID=my-project)"
  exit 1
fi

if [[ ! -f .env ]]; then
  echo "Create agent-service/.env from .env.example first"
  exit 1
fi

# shellcheck disable=SC1091
source .env

if [[ -z "${MONGODB_URI:-}" ]]; then
  echo "MONGODB_URI must be set in .env"
  exit 1
fi

echo "Building image ${IMAGE}…"
gcloud builds submit --tag "$IMAGE" --project "$PROJECT_ID" .

echo "Deploying to Cloud Run…"
gcloud run deploy "$SERVICE" \
  --image "$IMAGE" \
  --platform managed \
  --region "$REGION" \
  --project "$PROJECT_ID" \
  --allow-unauthenticated \
  --port 8080 \
  --set-env-vars "MONGODB_URI=${MONGODB_URI},GEMINI_FLASH_MODEL=${GEMINI_FLASH_MODEL:-gemini-2.5-flash},GEMINI_PRO_MODEL=${GEMINI_PRO_MODEL:-gemini-2.5-pro},USE_MCP=${USE_MCP:-true},USE_DEMO_FALLBACK=${USE_DEMO_FALLBACK:-false},CORS_ORIGINS=${CORS_ORIGINS:-*}" \
  ${GOOGLE_API_KEY:+--set-env-vars "GOOGLE_API_KEY=${GOOGLE_API_KEY}"} \
  ${GOOGLE_CLOUD_PROJECT:+--set-env-vars "GOOGLE_CLOUD_PROJECT=${GOOGLE_CLOUD_PROJECT},GOOGLE_CLOUD_LOCATION=${GOOGLE_CLOUD_LOCATION:-us-central1}"}

echo "Done. Service URL:"
gcloud run services describe "$SERVICE" --region "$REGION" --project "$PROJECT_ID" --format='value(status.url)'
