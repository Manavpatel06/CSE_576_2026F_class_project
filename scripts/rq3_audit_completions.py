"""Read-only CPU audit of existing family runs; never modifies saved scores."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rq3.family_pilot import inspect_completion


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    args = parser.parse_args()
    for folder in args.runs:
        snapshots = folder / "snapshots.jsonl"
        if not snapshots.exists():
            raise FileNotFoundError(snapshots)
        by_id = {s["snapshot_id"]: s for s in
                 (json.loads(line) for line in snapshots.read_text().splitlines() if line.strip())}
        for path in sorted(folder.glob("generation-*.json")):
            item = json.loads(path.read_text())
            snapshot = by_id.get(item["snapshot_id"])
            if snapshot is None:
                print(json.dumps(dict(file=str(path), status="no_saved_snapshot")))
                continue
            audit = inspect_completion(item["completion"], snapshot["candidate_tools"])
            print(json.dumps(dict(file=str(path), original_eligible=item.get("eligible"),
                                  original_generated_tool=item.get("generated_tool"),
                                  audit=audit), indent=2))


if __name__ == "__main__":
    main()
