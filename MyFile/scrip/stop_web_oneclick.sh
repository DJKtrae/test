#!/usr/bin/env bash
set -euo pipefail

ROOT="$(builtin cd "$(dirname "${BASH_SOURCE[0]}")/../.." >/dev/null 2>&1 && pwd -P)"
CONDA="/home/djk/miniconda3/bin/conda"
ENV_NAME="deerflow-agent"

if [ -x "${CONDA}" ] && "${CONDA}" run -n "${ENV_NAME}" python --version >/dev/null 2>&1; then
    exec "${CONDA}" run -n "${ENV_NAME}" "${ROOT}/scripts/serve.sh" --stop "$@"
fi

exec "${ROOT}/scripts/serve.sh" --stop "$@"

