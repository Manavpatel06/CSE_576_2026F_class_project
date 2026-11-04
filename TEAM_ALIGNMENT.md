# RQ3 team alignment — October 23, 2026 (Arizona)

Execution status: [README.md](README.md).

| Topic | RQ3 approach |
| --- | --- |
| Ownership | Punarva: compression; Amrit: content ablation; Manav: backward unmasking; Prem: helper-context comparison |
| Model | Qwen3-14B, following the updated team setup |
| Data | Rebuilt from Manav's pinned benchmark/script and cached messages: 43 tasks, 142 points |
| Initial population | 37 successful traces from his 81 saved traces; selected population |
| Simulator | No new simulator calls for cached replay |
| Cleaning | Tool names/variants removed; identifiers and argument mentions preserved |
| Decisions | 14 tool-name candidates; arguments outside scope |
| Comparison | Half/quarter budgets; beginning/end truncation, seeded deletion, summaries and controls |
| Metrics | Gold-tool probability and distribution changes; acceptable-tool probability requires reviewed labels |
| Validation | 27 local tests; Sol CPU checks, rebuilding and tokenizer preparation succeeded (37 snapshots, 23 tasks) |
| GPU smoke | Job 66438744 passed for one snapshot and five conditions; COMPLETED 0:0 |
| Full controls | Job 66440685 submitted; outcome pending; manual work paused |
| Remaining | Historical scorer checks, full-result/graph inspection, summaries and genuine compatible TokenSkip |

Prem's adapter and Ishita's full-task simulations are separate sources and
are not prerequisites for this initial Manav-based analysis. Do not pool
teacher-forced probabilities with sampled response frequencies, or infer
full-task reliability from the selected next-tool population.

Keep progress visible on the pushed RQ3 branch for Venkatesh.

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

## November 3 first priority

Venkatesh's new instruction is replication using at least three different-sized
models. Proposed RQ3 plan: original Qwen3-4B/8B/14B with each model's own traces
on shared frozen contexts, using the agreed numerical/scoring policy. The
shared-setting proposal is not yet treated as confirmed production parity.
See RQ3_MULTI_MODEL_PLAN.md. 4B/8B runs have not started.
