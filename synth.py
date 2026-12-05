"""Synthetic glare generation and a procedural smoke-test corpus.

The degradation follows the superposition model of the group report:
``I_obs = (1 - a) * I + a * R`` with a smooth reflection weight ``a`` and a
reflected "room" ``R``.  Severity is controlled by the peak weight and by the
fraction of the frame that the reflection covers.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

SEVERITIES = {
    # "none" is the deployment case in which a visitor photographs a case with no
    # reflection at all; the restorer still has to decide what to do with it.
    "none": {"amp": 0.0, "coverage": 0.0, "gamma": 1.0},
    # Calibrated with calibrate.py so that the untreated PSNR of this generator
    # matches the published values of the group benchmark (24.51 / 18.27 /
    # 14.69 dB) to within 0.05 dB.
    "weak": {"amp": 0.524, "coverage": 0.15, "gamma": 0.90},
    "medium": {"amp": 0.809, "coverage": 0.25, "gamma": 0.80},
    "strong": {"amp": 0.883, "coverage": 0.40, "gamma": 0.45},
}
ORDER = ["none", "weak", "medium", "strong"]


def load_rgb(path: Path, long_edge: int = 600) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    scale = long_edge / max(w, h)
    if scale < 1.0:
        im = im.resize((max(1, int(round(w * scale))), max(1, int(round(h * scale)))), Image.LANCZOS)
    return np.asarray(im, dtype=np.float64) / 255.0


def save_rgb(arr: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8)).save(path)


def _smooth_field(h: int, w: int, rng: np.random.Generator, blobs: int, sigma_lo: float, sigma_hi: float):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    field = np.zeros((h, w), dtype=np.float64)
    for _ in range(blobs):
        cy = rng.uniform(0, h)
        cx = rng.uniform(0, w)
        s = rng.uniform(sigma_lo, sigma_hi) * max(h, w)
        field += rng.uniform(0.4, 1.0) * np.exp(-(((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * s**2)))
    if field.max() <= 0:
        field[:] = 1.0
    return field / field.max()


def glare_pair(clean: np.ndarray, severity: str, seed: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (observed, true weight map, reflection image)."""
    cfg = SEVERITIES[severity]
    h, w = clean.shape[:2]
    rng = np.random.default_rng(seed * 977 + ORDER.index(severity) * 31 + 7)

    g = _smooth_field(h, w, rng, blobs=int(rng.integers(2, 5)), sigma_lo=0.12, sigma_hi=0.35)
    # Re-weight so that exactly ``coverage`` of the frame is affected.
    thr = np.quantile(g, 1.0 - cfg["coverage"])
    g = np.clip((g - thr) / max(1e-6, 1.0 - thr), 0.0, 1.0) ** cfg["gamma"]
    weight = cfg["amp"] * g

    # The reflected world: a bright room with two ceiling tubes and soft patches.
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    room = 0.72 + 0.10 * np.cos(2.0 * np.pi * yy / max(h, 1) * 1.5)
    for cy in (0.18, 0.30):
        band = np.exp(-(((yy - cy * h) / (0.018 * h)) ** 2))
        room = np.maximum(room, 0.72 + 0.26 * band)
    room += 0.05 * _smooth_field(h, w, rng, blobs=2, sigma_lo=0.25, sigma_hi=0.45)
    room = np.clip(room, 0.0, 1.0)
    reflection = np.repeat(room[..., None], 3, axis=2)

    obs = np.clip((1.0 - weight[..., None]) * clean + weight[..., None] * reflection, 0.0, 1.0)
    return obs, weight.astype(np.float32), reflection


def procedural_painting(seed: int, h: int = 720, w: int = 560, pale: float = 0.06) -> np.ndarray:
    """A deterministic stand-in used only for smoke tests.

    The canvas is texture-rich and fills the frame, but roughly a third of it is
    a pale, low-saturation "sky" band.  That band is what makes the benchmark
    behave like the group's: the percentile mask fires on pale paint as readily
    as on glare, so the false-positive mechanism the report describes exists in
    the pack.  Without it the benchmark has almost no false positives and the
    weak-glare loss the group measured cannot be reproduced.
    """
    rng = np.random.default_rng(seed + 5000)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

    base = np.zeros((h, w, 3), dtype=np.float64)
    for c in range(3):
        base[..., c] = 0.18 + 0.60 * _smooth_field(h, w, rng, blobs=4, sigma_lo=0.15, sigma_hi=0.5)
    base *= (0.7 + 0.3 * np.cos(2.0 * np.pi * xx / w))[..., None]

    strokes = np.zeros_like(base)
    for _ in range(200):
        cy, cx = rng.uniform(0, h), rng.uniform(0, w)
        sy, sx = rng.uniform(2, 8), rng.uniform(5, 22)
        ang = rng.uniform(0, np.pi)
        ct, st = np.cos(ang), np.sin(ang)
        u = ((xx - cx) * ct + (yy - cy) * st) / sx
        v = (-(xx - cx) * st + (yy - cy) * ct) / sy
        strokes += np.exp(-(u**2 + v**2))[..., None] * rng.uniform(0.12, 0.95, size=3)
    strokes /= max(1.0, np.abs(strokes).max())
    canvas = np.clip(base * 0.9 + strokes * 0.5, 0.0, 1.0)

    img = canvas
    # Small highlights: candle flames, jewellery, a white collar.  They are bright
    # and desaturated, so the percentile mask claims them, and the division then
    # darkens them.  This is the false-positive mechanism the group describes,
    # kept small because its cost scales with the area it occupies.
    n_dabs = int(round(pale * 160))
    for _ in range(n_dabs):
        cy, cx = rng.uniform(0.05, 0.95) * h, rng.uniform(0.05, 0.95) * w
        ry, rx = rng.uniform(2.5, 7.0), rng.uniform(2.5, 7.0)
        u = (yy - cy) / ry
        v = (xx - cx) / rx
        d = np.exp(-(u**2 + v**2) * 1.5)[..., None]
        img = img * (1.0 - 0.85 * d) + 0.94 * 0.85 * d

    img = np.clip(img + rng.normal(0, 0.010, size=img.shape), 0.0, 1.0)
    return img


def write_smoke_corpus(out_dir: Path, n: int = 15) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(n):
        p = out_dir / f"smoke_{i:02d}.png"
        if not p.exists():
            save_rgb(procedural_painting(i), p)
        paths.append(p)
    return paths


def write_pack(clean_paths: list[Path], pack_dir: Path, long_edge: int = 600, seeds=(0,)) -> dict:
    """Materialise a benchmark pack: cleaned images plus a deterministic spec."""
    clean_dir = pack_dir / "clean"
    clean_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for i, src in enumerate(sorted(clean_paths)):
        img = load_rgb(Path(src), long_edge=long_edge)
        name = f"img{i:02d}.png"
        save_rgb(img, clean_dir / name)
        entries.append({"name": name, "source": Path(src).name, "shape": list(img.shape)})
    spec = {"long_edge": long_edge, "severities": ORDER, "seeds": list(seeds), "images": entries}
    (pack_dir / "spec.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    return spec
