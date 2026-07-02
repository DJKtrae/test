#!/usr/bin/env bash
set -euo pipefail

ROOT="$(builtin cd "$(dirname "${BASH_SOURCE[0]}")/.." >/dev/null 2>&1 && pwd -P)"
CONDA="/home/djk/miniconda3/bin/conda"
ENV_NAME="deerflow-agent"
ENV_PREFIX="/home/djk/miniconda3/envs/${ENV_NAME}"

export PATH="${ENV_PREFIX}/bin:/home/djk/.local/bin:${PATH}"
export UV_PYTHON="${ENV_PREFIX}/bin/python"
export DEER_FLOW_PROJECT_ROOT="${ROOT}"
export DEER_FLOW_HOME="${DEER_FLOW_HOME:-${ROOT}/backend/.deer-flow}"
export DEERFLOW_DAEMON_ROOT="${ROOT}"

cd "${ROOT}"

if [ ! -x "${CONDA}" ]; then
    echo "ERROR: conda not found at ${CONDA}" >&2
    exit 1
fi

if ! "${CONDA}" run -n "${ENV_NAME}" python --version >/dev/null 2>&1; then
    echo "ERROR: conda env '${ENV_NAME}' is not available." >&2
    exit 1
fi

echo "==> Checking DeerFlow dependencies"
"${CONDA}" run -n "${ENV_NAME}" make check

echo "==> Stopping existing DeerFlow services"
"${CONDA}" run -n "${ENV_NAME}" ./scripts/serve.sh --stop

echo "==> Upgrading config and syncing dependencies"
./scripts/config-upgrade.sh
mkdir -p logs temp/client_body_temp temp/proxy_temp temp/fastcgi_temp temp/uwsgi_temp temp/scgi_temp "${DEER_FLOW_HOME}" backend/sandbox
(cd backend && UV_PYTHON="${UV_PYTHON}" uv sync --quiet --all-packages)
(cd frontend && pnpm install --silent)

echo "==> Starting Gateway on http://localhost:8001"
setsid nohup env \
    DEERFLOW_DAEMON_ROOT="${ROOT}" \
    DEER_FLOW_PROJECT_ROOT="${DEER_FLOW_PROJECT_ROOT}" \
    DEER_FLOW_HOME="${DEER_FLOW_HOME}" \
    PATH="${PATH}" \
    UV_PYTHON="${UV_PYTHON}" \
    sh -c 'cd "$1/backend" && PYTHONPATH=. uv run uvicorn app.gateway.app:app --host 0.0.0.0 --port 8001 > ../logs/gateway.log 2>&1' sh "${ROOT}" \
    >/dev/null 2>&1 &
./scripts/wait-for-port.sh 8001 60 Gateway

echo "==> Starting Frontend on http://localhost:3000"
setsid nohup env \
    DEERFLOW_DAEMON_ROOT="${ROOT}" \
    PATH="${PATH}" \
    sh -c 'cd "$1/frontend" && pnpm exec next dev --webpack -H 0.0.0.0 -p 3000 > ../logs/frontend.log 2>&1' sh "${ROOT}" \
    >/dev/null 2>&1 &
./scripts/wait-for-port.sh 3000 120 Frontend

echo "==> Starting Nginx on http://localhost:2026"
setsid nohup env \
    DEERFLOW_DAEMON_ROOT="${ROOT}" \
    sh -c 'nginx -g "daemon off;" -c "$1/docker/nginx/nginx.local.conf" -p "$1" > "$1/logs/nginx.log" 2>&1' sh "${ROOT}" \
    >/dev/null 2>&1 &
./scripts/wait-for-port.sh 2026 30 Nginx

echo
echo "DeerFlow is running:"
echo "  Web:      http://localhost:2026"
echo "  Gateway:  http://localhost:8001"
echo "  Frontend: http://localhost:3000"
echo
echo "Logs:"
echo "  ${ROOT}/logs/gateway.log"
echo "  ${ROOT}/logs/frontend.log"
echo "  ${ROOT}/logs/nginx.log"
echo
echo "Stop:"
echo "  ${CONDA} run -n ${ENV_NAME} make stop"
