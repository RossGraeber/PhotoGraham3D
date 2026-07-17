"""Unit tests for the progress-callback plumbing in ingest and render."""

import trimesh

from photograham.ingest import ingest
from photograham.render import render_turntable_frames
from tests.test_ingest import _make_capture_zip


def test_ingest_progress_counts_all_entries(tmp_path):
    zip_path = _make_capture_zip(tmp_path / "cap.zip")  # 5 valid + 1 zero-byte
    calls = []
    ingest(str(zip_path), str(tmp_path / "w"), progress=lambda d, t: calls.append((d, t)))
    assert len(calls) == 6  # every archive entry reported, including the skipped one
    assert calls[0] == (1, 6)
    assert calls[-1] == (6, 6)


def test_render_progress_per_frame(tmp_path):
    mesh = trimesh.creation.box()
    calls = []
    render_turntable_frames(
        mesh, n_frames=3, size=48, progress=lambda d, t: calls.append((d, t))
    )
    assert calls == [(1, 3), (2, 3), (3, 3)]


def test_progress_optional_no_callback(tmp_path):
    # omitted callback must not change behavior
    zip_path = _make_capture_zip(tmp_path / "cap.zip")
    result = ingest(str(zip_path), str(tmp_path / "w"))
    assert result["kept"] == 5
