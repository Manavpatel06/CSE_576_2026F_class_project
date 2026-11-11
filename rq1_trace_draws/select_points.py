"""Assign the 30 RQ4 snapshots to tiers for the trace-draw experiment.

CPU only. Reads inputs/snapshots.jsonl and inputs/rq4_scores.csv (paths are
relative to this script), writes points.json, prints a summary.

Tier rules (first match wins):
  1. gt_tool_type == GENERIC                          -> C
  2. ctx p_gt < 0.5                                   -> A1
  3. ctx top tool is gold AND ctx+R top is not gold   -> A2
  4. ctx top is gold AND ctx+R top is gold            -> B candidate;
     2 WRITE + 2 READ chosen with a seeded RNG -> B, the rest -> C
  5. anything else                                    -> C
Run order: A1, A2, B, C; ids sorted within each tier.
"""
import argparse
import csv
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TIER_ORDER = ["A1", "A2", "B", "C"]
REQUIRED_COLS = {"snapshot", "condition", "p_gt", "top_tool", "top_is_gt"}


def parse_bool(s):
    if s == "True":
        return True
    if s == "False":
        return False
    raise ValueError(f"expected 'True' or 'False', got {s!r}")


def load_snapshots(path):
    snaps = []
    seen = set()
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            s = json.loads(line)
            if s["id"] in seen:
                raise ValueError(f"duplicate snapshot id {s['id']}")
            seen.add(s["id"])
            snaps.append({k: s[k] for k in ("id", "task_id", "k", "gt_tool", "gt_tool_type")})
    return snaps


def load_scores(path):
    """Return {snapshot_id: {"ctx": {...}, "ctx+R": {...}}}."""
    scores = {}
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLS - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"scores CSV is missing columns: {sorted(missing)}")
        for row in reader:
            if row["condition"] not in ("ctx", "ctx+R"):
                continue
            scores.setdefault(row["snapshot"], {})[row["condition"]] = {
                "p_gt": float(row["p_gt"]),
                "top_tool": row["top_tool"],
                "top_is_gt": parse_bool(row["top_is_gt"]),
            }
    return scores


def assign_tiers(snaps, scores, seed):
    for s in snaps:
        sc = scores.get(s["id"], {})
        if "ctx" not in sc or "ctx+R" not in sc:
            raise ValueError(f"snapshot {s['id']} lacks a ctx or ctx+R row in the scores CSV")

    tier = {}
    b_candidates = []
    for s in snaps:
        ctx, r = scores[s["id"]]["ctx"], scores[s["id"]]["ctx+R"]
        if s["gt_tool_type"] == "GENERIC":
            tier[s["id"]] = "C"
        elif ctx["p_gt"] < 0.5:
            tier[s["id"]] = "A1"
        elif ctx["top_is_gt"] and not r["top_is_gt"]:
            tier[s["id"]] = "A2"
        elif ctx["top_is_gt"] and r["top_is_gt"]:
            b_candidates.append(s)
        else:
            tier[s["id"]] = "C"

    rng = random.Random(seed)
    chosen = []
    for kind in ("WRITE", "READ"):
        pool = sorted(s["id"] for s in b_candidates if s["gt_tool_type"] == kind)
        if len(pool) < 2:
            raise ValueError(f"need at least 2 {kind} B candidates, found {len(pool)}")
        chosen += rng.sample(pool, 2)
    for s in b_candidates:
        tier[s["id"]] = "B" if s["id"] in chosen else "C"

    points = []
    for s in snaps:
        ctx, r = scores[s["id"]]["ctx"], scores[s["id"]]["ctx+R"]
        points.append({
            **s,
            "tier": tier[s["id"]],
            "run_order": None,
            "ctx_p_gt": ctx["p_gt"],
            "ctx_top_tool": ctx["top_tool"],
            "ctx_top_is_gt": ctx["top_is_gt"],
            "r_p_gt": r["p_gt"],
            "r_top_tool": r["top_tool"],
            "r_top_is_gt": r["top_is_gt"],
        })
    points.sort(key=lambda p: (TIER_ORDER.index(p["tier"]), p["id"]))
    for i, p in enumerate(points):
        p["run_order"] = i
    return points


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshots", default=str(HERE / "inputs" / "snapshots.jsonl"))
    ap.add_argument("--scores", default=str(HERE / "inputs" / "rq4_scores.csv"))
    ap.add_argument("--out", default=str(HERE / "points.json"))
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    try:
        points = assign_tiers(load_snapshots(args.snapshots), load_scores(args.scores), args.seed)
    except (ValueError, KeyError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(points, f, indent=2)
        f.write("\n")

    counts = {t: sum(p["tier"] == t for p in points) for t in TIER_ORDER}
    print("tier counts:", counts, "total:", len(points))
    for p in points:
        print(f"{p['id']:8s} {p['tier']:3s} {p['gt_tool_type']:8s} {p['gt_tool']:32s} "
              f"ctx_p_gt={p['ctx_p_gt']:.3f} ctx_top={p['ctx_top_tool']} r_top={p['r_top_tool']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())