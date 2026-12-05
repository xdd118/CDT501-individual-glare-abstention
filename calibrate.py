"""Calibrate the glare amplitude so that the untreated PSNR of the generated
pack reproduces the group benchmark's published values (24.51 / 18.27 / 14.69 dB).

The coverage and the plateau exponent stay at the values in ``synth.SEVERITIES``;
only the peak weight is bisected.  Print the constants here into synth.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics  # noqa: E402
import synth  # noqa: E402

TARGET = {"weak": 24.51, "medium": 18.27, "strong": 14.69}


def achieved(sev: str, amp: float, imgs) -> float:
    cfg = dict(synth.SEVERITIES[sev])
    cfg["amp"] = float(amp)
    synth.SEVERITIES[sev] = cfg
    return float(np.mean([metrics.psnr(synth.glare_pair(im, sev, 0)[0], im) for im in imgs]))


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    imgs = [synth.load_rgb(Path(f"pack_smoke/clean/img{i:02d}.png"), 600) for i in range(min(n, 15))]
    for sev in ["weak", "medium", "strong"]:
        lo, hi = 0.03, 0.99
        for _ in range(14):
            mid = 0.5 * (lo + hi)
            val = achieved(sev, mid, imgs)
            if val > TARGET[sev]:  # too little glare -> more amplitude
                lo = mid
            else:
                hi = mid
        amp = round(0.5 * (lo + hi), 3)
        val = achieved(sev, amp, imgs)
        print(f"{sev:6s} amp={amp:.3f}  achieved {val:.2f} dB  (published {TARGET[sev]:.2f}, "
              f"delta {val - TARGET[sev]:+.2f})")


if __name__ == "__main__":
    main()
