"""Turn per-condition rows into the result tables and the summary JSON.

Thresholds are chosen by leave-one-image-out: for every held-out photograph the
decision threshold is fitted on the conditions of the other images and applied
to the held-out one.  The in-sample optimum is reported alongside so that the
optimism of tuning on the evaluation set is visible.

PSNR is capped at 60 dB throughout.  The cap is needed because the benchmark
contains a "no glare" condition, for which the untreated photograph is its own
reference and the metric is otherwise infinite; 60 dB is the value the harness
assigns to an unmodified image.
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gate  # noqa: E402
import metrics  # noqa: E402

CAP = 60.0
FEATURES = {
    "eem": "Expected edit magnitude (EEM)",
    "coverage": "Mask coverage",
    "sat_in_mask": "Mean saturation in mask",
}
SEV_ORDER = ["none", "weak", "medium", "strong"]


def _policy_stats(df: pd.DataFrame, accepted: np.ndarray) -> dict:
    psnr = np.where(accepted, df["psnr_out"].to_numpy(), df["psnr_in"].to_numpy())
    gain = psnr - df["psnr_in"].to_numpy()
    de = np.where(accepted, df["de_out"].to_numpy(), df["de_in"].to_numpy())
    ssim = np.where(accepted, df["ssim_out"].to_numpy(), df["ssim_in"].to_numpy())
    glare = (df["severity"] != "none").to_numpy()
    no_glare = ~glare
    return {
        "mean_psnr": float(psnr.mean()),
        "mean_psnr_glare": float(psnr[glare].mean()),
        "coverage": float(accepted.mean()),
        "accepted": int(accepted.sum()),
        "accepted_no_glare": int(accepted[no_glare].sum()),
        "coverage_glare": float(accepted[glare].mean()),
        "frac_improved": float((gain > 0).mean()),
        "mean_gain": float(gain.mean()),
        "worst_gain": float(gain.min()),
        "mean_delta_e": float(de.mean()),
        "mean_ssim": float(ssim.mean()),
        "loss_on_no_glare": float(df.loc[no_glare, "psnr_out"].mean()),
    }


def _lopo_decisions(df: pd.DataFrame, feature: str) -> tuple[np.ndarray, list[float]]:
    accepted = np.zeros(len(df), dtype=bool)
    taus = []
    for img in df["image"].unique():
        test = (df["image"] == img).to_numpy()
        tau = gate.select_tau(df[~test].to_dict("records"), feature)
        taus.append(tau)
        accepted[test] = df.loc[test, feature].to_numpy() >= tau
    return accepted, taus


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=HERE / "out")
    args = ap.parse_args()

    df = pd.read_csv(args.out / "results.csv")
    for col in ("psnr_in", "psnr_out", "psnr_glare_in", "psnr_glare_out"):
        df[col] = df[col].clip(upper=CAP)
    df["gain"] = df["psnr_out"] - df["psnr_in"]
    df["de_change"] = df["de_out"] - df["de_in"]
    rows = df.to_dict("records")

    sevs = [s for s in SEV_ORDER if s in set(df["severity"])]
    policies = {
        "Never (original)": np.zeros(len(df), dtype=bool),
        "Always (v2.3)": np.ones(len(df), dtype=bool),
        "Oracle gate": df["gain"].to_numpy() > 0,
    }
    taus: dict[str, list[float]] = {}
    for feat in FEATURES:
        acc, ts = _lopo_decisions(df, feat)
        label = f"Gate: {FEATURES[feat]}"
        policies[label] = acc
        taus[label] = ts

    summary: dict = {
        "n_images": int(df["image"].nunique()),
        "n_conditions": int(len(df)),
        "severities": sevs,
        "n_seeds": int(df["seed"].nunique()),
        "backend": str(df["backend"].iloc[0]),
        "psnr_cap": CAP,
        "policies": {},
        "per_severity": {},
        "correlations": {},
        "thresholds": {},
        "runtime": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "seconds_per_condition": float(df["seconds"].mean()),
            "total_restoration_seconds": float(df["seconds"].sum()),
        },
    }

    for name, acc in policies.items():
        summary["policies"][name] = _policy_stats(df, acc)

    for name, acc in policies.items():
        per = {}
        for sev in sevs:
            sel = (df["severity"] == sev).to_numpy()
            per[sev] = float(
                np.where(acc[sel], df.loc[sel, "psnr_out"], df.loc[sel, "psnr_in"]).mean()
            )
        summary["per_severity"][name] = per

    for feat in FEATURES:
        label = f"Gate: {FEATURES[feat]}"
        summary["thresholds"][feat] = {
            "lopo_mean": float(np.mean(taus[label])),
            "lopo_min": float(np.min(taus[label])),
            "lopo_max": float(np.max(taus[label])),
            "insample": float(gate.select_tau(rows, feat)),
        }

    for feat in FEATURES:
        summary["correlations"][feat] = gate.spearman(df[feat].to_numpy(), df["gain"].to_numpy())

    # Risk-coverage path for the EEM gate over all conditions.
    vals = np.unique(np.round(df["eem"].to_numpy(), 9))
    cand = np.concatenate([[vals[0] - 1e-9], vals])
    cov, mean_psnr = [], []
    for t in cand:
        acc = df["eem"].to_numpy() >= t
        psnr = np.where(acc, df["psnr_out"].to_numpy(), df["psnr_in"].to_numpy())
        cov.append(float(acc.mean()))
        mean_psnr.append(float(psnr.mean()))
    summary["risk_coverage"] = {
        "coverage": cov,
        "mean_psnr": mean_psnr,
        "never_psnr": float(df["psnr_in"].mean()),
        "always_psnr": float(df["psnr_out"].mean()),
    }

    acc_eem = policies[f"Gate: {FEATURES['eem']}"]
    glare = (df["severity"] != "none").to_numpy()
    summary["acceptance_by_severity"] = {
        sev: float(acc_eem[(df["severity"] == sev).to_numpy()].mean()) for sev in sevs
    }
    summary["harm"] = {
        "n_harmful_conditions": int((df["gain"] <= 0).sum()),
        "n_harmful_accepted": int(((df["gain"] <= 0) & acc_eem).sum()),
        "n_harmful_rejected": int(((df["gain"] <= 0) & ~acc_eem).sum()),
        "n_helpful_rejected": int(((df["gain"] > 0) & ~acc_eem).sum()),
        "n_harmful_glare": int((df.loc[glare, "gain"] <= 0).sum()),
    }
    summary["gain_stats"] = {
        "min": float(df["gain"].min()),
        "max": float(df["gain"].max()),
        "mean": float(df["gain"].mean()),
        "by_severity": {
            sev: {
                "mean": float(df.loc[df["severity"] == sev, "gain"].mean()),
                "median": float(df.loc[df["severity"] == sev, "gain"].median()),
                "n_negative": int((df.loc[df["severity"] == sev, "gain"] <= 0).sum()),
            }
            for sev in sevs
        },
    }
    summary["baseline_metrics"] = {
        "psnr_in": float(df["psnr_in"].mean()),
        "psnr_out": float(df["psnr_out"].mean()),
        "psnr_glare_in": float(df["psnr_glare_in"].mean()),
        "psnr_glare_out": float(df["psnr_glare_out"].mean()),
        "ssim_in": float(df["ssim_in"].mean()),
        "ssim_out": float(df["ssim_out"].mean()),
        "de_in": float(df["de_in"].mean()),
        "de_out": float(df["de_out"].mean()),
        "coverage": float(df["coverage"].mean()),
        "coverage_min": float(df["coverage"].min()),
        "coverage_max": float(df["coverage"].max()),
    }
    ng = df[df["severity"] == "none"]
    summary["no_glare"] = {
        "n": int(len(ng)),
        "mean_psnr_out": float(ng["psnr_out"].mean()),
        "min_psnr_out": float(ng["psnr_out"].min()),
        "max_psnr_out": float(ng["psnr_out"].max()),
        "mean_eem": float(ng["eem"].mean()),
        "mean_coverage": float(ng["coverage"].mean()),
        "accepted_by_gate": int(acc_eem[(df["severity"] == "none").to_numpy()].sum()),
    }
    emm = "Gate: Expected edit magnitude (EEM)"
    summary["decline"] = 1.0 - summary["policies"][emm]["coverage"]
    summary["gap_to_always"] = (
        summary["policies"][emm]["mean_psnr"] - summary["policies"]["Always (v2.3)"]["mean_psnr"]
    )
    summary["oracle_gap"] = (
        summary["policies"]["Oracle gate"]["mean_psnr"] - summary["policies"][emm]["mean_psnr"]
    )
    summary["gate_over_never"] = (
        summary["policies"][emm]["mean_psnr"] - summary["policies"]["Never (original)"]["mean_psnr"]
    )
    summary["glare_decline"] = 1.0 - summary["policies"][emm]["coverage_glare"]
    summary["gate_glare_cost"] = (
        summary["policies"]["Always (v2.3)"]["mean_psnr_glare"]
        - summary["policies"][emm]["mean_psnr_glare"]
    )
    summary["always_gain_glare"] = (
        summary["policies"]["Always (v2.3)"]["mean_psnr_glare"]
        - summary["policies"]["Never (original)"]["mean_psnr_glare"]
    )
    summary["checks"] = {"delta_e_max_error": float(metrics.check_delta_e()[1])}

    (args.out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    pd.DataFrame(summary["policies"]).T.reset_index().rename(columns={"index": "policy"}).to_csv(
        args.out / "table_policy.csv", index=False
    )
    pd.DataFrame(summary["per_severity"]).T.reset_index().rename(columns={"index": "policy"}).to_csv(
        args.out / "table_severity.csv", index=False
    )
    pd.DataFrame(summary["risk_coverage"]).to_csv(args.out / "risk_coverage.csv", index=False)
    print(json.dumps({k: round(v["mean_psnr"], 3) for k, v in summary["policies"].items()}, indent=2))
    print("wrote", args.out / "summary.json")


if __name__ == "__main__":
    main()
