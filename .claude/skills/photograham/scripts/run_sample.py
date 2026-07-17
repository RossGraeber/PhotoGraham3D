"""One-shot Polycam sample processing with live progress.

Usage: python run_sample.py Samples/<Name> [--top 60] [--frames 48] [--size 480] [--up y]
Thin wrapper over photograham.tui.run_with_tui (asset auto-detection included).
"""

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

# Windows consoles default to cp1252; Polycam filenames contain ’ and •
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sample_dir")
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--frames", type=int, default=48)
    ap.add_argument("--size", type=int, default=480)
    ap.add_argument("--up", default="y", choices=["y", "z"])
    args = ap.parse_args()

    from photograham.tui import run_with_tui

    sample = Path(args.sample_dir)
    run_with_tui(
        sample,
        REPO / "work" / sample.name.lower(),
        top=args.top,
        frames=args.frames,
        size=args.size,
        up=args.up,
    )


if __name__ == "__main__":
    main()
