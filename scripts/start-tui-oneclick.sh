#!/usr/bin/env bash
set -euo pipefail

ROOT="$(builtin cd "$(dirname "${BASH_SOURCE[0]}")/.." >/dev/null 2>&1 && pwd -P)"
CONDA="/home/djk/miniconda3/bin/conda"
ENV_NAME="deerflow-agent"
ENV_PREFIX="/home/djk/miniconda3/envs/${ENV_NAME}"

export PATH="${ENV_PREFIX}/bin:/home/djk/.local/bin:${PATH}"
export UV_PYTHON="${ENV_PREFIX}/bin/python"
export PYTHONPATH="${ROOT}/backend:${ROOT}/backend/packages/harness:${PYTHONPATH:-}"
export DEER_FLOW_PROJECT_ROOT="${ROOT}"
export DEER_FLOW_HOME="${DEER_FLOW_HOME:-${ROOT}/backend/.deer-flow}"

cd "${ROOT}/backend"

if [ ! -x "${CONDA}" ]; then
    echo "ERROR: conda not found at ${CONDA}" >&2
    exit 1
fi

if ! "${CONDA}" run -n "${ENV_NAME}" python --version >/dev/null 2>&1; then
    echo "ERROR: conda env '${ENV_NAME}' is not available." >&2
    exit 1
fi

if uv run python -c 'import importlib.util, sys; sys.exit(0 if importlib.util.find_spec("deerflow.tui") else 1)' >/dev/null 2>&1; then
    exec uv run python -m deerflow.tui "$@"
fi

cat >&2 <<EOF
ERROR: TUI entrypoint 'deerflow.tui' is not available in the current worktree.

The tracked TUI files are currently deleted, for example:
  backend/packages/harness/deerflow/tui/__main__.py
  backend/packages/harness/deerflow/tui/app.py
  backend/docs/TUI.md

I did not restore those files automatically because this repository already has
user changes. Restore the TUI files first, then run:
  ${ROOT}/scripts/start-tui-oneclick.sh
EOF
exit 1
