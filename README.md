# CSE 576: Causal attribution of decisions in language agents

## Punarva's RQ3: trace compression

**Question:** How much reasoning can be removed while preserving the next-tool
decision? Branch: `punarva/rq3-trace-compression`.

**Status — October 30, 2026 (Arizona):** initial implementation and CPU validation
are complete; airline inputs have been rebuilt on Sol. Preparation job
**66431579 completed successfully**: 37 tokenized snapshots from 23 tasks
validated. GPU smoke job **66438744 passed**: one snapshot evaluated in five
conditions on an A100 80GB and completed with exit 0:0. The full 37-snapshot
control job **66440685 is submitted; its outcome has not been checked**.
Manual work is paused while that job can continue. No full-run compression
findings are available yet.

### Completed and evidenced

| Work | Evidence |
| --- | --- |
| Publish implementation | Commit `933a00b` pushed to this branch; cloned successfully on Sol |
| Software checks | 27 local tests passed; Sol test job `66430727` completed with exit `0:0` |
| Verify pinned benchmark | Job `66431416`: `RQ3_BENCHMARK_READY`; 45 data files verified; airline has 50 base tasks and 14 tools |
| Rebuild snapshots, tools and policy | Job `66431499`: 43 tasks with gold actions, 142 decision points |
| Construct chat points from cached customer messages | Job `66431528`: 142 points; all 81 saved traces matched by ID and gold tool; 37 successful traces |
| Prepare model environment and tokenizer inputs | Job `66431579`: `RQ3_INPUTS_READY`; 37 snapshots from 23 tasks validated; no inference |
| GPU execution smoke test | Job `66438744`: `RQ3_GPU_SMOKE_PASSED`; one snapshot, five conditions; A100-SXM4-80GB; `COMPLETED 0:0` |
| Full deletion controls | Job `66440685` submitted; outcome pending; 1,184 condition rows expected across 37 snapshots |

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
implementation/checkpoint. The smoke run verifies execution; broader method comparisons remain pending.

### Provenance and remaining validation

- Benchmark: `sierra-research/tau2-bench` at
  `4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699` (package 1.0.1).
- Initial RQ2 source: `d05908538a537c61e7c21e0d5fe820eb5facd55e`.
  Manav's original-input release is `3e821dc2417cccf44c87958a9aaf69fb2ccb13c8`.
- **All six published MD5 checksums pass locally.** Reconstructing chat points
  from his original snapshots and cached openers equals his parsed original
  points: 142 points, 81 saved traces, 37 successful traces across 23 tasks.
  Our actual rebuilt Sol files still need comparison. See
  [the original-input audit](reports/rq3-rq2-original-input-audit.json).
- His exact Qwen3-14B revision is `40c069824f4251a91eefaf281ebe4c544efd3e18` (bf16).
  His reported Transformers version is **5.20.2**, versus our **4.51.3**.
  Our saved revision and numerical scorer agreement remain unchecked.
- His sanitizer removes tool names and space/hyphen variants; identifiers and
  argument mentions remain. Parsed JSON equivalence is not prompt-token parity.
- Our smoke environment: Torch 2.14.1+cu130, Transformers 4.51.3, Accelerate
  1.15.0; CUDA execution passed on an A100-SXM4-80GB with driver 615.71.09.
- Full-control job `66440685` is submitted, outcome not yet inspected. Next:
  compare actual Sol file hashes/model revision and inspect results/graphs.
  Five deletion seeds are not independent model trials. Summaries and TokenSkip
  remain later work. No new GPU run was submitted during this audit.

### Navigation

- [Current step and commands](START_HERE_RQ3.md)
- [Methods, scoring and experiment instructions](rq3/README.md)
- [Sol and GitHub setup](SOL_GITHUB_SETUP.md)
- [Meeting update](RQ3_MEETING_UPDATE.md)
- [Pinned benchmark setup](SETUP.md)

Progress and the README must be committed and pushed before meetings so
Venkatesh can review them. Keep submitted jobs, implemented methods and completed
experiments clearly distinguished.
