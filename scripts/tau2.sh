#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TAU2_DATA_DIR="$ROOT/vendor/tau2-bench/data"
export LITELLM_LOCAL_MODEL_COST_MAP=True
cd "$ROOT/vendor/tau2-bench"
exec .venv/bin/tau2 "$@"
