"""Six self-checks, in the spirit of the group's check_env.py.

Run after ``bench_gate.py`` and ``analyze_gate.py``; every gate is a property
that would change a reported number if it failed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gate  # noqa: E402
import glare_repro  # noqa: E402
import metrics  # noqa: E402
import synth  # noqa: E402

REQUIRED_COLUMNS = [
    "image", "severity", "seed", "psnr_in", "psnr_out", "psnr_glare_in",
    "psnr_glare_out", "ssim_in", "ssim_out", "de_in", "de_out",
    "coverage", "mean_excess", "eem", "sat_in_mask", "gain", "seconds",
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", type=Path, default=HERE / "pack")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    args = ap.parse_args()

    spec_path = args.pack / "spec.json"
    if not spec_path.exists():
        raise SystemExit(
            f"no pack at {args.pack}. Build one first: python make_pack.py --smoke"
        )
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    results = []
    failures = 0

    def record(name: str, ok: bool, detail: str) -> None:
        nonlocal failures
        failures += 0 if ok else 1
        results.append((name, ok))
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    # 1. CIEDE2000 against the published test pairs.
    n, worst = metrics.check_delta_e()
    record("delta-E00 implementation", worst < 1e-3, f"{n} Sharma pairs, max error {worst:.2e}")

    # 2. Determinism of the restoration, on the first image of the pack.
    first = spec["images"][0]["name"]
    clean = synth.load_rgb(args.pack / "clean" / first, spec["long_edge"])
    obs, _, _ = synth.glare_pair(clean, "medium", 0)
    a1, m1, f1 = glare_repro.restore(obs)
    a2, m2, f2 = glare_repro.restore(obs)
    same = np.array_equal(a1, a2) and np.array_equal(m1, m2) and np.array_equal(f1, f2)
    record("determinism", same, "two runs are bit-identical")

    # 3. The no-pixel-outside-the-mask contract.
    outside = m1 < 0.5
    max_out = float(np.abs(a1 - obs)[outside].max()) if outside.any() else 0.0
    record("contract C4 (outside mask unchanged)", max_out == 0.0, f"max |delta| = {max_out:.3e}")

    # 4. Results table schema and completeness.
    csv = args.out / "results.csv"
    if not csv.exists():
        raise SystemExit(f"no results at {csv}. Run bench_gate.py first.")
    df = pd.read_csv(csv)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    expected = len(spec["images"]) * len(spec["severities"]) * len(spec["seeds"])
    ok = not missing and len(df) == expected and not df[REQUIRED_COLUMNS].isna().any().any()
    record("results schema", ok, f"{len(df)} rows (expected {expected}), missing={missing}")

    # 5. Metric bounds and severity ordering.
    psnr_ok = bool(((df["psnr_in"] > 0) & (df["psnr_in"] <= 60.0 + 1e-6)).all())
    ssim_ok = bool(((df["ssim_in"] >= -1) & (df["ssim_in"] <= 1)).all())
    de_ok = bool((df["de_in"] >= 0).all())
    means = {s: df.loc[df.severity == s, "psnr_in"].mean() for s in ("weak", "medium", "strong")}
    order = means["weak"] > means["medium"] > means["strong"]
    record(
        "metric bounds and severity ordering",
        psnr_ok and ssim_ok and de_ok and order,
        f"psnr_in {means['weak']:.2f} > {means['medium']:.2f} > {means['strong']:.2f} dB",
    )

    # 6. The reported gate is reproducible from the raw rows.
    summary_path = args.out / "summary.json"
    if not summary_path.exists():
        record("gate reproducibility", False, "summary.json not found; run analyze_gate.py first")
    else:
        s = json.loads(summary_path.read_text(encoding="utf-8"))
        acc = np.zeros(len(df), dtype=bool)
        for img in df["image"].unique():
            test = (df["image"] == img).to_numpy()
            tau = gate.select_tau(df[~test].to_dict("records"), "eem")
            acc[test] = df.loc[test, "eem"].to_numpy() >= tau
        reported = s["policies"]["Gate: Expected edit magnitude (EEM)"]["coverage"]
        ok = abs(float(acc.mean()) - float(reported)) < 1e-9
        record(
            "gate reproducibility",
            ok,
            f"recomputed coverage {acc.mean():.4f} vs reported {reported:.4f}",
        )

    print()
    if failures:
        print(f"{failures} gate(s) failed")
        raise SystemExit(1)
    print(f"all {len(results)} gates passed")


if __name__ == "__main__":
    main()
