# RQ3 one-day finish

**Completed deadline deliverables:** [final report](reports/RQ3_FINAL_RESULTS.md),
[Overleaf body fragment](reports/RQ3_FINAL_OVERLEAF.tex), main five-context figure
and reviewed four-context summary figure. Scoped review and CPU reaggregation
are complete. No additional GPU run is required for this report. Historical
commands below document execution; they are not instructions to rerun.


Scope: finish a defensible five-context study with summarization, existing
deletion/truncation controls, results and limitations. No new original traces,
models, package installations or downloads. Genuine TokenSkip, larger cohorts,
attribution-guided compression and full-trajectory evaluation remain explicitly
pending. This scope does not represent all proposed RQ3 experiments as complete.

Latest outcome: both scoring jobs completed, with 85 Qwen14 rows and 68 Qwen27
rows and zero baseline discrepancies. Output review found action-only Qwen27
outputs and a decision-changing Qwen14 summary. See reports/RQ3_SUMMARY_REVIEW.md
before using summary scores in a report. Do not rerun GPUs solely to hide these
negative outcomes; finalize existing results with explicit fidelity limitations.

## What is already evidenced

Array 2367397: Qwen14 and Qwen27 each completed five traces / 80 conditions;
Phi completed 0/5 traces under the shared greedy cap. The numerical results,
graph, deterministic error analysis and exact 432-token t43_a1 quarters have
been inspected. `reports/RQ3_FIVE_CONTEXT_RESULTS.md` and
`reports/RQ3_FIVE_CONTEXT_ERRORS.md` are the current evidence, not the old v1
table or historical one-point model-family comparison.

## Summary extension

`rq3/summary_finish.py` reuses the saved snapshots and pinned model registry.
Qwen27 summarizes Qwen14's traces; Qwen14 summarizes Qwen27's traces, using
greedy non-thinking generation, seed 0. Compressors therefore differ by target;
do not interpret cross-model summary differences as a pure agent-size effect.
This avoids self-summary and uses cached compatible Qwen models instead of
Phi's repeatedly unfinished reasoning.

For each of five traces and each half/quarter budget, allow up to three attempts
with a decreasing requested budget. Count tokens using the target tokenizer.
Reject empty, over-budget, cap-limited or thinking-markup outputs and newly
introduced literal candidate tool names. Never clip text to force acceptance.
These are mechanical checks, not a semantic faithfulness judgment. Source
errors should be preserved, not silently corrected by the summarizer.

Keep each attempt and accepted summary. A point is scored only if both budgets
have a mechanically valid summary. Report exclusions and paired coverage.
Fresh original tool probabilities must agree with saved originals within 1e-4.
Uncached BF16 / SDPA scoring remains unchanged. At each budget compare summary,
beginning, end, and five seeded random deletions at the summary's actual token
count, rather than rerunning all nominal-length controls. This gives 17 rows
per eligible point (one original plus eight conditions per ratio), up to 85
per model. Each point's results are saved independently before reporting.

Two independent array tasks can run in parallel, one A100 each. Within each
task, release the compressor before loading the evaluated model. Three hours
per task is a Slurm limit, not a predicted execution time. Queue delay is
unknown. Existing Qwen27 scoring took roughly one hour for five contexts;
this extension adds summarization and model loading, so it is not instantaneous.

## Historical execution commands (already completed)

Push the branch in Windows, then on Sol:

```bash
cd ~/cse576/rq3-project
git pull --ff-only
sbatch -A class_cse57669240fall2026 scripts/rq3_summary_finish.sbatch \
  artifacts/rq3-family-prepared-1437203/models.json \
  artifacts/rq3-v2-five-2367397
```

The script has now executed on Sol, with the guarded retry and results documented above. A successful script does not
mean semantic review passed. Completion marker:
`RQ3_SUMMARY_EXTENSION_SCORED_UNREVIEWED`. Inspect both logs and summaries.
Artifacts: `artifacts/rq3-summary-ARRAYID/qwen14/` and `qwen27/`.
Logs: `rq3-summary-ARRAYID_0.log` and `_1.log`.

## Finish after execution

### First array observation and guarded retry

Array 3155832: task 0 failed after loading the Qwen27 compressor at the exact
instruction-preservation check, before any summaries were reported. Task 1
generated 9/10 mechanically valid summaries; the t32_a0 quarter failed checks,
so only four points qualify for paired scoring. Task 1 subsequently completed 0:0 in 44m52s; retry 3156927_0 completed 0:0 in 25m20s.

The repair permits only outer whitespace trimming of a user message, while
still requiring its entire non-whitespace body verbatim. This is a possible
explanation of the original failure, not yet established by the actual native
tokenizer preflight. All 30 prompts (five points, two ratios, three attempts)
are checked before loading GPU weights. `--check-only` runs this with tokenizers
only and records exact preservation versus whitespace trimming. If content
beyond whitespace is missing, it still fails. Retry only task 0 into a new run
directory after this preflight succeeds. Do not restart or cancel task 1.

```bash
HF_HUB_OFFLINE=1 .venv-rq3-family/bin/python -u -m rq3.summary_finish \
  --check-only --target-key qwen14 \
  --lock artifacts/rq3-family-prepared-1437203/models.json \
  --source artifacts/rq3-v2-five-2367397/qwen14 \
  --output "artifacts/rq3-summary-preflight-$(date +%Y%m%d-%H%M%S)" && \
sbatch -A class_cse57669240fall2026 --array=0 scripts/rq3_summary_finish.sbatch \
  artifacts/rq3-family-prepared-1437203/models.json \
  artifacts/rq3-v2-five-2367397
```

1. Inspect job accounting, per-model summary coverage, baseline checks and CSVs.
2. Review accepted summaries against the sanitized sources for changed facts,
   identifiers, polarity, uncertainty or decisions. Especially check t43_a1's
   escalation error. Mark review judgments explicitly; do not call a budget
   check semantic validation or silently edit a scored summary.
3. If review fails, exclude or label those cases and show coverage; do not hide
   the failed attempts or promise a rerun within the remaining deadline.
4. Use summary-matched controls in the comparison. Keep the existing nominal
   controls as a separate table; do not pool incompatible result manifests.
5. Add results, figure, error case and limitations to the final report/slides.
   If new execution fails or queue time consumes the deadline, submit the
   existing evidenced results and accurately describe summarization as pending.

No significance, acceptable-action probability, argument accuracy or complete-
task reliability is inferred from the existing five-context aggregates.
