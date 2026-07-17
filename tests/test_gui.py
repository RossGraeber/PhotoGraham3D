"""GUI tests: ViewerState is pure logic; App tests need a display (skip if none)."""

import numpy as np
import pytest

from photograham.gui import ViewerState


def _frames(n, size=32, value=100):
    return [np.full((size, size, 3), value + i, dtype=np.uint8) for i in range(n)]


class TestViewerState:
    def test_empty_state(self):
        s = ViewerState()
        assert s.frame_count == 0
        assert s.combined(0) is None

    def test_combined_is_side_by_side(self):
        s = ViewerState()
        s.set_frames(_frames(4), _frames(4, value=200))
        img = s.combined(0)
        assert img.shape[0] == 32
        assert img.shape[1] > 64  # both panes + divider

    def test_seek_clamps_and_wraps_step(self):
        s = ViewerState()
        s.set_frames(_frames(4), _frames(4))
        assert s.seek(99) == 3  # clamp high
        assert s.seek(-5) == 0  # clamp low
        s.seek(3)
        assert s.step() == 0  # wraps around

    def test_mismatched_lengths_rejected(self):
        s = ViewerState()
        with pytest.raises(ValueError):
            s.set_frames(_frames(3), _frames(4))


def _tk_available():
    try:
        import tkinter

        root = tkinter.Tk()
        root.destroy()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _tk_available(), reason="no display / Tk unavailable")
class TestApp:
    def test_app_builds_and_loads_frames(self):
        from photograham.gui import App

        app = App()
        try:
            app.state.set_frames(_frames(6), _frames(6))
            app.show_frame(2)
            assert app.slider.get() == 2
            assert app._photo is not None  # image rendered to the label
        finally:
            app.destroy()

    def test_e2e_run_populates_viewer(self, sample_dir, tmp_path):
        from photograham.gui import App
        from photograham.video import ffmpeg_available

        if not ffmpeg_available():
            pytest.skip("ffmpeg not on PATH")
        app = App()
        try:
            app.sample_dir.set(str(sample_dir))
            app.workdir = str(tmp_path / "work")
            app.opts.update({"top": 3, "frames": 4, "size": 64, "up": "z"})
            app.run_pipeline_blocking()  # synchronous path used by tests
            assert app.state.frame_count == 4
            assert (tmp_path / "work" / "compare.mp4").exists()
            app.show_frame(1)
            assert app._photo is not None
        finally:
            app.destroy()
