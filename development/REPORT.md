# EXP-005 · Grouped development validation

**All 12 RGB streams agreed on the 20 episode verdicts. None recovered the exact verification times.** With unobstructed images, both the mask and learned verifier tracked the sampled judge on deliveries, including its 24–34 ms early calls. The rear-offset overhead view still produced 254 unreadable samples on the seven misses. This is a bounded EXP-001 development check, not formal evaluation or a controller recommendation.

[Pre-validation choices](PLAN.md) · [Grouped split](split.json) · [Training inputs, counts and weights](training.json) · [Episode traces](episodes.jsonl) · [Summary and signed differences](summary.json)

## Design and checks

- Before selecting frames, `lock_split.py` checked the EXP-001 roster and wrote an exclusive 80/20 lock (SHA-256 `f5d5839fd87be105aff6bd3ab1400e7b3e928a0809e461c8de00dc6ef3f42d32`). Force S020, S042, S071 and S072 to training; rank the other 96 by SHA-256 of `EXP005-development-v1:` plus the ID, first 20 to validation. `develop.py` checks the lock against that rule. Membership depends only on position, including both openings, both views, every time and variant. No pilot episode was rerun.
- Training-side outcome inspection and frame probes informed the choices in PLAN.md. Fit on the first six nonpilot training groups, nominal and wide: 57 instants each (every 200 ticks plus every 20 from 1600 through 2400, union), lights as archived and shadows disabled. Saved the fits **before** loading validation. The first ten validation groups were chosen by rank, not outcomes. No adjustments after validation. Other groups were not scored.
- Reused the pilot's version, XML hash, validity, state, clock, pose, eight-corner geometry and full dwell checks (48,012 training and 80,020 validation states). Restored saved integration states and ran forward only. At every archived validation tick, nominal overview RGB matched decoded PNGs exactly (820/820). There is no archived overhead reference. No motion prediction, motion-based filtering, controller execution, EXP-003 scoring or release decision.
- Same overview; overhead moved to (0, 0.47, 0.83) m looking toward (0, 0.12, 0), 45° vertical field. This avoids viewing release directly through the carriage. Render each view separately at 640 × 480, with only `mjRND_SHADOW` toggled for shadowless (asserted a pixel difference for every comparison). Covered reuses nominal pixels except for gray 128 in x `[240,425)`, y `[165,315)` at ticks `[2000,2200)`. No image is retained. Each JSONL row identifies the trajectory by SHA-256; trace character `i` is tick `20*i`, `0` outside, `1` inside, `?` unknown. `full_changes` toggles from outside at 500 Hz. `first_ticks` uses null for no delivery.
- Both verifiers share a visibility gate, not the decision. Use signed channel differences in x `[208,448)`, y `[0,432)` to admit bright orange tops and darker sides (R−G > 32 and G−B > 8), blue B−R > 35 and B−G > 10. Under 20 orange or 500 blue pixels is unknown. The mask requires complete visible orange bounds within blue bounds **and** bottom-edge separation at most 34 px overview or 17 px overhead to reject suspended blocks. This is a fixed-camera projection heuristic, not height measurement.
- Separate logistic regressions use 320 orange occupancy fractions (8 × 8 pixel cells in x `[256,416)`, y `[160,288)`). Zero initialization, 500 full-batch unit steps, mean logistic loss plus 0.0005 times squared weight norm, unpenalized intercept, logit ≥ 0 positive. Training targets are the archived instantaneous flags for readable frames: overview 238 inside / 1,130 outside / 0 excluded, overhead 238 / 902 / 228. No ticks, labels, case IDs, opening, depth, state or other camera at inference. Shared color features mean the methods can fail together.
- Validation: 201 captures at ticks 0:20:4000 inclusive, per episode per view. Sampled geometry uses those exact flags. First positive span ≥ 500 ticks (26 samples or 501 full checks); false or unknown resets it. Missing or off-grid invalidates, never interpolate. Compare against both controls. Times below are estimate minus reference over the 13 shared deliveries.

## Results

Every RGB stream and sampled geometry had **0 FP / 7 misses, 0 FN / 13 deliveries, 20/20 agreement** against full geometry. Every RGB stream also had 0/7 FP and 0/13 FN against sampled geometry. Each RGB row below applies separately to both mask and learned; the two methods produced identical traces. Frame totals per stream: 1,243 sampled inside, 2,777 outside; **0 explicit FP and 0 explicit FN** in every stream. Unknowns count against frame agreement, not as explicit false calls.

| Stream | Unknown inside / outside | Frame agreement / 4,020 | ms vs full | ms vs sampled |
|---|---:|---:|---:|---:|
| Sampled geometry | — | — | −34 to −24 | — |
| Overview, nominal or shadowless | 0 / 0 | 4,020 | −34 to −24 | 0 |
| Overhead, nominal or shadowless | 0 / 254 | 3,766 | −34 to −24 | 0 |
| Overview, covered | 60 / 140 | 3,820 | +134 to +166 | +160 to +200 |
| Overhead, covered | 60 / 364 | 3,596 | +134 to +166 | +160 to +200 |

- All judges: five both delivered, three fixed (S078, S077, S080), two neither (S092, S093), zero lost from nominal to wide. No invented fixes or losses. **No real loss to detect.** The seven negative episodes never entered, so these do not test brief entries that fail dwell. At S092 wide all ten nominal-light overhead release captures are explicit negatives; at S078 nominal all ten are unknown. All 254 nominal overhead unknowns occurred on misses, so episode agreement hides impaired observability.
- S078 wide entered at tick 2092, exited at 2107 and reentered at 2117. Samples 2100 and 2120 miss the exit: sampled and clear RGB verify at 2600 instead of 2617. Covered views resume positive at 2200, verify at 2700. All 13 deliveries have a brief exit. Only three full verification ticks occur, limiting timing diversity.
- These results address the pilot's early overview calls and overhead delivery failures on **different starts**, not a matched ablation. Shadows off is not broad lighting robustness. No evidence here for generalization, superiority of learning, or safety of switching judges.

## Reproduce and budget

Use the [pilot environment and archive prerequisites](../README.md#reproduce-locally) (macOS arm64/CGL here), not the pilot command. From the experiment root:

```sh
.venv/bin/python -c 'from lock_split import locked; locked()'
.venv/bin/python -m unittest -v
# Only with runs/development absent; preserve any existing run separately.
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 /usr/bin/time -l .venv/bin/python develop.py
for f in training.json episodes.jsonl summary.json; do cmp runs/development/$f development/$f; done
```

`lock_split.py` as a script is only for initial creation and refuses an existing lock. `develop.py` refuses an existing output directory. Backend parity is required; numerical libraries may affect weight bytes. One process, one renderer; RGB streamed and discarded. Local wall time 30.84 s (4.18 s fitting stage, 26.37 s validation including checks), max RSS 133,070,848 bytes, peak footprint 453,591,880 bytes. Generated JSON totals 102,371 bytes including weights. No full-size RGB on disk.

**433-pair planning estimate only:** 866 episodes × 201 instants × 2 views × 2 shadow settings = 696,264 renders at 25 Hz phase zero; cover reuses nominal. At 26.37 s per 20 episodes, about **19 minutes** on this machine and roughly **3.7 MiB** of traces and summaries (89,201 bytes × 43.3, plus one fit). Raw uncompressed renders would be ~598 GiB. With 5/25/50 Hz phase zero sharing the 401-tick union, roughly **38 minutes**, conservatively ~11 MiB if logging three separate grids. For additional phases scale render cost by unique ticks / 401 and logs by total samples; phases are not selected yet. Estimates exclude dispute crops, archive-format differences, new integrity checks and hardware variance. No formal run attempted.

Before formal evaluation: address remaining unreadable negatives and lack of difficult boundary/loss cases with training-side work only; preselect phases, test rate handling, budget transition evidence, and freeze the protocol and artifacts. Keep motion and integrity independent.
