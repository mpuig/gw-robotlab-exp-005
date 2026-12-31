"""Lock EXP-001 groups without reading any episode contents."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT.parent / "gw-robotlab-exp-001/runs/exp001-v1"
LOCK = ROOT / "development/split.json"
PILOT = ("S020", "S042", "S071", "S072")


def partition():
    starts = {f"S{i:03}" for i in range(1, 101)}
    if {p.name for p in (ARCHIVE / "episodes").iterdir() if p.is_dir()} != starts:
        raise ValueError("Unexpected EXP-001 roster")
    prefix = "EXP005-development-v1:"
    ranked = sorted(
        starts.difference(PILOT),
        key=lambda s: hashlib.sha256((prefix + s).encode()).digest(),
    )
    return dict(
        archive="exp001-v1",
        sha256_prefix=prefix,
        group="start (both openings, all times, views and variants)",
        train=list(PILOT) + ranked[20:],
        validation=ranked[:20],
    )


def locked():
    split = json.loads(LOCK.read_text())
    if split != partition():
        raise ValueError("Split differs from deterministic lock")
    return split


if __name__ == "__main__":
    LOCK.parent.mkdir(exist_ok=True)
    with LOCK.open("x") as f:
        print(json.dumps(partition(), indent=2), file=f)
