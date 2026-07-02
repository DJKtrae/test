#!/usr/bin/env bash
set -euo pipefail

ROOT="$(builtin cd "$(dirname "${BASH_SOURCE[0]}")/../.." >/dev/null 2>&1 && pwd -P)"
cd "${ROOT}/backend"

PATH="/home/djk/.local/bin:${PATH}" exec uv run python ../MyFile/scrip/skillx_manual_update_oneclick.py "$@"
