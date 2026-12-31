"""S030: inspect the 25 Hz sampling gap and both 50 Hz paths. No new renders."""

import argparse
from io import BytesIO
from pathlib import Path
import zipfile
from PIL import Image, ImageDraw
from formal import ROOT, LOCK, digest, read, unpack, publish, crop_key
from results import extract, geometric_trace


def sheet(folder):
    case = read(LOCK)["inputs"]["cases"][0]
    path = folder / "S030.pair"
    episode = unpack(path, case, digest(LOCK))["episodes"][0]
    flags = geometric_trace(episode["changes"])
    ticks = [2100, 2110, 2120, 2125, 2130, 2140, 2200]
    rows = [("overview", "clear"), ("overhead", "clear"), ("overview", "covered")]
    sheet = Image.new("RGB", (7 * 165, 3 * 160 + 50), "#132334")
    draw = ImageDraw.Draw(sheet)
    with zipfile.ZipFile(BytesIO(path.read_bytes()[65:])) as z:
        for col, t in enumerate(ticks):
            x = col * 165 + 4
            draw.text((x, 4), f"{t / 500:.3f} s  |  tick {t}", font_size=14)
            draw.text(
                (x, 25),
                f"Geometry: {flags[t]}",
                fill="#7effb1" if flags[t] == "1" else "#ffab83",
                font_size=14,
            )
            for row, (v, c) in enumerate(rows):
                y = row * 160 + 50
                raw = extract(z, episode["arm"], crop_key(v, c, t))
                sheet.paste(Image.fromarray(raw[161:294, 50:207]), (x, y))
                values = " / ".join(
                    episode["traces"][f"{v}.{c}.{j}"][t // 5]
                    for j in ("mask", "learned")
                )
                draw.text(
                    (x, y + 135),
                    f"{v if c == 'clear' else 'covered'}: {values}",
                    font_size=14,
                )
    buf = BytesIO()
    sheet.save(buf, format="PNG")
    return buf.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=ROOT / "runs/formal")
    parser.add_argument("--out", type=Path, default=ROOT / "S030.png")
    args = parser.parse_args()
    publish(args.out, sheet(args.folder))
