# RQ4 across models

Decision points scored by every model: 14 (same contexts; each model writes its own reasoning R, so B can differ by model).

## Overview

| model | snapshots | own reasoning picks gold | mean reasoning tokens (after masking) | reasoning hit the token cap |
| --- | --- | --- | --- | --- |
| Qwen3-14B | 14 | 0.50 | 623.07 | 0 |
| Phi-4-reasoning (14B) | 14 | 0.43 | 2920.00 | 4 |
| qwen3.6_27b | 14 | 0.64 | 283.71 | 1 |

## Mean P(ground-truth tool) per condition

| condition | what it tests | Qwen3-14B | Phi-4-reasoning (14B) | qwen3.6_27b |
| --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 0.57 | 0.50 | 0.62 |
| ctx+R | model's own reasoning | 0.50 | 0.39 | 0.64 |
| ctx+H | correct IRMA helper, empty reasoning | 0.66 | 0.62 | 0.64 |
| ctx+H+R | helper + own reasoning | 0.50 | 0.52 | 0.64 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 0.50 | 0.30 | 0.64 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 0.22 | 0.45 | 0.45 |
| ctx+Hwrong | positive control: wrong helper alone | 0.50 | 0.31 | 0.56 |
| ctx+RtoB | positive control: redirected reasoning alone | 0.22 | 0.32 | 0.44 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 0.50 | 0.39 | 0.64 |

## Share of points where the ground-truth tool ranks first

| condition | what it tests | Qwen3-14B | Phi-4-reasoning (14B) | qwen3.6_27b |
| --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 0.57 | 0.57 | 0.64 |
| ctx+R | model's own reasoning | 0.50 | 0.43 | 0.64 |
| ctx+H | correct IRMA helper, empty reasoning | 0.64 | 0.64 | 0.64 |
| ctx+H+R | helper + own reasoning | 0.50 | 0.57 | 0.64 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 0.50 | 0.36 | 0.64 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 0.21 | 0.50 | 0.43 |
| ctx+Hwrong | positive control: wrong helper alone | 0.50 | 0.29 | 0.57 |
| ctx+RtoB | positive control: redirected reasoning alone | 0.21 | 0.43 | 0.43 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 0.50 | 0.43 | 0.64 |

## Key effects: mean change in P(gold) [95% bootstrap CI]

| effect | comparison | Qwen3-14B | Phi-4-reasoning (14B) | qwen3.6_27b |
| --- | --- | --- | --- | --- |
| Own reasoning vs. none | ctx+R − ctx | -0.07 [-0.21, +0.00] | -0.11 [-0.27, +0.02] | +0.02 [-0.01, +0.07] |
| Helper alone (no reasoning) | ctx+H − ctx | +0.09 [+0.00, +0.24] | +0.12 [+0.03, +0.22] | +0.01 [-0.02, +0.06] |
| Helper on top of own reasoning | ctx+H+R − ctx+R | -0.00 [-0.00, +0.00] | +0.13 [+0.03, +0.25] | +0.00 [+0.00, +0.00] |
| Wrong helper on top of own reasoning | ctx+Hwrong+R − ctx+R | -0.00 [-0.00, -0.00] | -0.09 [-0.16, -0.04] | -0.00 [-0.00, +0.00] |
| Last sentence rewritten toward B | ctx+RtoB − ctx+R | -0.28 [-0.50, -0.07] | -0.07 [-0.13, -0.02] | -0.20 [-0.34, -0.07] |

## Conflicts (true conflicts only)

| model | scenario | n | follows reasoning | follows helper | other tool |
| --- | --- | --- | --- | --- | --- |
| Qwen3-14B | Wrong helper vs. correct own reasoning | 7 | 1.00 | 0.00 | 0.00 |
| Qwen3-14B | Correct helper vs. wrong own reasoning | 7 | 0.86 | 0.00 | 0.14 |
| Qwen3-14B | Correct helper vs. redirected reasoning | 7 | 0.57 | 0.43 | 0.00 |
| Phi-4-reasoning (14B) | Wrong helper vs. correct own reasoning | 6 | 0.83 | 0.17 | 0.00 |
| Phi-4-reasoning (14B) | Correct helper vs. wrong own reasoning | 8 | 0.38 | 0.25 | 0.38 |
| Phi-4-reasoning (14B) | Correct helper vs. redirected reasoning | 6 | 0.00 | 1.00 | 0.00 |
| qwen3.6_27b | Wrong helper vs. correct own reasoning | 9 | 1.00 | 0.00 | 0.00 |
| qwen3.6_27b | Correct helper vs. wrong own reasoning | 5 | 1.00 | 0.00 | 0.00 |
| qwen3.6_27b | Correct helper vs. redirected reasoning | 9 | 0.33 | 0.67 | 0.00 |

## Robustness: key effects without reasoning that hit the token cap

| model | snapshots kept | Own reasoning vs. none | Helper alone (no reasoning) | Helper on top of own reasoning | Wrong helper on top of own reasoning | Last sentence rewritten toward B |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen3-14B | 14 | -0.07 | +0.09 | -0.00 | -0.00 | -0.28 |
| Phi-4-reasoning (14B) | 10 | -0.16 | +0.10 | +0.11 | -0.05 | -0.04 |
| qwen3.6_27b | 13 | +0.02 | +0.01 | +0.00 | -0.00 | -0.22 |
