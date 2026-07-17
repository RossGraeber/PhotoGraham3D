import pytest

from photograham.pipeline import detect_assets, run_pipeline
from photograham.video import ffmpeg_available


def test_detect_assets(sample_dir):
    assets = detect_assets(sample_dir)
    assert assets["raw_zip"].name == "thing (1).zip"
    assert assets["mesh_zip"].name == "thing.zip"
    assert assets["stl"].name == "thing.stl"


def test_detect_assets_missing_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        detect_assets(tmp_path)


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not on PATH")
def test_run_pipeline_reports_progress(sample_dir, tmp_path):
    events = []

    def on_progress(stage, done, total):
        events.append((stage, done, total))

    out = run_pipeline(
        sample_dir,
        tmp_path / "work",
        top=3,
        frames=4,
        size=64,
        progress=on_progress,
    )
    assert out["video"].exists()
    assert out["kept"] == 3
    stages = {e[0] for e in events}
    assert {"ingest", "render_before", "render_after", "encode"} <= stages
    # per-frame render progress: 4 frames reported for each mesh
    assert sum(1 for e in events if e[0] == "render_before") == 4
    ingest_events = [e for e in events if e[0] == "ingest"]
    assert ingest_events[-1][1] == ingest_events[-1][2]  # finishes complete


def test_run_pipeline_no_video(sample_dir, tmp_path):
    events = []
    out = run_pipeline(
        sample_dir,
        tmp_path / "work",
        top=3,
        render_video=False,
        progress=lambda s, d, t: events.append(s),
    )
    assert out["video"] is None
    assert out["stl"].exists() and out["obj"].exists()
    stages = set(events)
    assert "ingest" in stages and "extract" in stages
    assert not {"render_before", "render_after", "encode"} & stages
