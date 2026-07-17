"""One-shot Polycam sample processing: ingest raw zip + compare STL vs OBJ.

Usage: python run_sample.py Samples/<Name> [--top 60] [--frames 48] [--size 480] [--up y]
Auto-detects the raw capture zip (has keyframes/) and the mesh zip (has .obj).
"""

import argparse
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

# Windows consoles default to cp1252; Polycam filenames contain ’ and •
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def classify_zips(sample_dir: Path):
    raw = mesh = None
    for z in sorted(sample_dir.glob("*.zip")):
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
        if any(n.startswith("keyframes/") for n in names):
            raw = z
        elif any(n.lower().endswith(".obj") for n in names):
            mesh = z
    return raw, mesh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sample_dir")
    ap.add_argument("--top", type=int, default=60)
    ap.add_argument("--frames", type=int, default=48)
    ap.add_argument("--size", type=int, default=480)
    ap.add_argument("--up", default="y", choices=["y", "z"])
    args = ap.parse_args()

    sample = Path(args.sample_dir)
    stl = next(iter(sample.glob("*.stl")), None)
    raw_zip, mesh_zip = classify_zips(sample)
    if not (stl and raw_zip and mesh_zip):
        sys.exit(f"missing assets in {sample}: stl={stl} raw={raw_zip} mesh={mesh_zip}")

    work = REPO / "work" / sample.name.lower()
    from photograham.compare import compare
    from photograham.ingest import ingest

    print(f"ingest {raw_zip.name} ...")
    res = ingest(str(raw_zip), str(work), top=args.top)
    print(f"  kept {res['kept']}, skipped {res['skipped']}")

    mesh_dir = work / "mesh"
    with zipfile.ZipFile(mesh_zip) as zf:
        zf.extractall(mesh_dir)
    obj = next(mesh_dir.rglob("*.obj"))

    out = work / "compare.mp4"
    print(f"compare {stl.name} vs {obj.name} ...")
    compare(str(stl), str(obj), str(out), frames=args.frames, size=args.size, up=args.up)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
