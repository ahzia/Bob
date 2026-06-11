#!/usr/bin/env bash
# Deploy BOB agent-service to Cloud Run (frontend on Vercel points NEXT_PUBLIC_API_URL here).
#
# Prerequisites:
#   gcloud auth login
#   gcloud config set project YOUR_PROJECT_ID
#   export GCP_PROJECT_ID=YOUR_PROJECT_ID
#
# Usage (from agent-service/):
#   ./scripts/deploy_cloud_run.sh
#
# After deploy, set Vercel env:
#   NEXT_PUBLIC_API_URL=https://<cloud-run-url>
#   And update CORS_ORIGINS below (or in .env) to your Vercel URL.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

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
set -a
source .env
set +a

if [[ -z "${MONGODB_URI:-}" ]]; then
  echo "MONGODB_URI must be set in .env"
  exit 1
fi

if [[ -z "${GOOGLE_API_KEY:-}" && -z "${GOOGLE_CLOUD_PROJECT:-}" ]]; then
  echo "Set GOOGLE_API_KEY or GOOGLE_CLOUD_PROJECT in .env for Gemini/ADK"
  exit 1
fi

# Comma-separated env vars for Cloud Run (no spaces around =)
join_env() {
  local IFS=,
  echo "$*"
}

ENV_PARTS=(
  "MONGODB_URI=${MONGODB_URI}"
  "GEMINI_FLASH_MODEL=${GEMINI_FLASH_MODEL:-gemini-2.5-flash}"
  "GEMINI_PRO_MODEL=${GEMINI_PRO_MODEL:-gemini-2.5-pro}"
  "USE_MCP=${USE_MCP:-false}"
  "USE_ADK=${USE_ADK:-true}"
  "USE_DEMO_FALLBACK=${USE_DEMO_FALLBACK:-false}"
  "ROUTING_LIVE_ENABLED=${ROUTING_LIVE_ENABLED:-true}"
  "CORS_ORIGINS=${CORS_ORIGINS:-*}"
  "SLACK_ENABLED=${SLACK_ENABLED:-false}"
)

[[ -n "${GOOGLE_API_KEY:-}" ]] && ENV_PARTS+=("GOOGLE_API_KEY=${GOOGLE_API_KEY}")
[[ -n "${GOOGLE_CLOUD_PROJECT:-}" ]] && ENV_PARTS+=("GOOGLE_CLOUD_PROJECT=${GOOGLE_CLOUD_PROJECT}")
[[ -n "${GOOGLE_CLOUD_LOCATION:-}" ]] && ENV_PARTS+=("GOOGLE_CLOUD_LOCATION=${GOOGLE_CLOUD_LOCATION}")
[[ -n "${SLACK_BOT_TOKEN:-}" ]] && ENV_PARTS+=("SLACK_BOT_TOKEN=${SLACK_BOT_TOKEN}")
[[ -n "${SLACK_SIGNING_SECRET:-}" ]] && ENV_PARTS+=("SLACK_SIGNING_SECRET=${SLACK_SIGNING_SECRET}")
[[ -n "${SLACK_TEAM_ID:-}" ]] && ENV_PARTS+=("SLACK_TEAM_ID=${SLACK_TEAM_ID}")

ENV_CSV=$(join_env "${ENV_PARTS[@]}")

echo "==> Building image ${IMAGE}"
gcloud builds submit --tag "$IMAGE" --project "$PROJECT_ID" .

echo "==> Deploying ${SERVICE} to Cloud Run (${REGION})"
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
  --max-instances 3 \
  --set-env-vars "$ENV_CSV"

SERVICE_URL=$(gcloud run services describe "$SERVICE" --region "$REGION" --project "$PROJECT_ID" --format='value(status.url)')

echo ""
echo "Deployed: ${SERVICE_URL}"
echo ""
echo "Next steps:"
echo "  1. Vercel: NEXT_PUBLIC_API_URL=${SERVICE_URL}"
echo "  2. Redeploy with CORS_ORIGINS=https://your-app.vercel.app in .env"
echo "  3. Slack Event URL: ${SERVICE_URL}/api/channels/slack/events"
echo "  4. Health check: ${SERVICE_URL}/health?refresh_mcp=true"
echo ""
echo "MongoDB track: set USE_MCP=true in .env if scripts/check_mcp.py passes (Node included in image)."
echo "Verify: curl ${SERVICE_URL}/api/mongodb/status?refresh_mcp=true"
