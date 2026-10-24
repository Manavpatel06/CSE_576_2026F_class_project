# Start here: Punarva's RQ3

The [root README](README.md) is the supervisor-facing summary. Branch
`punarva/rq3-trace-compression` was pushed and cloned on Sol at
`~/cse576/rq3-project`.

## Completed

- 27 local offline tests; Sol test job `66430727` exited successfully.
- Benchmark setup: job `66431416` succeeded.
- Snapshot replay: job `66431499` succeeded (43 tasks, 142 points).
- Chat construction: job `66431528` succeeded (all 81 saved traces matched;
  37 successful traces).
- Model/tokenizer preparation: job `66431579` completed with exit 0:0 and
  `RQ3_INPUTS_READY`: **37 snapshots from 23 tasks validated**, no inference.

Rebuilt inputs: `artifacts/rq2-rebuilt-66431499/`.
Prepared inputs: `artifacts/rq3-prepared-66431579/`.
References: `artifacts/rq2-reference/`. These files remain on Sol, outside Git.

## Current step: one-point GPU smoke test

After the latest commit is pushed from Windows, update the clean Sol clone:

```bash
cd ~/cse576/rq3-project
git status --short
git pull --ff-only
sbatch -A class_cse57669240fall2026 scripts/rq3_gpu_smoke.sbatch
```

The script requests one A100 using the team's public/class setup. It first
reports driver/runtime versions and executes a CUDA tensor operation. If CUDA
fails, it exits before loading model weights. The installed environment contains
Torch 2.14.1 and CUDA 13 packages; GPU compatibility is not yet established.

It then loads the pinned model revision, downloading weights if necessary, and
scores the first prepared snapshot in five conditions: original, empty trace,
half-length beginning truncation, end truncation and one seeded random deletion.
This tests execution, not historical scorer parity or full RQ3 findings.

Read `rq3-gpu-smoke-JOBID.log` and scheduler exit status. Expected success:
`RQ3_GPU_SMOKE_PASSED`; results go to `artifacts/rq3-smoke-JOBID/`.
The script has not yet been run on Sol. No GPU job submission is recorded yet.

Next: numerical scorer checks, complete comparisons and graphs. Historical RQ2
model revision is unknown; original baseline scores are not supplied.
Keep README/status updates committed and pushed for Venkatesh.
