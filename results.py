"""Build and independently check compact results. No rendering or controller calls."""

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
from io import BytesIO
import zipfile
import zlib

import numpy as np
from formal import (
    ARMS,
    CODES,
    CONDITIONS,
    FULL,
    GRIDS,
    JUDGES,
    LOCK,
    ROOT,
    SOURCE,
    STREAMS,
    UNION,
    VIEWS,
    audit,
    crop_key,
    digest,
    encode,
    frozen,
    publish,
    read,
    require,
    sha,
    unpack,
)
from rgb_development import predict
from scoring import compare, pair_labels

SUITES = {"known": 3, "local": 30, "held_out": 400}
LABELS = ("both", "fixed", "lost", "neither")
OUTPUT = ROOT / "assessment"


def geometric_trace(changes):
    require(
        sorted(set(changes)) == changes and set(changes) <= set(FULL), "invalid changes"
    )
    edges = [0, *changes, 4001]
    return "".join(
        str(i % 2) * (b - a) for i, (a, b) in enumerate(zip(edges, edges[1:]))
    )


def qualifying(trace, grid):
    require(len(trace) == len(grid), "incomplete grid")
    start = trace.find("1" * (500 // grid.step + 1))
    return None if start < 0 else grid[start] + 500


def captures(trace, grid):
    return trace[grid.start // 5 :: grid.step // 5]


def check_episode(e):
    flags = geometric_trace(e["changes"])
    require(e["full"] == qualifying(flags, FULL), "full time")
    require(
        set(e["traces"]) == set(STREAMS) and set(e["times"]) == set(GRIDS),
        "missing streams",
    )
    for stream, trace in e["traces"].items():
        require(len(trace) == len(UNION) and set(trace) <= set("01?"), "invalid trace")
        if ".covered." in stream:
            clear = e["traces"][stream.replace(".covered.", ".clear.")]
            require(
                trace[:400] + trace[440:] == clear[:400] + clear[440:], "patch window"
            )
    for name, g in GRIDS.items():
        times = {k: qualifying(captures(t, g), g) for k, t in e["traces"].items()}
        times["sampled"] = qualifying(flags[g.start :: g.step], g)
        require(times == e["times"][name], "first times")


def check_frames(z, e, models):
    """Reconstruct expected retention and rerun both frozen decisions from crops."""
    expected = set()
    for v in VIEWS:
        for variant in CONDITIONS:
            traces = [e["traces"][f"{v}.{variant}.{j}"] for j in JUDGES]
            for grid in GRIDS.values():
                for a, b in zip(grid, grid[1:]):
                    if any(a < c <= b for c in e["changes"]) or any(
                        t[a // 5] != t[b // 5] for t in traces
                    ):
                        expected.update(
                            [crop_key(v, variant, a), crop_key(v, variant, b)]
                        )
    require(expected == set(e["frames"]), "transition retention")
    frame = np.zeros((480, 640, 3), np.uint8)
    for k in sorted(expected):
        v, variant, t = k.split(".")
        frame[:432, 208:448] = extract(z, e["arm"], k)
        if variant == "covered":
            require((frame[165:315, 240:425] == 128).all(), "cover")
        guesses = predict(frame, v, models[v])
        for judge, guess in zip(JUDGES, guesses, strict=True):
            require(
                CODES[guess] == e["traces"][f"{v}.{variant}.{judge}"][int(t) // 5],
                "crop decision",
            )


def extract(z, arm, key):
    raw = zlib.decompress(z.read(f"{arm}/{key}"))
    return np.frombuffer(raw, dtype=np.uint8).reshape(432, 240, 3)


def frame_metrics(rows, stream, g):
    y = np.frombuffer(
        "".join(r["flags"][g.start :: g.step] for r in rows).encode(), dtype="S1"
    )
    x = np.frombuffer(
        "".join(captures(r["traces"][stream], g) for r in rows).encode(), dtype="S1"
    )
    inside = y == b"1"
    unknown = x == b"?"
    return dict(
        inside=int(inside.sum()),
        outside=int((~inside).sum()),
        fp=int(((x == b"1") & ~inside).sum()),
        fn=int(((x == b"0") & inside).sum()),
        unknown_inside=int((unknown & inside).sum()),
        unknown_outside=int((unknown & ~inside).sum()),
        episodes_unknown=int(unknown.reshape(len(rows), -1).any(axis=1).sum()),
        agree=int((x == y).sum()),
    )


def contrasts(ids, times, ref):
    stats = compare(times, ref)
    stats["delta_ms_histogram"] = dict(Counter(stats.pop("delta_ms")))
    actual = pair_labels(ref)
    observed = pair_labels(times)
    changes = {
        sid: [a, b] for sid, a, b in zip(ids, actual, observed, strict=True) if a != b
    }
    stats["pair_changes"] = changes
    for label in ("fixed", "lost"):
        invented = sum(b == label for a, b in changes.values())
        stats[label] = dict(
            reference=actual.count(label),
            caught=observed.count(label) - invented,
            invented=invented,
        )
    return stats


def group(rows, grid, judge):
    ids = [r["id"] for r in rows[::2]]
    times = [r["full"] if judge == "full" else r["times"][grid][judge] for r in rows]
    labels = pair_labels(times)
    result = dict(
        pairs={k: labels.count(k) for k in LABELS},
        episodes=len(times),
        baseline=len(ids) - times[::2].count(None),
        candidate=len(ids) - times[1::2].count(None),
    )
    if "S030" in ids:
        result["S030"] = labels[ids.index("S030")]
    if judge != "full":
        result["vs_full"] = contrasts(ids, times, [r["full"] for r in rows])
    if judge in STREAMS:
        result["vs_sampled"] = contrasts(
            ids, times, [r["times"][grid]["sampled"] for r in rows]
        )
        result["frames"] = frame_metrics(rows, judge, GRIDS[grid])
    return result


def passes(groups, motion_losses):
    return any(g["pairs"]["fixed"] for g in groups.values()) and not any(
        g["pairs"]["lost"] or motion_losses[k] for k, g in groups.items()
    )


def calculate(pairs):
    cases = read(LOCK)["inputs"]["cases"]
    require([p["case"] for p in pairs] == cases, "roster mismatch")
    groups = {s: [] for s in SUITES}
    motion = {}
    for p in pairs:
        case = p["case"]
        require([r["arm"] for r in p["episodes"]] == list(ARMS), "arm order")
        for r in p["episodes"]:
            check_episode(r)
            groups[case["suite"]].append(
                dict(**r, id=case["id"], flags=geometric_trace(r["changes"]))
            )
    for name, rows in groups.items():
        require(len(rows) == SUITES[name] * 2, "suite count")
        times = [r["motion_s"] for r in rows]
        motion[name] = dict(
            times_s=Counter(map(str, times)), lost=pair_labels(times).count("lost")
        )
    losses = {s: m["lost"] for s, m in motion.items()}
    metrics = {}
    for grid, judge in [
        (None, "full"),
        *((g, j) for g in GRIDS for j in ["sampled", *STREAMS]),
    ]:
        measures = {s: group(rows, grid, judge) for s, rows in groups.items()}
        key = judge if not grid else f"{grid}.{judge}"
        metrics[key] = dict(
            groups=measures,
            replace=passes(measures, losses),
            diagnostic_400=passes({"held_out": measures["held_out"]}, losses),
        )
    return dict(lock=digest(LOCK), motion=motion, metrics=metrics)


def export(folder, dest):
    cases = frozen()
    lock = digest(LOCK)
    require(
        {f.stem for f in folder.glob("*.pair")} == {c["id"] for c in cases},
        "incomplete shard set",
    )
    original = audit()
    models = read(ROOT / "development/training.json")["models"]
    pairs = []
    manifest = {}
    for c in cases:
        sid = c["id"]
        path = folder / (sid + ".pair")
        data = unpack(path, c, lock)
        source = read(SOURCE / sid / "pair.json")
        manifest[sid] = dict(
            sha256=digest(path),
            started=data.pop("started"),
            ended=data.pop("ended"),
            bytes=path.stat().st_size,
        )
        with zipfile.ZipFile(BytesIO(path.read_bytes()[65:])) as z:
            for e in data["episodes"]:
                row = source[e["arm"]]
                require(
                    (row["file_sha256"], row["motion_s"], row["delivery_s"])
                    == (
                        e["trace_sha256"],
                        e["motion_s"],
                        None if e["full"] is None else e["full"] * 0.002,
                    ),
                    "archive mismatch",
                )
                with np.load(SOURCE / sid / (e["arm"] + ".npz")) as trace:
                    require(
                        np.flatnonzero(np.diff(trace["inside"], prepend=False)).tolist()
                        == e["changes"],
                        "flag mismatch",
                    )
                check_frames(z, e, models)
                e["frame_count"] = len(e["frames"])
                e["frame_index_sha256"] = sha(encode(e.pop("frames")))
        pairs.append(data)
    summary = calculate(pairs)
    require(
        summary["metrics"]["full"]["replace"] == original["gate"]["passes"],
        "original decision",
    )
    for suite, g in summary["metrics"]["full"]["groups"].items():
        counts = original["reports"][suite]["delivery"]["counts"]
        require(
            g["pairs"]
            == {("lost" if k == "regressed" else k): v for k, v in counts.items()},
            "original counts",
        )
    dest.mkdir(parents=True)
    publish(
        dest / "pairs.jsonl.gz", gzip.compress(b"".join(map(encode, pairs)), mtime=0)
    )
    publish(dest / "shards.json", encode(manifest))
    publish(
        dest / "metrics.json",
        (json.dumps(summary, indent=2, allow_nan=False) + "\n").encode(),
    )


def load_pairs(dest):
    return [
        json.loads(row)
        for row in gzip.decompress((dest / "pairs.jsonl.gz").read_bytes()).splitlines()
    ]


def verify(dest):
    for p, h in read(LOCK)["inputs"]["local"].items():
        require(digest(ROOT / p) == h, "changed " + p)
    pairs = load_pairs(dest)
    require(all(p["lock"] == digest(LOCK) for p in pairs), "mixed inputs")
    require(
        json.loads(encode(calculate(pairs))) == read(dest / "metrics.json"),
        "summary mismatch",
    )
    print(
        "Verified",
        len(pairs),
        "pairs and",
        1 + len(GRIDS) * (1 + len(STREAMS)),
        "judges/grids",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["export", "verify"])
    parser.add_argument("--folder", type=Path, default=ROOT / "runs/formal")
    parser.add_argument("--dest", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.command == "export":
        export(args.folder, args.dest)
    verify(args.dest)
