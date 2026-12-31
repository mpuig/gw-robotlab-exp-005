# Reproduce EXP-005 · formal assessment

[Report](REPORT.md) · [Frozen protocol](PROTOCOL.md) · [Checksums](SHA256SUMS)

Use the supplied freeze and fits. Do not run `freeze`, sample starts, retrain or run the pilot, development, challenge or sampling probe. All paths below are relative to the experiment root.

## Check the compact results

Run from this directory. CPython 3.12.11; MuJoCo 3.17.0, NumPy 2.6.0, Pillow 13.0.0. The uv lock also pins PyOpenGL 4.0.0, absl-py 2.5.1, etils 1.15.0, fsspec 2026.9.0, glfw 2.11.1, typing-extensions 4.16.0, websockets 17.4 and zipp 4.1.2. Offline installation requires the packages and interpreter already cached. The formal run used macOS 27.2.1 arm64 and default MuJoCo OpenGL. Do not assume bitwise render parity on another platform.

```sh
uv sync --offline --locked --python 3.12.11
shasum -a 256 -c SHA256SUMS
.venv/bin/python -B results.py verify
.venv/bin/python -B -m unittest -v test_formal test_results test_assessment
# With the EXP-001 roster available, include previous development tests:
.venv/bin/python -B -m unittest -v
```

`results.py verify` needs no siblings, renderer or large shards. It checks local frozen hashes, exact roster and arm coverage, trace completeness, first times independently via string windows, and recomputes every metric and decision. It cannot authenticate the original rendering. `assessment/pairs.jsonl.gz` is one JSON object per start in roster order. In `episodes` (BASELINE then CANDIDATE), `changes` toggles 500 Hz geometry from outside, `full` and `times` give first qualifying ticks or null, and `motion_s` is the audited motion time. Each `traces` character at index i is tick 5i (`1` inside, `0` outside, `?` unreadable). The union is for storage, **not** an extra evaluation grid. `frame_index_sha256` commits to the per-episode map of retained frame keys to full RGB hashes.

`metrics.json` keys are `full` or `ratehz_phase.sampled` / `ratehz_phase.view.condition.verifier` (phase in 2 ms ticks). Each contains separate groups and the actual `replace` versus hypothetical `diagnostic_400` decisions. `vs_full` / `vs_sampled` include denominators, signed millisecond histograms keyed by difference, fix/loss recovery, and `[reference, observed]` label changes by ID. `frames` counts explicit errors and unknowns separately against sampled geometry. `shards.json` is run-specific, not a reproducibility target.

## Full reproduction and resumption

Read-only prerequisites in sibling checkouts: `../gw-robotlab-exp-001` with Git object `292c6a4bb6ffecb3f9879a95d62d751e868e472a` (for `assets/workcell.xml`) and official `runs/exp001-v1/manifest.json` and `runs/exp001-v1/episodes/` roster S001–S100, and `../gw-robotlab-exp-003` with its v1 source, dependencies' lock, fixtures, freeze, `evidence/v1/audit.json` and **original** `runs/exp003-v1` (including all 869 NPZs, initial states, pair records, run and completion seals). Matching only headline counts is not sufficient. `-B` avoids Python cache writes to siblings. Use a clean copy without existing run shards for a fresh reproduction, not a second parallel run. Allow 3 GiB free for outputs; the completed local shards used 2,791,625,848 bytes. Do not run another renderer.

```sh
# Optional stand-alone input and upstream archive audit (also required by run/export)
.venv/bin/python -B formal.py verify
.venv/bin/python -B formal.py run --dest runs/formal
```

The original frozen runner stopped with `ValueError: disk budget` after **419** pairs (last published H386). The next shard had been computed but not published. If and only if that storage stop occurs at this boundary, confirm the process has exited, check free space and retain every shard. With the same working directory and destination:

```sh
df -h .
shasum -a 256 runs/formal/*.pair > runs/prefix.sha256
.venv/bin/python -B resume_tail.py --dest runs/formal
shasum -a 256 -c runs/prefix.sha256
```

[resume_tail.py](resume_tail.py) uses the same freeze mutex, input checks, upstream audit, models, scene, renderer, shard creation, atomic publication and verification. Only the total storage ceiling increases from 2,700,000,000 to 3,000,000,000 bytes. It requires a contiguous prefix of at least 419 pairs, verifies it **before** opening a renderer, checks free space and continues only missing cases. If interrupted during this tail, repeat the tail command without overwriting your prefix checksum list. Do not use it to work around a different failure. If the frozen run already completed, skip this step.

After all 433 pairs, use a fresh export directory:

```bash
.venv/bin/python -B results.py export --folder runs/formal --dest runs/check
.venv/bin/python -B illustration.py --folder runs/formal --out runs/check/S030.png
cmp assessment/metrics.json runs/check/metrics.json
cmp S030.png runs/check/S030.png
cmp <(gzip -dc assessment/pairs.jsonl.gz) <(gzip -dc runs/check/pairs.jsonl.gz)
```

The last line uses Bash process substitution. `formal.py run` takes a nonblocking exclusive lock on the freeze, verifies inputs and audit, then streams one pair at a time through one renderer. For a normal interruption before the storage stop, repeat that command with the **same destination**. A completed `.pair` is atomically linked, never overwritten; an interrupted unpublished pair starts over. A checksum or identity failure stops the run; do not delete bad pairs and silently substitute others. An interrupted temporary file may need separate inspection. `results.py export` refuses missing or extra pairs or an existing output directory, repeats the archive audit, verifies transitions and reruns both RGB decisions on every retained crop. It does not render.

Each local `runs/formal/ID.pair` contains an ASCII SHA-256 of the following ZIP, newline, then that ZIP. Member `data.json` contains per-frame indices; `ARM/view.condition.tick` stores zlib-compressed uint8 RGB, shape 432 × 240 × 3, x `[208,448)`, y `[0,432)`, the entire detector input region. `results.extract` reads a crop; `illustration.py` demonstrates use. Clear and covered share keys outside the patch interval. Large shards stay local under `runs/`; the compact evidence retains the traces and checksums. Timestamps, ZIP metadata and shard hashes vary on reproduction.
