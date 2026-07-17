"""End-to-end: drive the real CLI entry point over a synthetic capture."""

import json

import pytest
import trimesh

from photograham.cli import main
from photograham.video import ffmpeg_available
from tests.test_ingest import _make_capture_zip


def test_e2e_ingest(tmp_path, capsys):
    zip_path = _make_capture_zip(tmp_path / "cap.zip")
    work = tmp_path / "work"
    rc = main(["ingest", str(zip_path), "-o", str(work), "--top", "3"])
    assert rc == 0
    assert "kept 3" in capsys.readouterr().out
    manifest = json.loads((work / "manifest.json").read_text())
    assert len(manifest["frames"]) == 3
    assert len(list((work / "images").glob("*.jpg"))) == 3


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not on PATH")
def test_e2e_run_pipeline_with_tui(sample_dir, tmp_path):
    work = tmp_path / "work"
    rc = main(
        [
            "run", str(sample_dir),
            "-o", str(work),
            "--top", "3",
            "--frames", "4",
            "--size", "64",
            "--up", "z",
        ]
    )
    assert rc == 0
    assert (work / "compare.mp4").stat().st_size > 1000
    assert (work / "manifest.json").exists()


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not on PATH")
def test_e2e_compare(tmp_path, capsys):
    before = tmp_path / "polycam.stl"
    after = tmp_path / "refined.ply"
    trimesh.creation.box(extents=(1, 2, 1)).export(before)
    trimesh.creation.icosphere(subdivisions=2).export(after)
    out = tmp_path / "turntable.mp4"
    rc = main(
        ["compare", str(before), str(after), "-o", str(out), "--frames", "6", "--size", "96"]
    )
    assert rc == 0
    assert out.exists() and out.stat().st_size > 2000
