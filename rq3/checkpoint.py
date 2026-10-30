"""Resumable deletion controls with one atomic checkpoint per snapshot."""
import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import time
import uuid

from .cli import evaluate, snapshots
from .core import digest, read_jsonl


@contextmanager
def run_lock(directory):
    """Kernel-backed lock: released automatically even if Slurm kills Python."""
    with (directory / "RUN.lock").open("a+b") as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        acquired = False
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
            yield
        finally:
            if acquired:
                handle.seek(0)
                if os.name == "nt":
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def atomic_rows(path, rows):
    """Caller holds run_lock; incomplete staging files are never checkpoints."""
    if path.exists():
        raise FileExistsError(path)
    staging = path.with_name(path.name + "." + uuid.uuid4().hex + ".partial")
    try:
        with staging.open("x", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        if path.exists():
            raise FileExistsError(path)
        os.rename(staging, path)
    finally:
        staging.unlink(missing_ok=True)


def condition_keys(ratios, seeds, controls):
    keys = set()
    for control in controls:
        keys.update([("original", 1.0, None, control), ("no_trace", 0.0, None, control)])
        for ratio in ratios:
            keys.update([("truncate", ratio, None, control), ("truncate_end", ratio, None, control)])
            keys.update(("random", ratio, seed, control) for seed in seeds)
    return keys


def validate_part(rows, snapshot, config):
    expected = condition_keys(config["ratios"], config["seeds"], config["controls"])
    keys = [(r["method"], r["target_ratio"], r["seed"], r["length_control"]) for r in rows]
    if len(keys) != len(expected) or set(keys) != expected:
        raise ValueError("Incomplete or duplicate checkpoint conditions")
    for row in rows:
        if (row["snapshot_id"] != snapshot["snapshot_id"]
                or row["snapshot_sha256"] != digest(snapshot)
                or row["population_sha256"] != config["population"]
                or row["backend"] != config["backend"]):
            raise ValueError("Checkpoint snapshot/population/backend mismatch")
        lp = row["candidate_logp"]
        if len(lp) != len(snapshot["candidate_tools"]) or not all(math.isfinite(x) for x in lp):
            raise ValueError("Invalid checkpoint candidate scores")
        if abs(math.fsum(math.exp(x) for x in lp) - 1) > 1e-5:
            raise ValueError("Checkpoint candidate scores are not normalized")


def run_controls(rows, backend, directory, ratios=(.5, .25), seeds=(11, 22, 33, 44, 55),
                 controls=("natural", "padded"), verify_cache=False, probability_atol=1e-4):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    if not rows or len({s["snapshot_id"] for s in rows}) != len(rows):
        raise ValueError("Need nonempty snapshots with unique IDs")
    if (len(set(ratios)) != len(ratios) or any(not 0 < r < 1 for r in ratios)
            or len(set(seeds)) != len(seeds) or not seeds
            or len(set(controls)) != len(controls) or not controls
            or not set(controls) <= {"natural", "padded"}):
        raise ValueError("Invalid deletion-control configuration")
    if not math.isfinite(probability_atol) or probability_atol <= 0:
        raise ValueError("Invalid cache probability tolerance")
    source = Path(__file__).parent
    config = dict(schema="rq3.checkpoint-config.v1",
                  snapshots=[digest(s) for s in rows],
                  population=digest([s["snapshot_id"] for s in rows]),
                  backend=backend.metadata, ratios=list(ratios), seeds=list(seeds),
                  controls=list(controls), verify_cache=verify_cache,
                  cache_probability_atol=probability_atol,
                  baseline_atol=getattr(backend, "baseline_atol", 1e-4),
                  scoring_source={name: digest((source / name).read_bytes().hex())
                                  for name in ("checkpoint.py", "cli.py", "core.py", "hf.py", "cached_hf.py")})
    with run_lock(directory):
        manifest = directory / "manifest.json"
        if manifest.exists():
            if json.loads(manifest.read_text(encoding="utf-8")) != config:
                raise ValueError("Checkpoint configuration changed; use a new run directory")
        else:
            if list(directory.glob("point-*.jsonl")):
                raise ValueError("Checkpoint parts exist without their manifest")
            atomic_rows(manifest, [config])

        parity_path = directory / "cache-parity.json"
        if verify_cache:
            if parity_path.exists():
                parity = json.loads(parity_path.read_text(encoding="utf-8"))
            else:
                parity = backend.verify_full_forward(rows[0], probability_atol)
                atomic_rows(parity_path, [parity])
            if not parity["passed"] or parity["backend"] != backend.metadata:
                raise ValueError("Cached/full-forward parity failed; inspect cache-parity.json; full run stopped")

        merged = []
        for index, snapshot in enumerate(rows):
            part = directory / f"point-{index:04d}-{digest(snapshot['snapshot_id'])[:16]}.jsonl"
            if part.exists():
                result = list(read_jsonl(part))
                validate_part(result, snapshot, config)
                print(f"Reused checkpoint {index + 1}/{len(rows)}: {snapshot['snapshot_id']}", flush=True)
            else:
                start = time.perf_counter()
                result = list(evaluate([snapshot], backend, ratios, seeds, controls,
                                       population=config["population"]))
                validate_part(result, snapshot, config)
                atomic_rows(part, result)
                print(f"Checkpoint {index + 1}/{len(rows)}: {snapshot['snapshot_id']}; "
                      f"{len(result)} rows; {time.perf_counter() - start:.1f}s", flush=True)
            merged.extend(result)
        target = directory / "results.jsonl"
        if target.exists():
            if list(read_jsonl(target)) != merged:
                raise ValueError("Existing combined results differ from verified checkpoints")
        else:
            atomic_rows(target, merged)
        print(f"Completed {len(rows)} snapshots / {len(merged)} condition rows: {target}", flush=True)
        return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshots", required=True)
    parser.add_argument("--run-dir", required=True, help="Reuse unchanged directory to resume completed checkpoints")
    parser.add_argument("--model", default="Qwen/Qwen3-14B")
    parser.add_argument("--revision")
    parser.add_argument("--backend", default="rq3.cached_hf:create_backend")
    parser.add_argument("--baseline-atol", type=float, default=1e-4)
    parser.add_argument("--verify-cache", action="store_true")
    parser.add_argument("--cache-probability-atol", type=float, default=1e-4)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--ratios", type=float, nargs="+", default=[.5, .25])
    parser.add_argument("--seeds", type=int, nargs="+", default=[11, 22, 33, 44, 55])
    parser.add_argument("--length-controls", nargs="+", choices=["natural", "padded"],
                        default=["natural", "padded"])
    args = parser.parse_args()
    rows = snapshots(args.snapshots)
    if args.limit is not None:
        if args.limit < 1:
            parser.error("--limit must be positive")
        rows = rows[:args.limit]
    from .shared import make_backend
    backend = make_backend(args, rows)
    run_controls(rows, backend, args.run_dir, args.ratios, args.seeds, args.length_controls,
                 args.verify_cache, args.cache_probability_atol)


if __name__ == "__main__":
    main()
