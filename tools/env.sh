#!/usr/bin/env bash
# Source this at the start of every shell session in this repo.
#   source tools/env.sh
# Keeps every dependency under ./tools — nothing is installed globally.

TOOLS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export MEDIA_ROOT="$TOOLS_ROOT"
export PATH="$TOOLS_ROOT/tools/bin:$TOOLS_ROOT/tools/node/node_modules/.bin:$TOOLS_ROOT/tools/venv/bin:$PATH"
export VIRTUAL_ENV="$TOOLS_ROOT/tools/venv"
export npm_config_prefix="$TOOLS_ROOT/tools/node"
export npm_config_cache="$TOOLS_ROOT/tools/cache/npm"
export PIP_CACHE_DIR="$TOOLS_ROOT/tools/cache/pip"
export U2NET_HOME="$TOOLS_ROOT/tools/models/u2net"   # rembg / BiRefNet weights

if [ -f "$TOOLS_ROOT/tools/venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source "$TOOLS_ROOT/tools/venv/bin/activate"
fi
