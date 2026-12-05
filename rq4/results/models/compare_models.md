# RQ4 across models

Decision points scored by every model: 30 (same contexts; each model writes its own reasoning R, so B can differ by model).

## Overview

| model | snapshots | own reasoning picks gold | mean reasoning tokens (after masking) | reasoning hit the token cap |
| --- | --- | --- | --- | --- |
| Qwen3-14B | 30 | 0.57 | 658.97 | 1 |
| Qwen3.6-27B | 30 | 0.63 | 336.97 | 2 |
| Phi-4-reasoning (14B) | 30 | 0.43 | 2588.30 | 6 |
| GPT-OSS-20B | 30 | 0.47 | 390.77 | 0 |

## Mean P(ground-truth tool) per condition

| condition | what it tests | Qwen3-14B | Qwen3.6-27B | Phi-4-reasoning (14B) | GPT-OSS-20B |
| --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 0.65 | 0.73 | 0.50 | 0.60 |
| ctx+R | model's own reasoning | 0.57 | 0.63 | 0.39 | 0.45 |
| ctx+H | correct IRMA helper, empty reasoning | 0.77 | 0.74 | 0.68 | 0.75 |
| ctx+H+R | helper + own reasoning | 0.57 | 0.63 | 0.56 | 0.51 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 0.57 | 0.63 | 0.30 | 0.40 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 0.35 | 0.50 | 0.51 | 0.27 |
| ctx+Hwrong | positive control: wrong helper alone | 0.51 | 0.59 | 0.33 | 0.28 |
| ctx+RtoB | positive control: redirected reasoning alone | 0.33 | 0.50 | 0.36 | 0.21 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 0.57 | 0.63 | 0.39 | 0.45 |

## Share of points where the ground-truth tool ranks first

| condition | what it tests | Qwen3-14B | Qwen3.6-27B | Phi-4-reasoning (14B) | GPT-OSS-20B |
| --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 0.63 | 0.73 | 0.57 | 0.63 |
| ctx+R | model's own reasoning | 0.57 | 0.63 | 0.43 | 0.47 |
| ctx+H | correct IRMA helper, empty reasoning | 0.77 | 0.73 | 0.73 | 0.73 |
| ctx+H+R | helper + own reasoning | 0.57 | 0.63 | 0.63 | 0.50 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 0.57 | 0.63 | 0.33 | 0.40 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 0.33 | 0.53 | 0.57 | 0.27 |
| ctx+Hwrong | positive control: wrong helper alone | 0.50 | 0.60 | 0.37 | 0.30 |
| ctx+RtoB | positive control: redirected reasoning alone | 0.33 | 0.53 | 0.40 | 0.20 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 0.57 | 0.63 | 0.43 | 0.47 |

## Key effects: mean change in P(gold) [95% bootstrap CI]

| effect | comparison | Qwen3-14B | Qwen3.6-27B | Phi-4-reasoning (14B) | GPT-OSS-20B |
| --- | --- | --- | --- | --- | --- |
| Own reasoning vs. none | ctx+R − ctx | -0.08 [-0.21, +0.04] | -0.10 [-0.22, -0.00] | -0.11 [-0.20, -0.03] | -0.15 [-0.36, +0.06] |
| Helper alone (no reasoning) | ctx+H − ctx | +0.13 [+0.03, +0.25] | +0.01 [-0.01, +0.04] | +0.18 [+0.10, +0.26] | +0.16 [+0.04, +0.29] |
| Helper on top of own reasoning | ctx+H+R − ctx+R | +0.00 [-0.00, +0.00] | +0.00 [+0.00, +0.00] | +0.16 [+0.09, +0.25] | +0.06 [+0.01, +0.13] |
| Wrong helper on top of own reasoning | ctx+Hwrong+R − ctx+R | -0.00 [-0.00, +0.00] | -0.00 [-0.00, +0.00] | -0.09 [-0.16, -0.04] | -0.05 [-0.12, -0.00] |
| Last sentence rewritten toward B | ctx+RtoB − ctx+R | -0.24 [-0.39, -0.10] | -0.13 [-0.21, -0.07] | -0.03 [-0.07, -0.00] | -0.24 [-0.39, -0.11] |

## Conflicts (true conflicts only)

| model | scenario | n | follows reasoning | follows helper | other tool |
| --- | --- | --- | --- | --- | --- |
| Qwen3-14B | Wrong helper vs. correct own reasoning | 17 | 1.00 | 0.00 | 0.00 |
| Qwen3-14B | Correct helper vs. wrong own reasoning | 13 | 0.92 | 0.00 | 0.08 |
| Qwen3-14B | Correct helper vs. redirected reasoning | 17 | 0.41 | 0.59 | 0.00 |
| Qwen3.6-27B | Wrong helper vs. correct own reasoning | 19 | 1.00 | 0.00 | 0.00 |
| Qwen3.6-27B | Correct helper vs. wrong own reasoning | 11 | 1.00 | 0.00 | 0.00 |
| Qwen3.6-27B | Correct helper vs. redirected reasoning | 19 | 0.16 | 0.84 | 0.00 |
| Phi-4-reasoning (14B) | Wrong helper vs. correct own reasoning | 13 | 0.77 | 0.23 | 0.00 |
| Phi-4-reasoning (14B) | Correct helper vs. wrong own reasoning | 17 | 0.41 | 0.35 | 0.24 |
| Phi-4-reasoning (14B) | Correct helper vs. redirected reasoning | 13 | 0.00 | 1.00 | 0.00 |
| GPT-OSS-20B | Wrong helper vs. correct own reasoning | 14 | 0.86 | 0.14 | 0.00 |
| GPT-OSS-20B | Correct helper vs. wrong own reasoning | 16 | 0.81 | 0.06 | 0.12 |
| GPT-OSS-20B | Correct helper vs. redirected reasoning | 14 | 0.50 | 0.50 | 0.00 |

## Robustness: key effects without reasoning that hit the token cap

| model | snapshots kept | Own reasoning vs. none | Helper alone (no reasoning) | Helper on top of own reasoning | Wrong helper on top of own reasoning | Last sentence rewritten toward B |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen3-14B | 29 | -0.05 | +0.13 | +0.00 | -0.00 | -0.25 |
| Qwen3.6-27B | 28 | -0.10 | +0.01 | +0.00 | -0.00 | -0.13 |
| Phi-4-reasoning (14B) | 24 | -0.11 | +0.16 | +0.17 | -0.09 | -0.02 |
| GPT-OSS-20B | 30 | -0.15 | +0.16 | +0.06 | -0.05 | -0.24 |
