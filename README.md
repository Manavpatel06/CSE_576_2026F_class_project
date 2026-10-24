# CSE 576: Causal attribution of decisions in language agents

## Punarva's RQ3: trace compression

**Question:** How much reasoning can be removed while preserving the next-tool
decision? Branch: `punarva/rq3-trace-compression`.

**Status — October 23, 2026 (Arizona):** initial implementation and CPU validation
are complete; airline inputs have been rebuilt on Sol. Model-environment and
tokenizer preparation job **66431579** is submitted, with its outcome pending.
**No RQ3 GPU compression results are available yet.**

### Completed and evidenced

| Work | Evidence |
| --- | --- |
| Publish implementation | Commit `933a00b` pushed to this branch; cloned successfully on Sol |
| Software checks | 27 local tests passed; Sol test job `66430727` completed with exit `0:0` |
| Verify pinned benchmark | Job `66431416`: `RQ3_BENCHMARK_READY`; 45 data files verified; airline has 50 base tasks and 14 tools |
| Rebuild snapshots, tools and policy | Job `66431499`: 43 tasks with gold actions, 142 decision points |
| Construct chat points from cached customer messages | Job `66431528`: 142 points; all 81 saved traces matched by ID and gold tool; 37 successful traces |

These counts are transcribed from Punarva's Sol terminal outputs. See the
[job record](reports/rq3-sol-progress.json) for evidence limits. Generated inputs
and raw logs remain on Sol; this branch tracks code, instructions and status.

### Implemented comparison

Target model: **Qwen/Qwen3-14B**, following the team's updated setup. The initial
analysis selects Manav's 37 successful saved traces. It compares half- and
quarter-length trace-token budgets using beginning truncation, end truncation,
five seeded random deletions, and separately generated summaries. Original and
empty-trace controls, natural-length and filler-padded conditions, and controls
matched to summaries' actual lengths are implemented.

Scoring preserves the source's tool-name-plus-closing-quote candidate sequences
over 14 airline tools. Metrics include gold-tool probability, top-tool agreement
and distribution changes. Acceptable-tool probability needs reviewed labels.
Tool arguments are not evaluated. TokenSkip remains pending a compatible genuine
implementation/checkpoint. Implemented methods have not yet produced GPU results.

### Provenance and remaining validation

- Benchmark: `sierra-research/tau2-bench` at
  `4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699` (package 1.0.1).
- RQ2 reference: Manav's branch at
  `d05908538a537c61e7c21e0d5fe820eb5facd55e`.
- His branch lacks the generated points/tools/policy. We rebuilt them using the
  pinned benchmark, his snapshot script, cached openers and message-construction
  logic. These are **reconstructed inputs**; matching IDs and gold tools does
  not establish byte-for-byte parity with his historical inputs.
- His sanitizer removes tool names and space/hyphen variants; identifiers and
  argument mentions remain. His historical model revision is unrecorded in the
  inspected outputs. Numerical scorer parity remains pending.
- Next: inspect job `66431579`, validate tokenized inputs, run a one-point GPU
  smoke test and baseline checks, then compression comparisons and graphs.

### Navigation

- [Current step and commands](START_HERE_RQ3.md)
- [Methods, scoring and experiment instructions](rq3/README.md)
- [Sol and GitHub setup](SOL_GITHUB_SETUP.md)
- [Meeting update](RQ3_MEETING_UPDATE.md)
- [Pinned benchmark setup](SETUP.md)

Progress and the README must be committed and pushed before meetings so
Venkatesh can review them. Keep submitted jobs, implemented methods and completed
experiments clearly distinguished.
