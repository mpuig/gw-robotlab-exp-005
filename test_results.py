import unittest

from results import (
    calculate,
    contrasts,
    frame_metrics,
    geometric_trace,
    passes,
    qualifying,
)


class ResultsTest(unittest.TestCase):
    def test_original_vs_400_gate(self):
        groups = {
            k: {"pairs": dict(lost=0, fixed=0)} for k in ("known", "local", "held_out")
        }
        losses = dict.fromkeys(groups, 0)
        self.assertFalse(passes(groups, losses))
        groups["held_out"]["pairs"]["fixed"] = 1
        self.assertTrue(passes(groups, losses))
        self.assertFalse(passes(groups, dict(losses, local=1)))
        groups["known"]["pairs"]["lost"] = 1
        self.assertFalse(passes(groups, losses))
        self.assertTrue(passes({"held_out": groups["held_out"]}, losses))
        with self.assertRaisesRegex(ValueError, "roster mismatch"):
            calculate([])

    def test_disagreement_and_times(self):
        stats = contrasts(
            ["A", "B", "C"],
            [None, 500, 520, None, 540, None],
            [500, None, 500, None, None, 500],
        )
        self.assertEqual(stats["lost"], dict(caught=1, invented=1, reference=2))
        self.assertEqual(stats["fixed"], dict(caught=0, invented=1, reference=1))
        self.assertEqual(
            stats["pair_changes"], {"A": ["lost", "fixed"], "C": ["fixed", "lost"]}
        )
        self.assertEqual(stats["delta_ms_histogram"], {40: 1})
        self.assertEqual((stats["fp"], stats["fn"], stats["agree"]), (2, 2, 2))

    def test_unknown_and_inside(self):
        flags = geometric_trace([0, 15, 25])
        row = dict(flags=flags, traces={"visual": "?011?1" + "1" * 795})
        self.assertEqual(
            frame_metrics([row], "visual", range(0, 4001, 5)),
            dict(
                inside=799,
                outside=2,
                fp=1,
                fn=1,
                unknown_inside=1,
                unknown_outside=1,
                episodes_unknown=1,
                agree=797,
            ),
        )

    def test_phase_and_late_delivery(self):
        grid = range(50, 4001, 100)
        self.assertIsNone(qualifying("0" * 34 + "?11111", grid))
        self.assertEqual(qualifying("0" * 34 + "111111", grid), 3950)
