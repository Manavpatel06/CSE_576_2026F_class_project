# Reproducing the completed CPU preparation

These are reusable equivalents of the inline Sol jobs recorded in
[rq3-sol-progress.json](rq3-sol-progress.json). Run from the RQ3 repository root
inside a CPU allocation. Generated inputs remain under ignored `artifacts/`.
The original inline sbatch wrappers are not separately tracked.

## Benchmark setup

Job 66431416 put `$HOME/envs/rq3-tests/bin` on PATH and ran
`bash scripts/bootstrap.sh`. It installs the revision pinned in
`benchmark.lock.json` and invokes `scripts/check_setup.sh`.

## Reference source and snapshots

The inspected Manav commit is
`d05908538a537c61e7c21e0d5fe820eb5facd55e`. After fetching the repository:

```bash
mkdir -p artifacts/rq2-reference
git archive d05908538a537c61e7c21e0d5fe820eb5facd55e \
  reports/rq2_tau scripts/rq2_tau | tar -x -C artifacts/rq2-reference
export TAU2_DATA_DIR="$PWD/vendor/tau2-bench/data"
export LITELLM_LOCAL_MODEL_COST_MAP=True
export PYTHON_DOTENV_DISABLED=1
out="$PWD/artifacts/rq2-rebuilt-NEW_RUN"
mkdir "$out"
vendor/tau2-bench/.venv/bin/python \
  artifacts/rq2-reference/scripts/rq2_tau/build_tau_snapshots.py "$out"
```

Job 66431499 wrote snapshots, tool schemas and policy: 43 tasks with gold
actions, 142 decision points. Its files are in
`artifacts/rq2-rebuilt-66431499/` on Sol.

## Chat construction

Job 66431528 used a standard-library-only copy of the chat-construction loop in
Manav's `make_tau_points.py`, without model imports or generation.
It required cached openers for every task, then built the customer opener,
prior assistant tool calls and real tool results, and, for mutating actions,
the source's details/confirmation exchange with a "yes" response.
Rows contain id, gold, messages, task_id, k and mutating.

Every saved trace ID and gold reference was checked against these points before
an exclusive/no-overwrite write of `tau_decision_points.jsonl`.
Observed: 142 points, all 81 saved traces matched, 37 successful traces.

Once the model environment is installed, the source script also performs the
same construction. First verify that every snapshot task ID exists in cached
`tau_openers.json`; otherwise it generates missing openers with a model.
Use a fresh output directory, then run inside the CPU allocation:

```bash
.venv-rq3/bin/python artifacts/rq2-reference/scripts/rq2_tau/make_tau_points.py \
  --snapshots "$out/tau_snapshots.jsonl" \
  --openers artifacts/rq2-reference/reports/rq2_tau/tau_openers.json \
  --out "$out/tau_decision_points.jsonl"
```

## Submitted preparation

Job 66431579 installs `rq3/requirements.txt` in `.venv-rq3`, resolves and records
an exact Qwen3-14B revision, runs `rq3.from_rq2` with rebuilt points/tools/policy
and saved traces/scorer, validates snapshots and records pip freeze.
Confirmed output: `artifacts/rq3-prepared-66431579/`. Job completed 0:0 with `RQ3_INPUTS_READY`: 37 snapshots from 23 tasks validated; zero inference calls.

ID/gold matching is not historical byte identity. GPU smoke job 66438744 subsequently passed for one snapshot and five conditions
on an A100 80GB; final scheduler accounting confirmed COMPLETED 0:0. Numeric
result rows have not been supplied. Full-control job 66440685 was submitted
without a dependency after Slurm rejected the old job dependency reference.
Full-control outcome, historical scorer parity and summary comparisons remain
pending. Manual work is paused.

## October 30: original-input provenance update

Manav published original inputs at `3e821dc2417cccf44c87958a9aaf69fb2ccb13c8`. All six
published checksums verify locally. Reconstructing from his original snapshots
and cached openers matches his parsed original points. Our actual Sol rebuilt
files still need checksum comparison. The exact source model revision is
`40c069824f4251a91eefaf281ebe4c544efd3e18`; our saved revision remains unchecked.
His reported Transformers version is 5.20.2, versus our 4.51.3. Numerical scorer
agreement is not established. This supersedes earlier notes about originals or
the historical revision being unavailable. Full-job 66440685 outcome remains
uninspected. See the current root README and original-input audit report.

## Latest verified status: October 30 Sol output

All four actual rebuilt input MD5s match Manav originals, and our saved model
revision matches 40c069824f4251a91eefaf281ebe4c544efd3e18. Job 66440685
TIMEOUT at its three-hour limit; no completed full-run report is confirmed.
A cached scorer and resumable per-snapshot runner are implemented; 36 offline
tests pass. A new GPU cache/full-forward equivalence pilot is pending.
Historical numerical parity remains unverified because Transformers versions
differ. This supersedes earlier pending-hash, unknown-revision and submitted-job
notes above. See the root README for current commands and evidence.

## Latest: cached pilot gate rejected (October 30)

Job 67032161 stopped at the unchanged probability gate: no-trace error
0.0175529 > 1e-4; the other three cases passed. All top tools agreed.
No complete pilot results or point checkpoints were accepted. Final scheduler
accounting has not been supplied. 39 offline tests now pass. An explicit
FP32/math-attention diagnostic is prepared, not submitted; it keeps the same
model revision and tolerance but is not historical BF16 parity. Full controls
remain blocked. This supersedes earlier pending-pilot statements. See the root
README and START_HERE_RQ3.md for current status.

## Latest verified outcome: FP32 pilot passed (October 30)

Job 67037146 COMPLETED 0:0 in 12m18s, with RQ3_FP32_PILOT_PASSED.
All four FP32/math parity checks pass (maximum probability error 1.67931e-6
below unchanged 1e-4 tolerance; top tools agree). One snapshot completed five
conditions in the checkpoint runner, producing a CSV and one graph. Two
allocation warnings did not prevent successful completion. This is current-stack
FP32/math validation on the tested prompts, not historical BF16 equivalence or
a full-population result. Next inspect saved timings and the 37 prompt sizes
before choosing a full-run setup. This supersedes earlier pending-FP32 notes.
See the root README and reports/rq3-fp32-pilot-evidence.json.
