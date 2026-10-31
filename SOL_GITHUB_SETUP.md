# Connect laptop, GitHub and Sol

There are two separate connections: your laptop signs in to Sol using ASURITE
and Duo; Sol signs in to GitHub using a key registered to your GitHub account.
Current state: the RQ3 branch was pushed and cloned on Sol; GitHub SSH authenticated as Pun29. CPU checks, benchmark setup and input rebuilding succeeded. Preparation job 66431579 completed with exit 0:0: 37 snapshots from 23 tasks validated, no inference. GPU smoke job 66438744 printed the pass marker for one snapshot and five conditions on an A100 80GB; COMPLETED 0:0. Full-control job 66440685 is submitted, outcome pending; manual work is paused. See [README.md](README.md) for current status. The numbered connection steps below document initial setup and do not need to be repeated.

## 1. Sign in to Sol from Windows

Connect the ASU VPN, then open PowerShell and replace `YOUR_ASURITE`:

```powershell
ssh YOUR_ASURITE@sol.asu.edu
```

Enter your password in the terminal and complete Duo on your device. Then run:

```bash
hostname
whoami
myaccounts
```

Use the class account actually listed for you. The team used
`class_cse57669240fall2026`; do not assume membership until `myaccounts` confirms
it. Login shells are for file/Git management and job submission. Run test jobs,
installation and model workloads in scheduler allocations.

## 2. Publish the prepared branch from your laptop

In a separate **local Windows PowerShell**, use the working copy containing the
new RQ3 code, not the unchanged OneDrive clone:

```powershell
Set-Location 'C:\Users\Admin\Documents\Codex\2026-10-20\new-chat\work\team-local-clone'
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
git status --short
git push -u origin punarva/rq3-trace-compression
```

Complete the GitHub device/browser sign-in as Pun29. The local commit is prepared
by this task. If push is denied, retain the branch and share the exact error so
repository permissions or the intended fork can be resolved.

## 3. Give Sol access to GitHub

In the **Sol terminal**, first inspect existing public-key filenames:

```bash
ls -l ~/.ssh/*.pub
```

If a working GitHub key already exists, reuse it. Otherwise create a specifically
named key (if this name already exists, reuse it rather than replacing it):

```bash
mkdir -p ~/.ssh
chmod 700 ~/.ssh
ssh-keygen -t ed25519 -f ~/.ssh/github_sol_rq3 -C 'Pun29 Sol RQ3'
cat ~/.ssh/github_sol_rq3.pub
```

Choose a passphrase at the interactive prompt. Copy the complete single public
key line printed by the `.pub` command. In GitHub, open
https://github.com/settings/keys -> New SSH key, title it `Sol RQ3`, select
Authentication Key, and add that public key. Key registration is an action you
complete in your account; no account access was changed by this task.

Test on Sol:

```bash
ssh -i ~/.ssh/github_sol_rq3 -o IdentitiesOnly=yes -T git@github.com
```

For the first host-identity prompt, compare the fingerprint with GitHub's
published fingerprint before accepting. The success message identifies Pun29
and says authentication succeeded but shell access is unavailable. GitHub's test
returns exit status 1 even on successful authentication.

## 4. Clone the branch on Sol after the laptop push succeeds

From Sol, choose a new folder (clone will stop if it is already populated):

```bash
mkdir -p ~/cse576
git -c core.sshCommand="ssh -i $HOME/.ssh/github_sol_rq3 -o IdentitiesOnly=yes" clone \
  --branch punarva/rq3-trace-compression \
  git@github.com:VenkyMishra/CSE_576_2026F_class_project.git \
  ~/cse576/rq3-project
cd ~/cse576/rq3-project
git config core.sshCommand "ssh -i $HOME/.ssh/github_sol_rq3 -o IdentitiesOnly=yes"
git branch --show-current
```

This sets the SSH key only for this clone, preserving other SSH configurations.

## 5. Run the 27 offline tests on Sol CPUs

These checks need only NumPy and Matplotlib; they do not need a GPU, the shared
snapshot inputs, PyTorch, Transformers, a user simulator, or model weights.
The setup/test scripts use the team's `mamba/latest` module and request CPU jobs
on `public` / `class`. Supply your confirmed class account at submission time.

```bash
cd ~/cse576/rq3-project
sbatch -A YOUR_CONFIRMED_CLASS_ACCOUNT scripts/rq3_test_env.sbatch
squeue -u "$USER"
```

After that job completes successfully, read its `rq3-test-env-JOBID.log` and
confirm `RQ3_TEST_ENV_READY`. Then submit:

```bash
sbatch -A YOUR_CONFIRMED_CLASS_ACCOUNT scripts/rq3_tests.sbatch
squeue -u "$USER"
```

Read `rq3-tests-JOBID.log`. Success shows `Ran 27 tests`, `OK`, and
`RQ3_OFFLINE_TESTS_PASSED`. A log tail can be read with:

```bash
tail -n 60 rq3-tests-JOBID.log
```

Sol setup job 66430722 and test job 66430727 completed with exit 0:0. The environment-ready marker was inspected; the full Sol test-log summary has not been supplied. The earlier local run recorded 27 passing tests. Public partition/class QoS and account class_cse57669240fall2026 were accepted.

## 6. Then run the real RQ3 experiment

These generated inputs were rebuilt on Sol rather than obtained as original exports:

- `tau_decision_points.jsonl`
- `tau_tools.json`
- `tau_policy.md`

His traces/scorer are on `origin/Manav`; the generated exports are absent from that branch. Jobs 66431499 and 66431528 rebuilt them under `artifacts/rq2-rebuilt-66431499/`: 142 points, all 81 trace IDs/gold tools matched, 37 successful traces. Historical byte parity remains unverified. Preparation job 66431579 succeeded. Follow [START_HERE_RQ3.md](START_HERE_RQ3.md) for smoke inspection and the full deletion-control job. See [reproduction notes](reports/rq3-sol-reproduction.md).

## Official references checked

- ASU connectivity/VPN: https://docs.rc.asu.edu/connecting/
- Sol SSH: https://docs.rc.asu.edu/terminal-clients/
- ASU GitHub SSH: https://asurc.atlassian.net/wiki/spaces/RC/pages/1905688588
- Accounts/QoS: https://docs.rc.asu.edu/partitions-and-qos/
- Resource requests: https://docs.rc.asu.edu/requesting-resources/
- GitHub key registration: https://docs.github.com/en/authentication/connecting-to-github-with-ssh/adding-a-new-ssh-key-to-your-github-account
- GitHub SSH test: https://docs.github.com/en/authentication/connecting-to-github-with-ssh/testing-your-ssh-connection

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
