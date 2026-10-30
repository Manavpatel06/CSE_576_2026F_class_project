# Punarva: RQ3 meeting update

I implemented the trace-compression workflow targeting Qwen3-14B, with half-
and quarter-length budgets, beginning/end truncation, random deletion, summary
support and matched controls. The code is on `punarva/rq3-trace-compression`.

The 27 local offline tests pass, and the Sol CPU test job exited successfully.
I installed and verified the pinned benchmark on Sol. Using Manav's snapshot
script and cached customer messages, I reconstructed 142 decision points from
43 airline tasks. All 81 saved traces matched by ID and gold tool; 37 successful
traces form the initial RQ3 analysis population.

Model-environment and tokenizer preparation job `66431579` completed successfully:
37 tokenized snapshots from 23 tasks validated, with zero model inference calls.
GPU smoke job 66438744 passed on an A100 80GB: one snapshot evaluated across
original/no-trace and three half-length deletion conditions, with confirmed
COMPLETED 0:0. Full-control job 66440685 is now submitted for all 37 snapshots;
its outcome has not been inspected. Manual work is paused while the job can
continue. Next session I will inspect results and graphs, then work on summaries.
The smoke run establishes execution, not a general compression result.

Rebuilt inputs are not verified against Manav's original files, and his
historical revision was previously unknown; it is now published (see update below). TokenSkip remains pending. The
[README](README.md) and [job record](reports/rq3-sol-progress.json) track evidence.
Progress must be pushed before meetings so Venkatesh can review it.

## October 30: original-input provenance update

Manav published original inputs at `3e821dc2417cccf44c87958a9aaf69fb2ccb13c8`. All six
published checksums verify locally. Reconstructing from his original snapshots
and cached openers matches his parsed original points. Our actual Sol rebuilt
files still need checksum comparison. The exact source model revision is
`40c069824f4251a91eefaf281ebe4c544efd3e18`; our saved revision remains unchecked.
His reported Transformers version is 5.20.2, versus our 4.51.3. Numerical scorer
agreement is not established. This supersedes earlier notes about originals or
the historical revision being unavailable. Full-job 66440685 outcome remains
uninspected. See the current root README and original-input audit report.
