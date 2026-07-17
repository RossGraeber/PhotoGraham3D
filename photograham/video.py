"""Assemble frames into an H.264 MP4 by piping raw RGB to the system ffmpeg."""

import shutil
import subprocess

import numpy as np


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


def write_video(frames: list[np.ndarray], path: str, fps: int = 30) -> str:
    if not frames:
        raise ValueError("no frames to encode")
    if not ffmpeg_available():
        raise RuntimeError("ffmpeg not found on PATH — install it to write videos")
    h, w = frames[0].shape[:2]
    # yuv420p requires even dimensions
    pad_h, pad_w = h % 2, w % 2
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel", "error",
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{w + pad_w}x{h + pad_h}",
        "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        str(path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in frames:
            if pad_h or pad_w:
                f = np.pad(f, ((0, pad_h), (0, pad_w), (0, 0)), mode="edge")
            proc.stdin.write(np.ascontiguousarray(f, dtype=np.uint8).tobytes())
    finally:
        proc.stdin.close()
        ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"ffmpeg exited with code {ret}")
    return str(path)
