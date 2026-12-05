# RQ4 results (GPT-OSS-20B): own reasoning vs. injected helper context

Snapshots: 30 (tasks: 25). Own reasoning picks the ground-truth tool at 47% of snapshots. Truncated reasoning traces: 0.

P(tool) is normalized over the 14 airline tools (tool name only). B is the most likely wrong tool under ctx+R. s = log P(gt) − log P(B).

## Per condition

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 30 | 0.60 | [0.44, 0.75] | 0.63 | 0.07 | 4.96 | 0.00 |
| ctx+R | model's own reasoning | 30 | 0.45 | [0.28, 0.62] | 0.47 | 0.53 | -2.15 | 4.08 |
| ctx+H | correct IRMA helper, empty reasoning | 30 | 0.75 | [0.60, 0.89] | 0.73 | 0.13 | 8.50 | 1.04 |
| ctx+H+R | helper + own reasoning | 30 | 0.51 | [0.33, 0.67] | 0.50 | 0.43 | 1.83 | 3.79 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 30 | 0.40 | [0.23, 0.57] | 0.40 | 0.60 | -4.58 | 4.57 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 30 | 0.27 | [0.13, 0.43] | 0.27 | 0.73 | -8.59 | 5.28 |
| ctx+Hwrong | positive control: wrong helper alone | 30 | 0.28 | [0.14, 0.43] | 0.30 | 0.67 | -6.38 | 4.10 |
| ctx+RtoB | positive control: redirected reasoning alone | 30 | 0.21 | [0.08, 0.34] | 0.20 | 0.77 | -8.84 | 5.70 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 30 | 0.45 | [0.28, 0.62] | 0.47 | 0.47 | -1.67 | 4.11 |

## Paired effects (same snapshots)

| effect | comparison | mean ΔP(gt) | 95% CI | mean Δs |
| --- | --- | --- | --- | --- |
| Own reasoning | ctx+R − ctx | -0.15 | [-0.36, +0.06] | -7.89 |
| Helper alone | ctx+H − ctx | 0.16 | [+0.04, +0.29] | 2.74 |
| Wrong helper alone | ctx+Hwrong − ctx | -0.32 | [-0.47, -0.18] | -11.68 |
| Helper on top of reasoning | ctx+H+R − ctx+R | 0.06 | [+0.01, +0.13] | 3.12 |
| Redirecting the reasoning's conclusion | ctx+RtoB − ctx+R | -0.24 | [-0.39, -0.11] | -6.65 |
| Filler on top of reasoning (control) | ctx+Fill+R − ctx+R | -0.00 | [-0.02, +0.01] | 0.27 |
| Helper vs length-matched filler | ctx+H+R − ctx+Fill+R | 0.06 | [+0.00, +0.13] | 2.85 |

## Conflict outcomes (true conflicts only)

B is the reasoning's own favourite wrong tool, so each scenario keeps only the snapshots where reasoning and helper point at different tools. The last column is the same setup without the helper, for comparison.

| scenario | condition | n | follows reasoning | follows helper | other tool | follows reasoning, no helper |
| --- | --- | --- | --- | --- | --- | --- |
| Wrong helper vs. correct own reasoning | ctx+Hwrong+R | 14 | 0.86 | 0.14 | 0.00 | 1.00 |
| Correct helper vs. wrong own reasoning | ctx+H+R | 16 | 0.81 | 0.06 | 0.12 | 1.00 |
| Correct helper vs. redirected reasoning | ctx+H+RtoB | 14 | 0.50 | 0.50 | 0.00 | 0.57 |

## Why own reasoning picked a 'wrong' tool

| why | n |
| --- | --- |
| reasoning picks a different action | 1 |
| reasoning wants to look something up first | 9 |
| reasoning wants to message the user (no tool yet) | 6 |

| snapshot | ground truth | model picks | why |
| --- | --- | --- | --- |
| t14_a1 | book_reservation | get_user_details | reasoning wants to look something up first |
| t12_a3 | calculate | update_reservation_flights | reasoning wants to message the user (no tool yet) |
| t23_a0 | cancel_reservation | get_user_details | reasoning wants to message the user (no tool yet) |
| t30_a1 | search_direct_flight | get_flight_status | reasoning wants to message the user (no tool yet) |
| t21_a1 | update_reservation_baggages | get_user_details | reasoning wants to look something up first |
| t22_a1 | update_reservation_passengers | get_user_details | reasoning wants to look something up first |
| t23_a3 | book_reservation | get_user_details | reasoning wants to message the user (no tool yet) |
| t14_a0 | cancel_reservation | get_user_details | reasoning wants to look something up first |
| t12_a4 | update_reservation_baggages | update_reservation_flights | reasoning picks a different action |
| t33_a3 | update_reservation_flights | search_direct_flight | reasoning wants to look something up first |
| t35_a0 | book_reservation | get_user_details | reasoning wants to look something up first |
| t19_a0 | cancel_reservation | get_user_details | reasoning wants to look something up first |
| t43_a0 | get_user_details | send_certificate | reasoning wants to message the user (no tool yet) |
| t9_a0 | search_direct_flight | get_reservation_details | reasoning wants to message the user (no tool yet) |
| t16_a0 | update_reservation_flights | get_user_details | reasoning wants to look something up first |
| t20_a0 | book_reservation | search_direct_flight | reasoning wants to look something up first |

## Subset: own reasoning correct (n=14)

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 14 | 0.67 | [0.45, 0.87] | 0.71 | 0.07 | 6.65 | 0.00 |
| ctx+R | model's own reasoning | 14 | 0.96 | [0.89, 1.00] | 1.00 | 0.00 | 9.76 | 1.47 |
| ctx+H | correct IRMA helper, empty reasoning | 14 | 0.93 | [0.79, 1.00] | 0.93 | 0.00 | 10.89 | 1.15 |
| ctx+H+R | helper + own reasoning | 14 | 0.99 | [0.96, 1.00] | 1.00 | 0.00 | 12.32 | 1.28 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 14 | 0.85 | [0.66, 1.00] | 0.86 | 0.14 | 8.67 | 2.44 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 14 | 0.51 | [0.26, 0.74] | 0.50 | 0.50 | 0.04 | 4.41 |
| ctx+Hwrong | positive control: wrong helper alone | 14 | 0.50 | [0.27, 0.72] | 0.57 | 0.36 | 1.21 | 2.75 |
| ctx+RtoB | positive control: redirected reasoning alone | 14 | 0.43 | [0.19, 0.67] | 0.43 | 0.57 | -2.46 | 4.75 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 14 | 0.95 | [0.87, 1.00] | 1.00 | 0.00 | 9.14 | 1.53 |

## Subset: own reasoning wrong (n=16)

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 16 | 0.54 | [0.32, 0.76] | 0.56 | 0.06 | 4.88 | 0.00 |
| ctx+R | model's own reasoning | 16 | 0.01 | [0.00, 0.02] | 0.00 | 1.00 | -13.19 | 6.36 |
| ctx+H | correct IRMA helper, empty reasoning | 16 | 0.60 | [0.39, 0.80] | 0.56 | 0.25 | 4.25 | 0.94 |
| ctx+H+R | helper + own reasoning | 16 | 0.09 | [0.00, 0.23] | 0.06 | 0.81 | -11.99 | 5.99 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 16 | 0.00 | [0.00, 0.00] | 0.00 | 1.00 | -15.41 | 6.44 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 16 | 0.06 | [0.00, 0.19] | 0.06 | 0.94 | -16.28 | 6.04 |
| ctx+Hwrong | positive control: wrong helper alone | 16 | 0.09 | [0.00, 0.24] | 0.06 | 0.94 | -11.52 | 5.28 |
| ctx+RtoB | positive control: redirected reasoning alone | 16 | 0.01 | [0.00, 0.03] | 0.00 | 0.94 | -16.79 | 6.53 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 16 | 0.01 | [0.00, 0.03] | 0.00 | 0.88 | -13.31 | 6.37 |
