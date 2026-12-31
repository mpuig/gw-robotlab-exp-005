"""Check the report's claims against the compact, non-rendering evidence."""

from collections import Counter
import unittest

from results import GRIDS, OUTPUT, STREAMS, load_pairs, read


class AssessmentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = {p["case"]["id"]: p["episodes"] for p in load_pairs(OUTPUT)}
        cls.metrics = read(OUTPUT / "metrics.json")["metrics"]

    def test_all_verdicts_and_blockers(self):
        self.assertEqual(len(self.pairs), 433)
        self.assertEqual(len(self.metrics), 79)
        for result in self.metrics.values():
            self.assertFalse(result["replace"] or result["diagnostic_400"])
            self.assertEqual(result["groups"]["known"]["S030"], "lost")
            for suite, row in result["groups"].items():
                reference = self.metrics["full"]["groups"][suite]
                self.assertEqual(row["pairs"], reference["pairs"])
                for key in ("vs_full", "vs_sampled"):
                    if key in row:
                        self.assertEqual(row[key]["agree"], reference["episodes"])
                        self.assertEqual(row[key]["pair_changes"], {})
        held_out = {
            sid: (a["full"] is not None, b["full"] is not None)
            for sid, (a, b) in self.pairs.items()
            if sid.startswith("H")
        }
        self.assertEqual(Counter(held_out.values())[(True, True)], 159)
        for status, ids in [
            ((True, False), range(116, 127)),
            ((False, True), range(286, 296)),
        ]:
            self.assertEqual(
                {k for k, v in held_out.items() if v == status},
                {f"H{i}" for i in ids},
            )

    def test_sampling_and_visibility(self):
        for episodes in self.pairs.values():
            for e in episodes:
                t = e["traces"]
                for stream in STREAMS:
                    self.assertEqual(t[stream], t[stream.replace("mask", "learned")])
                self.assertEqual(
                    "?" in t["overhead.clear.mask"][::4], e["full"] is None
                )
                if e["full"] is None:
                    self.assertEqual(e["changes"], [])
                    continue
                self.assertIn(e["changes"], ([2107, 2121, 2132], [2107, 2121, 2133]))
                for grid in GRIDS:
                    for stream, tick in e["times"][grid].items():
                        self.assertNotEqual(tick, e["full"], (grid, stream))
        baseline, candidate = self.pairs["S030"]
        self.assertEqual((baseline["full"], candidate["full"]), (2633, None))
        for grid, sampled, clear in [
            ("25hz_0", 2620, 2620),
            ("25hz_10", 2650, 2610),
            ("50hz_0", 2640, 2610),
            ("50hz_5", 2635, 2615),
        ]:
            times = baseline["times"][grid]
            self.assertEqual(times["sampled"], sampled)
            self.assertEqual(times["overview.clear.mask"], clear)


if __name__ == "__main__":
    unittest.main()
