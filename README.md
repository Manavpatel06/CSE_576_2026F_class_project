# CSE 576: Causal attribution of decisions in language agents

## Punarva's RQ3: trace compression

**Question:** How much reasoning can be removed while preserving the next-tool
decision? Branch: `punarva/rq3-trace-compression`.

**Status — October 30, 2026 (Arizona):** all four rebuilt input-file MD5s and
the exact Qwen3-14B revision match Manav's originals. The GPU smoke test passed.
Full deletion-control job **66440685 timed out after its three-hour allocation**;
it is not a completed experiment, despite the top-level accounting exit field
showing 0:0. The cached pilot **67032161 failed the numerical gate**: no-trace probability
error 0.0175529 exceeded 1e-4, despite the same top tool. No full cached results
were accepted. An opt-in FP32/math-attention diagnostic is prepared; its GPU
outcome is pending. No full-run findings or graphs are claimed.

### Completed and evidenced

| Work | Evidence |
| --- | --- |
| Initial implementation and documentation | Pushed RQ3 branch; updates through `be24876` confirmed present on Sol |
| Software checks | Initial 27 local checks; **39 local checks now pass**, including cache alignment/isolation and checkpoint recovery |
| Verify pinned benchmark | Job `66431416`: 45 data files verified; 50 airline tasks, 14 tools |
| Rebuild snapshot and chat inputs | Jobs `66431499`, `66431528`: 43 tasks with gold actions, 142 points; 81 saved traces matched |
| Prepare model/tokenizer inputs | Job `66431579`: 37 selected snapshots from 23 tasks validated |
| GPU smoke | Job `66438744`: `COMPLETED 0:0`; one snapshot, five conditions on an A100 80GB |
| Verify original-input equivalence | All four actual Sol rebuilt file hashes match published originals; saved model revision also matches |
| Full deletion controls | Job `66440685`: `TIMEOUT`; no completed full-run report confirmed |
| Timeout repair | Cached prompt prefill, durable per-snapshot checkpoints, resume guards and a GPU parity gate implemented; BF16 cached pilot rejected; precision diagnostic not submitted |

Sol outcomes and hash/revision comparisons come from Punarva's supplied terminal
outputs. See [the job record](reports/rq3-sol-progress.json),
[original-input audit](reports/rq3-rq2-original-input-audit.json) and
[repair notes](reports/rq3-timeout-repair.md). Generated inputs, logs and model
results remain on Sol.

### Implemented comparison

Target model: **Qwen/Qwen3-14B**. The initial population is Manav's 37 successful
saved traces across 23 tasks, selected from 81 uncertain-point traces. This is
not a representative estimate of full-benchmark reliability.

Half- and quarter-length trace-token budgets compare beginning truncation,
end truncation, five seeded random deletions and separately generated summaries.
Original/no-trace baselines, natural-length versus filler-padded conditions, and
controls matched to summaries' actual lengths are supported. The submitted full
control job included deletion controls only; summaries have not been evaluated.
TokenSkip requires a compatible genuine implementation/checkpoint.

Scoring preserves the 14 tool-name-plus-closing-quote candidate sequences.
Metrics include gold-tool probability, top-tool preservation and KL divergence.
Acceptable-tool probability needs reviewed labels; argument correctness is outside
scope. Five deletion seeds are replicates, not independent model trials.

### Provenance and validation limits

- Benchmark commit: `4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699` (package 1.0.1).
- Initial RQ2 code: `d05908538a537c61e7c21e0d5fe820eb5facd55e`.
  Original-input publication: `3e821dc2417cccf44c87958a9aaf69fb2ccb13c8`.
- Exact model revision, now verified against our saved Sol revision:
  `40c069824f4251a91eefaf281ebe4c544efd3e18`.
- All six published original checksums passed locally. Actual rebuilt Sol
  snapshots, decision points, tools and policy match the four original MD5s.
- Manav reports Transformers **5.20.2**; our run used **4.51.3**.
  His sanitizer removes tool names/variants while preserving argument mentions.
  File/revision identity does not establish historical numeric scorer parity.
- Smoke runtime: Torch 2.14.1+cu130, CUDA 13.0, driver 615.71.09, A100-SXM4-80GB.
- The cached scorer prefills once per prompt and deep-copies the KV cache
  for each candidate. Its GPU gate compares four actual intervention prompts
  against the existing full-forward scorer (maximum normalized probability
  error <= 1e-4 plus identical top candidate). It records log-probability
  differences and timings too. The BF16 gate rejected the no-trace case. Its tolerance is unchanged; no
  historical BF16 agreement is claimed. A precision/kernel diagnostic remains
  to be run.

### Next step

Push/pull this update and submit the one-point **FP32 diagnostic** in
`scripts/rq3_fp32_pilot.sbatch`. It uses the same revision but explicitly changes
arithmetic precision and attention policy; it is not another full run or a claim
of equivalence with historical BF16 scoring. The 1e-4 tolerance is unchanged.
See [current commands](START_HERE_RQ3.md),
[observed failure](reports/rq3-cached-parity-failure.json), and
[diagnostic details](reports/rq3-precision-diagnostic.md).

- [Detailed methods](rq3/README.md)
- [Meeting update](RQ3_MEETING_UPDATE.md)
- [Sol/GitHub setup](SOL_GITHUB_SETUP.md)
- [Pinned benchmark setup](SETUP.md)

Keep progress and README updates committed and pushed for Venkatesh. Distinguish
implemented methods, submitted jobs, passed checks and experimental findings.
