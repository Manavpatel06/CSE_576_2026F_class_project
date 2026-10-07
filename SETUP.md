# Benchmark setup

This setup follows the advisor's direction to start directly with tau2/tau3.
The maintained upstream is [sierra-research/tau2-bench](https://github.com/sierra-research/tau2-bench), which now contains the tau3 release while retaining the `tau2` package and command names.

- Upstream package: `tau2==1.0.1`
- Commit: `4ce7c0397c1eb65c9bbe59aeacfe1ca44a1cd699`
- Python: 3.12 (verified with 3.12.13)
- Installation: locked core dependencies for text mode
- Data: airline, retail, telecom, and mock; voice and knowledge data are outside this setup
- Reproducibility: upstream dependency lock and 45 local data-file checksums in `benchmark.lock.json`

From the class repository root:

```bash
bash scripts/bootstrap.sh
bash scripts/tau2.sh --help
bash scripts/check_setup.sh
```

The bootstrap installs the benchmark under `vendor/tau2-bench` in its own virtual environment. It uses an existing `uv` or installs `uv==0.12.23` locally if needed. Downloaded upstream files, environments, tools, and credentials are ignored by Git.

The pinned release has one core-install packaging issue: the text CLI eagerly imports a voice module that needs `websockets`. `requirements-compat.txt` adds `websockets==15.0.1`, using hashes from the upstream lockfile. Upstream source and domain data remain unchanged. Use the bootstrap script after a clean dependency sync so this compatibility dependency is present.

Offline verification passed:

| Domain | Base tasks | Agent tools | User tools |
| --- | ---: | ---: | ---: |
| Airline | 50 | 14 | 0 |
| Retail | 114 | 16 | 0 |
| Telecom | 114 | 13 | 30 |

Telecom's full task file has 2,285 variants; its base split has 114. The current retail data has 114 tasks, so the proposal's older count of 115 should not be hard-coded.

The verification checks the pinned revision, dependency-lock checksum, data checksums, task schemas and split IDs, policy loading, tool schemas, initialization, and a read-only simulated lookup in each domain. Network connections are blocked during verification; no model calls or benchmark experiments are made. The machine-readable result is `reports/setup-verification.json`.

The proposal's initial work concerns the next tool action at a frozen decision point, especially content ablation and backward unmasking on airline. That work has not been implemented or run here. The [tau2 paper](https://arxiv.org/abs/2506.07982) and [upstream task-evaluation documentation](https://github.com/sierra-research/tau2-bench/blob/main/docs/evaluation.md) distinguish task-level success from local action correctness; setting up the benchmark does not supply human acceptable-next-action labels.

The benchmark's local `.env` contains blank provider keys. It is ignored by Git. A model endpoint or provider credentials will be needed when experiments are explicitly started.
