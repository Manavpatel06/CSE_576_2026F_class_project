# RQ2 across model sizes + pass-rate buckets

Same 142 tau airline decision points (`../inputs/tau_decision_points.jsonl`), same pipeline as the 14B run:
greedy thinking traces (1536 cap), tool names masked as `[TOOL]`, sentence-level reveal (backward / forward / random),
screen = no-trace margin <= 8, 12 reveal steps, 1 seed. Customer openers were written by Qwen3-14B and reused for every size.

Reproduce: `scripts/rq2_tau/dl_models.sbatch`, then `sbatch -J rq2_<size> --export=ALL,MODEL=Qwen/Qwen3-<size> scripts/rq2_tau/multi.sbatch`,
then `python scripts/rq2_tau/analyze_multi.py <unmask csvs>`.

## Cross-model (P(gold) renormalised over 14 tools)

| Model | n | none / filler / full | 25% revealed: backward / random / forward | AUC margin back / fwd | backward > forward |
|---|---|---|---|---|---|
| Qwen3-4B | 26 | 0.425 / 0.345 / 0.924 | 0.906 / 0.855 / 0.508 | 6.14 / 2.55 | 23/26 (p=9e-5) |
| Qwen3-8B | 36 | 0.581 / 0.582 / 0.912 | 0.794 / 0.832 / 0.743 | 4.15 / 2.82 | 27/36 (p=0.004) |
| Qwen3-14B | 37 | 0.678 / 0.645 / 0.996 | 0.974 / 0.868 / 0.806 | 8.25 / 4.62 | 32/37 (p=7e-6) |
| Qwen3-32B | 65 | 0.820 / 0.761 / 0.972 | 0.909 / 0.905 / 0.862 | 5.35 / 3.98 | 55/65 (p=1e-8) |

Backward beats forward at every size (sign test on per-point AUC). The early-reveal advantage over random
is large for 4B/14B but gone for 8B/32B, so for those models the decisive content is less concentrated at the end.

## Pass-rate buckets (Qwen3-14B, all points, no margin screen) -> see `../buckets/`

Buckets from Ishita's `airline_buckets_ishita_airline_baseline_think.csv`; 78 points whose trace ends in a tool call.

| Bucket | n | no-trace P(gold) | 25%: backward / forward | backward > forward |
|---|---|---|---|---|
| flaky | 11 | 0.804 | 1.000 / 0.747 | 10/11 |
| mostly_pass | 6 | 0.636 | 0.975 / 0.669 | 5/6 |
| mostly_fail | 61 | 0.876 | 0.965 / 0.915 | 54/61 |

On tasks the model sometimes or usually passes, it is less sure without a trace and leans more on the end of
the trace; on mostly-fail tasks it is already confident with no trace. Small n for flaky/mostly_pass.

## Caveat
Scoring is the cached version (prefix KV cache, then each multi-token name), bf16, sdpa attention.
A full-sequence rescore of the 14B run (see ../fullscore/) changed mean P(gold) by about 0.005 and kept backward > forward at 36/37, so the conclusions hold.
