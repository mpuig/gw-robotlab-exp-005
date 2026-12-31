"""Development diagnostic: subsample archived inside flags, without rendering."""

import hashlib
import json
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1] / "gw-robotlab-exp-003"


def read():
    for row in json.loads((LAB / "freeze/roster.json").read_text())["cases"]:
        folder = LAB / "runs/exp003-v1" / row["id"]
        pair = json.loads((folder / "pair.json").read_text())
        for arm in ("BASELINE", "CANDIDATE"):
            record = pair[arm]
            path = folder / (arm + ".npz")
            assert record["valid"] and record["trace_verified"]
            assert (
                hashlib.sha256(path.read_bytes()).hexdigest() == record["file_sha256"]
            )
            with np.load(path) as f:
                np.testing.assert_array_equal(f["ticks"], np.arange(4001))
                flags = f["inside"]
            assert flags.dtype == bool and flags.shape == (4001,)
            expected = round(record["delivery_s"] * 500) if record["D"] else -1
            yield flags, expected


def sample(flags, hz):
    # Each column is one possible starting phase. Require a full second
    # between first and last positive samples, not just hz positive frames.
    step = 500 // hz
    grid = np.pad(flags, ((0, 0), (0, step - 1))).reshape(len(flags), -1, step)
    totals = np.pad(grid.cumsum(axis=1), ((0, 0), (1, 0), (0, 0)))
    ok = totals[:, hz + 1 :] - totals[:, : -hz - 1] == hz + 1
    first = (ok.argmax(axis=1) + hz) * step + np.arange(step)
    return np.where(ok.any(axis=1), first, -1)


if __name__ == "__main__":
    flags, ticks = map(np.array, zip(*read(), strict=True))
    assert len(flags) == 866
    np.testing.assert_array_equal(sample(flags, 500)[:, 0], ticks)
    for hz in (5, 25, 50):
        sampled = sample(flags, hz)
        diff = sampled - ticks[:, None]
        shared = (sampled >= 0) & (ticks[:, None] >= 0)
        print(
            json.dumps(
                dict(
                    hz=hz,
                    phases=sampled.shape[1],
                    episodes=len(flags),
                    verdict_changes=int(
                        ((sampled >= 0) != (ticks[:, None] >= 0)).sum()
                    ),
                    delivered=int((ticks >= 0).sum()),
                    earlier_in_any_phase=int(((diff < 0) & shared).any(axis=1).sum()),
                    earliest_delta_ms=int(diff[shared].min() * 2),
                    latest_delta_ms=int(diff[shared].max() * 2),
                )
            )
        )
