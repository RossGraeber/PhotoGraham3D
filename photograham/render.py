"""Untextured turntable rendering via dense point-splat z-buffer (pure numpy).

Splat-based rendering after QSplat (Rusinkiewicz & Levoy, SIGGRAPH 2000):
sample the surface densely, project, keep the nearest sample per pixel,
shade with Lambert diffuse from face normals. No OpenGL, deterministic,
runs anywhere — textures are ignored by construction, which is what we
want for geometry comparison videos.

ponytail: software splatting, ~seconds/frame at 720p on large meshes;
swap in an open3d OffscreenRenderer backend when py3.13 wheels exist.
"""

import numpy as np
import trimesh

_SUPER = 2  # supersampling factor (antialiasing + splat hole tolerance)
_SAMPLES_PER_PIXEL = 6  # expected splats per superpixel
_BG = 18  # background gray
_LIGHT = np.array([0.35, -0.7, 0.55])
_ELEV_DEG = 20.0


def load_mesh(path: str) -> trimesh.Trimesh:
    """Load any mesh format trimesh understands; merge scenes; drop visuals."""
    m = trimesh.load(path, force="mesh")
    if isinstance(m, trimesh.Scene):  # pragma: no cover - force="mesh" usually suffices
        m = trimesh.util.concatenate(list(m.geometry.values()))
    return m


def _normalized_points(mesh: trimesh.Trimesh, n_samples: int, up: str, seed: int = 0):
    """Sample surface, center + scale to unit radius, return points and face normals."""
    pts, face_idx = trimesh.sample.sample_surface(mesh, n_samples, seed=seed)
    pts = np.asarray(pts, dtype=np.float32)
    normals = np.asarray(mesh.face_normals[face_idx], dtype=np.float32)
    if up == "y":  # map model Y-up to internal Z-up
        rot = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], dtype=np.float32)
        pts = pts @ rot.T
        normals = normals @ rot.T
    center = (pts.min(axis=0) + pts.max(axis=0)) / 2
    pts -= center
    radius = float(np.linalg.norm(pts, axis=1).max()) or 1.0
    pts /= radius
    return pts, normals


def _rot_z(theta: float) -> np.ndarray:
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], dtype=np.float32)


def _rot_x(theta: float) -> np.ndarray:
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], dtype=np.float32)


def render_turntable_frames(
    mesh_or_path,
    n_frames: int = 120,
    size: int = 720,
    up: str = "z",
    elev_deg: float = _ELEV_DEG,
    progress=None,
) -> list[np.ndarray]:
    """Render one full revolution; returns n_frames uint8 (size, size, 3) images.

    progress(done, total) is called after each frame, when given.
    """
    mesh = mesh_or_path if isinstance(mesh_or_path, trimesh.Trimesh) else load_mesh(mesh_or_path)
    render_res = size * _SUPER
    n_samples = _SAMPLES_PER_PIXEL * render_res * render_res
    pts, normals = _normalized_points(mesh, n_samples, up)

    tilt = _rot_x(-np.radians(elev_deg))
    light = (_LIGHT / np.linalg.norm(_LIGHT)).astype(np.float32)
    half_extent = 1.1  # world units mapped to half the viewport

    frames = []
    for i in range(n_frames):
        theta = 2 * np.pi * i / n_frames
        rot = tilt @ _rot_z(theta)
        p = pts @ rot.T
        n = normals @ rot.T

        # orthographic camera on -Y looking +Y: u=x, v=-z, depth=y (near = small)
        u = ((p[:, 0] + half_extent) / (2 * half_extent) * (render_res - 1)).astype(np.int32)
        v = ((-p[:, 2] + half_extent) / (2 * half_extent) * (render_res - 1)).astype(np.int32)
        inside = (u >= 0) & (u < render_res) & (v >= 0) & (v < render_res)
        u, v, depth = u[inside], v[inside], p[inside, 1]

        shade = 0.25 + 0.75 * np.clip(n[inside] @ light, 0.0, 1.0)
        gray = (shade * 255).astype(np.uint8)

        # z-buffer: paint far-to-near so the nearest splat wins each pixel
        order = np.argsort(-depth)
        buf = np.full(render_res * render_res, _BG, dtype=np.uint8)
        buf[v[order] * render_res + u[order]] = gray[order]

        img = buf.reshape(render_res, render_res)
        # box-downsample supersampled buffer
        img = img.reshape(size, _SUPER, size, _SUPER).mean(axis=(1, 3)).astype(np.uint8)
        frames.append(np.repeat(img[:, :, None], 3, axis=2))
        if progress:
            progress(i + 1, n_frames)
    return frames
