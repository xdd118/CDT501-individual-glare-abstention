# Individual study: when should the restorer decline?

Everything needed for the individual report lives in this folder. The report is
generated, not written by hand: `build_report.py` reads `out/summary.json` and
rebuilds the DOCX from the course template, so every number in the prose and in
the tables comes from the recorded run.

PyCharm users: see `../PYCHARM_SETUP.md` for the interpreter, the run
configurations and a table of common errors.

## 1. What the study measures

On each of fifteen images and four input conditions (no glare, weak, medium,
strong) the group's v2.3 restoration runs unchanged. One row of
`out/results.csv` records four metrics, three candidate gate signals and the
decision outcome. Five policies are then compared:

| policy | decision |
|---|---|
| Never restore | always deliver the original |
| Always restore (v2.3) | always deliver the restoration |
| Gate on mask coverage | restore iff coverage >= tau |
| Gate on in-mask saturation | restore iff saturation >= tau |
| Gate on expected edit magnitude | restore iff EEM >= tau |
| Oracle gate | restore iff the measured gain is positive (not deployable) |

`tau` is fitted **leave-one-image-out**: for each held-out image the threshold
is chosen on the other fourteen and applied to it, so no reported decision was
tuned on the image it is scored on.

## 2. Quick start (works offline, no group archive)

```powershell
python run_all.py --smoke --report
```

This generates a procedural smoke corpus, builds the pack, runs the 60
conditions (about four minutes on one CPU core), analyses them, draws Figure 1,
runs the six self-checks and rebuilds the report. The report it writes carries a
red banner saying it was built from the smoke corpus, so it cannot be submitted
by accident.

## 3. The run that produces the submittable report

Copy the group's prototype next to this folder so that the layout is

```
cdt501_individual/
  individual/        <- this folder
  src/glarelib.py    <- the group's v2.3 code
  data/clean/        <- the fifteen paintings
```

then

```powershell
python run_all.py --clean ../data/clean --backend group --src ../src --report
```

`--backend group` imports `src/glarelib.py` and uses its own
`detect_glare_mask` and `_diffuse_fill`; the restoration entry point is taken
from `restore_image`, `restore`, `restore_photo` or `process_image`, whichever
exists, and if none does the nine lines published in the group report are
composed from the module's primitives.

The banner disappears because the pack is no longer procedural, and section 3
and section 5 describe the corpus as the group's paintings.

Fill in your name and student ID at the same time:

```powershell
python build_report.py --summary out_study/summary.json `
    --figure out_study/fig_risk_coverage.png `
    --name "Your Name / 3xxxxxx" --out "../report/YourName_ID_Abstention.docx"
```

Filenames must follow `YourName_StudentID_TopicName.docx`; rename on submission.

## 4. Files

| file | role |
|---|---|
| `glare_repro.py` | standalone re-implementation of v2.3 (used by `--backend repro`) |
| `synth.py` | superposition glare generator, procedural corpus, pack writer |
| `make_pack.py` | builds `pack/spec.json` and `pack/clean/*.png` |
| `calibrate.py` | bisects the glare amplitude so the untreated PSNR matches 24.51 / 18.27 / 14.69 dB |
| `metrics.py` | PSNR, PSNR@glare, SSIM, CIEDE2000 with the Sharma verification pairs |
| `gate.py` | policies, threshold fitting, Spearman correlation |
| `bench_gate.py` | runs every condition and writes `out/results.csv` |
| `analyze_gate.py` | leave-one-image-out decisions, tables, `out/summary.json` |
| `plot_rc.py` | Figure 1, drawn with Pillow (no plotting library is installed) |
| `check_gate.py` | six self-checks |
| `build_report.py` | DOCX builder (template found in `../template/`) |
| `run_all.py` | the whole pipeline in one command |

## 5. Self-checks

`check_gate.py` fails the run if any of these breaks:

1. CIEDE2000 against the 34 published test pairs (max error < 1e-3);
2. determinism: two runs on the same input are bit-identical;
3. contract C4: no pixel outside the mask changes;
4. results schema: expected row count, required columns, no NaN;
5. metric bounds and severity ordering;
6. the reported gate is reproducible from the raw rows.

The current run passes all six; `delta-E00` deviates by 4.95e-05 from the
published values, which is the numerical precision of a float64 implementation.

## 6. Things to know before submitting

- PSNR is capped at 60 dB. The glare-free condition has no finite PSNR against
  its own reference, and 60 dB is the value the harness assigns to an
  unmodified image. The cap is stated in section 3 of the report.
- The calibrated pack reproduces the group's untreated PSNR (24.51 / 18.27 /
  14.69 dB) to within 0.01 dB on the procedural corpus. Re-run `calibrate.py`
  if you change the corpus, and update `synth.SEVERITIES` with the printed
  amplitudes.
- The report is about 8 to 9 pages at the current length (limit 10, title page
  included, references excluded). Check the page count in Word before
  submitting; LibreOffice was not available in the build environment.
- The AI disclosure in the report is written from the actual division of work.
  Read it and correct it if your own contribution differs.
