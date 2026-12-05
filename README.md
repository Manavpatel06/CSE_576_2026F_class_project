# CSE 576: Causal attribution of decisions in language agents

## Punarva's RQ3: trace compression

**Final RQ3 deliverables:** [report text](reports/RQ3_FINAL_RESULTS.md),
[body-only Overleaf section](reports/RQ3_FINAL_OVERLEAF.tex),
[reviewed summary chart](reports/rq3_summary_reviewed_four.png), and
[main five-context chart](reports/rq3_v2_five.png). The report distinguishes the
five-context main cohort from the four-context post-hoc summary subset.

**Summary execution and review:** jobs 3156927_0 and 3155832_1 completed 85/68
rows; fresh baseline probability errors are all zero. Inspection found the
scored Qwen27 outputs are action JSON, not reasoning summaries, and Qwen14's
t43_a1 half summary changes the source's final decision. Do not treat their
high scores as faithful-compression gains. See [summary review](reports/RQ3_SUMMARY_REVIEW.md).
Eight other Qwen14 prose summaries have now been compared with source traces:
immediate lookup decisions and main rationales are preserved, while some later
constraints are omitted. Treat this as a four-point exploratory next-decision
subset, not exhaustive semantic equivalence. CPU reaggregation is complete: summaries preserve all four top tools at both budgets, at 21.75% and 39.01% actual mean retention. The
five-context deletion/truncation study remains the main evidenced result.

**Deadline scope:** [one-day finish workflow](RQ3_ONE_DAY_FINISH.md) prepares
half/quarter separate-model summaries on the existing five-context snapshots,
with controls matched to actual summary length. Two independent GPU tasks can
run in parallel. No new traces/models/downloads. Summary execution completed;
fidelity/output-format failures and completed scoped review are documented above. TokenSkip and
broader experiments remain incomplete rather than blocking the report.

Historical summary failure: 3155832_0 failed the exact content guard. CPU
preflight confirmed outer-whitespace trimming only; retry 3156927_0 and original
3155832_1 then completed scoring. Mechanical checks did not establish fidelity.

**Per-point error analysis:** 14B's t43_a1 full trace selects human transfer
instead of the gold reservation lookup. End retention preserves this mismatch;
beginning retention fixes it but changes other correct choices away from gold.
See [the point-by-point analysis](reports/RQ3_FIVE_CONTEXT_ERRORS.md). This
explains why preserved choices and gold accuracy must be reported separately.

Raw t43_a1 traces and pinned context/policy were also inspected: 14B first
recognizes sequential reservation lookup, then reasons toward unnecessary
escalation; 27B retains the lookup route. This is a qualitative explanation,
not sentence-level causal localization. Exact sanitized quarters have now been
checked: 432 tokens each; the beginning retains the lookup route and the end
retains repeated escalation reasoning. Literal tool names are masked, while
semantic action cues remain.

**Latest five-context results:** array 2367397 completed all five contexts and
80 conditions each for Qwen3-14B and Qwen3.6-27B. Phi hit the cap on all five
and has no compression scores. For 14B, keeping the last quarter preserved all
original top tools versus 20% for the first quarter; original gold accuracy was
80%, so preservation includes one incorrect choice. Qwen27 kept the gold tool
first in every condition. See [results and limitations](reports/RQ3_FIVE_CONTEXT_RESULTS.md)
and [updated chart](reports/rq3_v2_five.png). No general safe ratio is established.

**Next prepared experiment:** [five-context user-v2 expansion](reports/RQ3_FIVE_CONTEXT_PLAN.md)
on five fixed tasks with all three models, unchanged shared greedy/4096 settings.
The corrected two-Qwen action audit passed; Qwen27's extra prose is flagged.
The expansion completed as array 2367397; results are linked above. Phi exclusions remain visible.

**Current corrected results (November 24):** user-v2 array 2364191 completed
one point and 16 scored conditions each for Qwen3-14B and Qwen3.6-27B. Both kept
the gold tool top-ranked in every condition. Phi's greedy generation hit 4096
tokens without a completed trace, so it has no compression scores. See
[the corrected result table, coverage and limitations](reports/RQ3_USER_V2_RESULTS.md).
Qwen27's final action was inspected: explanatory prose plus one JSON code block
selecting `get_user_details`. The updated CPU audit can recover it while flagging
the format deviation; historical agreement fields remain unchanged. These results supersede
the earlier v1 model-comparison interpretation, not the historical artifacts.

**Latest completion audit:** the supplied Qwen3.6 output contains quoted closing
markers and restarted reasoning. The old first-marker split makes that pilot's
trace boundary ambiguous; treat its compression numbers as historical diagnostic
outputs pending a clean rerun. Its final JSON names `get_user_details`. Phi's
sampled output instead asks for clarification and supplies no tool JSON. A new
strict boundary/action audit rejects ambiguous reasoning blocks and records
non-JSON actions separately. Read [the audit notes](reports/RQ3_COMPLETION_AUDIT.md)
before using the earlier model-comparison table. No new GPU results are claimed.

**Native-template finding:** Phi's template drops the supplied system message,
which carried the policy and output instructions. Its old scores are not a
valid intended-policy family comparison. An opt-in `user-v2` prompt puts policy
and instructions in user content for all models and checks their preservation.
Run the CPU template preflight before the new matched greedy/4096-cap pilot;
see [the audit and repair notes](reports/RQ3_COMPLETION_AUDIT.md).

**November 14 numerical results inspected:** all three models now have one-point
16-condition results; Phi required a separately labeled sampled diagnostic
(job 1524478 completed 0:0). See [the result table and analysis](reports/RQ3_FAMILY_RESULTS.md)
and [chart](reports/rq3_family_pilot.png). Random quarter-trace deletion changed
the Qwen3-14B top tool in 1/5 seeds. Qwen3.6 preserved its correct scored top tool
in every condition; Phi's compressed traces preserved an incorrect scored tool.
The latter distinction prevents interpreting decision preservation as correctness.
Numeric summaries are inspected; Qwen3.6/Phi final-answer parsing still needs
review. These results are not population-level benchmark accuracy.

**November 14 observed results:** preparation job 1437203 completed. Array
1438007 completed one native-trace point and 16 scored conditions each for
Qwen3-14B and Qwen3.6-27B. Phi-4-reasoning loaded but repeated reasoning and hit
the 1,536-token generation cap without `</think>`; no Phi scores were produced.
Numeric Qwen result rows still need inspection. A separate Phi sampling diagnostic
is prepared (`scripts/rq3_phi_diagnostic.sbatch`): temperature .8, top_p .95,
top_k 50, seed 0, cap 4096. It changes both decoding and budget; do not pool its
results with the greedy comparison or claim it isolates the cause. No retry job
is confirmed. Existing model cache and environment are reused.

**November 13: cross-family replication resumed.** The prepared pilot targets
Qwen3.6-27B, Phi-4-reasoning (14B), and a fresh Qwen3-14B control on a common
airline decision context, using each model's own generated trace. This is a new
prompt protocol, not pooled historical RQ2 replay. **48 offline tests pass.**
The new model loaders and GPU memory fit have not yet been tested on Sol.
Start with [the staged pilot instructions](RQ3_FAMILY_PILOT.md); inspect the CPU
preparation before scheduling the GPU array. No new Sol jobs are confirmed.

Reference rerun **1110526 passed**: COMPLETED 0:0 in 2m08s. No-trace/full-trace
gold probability, top tool and token counts matched Manav's rounded reference
on `t1_a0`. This validates those two historical BF16/full-sequence inputs only.

**Intermediate checkpoint, November 11:** see the
[RQ3 report section](reports/RQ3_MIDTERM.md) for completed implementation,
preliminary result tables, the diagnostic figure, individual contributions,
limitations and proposed milestones. Reference environment **564824 completed**;
GPU check **564825 initially failed before scoring** because config commit metadata was
absent. The pinned cached config path matches the requested revision. The repair
loads tokenizer and weights from that explicitly verified snapshot directory;
GPU reference rerun subsequently passed as recorded above. No completed
three-model compression comparison is claimed.

To collect the missing evidence on Sol without loading a model or submitting jobs:

```bash
cd ~/cse576/rq3-project
$HOME/envs/rq3-tests/bin/python scripts/rq3_collect_checkpoint.py \
  --output artifacts/rq3-checkpoint-evidence-20261111.json
```

The command prints scheduler accounting, relevant log tails, saved reference
checks, and the FP32 pilot summary when available. A missing file or unavailable
accounting record does not establish whether a job passed or failed. Use a new
output filename for another collection. Generated evidence stays outside Git;
inspect it before recording concise findings in the report.

**First priority - November 3:** following Venkatesh's direction, replicate RQ3
across **at least three different-sized models** before another large 14B-only
run. Proposed: Qwen3-4B, Qwen3-8B and Qwen3-14B, using each model's own reasoning
on the same frozen decision contexts. The shared BF16 scorer/settings still
need alignment; 4B/8B have not been run. See
[RQ3_MULTI_MODEL_PLAN.md](RQ3_MULTI_MODEL_PLAN.md).

**Question:** How much reasoning can be removed while preserving the next-tool
decision? Branch: `punarva/rq3-trace-compression`.

**Status — October 30, 2026 (Arizona):** all four rebuilt input-file MD5s and
the exact Qwen3-14B revision match Manav's originals. The GPU smoke test passed.
Full deletion-control job **66440685 timed out after its three-hour allocation**;
it is not a completed experiment, despite the top-level accounting exit field
showing 0:0. The cached pilot **67032161 failed the numerical gate**: no-trace probability
error 0.0175529 exceeded 1e-4, despite the same top tool. No full cached results
were accepted. **FP32/math pilot 67037146 passed** all four parity checks and five-condition
scoring, with COMPLETED 0:0 in 12m18s. Allocation warnings did not prevent
completion. A single-snapshot CSV and graph were created; no full-population
findings are available yet.

### Completed and evidenced

| Work | Evidence |
| --- | --- |
| Initial implementation and documentation | Pushed RQ3 branch; updates through `49ebdbf` confirmed by the submitted FP32 diagnostic |
| Software checks | Initial 27 local checks; **40 local checks now pass**, including cache alignment/isolation and checkpoint recovery |
| Verify pinned benchmark | Job `66431416`: 45 data files verified; 50 airline tasks, 14 tools |
| Rebuild snapshot and chat inputs | Jobs `66431499`, `66431528`: 43 tasks with gold actions, 142 points; 81 saved traces matched |
| Prepare model/tokenizer inputs | Job `66431579`: 37 selected snapshots from 23 tasks validated |
| GPU smoke | Job `66438744`: `COMPLETED 0:0`; one snapshot, five conditions on an A100 80GB |
| Verify original-input equivalence | All four actual Sol rebuilt file hashes match published originals; saved model revision also matches |
| Full deletion controls | Job `66440685`: `TIMEOUT`; no completed full-run report confirmed |
| Timeout repair | Cached prompt prefill, durable per-snapshot checkpoints, resume guards and a GPU parity gate implemented; BF16 cached pilot rejected; FP32 pilot passed; full-run planning pending |
| FP32 numerical pilot | Job `67037146`: all four checks pass; maximum probability error 1.67931e-6 < 1e-4; five rows, one CSV and one graph |

Sol outcomes and hash/revision comparisons come from Punarva's supplied terminal
outputs. See [the job record](reports/rq3-sol-progress.json),
[original-input audit](reports/rq3-rq2-original-input-audit.json) and
[repair notes](reports/rq3-timeout-repair.md). Generated inputs, logs and model
results remain on Sol.

### Implemented comparison

Target model: **Qwen/Qwen3-14B**. The initial population is Manav's 37 successful
saved traces across 23 tasks, selected from 81 uncertain-point traces. This is
not a representative estimate of full-benchmark reliability.

Half- and quarter-length trace-token budgets compare beginning truncation,
end truncation, five seeded random deletions and separately generated summaries.
Original/no-trace baselines, natural-length versus filler-padded conditions, and
controls matched to summaries' actual lengths are supported. The submitted full
control job included deletion controls only; summaries have not been evaluated.
TokenSkip requires a compatible genuine implementation/checkpoint.

Scoring preserves the 14 tool-name-plus-closing-quote candidate sequences.
Metrics include gold-tool probability, top-tool preservation and KL divergence.
Acceptable-tool probability needs reviewed labels; argument correctness is outside
scope. Five deletion seeds are replicates, not independent model trials.

### Provenance and validation limits

- Benchmark commit: `4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699` (package 1.0.1).
- Initial RQ2 code: `d05908538a537c61e7c21e0d5fe820eb5facd55e`.
  Original-input publication: `3e821dc2417cccf44c87958a9aaf69fb2ccb13c8`.
- Exact model revision, now verified against our saved Sol revision:
  `40c069824f4251a91eefaf281ebe4c544efd3e18`.
- All six published original checksums passed locally. Actual rebuilt Sol
  snapshots, decision points, tools and policy match the four original MD5s.
- Manav reports Transformers **5.20.2**; our run used **4.51.3**.
  His sanitizer removes tool names/variants while preserving argument mentions.
  File/revision identity does not establish historical numeric scorer parity.
- Smoke runtime: Torch 2.14.1+cu130, CUDA 13.0, driver 615.71.09, A100-SXM4-80GB.
- The cached scorer prefills once per prompt and deep-copies the KV cache
  for each candidate. Its GPU gate compares four actual intervention prompts
  against the existing full-forward scorer (maximum normalized probability
  error <= 1e-4 plus identical top candidate). It records log-probability
  differences and timings too. The BF16 gate rejected the no-trace case. Its tolerance is unchanged; no
  historical BF16 agreement is claimed. FP32/math comparison now passes on the tested four prompts; historical
  BF16 numerical agreement is still not established.

### Meeting chart

[Scoring-validation chart (PNG)](reports/rq3_precision_parity.png) /
[Scalable SVG](reports/rq3_precision_parity.svg). Reproducible script:
`scripts/plot_rq3_precision_parity.py`. All eight observed errors are shown on a
logarithmic axis with the unchanged tolerance. BF16/default passes 3/4 checks;
FP32/math passes 4/4. Precision and attention policy changed together. This
is validation on one snapshot, not a compression-effectiveness result.

### Next step

**November 5 handoff:** Manav reports four-size RQ2 replication and a 14B
uncached BF16 rescore. The fetched exports contain nine points with successful greedy traces at all
three target sizes. The opt-in full-sequence adapter mirrors Manav's scorer;
GPU validation and historical 4B/8B revision confirmation remain pending. The complete tool name **plus closing
quote** is scored. His full-sequence scorer is the proposed common reference;
the RQ2 robustness result does not establish RQ3 parity. See
[RQ3_MULTI_MODEL_PLAN.md](RQ3_MULTI_MODEL_PLAN.md).


Prioritize a matched three-model pilot with the agreed team scorer and each
model's own traces. Standardize software/precision and pin per-model revisions
before treating results as comparable. Existing 14B pilot timing/prompt-size
inspection remains useful preparation, not a reason to postpone the multi-size
replication. See [the priority plan](RQ3_MULTI_MODEL_PLAN.md) and
[current checkpoint](START_HERE_RQ3.md). No new GPU jobs were submitted.

- [Detailed methods](rq3/README.md)
- [Meeting update](RQ3_MEETING_UPDATE.md)
- [Sol/GitHub setup](SOL_GITHUB_SETUP.md)
- [Pinned benchmark setup](SETUP.md)

Keep progress and README updates committed and pushed for Venkatesh. Distinguish
implemented methods, submitted jobs, passed checks and experimental findings.
