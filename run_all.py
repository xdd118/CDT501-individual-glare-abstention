"""One command for the whole study: pack -> benchmark -> analysis -> figure -> checks.

Examples
--------
Smoke test with the procedural corpus (works offline, no group archive):

    python run_all.py --smoke

The study on the group's own clean images and prototype:

    python run_all.py --clean ../data/clean --backend group --src ../src --report
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def call(args: list[str]) -> None:
    print("\n$ " + " ".join(args), flush=True)
    r = subprocess.run([sys.executable] + args, cwd=HERE)
    if r.returncode != 0:
        raise SystemExit(f"step failed: {args[0]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--clean", type=Path, default=None, help="folder of 15 clean images")
    ap.add_argument("--smoke", action="store_true", help="use the procedural smoke corpus")
    ap.add_argument("--pack", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--backend", choices=["repro", "group"], default="repro")
    ap.add_argument("--src", type=Path, default=None)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--long-edge", type=int, default=600)
    ap.add_argument("--report", action="store_true", help="rebuild the DOCX from the results")
    ap.add_argument("--skip-pack", action="store_true")
    args = ap.parse_args()

    if not args.smoke and args.clean is None and not args.skip_pack:
        print("No --clean folder given, so the procedural smoke corpus is used.\n"
              "For the real study run:\n"
              "  python run_all.py --clean ../data/clean --backend group --src ../src --report\n")
        args.smoke = True

    tag = "smoke" if args.smoke else "study"
    pack = args.pack or HERE / f"pack_{tag}"
    out = args.out or HERE / f"out_{tag}"

    if not args.skip_pack:
        pack_args = ["make_pack.py", "--pack", str(pack), "--long-edge", str(args.long_edge)]
        if args.smoke:
            pack_args += ["--smoke"]
        else:
            if args.clean is None:
                raise SystemExit("give --clean DIR or --smoke")
            pack_args += ["--clean", str(args.clean)]
        pack_args += ["--seeds", *[str(s) for s in args.seeds]]
        call(pack_args)

    bench = ["bench_gate.py", "--pack", str(pack), "--out", str(out), "--backend", args.backend]
    if args.backend == "group":
        if args.src is None:
            raise SystemExit("--backend group needs --src PATH/TO/prototype/src")
        bench += ["--src", str(args.src)]
    call(bench)
    call(["analyze_gate.py", "--out", str(out)])
    call(["plot_rc.py", "--summary", str(out / "summary.json"), "--out", str(out / "fig_risk_coverage.png")])
    call(["check_gate.py", "--pack", str(pack), "--out", str(out)])

    if args.report:
        report_args = ["build_report.py", "--summary", str(out / "summary.json"),
                       "--figure", str(out / "fig_risk_coverage.png")]
        if args.smoke:
            report_args.append("--procedural")
        call(report_args)

    print(f"\nresults: {out}")
    print(f"python:  {sys.version.split()[0]}")
    print(f"figure:  {out / 'fig_risk_coverage.png'}")


if __name__ == "__main__":
    main()
