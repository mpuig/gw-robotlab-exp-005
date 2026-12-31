import tempfile
import unittest
from pathlib import Path

from formal import GRIDS, STREAMS, UNION, crop_key, publish, score, unpack


class FormalTest(unittest.TestCase):
    def test_shared_capture_grid(self):
        self.assertEqual(UNION, list(range(0, 4001, 5)))
        self.assertEqual(
            {k: len(g) for k, g in GRIDS.items()},
            {
                "25hz_0": 201,
                "25hz_10": 200,
                "5hz_0": 41,
                "5hz_50": 40,
                "50hz_0": 401,
                "50hz_5": 400,
            },
        )
        self.assertEqual(crop_key("overview", "covered", 2200), "overview.clear.2200")
        self.assertEqual(crop_key("overview", "covered", 2000), "overview.covered.2000")

    def test_six_samples_and_hidden_exit(self):
        stream = "1" * len(UNION)
        traces = dict.fromkeys(STREAMS, stream)
        traces[STREAMS[0]] = stream[:100] + "?" + stream[101:]
        full, times = score([0, 497, 498], traces)
        self.assertEqual(full, 998)
        for name, g in GRIDS.items():
            self.assertEqual(times[name]["sampled"], g.start + 500)
            self.assertEqual(
                times[name][STREAMS[0]], 500 + g.start if g.start else 1000 + g.step
            )
        traces[STREAMS[0]] = stream[:-1]
        with self.assertRaises(ValueError):
            score([], traces)

    def test_corrupt_shard_no_overwrite(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path = Path(folder) / "example.pair"
            publish(path, b"bad\nshard")
            with self.assertRaises(FileExistsError):
                publish(path, b"new")
            with self.assertRaisesRegex(ValueError, "checksum"):
                unpack(path, {}, "seal")
