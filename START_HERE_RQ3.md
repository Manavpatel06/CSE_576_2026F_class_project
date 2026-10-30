# Start here: RQ3 precision diagnostic

Current summary: [README.md](README.md).

## Verified state

- Four actual rebuilt input MD5s and the saved model revision match Manav.
- Original full-forward smoke 66438744 passed; full run 66440685 timed out.
- Cached BF16 pilot **67032161 was rejected**: no-trace probability difference
  0.0175529 exceeds 1e-4. The other three checks passed. No point checkpoint or
  completed five-condition result was published. Final scheduler status pending.
- 39 offline tests pass. Default BF16 scoring and the tolerance are unchanged.
- An opt-in FP32/math-attention diagnostic is prepared, not yet submitted.

## Next step

Push the new commit from Windows. In the clean Sol clone:

```bash
cd ~/cse576/rq3-project
git pull --ff-only
sbatch -A class_cse57669240fall2026 scripts/rq3_fp32_pilot.sbatch
```

This requests an A100 and checks for 80GB memory before loading.
It uses the same model/revision, FP32 arithmetic, math SDPA and a new output
directory. Expect higher memory use and possibly slower execution.
It compares four prompts under the same 1e-4 gate before scoring five
conditions on one snapshot. It does not submit a full run.

Inspect `rq3-fp32-JOBID.log`, final scheduler state and
`artifacts/rq3-fp32-pilot-JOBID/cache-parity.json`.
A completed passing diagnostic ends with `RQ3_FP32_PILOT_PASSED`.
Do not change the tolerance or run full controls while this is unresolved.

## Existing data

- Prepared inputs: `artifacts/rq3-prepared-66431579/`.
- Failed cached pilot: `artifacts/rq3-cached-pilot-67032161/`.
- Timed-out full run: `artifacts/rq3-controls-66440685/`.
- Original passed smoke: `artifacts/rq3-smoke-66438744/`.

Checkpoint/resume infrastructure remains implemented, but the BF16 cached
backend has not passed GPU distribution equivalence. Historical numeric
parity, completed full comparisons, summaries and TokenSkip remain pending.
See [diagnostic details](reports/rq3-precision-diagnostic.md).
