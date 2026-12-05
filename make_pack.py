"""Build a benchmark pack from a folder of clean images (or a smoke corpus)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import synth  # noqa: E402

EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--clean", type=Path, default=None, help="folder of clean photographs/paintings")
    ap.add_argument("--pack", type=Path, default=HERE / "pack")
    ap.add_argument("--long-edge", type=int, default=600)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    ap.add_argument("--smoke", action="store_true", help="generate the procedural smoke corpus first")
    ap.add_argument("--n-smoke", type=int, default=15)
    args = ap.parse_args()

    if args.smoke:
        clean_dir = args.pack / "smoke_clean"
        paths = synth.write_smoke_corpus(clean_dir, n=args.n_smoke)
    else:
        if args.clean is None:
            raise SystemExit("--clean is required unless --smoke is given")
        paths = sorted(p for p in Path(args.clean).rglob("*") if p.suffix.lower() in EXTS)
        if not paths:
            raise SystemExit(f"no images found under {args.clean}")
        if len(paths) != 15:
            print(f"note: {len(paths)} images found (the group benchmark uses 15)")
    spec = synth.write_pack(paths, args.pack, long_edge=args.long_edge, seeds=args.seeds)
    print(f"pack ready: {args.pack}  images={len(spec['images'])}  seeds={spec['seeds']}")


if __name__ == "__main__":
    main()
