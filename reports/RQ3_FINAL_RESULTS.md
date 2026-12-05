# RQ3: how much reasoning can be removed while preserving the next tool decision?

## Implementation and protocol

Punarva implemented trace retention, random deletion, separate-model summarization,
input and provenance validation, checkpointed GPU evaluation, numerical scoring
diagnostics, CSV aggregation, plots and qualitative error analysis. Initial
preparation reconstructed 142 airline decision points across 43 tasks from Manav's
RQ2 replay, selecting 37 successful-trace snapshots from 23 tasks. These prepared
inputs are distinct from the smaller completed evaluation cohort.

The main completed study uses five frozen airline decision contexts from five
tasks: t1_a0, t32_a0, t41_a2, t43_a1 and t45_a0. They cover two gold tool types.
The benchmark is tau2-bench at commit
`4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699`, with 14 candidate airline tools.
Each model generates its own trace under the corrected user-v2 prompt protocol,
greedy decoding, seed 0 and a 4096-token cap. Policy, conversation and tools stay
fixed while the sanitized reasoning trace changes. Literal candidate tool names
are masked; semantic descriptions can still convey action information.

Candidate scoring uses uncached BF16/SDPA full-sequence forward passes and FP32
log-softmax. Full tool-name tokens plus the closing quote are scored and
renormalized over the 14 candidates. Metrics are normalized gold-tool probability,
top-tool preservation, gold-tool accuracy, KL divergence and actual retained token
fraction. These are tool-name measures, not argument correctness or full-task
success. Reviewed acceptable-action labels are unavailable.

## Main five-context results

Array 2367397 completed five traces and 80 condition rows each for Qwen3-14B and
Qwen3.6-27B. Phi-4-reasoning hit the generation cap on all five contexts, yielding
zero eligible traces and no compression scores. This is a third-model attempt,
not completed three-model replication. The Qwen models differ in architecture,
size and native traces, so their differences do not isolate model size.

| Condition | 14B P(gold) | 14B preservation | 27B P(gold) | 27B preservation |
| --- | ---: | ---: | ---: | ---: |
| Full trace | 82.24% | 100% | 88.47% | 100% |
| No trace | 39.80% | 20% | 95.09% | 100% |
| Keep first half | 79.56% | 60% | 97.51% | 100% |
| Keep last half | 79.13% | 100% | 94.62% | 100% |
| Random half | 70.80% | 88% | 97.66% | 100% |
| Keep first quarter | 41.51% | 20% | 93.20% | 100% |
| Keep last quarter | 77.62% | 100% | 95.24% | 100% |
| Random quarter | 79.32% | 60% | 96.56% | 100% |

Random deletion uses five fixed seeds per point and budget, averaged within point
before averaging tasks. These seeds are intervention replicates, not independent
benchmark tasks. See [the main figure](rq3_v2_five.png) and
[full results](RQ3_FIVE_CONTEXT_RESULTS.md).

End-quarter retention preserves every 14B baseline choice on this cohort, but
baseline gold accuracy is only 80%. In t43_a1 the full trace incorrectly favors
human transfer instead of reservation lookup, and end retention preserves that
error. The first and last quarters each contain exactly 432 sanitized tokens;
they retain different lookup versus escalation reasoning. This supports a
content-dependent interpretation on this case, without identifying a single
causal sentence or establishing faithful internal reasoning. Qwen27 keeps the
gold tool first in every tested condition, including no trace. Neither result
establishes a generally safe compression ratio.

## Exploratory summarization with actual-length controls

The saved traces were summarized by the opposite Qwen model, using greedy
non-thinking generation and upper budgets of half or quarter of source length.
Controls retain exactly each accepted summary's target-token count. Summaries
are not clipped. This is a separate protocol from nominal half/quarter deletion.
Jobs 3156927_0 and 3155832_1 completed 85 and 68 rows respectively, with all nine
fresh baseline probability checks exactly matching saved originals.

Source review found that 14B's t43_a1 half-budget summary changed immediate
escalation into asking first, while its quarter summary added an unsupported
claim. Both budgets for this point were excluded post hoc from the reviewed
comparison. Eight summaries on the remaining four contexts preserve the immediate
next-decision rationale in an assistant qualitative review, with some omissions
of later-task constraints. This is not independent human annotation or exhaustive
semantic equivalence. The selected four originals are all correct, so this
subset cannot demonstrate preservation of incorrect decisions.

CPU reaggregation of the saved 68 rows produced the following table. Every
comparison within a budget uses the same four contexts and per-point lengths.

| Condition | Actual mean retained | Mean P(gold) | Gold accuracy | Top preserved | Mean KL (nats) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full original | 100% | 99.62% | 100% | 100% | 0 |
| Quarter-budget summary | 21.75% | 99.96% | 100% | 100% | 0.0146 |
| Matched beginning | 21.75% | 26.90% | 25% | 25% | 5.8587 |
| Matched end | 21.75% | 84.47% | 75% | 75% | 0.2260 |
| Matched random | 21.75% | 64.67% | 65% | 65% | 1.3675 |
| Half-budget summary | 39.01% | 99.90% | 100% | 100% | 0.0079 |
| Matched beginning | 39.01% | 51.64% | 50% | 50% | 1.9644 |
| Matched end | 39.01% | 99.19% | 100% | 100% | 0.0074 |
| Matched random | 39.01% | 83.23% | 85% | 85% | 0.4781 |

Summaries preserve all four top tools at both budgets. At the shorter budget,
they exceed the matched end baseline by 15.48 percentage points in P(gold).
At the longer budget, both summaries and end retention preserve all four tools;
end retention has slightly lower KL. Thus summaries do not dominate every metric.
The approximately 78.25% mean token reduction at the shorter budget is an
exploratory observation on this selected subset, not a general safety guarantee.
Do not compare its 99.62% baseline to the five-context 82.24% baseline as a gain:
the cohorts differ. See [chart](rq3_summary_reviewed_four.png),
[exact aggregates](rq3-summary-reviewed-four.csv) and
[review decisions](rq3-summary-review-decisions.csv).

For the 27B target, all eight scored compressor outputs were 20-25-token action
JSON objects rather than reasoning summaries. Their identical outputs under both
budgets explain the identical 1.68% retention and scores. They are excluded from
reasoning-summary claims and retained as an output-protocol failure. One further
context failed its quarter budget and was not scored in the paired cohort.
The validator now rejects whole-response action JSON for future runs; this does
not change historical artifacts. The compressors differ across targets, so a
cross-model summary comparison would also confound compressor identity.

## Challenges, contribution and completion status

A three-hour control run timed out. Cached BF16 scoring showed a 1.76 percentage
point candidate-probability discrepancy in one diagnostic; an FP32/math-attention
check passed, without isolating the cause. Full-sequence scoring was retained.
Prompt and completion audits identified dropped system instructions, malformed
reasoning boundaries and prose-plus-JSON responses. The corrected protocol,
strict audits and disclosed generation exclusions prevent these older pilots
from being pooled with the main study. Sixty-three offline software tests passed
at the summary-validator checkpoint; this is software evidence, not more model
experiments. Summary execution, mechanical acceptance and semantic review are
reported as distinct stages.

Punarva developed and ran the RQ3 pipeline, compression controls, reconstruction
and verification, checkpointing, model replication, numerical diagnostics,
qualitative audits, plots and documentation on ASU Sol. Manav supplied the initial
RQ2 replay inputs, traces and reference scoring implementation. These RQ3 results
do not claim ownership of his RQ2 multi-model experiments.

The deadline deliverable is the completed five-context two-model control study,
the scoped four-context summary comparison and documented negative results.
Remaining research includes larger cohorts, a successful third-model protocol,
independent summary review, length-matched filler controls, genuine TokenSkip,
attribution-guided compression, argument scoring and full-trajectory evaluation.
These are future work, not completed experiments. No further GPU run is needed
to report the current evidence.

Code and instructions: [project repository](https://github.com/VenkyMishra/CSE_576_2026F_class_project),
branch `punarva/rq3-trace-compression`. The root README links the key reports;
raw caches and generated artifacts remain outside Git on Sol.
