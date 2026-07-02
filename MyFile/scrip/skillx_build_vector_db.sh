#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
cd "${REPO_ROOT}/backend"
PATH="/home/djk/.local/bin:${PATH}" exec uv run python ../MyFile/scrip/skillx_build_vector_db.py "$@"
