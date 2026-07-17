---
name: photograham
description: Operate the photograham CLI in this repo — ingest Polycam iPhone capture zips (HEIF keyframes), cull blurry frames, and render before/after untextured turntable comparison MP4s of meshes (STL/OBJ/PLY/GLB). Use whenever the user mentions Polycam samples, capture zips, keyframe extraction, blur culling, mesh comparison videos, turntables, or asks to process anything in Samples/. Also use for one-shot sample processing via the bundled run_sample.py.
---

# photograham CLI

Venv binary: `.venv/Scripts/photograham` (repo root). System `ffmpeg` required for video.

## Commands

```
.venv/Scripts/photograham ingest <raw.zip> -o <workdir> [--top N]
.venv/Scripts/photograham compare <before> <after> -o out.mp4 [--frames N] [--size PX] [--up y|z]
```

- `ingest`: extracts `keyframes/images/*` → JPEG in `<workdir>/images/`, skips 0-byte HEIC (real Polycam defect), writes `<workdir>/manifest.json` with per-frame `blur_score` (higher=sharper). `--top N` keeps N sharpest.
- `compare`: synchronized side-by-side turntable, geometry-only (textures ignored by design). One revolution.

## One-shot sample processing

```
.venv/Scripts/python .claude/skills/photograham/scripts/run_sample.py Samples/<Name> [--top 60] [--frames 48] [--size 480]
```

Auto-detects raw zip (contains `keyframes/`) and mesh zip (contains `.obj`), ingests, extracts, compares STL vs OBJ → `work/<name>/compare.mp4`.

## Refinement

```
.venv/Scripts/photograham refine <workdir> [--align-to <polycam.stl>]
```

COLMAP → OpenMVS → photometric refine → ICP align. Needs `tools/bin/colmap.exe` +
`tools/openmvs/` (non-CUDA build — CUDA 2.4.0 binaries fail on this RTX 3060).
**Do NOT blur-cull before refine** (`--top 0`): culling starves image overlap
(observed 78/101 vs 18/60 registered). Logs: `<workdir>/refine.log`. Output:
`<workdir>/refined_aligned.ply`. NYPL timing on this box: ~8 min total.

## Facts that save time

- Polycam meshes are **Y-up** → pass `--up y` to compare, else object lies sideways.
- Sample layout: `Samples/<X>/<name> (1).zip` = raw capture (images+gravity only, NO poses); `<name>.zip` = OBJ+textures; `<name>.ply` = 1.3M-pt cloud (metric, no normals); `<name>.stl` = untextured mesh; `.mp4` = ignore.
- Perf: renderer is CPU numpy splatting. 480px/48 frames ≈ 1–2 min per mesh pair; 720px/120 frames is slow. Use small values for previews/tests.
- Frame check without watching video: `ffmpeg -y -loglevel error -i cmp.mp4 -vf "select=eq(n\,12)" -vframes 1 f.png` then Read f.png.
- Tests: `.venv/Scripts/python -m pytest -q`. Lint: `.venv/Scripts/ruff check .`.
- Module map: `photograham/ingest.py` (blur=variance of Laplacian), `render.py` (`SplatModel` point-splat z-buffer: sample once, `.render(azimuth, elev_deg, size, zoom)` any view; `_LIGHT`/`_ELEV_DEG` constants), `video.py` (ffmpeg pipe), `compare.py` (labels+hstack), `pipeline.py` (`run_pipeline`, `render_video=False` skips movie), `gui.py` (linked interactive orbit views), `cli.py`.
- GUI: `photograham gui` — drag either pane orbits both meshes in sync, wheel zooms; Solid/Point-cloud radio toggle (`SplatModel.render(style=...)`).
- Output dirs `work/`, `out/` and `Samples/` are gitignored — never commit them.
