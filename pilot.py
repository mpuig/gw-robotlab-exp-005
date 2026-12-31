"""Render only saved EXP-001 development states. No simulation steps."""

import hashlib
import json
import platform
import subprocess
from itertools import product
from pathlib import Path

import mujoco as mj
import numpy as np
import PIL
from PIL import Image, ImageDraw

from rgb_mask import classify
from scoring import CAPTURES, FULL, compare, first_delivery, frame_counts, pair_labels

ROOT = Path(__file__).resolve().parent
LAB = ROOT.parent / "gw-robotlab-exp-001"
ARCHIVE = LAB / "runs/exp001-v1"
REV = "292c6a4bb6ffecb3f9879a95d62d751e868e472a"
STARTS = ("S020", "S042", "S071", "S072")
ARMS = ("nominal", "wide")
VIEWS = ("overview", "overhead")
OUT = ROOT / "runs/pilot"
STATE = int(mj.mjtState.mjSTATE_INTEGRATION)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def model():
    manifest = json.loads((ARCHIVE / "manifest.json").read_text())
    versions = dict(
        python=platform.python_version(),
        numpy=np.__version__,
        mujoco=mj.__version__,
        pillow=PIL.__version__,
    )
    require(
        versions == manifest["versions"]
        and platform.python_implementation() == "CPython",
        "Version mismatch",
    )
    require(
        manifest["official"] and manifest["status"] == "completed", "Incomplete archive"
    )
    xml = subprocess.check_output(
        ["git", "show", f"{REV}:assets/workcell.xml"], cwd=LAB
    )
    require(sha(xml) == manifest["sha256"]["workcell.xml"], "Scene mismatch")
    overhead = (
        '<camera name="overhead" pos="0 .12 .83" xyaxes="1 0 0 0 1 0" fovy="45"/>'
    )
    m = mj.MjModel.from_xml_string(
        xml.decode().replace("</worldbody>", overhead + "</worldbody>")
    )
    return m, dict(
        versions=versions, source=REV, xml_sha256=sha(xml), overhead=overhead
    )


def verify_states(m, trace, result):
    np.testing.assert_array_equal(trace["ticks"], FULL)
    states, inside = trace["states"], trace["inside"]
    require(
        states.shape == (len(FULL), mj.mj_stateSize(m, STATE))
        and np.isfinite(states).all(),
        "Invalid states",
    )
    require(inside.shape == (len(FULL),) and inside.dtype == bool, "Invalid flags")
    np.testing.assert_array_equal(states[-1], result["final"]["state"])
    full = first_delivery(FULL, inside, grid=FULL)
    require(
        result["D"] == (full is not None)
        and result["delivery_s"] == (full * 0.002 if full is not None else None),
        "Archived dwell mismatch",
    )
    d = mj.MjData(m)
    block, goal = d.geom("block"), d.site("interior")
    tcp = d.site("tcp")
    local = np.array(list(product((-1, 1), repeat=3))) * m.geom("block").size
    limit = m.site("interior").size + 0.0001
    positions = np.empty((len(FULL), 3))
    tips = np.empty_like(positions)
    rotations = np.empty((len(FULL), 4))
    checks = np.empty(len(FULL), bool)
    for k, state in enumerate(states):
        mj.mj_setState(m, d, state, STATE)
        mj.mj_forward(m, d)
        require(
            abs(d.time - (0.5 + k * 0.002)) < 1e-8 and not d.warning.number.any(),
            f"Bad state at {k}",
        )
        positions[k], tips[k] = block.xpos, tcp.xpos
        mj.mju_mat2Quat(rotations[k], block.xmat)
        world = local @ block.xmat.reshape(3, 3).T + block.xpos
        checks[k] = (
            np.abs((world - goal.xpos) @ goal.xmat.reshape(3, 3)) <= limit
        ).all()
    for observed, key in [
        (positions, "block_pos"),
        (tips, "tcp"),
        (rotations, "block_quat"),
        (checks, "inside"),
    ]:
        np.testing.assert_array_equal(observed, trace[key])
    return states, inside, full


def obstruct(rgb, tick):
    if 2000 <= tick < 2200:
        rgb = rgb.copy()
        rgb[165:315, 240:425] = 128
    return rgb


def parity(rgb, path):
    with Image.open(path) as image:
        require(
            image.mode == "RGB" and image.size == (640, 480), "Invalid archived frame"
        )
        diff = np.abs(rgb.astype(np.int16) - np.asarray(image))
    return int(diff.max()), int(np.any(diff, axis=2).sum())


def save_transition_crops(folder, name, tick, crop, status, previous):
    # Retain both sides of a disputed transition, including unreadable views.
    if name in previous:
        old, old_crop = previous[name]
        if old != status and (old[0] != old[1] or status[0] != status[1]):
            old_crop.save(folder / f"{name}-{tick - CAPTURES.step}.png")
            crop.save(folder / f"{name}-{tick}.png")
    previous[name] = status, crop


def episode(m, renderer, start, arm):
    folder = ARCHIVE / "episodes" / start / arm
    result = json.loads((folder / "result.json").read_text())
    require(
        result["valid"] and (result["scenario"], result["controller"]) == (start, arm),
        "Invalid episode",
    )
    path = folder / "trajectory.npz"
    with np.load(path) as trace:
        states, inside, full = verify_states(m, trace, result)
    flags = inside[::20].tolist()
    ticks, diffs = [], []
    crops = OUT / f"{start}-{arm}"
    crops.mkdir()
    previous = {}
    examples = (1960, 1980, 2080, 2100, 2120, 2200, 3000)
    if (start, arm) == ("S020", "wide"):
        sheet = Image.new("RGB", (185 * len(examples), 4 * 170))
    streams = {v + suffix: [] for v in VIEWS for suffix in ("", "_covered")}
    d = mj.MjData(m)
    for k in CAPTURES:
        mj.mj_setState(m, d, states[k], STATE)
        mj.mj_forward(m, d)
        for view in VIEWS:
            renderer.update_scene(d, camera=view)
            rgb = renderer.render()
            if view == "overview" and k % 100 == 0:
                diffs.append(parity(rgb, folder / f"frames/{k:06}.png"))
            for name, frame in [(view, rgb), (view + "_covered", obstruct(rgb, k))]:
                streams[name].append(classify(frame))
                crop = Image.fromarray(frame[165:315, 240:425])
                status = (streams[name][-1], flags[len(ticks)])
                save_transition_crops(crops, name, k, crop, status, previous)
                if (start, arm) == ("S020", "wide") and k in examples:
                    x, y = examples.index(k) * 185, list(streams).index(name) * 170
                    sheet.paste(crop, (x, y + 20))
                    ImageDraw.Draw(sheet).text(
                        (x + 3, y + 3), f"{name} {k}", fill="white"
                    )
        ticks.append(k)
    if (start, arm) == ("S020", "wide"):
        sheet.save(OUT / "release.png")
    first = dict(full=full, sampled=first_delivery(ticks, flags))
    first.update(
        {name: first_delivery(ticks, values) for name, values in streams.items()}
    )
    codes = {False: "0", True: "1", None: "?"}
    return dict(
        start=start,
        arm=arm,
        trajectory_sha256=sha(path.read_bytes()),
        verified_states=len(states),
        captures=len(ticks),
        first_ticks=first,
        full_changes=np.flatnonzero(np.diff(inside, prepend=False)).tolist(),
        traces={
            name: "".join(codes[x] for x in seq)
            for name, seq in dict(sampled=flags, **streams).items()
        },
        parity=dict(
            checked=len(diffs),
            exact=diffs.count((0, 0)),
            max_abs=max(x for x, _ in diffs),
            changed_pixels=sum(y for _, y in diffs),
        ),
    )


def summarize(rows):
    times = {
        name: [r["first_ticks"][name] for r in rows] for name in rows[0]["first_ticks"]
    }
    codes = {"0": False, "1": True, "?": None}
    traces = {
        name: [codes[x] for r in rows for x in r["traces"][name]]
        for name in rows[0]["traces"]
    }
    require(0 < times["full"].count(None) < len(rows), "Need both classes")
    parity_totals = {
        key: (max if key == "max_abs" else sum)(r["parity"][key] for r in rows)
        for key in rows[0]["parity"]
    }
    return dict(
        order=[r["start"] + "/" + r["arm"] for r in rows],
        verified_states=sum(r["verified_states"] for r in rows),
        captures_per_view=sum(r["captures"] for r in rows),
        parity=parity_totals,
        pairs={name: pair_labels(seq) for name, seq in times.items()},
        frames={
            name: frame_counts(seq, traces["sampled"])
            for name, seq in traces.items()
            if name != "sampled"
        },
        episodes={
            name: {
                ref: compare(seq, times[ref])
                for ref in ("full", "sampled")
                if ref != name
            }
            for name, seq in times.items()
            if name != "full"
        },
    )


def main():
    m, metadata = model()
    OUT.mkdir(parents=True, exist_ok=False)
    rows = []
    with (
        mj.Renderer(m, height=480, width=640) as renderer,
        (OUT / "episodes.jsonl").open("w") as log,
    ):
        for start, arm in product(STARTS, ARMS):
            row = episode(m, renderer, start, arm)
            print(start, arm, row["first_ticks"], row["parity"], flush=True)
            print(json.dumps(row), file=log, flush=True)
            rows.append(row)
    report = dict(metadata=metadata, **summarize(rows))
    (OUT / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
