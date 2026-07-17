"""GUI tests: LinkedOrbitState covered in test_orbit.py; App tests need a display."""

import pytest
import trimesh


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
    def _app_with_models(self, tmp_path):
        from photograham.gui import App

        stl = tmp_path / "b.stl"
        obj = tmp_path / "a.obj"
        trimesh.creation.box(extents=(1, 1, 2)).export(stl)
        trimesh.creation.icosphere(subdivisions=2).export(obj)
        app = App()
        app.load_models(str(stl), str(obj), samples=50_000)
        return app

    def test_load_models_renders_both_panes(self, tmp_path):
        app = self._app_with_models(tmp_path)
        try:
            assert app._photo_before is not None
            assert app._photo_after is not None
        finally:
            app.destroy()

    def test_view_mode_toggle_rerenders(self, tmp_path):
        app = self._app_with_models(tmp_path)
        try:
            solid_id = str(app._photo_before)
            app.view_mode.set("points")
            app.refresh_views()
            assert str(app._photo_before) != solid_id
            app.view_mode.set("solid")
            app.refresh_views()
            assert app._photo_before is not None
        finally:
            app.destroy()

    def test_drag_rerenders_linked_views(self, tmp_path):
        app = self._app_with_models(tmp_path)
        try:
            before_id = str(app._photo_before)
            app.orbit.drag(dx=60, dy=10)
            app.refresh_views()
            assert str(app._photo_before) != before_id  # both re-rendered
            assert app._photo_after is not None
        finally:
            app.destroy()

    def test_run_with_refine_uses_refined_mesh(self, sample_dir, tmp_path, monkeypatch):
        """Refine enabled: AFTER pane loads the ICP-aligned refined mesh, and
        ingest keeps all frames (blur cull starves reconstruction overlap)."""
        import shutil

        from photograham import gui as gui_mod
        from photograham.gui import App

        seen = {}

        def fake_refine(workdir, progress=None, **kw):
            out = tmp_path / "refined.ply"
            import trimesh

            trimesh.creation.icosphere(subdivisions=1).export(out)
            if progress:
                progress("mvs_refine", 1, 1)
            return out

        def fake_align(src, dst, out, **kw):
            seen["align"] = (str(src), str(dst))
            shutil.copy(src, out)
            return None

        monkeypatch.setattr(gui_mod, "_refine_impl", fake_refine)
        monkeypatch.setattr(gui_mod, "_align_impl", fake_align)

        app = App()
        try:
            app.sample_dir.set(str(sample_dir))
            app.workdir = str(tmp_path / "work")
            app.opts.update({"up": "z"})
            app.view_samples = 50_000
            app.do_refine.set(True)
            app.run_pipeline_blocking()
            assert "align" in seen  # refined mesh aligned onto the polycam stl
            assert seen["align"][1].endswith(".stl")
            assert app._photo_after is not None
        finally:
            app.destroy()

    def test_e2e_run_populates_interactive_views(self, sample_dir, tmp_path):
        from photograham.gui import App

        app = App()
        try:
            app.sample_dir.set(str(sample_dir))
            app.workdir = str(tmp_path / "work")
            app.opts.update({"top": 3, "up": "z"})
            app.view_samples = 50_000
            app.do_refine.set(False)  # plain compare path
            app.run_pipeline_blocking()
            assert app._photo_before is not None
            assert app._photo_after is not None
            # movie stopgap removed: pipeline in GUI mode writes no video
            assert not (tmp_path / "work" / "compare.mp4").exists()
        finally:
            app.destroy()
