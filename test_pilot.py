import json
import unittest
from itertools import product

import numpy as np

from pilot import ARMS, ROOT, STARTS, obstruct, summarize
from rgb_mask import classify
from scoring import CAPTURES, FULL, compare, first_delivery, frame_counts, pair_labels


class DwellTest(unittest.TestCase):
    def test_interval_not_frame_count(self):
        for grid in (FULL, CAPTURES):
            values = [False] * len(grid)
            count = 500 // grid.step
            values[-count:] = [True] * count
            self.assertIsNone(first_delivery(grid, values, grid=grid))
            values[-count - 1] = True
            self.assertEqual(first_delivery(grid, values, grid=grid), 4000)

    def test_reset_and_latch(self):
        for reset in [None, False]:
            values = [True] * len(CAPTURES)
            values[25] = values[52] = reset
            self.assertEqual(first_delivery(CAPTURES, values), 1020)

    def test_invalid_after_verification(self):
        values = [True] * len(CAPTURES)
        for ticks in [CAPTURES[:-1], [*CAPTURES[:-1], 3980], [*CAPTURES[:-1], 3999]]:
            with self.assertRaises(ValueError):
                first_delivery(ticks, values[: len(ticks)])
        with self.assertRaises(ValueError):
            first_delivery(CAPTURES, values[:-1])

    def test_sampling_can_hide_brief_exit(self):
        flags = [True] * len(FULL)
        flags[499] = False
        self.assertEqual(first_delivery(FULL, flags, grid=FULL), 1000)
        self.assertEqual(first_delivery(CAPTURES, flags[::20]), 500)

    def test_directions_and_unknowns(self):
        self.assertEqual(
            compare([500, None, 520], [None, 500, 530]),
            dict(misses=1, deliveries=2, fp=1, fn=1, agree=1, delta_ms=[-20]),
        )
        self.assertEqual(
            pair_labels([500, None, None, 500, None, None, 500, 500]),
            ["lost", "fixed", "neither", "both"],
        )
        self.assertEqual(
            frame_counts([None, None, True, False], [True, False, False, True]),
            dict(
                inside=2,
                outside=2,
                unknown_inside=1,
                unknown_outside=1,
                fp=1,
                fn=1,
                agree=0,
            ),
        )


class RGBTest(unittest.TestCase):
    def test_envelope_and_cover(self):
        image = np.zeros((480, 640, 3), np.uint8)
        image[210:280, 280:370] = (45, 95, 130)
        self.assertIsNone(classify(image))
        image[220:240, 310:330] = (210, 60, 6)
        for tick in [2000, 2180]:
            self.assertIsNone(classify(obstruct(image, tick)))
        for tick in [1980, 2200]:
            self.assertIs(classify(obstruct(image, tick)), True)
        image[180:200, 310:330] = (210, 60, 6)
        self.assertIs(classify(image), False)

    def test_invalid_frame(self):
        with self.assertRaises(ValueError):
            classify(np.zeros((480, 640), np.uint8))


class EvidenceTest(unittest.TestCase):
    def test_recompute_from_transition_ticks_and_traces(self):
        folder = ROOT / "evidence"
        rows = [
            json.loads(line)
            for line in (folder / "episodes.jsonl").read_text().splitlines()
        ]
        self.assertEqual(
            [(row["start"], row["arm"]) for row in rows], list(product(STARTS, ARMS))
        )
        for row in rows:
            changes = set(row["full_changes"])
            state = False
            flags = []
            for k in FULL:
                state ^= k in changes
                flags.append(state)
            self.assertEqual(
                first_delivery(FULL, flags, grid=FULL), row["first_ticks"]["full"]
            )
            self.assertEqual(
                row["traces"]["sampled"], "".join(str(int(v)) for v in flags[::20])
            )
            for name, s in row["traces"].items():
                self.assertEqual(len(s), 201)
                index = s.find("1" * 26)
                self.assertEqual(
                    row["first_ticks"][name], None if index < 0 else (index + 25) * 20
                )
        saved = json.loads((folder / "summary.json").read_text())
        saved.pop("metadata")
        self.assertEqual(summarize(rows), saved)
        self.assertEqual(
            saved["parity"], dict(checked=328, exact=328, max_abs=0, changed_pixels=0)
        )
