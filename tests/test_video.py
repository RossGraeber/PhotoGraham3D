import numpy as np
import pytest

from photograham.video import ffmpeg_available, write_video

pytestmark = pytest.mark.skipif(not ffmpeg_available(), reason="ffmpeg not on PATH")


def test_write_video_produces_mp4(tmp_path):
    rng = np.random.default_rng(1)
    frames = [(rng.random((64, 64, 3)) * 255).astype(np.uint8) for _ in range(8)]
    out = tmp_path / "clip.mp4"
    write_video(frames, str(out), fps=8)
    assert out.exists()
    assert out.stat().st_size > 1000


def test_write_video_pads_odd_dimensions(tmp_path):
    frames = [np.zeros((63, 65, 3), dtype=np.uint8) for _ in range(4)]
    out = tmp_path / "odd.mp4"
    write_video(frames, str(out), fps=4)
    assert out.exists()


def test_write_video_rejects_empty():
    with pytest.raises(ValueError):
        write_video([], "nope.mp4")
