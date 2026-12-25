#!/usr/bin/env bash
set -euo pipefail

# MyGent Guided Runtime Bootstrapper (Option B — Phase 8.1 Closure)
# Installs standalone uv, managed Python 3.12.16, backend/.venv, isolated MLX/mflux tools,
# and audio-env under ~/Library/Application Support/MyGent/ WITHOUT Homebrew or developer Python.
#
# Usage:
#   bootstrap_mygent.sh --check
#   bootstrap_mygent.sh --install
#   bootstrap_mygent.sh --repair
#   bootstrap_mygent.sh --uninstall (preserves ~/.cache/huggingface/hub!)

APP_SUPPORT="${MYGENT_HOME:-$HOME/Library/Application Support/MyGent}"
BIN_DIR="$APP_SUPPORT/bin"
BACKEND_DEST="$APP_SUPPORT/backend"
AUDIO_DEST="$APP_SUPPORT/audio-env"
MODE="${1:---check}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUNDLED_BACKEND="${SCRIPT_DIR}/backend"
if [[ ! -d "$BUNDLED_BACKEND" && -d "${SCRIPT_DIR}/../backend" ]]; then
  BUNDLED_BACKEND="${SCRIPT_DIR}/../backend"
fi
BUNDLED_AUDIO="${SCRIPT_DIR}/audio-env"
if [[ ! -d "$BUNDLED_AUDIO" && -d "${SCRIPT_DIR}/../audio-env" ]]; then
  BUNDLED_AUDIO="${SCRIPT_DIR}/../audio-env"
fi

UV_VERSION="0.14.0"
PYTHON_VERSION="3.12.16"
MFLUX_VERSION="0.25.0"
MLX_LM_VERSION="0.32.2"
MLX_VLM_VERSION="0.8.6"

export MYGENT_HOME="$APP_SUPPORT"
export UV_CACHE_DIR="$APP_SUPPORT/cache/uv"
export UV_PYTHON_INSTALL_DIR="$APP_SUPPORT/python"
export UV_TOOL_DIR="$APP_SUPPORT/tools"
export UV_TOOL_BIN_DIR="$BIN_DIR"
export UV_PYTHON_BIN_DIR="$BIN_DIR"
export UV_NO_CONFIG=1
export PATH="$BIN_DIR:/usr/bin:/bin:/usr/sbin:/sbin"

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
  echo "UV_MANAGED=$( [[ -x "$BIN_DIR/uv" ]] && echo YES || echo NO )"
  echo "PYTHON_MANAGED=$( [[ -x "$BIN_DIR/python3.12" ]] && echo YES || echo NO )"
  echo "BACKEND_PRESENT=$( [[ -f "$BACKEND_DEST/pyproject.toml" ]] && echo YES || echo NO )"
  echo "VENV_PRESENT=$( [[ -x "$BACKEND_DEST/.venv/bin/python" ]] && echo YES || echo NO )"
  echo "MFLUX_PRESENT=$( [[ -x "$BIN_DIR/mflux-generate-z-image-turbo" ]] && echo YES || echo NO )"
  echo "MLX_LM_PRESENT=$( [[ -x "$BIN_DIR/mlx_lm.generate" ]] && echo YES || echo NO )"
  echo "MLX_VLM_PRESENT=$( [[ -x "$BIN_DIR/mlx_vlm.generate" ]] && echo YES || echo NO )"
  echo "AUDIO_ENV_PRESENT=$( [[ -x "$AUDIO_DEST/.venv/bin/python" ]] && echo YES || echo NO )"
  echo "FFMPEG_MANAGED=$( [[ -x "$BIN_DIR/ffmpeg" && -x "$BIN_DIR/ffprobe" ]] && echo YES || echo NO )"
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

install_uv() {
  mkdir -p "$BIN_DIR" "$APP_SUPPORT/build" "$UV_CACHE_DIR" "$UV_PYTHON_INSTALL_DIR" "$UV_TOOL_DIR"
  if [[ -x "$BIN_DIR/uv" ]]; then
    echo "UV_BIN=$BIN_DIR/uv (already installed)"
    return 0
  fi
  local tarball="uv-aarch64-apple-darwin.tar.gz"
  local url="https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/${tarball}"
  (
    cd "$APP_SUPPORT/build"
    curl -fsSL -o "$tarball" "$url"
    curl -fsSL -o "${tarball}.sha256" "${url}.sha256"
    shasum -a 256 -c "${tarball}.sha256"
    tar -xzf "$tarball" --strip-components=1 -C "$BIN_DIR" "uv-aarch64-apple-darwin/uv" "uv-aarch64-apple-darwin/uvx"
    chmod +x "$BIN_DIR/uv" "$BIN_DIR/uvx"
    rm -f "$tarball" "${tarball}.sha256"
  )
  echo "UV_BIN=$BIN_DIR/uv"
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

sync_runtimes() {
  install_uv
  "$BIN_DIR/uv" python install "$PYTHON_VERSION"
  (cd "$BACKEND_DEST" && "$BIN_DIR/uv" sync --frozen --python "$PYTHON_VERSION")
  "$BIN_DIR/uv" tool install --python "$PYTHON_VERSION" "mflux==${MFLUX_VERSION}"
  "$BIN_DIR/uv" tool install --python "$PYTHON_VERSION" "mlx-lm==${MLX_LM_VERSION}"
  "$BIN_DIR/uv" tool install --python "$PYTHON_VERSION" "mlx-vlm==${MLX_VLM_VERSION}"
  if [[ -d "$BUNDLED_AUDIO" && -f "$BUNDLED_AUDIO/requirements.lock" ]]; then
    mkdir -p "$AUDIO_DEST"
    cp "$BUNDLED_AUDIO/requirements.lock" "$AUDIO_DEST/requirements.lock"
    cp "$BUNDLED_AUDIO/worker.py" "$AUDIO_DEST/worker.py"
    "$BIN_DIR/uv" venv "$AUDIO_DEST/.venv" --python "$PYTHON_VERSION"
    "$BIN_DIR/uv" pip install --python "$AUDIO_DEST/.venv/bin/python" -r "$AUDIO_DEST/requirements.lock"
  fi
  echo "RUNTIMES_READY=YES"
}

case "$MODE" in
  --check)
    check_env
    ;;
  --install)
    check_env
    sync_backend
    sync_runtimes
    ;;
  --repair)
    check_env
    sync_backend
    if [[ -x "$BIN_DIR/uv" ]]; then
      (cd "$BACKEND_DEST" && "$BIN_DIR/uv" sync --frozen --python "$PYTHON_VERSION")
    fi
    echo "REPAIR_OK=YES"
    ;;
  --uninstall)
    # Safe uninstall: removes managed runtimes/backend while PRESERVING ~/.cache/huggingface/hub
    rm -rf "$BACKEND_DEST" "$AUDIO_DEST" "$APP_SUPPORT/bin" "$APP_SUPPORT/tools" "$APP_SUPPORT/python" "$APP_SUPPORT/cache" "$APP_SUPPORT/ffmpeg-lgpl" "$APP_SUPPORT/build"
    echo "UNINSTALL_OK=YES (model caches under ~/.cache/huggingface/hub preserved)"
    ;;
  *)
    echo "Usage: $0 [--check|--install|--repair|--uninstall]"
    exit 1
    ;;
esac
