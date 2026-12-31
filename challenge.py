"""EXP-001 training only. Stress unchanged fits on obstruction and short entries."""

import json
from collections import Counter
import mujoco as mj
import numpy as np
from develop import ARMS, ROOT, VIEWS, load, locked, renders, scene
from pilot import obstruct
from rgb_development import predict
from scoring import CAPTURES, first_delivery


def challenge():
    models = json.loads((ROOT / "development/training.json").read_text())["models"]
    train = locked()["train"][10:]
    entries = []
    for s in train:
        for a in ARMS:
            from pilot import ARCHIVE

            with np.load(ARCHIVE / "episodes" / s / a / "trajectory.npz") as data:
                flags = data["inside"]
                if flags.any() and not flags[-1]:
                    entries.append([s, a])
    m, _ = scene()
    rows = []
    with mj.Renderer(m, 480, 640) as renderer:
        for s in train[:10]:
            for a in ARMS:
                _, states, flags, full, row = load(m, s, a)
                stats = {v: Counter() for v in VIEWS}
                for t, v, rgb, _ in renders(m, renderer, states, CAPTURES):
                    mask, learned = predict(rgb, v, models[v])
                    if mask is None:
                        r, g, b = rgb.astype(np.int16).transpose(2, 0, 1)
                        n = int(((r - g > 32) & (g - b > 8)).sum())
                        stats[v][
                            "unknown_inside" if flags[t] else "unknown_outside"
                        ] += 1
                        stats[v][
                            "zero_orange_full_image" if n == 0 else "some_orange"
                        ] += 1
                    else:
                        stats[v]["mask_errors"] += int(mask != flags[t])
                        stats[v]["learned_errors"] += int(learned != flags[t])
                    if 2000 <= t < 2200:
                        stats[v]["patch_unknown"] += int(
                            predict(obstruct(rgb, t), v, models[v])[0] is None
                        )
                rows.append(dict(**row, full=full, counts=stats))
        # Artificial stills: parked robot, axis-aligned block, 0.2 mm across limits.
        poses = dict(
            inside=[0.048, 0.12, 0.020],
            side=[0.0482, 0.12, 0.020],
            high=[0, 0.12, 0.0502],
            center=[0, 0.12, 0.020],
        )
        stills = np.repeat(states[-1:], len(poses), axis=0)
        stills[:, 6:9] = list(poses.values())
        stills[:, 9:13] = [1, 0, 0, 0]
        guesses = {}
        for i, v, rgb, _ in renders(m, renderer, stills, range(len(poses))):
            guesses.setdefault(list(poses)[i], {})[v] = predict(rgb, v, models[v])
    examples = []
    for outside, inside in [("side", "inside"), ("high", "center")]:
        for span in [480, 500]:
            grid = range(0, 701, 20)
            keys = [inside if 100 <= t <= 100 + span else outside for t in grid]
            examples.append(
                dict(
                    outside=outside,
                    inside=inside,
                    span=span,
                    reference=first_delivery(
                        grid, [k == inside for k in keys], grid=grid
                    ),
                    first={
                        v: [
                            first_delivery(
                                grid, [guesses[k][v][j] for k in keys], grid=grid
                            )
                            for j in range(2)
                        ]
                        for v in VIEWS
                    },
                )
            )
    return dict(
        scanned=train,
        entered_then_ended_outside=entries,
        rows=rows,
        synthetic=dict(
            source=[s, a, 4000], xyz=poses, mask_learned=guesses, sequences=examples
        ),
    )


if __name__ == "__main__":
    data = challenge()
    with (ROOT / "development/challenge.json").open("x") as f:
        print(json.dumps(data, indent=2), file=f)
