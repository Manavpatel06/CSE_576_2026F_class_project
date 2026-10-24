# RQ4 results: own reasoning vs. injected helper context

Snapshots: 30 (tasks: 25). Own reasoning picks the ground-truth tool at 57% of snapshots. Truncated reasoning traces: 1.

P(tool) is normalized over the 14 airline tools (tool name only). B is the most likely wrong tool under ctx+R. s = log P(gt) − log P(B).

## Per condition

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 30 | 0.65 | [0.48, 0.81] | 0.63 | 0.13 | 10.81 | 0.00 |
| ctx+R | model's own reasoning | 30 | 0.57 | [0.40, 0.73] | 0.57 | 0.43 | 7.13 | 3.74 |
| ctx+H | correct IRMA helper, empty reasoning | 30 | 0.77 | [0.61, 0.91] | 0.77 | 0.10 | 13.27 | 1.03 |
| ctx+H+R | helper + own reasoning | 30 | 0.57 | [0.40, 0.73] | 0.57 | 0.40 | 8.36 | 3.71 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 30 | 0.57 | [0.40, 0.73] | 0.57 | 0.40 | 5.38 | 3.71 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 30 | 0.35 | [0.18, 0.51] | 0.33 | 0.67 | -8.82 | 6.65 |
| ctx+Hwrong | positive control: wrong helper alone | 30 | 0.51 | [0.33, 0.68] | 0.50 | 0.47 | 1.25 | 3.35 |
| ctx+RtoB | positive control: redirected reasoning alone | 30 | 0.33 | [0.17, 0.49] | 0.33 | 0.67 | -8.28 | 6.89 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 30 | 0.57 | [0.40, 0.73] | 0.57 | 0.40 | 6.00 | 3.72 |

## Paired effects (same snapshots)

| effect | comparison | mean ΔP(gt) | 95% CI | mean Δs |
| --- | --- | --- | --- | --- |
| Own reasoning | ctx+R − ctx | -0.08 | [-0.21, +0.04] | -5.13 |
| Helper alone | ctx+H − ctx | 0.13 | [+0.03, +0.25] | 5.16 |
| Helper on top of reasoning | ctx+H+R − ctx+R | 0.00 | [-0.00, +0.00] | 1.27 |
| Filler on top of reasoning (control) | ctx+Fill+R − ctx+R | -0.00 | [-0.00, +0.00] | 0.05 |
| Helper vs length-matched filler | ctx+H+R − ctx+Fill+R | 0.00 | [-0.00, +0.00] | 1.23 |

## Conflict outcomes

| condition | follows reasoning | follows helper | other tool | n |
| --- | --- | --- | --- | --- |
| ctx+Hwrong+R | 0.57 | 0.40 | 0.03 | 30 |
| ctx+H+RtoB | 0.67 | 0.33 | 0.00 | 30 |

## Subset: own reasoning correct (n=17)

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 17 | 0.94 | [0.83, 1.00] | 0.94 | 0.00 | 11.87 | 0.00 |
| ctx+R | model's own reasoning | 17 | 1.00 | [1.00, 1.00] | 1.00 | 0.00 | 11.88 | 0.19 |
| ctx+H | correct IRMA helper, empty reasoning | 17 | 1.00 | [1.00, 1.00] | 1.00 | 0.00 | 15.63 | 0.18 |
| ctx+H+R | helper + own reasoning | 17 | 1.00 | [1.00, 1.00] | 1.00 | 0.00 | 11.75 | 0.19 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 17 | 1.00 | [1.00, 1.00] | 1.00 | 0.00 | 8.75 | 0.19 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 17 | 0.61 | [0.38, 0.82] | 0.59 | 0.41 | 3.38 | 5.29 |
| ctx+Hwrong | positive control: wrong helper alone | 17 | 0.78 | [0.59, 0.94] | 0.76 | 0.24 | 9.38 | 2.05 |
| ctx+RtoB | positive control: redirected reasoning alone | 17 | 0.57 | [0.34, 0.79] | 0.59 | 0.41 | 4.50 | 5.71 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 17 | 1.00 | [0.99, 1.00] | 1.00 | 0.00 | 11.62 | 0.21 |

## Subset: own reasoning wrong (n=13)

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 13 | 0.26 | [0.06, 0.49] | 0.23 | 0.31 | -2.38 | 0.00 |
| ctx+R | model's own reasoning | 13 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -11.50 | 8.39 |
| ctx+H | correct IRMA helper, empty reasoning | 13 | 0.48 | [0.23, 0.72] | 0.46 | 0.23 | 10.25 | 2.15 |
| ctx+H+R | helper + own reasoning | 13 | 0.00 | [0.00, 0.00] | 0.00 | 0.92 | -11.25 | 8.31 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 13 | 0.00 | [0.00, 0.00] | 0.00 | 0.92 | -12.50 | 8.31 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 13 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -12.75 | 8.42 |
| ctx+Hwrong | positive control: wrong helper alone | 13 | 0.15 | [0.00, 0.38] | 0.15 | 0.77 | -14.87 | 5.05 |
| ctx+RtoB | positive control: redirected reasoning alone | 13 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -14.62 | 8.44 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 13 | 0.00 | [0.00, 0.00] | 0.00 | 0.92 | -12.12 | 8.30 |
