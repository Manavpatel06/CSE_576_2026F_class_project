# RQ4 results (Phi-4-reasoning (14B)): own reasoning vs. injected helper context

Snapshots: 30 (tasks: 25). Own reasoning picks the ground-truth tool at 43% of snapshots. Truncated reasoning traces: 6.

P(tool) is normalized over the 14 airline tools (tool name only). B is the most likely wrong tool under ctx+R. s = log P(gt) − log P(B).

## Per condition

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 30 | 0.50 | [0.37, 0.63] | 0.57 | 0.27 | 1.75 | 0.00 |
| ctx+R | model's own reasoning | 30 | 0.39 | [0.26, 0.53] | 0.43 | 0.57 | -0.42 | 0.72 |
| ctx+H | correct IRMA helper, empty reasoning | 30 | 0.68 | [0.55, 0.79] | 0.73 | 0.13 | 3.53 | 0.30 |
| ctx+H+R | helper + own reasoning | 30 | 0.56 | [0.41, 0.69] | 0.63 | 0.23 | 2.17 | 0.71 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 30 | 0.30 | [0.18, 0.43] | 0.33 | 0.67 | -1.97 | 1.01 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 30 | 0.51 | [0.36, 0.66] | 0.57 | 0.37 | 1.57 | 0.70 |
| ctx+Hwrong | positive control: wrong helper alone | 30 | 0.33 | [0.23, 0.43] | 0.37 | 0.50 | -0.19 | 0.46 |
| ctx+RtoB | positive control: redirected reasoning alone | 30 | 0.36 | [0.23, 0.50] | 0.40 | 0.53 | -0.55 | 0.75 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 30 | 0.39 | [0.26, 0.53] | 0.43 | 0.53 | -0.24 | 0.73 |

## Paired effects (same snapshots)

| effect | comparison | mean ΔP(gt) | 95% CI | mean Δs |
| --- | --- | --- | --- | --- |
| Own reasoning | ctx+R − ctx | -0.11 | [-0.20, -0.03] | -1.89 |
| Helper alone | ctx+H − ctx | 0.18 | [+0.10, +0.26] | 1.66 |
| Wrong helper alone | ctx+Hwrong − ctx | -0.17 | [-0.24, -0.11] | -2.17 |
| Helper on top of reasoning | ctx+H+R − ctx+R | 0.16 | [+0.09, +0.25] | 1.87 |
| Redirecting the reasoning's conclusion | ctx+RtoB − ctx+R | -0.03 | [-0.07, -0.00] | -0.20 |
| Filler on top of reasoning (control) | ctx+Fill+R − ctx+R | -0.00 | [-0.02, +0.01] | 0.04 |
| Helper vs length-matched filler | ctx+H+R − ctx+Fill+R | 0.17 | [+0.10, +0.25] | 1.83 |

## Conflict outcomes (true conflicts only)

B is the reasoning's own favourite wrong tool, so each scenario keeps only the snapshots where reasoning and helper point at different tools. The last column is the same setup without the helper, for comparison.

| scenario | condition | n | follows reasoning | follows helper | other tool | follows reasoning, no helper |
| --- | --- | --- | --- | --- | --- | --- |
| Wrong helper vs. correct own reasoning | ctx+Hwrong+R | 13 | 0.77 | 0.23 | 0.00 | 1.00 |
| Correct helper vs. wrong own reasoning | ctx+H+R | 17 | 0.41 | 0.35 | 0.24 | 1.00 |
| Correct helper vs. redirected reasoning | ctx+H+RtoB | 13 | 0.00 | 1.00 | 0.00 | 0.08 |

## Why own reasoning picked a 'wrong' tool

| why | n |
| --- | --- |
| reasoning picks a different action | 8 |
| reasoning wants to look something up first | 5 |
| reasoning wants to message the user (no tool yet) | 4 |

| snapshot | ground truth | model picks | why |
| --- | --- | --- | --- |
| t12_a3 | calculate | update_reservation_flights | reasoning wants to message the user (no tool yet) |
| t23_a0 | cancel_reservation | get_user_details | reasoning wants to look something up first |
| t41_a4 | get_reservation_details | book_reservation | reasoning picks a different action |
| t30_a1 | search_direct_flight | update_reservation_flights | reasoning picks a different action |
| t13_a0 | transfer_to_human_agents | get_reservation_details | reasoning wants to look something up first |
| t14_a0 | cancel_reservation | get_user_details | reasoning wants to look something up first |
| t4_a5 | get_reservation_details | transfer_to_human_agents | reasoning wants to message the user (no tool yet) |
| t27_a0 | get_user_details | get_reservation_details | reasoning wants to message the user (no tool yet) |
| t44_a15 | search_direct_flight | list_all_airports | reasoning wants to message the user (no tool yet) |
| t12_a4 | update_reservation_baggages | update_reservation_flights | reasoning picks a different action |
| t35_a0 | book_reservation | transfer_to_human_agents | reasoning picks a different action |
| t19_a0 | cancel_reservation | get_reservation_details | reasoning wants to look something up first |
| t43_a0 | get_user_details | book_reservation | reasoning picks a different action |
| t9_a0 | search_direct_flight | book_reservation | reasoning picks a different action |
| t42_a8 | cancel_reservation | update_reservation_flights | reasoning picks a different action |
| t48_a0 | get_reservation_details | send_certificate | reasoning picks a different action |
| t1_a0 | get_user_details | get_reservation_details | reasoning wants to look something up first |

## Subset: own reasoning correct (n=13)

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 13 | 0.81 | [0.71, 0.89] | 0.92 | 0.00 | 3.13 | 0.00 |
| ctx+R | model's own reasoning | 13 | 0.81 | [0.72, 0.90] | 1.00 | 0.00 | 2.76 | 0.28 |
| ctx+H | correct IRMA helper, empty reasoning | 13 | 0.92 | [0.89, 0.94] | 1.00 | 0.00 | 3.88 | 0.14 |
| ctx+H+R | helper + own reasoning | 13 | 0.91 | [0.85, 0.96] | 1.00 | 0.00 | 4.38 | 0.29 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 13 | 0.64 | [0.49, 0.78] | 0.77 | 0.23 | 1.69 | 0.73 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 13 | 0.88 | [0.78, 0.95] | 1.00 | 0.00 | 3.53 | 0.37 |
| ctx+Hwrong | positive control: wrong helper alone | 13 | 0.50 | [0.40, 0.61] | 0.54 | 0.38 | 0.41 | 0.65 |
| ctx+RtoB | positive control: redirected reasoning alone | 13 | 0.76 | [0.63, 0.87] | 0.92 | 0.08 | 2.02 | 0.42 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 13 | 0.80 | [0.70, 0.89] | 1.00 | 0.00 | 3.04 | 0.34 |

## Subset: own reasoning wrong (n=17)

| condition | what it tests | n | mean P(gt) | 95% CI | top-1 = gt | top-1 = B | median s=logP(gt)-logP(B) | mean KL vs ctx |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ctx | context only, empty reasoning | 17 | 0.26 | [0.14, 0.40] | 0.29 | 0.47 | -0.68 | 0.00 |
| ctx+R | model's own reasoning | 17 | 0.07 | [0.04, 0.11] | 0.00 | 1.00 | -1.93 | 1.05 |
| ctx+H | correct IRMA helper, empty reasoning | 17 | 0.49 | [0.33, 0.65] | 0.53 | 0.24 | 2.44 | 0.42 |
| ctx+H+R | helper + own reasoning | 17 | 0.29 | [0.14, 0.45] | 0.35 | 0.41 | -1.38 | 1.03 |
| ctx+Hwrong+R | conflict: helper suggests B, reasoning intact | 17 | 0.03 | [0.02, 0.05] | 0.00 | 1.00 | -3.07 | 1.23 |
| ctx+H+RtoB | conflict: reasoning ends pointing to B, helper suggests A | 17 | 0.23 | [0.09, 0.40] | 0.24 | 0.65 | -1.61 | 0.94 |
| ctx+Hwrong | positive control: wrong helper alone | 17 | 0.19 | [0.07, 0.33] | 0.24 | 0.59 | -2.94 | 0.32 |
| ctx+RtoB | positive control: redirected reasoning alone | 17 | 0.05 | [0.03, 0.08] | 0.00 | 0.88 | -2.85 | 1.00 |
| ctx+Fill+R | length-matched neutral filler instead of helper | 17 | 0.07 | [0.04, 0.11] | 0.00 | 0.94 | -1.87 | 1.02 |
