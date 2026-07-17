"""photograham CLI — refine photogrammetry meshes; render turntable comparisons."""

import argparse
import sys

from photograham import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="photograham",
        description="Refine photogrammetry meshes against capture photos.",
    )
    parser.add_argument("--version", action="version", version=f"photograham {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_ingest = sub.add_parser(
        "ingest", help="extract + decode + cull keyframes from a Polycam raw zip"
    )
    p_ingest.add_argument("zip_path", help="Polycam raw capture zip")
    p_ingest.add_argument("-o", "--output", required=True, help="work directory")
    p_ingest.add_argument(
        "--top", type=int, default=0, help="keep only N sharpest frames (0 = keep all)"
    )

    p_run = sub.add_parser(
        "run", help="full sample pipeline with live progress (ingest + render + compare)"
    )
    p_run.add_argument("sample_dir", help="Samples/<X> directory with raw zip, mesh zip, stl")
    p_run.add_argument("-o", "--output", default="", help="work directory (default work/<name>)")
    p_run.add_argument("--top", type=int, default=60)
    p_run.add_argument("--frames", type=int, default=48)
    p_run.add_argument("--size", type=int, default=480)
    p_run.add_argument("--up", choices=["y", "z"], default="y")

    sub.add_parser("gui", help="windows app: pick sample folder, run, interactive comparison")

    p_compare = sub.add_parser(
        "compare", help="side-by-side untextured turntable video of two meshes"
    )
    p_compare.add_argument("before", help="mesh before refinement (STL/OBJ/PLY/GLB)")
    p_compare.add_argument("after", help="mesh after refinement")
    p_compare.add_argument("-o", "--output", default="compare.mp4", help="output video path")
    p_compare.add_argument("--frames", type=int, default=120, help="frames per revolution")
    p_compare.add_argument("--size", type=int, default=720, help="per-mesh view size in pixels")
    p_compare.add_argument(
        "--up", choices=["y", "z"], default="z", help="vertical axis of the model"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help(sys.stderr)
        return 2

    if args.command == "ingest":
        from photograham.ingest import ingest

        result = ingest(args.zip_path, args.output, top=args.top)
        print(f"kept {result['kept']} frames, skipped {result['skipped']} -> {args.output}")
        return 0

    if args.command == "run":
        from pathlib import Path

        from photograham.tui import run_with_tui

        workdir = args.output or str(Path("work") / Path(args.sample_dir).name.lower())
        run_with_tui(
            args.sample_dir,
            workdir,
            top=args.top,
            frames=args.frames,
            size=args.size,
            up=args.up,
        )
        return 0

    if args.command == "gui":
        from photograham.gui import main as gui_main

        gui_main()
        return 0

    if args.command == "compare":
        from photograham.compare import compare

        out = compare(
            args.before,
            args.after,
            args.output,
            frames=args.frames,
            size=args.size,
            up=args.up,
        )
        print(f"wrote {out}")
        return 0

    return 2  # unreachable: argparse rejects unknown commands


if __name__ == "__main__":
    sys.exit(main())
