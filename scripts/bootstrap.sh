#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BENCH="$ROOT/vendor/tau2-bench"
PIN=4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699

if [[ -x "$ROOT/.tools/bin/uv" ]]; then
  UV="$ROOT/.tools/bin/uv"
elif command -v uv >/dev/null 2>&1; then
  UV="$(command -v uv)"
else
  python3 -m venv "$ROOT/.tools/uv-runtime"
  "$ROOT/.tools/uv-runtime/bin/python" -m pip install --no-cache-dir uv==0.12.23
  UV="$ROOT/.tools/uv-runtime/bin/uv"
fi

if [[ ! -d "$BENCH/.git" ]]; then
  mkdir -p "$ROOT/vendor"
  git -c core.fsmonitor=false clone --depth 1 --filter=blob:none --sparse https://github.com/sierra-research/tau2-bench.git "$BENCH"
fi
if [[ -n "$(git -c core.fsmonitor=false -C "$BENCH" status --porcelain)" ]]; then
  echo "The benchmark has local changes. Preserve them before reinstalling." >&2
  exit 1
fi
if [[ "$(git -c core.fsmonitor=false -C "$BENCH" rev-parse HEAD)" != "$PIN" ]]; then
  git -c core.fsmonitor=false -C "$BENCH" fetch --depth 1 origin "$PIN"
  git -c core.fsmonitor=false -C "$BENCH" checkout --detach "$PIN"
fi
git -c core.fsmonitor=false -C "$BENCH" sparse-checkout set src docs tests scripts examples/agents \
  data/tau2/domains/airline data/tau2/domains/retail \
  data/tau2/domains/telecom data/tau2/domains/mock
"$UV" sync --project "$BENCH" --frozen --no-cache --python 3.12
"$UV" pip install --python "$BENCH/.venv/bin/python" --no-cache \
  --require-hashes -r "$ROOT/requirements-compat.txt"
if [[ ! -e "$BENCH/.env" ]]; then
  (umask 077; printf 'OPENAI_API_KEY=\nANTHROPIC_API_KEY=\nLITELLM_LOCAL_MODEL_COST_MAP=True\n' > "$BENCH/.env")
fi
bash "$ROOT/scripts/check_setup.sh"
