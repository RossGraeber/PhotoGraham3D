import numpy as np
import pytest
import trimesh

from photograham.compare import compare, label_frame, side_by_side
from photograham.video import ffmpeg_available


@pytest.fixture
def two_meshes(tmp_path):
    before = tmp_path / "before.stl"
    after = tmp_path / "after.obj"
    trimesh.creation.box(extents=(1, 1, 2)).export(before)
    trimesh.creation.icosphere(subdivisions=2).export(after)
    return str(before), str(after)


def test_side_by_side_dimensions():
    left = np.zeros((64, 64, 3), dtype=np.uint8)
    right = np.full((64, 64, 3), 200, dtype=np.uint8)
    combined = side_by_side(left, right)
    assert combined.shape[0] == 64
    assert combined.shape[1] >= 128  # two panes + divider
    assert combined[:, :64].max() == 0
    assert combined[:, -64:].min() == 200


def test_label_frame_changes_pixels():
    frame = np.zeros((64, 64, 3), dtype=np.uint8)
    labeled = label_frame(frame, "BEFORE")
    assert not np.array_equal(frame, labeled)
    assert frame.max() == 0  # input not mutated


@pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not on PATH")
def test_compare_writes_video(two_meshes, tmp_path):
    before, after = two_meshes
    out = tmp_path / "cmp.mp4"
    result = compare(before, after, str(out), frames=6, size=96)
    assert result == str(out)
    assert out.stat().st_size > 2000
