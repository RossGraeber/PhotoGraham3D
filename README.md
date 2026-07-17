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

### Desktop app

```
photograham gui
```

Pick a Polycam sample folder, hit Run, watch progress, then inspect the
result in linked interactive 3D views: drag either pane to orbit both meshes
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
