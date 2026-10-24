# Start here: Punarva's RQ3

The [root README](README.md) is the supervisor-facing status summary.
Branch `punarva/rq3-trace-compression` was pushed and cloned on Sol at
`~/cse576/rq3-project`.

## Completed

- 27 local offline tests; Sol test job `66430727` exited successfully.
- Benchmark installation and verification: job `66431416` succeeded.
- Rebuilt snapshots, tools and policy: job `66431499` succeeded.
- Rebuilt chat points: job `66431528` succeeded: 142 points, all 81 saved traces
  matched by ID and gold tool, 37 successful traces.

Generated inputs are in `artifacts/rq2-rebuilt-66431499/` on Sol. Reference
files are in `artifacts/rq2-reference/`. These ignored files are not on GitHub.

## Current step

Model-environment/tokenizer preparation job **66431579** is submitted; its
outcome has not been inspected. On Sol:

```bash
cd ~/cse576/rq3-project
sacct -j 66431579 --format=JobID,State,ExitCode
tail -n 60 rq3-prepare-66431579.log
```

Expected success: `COMPLETED 0:0`, 37 prepared/validated snapshots and
`RQ3_INPUTS_READY`. Its intended output directory is
`artifacts/rq3-prepared-66431579/`; existence is not yet confirmed.

Next: a one-point GPU smoke test and scorer checks, then full comparisons.
No RQ3 GPU results or graphs are available yet. See [rq3/README.md](rq3/README.md)
for methods and limitations.

Keep status and README updates committed and pushed so Venkatesh can review them.
