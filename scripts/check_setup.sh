#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export TAU2_DATA_DIR="$ROOT/vendor/tau2-bench/data"
export LITELLM_LOCAL_MODEL_COST_MAP=True
export PYTHON_DOTENV_DISABLED=1
"$ROOT/vendor/tau2-bench/.venv/bin/python" "$ROOT/scripts/verify_setup.py"
