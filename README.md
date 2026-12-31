# EXP-005: Verifying deliveries with RGB frames

[Formal report](REPORT.md) · [Reproduction guide](REPRODUCE.md) · [Protocol](PROTOCOL.md) · [Frozen inputs](freeze.json) · [All metrics](assessment/metrics.json) · [Pair traces](assessment/pairs.jsonl.gz) · [S030 detail](S030.png) · [Checksums](SHA256SUMS)

**Keep the baseline.** The RGB checks recovered every fix and loss in the archived +1 mm comparison, including the loss at S030. On 400 held-out starts, the candidate fixed 10 deliveries but lost 11. The cameras got the verdicts right without getting the verification times right: at 25 Hz with phase zero the clear views missed a brief exit between captures; at 50 Hz they saw the block during that exit but still called it inside.

This folder contains three separate stages: the original EXP-001 pilot below, [grouped development](development/REPORT.md) plus a [training-only challenge](development/challenge.json), and the formal retrospective assessment of both controllers in EXP-003 v1. **Do not rerun the pilot, training, challenge or lock creation to reproduce the assessment.** The fitted inputs and split are supplied. The independent sampling probe is not an input.

## Check the compact results

With the locked environment available, no rendering or sibling archives are needed for these checks:

```sh
shasum -a 256 -c SHA256SUMS
.venv/bin/python -B results.py verify
.venv/bin/python -B -m unittest -v test_formal test_results test_assessment
```

See the [reproduction guide](REPRODUCE.md) for setup, trace fields, full archive verification, the storage stop after H386 and the separate tail resume command. The formal evidence is in `assessment/`. The historical pilot below used a different camera placement and detector; its commands are not part of formal reproduction.

## EXP-005: local camera evaluator pilot

**Follow-up:** [Grouped EXP-001 development validation](development/REPORT.md) compares the revised mask and a learned RGB baseline on disjoint starts. The pilot below is unchanged.

**The oblique mask got all eight verdicts right but verified every delivery 274–304 ms early.** The fixed overhead camera rendered successfully, but the same mask missed every delivery. These are four development positions, not evidence for replacing a controller or a delivery judge.

[Plan written before rendering](PLAN.md) · [Episode traces](evidence/episodes.jsonl) · [Counters and signed times](evidence/summary.json) · [Release crops](evidence/release.png)

## Reproduce locally

The sibling `../gw-robotlab-exp-001` must contain Git revision `292c6a4` and the official `runs/exp001-v1/{manifest.json,episodes/}` archive, including PNGs. The script reads the revision's XML via `git show` and checks its SHA-256 against the archive manifest. The manifest itself has no recorded Git revision. The local run used macOS arm64, MuJoCo's default CGL renderer, CPython 3.12.11, MuJoCo 3.17.0, NumPy 2.6.0 and Pillow 13.0.0. OpenGL and cached uv packages plus the interpreter are required for this offline recipe.

```sh
uv sync --offline --locked --python 3.12.11
.venv/bin/python -m unittest -v
# If runs/pilot already exists, move it to an unused local name first.
.venv/bin/python pilot.py
cmp runs/pilot/episodes.jsonl evidence/episodes.jsonl
cmp runs/pilot/summary.json evidence/summary.json
```

`pilot.py` refuses to overwrite a run. One process and one renderer handle an episode at a time; images are processed as they arrive. The run also retains bin crops on both sides of disputed transitions under `runs/pilot/<start>-<arm>/`. The local rerun produced byte-identical traces and counters after adding crop retention. RGB parity may vary across rendering backends. No controller, physics step, external service or EXP-003 data is used by this pilot. The preexisting `sampling_probe.py` and `sampling.jsonl` are separate and were not rerun or modified.

## What was checked

- **Saved poses:** S020, S042, S071 and S072, each nominal then wide. All 32,008 saved integration states restored with `mj_setState` and evaluated with `mj_forward` only. Clock, finite states, final state, block position and quaternion, tool center point, and eight-corner inside checks passed. The 0.1 mm allowance applies along each bin axis. All eight archived delivery verdicts and first verification times matched the full 500 Hz flag sequence.
- **Images:** ticks 0 through 4000 inclusive every 20 ticks (25 Hz, 201 frames per episode). Two independent 640 × 480 views, 1,608 renders each. At the 41 archived ticks per episode (stride 100), **328/328** overview frames matched decoded PNG pixels exactly, maximum channel error 0. The added overhead camera faces down from (0, 0.12, 0.83) m with a 45° vertical field of view. No archived overhead reference exists.
- **Observation:** `rgb_mask.classify` gets only an RGB array. It tests whether the visible orange pixel bounding box fits inside the blue envelope. Fewer than 20 orange or 500 blue pixels means unknown. Thresholds were developed with S020 overview images. No labels, IDs, depth, segmentation, poses or other view enter this function. A separate condition paints RGB gray 128 over columns `[240,425)` and rows `[165,315)` for ticks `[2000,2200)` on each view, ten captures per episode. It changes neither lighting nor physics.
- **Time:** first uninterrupted positive span of 500 ticks, not 500 samples: 501 full checks or 26 captures. False or unknown resets the span. A missing or off-grid capture invalidates the comparison; no interpolation. All required frames were present. The sampled control takes only archived flags on this grid. In the JSONL, each trace character at index `i` represents tick `20*i` (`1` inside, `0` outside, `?` unknown). `full_changes` lists 500 Hz toggles starting from outside. `null` first tick means no observed delivery.

## Results

Six reference deliveries, two misses (S020 and S072 nominal). FP and FN below are episode counts against full dwell; sampled geometry gave the same verdicts, so its denominators and errors for each RGB stream are identical. Time differences are estimate minus reference in milliseconds over shared deliveries only.

| Judge | FP / misses | FN / deliveries | Agree | vs. full | vs. sampled |
|---|---:|---:|---:|---:|---:|
| Sampled flags | 0/2 | 0/6 | 8/8 | −34 to −24 | — |
| Overview | 0/2 | 0/6 | 8/8 | −304 to −274 | −280 to −240 |
| Overview, covered | 0/2 | 0/6 | 8/8 | +136 to +166 | +160 to +200 |
| Overhead | 0/2 | 6/6 | 2/8 | — | — |
| Overhead, covered | 0/2 | 6/6 | 2/8 | — | — |

Comparison by **frame** against 574 inside and 1,034 outside archived samples. Unknowns are not counted as explicit FP or FN; they break observed dwell and are included in the agreement denominator.

| RGB stream | FP | FN | Unknown inside / outside | Agree / 1,608 |
|---|---:|---:|---:|---:|
| Overview | 56 | 0 | 0 / 0 | 1,552 |
| Overview, covered | 24 | 0 | 28 / 52 | 1,504 |
| Overhead | 0 | 0 | 574 / 208 | 826 |
| Overhead, covered | 0 | 0 | 574 / 228 | 806 |

- Full, sampled and both overview conditions label nominal → wide as fixed at S020 and S072 and both delivered at S042 and S071. Both overhead conditions label all four neither. There is no loss pair here to test regression detection.
- At S020 wide, full geometry entered at tick 2092, exited at 2107 and reentered at 2117. Sampling at 2100 and 2120 missed the exit and verified at 2600 instead of 2617. Overview counted a sustained positive from 1980 while the block was still above the bin. The gray patch reset that streak until tick 2200.
- Overhead is blocked by the carriage during release. Even after it clears, the bright top face (e.g., RGB 255,164,81 at pixel x=320, y=240 at S020 wide tick 3000) fails the orange thresholds. The mask produced no positive overhead samples. The last column below shows why unreadable by this detector does not necessarily mean invisible to a person.

![S020 wide: bin crops at seven ticks, overview and overhead with and without the release patch](evidence/release.png)

## Limits and next steps

This is an in-development feasibility check, not an independent test. Projected containment cannot establish height or all eight corners. Next, test an overhead placement clear of the carriage and an illumination-tolerant mask on development positions, retaining these failure cases. Split the remaining development work by position before frame selection. Shadow-only changes, additional rates and phases, learned classification, freezing the protocol, motion/integrity and release decisions, and EXP-003 RGB scoring are out of scope here.
