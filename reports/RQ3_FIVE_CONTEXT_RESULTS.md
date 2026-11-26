# RQ3 corrected five-context results

Evidence inspected November 26, 2026 (Arizona): user-supplied Sol accounting,
log tails and both task-balanced summary CSVs for array 2367397. Raw artifacts
remain on Sol under `artifacts/rq3-v2-five-2367397/`. Source values are preserved
in [the aggregate CSV](rq3-v2-five-summary.csv). This cohort supersedes the
one-point pilot for preliminary analysis; never pool its repeated t1_a0 with
the earlier pilot as an independent observation.

## Protocol and coverage

The [predeclared convenience cohort](RQ3_FIVE_CONTEXT_PLAN.md) contains t1_a0,
t32_a0, t41_a2, t43_a1 and t45_a0: one decision point from each of five tasks,
covering only two gold tool types. Model-native traces, user-v2 prompt placement,
greedy generation, seed 0 and a shared 4096-token cap. BF16 uncached candidate
scoring with FP32 log-softmax over 14 tool-name-plus-closing-quote candidates.
Natural-length half/quarter first/end truncation and five random-deletion seeds.

| Model | Job | State | Time | Eligible / attempted | Score rows |
| --- | --- | --- | --- | --- | ---: |
| Qwen3-14B | 2367397_0 | COMPLETED 0:0 | 18m55s | 5/5 | 80 |
| Qwen3.6-27B | 2367397_1 | COMPLETED 0:0 | 57m16s | 5/5 | 80 |
| Phi-4-reasoning | 2367397_2 | FAILED 1:0 | 10m33s | 0/5 | 0 |

Both Qwen models completed every trace without hitting the cap. Phi reached the
cap on every context and produced no eligible traces. Its compression values
are missing, not zero. The common eligible cohort across both Qwen models is
all five points; across all three models it is empty. Qwen3.6's fallback kernels
make the elapsed times unsuitable for an efficiency comparison.

## Task-balanced gold-tool probabilities

| Condition | Qwen3-14B | Qwen3.6-27B |
| --- | ---: | ---: |
| Full trace | 82.24% | 88.47% |
| No trace | 39.80% | 95.09% |
| Keep first half | 79.56% | 97.51% |
| Keep last half | 79.13% | 94.62% |
| Random half | 70.80% | 97.66% |
| Keep first quarter | 41.51% | 93.20% |
| Keep last quarter | 77.62% | 95.24% |
| Random quarter | 79.32% | 96.56% |

Random values first average five intervention seeds within each point and then
average the five tasks. They are not 25 independent tasks or full-task trials.

## Decision preservation and correctness

| Condition | 14B preservation | 14B gold accuracy | 27B preservation | 27B gold accuracy |
| --- | ---: | ---: | ---: | ---: |
| Full trace | 100% | 80% | 100% | 100% |
| No trace | 20% | 40% | 100% | 100% |
| Keep first half | 60% | 80% | 100% | 100% |
| Keep last half | 100% | 80% | 100% | 100% |
| Random half | 88% | 68% | 100% | 100% |
| Keep first quarter | 20% | 40% | 100% | 100% |
| Keep last quarter | 100% | 80% | 100% | 100% |
| Random quarter | 60% | 80% | 100% | 100% |

Qwen3-14B's last quarter preserved all five original top tools, while its first
quarter preserved only one. Gold-tool probability was 77.62% versus 41.51%, a
36.11 percentage-point difference. End-quarter KL divergence was 0.0638 nats
versus 6.2353 for the first quarter. This supports end retention as a useful
baseline on this small cohort. It is not a general safe compression guarantee.

The 14B baseline itself was correct on four points. End retention preserved an
originally incorrect decision too. Random-quarter deletion has 80% gold accuracy
but only 60% original-tool preservation, showing that these metrics capture
different properties. Random quarter has higher mean gold probability than
random half here; without per-point/seed outputs no monotonicity or statistical
significance claim is justified.

Qwen3.6 kept the gold tool top-ranked in every scored condition, including all
random replicates. No trace raised mean gold probability by 6.62 percentage
points relative to full trace; all compression methods also raised the mean.
This is a result on these contexts, not evidence that reasoning generally harms
the model. Models differ in architecture, size and their own generated traces,
so differences do not isolate a parameter-count effect.

The supplied summaries report generated-tool agreement equal to original-tool
preservation for both models. All per-point raw final responses have not yet
been manually inspected for format compliance. Tool-name scoring does not test
argument correctness or complete-task success. Reviewed acceptable-action
labels are absent (q columns blank). No confidence intervals are inferred from
the aggregate CSVs. Summarization, padded controls and genuine TokenSkip have
not been run in this cohort.

![Corrected five-context compression comparison](rq3_v2_five.png)

## Next evidence

[Per-point deterministic error analysis](RQ3_FIVE_CONTEXT_ERRORS.md) now identifies
the 14B baseline mismatch on t43_a1 (human transfer versus gold reservation
lookup). Beginning retention fixes it while disrupting other points; end
retention preserves it. All five Qwen27 deterministic choices match gold.
Individual random-seed rows and exact probabilities still need inspection.

Collect per-point and seed-level result JSONL, snapshot metadata and generation
audits without loading models. Identify the 14B baseline error and which edited
conditions switch tools, then choose a broader cohort before new GPU execution.
Keep Phi's 0/5 completion rate alongside all model tables.
