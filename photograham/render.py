"""Untextured mesh rendering via dense point-splat z-buffer (pure numpy).

Splat-based rendering after QSplat (Rusinkiewicz & Levoy, SIGGRAPH 2000):
sample the surface densely once, then project/shade for any view on demand.
No OpenGL, deterministic, runs anywhere — textures are ignored by
construction, which is what we want for geometry comparison.

ponytail: software splatting; swap in an open3d OffscreenRenderer backend
when py3.13 wheels exist.
"""

import numpy as np
import trimesh

_SUPER = 2  # supersampling factor for offline turntable frames
_SAMPLES_PER_PIXEL = 6  # expected splats per superpixel
_BG = 18  # background gray
_LIGHT = np.array([0.35, -0.7, 0.55])
_ELEV_DEG = 20.0
_DEFAULT_SAMPLES = 2_000_000
_POINT_FRACTION = 0.05  # share of splats drawn in point-cloud style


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


class SplatModel:
    """A mesh sampled once into shaded splats, renderable from any orbit view."""

    def __init__(self, mesh_or_path, up: str = "z", samples: int = _DEFAULT_SAMPLES, seed=0):
        mesh = (
            mesh_or_path
            if isinstance(mesh_or_path, trimesh.Trimesh)
            else load_mesh(str(mesh_or_path))
        )
        self.pts, self.normals = _normalized_points(mesh, samples, up, seed)
        self._light = (_LIGHT / np.linalg.norm(_LIGHT)).astype(np.float32)

    def render(
        self,
        azimuth: float = 0.0,
        elev_deg: float = _ELEV_DEG,
        size: int = 720,
        zoom: float = 1.0,
        supersample: int = 1,
        style: str = "solid",
    ) -> np.ndarray:
        """Render one view. azimuth in radians; zoom>1 = closer. uint8 (size,size,3).

        style: "solid" = dense surface; "points" = sparse point-cloud look
        (a deterministic subset of splats), useful for judging raw sampling /
        scan coverage before committing a model to printing or milling.
        """
        if style not in ("solid", "points"):
            raise ValueError(f"unknown style {style!r}: use 'solid' or 'points'")
        pts, normals = self.pts, self.normals
        if style == "points":
            stride = max(1, int(1 / _POINT_FRACTION))
            pts, normals = pts[::stride], normals[::stride]
        res = size * supersample
        rot = _rot_x(-np.radians(elev_deg)) @ _rot_z(azimuth)
        p = pts @ rot.T
        n = normals @ rot.T

        # orthographic camera on -Y looking +Y: u=x, v=-z, depth=y (near = small)
        half_extent = 1.1 / zoom
        u = ((p[:, 0] + half_extent) / (2 * half_extent) * (res - 1)).astype(np.int32)
        v = ((-p[:, 2] + half_extent) / (2 * half_extent) * (res - 1)).astype(np.int32)
        inside = (u >= 0) & (u < res) & (v >= 0) & (v < res)
        u, v, depth = u[inside], v[inside], p[inside, 1]

        shade = 0.25 + 0.75 * np.clip(n[inside] @ self._light, 0.0, 1.0)
        gray = (shade * 255).astype(np.uint8)

        # z-buffer: paint far-to-near so the nearest splat wins each pixel
        order = np.argsort(-depth)
        buf = np.full(res * res, _BG, dtype=np.uint8)
        buf[v[order] * res + u[order]] = gray[order]

        img = buf.reshape(res, res)
        if supersample > 1:
            img = (
                img.reshape(size, supersample, size, supersample)
                .mean(axis=(1, 3))
                .astype(np.uint8)
            )
        return np.repeat(img[:, :, None], 3, axis=2)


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
    samples = _SAMPLES_PER_PIXEL * (size * _SUPER) ** 2
    model = SplatModel(mesh_or_path, up=up, samples=samples)
    frames = []
    for i in range(n_frames):
        frames.append(
            model.render(
                azimuth=2 * np.pi * i / n_frames,
                elev_deg=elev_deg,
                size=size,
                supersample=_SUPER,
            )
        )
        if progress:
            progress(i + 1, n_frames)
    return frames
