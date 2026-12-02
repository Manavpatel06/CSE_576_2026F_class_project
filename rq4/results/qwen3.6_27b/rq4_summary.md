# RQ4 results (Qwen3.6-27B): own reasoning vs. injected helper context

Snapshots: 30 (tasks: 25). Own reasoning picks the ground-truth tool at 63% of snapshots. Truncated reasoning traces: 2.

P(tool) is normalized over the 14 airline tools (tool name only). B is the most likely wrong tool under ctx+R. s = log P(gt) − log P(B).

## Per condition

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 30 | 0.73 | [0.57, 0.87] | 0.73 | 0.20 | 7.29 | 0.00 |
| ctx+R | model's own reasoning | 30 | 0.63 | [0.46, 0.80] | 0.63 | 0.37 | 6.41 | 0.99 |
| ctx+H | correct IRMA helper, empty reasoning | 30 | 0.74 | [0.58, 0.88] | 0.73 | 0.23 | 7.70 | 0.05 |
| ctx+H+R | helper + own reasoning | 30 | 0.63 | [0.47, 0.80] | 0.63 | 0.37 | 6.57 | 0.97 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 30 | 0.63 | [0.46, 0.80] | 0.63 | 0.37 | 5.81 | 0.97 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 30 | 0.50 | [0.35, 0.66] | 0.53 | 0.47 | 0.94 | 1.77 |
| ctx+Hwrong | positive control: wrong helper alone | 30 | 0.59 | [0.42, 0.75] | 0.60 | 0.40 | 2.63 | 0.92 |
| ctx+RtoB | positive control: redirected reasoning alone | 30 | 0.50 | [0.35, 0.65] | 0.53 | 0.47 | 0.94 | 1.78 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 30 | 0.63 | [0.46, 0.80] | 0.63 | 0.37 | 6.39 | 0.97 |

## Paired effects (same snapshots)

| effect | comparison | mean ΔP(gt) | 95% CI | mean Δs |
| --- | --- | --- | --- | --- |
| Own reasoning | ctx+R − ctx | -0.10 | [-0.22, -0.00] | -3.64 |
| Helper alone | ctx+H − ctx | 0.01 | [-0.01, +0.04] | 0.88 |
| Wrong helper alone | ctx+Hwrong − ctx | -0.14 | [-0.25, -0.04] | -3.66 |
| Helper on top of reasoning | ctx+H+R − ctx+R | 0.00 | [+0.00, +0.00] | 0.53 |
| Redirecting the reasoning's conclusion | ctx+RtoB − ctx+R | -0.13 | [-0.21, -0.07] | -3.44 |
| Filler on top of reasoning (control) | ctx+Fill+R − ctx+R | 0.00 | [-0.00, +0.00] | 0.16 |
| Helper vs length-matched filler | ctx+H+R − ctx+Fill+R | 0.00 | [+0.00, +0.00] | 0.37 |

## Conflict outcomes (true conflicts only)

B is the reasoning's own favourite wrong tool, so each scenario keeps only the snapshots where reasoning and helper point at different tools. The last column is the same setup without the helper, for comparison.

| scenario | condition | n | follows reasoning | follows helper | other tool | follows reasoning, no helper |
| --- | --- | --- | --- | --- | --- | --- |
| Wrong helper vs. correct own reasoning | ctx+Hwrong+R | 19 | 1.00 | 0.00 | 0.00 | 1.00 |
| Correct helper vs. wrong own reasoning | ctx+H+R | 11 | 1.00 | 0.00 | 0.00 | 1.00 |
| Correct helper vs. redirected reasoning | ctx+H+RtoB | 19 | 0.16 | 0.84 | 0.00 | 0.16 |

## Why own reasoning picked a 'wrong' tool

| why | n |
| --- | --- |
| reasoning picks a different action | 1 |
| reasoning wants to look something up first | 9 |
| reasoning wants to message the user (no tool yet) | 1 |

| snapshot | ground truth | model picks | why |
| --- | --- | --- | --- |
| t12_a3 | calculate | get_user_details | reasoning wants to look something up first |
| t23_a0 | cancel_reservation | get_user_details | reasoning wants to look something up first |
| t30_a1 | search_direct_flight | get_user_details | reasoning wants to message the user (no tool yet) |
| t13_a0 | transfer_to_human_agents | get_reservation_details | reasoning wants to look something up first |
| t14_a0 | cancel_reservation | get_user_details | reasoning wants to look something up first |
| t12_a4 | update_reservation_baggages | update_reservation_flights | reasoning picks a different action |
| t35_a0 | book_reservation | get_user_details | reasoning wants to look something up first |
| t19_a0 | cancel_reservation | get_reservation_details | reasoning wants to look something up first |
| t9_a0 | search_direct_flight | get_user_details | reasoning wants to look something up first |
| t16_a0 | update_reservation_flights | get_user_details | reasoning wants to look something up first |
| t20_a0 | book_reservation | get_user_details | reasoning wants to look something up first |

## Subset: own reasoning correct (n=19)

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 19 | 0.97 | [0.93, 1.00] | 1.00 | 0.00 | 8.75 | 0.00 |
| ctx+R | model's own reasoning | 19 | 1.00 | [0.99, 1.00] | 1.00 | 0.00 | 9.51 | 0.04 |
| ctx+H | correct IRMA helper, empty reasoning | 19 | 0.99 | [0.98, 1.00] | 1.00 | 0.00 | 9.76 | 0.03 |
| ctx+H+R | helper + own reasoning | 19 | 1.00 | [0.99, 1.00] | 1.00 | 0.00 | 9.75 | 0.04 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 19 | 0.99 | [0.99, 1.00] | 1.00 | 0.00 | 8.88 | 0.05 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 19 | 0.79 | [0.68, 0.89] | 0.84 | 0.16 | 2.13 | 1.29 |
| ctx+Hwrong | positive control: wrong helper alone | 19 | 0.90 | [0.78, 0.98] | 0.95 | 0.05 | 6.62 | 0.40 |
| ctx+RtoB | positive control: redirected reasoning alone | 19 | 0.78 | [0.67, 0.87] | 0.84 | 0.16 | 1.98 | 1.36 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 19 | 1.00 | [0.99, 1.00] | 1.00 | 0.00 | 9.63 | 0.04 |

## Subset: own reasoning wrong (n=11)

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 11 | 0.31 | [0.09, 0.58] | 0.27 | 0.55 | -7.64 | 0.00 |
| ctx+R | model's own reasoning | 11 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -12.06 | 2.63 |
| ctx+H | correct IRMA helper, empty reasoning | 11 | 0.31 | [0.09, 0.58] | 0.27 | 0.64 | -5.90 | 0.08 |
| ctx+H+R | helper + own reasoning | 11 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -11.52 | 2.58 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 11 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -11.95 | 2.55 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 11 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -8.49 | 2.59 |
| ctx+Hwrong | positive control: wrong helper alone | 11 | 0.05 | [0.00, 0.14] | 0.00 | 1.00 | -8.30 | 1.80 |
| ctx+RtoB | positive control: redirected reasoning alone | 11 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -8.78 | 2.49 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 11 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -11.18 | 2.59 |
