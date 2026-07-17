# Data Formats — Polycam exports (observed in Samples/)

Per capture, four assets:

| File | Content |
|---|---|
| `<name> (1).zip` | Raw capture: `keyframes/images/*.heif` (1.4–1.7 MB each, 100–363 frames) + `keyframes/gravity/*.json` (per-frame gravity vector). **No poses, no depth** in photo-mode exports. Some zips contain 0-byte `*.HEIC` entries — must be skipped on ingest. |
| `<name>.zip` | Textured mesh: `.obj` + `.mtl` + `textures/*.jpg` |
| `<name>.ply` | Point cloud: binary little-endian, `double x/y/z`, `uchar r/g/b`, ~1.3 M points, **no normals**. Metric scale (LiDAR). |
| `<name>.stl` | Fused mesh, no texture/color |
| `<name>.mp4` | Polycam turntable preview (ignored) |

LiDAR-mode captures exported with Polycam **Developer Mode** additionally contain
`keyframes/cameras/*.json` (intrinsics + row-major 3×4 ARKit pose, gravity-aligned,
+Y up) and `keyframes/depth/`, `keyframes/confidence/`. Spec:
[PolyCam/polyform](https://github.com/PolyCam/polyform),
[Polycam raw data docs](https://learn.poly.cam/hc/en-us/articles/38276871185044-How-to-Extract-Raw-Data-and-What-Is-Included).

Frame filenames are nanosecond-ish timestamps (`301202283584.heif`) — sortable
numerically for sequential ordering (matters for COLMAP sequential matching).
