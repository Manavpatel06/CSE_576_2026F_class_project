# Repository and input status

Current summary: [README.md](README.md).
Evidence: [reports/rq3-sol-progress.json](reports/rq3-sol-progress.json).

- Branch: `punarva/rq3-trace-compression`, based on `997a98c`.
- Initial implementation commit `933a00b` was pushed successfully by Punarva.
- Windows clone:
  `C:\Users\Admin\Documents\Codex\2026-10-20\new-chat\work\team-local-clone`.
- Sol clone: `/home/pbettada/cse576/rq3-project`; SSH authenticated as Pun29.
- Manav reference: `d05908538a537c61e7c21e0d5fe820eb5facd55e`.

His branch tracks the scorer, cached customer openers and 81 traces (37
successful), but not generated points/tools/policy. These inputs were rebuilt
on Sol in jobs `66431499` and `66431528`. All saved trace IDs and gold tools
matched. Historical byte-for-byte context parity remains unverified.

The importer `rq3/from_rq2.py` reproduces the inspected prompt/sanitizer and
candidate construction. Tool names are removed; argument mentions remain.
The editable span consists of tokens overlapping the trace; boundary whitespace
can share a trace token. Token-space empty deletion need not equal separately
retokenizing an empty-string prompt.

Preparation job `66431579` completed with exit 0:0: 37 tokenized snapshots
from 23 tasks validated, no model inference. Our model revision comparison and
numerical scorer parity remain unverified. Prem's separate export
is not a prerequisite for this Manav-based route.

GPU smoke job 66438744 printed RQ3_GPU_SMOKE_PASSED: one snapshot and five
conditions. CUDA execution passed on an A100-SXM4-80GB; final scheduler
accounting confirmed COMPLETED 0:0. Full-control job 66440685 was submitted
without a dependency after the scheduler rejected the old dependency reference.
Its outcome has not been checked. Manual work is paused; summary comparisons
remain pending.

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

## Latest verified status: October 30 Sol output

All four actual rebuilt input MD5s match Manav originals, and our saved model
revision matches 40c069824f4251a91eefaf281ebe4c544efd3e18. Job 66440685
TIMEOUT at its three-hour limit; no completed full-run report is confirmed.
A cached scorer and resumable per-snapshot runner are implemented; 36 offline
tests pass. A new GPU cache/full-forward equivalence pilot is pending.
Historical numerical parity remains unverified because Transformers versions
differ. This supersedes earlier pending-hash, unknown-revision and submitted-job
notes above. See the root README for current commands and evidence.

## Latest: cached pilot gate rejected (October 30)

Job 67032161 stopped at the unchanged probability gate: no-trace error
0.0175529 > 1e-4; the other three cases passed. All top tools agreed.
No complete pilot results or point checkpoints were accepted. Final scheduler
accounting has not been supplied. 39 offline tests now pass. An explicit
FP32/math-attention diagnostic is prepared, not submitted; it keeps the same
model revision and tolerance but is not historical BF16 parity. Full controls
remain blocked. This supersedes earlier pending-pilot statements. See the root
README and START_HERE_RQ3.md for current status.

## Latest verified outcome: FP32 pilot passed (October 30)

Job 67037146 COMPLETED 0:0 in 12m18s, with RQ3_FP32_PILOT_PASSED.
All four FP32/math parity checks pass (maximum probability error 1.67931e-6
below unchanged 1e-4 tolerance; top tools agree). One snapshot completed five
conditions in the checkpoint runner, producing a CSV and one graph. Two
allocation warnings did not prevent successful completion. This is current-stack
FP32/math validation on the tested prompts, not historical BF16 equivalence or
a full-population result. Next inspect saved timings and the 37 prompt sizes
before choosing a full-run setup. This supersedes earlier pending-FP32 notes.
See the root README and reports/rq3-fp32-pilot-evidence.json.
