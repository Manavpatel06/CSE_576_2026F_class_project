import csv
import json
import math
import os
import tempfile
import unittest

import analyze as an


def dist(pa, pb):
    return {"a": math.log(pa), "b": math.log(pb)}


def rec(pid, kind, draw, pa, gt="a"):
    lp = dist(pa, 1 - pa)
    top = max(lp, key=lp.get)
    return {"id": pid, "kind": kind, "draw": draw, "model": "m", "gt_tool": gt, "logp": lp,
            "p_gt": pa, "top_tool": top, "top_is_gt": top == gt, "entropy": an.entropy_p([pa, 1 - pa])}


def point(pid, order, tier, task, typ="WRITE"):
    return {"id": pid, "run_order": order, "tier": tier, "task_id": task, "k": 0,
            "gt_tool_type": typ, "gt_tool": "a"}


def trace(pid, draw, tokens, truncated=False):
    return {"id": pid, "draw": draw, "trace": f"trace {pid} {draw}", "n_tokens": tokens, "truncated": truncated}


POINTS = [point("p1", 0, "A1", "1"), point("p2", 1, "A1", "2"), point("p3", 2, "B", "3"),
          point("p4", 3, "C", "4", "READ"), point("p5", 4, "C", "5", "READ")]


def make_scores():
    s, t = [], []
    for pid in ("p1", "p2", "p3", "p4", "p5"):
        s.append(rec(pid, "ctx", None, 0.5))
        s.append(rec(pid, "stored_R", None, 0.9))
    for d in range(8):                                   # p1: half the draws reach gold
        s.append(rec("p1", "draw", d, 0.9 if d < 4 else 0.1))
        t.append(trace("p1", d, 300 if d < 4 else 500))  # good traces are shorter
    for d in range(8):
        s.append(rec("p2", "draw", d, 0.9))              # always gold
        s.append(rec("p3", "draw", d, 0.9))              # control: always gold
        s.append(rec("p4", "draw", d, 0.1))              # always the same wrong tool
        t += [trace("p2", d, 300), trace("p3", d, 300), trace("p4", d, 300)]
    for d in range(3):
        s.append(rec("p5", "draw", d, 0.9))              # incomplete point
    return s, t


class Stats(unittest.TestCase):
    def test_wilson(self):
        lo, hi = an.wilson(4, 8)
        self.assertTrue(0 < lo < 0.5 < hi < 1)
        lo, hi = an.wilson(8, 8)
        self.assertEqual(hi, 1.0)
        self.assertTrue(math.isnan(an.wilson(0, 0)[0]))

    def test_pairwise_agreement(self):
        self.assertAlmostEqual(an.pairwise_agreement(["a"] * 4 + ["b"] * 4), 12 / 28)
        self.assertEqual(an.pairwise_agreement(["a"] * 5), 1.0)
        self.assertEqual(an.pairwise_agreement(["a", "b", "c"]), 0.0)
        self.assertTrue(math.isnan(an.pairwise_agreement(["a"])))

    def test_bootstrap_deterministic_and_bounded(self):
        v = {"1": [1.0], "2": [0.0], "3": [0.0], "4": [1.0]}
        a, b = an.cluster_bootstrap_ci(v, 500, 0), an.cluster_bootstrap_ci(v, 500, 0)
        self.assertEqual(a, b)
        self.assertTrue(0 <= a[0] <= a[1] <= 1)


class PointStats(unittest.TestCase):
    def setUp(self):
        s, t = make_scores()
        self.rows = {r["id"]: r for r in an.gather(POINTS, s, t)}

    def test_split_point(self):
        r = self.rows["p1"]
        self.assertEqual(r["n_draws"], 8)
        self.assertEqual(r["r_hat"], 0.5)
        self.assertTrue(r["split"])
        self.assertEqual(r["gt_label"], "mixed_gt")
        self.assertAlmostEqual(r["trace_agree"], 12 / 28)
        self.assertAlmostEqual(r["action_agree"], 0.82)
        # draws are (0.9,0.1) or (0.1,0.9): mean (0.5,0.5), H = ln 2; within = H(0.9,0.1)
        h_in = an.entropy_p([0.9, 0.1])
        self.assertAlmostEqual(r["within_entropy"], h_in)
        self.assertAlmostEqual(r["mutual_info"], math.log(2) - h_in)
        self.assertLess(r["len_gt_minus_bad"], 0)   # gold-reaching traces are shorter
        self.assertEqual(r["n_unique_traces"], 8)

    def test_stable_points(self):
        for pid, label, rhat in (("p2", "all_gt", 1.0), ("p3", "all_gt", 1.0), ("p4", "none_gt", 0.0)):
            r = self.rows[pid]
            self.assertFalse(r["split"])
            self.assertEqual(r["gt_label"], label)
            self.assertEqual(r["r_hat"], rhat)
            self.assertAlmostEqual(r["trace_agree"], 1.0)
            self.assertAlmostEqual(r["mutual_info"], 0.0)

    def test_ctx_and_stored_comparisons(self):
        r = self.rows["p2"]
        self.assertEqual(r["ctx_top"], "a")      # ctx p_gt 0.5 ties -> first key
        self.assertTrue(r["stored_matches_majority"])
        self.assertFalse(self.rows["p4"]["stored_matches_majority"])  # stored favours a, draws favour b

    def test_drop_truncated(self):
        s, t = make_scores()
        t[0]["truncated"] = True                      # p1 draw 0
        rows = {r["id"]: r for r in an.gather(POINTS, s, t, drop_truncated=True)}
        self.assertEqual(rows["p1"]["n_draws"], 7)
        rows = {r["id"]: r for r in an.gather(POINTS, s, t, drop_truncated=False)}
        self.assertEqual(rows["p1"]["n_truncated"], 1)


class Aggregates(unittest.TestCase):
    def setUp(self):
        s, t = make_scores()
        self.s, self.t = s, t
        self.rows = an.gather(POINTS, s, t)

    def test_overall_and_by_group(self):
        summ = an.build_summary(self.rows, 200, 0)
        o = summ["overall"]
        self.assertEqual(o["n_points"], 5)
        self.assertEqual(o["n_split_points"], 1)
        self.assertAlmostEqual(o["split_share"], 0.2)
        self.assertEqual(o["n_mixed_gt_points"], 1)
        self.assertAlmostEqual(o["resample_flip_rate"], 1 - (12 / 28 + 4) / 5)
        self.assertEqual(summ["by_tier"]["B"]["n_split_points"], 0)
        self.assertEqual(summ["by_tier"]["A1"]["n_split_points"], 1)
        self.assertEqual(summ["by_tool_type"]["READ"]["n_points"], 2)

    def test_incomplete_point_still_counted_with_min_two(self):
        self.assertEqual({r["id"]: r["n_draws"] for r in self.rows}["p5"], 3)

    def test_buckets(self):
        b = {"1": "flaky", "2": "mostly-fail", "3": "mostly-fail", "4": "mostly-fail"}
        summ = an.build_summary(self.rows, 100, 0, b)
        self.assertEqual(summ["by_bucket"]["flaky"]["n_split_points"], 1)
        self.assertEqual(summ["n_points_without_bucket"], 1)

    def test_annotate_only_split_points(self):
        ann = an.annotate_rows(self.rows, self.s, self.t)
        self.assertEqual({a["id"] for a in ann}, {"p1"})
        self.assertEqual(len(ann), 8)
        self.assertIn("intent (lookup/ask_user/act/other)", ann[0])


class EndToEnd(unittest.TestCase):
    def test_main_writes_outputs(self):
        d = tempfile.mkdtemp()
        s, t = make_scores()
        for name, data in (("scores.jsonl", s), ("traces.jsonl", t)):
            with open(os.path.join(d, name), "w") as f:
                f.writelines(json.dumps(x) + "\n" for x in data)
        json.dump(POINTS, open(os.path.join(d, "points.json"), "w"))
        rc = an.main(["--scores", os.path.join(d, "scores.jsonl"), "--traces", os.path.join(d, "traces.jsonl"),
                      "--points", os.path.join(d, "points.json"), "--outdir", os.path.join(d, "out"),
                      "--bootstrap", "100"])
        self.assertEqual(rc, 0)
        out = os.path.join(d, "out")
        for f in ("per_point.csv", "summary.json", "annotate.csv"):
            self.assertTrue(os.path.exists(os.path.join(out, f)), f)
        rows = list(csv.DictReader(open(os.path.join(out, "per_point.csv"))))
        self.assertEqual(len(rows), 5)
        self.assertEqual(json.load(open(os.path.join(out, "summary.json")))["overall"]["n_split_points"], 1)

    def test_main_errors_when_no_scores(self):
        d = tempfile.mkdtemp()
        json.dump(POINTS, open(os.path.join(d, "points.json"), "w"))
        self.assertEqual(an.main(["--scores", os.path.join(d, "none.jsonl"), "--points", os.path.join(d, "points.json"),
                                  "--outdir", os.path.join(d, "o")]), 1)


if __name__ == "__main__":
    unittest.main()
