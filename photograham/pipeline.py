"""One-shot sample pipeline: detect Polycam assets, ingest, render comparison.

Shared by the CLI `run` command, the Claude Code skill helper, and the GUI.
The optional progress callback receives (stage, done, total) where stage is
one of: ingest, extract, render_before, render_after, encode.
"""

import zipfile
from pathlib import Path

from photograham.compare import label_frame, side_by_side
from photograham.ingest import ingest
from photograham.render import load_mesh, render_turntable_frames
from photograham.video import write_video


def detect_assets(sample_dir) -> dict:
    """Find raw capture zip (has keyframes/), mesh zip (has .obj), and stl."""
    sample_dir = Path(sample_dir)
    raw_zip = mesh_zip = None
    for z in sorted(sample_dir.glob("*.zip")):
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
        if any(n.startswith("keyframes/") for n in names):
            raw_zip = z
        elif any(n.lower().endswith(".obj") for n in names):
            mesh_zip = z
    stl = next(iter(sample_dir.glob("*.stl")), None)
    found = {"raw zip": raw_zip, "mesh zip": mesh_zip, "stl": stl}
    missing = [k for k, v in found.items() if not v]
    if missing:
        raise FileNotFoundError(f"{sample_dir}: missing {', '.join(missing)}")
    return {"raw_zip": raw_zip, "mesh_zip": mesh_zip, "stl": stl}


def run_pipeline(
    sample_dir,
    workdir,
    top: int = 60,
    frames: int = 48,
    size: int = 480,
    up: str = "y",
    fps: int = 30,
    render_video: bool = True,
    progress=None,
) -> dict:
    """Ingest + extract (+ optionally render before/after + encode a video).

    With render_video=False, stops after mesh extraction — callers that view
    meshes interactively (the GUI) don't need the turntable movie.
    Returns paths and counts; video/frames are None/absent when skipped.
    """

    def report(stage, done, total):
        if progress:
            progress(stage, done, total)

    assets = detect_assets(sample_dir)
    workdir = Path(workdir)

    result = ingest(
        str(assets["raw_zip"]),
        str(workdir),
        top=top,
        progress=lambda d, t: report("ingest", d, t),
    )

    mesh_dir = workdir / "mesh"
    report("extract", 0, 1)
    with zipfile.ZipFile(assets["mesh_zip"]) as zf:
        zf.extractall(mesh_dir)
    obj = next(mesh_dir.rglob("*.obj"))
    report("extract", 1, 1)

    if not render_video:
        return {
            "video": None,
            "kept": result["kept"],
            "skipped": result["skipped"],
            "stl": assets["stl"],
            "obj": obj,
        }

    before = render_turntable_frames(
        load_mesh(str(assets["stl"])),
        n_frames=frames,
        size=size,
        up=up,
        progress=lambda d, t: report("render_before", d, t),
    )
    after = render_turntable_frames(
        load_mesh(str(obj)),
        n_frames=frames,
        size=size,
        up=up,
        progress=lambda d, t: report("render_after", d, t),
    )

    combined = [
        side_by_side(label_frame(b, "BEFORE"), label_frame(a, "AFTER"))
        for b, a in zip(before, after, strict=True)
    ]
    report("encode", 0, 1)
    video = workdir / "compare.mp4"
    write_video(combined, str(video), fps=fps)
    report("encode", 1, 1)

    return {
        "video": video,
        "kept": result["kept"],
        "skipped": result["skipped"],
        "before_frames": before,
        "after_frames": after,
        "stl": assets["stl"],
        "obj": obj,
    }
