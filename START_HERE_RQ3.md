# Start here: Punarva's RQ3

Current summary: [README.md](README.md). Branch:
`punarva/rq3-trace-compression`; Sol clone: `~/cse576/rq3-project`.

## Latest verified checkpoint

- Benchmark and replay setup completed; 142 airline points, 81 saved traces.
- 37 successful traces from 23 tasks prepared for Qwen3-14B.
- Smoke job 66438744: COMPLETED 0:0, five conditions on one snapshot.
- **Four actual rebuilt Sol input MD5s match Manav's original files.**
- Saved model revision matches `40c069824f4251a91eefaf281ebe4c544efd3e18`.
- Full-control job **66440685: TIMEOUT after three hours**, batch step cancelled.
  No completed report or valid full-population conclusions are confirmed.
- Cached scorer/checkpoint runner repair: **36 local offline tests pass**.
  GPU equivalence and performance are still pending.

## Next: cached pilot, not another old full run

First push the latest commit from Windows. In the clean Sol clone:

```bash
cd ~/cse576/rq3-project
git status --short
git pull --ff-only
sbatch -A class_cse57669240fall2026 scripts/rq3_cached_controls.sbatch
```

The default mode is pilot: one snapshot, five deletion conditions. It first
compares cached versus full-forward distributions on four prompts (original,
no trace, half beginning, half end padded). Each must have max normalized
probability error <= 1e-4 and the same top tool. Timings and normalized-logp
differences are recorded. A failed comparison stops the run before scoring
checkpoint data. This tests implementations on our current stack, not numerical
parity with Manav's historical Transformers 5.20.2 run.

Read `rq3-cached-JOBID.log` and final scheduler status. Expected marker:
`RQ3_CACHED_PILOT_PASSED`. Pilot output:
`artifacts/rq3-cached-pilot-JOBID/`. Do not treat a submitted job or an exit
field alone as success; inspect the Slurm state and marker.

## Full run after the pilot passes

```bash
sbatch -A class_cse57669240fall2026 scripts/rq3_cached_controls.sbatch \
  artifacts/rq3-prepared-66431579 full artifacts/rq3-cached-controls-v1
```

Expected full coverage remains 37 snapshots and 1,184 condition rows. The run
commits one complete snapshot file at a time, prints progress, then produces the
combined results/CSV/graphs only after all checkpoints validate. The run manifest
binds inputs, source, backend metadata and condition configuration. Reusing the
same directory resumes completed snapshots; changed configuration is rejected.
Only one writer may hold the kernel-backed run lock, which releases on process
exit, including a Slurm kill. New run directories are required for changed code,
environment, inputs or conditions.

A full-run timeout should be inspected first. Once it has stopped, the same full
command can resume its unchanged directory. It does not reuse or mix the old
66440685 full-forward outputs with cached-scorer results.

## Existing data on Sol

- Rebuilt inputs: `artifacts/rq2-rebuilt-66431499/`.
- Prepared inputs and revision: `artifacts/rq3-prepared-66431579/`.
- Passed original smoke: `artifacts/rq3-smoke-66438744/`.
- Timed-out run: `artifacts/rq3-controls-66440685/`.
- Summaries, genuine TokenSkip and historical numeric parity remain pending.

Keep the README and evidence pushed so Venkatesh can review progress.
