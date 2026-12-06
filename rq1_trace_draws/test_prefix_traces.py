import json
import math
import os
import tempfile
import unittest

import analyze_prefix as ap
import prefix_traces as pt

TEXT = "First I check the user. Then the reservation looks fine! So I should cancel it."


def lp(**p):
    return {k: math.log(v) for k, v in p.items()}


class Cut(unittest.TestCase):
    def test_ends(self):
        self.assertEqual(pt.cut_prefix(TEXT, 0), "")
        self.assertEqual(pt.cut_prefix(TEXT, 1.0), TEXT)
        self.assertEqual(pt.cut_prefix("", 0.5), "")

    def test_cuts_back_to_sentence_end(self):
        self.assertEqual(pt.cut_prefix(TEXT, 0.5), "First I check the user.")
        self.assertEqual(pt.cut_prefix(TEXT, 0.8), "First I check the user. Then the reservation looks fine!")

    def test_prefix_and_monotone(self):
        prev = ""
        for f in (0.1, 0.25, 0.5, 0.75, 0.9, 1.0):
            p = pt.cut_prefix(TEXT, f)
            self.assertTrue(TEXT.startswith(p))
            self.assertGreaterEqual(len(p), len(prev))
            prev = p

    def test_no_sentence_end_falls_back_to_word(self):
        self.assertEqual(pt.cut_prefix("alpha beta gamma delta", 0.5), "alpha beta")


class Plan(unittest.TestCase):
    def test_skips_truncated_unless_asked(self):
        tr = [{"id": "p1", "draw": 0, "trace": TEXT, "truncated": False},
              {"id": "p1", "draw": 1, "trace": TEXT, "truncated": True}]
        self.assertEqual(len(pt.plan(tr, [0.5, 1.0])), 2)
        self.assertEqual(len(pt.plan(tr, [0.5, 1.0], include_truncated=True)), 4)

    def test_resume_and_model_check(self):
        jobs = pt.plan([{"id": "p1", "draw": 0, "trace": TEXT}], [0.5, 1.0])
        snaps = {"p1": {"gt_tool": "a"}}
        fn = lambda s, t: lp(a=0.7, b=0.3) if t == TEXT else lp(a=0.2, b=0.8)
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "o.jsonl")
            pt.run(jobs[:1], snaps, set(), fn, out, "m", log=lambda *_: None)
            done = pt.load_done(out, "m")
            pt.run(jobs, snaps, done, fn, out, "m", log=lambda *_: None)
            recs = [json.loads(l) for l in open(out)]
            self.assertEqual([(r["frac"], r["top_tool"]) for r in recs], [(0.5, "b"), (1.0, "a")])
            with self.assertRaises(ValueError):
                pt.load_done(out, "other")


class Analyze(unittest.TestCase):
    def test_curve_and_check(self):
        scores = [{"id": "p1", "kind": "ctx", "draw": None, "gt_tool": "a", "top_tool": "b", "top_is_gt": False,
                   "logp": lp(a=0.2, b=0.8), "p_gt": 0.2},
                  {"id": "p1", "kind": "draw", "draw": 0, "gt_tool": "a", "top_tool": "a", "top_is_gt": True,
                   "logp": lp(a=0.9, b=0.1), "p_gt": 0.9},
                  {"id": "p1", "kind": "draw", "draw": 1, "gt_tool": "a", "top_tool": "b", "top_is_gt": False,
                   "logp": lp(a=0.4, b=0.6), "p_gt": 0.4}]
        prefix = [{"id": "p1", "draw": 0, "frac": 0.5, "top_tool": "a", "logp": lp(a=0.6, b=0.4), "p_gt": 0.6},
                  {"id": "p1", "draw": 0, "frac": 1.0, "top_tool": "a", "logp": lp(a=0.9, b=0.1), "p_gt": 0.9},
                  {"id": "p1", "draw": 1, "frac": 0.5, "top_tool": "a", "logp": lp(a=0.6, b=0.4), "p_gt": 0.6},
                  {"id": "p1", "draw": 1, "frac": 1.0, "top_tool": "b", "logp": lp(a=0.4, b=0.6), "p_gt": 0.41}]
        recs, _, maxdiff, n = ap.build(prefix, scores)
        self.assertEqual(n, 2)
        self.assertAlmostEqual(maxdiff, 0.01)
        self.assertEqual(ap.split_points(recs), {"p1"})
        c = {r["frac"]: r for r in ap.curve(recs, [0.0, 0.5, 1.0])}
        self.assertAlmostEqual(c[0.0]["settled"], 0.5)   # ctx top b: matches draw 1 only
        self.assertAlmostEqual(c[0.5]["settled"], 0.5)   # both at a: matches draw 0 only
        self.assertAlmostEqual(c[1.0]["settled"], 1.0)
        self.assertAlmostEqual(c[0.5]["gold"], 1.0)


if __name__ == "__main__":
    unittest.main()
