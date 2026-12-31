import json
import unittest
from itertools import product
from unittest.mock import patch

import numpy as np

from develop import TRAIN_TICKS, groups
from lock_split import LOCK, locked
from pilot import ARMS, STARTS, VIEWS, obstruct, sha, summarize
from rgb_development import MAX_GAP, fit, observe, predict
from scoring import CAPTURES, FULL, first_delivery


class DevelopmentRGBTest(unittest.TestCase):
    def frame(self, top, color=(255, 164, 81)):
        rgb = np.zeros((480, 640, 3), np.uint8)
        rgb[189:258, 274:366] = (45, 95, 130)
        rgb[top : top + 24, 312:328] = color
        return rgb

    def test_bright_dark_and_suspended(self):
        for color in [(255, 164, 81), (105, 35, 10)]:
            self.assertIs(observe(self.frame(222, color), "overhead")[0], True)
            self.assertIs(observe(self.frame(208, color), "overhead")[0], False)
        with self.assertRaises(ValueError):
            observe(self.frame(222).astype(float), "overhead")

    def test_learned_uses_features_not_envelope_and_abstains(self):
        # Both boxes pass the overview mask, but occupy different cells.
        images = [self.frame(208), self.frame(222)]
        samples = [
            (observe(rgb, "overview")[1], label) for label, rgb in enumerate(images)
        ]
        with self.assertRaises(ValueError):
            fit(samples[:1])
        model = fit(samples)
        self.assertEqual(model, fit(samples))
        for label, rgb in enumerate(images):
            self.assertEqual(predict(rgb, "overview", model), (True, bool(label)))
            self.assertEqual(
                predict(obstruct(rgb, 2000), "overview", model), (None, None)
            )


class DevelopmentEvidenceTest(unittest.TestCase):
    def test_group_lock(self):
        split = locked()
        train, validation = split["train"], split["validation"]
        self.assertEqual((len(train), len(validation)), (80, 20))
        self.assertEqual(set(train + validation), {f"S{i:03}" for i in range(1, 101)})
        self.assertTrue(set(STARTS) <= set(train))
        self.assertFalse(set(STARTS) & set(groups()[0]))
        with patch("lock_split.LOCK") as changed:
            changed.read_text.return_value = json.dumps(
                dict(split, validation=validation[::-1])
            )
            with self.assertRaises(ValueError):
                groups()

    def test_evidence(self):
        training, validation = groups()
        fitted = json.loads((LOCK.parent / "training.json").read_text())
        self.assertEqual(fitted["split_sha256"], sha(LOCK.read_bytes()))
        self.assertEqual(fitted["ticks"], TRAIN_TICKS)
        self.assertEqual(fitted["max_gap"], MAX_GAP)
        for view in VIEWS:
            p = fitted["models"][view]
            self.assertEqual(len(p["weights"]), 320)
            self.assertEqual(
                p["inside"] + p["outside"] + p["unknown"],
                2 * len(TRAIN_TICKS) * len(fitted["episodes"]),
            )
        rows = [
            json.loads(line)
            for line in (LOCK.parent / "episodes.jsonl").read_text().splitlines()
        ]
        for starts, episodes in [(training, fitted["episodes"]), (validation, rows)]:
            self.assertEqual(
                [(r["start"], r["arm"]) for r in episodes], list(product(starts, ARMS))
            )
        for row in rows:
            inside = False
            flags = []
            for tick in FULL:
                inside ^= tick in row["full_changes"]
                flags.append(inside)
            self.assertEqual(
                first_delivery(FULL, flags, grid=FULL), row["first_ticks"]["full"]
            )
            self.assertEqual(
                row["traces"]["sampled"], "".join(str(int(flags[t])) for t in CAPTURES)
            )
            self.assertEqual(len(row["traces"]), 13)
            for name, trace in row["traces"].items():
                values = [{"0": False, "1": True, "?": None}[c] for c in trace]
                self.assertEqual(
                    first_delivery(CAPTURES, values), row["first_ticks"][name]
                )
                if "_covered_" in name:
                    nominal = row["traces"][name.replace("_covered_", "_nominal_")]
                    self.assertEqual(trace, nominal[:100] + "?" * 10 + nominal[110:])
        summary = json.loads((LOCK.parent / "summary.json").read_text())
        summary.pop("metadata")
        self.assertEqual(summary, summarize(rows))
        self.assertEqual(summary["parity"], dict(checked=820, exact=820))
