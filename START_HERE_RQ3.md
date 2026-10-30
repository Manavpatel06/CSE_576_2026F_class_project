# Start here: Punarva's RQ3

See [README.md](README.md) for the supervisor-facing summary. Work is on
`punarva/rq3-trace-compression`, cloned on Sol at `~/cse576/rq3-project`.

## Verified milestones

- 27 local offline tests; Sol CPU test job 66430727 exited successfully.
- Benchmark setup 66431416: 45 data files verified; 50 airline tasks, 14 tools.
- Replay 66431499: 43 tasks with gold actions, 142 decision points.
- Chat construction 66431528: all 81 saved traces matched; 37 successful traces.
- Preparation 66431579: 37 tokenized snapshots from 23 tasks validated.
- GPU smoke 66438744: **RQ3_GPU_SMOKE_PASSED**, one snapshot, five conditions.
  CUDA execution and all eight model shards loaded on an A100-SXM4-80GB.
  Final scheduler accounting confirmed COMPLETED 0:0.
- Full-control job **66440685** submitted; outcome not yet checked. Manual work
  is paused while the submitted job can continue.

Rebuilt inputs: `artifacts/rq2-rebuilt-66431499/`.
Prepared inputs: `artifacts/rq3-prepared-66431579/`.
Smoke results: `artifacts/rq3-smoke-66438744/results.jsonl`.
Generated files remain on Sol, outside Git.

## Inspect the smoke result

Final smoke accounting is confirmed. Numeric score inspection remains available:

```bash
sacct -j 66438744 --format=JobID,State,ExitCode,Elapsed
.venv-rq3/bin/python - <<'PY'
import json
from pathlib import Path
p = Path("artifacts/rq3-smoke-66438744/results.jsonl")
for line in p.read_text().splitlines():
    r = json.loads(line)
    print(r["method"], "retained:", r["retained_tokens"],
          "P(gold):", round(r["p_gold_compressed"], 6),
          "top:", r["compressed_top_tool"],
          "source baseline:", r["baseline_verification"])
PY
```

No acceptable-tool labels are reviewed; the smoke message "0/1" is expected.
Gold-tool metrics still exist. Smoke success verifies execution and five
conditions, not historical scorer parity or a general compression finding.

## Full deletion-control run

Job **66440685 is already submitted**. Resume by inspecting it rather than
submitting a duplicate:

```bash
cd ~/cse576/rq3-project
sacct -j 66440685 --format=JobID,State,ExitCode,Elapsed
tail -n 60 rq3-controls-66440685.log
```

If still pending, the log may not exist. If completed successfully, inspect
`artifacts/rq3-controls-66440685/results.jsonl` and its `report/` directory.

The job requests one A100 for up to three hours and uses the already-cached model
offline. It evaluates all 37 snapshots with half/quarter token budgets, beginning
and end truncation, five deterministic random-deletion seeds, natural/padded
conditions, and original/empty controls: **1,184 rows expected**.
The five seeds are deletion replicates, not five independent model trials.

It validates result coverage and candidate distributions, then creates a CSV
and two plots under `artifacts/rq3-controls-JOBID/report/`.
Expected success marker: `RQ3_CONTROLS_PASSED`. No completion or results are
claimed until its status/output is inspected.

Separate-model summaries and genuine TokenSkip are not included in this control
run. Summary generation, review and comparison remain later steps. Historical
RQ2 revision is now published as `40c069824f4251a91eefaf281ebe4c544efd3e18`; our revision comparison and baseline parity remain unresolved. Keep progress and
results pushed with an accurate README for Venkatesh.

## Check actual Sol hashes next

Manav originals and all six published checksums have been audited locally.
Compare the actual rebuilt files and saved model revision before claiming an exact match:

```bash
md5sum artifacts/rq2-rebuilt-66431499/tau_decision_points.jsonl artifacts/rq2-rebuilt-66431499/tau_snapshots.jsonl artifacts/rq2-rebuilt-66431499/tau_tools.json artifacts/rq2-rebuilt-66431499/tau_policy.md
cat artifacts/rq3-prepared-66431579/model-revision.txt
```

Expected hashes are in [the input audit](reports/rq3-rq2-original-input-audit.json).
Transformers versions differ (Manav 5.20.2; ours 4.51.3); numerical parity remains pending.
