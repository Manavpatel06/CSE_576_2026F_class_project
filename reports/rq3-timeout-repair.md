# RQ3 full-run timeout: evidence and repair

## What the supplied Sol output establishes

- Job 66440685 state: TIMEOUT. Its batch step was CANCELLED with 0:15.
  The scheduler error says the three-hour time limit was reached.
- The top-level exit field 0:0 does not make this a completed run.
- The model and CUDA loaded. No completion marker or final result/report was
  shown. Interrupted staging data may exist, but it has not been inspected.
- Separately, all four rebuilt file MD5s match Manav's originals, and the model
  revision matches 40c069824f4251a91eefaf281ebe4c544efd3e18.

## Code change

The original HF scorer executes a full prompt forward for every tool candidate.
The cached backend in rq3/cached_hf.py instead prefills the prompt once and
deep-copies its KV cache per candidate continuation, following the procedure
in Manav's inspected source. Candidate tokens and normalization stay unchanged.

The new rq3.checkpoint runner publishes complete per-snapshot files with fsync
and atomic rename. A global kernel-backed lock prevents concurrent writers and
releases if the process is killed. An interrupted partial snapshot is not a
completed checkpoint. Resume validates the manifest and every existing part;
corrupted parts or changed configuration cause a visible failure.
A complete combined result is produced only after every snapshot validates.
All parts retain the same complete-population identifier for task-balanced
reporting; results from different scorer versions are not mixed.

## Verification before GPU results can be claimed

36 offline tests pass: 27 existing checks plus four cache alignment/isolation/
context tests and five checkpoint recovery/integrity/locking/parity-gate tests.

The new GPU script defaults to a one-point pilot. It compares cached and
full-forward normalized candidate probabilities on four actual intervention
prompts, with max probability error <= 1e-4 and identical top candidate required.
Normalized-logp error and timings are also saved. Failure aborts before completed
scoring checkpoints. This tolerance is a probability tolerance, not a promise
that normalized log-probabilities agree to 1e-4. Historical RQ2 numerical parity
remains separate because Transformers versions differ (5.20.2 vs 4.51.3).

The cached pilot has not been submitted or measured yet. No claim is made about
its GPU speed, runtime completion or the eventual compression findings.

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
