"""Side-by-side untextured turntable comparison video of two meshes."""

import numpy as np
from PIL import Image, ImageDraw

from photograham.render import render_turntable_frames
from photograham.video import write_video

_DIVIDER_W = 4
_DIVIDER_GRAY = 90


def label_frame(frame: np.ndarray, text: str) -> np.ndarray:
    """Return a copy of frame with a label in the top-left corner."""
    img = Image.fromarray(frame.copy())
    draw = ImageDraw.Draw(img)
    pad = max(4, frame.shape[0] // 60)
    draw.text((pad, pad), text, fill=(255, 255, 255))
    return np.asarray(img)


def side_by_side(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    divider = np.full((left.shape[0], _DIVIDER_W, 3), _DIVIDER_GRAY, dtype=np.uint8)
    return np.concatenate([left, divider, right], axis=1)


def compare(
    before_path: str,
    after_path: str,
    output: str,
    frames: int = 120,
    size: int = 720,
    up: str = "z",
    fps: int = 30,
) -> str:
    """Render both meshes over one synchronized revolution and write one MP4."""
    before_frames = render_turntable_frames(before_path, n_frames=frames, size=size, up=up)
    after_frames = render_turntable_frames(after_path, n_frames=frames, size=size, up=up)
    combined = [
        side_by_side(label_frame(b, "BEFORE"), label_frame(a, "AFTER"))
        for b, a in zip(before_frames, after_frames, strict=True)
    ]
    return write_video(combined, output, fps=fps)
