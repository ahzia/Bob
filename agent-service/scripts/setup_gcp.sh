#!/usr/bin/env bash
# One-time GCP setup before first Cloud Run deploy.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -x "$ROOT/.venv/bin/python3" ]]; then
  PYTHON="$ROOT/.venv/bin/python3"
else
  PYTHON="python3"
fi

if ! command -v gcloud >/dev/null 2>&1; then
  echo "Install Google Cloud SDK: https://cloud.google.com/sdk/docs/install"
  exit 1
fi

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

if [[ -z "$PROJECT_ID" ]]; then
  echo "Set GCP_PROJECT_ID in .env or: export GCP_PROJECT_ID=your-project-id"
  exit 1
fi

REGION="$(read_env GCP_REGION)"
REGION="${REGION:-us-central1}"

echo "==> Using project: $PROJECT_ID (region: $REGION)"
gcloud config set project "$PROJECT_ID"

echo "==> Enabling APIs (Cloud Run, Cloud Build, Artifact Registry)..."
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  --project "$PROJECT_ID"

echo "==> Creating Artifact Registry repo 'bob' (ok if already exists)..."
gcloud artifacts repositories create bob \
  --repository-format=docker \
  --location="$REGION" \
  --project="$PROJECT_ID" 2>/dev/null || echo "(repo 'bob' already exists)"

gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet

echo ""
echo "GCP setup complete. Next:"
echo "  cd agent-service && ./scripts/deploy_cloud_run.sh"
