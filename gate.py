"""Abstention policies evaluated by the study.

A policy maps the signals available before delivery to a decision: emit the
restored image, or emit the original photograph unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Policy:
    name: str
    feature: str | None = None  # None => fixed decision
    tau: float | None = None
    fixed: bool | None = None

    def accepts(self, row: dict) -> bool:
        if self.fixed is not None:
            return self.fixed
        return float(row[self.feature]) >= float(self.tau)


def always(name: str = "Always (v2.3)") -> Policy:
    return Policy(name=name, fixed=True)


def never(name: str = "Never (original)") -> Policy:
    return Policy(name=name, fixed=False)


def threshold(feature: str, tau: float, name: str | None = None) -> Policy:
    return Policy(name=name or f"Gate on {feature}", feature=feature, tau=float(tau))


def oracle(rows: list[dict], name: str = "Oracle gate") -> Policy:
    """Not deployable: accepts exactly the cases whose measured gain is positive."""
    return Policy(name=name, fixed=None, feature="__oracle__", tau=0.0)


def accepts_oracle(row: dict) -> bool:
    return float(row["psnr_out"]) > float(row["psnr_in"])


def select_tau(rows: list[dict], feature: str) -> float:
    """Pick the threshold that maximises mean PSNR on the given rows."""
    if not rows:
        return 0.0
    values = np.array([float(r[feature]) for r in rows])
    cand = np.unique(np.round(values, 6))
    if cand.size == 1:
        return float(cand[0])
    cand = np.concatenate([[cand[0] - 1e-6], cand])
    best_tau, best_score = float(cand[0]), -1e9
    for t in cand:
        score = mean_psnr_with_policy(rows, feature, float(t))
        if score > best_score + 1e-9:
            best_tau, best_score = float(t), score
    return best_tau


def mean_psnr_with_policy(rows: list[dict], feature: str, tau: float) -> float:
    vals = []
    for r in rows:
        vals.append(float(r["psnr_out"]) if float(r[feature]) >= tau else float(r["psnr_in"]))
    return float(np.mean(vals))


def spearman(x, y) -> float:
    """Spearman rank correlation without scipy."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if x.size < 3:
        return float("nan")

    def ranks(a):
        order = np.argsort(a, kind="mergesort")
        r = np.empty(a.size, dtype=np.float64)
        r[order] = np.arange(a.size, dtype=np.float64)
        # average ties
        vals, inv, counts = np.unique(a, return_inverse=True, return_counts=True)
        if np.any(counts > 1):
            sums = np.zeros(vals.size)
            np.add.at(sums, inv, r)
            r = (sums / counts)[inv]
        return r

    rx, ry = ranks(x), ranks(y)
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    den = np.sqrt((rx**2).sum() * (ry**2).sum())
    if den <= 0:
        return float("nan")
    return float((rx * ry).sum() / den)
