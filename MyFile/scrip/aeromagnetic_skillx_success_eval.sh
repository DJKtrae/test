#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT/backend"
PATH="/home/djk/.local/bin:$PATH" uv run python ../MyFile/scrip/skillx_multi_case_eval.py "$@"
