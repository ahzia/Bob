#!/usr/bin/env bash
# Expose local agent-service (port 8080) for Slack webhooks.
#
# Run with bash (NOT python3):
#   ./scripts/start_tunnel.sh
#   ./scripts/start_tunnel.sh cloudflared
#   bash scripts/start_tunnel.sh ngrok

set -euo pipefail
PORT="${PORT:-8080}"
TOOL="${1:-auto}"

echo "Checking agent-service on :${PORT}..."
if ! curl -sf "http://localhost:${PORT}/health" >/dev/null; then
  echo "Start the server first:"
  echo "  cd agent-service && source .venv/bin/activate && uvicorn app.main:app --reload --port ${PORT}"
  exit 1
fi

start_cloudflared() {
  echo "Starting cloudflared (no account needed)..."
  echo "Slack Events URL will be: https://<subdomain>.trycloudflare.com/api/channels/slack/events"
  exec cloudflared tunnel --url "http://localhost:${PORT}"
}

start_ngrok() {
  if ! command -v ngrok >/dev/null; then
    echo "Install ngrok: brew install ngrok/ngrok/ngrok"
    exit 1
  fi
  if ! ngrok config check >/dev/null 2>&1; then
    echo "ngrok needs a free authtoken:"
    echo "  1. https://dashboard.ngrok.com/signup"
    echo "  2. ngrok config add-authtoken YOUR_TOKEN"
    exit 1
  fi
  echo "Starting ngrok..."
  exec ngrok http "${PORT}"
}

case "$TOOL" in
  ngrok) start_ngrok ;;
  cloudflared) start_cloudflared ;;
  auto)
    if command -v ngrok >/dev/null && ngrok config check >/dev/null 2>&1; then
      start_ngrok
    elif command -v cloudflared >/dev/null; then
      start_cloudflared
    else
      echo "Install cloudflared: brew install cloudflared"
      echo "Or ngrok: brew install ngrok/ngrok/ngrok && ngrok config add-authtoken TOKEN"
      exit 1
    fi
    ;;
  *) echo "Usage: $0 [ngrok|cloudflared|auto]"; exit 1 ;;
esac
