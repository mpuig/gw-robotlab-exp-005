"""Freeze, audit and stream EXP-003 v1 into immutable, resumable pair shards."""

import argparse
from datetime import UTC, datetime
import fcntl
from io import BytesIO
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
import zlib

import mujoco as mj
import numpy as np
from develop import VIEWS, ROOT, locked, obstruct, renders, scene
from pilot import require, sha, verify_states
from rgb_development import predict
from scoring import FULL, first_delivery

LAB = ROOT.parent / "gw-robotlab-exp-003"
SOURCE = LAB / "runs/exp003-v1"
LOCK = ROOT / "freeze.json"
ARMS = ("BASELINE", "CANDIDATE")
CONDITIONS = ("clear", "shadowless", "covered")
JUDGES = ("mask", "learned")
STREAMS = [".".join(p) for p in product(VIEWS, CONDITIONS, JUDGES)]
GRIDS = {
    f"{rate}hz_{phase}": FULL[phase :: 500 // rate]
    for rate in (25, 5, 50)
    for phase in (0, 250 // rate)
}
UNION = sorted(set().union(*GRIDS.values()))
CODES = {False: "0", True: "1", None: "?"}


def now():
    return datetime.now(UTC).isoformat()


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha(path.read_bytes())


def encode(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False) + "\n").encode()


def publish(path, data):
    # Hard link only after a complete write. Never replace an existing output.
    with tempfile.NamedTemporaryFile(dir=path.parent) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
        os.link(f.name, path)


def manifest():
    locked()
    _, meta = scene()
    require(meta["xml_sha256"] == digest(LAB / "assets/workcell.xml"), "workcell")
    local = "PROTOCOL.md formal.py upstream.py scoring.py pilot.py rgb_mask.py develop.py rgb_development.py lock_split.py challenge.py development/PLAN.md development/split.json development/training.json development/challenge.json pyproject.toml uv.lock".split()
    external = "freeze/inputs.json freeze/roster.json freeze/seal.json freeze/seed.txt runs/exp003-v1/complete.json runs/exp003-v1/run.json evidence/v1/audit.json".split()
    require(
        digest(SOURCE / "complete.json")
        == read(LAB / "evidence/v1/audit.json")["archive_sha256"],
        "archive",
    )
    cases = read(LAB / "freeze/roster.json")["cases"]
    hashes = read(SOURCE / "complete.json")["pairs"]
    require([c["id"] for c in cases] == list(hashes) and len(cases) == 433, "roster")
    return dict(
        scene=meta,
        local={p: digest(ROOT / p) for p in local},
        exp003={p: digest(LAB / p) for p in external},
        cases=[dict(**c, pair_sha256=hashes[c["id"]]) for c in cases],
        grids={k: [g.start, g.stop, g.step, len(g)] for k, g in GRIDS.items()},
    )


def frozen():
    lock = read(LOCK)
    require(lock["inputs"] == manifest(), "freeze mismatch")
    return lock["inputs"]["cases"]


def audit():
    return json.loads(
        subprocess.check_output([sys.executable, "-B", str(ROOT / "upstream.py")])
    )


def score(changes, traces):
    require(
        set(traces) == set(STREAMS)
        and all(
            len(t) == len(UNION) and not set(t) - set("01?") for t in traces.values()
        ),
        "bad traces",
    )
    flags = np.zeros(len(FULL), bool)
    flags[changes] = True
    flags = np.cumsum(flags) % 2 == 1
    times = {}
    for name, g in GRIDS.items():
        sampled = flags[list(g)].tolist()
        times[name] = dict(sampled=first_delivery(g, sampled, grid=g))
        for k, t in traces.items():
            values = [t[i // 5] == "1" for i in g]
            times[name][k] = first_delivery(g, values, grid=g)
    return first_delivery(FULL, flags, grid=FULL), times


def crop_key(view, variant, t):
    if variant == "covered" and not 2000 <= t < 2200:
        variant = "clear"
    return f"{view}.{variant}.{t}"


def episode(m, renderer, models, case, arm, pair, out):
    folder = SOURCE / case["id"]
    path = folder / f"{arm}.npz"
    row = pair[arm]
    require(digest(path) == row["file_sha256"], "trace hash")
    with np.load(path) as trace:
        # EXP-003 records the complete states hash rather than a separate final vector.
        require(sha(trace["states"].tobytes()) == row["states_sha256"], "states hash")
        states, flags, full = verify_states(
            m, trace, dict(**row, final={"state": trace["states"][-1]})
        )
    changes = np.flatnonzero(np.diff(flags, prepend=False)).tolist()
    traces = {k: [] for k in STREAMS}
    previous = {}
    saved = {}
    ticks = {v: [] for v in VIEWS}

    def keep(key, frame):
        if key not in saved:
            saved[key] = sha(frame.tobytes())
            out.writestr(
                f"{arm}/{key}", zlib.compress(frame[:432, 208:448].tobytes(), 2)
            )

    for t, v, clear, shadowless in renders(m, renderer, states, UNION):
        ticks[v].append(t)
        nominal = predict(clear, v, models[v])
        for variant, image in zip(
            CONDITIONS, (clear, shadowless, obstruct(clear, t)), strict=True
        ):
            guesses = nominal if image is clear else predict(image, v, models[v])
            for judge, value in zip(JUDGES, guesses, strict=True):
                traces[f"{v}.{variant}.{judge}"].append(CODES[value])
            key = crop_key(v, variant, t)
            for name, grid in GRIDS.items():
                if t not in grid:
                    continue
                slot = (v, variant, name)
                if slot in previous:
                    old, status, frame = previous[slot]
                    if guesses != status or any(
                        t - grid.step < c <= t for c in changes
                    ):
                        keep(old, frame)
                        keep(key, image)
                previous[slot] = key, guesses, image
    require(all(ts == UNION for ts in ticks.values()), "invalid capture grid")
    traces = {k: "".join(t) for k, t in traces.items()}
    check, times = score(changes, traces)
    require(check == full, "full dwell mismatch")
    return dict(
        arm=arm,
        trace_sha256=row["file_sha256"],
        motion_s=row["motion_s"],
        changes=changes,
        full=full,
        times=times,
        traces=traces,
        frames=saved,
    )


def shard(m, renderer, models, case, lock):
    path = SOURCE / case["id"] / "pair.json"
    require(digest(path) == case["pair_sha256"], "pair hash")
    pair = read(path)
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        data = dict(case=case, lock=lock, started=now())
        data["episodes"] = [
            episode(m, renderer, models, case, a, pair, out) for a in ARMS
        ]
        data["ended"] = now()
        out.writestr("data.json", encode(data), compress_type=zipfile.ZIP_DEFLATED)
    blob = buf.getvalue()
    return sha(blob).encode() + b"\n" + blob


def unpack(path, case, lock):
    checksum, blob = path.read_bytes().split(b"\n", 1)
    require(checksum == sha(blob).encode(), "shard checksum")
    with zipfile.ZipFile(BytesIO(blob)) as z:
        data = json.loads(z.read("data.json"))
        require(
            data["case"] == case
            and data["lock"] == lock
            and [e["arm"] for e in data["episodes"]] == list(ARMS),
            "wrong shard",
        )
        return data


def run(dest):
    dest.mkdir(parents=True, exist_ok=True)
    with LOCK.open("rb") as mutex:
        fcntl.flock(mutex, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = frozen()
        lock = digest(LOCK)
        audit()
        print("Audit passed", now(), flush=True)
        models = read(ROOT / "development/training.json")["models"]
        m, _ = scene()
        size = 0
        with mj.Renderer(m, 480, 640) as renderer:
            for i, case in enumerate(cases, 1):
                path = dest / (case["id"] + ".pair")
                if not path.exists():
                    blob = shard(m, renderer, models, case, lock)
                    require(size + len(blob) < 2700000000, "disk budget")
                    publish(path, blob)
                unpack(path, case, lock)
                size += path.stat().st_size
                print(i, case["id"], size, now(), flush=True)
        frozen()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["freeze", "run", "verify"])
    parser.add_argument("--dest", type=Path, default=ROOT / "runs/formal")
    args = parser.parse_args()
    if args.command == "freeze":
        publish(LOCK, encode(dict(utc=now(), inputs=manifest())))
    elif args.command == "verify":
        frozen()
        audit()
    else:
        run(args.dest)
