#!/usr/bin/env bash
set -euo pipefail

# MyGent Guided Runtime Bootstrapper (Option B — Phase 8.1)
# Installs isolated runtimes under ~/Library/Application Support/MyGent/
# without modifying system Python or deleting existing Hugging Face model caches.
#
# Usage:
#   bootstrap_mygent.sh --check
#   bootstrap_mygent.sh --install   (requires network & user confirmation for runtime wheels)
#   bootstrap_mygent.sh --repair
#   bootstrap_mygent.sh --uninstall (preserves ~/.cache/huggingface/hub!)

APP_SUPPORT="${MYGENT_HOME:-$HOME/Library/Application Support/MyGent}"
BACKEND_DEST="$APP_SUPPORT/backend"
MODE="${1:---check}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUNDLED_BACKEND="${SCRIPT_DIR}/backend"
if [[ ! -d "$BUNDLED_BACKEND" && -d "${SCRIPT_DIR}/../backend" ]]; then
  BUNDLED_BACKEND="${SCRIPT_DIR}/../backend"
fi

check_env() {
  ARCH="$(uname -m)"
  RAM_BYTES="$(sysctl -n hw.memsize 2>/dev/null || echo 0)"
  RAM_GB=$(( RAM_BYTES / 1024 / 1024 / 1024 ))
  FREE_KB="$(df -k "$HOME" | tail -n 1 | awk '{print $4}')"
  FREE_GIB=$(( FREE_KB / 1024 / 1024 ))
  echo "ARCH=$ARCH"
  echo "RAM_GB=$RAM_GB"
  echo "FREE_GIB=$FREE_GIB"
  echo "APP_SUPPORT=$APP_SUPPORT"
  echo "BACKEND_PRESENT=$( [[ -f "$BACKEND_DEST/pyproject.toml" ]] && echo YES || echo NO )"
  echo "VENV_PRESENT=$( [[ -x "$BACKEND_DEST/.venv/bin/python" ]] && echo YES || echo NO )"
  if [[ "$ARCH" != "arm64" ]]; then
    echo "ERROR=UNSUPPORTED_ARCH (Apple Silicon arm64 required)"
    exit 2
  fi
  if [[ "$RAM_GB" -lt 16 ]]; then
    echo "WARNING=LOW_RAM (${RAM_GB} GB; 24 GB unified memory recommended)"
  fi
  if [[ "$FREE_GIB" -lt 30 ]]; then
    echo "WARNING=LOW_DISK (${FREE_GIB} GiB free; >= 30 GiB reserve recommended)"
  fi
  echo "CHECK_OK=YES"
}

sync_backend() {
  if [[ ! -d "$BUNDLED_BACKEND" ]]; then
    echo "ERROR=BUNDLED_BACKEND_MISSING"
    exit 3
  fi
  mkdir -p "$BACKEND_DEST"
  rm -rf "$BACKEND_DEST/src"
  cp -R "$BUNDLED_BACKEND/src" "$BACKEND_DEST/src"
  cp "$BUNDLED_BACKEND/pyproject.toml" "$BACKEND_DEST/pyproject.toml"
  cp "$BUNDLED_BACKEND/uv.lock" "$BACKEND_DEST/uv.lock"
  echo "BACKEND_SYNCED=$BACKEND_DEST"
}

find_uv() {
  for cand in "$APP_SUPPORT/bin/uv" "/opt/homebrew/bin/uv" "/usr/local/bin/uv" "$HOME/.local/bin/uv"; do
    if [[ -x "$cand" ]]; then
      echo "$cand"
      return 0
    fi
  done
  return 1
}

case "$MODE" in
  --check)
    check_env
    ;;
  --install)
    check_env
    sync_backend
    if UV_BIN="$(find_uv)"; then
      echo "UV_BIN=$UV_BIN"
      echo "INSTALL_READY=YES (run: cd \"$BACKEND_DEST\" && \"$UV_BIN\" sync --frozen)"
    else
      echo "ERROR=UV_MISSING (install standalone uv into $APP_SUPPORT/bin/uv before syncing)"
      exit 4
    fi
    ;;
  --repair)
    check_env
    sync_backend
    echo "REPAIR_OK=YES"
    ;;
  --uninstall)
    # Safe uninstall: removes managed runtime/backend while PRESERVING ~/.cache/huggingface/hub
    rm -rf "$BACKEND_DEST" "$APP_SUPPORT/bin"
    echo "UNINSTALL_OK=YES (model caches under ~/.cache/huggingface/hub preserved)"
    ;;
  *)
    echo "Usage: $0 [--check|--install|--repair|--uninstall]"
    exit 1
    ;;
esac
