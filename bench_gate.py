"""Run the restoration over a benchmark pack and record per-image signals.

One row of ``out/results.csv`` is one (image, severity, seed) condition, with
the four metrics of the report, the three candidate gate signals, and the
runtime of the restoration itself.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import glare_repro  # noqa: E402
import metrics  # noqa: E402
import synth  # noqa: E402

GLARE_WEIGHT = 0.15  # PSNR@glare is restricted to pixels above this true weight
PSNR_CAP = 60.0  # an unmodified image is its own reference; cap keeps the metric finite


class ReproBackend:
    """Standalone re-implementation of v2.3 plus its own glare generator."""

    name = "repro"

    def restore(self, img):
        return glare_repro.restore(img)

    def glare(self, clean, severity, seed):
        return synth.glare_pair(clean, severity, seed)


class GroupBackend:
    """Adapter over the group's ``src/glarelib.py`` (v2.3)."""

    name = "group"

    def __init__(self, src_dir: Path):
        self.src_dir = Path(src_dir)
        module_path = self.src_dir / "glarelib.py"
        if not module_path.exists():
            raise SystemExit(
                f"glarelib.py not found in {self.src_dir}. Point --src at the "
                f"prototype's src/ directory, or use --backend repro."
            )
        spec = importlib.util.spec_from_file_location("glarelib", module_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        self.mod = mod
        missing = [n for n in ("m_ours", "detect_glare_mask", "_diffuse_fill")
                   if not hasattr(mod, n)]
        if missing:
            raise SystemExit(f"glarelib is missing {missing}; cannot run the group backend.")

    def describe(self) -> str:
        return f"group backend: {self.src_dir}  (m_ours, synth_reflection)"

    def glare(self, clean, severity, seed):
        """Use the group's own degradation model, exactly as run_experiment.py does."""
        obs, alpha, reflected = self.mod.synth_reflection(
            clean, severity=severity, seed=seed, return_layers=True
        )
        return np.asarray(obs), np.asarray(alpha), np.asarray(reflected)

    def restore(self, img):
        out, mask = self.mod.m_ours(img, return_mask=True)
        filled = self.mod._diffuse_fill(img, mask)
        return np.asarray(out), np.asarray(mask), np.asarray(filled)


def run(pack_dir: Path, out_dir: Path, backend, limit: int | None = None) -> pd.DataFrame:
    spec = json.loads((pack_dir / "spec.json").read_text(encoding="utf-8"))
    rows = []
    n_done = 0
    total = len(spec["images"]) * len(spec["severities"]) * len(spec["seeds"])
    t_start = time.perf_counter()
    for entry in spec["images"]:
        clean = synth.load_rgb(pack_dir / "clean" / entry["name"], long_edge=spec["long_edge"])
        for sev in spec["severities"]:
            for seed in spec["seeds"]:
                if sev == "none":
                    obs = clean
                    weight = np.zeros(clean.shape[:2], dtype=np.float32)
                else:
                    obs, weight, _ = backend.glare(clean, sev, seed)
                t0 = time.perf_counter()
                out, mask, filled = backend.restore(obs)
                dt = time.perf_counter() - t0
                out = np.clip(np.asarray(out, dtype=np.float64), 0.0, 1.0)

                glare_mask = weight > GLARE_WEIGHT
                glare_area = float(glare_mask.mean())
                glare_px = glare_mask if bool(glare_mask.any()) else None
                sig = glare_repro.edit_signals(obs, mask, filled)

                def cap(x: float) -> float:
                    return float(min(x, PSNR_CAP))

                rows.append(
                    {
                        "image": entry["name"],
                        "source": entry["source"],
                        "severity": sev,
                        "seed": seed,
                        "psnr_in": cap(metrics.psnr(obs, clean)),
                        "psnr_out": cap(metrics.psnr(out, clean)),
                        "psnr_glare_in": cap(metrics.psnr(obs, clean, glare_px)),
                        "psnr_glare_out": cap(metrics.psnr(out, clean, glare_px)),
                        "ssim_in": metrics.ssim(obs, clean),
                        "ssim_out": metrics.ssim(out, clean),
                        "de_in": metrics.mean_delta_e(obs, clean),
                        "de_out": metrics.mean_delta_e(out, clean),
                        "coverage": sig["coverage"],
                        "mean_excess": sig["mean_excess"],
                        "eem": sig["eem"],
                        "sat_in_mask": sig["sat_in_mask"],
                        "glare_area": glare_area,
                        "seconds": dt,
                        "backend": backend.name,
                    }
                )
                n_done += 1
                if limit and n_done >= limit:
                    break
            if limit and n_done >= limit:
                break
        if limit and n_done >= limit:
            break
        print(f"  {n_done}/{total} conditions", flush=True)

    df = pd.DataFrame(rows)
    df["gain"] = df["psnr_out"] - df["psnr_in"]
    df["gain_glare"] = df["psnr_glare_out"] - df["psnr_glare_in"]
    df["de_change"] = df["de_out"] - df["de_in"]
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / "results.csv", index=False)
    print(f"wrote {out_dir / 'results.csv'}  ({len(df)} rows, {time.perf_counter() - t_start:.1f} s)")
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", type=Path, default=HERE / "pack")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--backend", choices=["repro", "group"], default="repro")
    ap.add_argument("--glare", choices=["auto", "repro", "group"], default="auto",
                    help="which degradation model to use (auto: follow --backend)")
    ap.add_argument("--src", type=Path, default=None, help="prototype src/ for --backend group")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    if not (args.pack / "spec.json").exists():
        raise SystemExit(
            f"no pack at {args.pack}. Build one first:\n"
            f"  python make_pack.py --smoke --pack {args.pack}"
        )
    glare_mode = args.glare if args.glare != "auto" else args.backend
    if glare_mode == "group" and args.backend != "group":
        raise SystemExit("group glare needs the group backend (--backend group)")
    backend = ReproBackend() if args.backend == "repro" else GroupBackend(args.src)
    if hasattr(backend, "describe"):
        print(backend.describe())
    run(args.pack, args.out, backend, limit=args.limit)


if __name__ == "__main__":
    main()
