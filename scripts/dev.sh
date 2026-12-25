#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
AGENT_MODE="${STUDIO_AGENT_MODE:-mlx}"
PORT="${STUDIO_PORT:-8765}"

if [[ -z "${STUDIO_SESSION_TOKEN:-}" ]]; then
  STUDIO_SESSION_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
fi

echo "================================================================"
echo "Local AI Creator Studio"
echo "API URL:       http://127.0.0.1:${PORT}"
echo "Agent Mode:    ${AGENT_MODE} (mlx = Qwen3-4B + Qwen2.5-VL-7B)"
echo "Session Token: ${STUDIO_SESSION_TOKEN}"
echo "Paste the Session Token into Settings -> Connect & Refresh."
echo "================================================================"

export STUDIO_SESSION_TOKEN
export STUDIO_AGENT_MODE="${AGENT_MODE}"
export STUDIO_PORT="${PORT}"

cd "${ROOT}/backend"
exec env PYTHONPATH=src uv run python -m studio.api.main
