import json
import os
import tempfile
import unittest
from pathlib import Path

import sample_traces as st

HERE = Path(__file__).resolve().parent


def pts():
    ids = [("a1", "A1"), ("b2", "A1"), ("c3", "A2"), ("d4", "B"), ("e5", "C")]
    return [{"id": i, "tier": t, "run_order": k} for k, (i, t) in enumerate(ids)]


def snaps():
    return {i: {"id": i, "system": "s", "messages": [], "gt_args": {}} for i in "a1 b2 c3 d4 e5".split()}


class FakeGen:
    def __init__(self, fail_after=None):
        self.calls, self.fail_after = [], fail_after

    def __call__(self, snap, seed):
        if self.fail_after is not None and len(self.calls) >= self.fail_after:
            raise KeyboardInterrupt("simulated kill")
        self.calls.append((snap["id"], seed))
        return {"stripped": f"trace {snap['id']} {seed}", "raw": f"raw {seed}",
                "truncated": seed % 2 == 1, "n_tokens": 5}


def read(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


class Planning(unittest.TestCase):
    def test_tier_filter_and_counts(self):
        jobs = st.make_plan(pts(), ["A1", "B"], 3, 20000)
        self.assertEqual({j["id"] for j in jobs}, {"a1", "b2", "d4"})
        self.assertEqual(len(jobs), 9)

    def test_seeds_unique_and_deterministic(self):
        jobs = st.make_plan(pts(), ["A1", "A2", "B", "C"], 8, 20000)
        seeds = [j["seed"] for j in jobs]
        self.assertEqual(len(seeds), len(set(seeds)))
        self.assertEqual(seeds, [j["seed"] for j in st.make_plan(pts(), ["A1", "A2", "B", "C"], 8, 20000)])

    def test_seed_independent_of_tier_selection(self):
        full = {(j["id"], j["draw"]): j["seed"] for j in st.make_plan(pts(), ["A1", "A2", "B", "C"], 4, 20000)}
        part = {(j["id"], j["draw"]): j["seed"] for j in st.make_plan(pts(), ["B"], 4, 20000)}
        for k, v in part.items():
            self.assertEqual(full[k], v)

    def test_no_collision_with_prem_seeds(self):
        jobs = st.make_plan(pts(), ["A1", "A2", "B", "C"], 8, 20000)
        self.assertTrue(all(j["seed"] >= 20000 for j in jobs))

    def test_bad_n(self):
        with self.assertRaises(ValueError):
            st.make_plan(pts(), ["A1"], 101, 0)

    def test_limit_points_keeps_run_order(self):
        jobs = st.make_plan(pts(), ["A1", "A2"], 2, 0, limit_points=2)
        self.assertEqual([j["id"] for j in jobs], ["a1", "a1", "b2", "b2"])


class RunAndResume(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.out = os.path.join(self.d, "traces.jsonl")
        self.jobs = st.make_plan(pts(), ["A1", "A2"], 2, 20000)  # 6 jobs

    def go(self, gen):
        done = st.load_done(self.out, "m")
        st.run(self.jobs, snaps(), done, gen, self.out, "m", "abc123", log=lambda *a: None)

    def test_writes_all_with_fields(self):
        self.go(FakeGen())
        recs = read(self.out)
        self.assertEqual(len(recs), 6)
        r = recs[0]
        for k in ("id", "draw", "seed", "tier", "model", "model_commit", "trace", "trace_raw",
                  "truncated", "n_tokens", "gen_seconds"):
            self.assertIn(k, r)
        self.assertTrue(any(x["truncated"] for x in recs))  # flag is recorded, not dropped

    def test_resume_after_kill_no_duplicates_no_regeneration(self):
        with self.assertRaises(KeyboardInterrupt):
            self.go(FakeGen(fail_after=3))
        self.assertEqual(len(read(self.out)), 3)
        g2 = FakeGen()
        self.go(g2)
        recs = read(self.out)
        self.assertEqual(len(recs), 6)
        self.assertEqual(len({(r["id"], r["draw"]) for r in recs}), 6)
        self.assertEqual(len(g2.calls), 3)

    def test_complete_file_calls_generator_zero_times(self):
        self.go(FakeGen())
        g = FakeGen()
        self.go(g)
        self.assertEqual(g.calls, [])

    def test_torn_final_line_is_dropped(self):
        self.go(FakeGen(fail_after=2) if False else FakeGen())
        with open(self.out, "a", encoding="utf-8") as f:
            f.write('{"id": "a1", "dr')
        done = st.load_done(self.out, "m")
        self.assertEqual(len(done), 6)
        self.assertEqual(len(read(self.out)), 6)

    def test_corrupt_middle_line_is_error(self):
        self.go(FakeGen())
        lines = open(self.out, encoding="utf-8").read().split("\n")
        lines[1] = "{garbage"
        open(self.out, "w", encoding="utf-8").write("\n".join(lines))
        with self.assertRaises(ValueError):
            st.load_done(self.out, "m")

    def test_model_mismatch_is_error(self):
        self.go(FakeGen())
        with self.assertRaises(ValueError):
            st.load_done(self.out, "other-model")


class RealFiles(unittest.TestCase):
    def test_dry_run_on_real_points(self):
        p, s = HERE / "points.json", HERE / "inputs" / "snapshots.jsonl"
        if not (p.exists() and s.exists()):
            self.skipTest("points.json / inputs missing")
        points, sn = st.load_points(p), st.load_snapshots(s)
        self.assertTrue(all(x["id"] in sn for x in points))
        jobs = st.make_plan(points, st.DEFAULT_TIERS, 8, 20000)
        self.assertEqual(len(jobs), 16 * 8)  # A1 9 + A2 3 + B 4 = 16 points

    def test_stripping_matches_stored_reasoning(self):
        """strip_reasoning(reasoning_raw) must equal the stored 'reasoning' for every snapshot,
        proving our stripped traces go through the same cleaning as Prem's."""
        replay_p, s = HERE / "vendor" / "airline_replay.json", HERE / "inputs" / "snapshots.jsonl"
        if not (replay_p.exists() and s.exists()):
            self.skipTest("vendor/airline_replay.json not present")
        import sys
        sys.path.insert(0, str(HERE / "vendor"))
        import common
        names = common.tool_names(common.load_replay(replay_p))
        bad = [x["id"] for x in st.load_snapshots(s).values()
               if common.strip_reasoning(x["reasoning_raw"], names, x["gt_args"]) != x["reasoning"]]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
