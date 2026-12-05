"""Draw Figure 1 (risk-coverage curve) with Pillow only.

No plotting library is available in the execution environment, so the figure is
drawn directly and rendered at 2x before downsampling.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\calibri.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
]
BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
]

NAVY = (31, 78, 121)
GREY = (110, 116, 122)
LIGHT = (214, 219, 226)
RED = (192, 0, 0)
BG = (255, 255, 255)


def _font(size: int, bold: bool = False):
    for path in (BOLD_CANDIDATES if bold else FONT_CANDIDATES):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw(summary: dict, out_path: Path, width: int = 1500, height: int = 860) -> None:
    S = 2
    W, H = width * S, height * S
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    rc = summary["risk_coverage"]
    pairs = sorted(zip(rc["coverage"], rc["mean_psnr"]))
    ys = [y for _, y in pairs]
    n_cond = summary.get("n_conditions", 60)

    left, right, top, bottom = 150 * S, W - 60 * S, 40 * S, H - 110 * S
    ymin = min(min(ys), rc["never_psnr"], rc["always_psnr"]) - 0.8
    ymax = max(max(ys), rc["never_psnr"], rc["always_psnr"]) + 0.8

    def px(x):
        return left + x * (right - left)

    def py(y):
        return bottom - (y - ymin) / (ymax - ymin) * (bottom - top)

    for i in range(5):
        y = ymin + (ymax - ymin) * i / 4
        d.line([(left, py(y)), (right, py(y))], fill=LIGHT, width=1 * S)
        d.text((left - 14 * S, py(y)), f"{y:.1f}", font=_font(22 * S), fill=GREY, anchor="rm")
    for i in range(6):
        x = i / 5
        d.line([(px(x), top), (px(x), bottom)], fill=LIGHT, width=1 * S)
        d.text((px(x), bottom + 16 * S), f"{x:.1f}", font=_font(22 * S), fill=GREY, anchor="mt")

    d.line([(left, top), (left, bottom)], fill=GREY, width=2 * S)
    d.line([(left, bottom), (right, bottom)], fill=GREY, width=2 * S)

    for y, colour, label, dash, anchor in (
        (rc["never_psnr"], GREY, "never restore", 14, "right"),
        (rc["always_psnr"], NAVY, "always restore (v2.3)", 4, "left"),
    ):
        y0 = py(y)
        x = left
        while x < right:
            d.line([(x, y0), (min(x + dash * S, right), y0)], fill=colour, width=2 * S)
            x += (dash + 8) * S
        if anchor == "right":
            pos, an = (right - 8 * S, y0 - 10 * S), "rb"
        else:
            pos, an = (left + 12 * S, y0 - 10 * S), "lb"
        d.rectangle(
            [pos[0] - 6 * S, pos[1] - 24 * S, pos[0] + 6 * S + d.textlength(label, font=_font(21 * S)),
             pos[1] + 6 * S],
            fill=BG,
        )
        d.text(pos, label, font=_font(21 * S), fill=colour, anchor=an)

    pts = [(px(x), py(y)) for x, y in pairs]
    d.line(pts, fill=NAVY, width=4 * S, joint="curve")

    gate = summary["policies"]["Gate: Expected edit magnitude (EEM)"]
    gx, gy = px(gate["coverage"]), py(gate["mean_psnr"])
    r = 9 * S
    d.ellipse([gx - r, gy - r, gx + r, gy + r], fill=RED, outline=BG, width=2 * S)
    label = "gate (leave-one-out)"
    d.rectangle(
        [gx + 14 * S, gy - 34 * S, gx + 30 * S + d.textlength(label, font=_font(22 * S, True)), gy - 2 * S],
        fill=BG,
    )
    d.text((gx + 18 * S, gy - 20 * S), label, font=_font(22 * S, bold=True), fill=RED)

    d.text(((left + right) / 2, H - 44 * S), "fraction of conditions restored",
           font=_font(24 * S), fill=(40, 44, 48), anchor="mm")

    label_img = Image.new("RGB", (W, 46 * S), BG)
    ld = ImageDraw.Draw(label_img)
    ld.text((W // 2, 23 * S), f"mean PSNR over all {n_cond} conditions (dB)",
            font=_font(24 * S), fill=(40, 44, 48), anchor="mm")
    label_img = label_img.rotate(90, expand=True)

    canvas = Image.new("RGB", (W + label_img.width, H), BG)
    canvas.paste(img, (label_img.width, 0))
    canvas.paste(label_img, (0, H // 2 - label_img.height // 2))

    canvas = canvas.resize((canvas.width // S, canvas.height // S), Image.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, dpi=(220, 220))
    print(f"wrote {out_path}  {canvas.size}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--summary", type=Path, default=HERE / "out" / "summary.json")
    ap.add_argument("--out", type=Path, default=HERE / "out" / "fig_risk_coverage.png")
    args = ap.parse_args()
    draw(json.loads(args.summary.read_text(encoding="utf-8")), args.out)


if __name__ == "__main__":
    main()
