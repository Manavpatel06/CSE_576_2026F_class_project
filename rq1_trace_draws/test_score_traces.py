import csv
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

import score_traces as sc

HERE = Path(__file__).resolve().parent
TOOLS = ["a", "b", "c"]


def lp(pa, pb, pc):
    return {"a": math.log(pa), "b": math.log(pb), "c": math.log(pc)}


def fake_score(snap, text):
    """Deterministic: empty text -> favours 'a'; text containing 'go b' -> favours 'b'."""
    if "go b" in text:
        return lp(0.1, 0.8, 0.1)
    return lp(0.8, 0.1, 0.1) if text == "" else lp(0.6, 0.3, 0.1)


def snaps():
    return {i: {"id": i, "gt_tool": "a", "system": "s", "messages": [], "reasoning": "stored"} for i in ("p1", "p2")}


def pts():
    return [{"id": "p2", "run_order": 1}, {"id": "p1", "run_order": 0}, {"id": "p3", "run_order": 2}]


def traces():
    return [{"id": "p1", "draw": 1, "trace": "go b"}, {"id": "p1", "draw": 0, "trace": "think"},
            {"id": "p2", "draw": 0, "trace": "think"}]


class Helpers(unittest.TestCase):
    def test_entropy_uniform_and_peaked(self):
        self.assertAlmostEqual(sc.entropy(lp(1 / 3, 1 / 3, 1 / 3)), math.log(3))
        self.assertLess(sc.entropy(lp(0.98, 0.01, 0.01)), 0.15)

    def test_summarize(self):
        r = sc.summarize(lp(0.1, 0.8, 0.1), "a")
        self.assertEqual(r["top_tool"], "b")
        self.assertFalse(r["top_is_gt"])
        self.assertAlmostEqual(r["p_gt"], 0.1)
        r = sc.summarize(lp(0.8, 0.1, 0.1), "a")
        self.assertTrue(r["top_is_gt"])


class Planning(unittest.TestCase):
    def test_plan_order_kinds_and_skips_points_without_traces(self):
        jobs = sc.plan(pts(), snaps(), traces())
        self.assertEqual([j["id"] for j in jobs], ["p1"] * 4 + ["p2"] * 3)  # p3 has no traces
        self.assertEqual([(j["kind"], j["draw"]) for j in jobs[:4]],
                         [("ctx", None), ("stored_R", None), ("draw", 0), ("draw", 1)])
        self.assertEqual(jobs[0]["text"], "")
        self.assertEqual(jobs[1]["text"], "stored")
        self.assertEqual(jobs[3]["text"], "go b")


class RunResume(unittest.TestCase):
    def setUp(self):
        self.out = os.path.join(tempfile.mkdtemp(), "scores.jsonl")
        self.jobs = sc.plan(pts(), snaps(), traces())

    def go(self, fn):
        done = sc.load_done(self.out, "m")
        sc.run(self.jobs, snaps(), done, fn, self.out, "m", log=lambda *a: None)

    def test_writes_every_job_with_fields(self):
        self.go(fake_score)
        recs = sc.load_jsonl(self.out)
        self.assertEqual(len(recs), 7)
        for k in ("id", "kind", "draw", "model", "gt_tool", "logp", "p_gt", "top_tool", "top_is_gt", "entropy"):
            self.assertIn(k, recs[0])
        draw1 = [r for r in recs if r["id"] == "p1" and r["draw"] == 1][0]
        self.assertEqual(draw1["top_tool"], "b")

    def test_resume_after_kill(self):
        calls = {"n": 0}

        def dying(snap, text):
            calls["n"] += 1
            if calls["n"] > 3:
                raise KeyboardInterrupt
            return fake_score(snap, text)

        with self.assertRaises(KeyboardInterrupt):
            self.go(dying)
        self.assertEqual(len(sc.load_jsonl(self.out)), 3)
        calls2 = {"n": 0}

        def counting(snap, text):
            calls2["n"] += 1
            return fake_score(snap, text)

        self.go(counting)
        recs = sc.load_jsonl(self.out)
        self.assertEqual(len(recs), 7)
        self.assertEqual(calls2["n"], 4)
        self.assertEqual(len({(r["id"], r["kind"], r["draw"]) for r in recs}), 7)

    def test_model_mismatch_is_error(self):
        self.go(fake_score)
        with self.assertRaises(ValueError):
            sc.load_done(self.out, "other")


class Validation(unittest.TestCase):
    def rows(self, p_ctx, p_r, top_r="a"):
        return [{"snapshot": "p1", "condition": "ctx", "p_gt": str(p_ctx), "top_tool": "a"},
                {"snapshot": "p1", "condition": "ctx+R", "p_gt": str(p_r), "top_tool": top_r}]

    def test_pass_within_tolerance(self):
        rows, ok = sc.validate(["p1"], snaps(), self.rows(0.80, 0.61), fake_score, 0.05)
        self.assertTrue(ok)

    def test_fail_on_large_diff(self):
        _, ok = sc.validate(["p1"], snaps(), self.rows(0.80, 0.30), fake_score, 0.05)
        self.assertFalse(ok)

    def test_fail_on_top_tool_mismatch(self):
        _, ok = sc.validate(["p1"], snaps(), self.rows(0.80, 0.60, top_r="b"), fake_score, 0.05)
        self.assertFalse(ok)



class SelfCheck(unittest.TestCase):
    def test_identical_scorers_pass(self):
        rows, ok = sc.self_check(["p1", "p2"], snaps(), fake_score, fake_score, 0.05)
        self.assertTrue(ok)
        self.assertEqual(len(rows), 4)

    def test_fail_on_large_diff(self):
        ref = lambda s, t: lp(0.5, 0.4, 0.1) if t == "" else fake_score(s, t)
        self.assertFalse(sc.self_check(["p1"], snaps(), fake_score, ref, 0.05)[1])

    def test_fail_on_top_tool_mismatch(self):
        ref = lambda s, t: lp(0.1, 0.8, 0.1)
        self.assertFalse(sc.self_check(["p1"], snaps(), fake_score, ref, 1.0)[1])

class RealFiles(unittest.TestCase):
    def test_validate_ids_exist_and_dry_plan(self):
        s, c = HERE / "inputs" / "snapshots.jsonl", HERE / "inputs" / "rq4_scores.csv"
        if not (s.exists() and c.exists()):
            self.skipTest("inputs missing")
        snp = sc.load_snapshots(s)
        rows = list(csv.DictReader(open(c, newline="", encoding="utf-8")))
        have = {(r["snapshot"], r["condition"]) for r in rows}
        for sid in ("t17_a1", "t48_a0", "t42_a8"):
            self.assertIn(sid, snp)
            self.assertIn((sid, "ctx"), have)
            self.assertIn((sid, "ctx+R"), have)


if __name__ == "__main__":
    unittest.main()
