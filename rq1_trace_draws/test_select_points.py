import unittest
import select_points as sp


def snap(i, typ="WRITE"):
    return {"id": i, "task_id": "0", "k": 0, "gt_tool": "t", "gt_tool_type": typ}


def sc(ctx_p, ctx_gt, r_gt):
    return {"ctx": {"p_gt": ctx_p, "top_tool": "x", "top_is_gt": ctx_gt},
            "ctx+R": {"p_gt": 0.5, "top_tool": "y", "top_is_gt": r_gt}}


def base_b():
    """Four B-eligible points (2 WRITE, 2 READ) plus extras of each type."""
    snaps = [snap(f"w{i}", "WRITE") for i in range(3)] + [snap(f"r{i}", "READ") for i in range(3)]
    scores = {s["id"]: sc(1.0, True, True) for s in snaps}
    return snaps, scores


def tiers(snaps, scores, seed=0):
    return {p["id"]: p["tier"] for p in sp.assign_tiers(snaps, scores, seed)}


class TierRules(unittest.TestCase):
    def run_rule(self, extra_snap, extra_score):
        snaps, scores = base_b()
        snaps.append(extra_snap)
        scores[extra_snap["id"]] = extra_score
        return tiers(snaps, scores)[extra_snap["id"]]

    def test_a1(self):
        self.assertEqual(self.run_rule(snap("x"), sc(0.3, False, False)), "A1")

    def test_a1_boundary(self):
        self.assertEqual(self.run_rule(snap("x"), sc(0.5, True, False)), "A2")

    def test_a2(self):
        self.assertEqual(self.run_rule(snap("x"), sc(0.9, True, False)), "A2")

    def test_fallback_is_c(self):
        self.assertEqual(self.run_rule(snap("x"), sc(0.8, False, False)), "C")

    def test_generic_beats_a1(self):
        self.assertEqual(self.run_rule(snap("x", "GENERIC"), sc(0.0, False, False)), "C")


class BSelection(unittest.TestCase):
    def test_two_write_two_read_and_rest_c(self):
        snaps, scores = base_b()
        t = tiers(snaps, scores)
        b = [i for i, v in t.items() if v == "B"]
        self.assertEqual(len(b), 4)
        self.assertEqual(sum(i.startswith("w") for i in b), 2)
        self.assertEqual(sum(i.startswith("r") for i in b), 2)
        self.assertEqual(sum(v == "C" for v in t.values()), 2)

    def test_deterministic_per_seed(self):
        snaps, scores = base_b()
        self.assertEqual(tiers(snaps, scores, 0), tiers(snaps, scores, 0))

    def test_too_few_candidates_fails(self):
        snaps = [snap("w0"), snap("w1"), snap("r0", "READ")]
        scores = {s["id"]: sc(1.0, True, True) for s in snaps}
        with self.assertRaises(ValueError):
            sp.assign_tiers(snaps, scores, 0)


class OrderingAndErrors(unittest.TestCase):
    def test_run_order(self):
        snaps, scores = base_b()
        snaps += [snap("a_late"), snap("a_early")]
        scores["a_late"] = sc(0.1, False, False)
        scores["a_early"] = sc(0.1, False, False)
        pts = sp.assign_tiers(snaps, scores, 0)
        self.assertEqual([p["run_order"] for p in pts], list(range(len(pts))))
        order = [p["tier"] for p in pts]
        self.assertEqual(order, sorted(order, key=sp.TIER_ORDER.index))
        a1 = [p["id"] for p in pts if p["tier"] == "A1"]
        self.assertEqual(a1, ["a_early", "a_late"])

    def test_missing_score_row_fails(self):
        snaps, scores = base_b()
        snaps.append(snap("x"))
        with self.assertRaises(ValueError):
            sp.assign_tiers(snaps, scores, 0)

    def test_parse_bool(self):
        self.assertTrue(sp.parse_bool("True"))
        self.assertFalse(sp.parse_bool("False"))
        with self.assertRaises(ValueError):
            sp.parse_bool("true")


if __name__ == "__main__":
    unittest.main()