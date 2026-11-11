"""Collect checkpoint evidence on Sol without submitting jobs or loading a model."""
import argparse
import csv
import io
import json
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output path to preserve previous evidence")
    root = Path(__file__).resolve().parents[1]
    report = {"scope": "Read-only evidence collection; no jobs submitted or model calls made"}
    commands = {
        "git_commit": ["git", "rev-parse", "HEAD"],
        "scheduler": ["sacct", "-S", "2026-11-01", "-j", "564824,564825",
                      "-X", "--format=JobID,JobName,State,ExitCode,Elapsed"],
    }
    for name, command in commands.items():
        try:
            result = subprocess.run(command, cwd=root, text=True, capture_output=True, check=False)
            report[name] = {"exit_code": result.returncode, "stdout": result.stdout,
                            "stderr": result.stderr}
        except OSError as exc:
            report[name] = {"unavailable": str(exc)}
    report["log_tails"] = {}
    for name in ("rq3-ref-env-564824.log", "rq3-reference-564825.log"):
        path = root / name
        report["log_tails"][name] = (path.read_text(encoding="utf-8", errors="replace")
                                   .splitlines()[-80:] if path.exists() else None)
    report["saved_outputs"] = {}
    paths = [root / "artifacts/rq3-reference-564825/checks.json",
             root / "artifacts/rq3-fp32-pilot-67037146/cache-parity.json",
             root / "artifacts/rq3-fp32-pilot-67037146/report/summary.csv"]
    for path in paths:
        key = path.relative_to(root).as_posix()
        if not path.exists():
            report["saved_outputs"][key] = {"missing": True}
            continue
        content = path.read_text(encoding="utf-8")
        report["saved_outputs"][key] = (json.loads(content) if path.suffix == ".json"
                                        else list(csv.DictReader(io.StringIO(content))))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2, allow_nan=False))
    print(f"Saved evidence: {args.output}")


if __name__ == "__main__":
    main()
