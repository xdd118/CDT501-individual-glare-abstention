"""A standalone re-implementation of the Group 3 prototype (v2.3) core.

This module exists so that the abstention study can be developed and
smoke-tested without the group's archive.  The nine operative lines follow the
listing in Section 5 of the group report, and every parameter value is the one
the group publishes (74th / 45th percentile thresholds, radii 16/8/4/2/1,
division exponent 0.60, gain clip [0.6, 2.4], unsharp weight 0.30).

When the real prototype is available, pass ``--backend group`` to
``bench_gate.py``; this file is then used only by ``check_gate.py``.
"""
from __future__ import annotations

import numpy as np

PCT_BRIGHT = 74.0
PCT_SAT = 45.0
DIVISION_EXPO = 0.60
GAIN_CLIP = (0.6, 2.4)
UNSHARP = 0.30
DIFFUSE_RADII = (16, 8, 4, 2, 1)
DIFFUSE_ITERS = 2


def to_gray(img: np.ndarray) -> np.ndarray:
    return 0.299 * img[..., 0] + 0.587 * img[..., 1] + 0.114 * img[..., 2]


def saturation(img: np.ndarray) -> np.ndarray:
    mx = img.max(axis=-1)
    mn = img.min(axis=-1)
    return np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0.0)


def _box_sum(a: np.ndarray, k: int) -> np.ndarray:
    """Sum over every k x k window, zero padded, same size output."""
    pad = np.zeros((a.shape[0] + k, a.shape[1] + k) + a.shape[2:], dtype=np.float64)
    pad[: a.shape[0], : a.shape[1]] = a
    c = pad.cumsum(0).cumsum(1)
    return c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]


def _window_sum(a: np.ndarray, r: int) -> np.ndarray:
    """Sum over a (2r+1)^2 window at every pixel, edge padded, same size."""
    k = 2 * r + 1
    p = np.pad(a, ((r, r), (r, r)) + ((0, 0),) * (a.ndim - 2), mode="edge")
    return _box_sum(p, k)[r:-r, r:-r]


def box_blur(a: np.ndarray, r: int) -> np.ndarray:
    """Mean filter with a (2r+1)^2 window and edge padding."""
    k = 2 * r + 1
    return _window_sum(a, r) / float(k * k)


def dilate(mask: np.ndarray, r: int) -> np.ndarray:
    return (_window_sum(mask, r) > 0.5).astype(np.float64)


def erode(mask: np.ndarray, r: int) -> np.ndarray:
    k = 2 * r + 1
    return (_window_sum(mask, r) > k * k - 0.5).astype(np.float64)


def detect_glare_mask(
    img: np.ndarray, pct_bright: float = PCT_BRIGHT, pct_sat: float = PCT_SAT
) -> np.ndarray:
    """Stage 2: bright and desaturated pixels, closed by dilate(4)-erode(2)-dilate(2)."""
    luma = to_gray(img)
    sat = saturation(img)
    m = (luma > np.percentile(luma, pct_bright)) & (sat < np.percentile(sat, pct_sat))
    m = dilate(m.astype(np.float64), 4)
    m = erode(m, 2)
    m = dilate(m, 2)
    return m


def diffuse_fill(
    img: np.ndarray,
    mask: np.ndarray,
    radii=DIFFUSE_RADII,
    iters: int = DIFFUSE_ITERS,
) -> np.ndarray:
    """Stage 3: multi-scale diffusion of the known pixels into the masked area."""
    fill = img.copy()
    for r in radii:
        for _ in range(iters):
            blurred = box_blur(fill, r)
            fill = np.where(mask[..., None] > 0.5, blurred, img)
    return fill


def restore(
    img: np.ndarray,
    pct_bright: float = PCT_BRIGHT,
    pct_sat: float = PCT_SAT,
    expo: float = DIVISION_EXPO,
    gain_clip=GAIN_CLIP,
    unsharp: float = UNSHARP,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Full pipeline: returns (restored image, glare mask, scene estimate)."""
    mask = detect_glare_mask(img, pct_bright=pct_bright, pct_sat=pct_sat)
    filled = diffuse_fill(img, mask)

    excess = np.clip(to_gray(img) - to_gray(filled), 0.0, None) * mask
    out = np.clip(img - excess[..., None], 0.0, 1.0)

    ref = float(to_gray(filled).mean()) + 1e-3
    gain = np.clip((ref / np.maximum(to_gray(filled), 0.05)) ** expo, *gain_clip)
    divided = np.clip(out * gain[..., None], 0.0, 1.0)
    out = out * (1.0 - mask[..., None]) + divided * mask[..., None]

    soft = box_blur(to_gray(out), 2)[..., None]
    out = np.clip(out + unsharp * (out - soft) * mask[..., None], 0.0, 1.0)
    return out, mask, filled


def edit_signals(img: np.ndarray, mask: np.ndarray, filled: np.ndarray) -> dict:
    """The three candidate gate signals, all available before delivery."""
    luma = to_gray(img)
    excess = np.clip(luma - to_gray(filled), 0.0, None) * mask
    coverage = float(mask.mean())
    mean_excess = float(excess.sum() / max(mask.sum(), 1.0))
    eem = float(excess.mean())  # mean absolute luminance change over the frame
    sat = saturation(img)
    mean_sat_in_mask = float((sat * mask).sum() / max(mask.sum(), 1.0))
    return {
        "coverage": coverage,
        "mean_excess": mean_excess,
        "eem": eem,
        "sat_in_mask": mean_sat_in_mask,
    }
