"""Bounded EXP-001 training and grouped development validation, streaming RGB."""

import json
from itertools import product
from time import perf_counter

import mujoco as mj
import numpy as np

from lock_split import LOCK, PILOT, locked
from pilot import (
    ARCHIVE,
    ARMS,
    ROOT,
    STATE,
    VIEWS,
    model,
    obstruct,
    parity,
    require,
    sha,
    summarize,
    verify_states,
)
from rgb_development import MAX_GAP, fit, observe, predict
from scoring import CAPTURES, FULL, first_delivery

OUT = ROOT / "runs/development"
TRAIN_TICKS = sorted(set(FULL[::200]) | set(range(1600, 2401, 20)))


def groups():
    split = locked()
    return split["train"][len(PILOT) : len(PILOT) + 6], split["validation"][:10]


def scene():
    m, meta = model()
    c = m.camera("overhead")
    # Look toward the base of the bin from behind the stage.
    angle = np.arctan2(0.35, 0.83) / 2
    c.pos[:] = [0, 0.47, 0.83]
    c.quat[:] = [0, 0, np.sin(angle), np.cos(angle)]
    meta["overhead"] = dict(
        pos=c.pos.tolist(), quat=c.quat.tolist(), fovy=float(c.fovy[0])
    )
    return m, meta


def load(m, start, arm):
    folder = ARCHIVE / "episodes" / start / arm
    result = json.loads((folder / "result.json").read_text())
    require(
        result["valid"] and (result["scenario"], result["controller"]) == (start, arm),
        "Invalid episode",
    )
    path = folder / "trajectory.npz"
    with np.load(path) as trace:
        states, inside, full = verify_states(m, trace, result)
    row = dict(
        start=start,
        arm=arm,
        trajectory_sha256=sha(path.read_bytes()),
        verified_states=len(states),
    )
    return folder, states, inside, full, row


def renders(m, renderer, states, grid):
    d = mj.MjData(m)
    for tick in grid:
        mj.mj_setState(m, d, states[tick], STATE)
        mj.mj_forward(m, d)
        for view in VIEWS:
            renderer.update_scene(d, camera=view)
            flags = renderer.scene.flags
            flags[mj.mjtRndFlag.mjRND_SHADOW] = 1
            rgb = renderer.render()
            flags[mj.mjtRndFlag.mjRND_SHADOW] = 0
            shadowless = renderer.render()
            require(not np.array_equal(rgb, shadowless), "Shadow toggle ineffective")
            yield tick, view, rgb, shadowless


def train(m, renderer, starts):
    samples = {v: [] for v in VIEWS}
    rows = []
    for start, arm in product(starts, ARMS):
        _, states, inside, _, row = load(m, start, arm)
        for tick, view, rgb, shadowless in renders(m, renderer, states, TRAIN_TICKS):
            for image in (rgb, shadowless):
                _, features = observe(image, view)
                if features is not None:
                    samples[view].append((features, inside[tick]))
        rows.append(row)
        print("train", start, arm, flush=True)
    models = {v: fit(samples[v]) for v in VIEWS}
    for params in models.values():
        params["unknown"] = (
            len(rows) * len(TRAIN_TICKS) * 2 - params["inside"] - params["outside"]
        )
    return dict(
        episodes=rows,
        ticks=TRAIN_TICKS,
        models=models,
        max_gap=MAX_GAP,
        split_sha256=sha(LOCK.read_bytes()),
    )


def validate(m, renderer, start, arm, models):
    folder, states, inside, full, row = load(m, start, arm)
    diffs = []
    ticks = {v: [] for v in VIEWS}
    streams = {
        f"{v}_{variant}_{judge}": []
        for v, variant, judge in product(
            VIEWS, ("nominal", "shadowless", "covered"), ("mask", "learned")
        )
    }
    for tick, view, rgb, shadowless in renders(m, renderer, states, CAPTURES):
        ticks[view].append(tick)
        if view == "overview" and tick % 100 == 0:
            diffs.append(parity(rgb, folder / f"frames/{tick:06}.png"))
        nominal = predict(rgb, view, models[view])
        covered = obstruct(rgb, tick)
        for variant, guesses in [
            ("nominal", nominal),
            ("shadowless", predict(shadowless, view, models[view])),
            (
                "covered",
                nominal if covered is rgb else predict(covered, view, models[view]),
            ),
        ]:
            for judge, value in zip(("mask", "learned"), guesses, strict=True):
                streams[f"{view}_{variant}_{judge}"].append(value)
    require(all(t == list(CAPTURES) for t in ticks.values()), "Invalid capture grid")
    require(diffs == [(0, 0)] * 41, "Overview parity failure")
    streams["sampled"] = inside[list(CAPTURES)].tolist()
    codes = {False: "0", True: "1", None: "?"}
    row.update(
        captures=len(CAPTURES),
        parity=dict(checked=len(diffs), exact=len(diffs)),
        full_changes=np.flatnonzero(np.diff(inside, prepend=False)).tolist(),
        first_ticks=dict(
            full=full, **{k: first_delivery(CAPTURES, v) for k, v in streams.items()}
        ),
        traces={k: "".join(codes[x] for x in v) for k, v in streams.items()},
    )
    return row


def save(name, data):
    with (OUT / name).open("x") as f:
        print(json.dumps(data, indent=2), file=f)


def main():
    training, validation = groups()
    OUT.mkdir(parents=True, exist_ok=False)
    m, meta = scene()
    rows = []
    with mj.Renderer(m, 480, 640) as renderer:
        begin = perf_counter()
        fitted = train(m, renderer, training)
        save("training.json", fitted)
        start_time = perf_counter()
        with (OUT / "episodes.jsonl").open("x") as log:
            for start, arm in product(validation, ARMS):
                row = validate(m, renderer, start, arm, fitted["models"])
                print(json.dumps(row), file=log, flush=True)
                rows.append(row)
                print("validation", start, arm, flush=True)
    save("summary.json", dict(metadata=meta, **summarize(rows)))
    print(
        "train seconds",
        start_time - begin,
        "validation seconds",
        perf_counter() - start_time,
    )


if __name__ == "__main__":
    main()
