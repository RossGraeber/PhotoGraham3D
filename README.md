# PhotoGraham3D

Refine inaccurate photogrammetry meshes (Polycam iPhone captures) toward the real
object, using the capture photographs as the only source of truth.

Research background and pipeline design: [docs/refinement-research.md](docs/refinement-research.md).
Algorithm and library citations: [wiki/Algorithms-and-Citations.md](wiki/Algorithms-and-Citations.md).

## Status

MVP in progress. See [CHANGELOG.md](CHANGELOG.md) for revision history.

## Install

```
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
```

Requires Python ≥3.11 and a system `ffmpeg` on PATH (video assembly).

## Usage

```
photograham --version
photograham run <Samples/X> [-o workdir] [--top N] [--frames N] [--size PX]  # full pipeline, live progress
photograham ingest <capture.zip> -o <workdir> [--top N]   # extract + decode + cull keyframes
photograham compare <before> <after> -o cmp.mp4           # side-by-side untextured turntable video
```

`run` auto-detects the raw capture zip, mesh zip, and STL inside a sample
directory and shows per-stage progress bars (ingest → extract → render ×2 →
encode).

### Refinement (COLMAP + OpenMVS)

```
photograham refine <workdir> [--max-image-size 1600] [--align-to <polycam.stl>]
```

Runs the M1 pipeline from the research doc on an ingested capture: COLMAP
feature extraction → sequential matching → incremental SfM → undistortion,
then OpenMVS densify → mesh → **photometric refine** (Vu et al. 2012) — the
photographs, not the Polycam mesh, define the final geometry. `--align-to`
registers the result back onto the original Polycam mesh (ICP with scale) so
before/after live in one frame. Output: `<workdir>/mvs/model_dense_mesh_refine.ply`
(+ `<workdir>/refined_aligned.ply`), full logs in `<workdir>/refine.log`.

Binaries are auto-discovered from `tools/bin/colmap.exe` and `tools/openmvs/`
(or `PHOTOGRAHAM_COLMAP` / `PHOTOGRAHAM_OPENMVS` env vars, or PATH). Grab
Windows builds: [COLMAP releases](https://github.com/colmap/colmap/releases)
(`colmap-x64-windows-cuda.zip` → extract into `tools/`) and
[OpenMVS releases](https://github.com/cdcseacave/openMVS/releases)
(`OpenMVS_Windows_x64_CUDA.7z` → extract into `tools/openmvs/`).

### Desktop app

```
photograham gui
```

Pick a Polycam sample folder, tick **Refine** (on by default when the COLMAP /
OpenMVS binaries are installed) and hit Run: the app ingests, reconstructs,
photometrically refines, and registers the result onto the Polycam mesh, then
shows a genuine before/after. Inspect it in linked interactive 3D views: drag either pane to orbit both meshes
in sync, mouse wheel to zoom. Views render on demand (no pre-baked movie), so
you can hold any angle while comparing. A Solid / Point cloud toggle switches
both panes between the closed surface and a sparse point rendering — the
point view makes scan coverage gaps and noise obvious before you commit a
model to 3D printing or CNC milling. Built on stdlib tkinter — no extra
GUI dependencies. Turntable MP4s remain available via `run`/`compare`.

Comparison videos render geometry only (no textures) so surface differences are
visible. Run tests with `pytest`, lint with `ruff check .`.

### Example — Polycam sample

```
photograham ingest "Samples/NYPL/2_9_2026 (1).zip" -o work/nypl --top 200
photograham compare Samples/NYPL/2_9_2026.stl work/nypl/refined.ply -o work/nypl/cmp.mp4
```

`ingest` skips the zero-byte HEIC frames present in some Polycam exports and
records per-frame sharpness in `manifest.json`. `compare` accepts any mesh
format trimesh reads (STL/OBJ/PLY/GLB); `--up y` if the model is Y-up,
`--frames`/`--size` trade quality for speed.

## Claude Code skill

The repo ships a project skill at [.claude/skills/photograham/](.claude/skills/photograham/SKILL.md)
so Claude can drive the CLI directly, including one-shot sample processing:

```
.venv/Scripts/python .claude/skills/photograham/scripts/run_sample.py Samples/NYPL
```

## Roadmap

Remaining pipeline stages (poses → align → reconstruct → refine → texture) are
specified in [docs/refinement-research.md](docs/refinement-research.md) §5;
each will arrive as its own PR with tests, changelog revision, and wiki
citations.

Later stages (poses, reconstruct, refine, texture) follow the design in the
research document.
