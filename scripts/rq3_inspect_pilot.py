"""Read saved RQ3 pilot timings, metrics and prompt sizes; no model imports."""
import argparse
import json
from pathlib import Path


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-dir", default="artifacts/rq3-prepared-66431579")
    parser.add_argument("--pilot-dir", default="artifacts/rq3-fp32-pilot-67037146")
    args = parser.parse_args()
    prepared, pilot = Path(args.prepared_dir), Path(args.pilot_dir)
    points = read_rows(prepared / "snapshots.jsonl")
    if not points:
        raise ValueError("No prepared snapshots")
    lengths = [(sum(len(s[k]) for k in ("prefix_ids", "trace_ids", "suffix_ids")), s["snapshot_id"])
               for s in points]
    print(f"Prepared population: {len(points)} snapshots / {len({s['task_id'] for s in points})} tasks")
    print(f"Original prompt tokens: first={lengths[0][0]}, min={min(n for n, _ in lengths)}, max={max(n for n, _ in lengths)}")
    print("Five longest original prompts:")
    for count, identifier in sorted(lengths, reverse=True)[:5]:
        print(f"  {identifier}: {count} tokens")
    print("Saved model revision:", (prepared / "model-revision.txt").read_text().strip())
    parity = json.loads((pilot / "cache-parity.json").read_text(encoding="utf-8"))
    print("Pilot backend:", json.dumps(parity["backend"], sort_keys=True))
    print("Parity passed:", parity["passed"], "probability tolerance:", parity["probability_atol"])
    print("Per-prompt parity timings:")
    for row in parity["comparisons"]:
        full, cached = row["full_forward_seconds"], row["cached_seconds"]
        speedup = full / cached if cached > 0 else None
        print(f"  {row['condition']}: full={full:.3f}s cached={cached:.3f}s "
              f"speedup={speedup:.2f}x probability_error={row['max_probability_error']:.8g}")
    print("Pilot results (single snapshot, not population findings):")
    rows = read_rows(pilot / "results.jsonl")
    for row in rows:
        print(f"  {row['method']}: retained={row['retained_tokens']}/{row['original_tokens']} "
              f"P(gold)={row['p_gold_compressed']:.8f} top={row['compressed_top_tool']}")


if __name__ == "__main__":
    main()
