# CDT501 individual paper: abstention for mask-constrained glass-reflection removal

Code, tests and saved outputs for the individual report *Knowing when not to restore:
a risk-coverage analysis of abstention for mask-constrained glass-reflection removal*
(Xu Dandan, 3230278, Section 1 / Group 3).

## What is here

| file | role |
|---|---|
| `bench_gate.py` | runs the 60 conditions; `--backend group` calls the group's own `glarelib` |
| `gate.py` | policies, leave-one-image-out threshold fitting, Spearman correlation |
| `analyze_gate.py` | builds the tables and `out_group/summary.json` |
| `check_gate.py` | six self-checks (CIEDE2000 pairs, determinism, no pixel outside the mask, schema, bounds, reproducibility) |
| `metrics.py` | PSNR, PSNR@glare, SSIM, CIEDE2000 |
| `plot_rc.py` | Figure 1, drawn with Pillow |
| `synth.py`, `make_pack.py`, `calibrate.py` | benchmark pack and the calibrated corpus used in Section 5.2 |
| `glare_repro.py` | standalone re-implementation of v2.3, used by `--backend repro` |
| `run_all.py` | one command for the whole pipeline |
| `out_group/` | the run reported in the paper: results.csv, summary.json, tables, Figure 1 |
| `pack_group/spec.json` | image list, severities and seed of the benchmark pack |

## Reproduce

```
python run_all.py --clean ../data/clean --backend group --src ../src
```

Python 3.10+ with numpy, pandas and Pillow. The run recomputes the 60 conditions
(about five minutes on one CPU core), rebuilds the tables and the figure, and finishes
with the six self-checks; any failed check exits non-zero.

The fifteen paintings (The Met, CC0) and the group's `src/glarelib.py` are not
redistributed here; they remain in the group repository. `pack_group/spec.json`
records what is needed to rebuild the pack.