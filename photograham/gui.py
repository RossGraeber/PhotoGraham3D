"""Tkinter MVP app: pick a Polycam sample folder, run the pipeline with live
progress, then interactively scrub/play the synchronized before/after turntable.

tkinter is stdlib — no GUI framework dependency. Pipeline work runs on a
background thread; Tk widgets are only touched from the main thread via a
queue polled with after() (Tk is not thread-safe).
"""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import numpy as np
from PIL import Image, ImageTk

from photograham.compare import side_by_side

_PLAY_MS = 50  # ~20 fps playback
_STAGES = ["ingest", "extract", "render_before", "render_after", "encode"]


class ViewerState:
    """Frame store + scrub logic, independent of Tk for unit testing."""

    def __init__(self):
        self._before: list[np.ndarray] = []
        self._after: list[np.ndarray] = []
        self.index = 0

    def set_frames(self, before, after):
        if len(before) != len(after):
            raise ValueError("before/after frame counts differ")
        self._before, self._after = list(before), list(after)
        self.index = 0

    @property
    def frame_count(self) -> int:
        return len(self._before)

    def combined(self, index: int):
        if not self._before:
            return None
        i = max(0, min(index, self.frame_count - 1))
        return side_by_side(self._before[i], self._after[i])

    def seek(self, index: int) -> int:
        self.index = max(0, min(int(index), max(self.frame_count - 1, 0)))
        return self.index

    def step(self) -> int:
        self.index = (self.index + 1) % max(self.frame_count, 1)
        return self.index


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PhotoGraham3D")
        self.state_ = None  # avoid clash with tk.Tk.state()
        self.state = ViewerState()
        self.sample_dir = tk.StringVar()
        self.status = tk.StringVar(value="pick a sample folder")
        self.workdir = ""
        self.opts = {"top": 60, "frames": 48, "size": 480, "up": "y"}
        self._photo = None
        self._playing = False
        self._queue = queue.Queue()

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Button(top, text="Sample folder…", command=self._pick_folder).pack(side="left")
        ttk.Label(top, textvariable=self.sample_dir).pack(side="left", padx=8)
        self.run_btn = ttk.Button(top, text="Run", command=self._run_async, state="disabled")
        self.run_btn.pack(side="right")

        prog = ttk.Frame(self, padding=(8, 0))
        prog.pack(fill="x")
        self.progressbar = ttk.Progressbar(prog, maximum=1.0)
        self.progressbar.pack(fill="x", side="left", expand=True)
        ttk.Label(prog, textvariable=self.status, width=28).pack(side="right", padx=8)

        self.image_label = ttk.Label(self)
        self.image_label.pack(padx=8, pady=8)

        bottom = ttk.Frame(self, padding=8)
        bottom.pack(fill="x")
        self.play_btn = ttk.Button(bottom, text="Play", command=self._toggle_play, width=6)
        self.play_btn.pack(side="left")
        self.slider = ttk.Scale(bottom, from_=0, to=0, command=self._on_slider)
        self.slider.pack(fill="x", expand=True, padx=8)

    # ---- pipeline ----

    def _pick_folder(self):
        d = filedialog.askdirectory(title="Polycam sample folder")
        if d:
            self.sample_dir.set(d)
            self.workdir = str(Path("work") / Path(d).name.lower())
            self.run_btn.config(state="normal")

    def run_pipeline_blocking(self, progress=None):
        """Synchronous pipeline run; used by the worker thread and by tests."""
        from photograham.pipeline import run_pipeline

        result = run_pipeline(
            self.sample_dir.get(), self.workdir, progress=progress, **self.opts
        )
        self.state.set_frames(result["before_frames"], result["after_frames"])
        self.show_frame(0)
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
                    self.status.set("done — scrub or play")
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

    # ---- viewer ----

    def show_frame(self, index: int):
        self.slider.config(to=max(self.state.frame_count - 1, 0))
        i = self.state.seek(index)
        img = self.state.combined(i)
        if img is None:
            return
        self._photo = ImageTk.PhotoImage(Image.fromarray(img))
        self.image_label.config(image=self._photo)
        self.slider.set(i)

    def _on_slider(self, value):
        i = int(float(value))
        if i != self.state.index:
            self.show_frame(i)

    def _toggle_play(self):
        self._playing = not self._playing
        self.play_btn.config(text="Pause" if self._playing else "Play")
        if self._playing:
            self._tick()

    def _tick(self):
        if not self._playing or self.state.frame_count == 0:
            return
        self.show_frame(self.state.step())
        self.after(_PLAY_MS, self._tick)


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
