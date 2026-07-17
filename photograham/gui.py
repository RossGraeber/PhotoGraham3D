"""Tkinter app: pick a Polycam sample folder, run the pipeline with live
progress, then inspect BEFORE/AFTER meshes in linked interactive 3D views —
drag either pane to orbit both, mouse wheel to zoom both. No pre-rendered
movie: views are rendered on demand from a SplatModel sampled once per mesh.

tkinter is stdlib — no GUI framework dependency. Pipeline work runs on a
background thread; Tk widgets are only touched from the main thread via a
queue polled with after() (Tk is not thread-safe).
"""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from PIL import Image, ImageTk

_STAGES = [
    "ingest", "extract",
    "colmap_features", "colmap_match", "colmap_map", "colmap_undistort",
    "mvs_interface", "mvs_densify", "mvs_mesh", "mvs_refine", "align",
]

# indirection so tests can stub the heavy external pipeline
def _refine_impl(workdir, progress=None, **kw):
    from photograham.refine import refine

    return refine(workdir, progress=progress, **kw)


def _align_impl(src, dst, out, **kw):
    from photograham.refine import align_mesh

    return align_mesh(src, dst, out, **kw)
_PANE_SIZE = 420
_VIEW_SAMPLES = 1_500_000  # splats per mesh: dense enough at pane size, fast to rotate
_DRAG_AZIMUTH_RATE = 0.01  # radians per pixel
_DRAG_ELEV_RATE = 0.3  # degrees per pixel


class LinkedOrbitState:
    """Shared orbit camera for both panes — the link IS the shared state."""

    def __init__(self):
        self.azimuth = 0.0
        self.elev_deg = 20.0
        self.zoom = 1.0

    def drag(self, dx: float, dy: float):
        self.azimuth += dx * _DRAG_AZIMUTH_RATE
        self.elev_deg = max(-85.0, min(85.0, self.elev_deg + dy * _DRAG_ELEV_RATE))

    def zoom_by(self, factor: float):
        self.zoom = max(0.2, min(8.0, self.zoom * factor))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PhotoGraham3D")
        self.orbit = LinkedOrbitState()
        self.sample_dir = tk.StringVar()
        self.status = tk.StringVar(value="pick a sample folder")
        self.workdir = ""
        self.opts = {"top": 60, "up": "y"}
        self.view_samples = _VIEW_SAMPLES
        self.view_mode = tk.StringVar(value="solid")
        self.do_refine = tk.BooleanVar(value=self._refine_available())
        self._model_before = None
        self._model_after = None
        self._photo_before = None
        self._photo_after = None
        self._drag_origin = None
        self._render_scheduled = False
        self._queue = queue.Queue()

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Button(top, text="Sample folder…", command=self._pick_folder).pack(side="left")
        ttk.Label(top, textvariable=self.sample_dir).pack(side="left", padx=8)
        self.run_btn = ttk.Button(top, text="Run", command=self._run_async, state="disabled")
        self.run_btn.pack(side="right")
        self.refine_chk = ttk.Checkbutton(
            top, text="Refine (COLMAP+OpenMVS)", variable=self.do_refine
        )
        if not self._refine_available():
            self.refine_chk.config(state="disabled")
        self.refine_chk.pack(side="right", padx=8)

        prog = ttk.Frame(self, padding=(8, 0))
        prog.pack(fill="x")
        self.progressbar = ttk.Progressbar(prog, maximum=1.0)
        self.progressbar.pack(fill="x", side="left", expand=True)
        ttk.Label(prog, textvariable=self.status, width=28).pack(side="right", padx=8)

        panes = ttk.Frame(self, padding=8)
        panes.pack()
        for col, title in enumerate(["BEFORE", "AFTER"]):
            ttk.Label(panes, text=title, anchor="center").grid(row=0, column=col)
        self.pane_before = ttk.Label(panes)
        self.pane_before.grid(row=1, column=0, padx=(0, 4))
        self.pane_after = ttk.Label(panes)
        self.pane_after.grid(row=1, column=1, padx=(4, 0))
        for pane in (self.pane_before, self.pane_after):
            pane.bind("<ButtonPress-1>", self._on_press)
            pane.bind("<B1-Motion>", self._on_drag)
            pane.bind("<MouseWheel>", self._on_wheel)

        controls = ttk.Frame(self)
        controls.pack(pady=(0, 6))
        for text, value in (("Solid", "solid"), ("Point cloud", "points")):
            ttk.Radiobutton(
                controls,
                text=text,
                value=value,
                variable=self.view_mode,
                command=self._schedule_refresh,
            ).pack(side="left", padx=6)
        ttk.Label(
            controls, text="· drag to orbit both views · wheel to zoom", foreground="gray"
        ).pack(side="left", padx=6)

    # ---- pipeline ----

    def _pick_folder(self):
        d = filedialog.askdirectory(title="Polycam sample folder")
        if d:
            self.sample_dir.set(d)
            self.workdir = str(Path("work") / Path(d).name.lower())
            self.run_btn.config(state="normal")

    @staticmethod
    def _refine_available() -> bool:
        try:
            from photograham.refine import find_tools

            find_tools()
            return True
        except FileNotFoundError:
            return False

    def run_pipeline_blocking(self, progress=None):
        """Ingest + extract (+ optional refine), then build interactive models.

        With refine on: keep all frames (blur cull starves reconstruction
        overlap) and the AFTER pane shows the photometrically refined mesh
        registered onto the Polycam mesh — a genuine before/after.
        """
        from photograham.pipeline import run_pipeline

        opts = dict(self.opts)
        if self.do_refine.get():
            opts["top"] = 0
        result = run_pipeline(
            self.sample_dir.get(),
            self.workdir,
            render_video=False,
            progress=progress,
            **opts,
        )
        after = result["obj"]
        if self.do_refine.get():
            mesh = _refine_impl(self.workdir, progress=progress)
            if progress:
                progress("align", 0, 1)
            after = Path(self.workdir) / "refined_aligned.ply"
            _align_impl(mesh, result["stl"], after)
            if progress:
                progress("align", 1, 1)
        self.load_models(result["stl"], after, samples=self.view_samples)
        return result

    def _run_async(self):
        self.run_btn.config(state="disabled")

        def worker():
            try:
                self.run_pipeline_blocking(
                    progress=lambda s, d, t: self._queue.put(("progress", s, d, t))
                )
                self._queue.put(("done", None, None, None))
            except Exception as exc:
                self._queue.put(("error", str(exc), None, None))

        threading.Thread(target=worker, daemon=True).start()
        self.after(100, self._poll_queue)

    def _poll_queue(self):
        done = False
        try:
            while True:
                kind, a, b, c = self._queue.get_nowait()
                if kind == "progress":
                    stage_idx = _STAGES.index(a) if a in _STAGES else 0
                    frac = (stage_idx + (b / c if c else 0)) / len(_STAGES)
                    self.progressbar.config(value=frac)
                    self.status.set(f"{a} {b}/{c}")
                elif kind == "done":
                    self.status.set("done — drag to orbit")
                    done = True
                elif kind == "error":
                    self.status.set(f"error: {a}")
                    done = True
        except queue.Empty:
            pass
        if done:
            self.run_btn.config(state="normal")
        else:
            self.after(100, self._poll_queue)

    # ---- interactive views ----

    def load_models(self, before_path, after_path, samples: int = _VIEW_SAMPLES):
        """Sample both meshes into splat models and render the initial view."""
        from photograham.render import SplatModel

        up = self.opts.get("up", "y")
        self._model_before = SplatModel(str(before_path), up=up, samples=samples)
        self._model_after = SplatModel(str(after_path), up=up, samples=samples)
        self.refresh_views()

    def refresh_views(self):
        if self._model_before is None:
            return
        o = self.orbit
        for model, pane, attr in (
            (self._model_before, self.pane_before, "_photo_before"),
            (self._model_after, self.pane_after, "_photo_after"),
        ):
            img = model.render(
                azimuth=o.azimuth,
                elev_deg=o.elev_deg,
                size=_PANE_SIZE,
                zoom=o.zoom,
                style=self.view_mode.get(),
            )
            photo = ImageTk.PhotoImage(Image.fromarray(img))
            setattr(self, attr, photo)
            pane.config(image=photo)

    def _schedule_refresh(self):
        # coalesce rapid drag/wheel events into one render per idle cycle
        if not self._render_scheduled:
            self._render_scheduled = True
            self.after_idle(self._do_refresh)

    def _do_refresh(self):
        self._render_scheduled = False
        self.refresh_views()

    def _on_press(self, event):
        self._drag_origin = (event.x, event.y)

    def _on_drag(self, event):
        if self._drag_origin is None:
            return
        dx = event.x - self._drag_origin[0]
        dy = event.y - self._drag_origin[1]
        self._drag_origin = (event.x, event.y)
        self.orbit.drag(dx, dy)
        self._schedule_refresh()

    def _on_wheel(self, event):
        self.orbit.zoom_by(1.15 if event.delta > 0 else 1 / 1.15)
        self._schedule_refresh()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
