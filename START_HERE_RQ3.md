# Start here: RQ3 three-model replication priority

**November 13 current next step:** use [RQ3_FAMILY_PILOT.md](RQ3_FAMILY_PILOT.md).
Punarva resumed work targeting newer/larger Qwen3.6-27B and Phi-4-reasoning,
with a freshly generated Qwen3-14B control. CPU preparation comes first;
no new GPU submission is confirmed. Older reference-job submission instructions
below are historical: rerun 1110526 already passed on two reference conditions.

Current summary: [README.md](README.md).

**November 3 priority:** replicate across at least three sizes. Proposed Qwen3-4B,
8B and 14B, with model-native traces on shared frozen contexts. Read
[RQ3_MULTI_MODEL_PLAN.md](RQ3_MULTI_MODEL_PLAN.md). Align the shared scorer and
run a small matched pilot across sizes before another large 14B-only job.
4B/8B generation, model-specific snapshot preparation and the multi-model driver
are not yet completed. No new model experiment was submitted.

## Next run: 14B reference check

After publishing this branch and pulling it on Sol, fetch Manav and submit the
CPU environment job and dependent one-point GPU check:

```bash
git fetch origin Manav
setup=$(sbatch --parsable -A class_cse57669240fall2026 scripts/rq3_rq2_reference_env.sbatch)
sbatch -A class_cse57669240fall2026 --dependency=afterok:"${setup%%;*}" scripts/rq3_rq2_reference.sbatch
```

The check uses the pinned original model revision and Manav commit. It compares
gold-tool probability, top tool and prompt token count for the saved no-trace
and full-trace conditions. It re-tokenizes the complete prompt as RQ2 did;
it does not check every RQ3 token deletion condition. The new environment and
GPU check have not yet run. Expect RQ3_RQ2_REFERENCE_PASSED only if both
conditions agree within CSV rounding. Keep the existing environment intact.

## Matched greedy traces

Manav confirmed each model generated its own greedy trace (1536 cap) and all
sizes share customer openers written by 14B. After fetching the latest branch,
read the full checkpoint hashes with:

```bash
git show origin/Manav:reports/rq2_tau/multi_model/MODEL_REVISIONS.txt
```

Use the full hashes, not the prefixes from the message. This does not block the
already pinned 14B reference check above.

## Verified state

- Four rebuilt input MD5s and saved model revision match Manav originals.
- Full-forward smoke 66438744 passed; full run 66440685 timed out.
- BF16 cached pilot 67032161 failed its no-trace probability gate.
- **FP32/math pilot 67037146 completed 0:0 in 12m18s.** All four checks pass
  at unchanged 1e-4 tolerance (maximum error 1.67931e-6).
- One snapshot completed five conditions, produced a CSV and one graph.
- Allocation warnings occurred but did not prevent completion.
- 40 offline tests pass. No full-population result or historical BF16 parity
  is claimed. Precision and attention backend changed together.

## Chart for the meeting

[PNG](reports/rq3_precision_parity.png) /
[SVG](reports/rq3_precision_parity.svg). Reproduce with:

```bash
.venv-rq3/bin/python scripts/plot_rq3_precision_parity.py
```

This is a scoring-validation chart, not a compression-effectiveness finding.

## Supporting preparation: inspect existing 14B timings and prompt lengths

After pushing the latest commit from Windows, in the clean Sol clone:

```bash
cd ~/cse576/rq3-project
git pull --ff-only
.venv-rq3/bin/python scripts/rq3_inspect_pilot.py
```

This reads existing files only. It prints the 37 original prompt sizes, the
four parity comparisons' saved full/cached timings, precision policy, and the
five pilot gold-tool probabilities. The allocation warnings make memory fit
across the larger prompts a concrete concern. Choose the full-run setup after
this inspection; no new full experiment is submitted.

## Existing Sol data

- FP32 passing pilot: `artifacts/rq3-fp32-pilot-67037146/`.
- Prepared inputs: `artifacts/rq3-prepared-66431579/`.
- Failed BF16 cached pilot: `artifacts/rq3-cached-pilot-67032161/`.
- Timed-out full run: `artifacts/rq3-controls-66440685/`.
- Original smoke: `artifacts/rq3-smoke-66438744/`.

See [pilot evidence](reports/rq3-fp32-pilot-evidence.json). Historical numerical
parity, full comparisons, summaries and TokenSkip remain pending.
