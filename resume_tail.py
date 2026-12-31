"""Resume the frozen run after the 419-pair storage stop; no scoring changes."""

import argparse
import fcntl
from pathlib import Path
import shutil

import formal

LIMIT = 3_000_000_000


def resume(dest):
    with formal.LOCK.open("rb") as mutex:
        fcntl.flock(mutex, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = formal.frozen()
        lock = formal.digest(formal.LOCK)
        formal.audit()
        paths = [dest / (case["id"] + ".pair") for case in cases]
        existing = set(dest.glob("*.pair"))
        n = len(existing)
        formal.require(n >= 419 and existing == set(paths[:n]), "unexpected prefix")
        size = 0
        for path, case in zip(paths[:n], cases[:n], strict=True):
            formal.unpack(path, case, lock)
            size += path.stat().st_size
        print("Verified prefix", n, size, formal.now(), flush=True)
        formal.require(size < LIMIT, "disk budget")
        if n == len(cases):
            return
        formal.require(shutil.disk_usage(dest).free > LIMIT - size, "free space")
        models = formal.read(formal.ROOT / "development/training.json")["models"]
        m, _ = formal.scene()
        with formal.mj.Renderer(m, 480, 640) as renderer:
            for i in range(n, len(cases)):
                path, case = paths[i], cases[i]
                blob = formal.shard(m, renderer, models, case, lock)
                formal.require(size + len(blob) < LIMIT, "disk budget")
                formal.publish(path, blob)
                formal.unpack(path, case, lock)
                size += path.stat().st_size
                print(i + 1, case["id"], size, formal.now(), flush=True)
        formal.frozen()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=formal.ROOT / "runs/formal")
    resume(parser.parse_args().dest)
