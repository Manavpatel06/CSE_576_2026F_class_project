"""Extra breakdowns on top of analyze.py, excluding truncated traces (CPU only, no model).

  python extra_breakdown.py > analysis_14b_no_truncated/extra_breakdown.txt

1. Context-only vs. majority of traces: 2x2 of which one gets the gold tool.
2. When a trace's top tool is wrong, what kind of tool is it (READ lookup vs WRITE action)?
"""
import collections
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "analysis_14b_no_truncated"

# Airline tool types (from the tau2 airline tool definitions).
TOOL_TYPE = {
    "get_user_details": "READ", "get_reservation_details": "READ", "search_direct_flight": "READ",
    "search_onestop_flight": "READ", "get_flight_status": "READ", "list_all_airports": "READ",
    "book_reservation": "WRITE", "cancel_reservation": "WRITE", "update_reservation_flights": "WRITE",
    "update_reservation_baggages": "WRITE", "update_reservation_passengers": "WRITE",
    "send_certificate": "WRITE", "calculate": "GENERIC", "transfer_to_human_agents": "GENERIC",
}


def jsonl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    traces = {(t["id"], t["draw"]): t for t in jsonl(HERE / "traces.jsonl")}
    draws = [s for s in jsonl(HERE / "scores.jsonl")
             if s["kind"] == "draw" and not traces[(s["id"], s["draw"])]["truncated"]]
    points = {p["id"]: p for p in json.load(open(HERE / "points.json", encoding="utf-8"))}
    rows = list(csv.DictReader(open(OUT / "per_point.csv", encoding="utf-8")))

    print(f"{len(rows)} points, {len(draws)} non-truncated traces\n")

    print("== 1. Context-only top tool vs majority of traces (is each the gold tool?)")
    cells = collections.defaultdict(list)
    for r in rows:
        cells[(r["ctx_top"] == r["gt_tool"], r["majority_top"] == r["gt_tool"])].append(r)
    labels = {(True, True): "both right", (False, False): "both wrong",
              (False, True): "traces RESCUE (context wrong, traces right)",
              (True, False): "traces HURT (context right, traces wrong)"}
    for key, label in labels.items():
        rs = cells.get(key, [])
        print(f"  {label}: {len(rs)}")
        if key[0] != key[1]:
            for r in rs:
                tie = (" (tied with gold; majority chosen by tie-break)"
                       if r["majority_top"] != r["gt_tool"]
                       and abs(float(r["majority_frac"]) - float(r["r_hat"])) < 1e-9 else "")
                print(f"     {r['id']} tier {r['tier']}: gold={r['gt_tool']} ctx_p_gt={float(r['ctx_p_gt']):.3f} "
                      f"traces reaching gold={float(r['r_hat']):.2f} of {r['n_draws']}, "
                      f"majority={r['majority_top']}{tie}")
    print("  Note: points were chosen by tier from earlier results, so these counts describe this sample,\n"
          "  not the airline domain as a whole.\n")

    print("== 2. Wrong traces: what type of tool do they pick?")
    wrong = [d for d in draws if not d["top_is_gt"]]
    print(f"  {len(wrong)} of {len(draws)} traces have a wrong top tool")
    by_pick = collections.Counter(TOOL_TYPE[d["top_tool"]] for d in wrong)
    print("  type of the wrong pick:", dict(by_pick))
    pairs = collections.Counter((points[d["id"]]["gt_tool_type"], TOOL_TYPE[d["top_tool"]]) for d in wrong)
    for gold_type in ("WRITE", "READ", "GENERIC"):
        sub = {k[1]: v for k, v in pairs.items() if k[0] == gold_type}
        n = sum(sub.values())
        if n:
            print(f"  gold is {gold_type}: {n} wrong traces -> picked {sub}"
                  f" ({sub.get('READ', 0) / n:.0%} picked a READ lookup)")
    print("  most common wrong picks:", collections.Counter(d["top_tool"] for d in wrong).most_common(5))


if __name__ == "__main__":
    main()
