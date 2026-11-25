# RQ3 corrected user-v2 pilot: November 24, 2026

Evidence: user-supplied Sol accounting, log tails, Phi completion excerpts and
two summary CSVs for array 2364191. Actual raw artifacts remain on Sol under
`artifacts/rq3-user-v2-2364191/`. These are new results, not pooled with v1.

All three models received the policy, task instruction and frozen task payload
in user content through their native templates. CPU preflight confirmed all
three content blocks survived rendering. Generation: greedy, seed 0, 4096-token
cap. Scoring: uncached BF16 forward passes with FP32 log-softmax, normalized
over the 14 tool-name-plus-closing-quote candidates. Natural-length controls
retain half or a quarter, with floor rounding; random deletion uses five seeds.

## Completion and coverage

| Model / array task | Accounting | Wall time | Outcome |
| --- | --- | --- | --- |
| Qwen3-14B / 2364191_0 | COMPLETED 0:0 | 4m40s | One eligible trace, 16 scored conditions, CSV and graph |
| Qwen3.6-27B / 2364191_1 | COMPLETED 0:0 | 13m55s | One eligible trace, 16 scored conditions, CSV and graph |
| Phi-4-reasoning / 2364191_2 | FAILED 1:0 | 2m56s | 4096 tokens, no closing reasoning marker; no eligible trace or compression scores |

Phi repeated policy considerations about locating the reservation and obtaining
confirmation. Its output now references the supplied policy, but the generation
did not finish. This is an observed failure under the shared generation policy,
not a zero compression score. No larger-budget or sampled retry is reported.
Qwen3.6 used correct but slower fallback kernels; runtime is not a controlled
efficiency comparison.

## Gold-tool probability

| Condition | Qwen3-14B | Qwen3.6-27B |
| --- | ---: | ---: |
| Full trace | 99.9989% | 90.1824% |
| No trace | 98.0059% | 97.3334% |
| Keep first half | 99.9993% | 96.8080% |
| Keep last half | 99.9979% | 95.1516% |
| Random half, mean of 5 | 99.9977% | 98.5342% |
| Keep first quarter | 99.9984% | 97.7552% |
| Keep last quarter | 99.9967% | 94.7266% |
| Random quarter, mean of 5 | 99.4052% | 97.7139% |

Both completed models ranked the gold tool first and preserved the original top
tool in every scored condition, including every random-deletion replicate.
For Qwen3-14B, removing the trace reduced P(gold) by 1.9930 percentage points;
random quarter retention reduced it by 0.5937 points. For Qwen3.6, every edited
condition increased P(gold): no trace by 7.1511 points and random half by 8.3519
points. Changes in confidence do not imply that removing reasoning is generally
beneficial. This is one ceiling-limited context, t1_a0, per model, not benchmark
accuracy or evidence of a universally safe compression ratio.

Qwen14's generated-tool agreement is 1 throughout. Qwen27's agreement column
is blank: its final answer still requires inspection. The strict reasoning
boundary check passed, but this does not establish compliance with tool-JSON
output. Candidate ranking is distinct from a freely generated tool call.
No reviewed acceptable-tool labels are available, so acceptable-action q metrics
remain blank. Arguments and complete-task success were not evaluated. Five
deletion seeds are intervention replicates, not independent benchmark trials.

## Next steps

Inspect Qwen27's final action and both completed generations' audit records.
Preserve Phi's exclusion in coverage reporting. Resolve the final-action format
before expanding to a predeclared set of contexts, and report completion rates
separately from compression metrics on eligible traces. Summarization, padded
controls and genuine TokenSkip remain pending. Old v1 charts are historical
diagnostics, not the current corrected comparison.
