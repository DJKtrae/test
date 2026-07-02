#!/usr/bin/env bash
set -euo pipefail

ROOT="$(builtin cd "$(dirname "${BASH_SOURCE[0]}")/../.." >/dev/null 2>&1 && pwd -P)"
exec "${ROOT}/scripts/start-web-oneclick.sh" "$@"

