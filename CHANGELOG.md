# Changelog

Revision letters track repository state. Each merged PR advances one letter.

## Rev N — 2026-07-17 — Matcher limit + registration quality gate (PR #13)
- Exhaustive-matching limit raised 150 → 250: Marvel2 (152 frames) fell just
  over the old limit into sequential matching and collapsed to 2/152
  registered images.
- Registration quality gate: refine now fails loudly when fewer than 30% of
  images register, instead of silently producing a garbage mesh from a
  2-image reconstruction.
- Marvel2 validated after fix: 65/152 registered, refined mesh with strong
  relief detail in ~5 min. 2 new tests (uint64 model reader, weak-recon
  rejection). Suite 60 tests.

## Rev M — 2026-07-17 — GUI refine integration (PR #12)
- "Refine (COLMAP+OpenMVS)" checkbox in the GUI (on by default when binaries
  are present, disabled otherwise). With it on, the AFTER pane shows the
  photometrically refined mesh registered onto the Polycam mesh — a genuine
  before/after instead of STL-vs-OBJ. Blur cull is bypassed for refinement
  runs (culling starves reconstruction overlap). Progress bar spans all
  eleven stages. Suite 58 tests.

## Rev L — 2026-07-17 — Photogrammetric refinement stage (PR #11)
- `photograham refine <workdir>`: COLMAP SfM (features → sequential match →
  map → undistort) then OpenMVS densify → mesh → photometric RefineMesh.
  Photographs are the ground truth; the Polycam mesh is no longer the ceiling.
- `--align-to` registers the refined mesh onto the Polycam mesh (trimesh ICP
  with scale) for same-frame comparison and export.
- Tool discovery: `tools/` dir, `PHOTOGRAHAM_COLMAP`/`PHOTOGRAHAM_OPENMVS`,
  PATH. Stage logs in `<workdir>/refine.log`. Rich progress per stage.
- Field fixes from real-capture validation (NYPL, 101 frames → 78 registered,
  1.05M dense points, refined mesh recovers carving detail Polycam smoothed):
  - ingest writes ordinal `f00000.jpg` names — COLMAP orders images
    lexicographically and Polycam's variable-length timestamps scrambled the
    sequence (2/60 images registered before the fix);
  - exhaustive matching for ≤150 images (Polycam keyframe order is not
    spatial adjacency); sequential matching above;
  - largest-submodel selection instead of hardcoded `sparse/0`;
  - absolute paths for OpenMVS (relative inputs get doubled against `-w`);
  - non-CUDA OpenMVS build (CUDA 2.4.0 binaries fail on RTX 3060 with
    "named symbol not found" and ignore `--cuda-device -1`).
- 10 unit tests (tool discovery, SfM/dense plans, matcher choice, submodel
  selection, stage sequencing/failure, ICP recovery of a known similarity
  transform). Wiki citations added (Schönberger 2016; Shen 2013; Jancosek
  2011; Vu 2012; Besl & McKay 1992).

## Rev K — 2026-07-17 — Solid / point-cloud view toggle (PR #10)
- GUI radio toggle switches both linked panes between dense solid surface and
  sparse point-cloud rendering (deterministic 5% splat subset) — point view
  exposes scan coverage gaps and noise before committing a model to 3D
  printing or CNC milling.
- `SplatModel.render(style="solid"|"points")`; invalid styles rejected.
- 4 new tests. Suite 47 tests.

## Rev J — 2026-07-17 — Linked interactive 3D views in GUI (PR #9)
- GUI panes are now live 3D views: drag either pane to orbit BOTH meshes in
  sync, mouse wheel zooms both. Rendered on demand from `SplatModel` —
  meshes sampled once (~5 s), each view re-renders in ~0.17 s/pane.
- Movie stopgap removed from the GUI; `run_pipeline(render_video=False)`
  skips render+encode. CLI `compare`/`run` still produce turntable MP4s.
- `render.py` refactored around reusable `SplatModel` (turntable is now a
  thin wrapper — CLI behavior unchanged).
- 13 new/updated tests (SplatModel views/zoom/determinism, orbit clamps,
  no-video pipeline, linked-drag GUI, GUI E2E). Suite 43 tests.

## Rev I — 2026-07-17 — Windows GUI app (PR #8)
- `photograham gui`: tkinter (stdlib) desktop app — pick Polycam sample
  folder, run the pipeline on a background thread with a live progress bar,
  then interactively compare results: synchronized side-by-side viewer with
  scrub slider and play/pause.
- `ViewerState` (pure logic) unit-tested; widget + full-pipeline GUI E2E
  tests (skipped automatically on display-less machines). Suite 36 tests.

## Rev H — 2026-07-17 — Pipeline module + TUI progress (PR #7)
- `photograham.pipeline`: shared asset detection + one-shot pipeline with
  per-stage progress callbacks (ingest/extract/render/encode).
- `photograham run <sample-dir>`: full pipeline with live Rich progress bars.
- Progress plumbing in `ingest` and `render_turntable_frames` (optional
  callbacks, behavior unchanged when omitted).
- Skill helper now a thin wrapper over the pipeline (dedupe).
- 7 new tests (pipeline detection/progress, per-module progress units,
  `run` E2E). Suite 30 tests.

## Rev G — 2026-07-17 — Console encoding fix (PR #6)
- `run_sample.py`: force UTF-8 stdout — Windows cp1252 consoles crashed on
  Polycam filenames containing `’`/`•` (hit on Samples/Marvel1).
- Ignore `output/` work-product directory.

## Rev F — 2026-07-17 — Claude Code skill (PR #5)
- `.claude/skills/photograham/`: project skill exposing the CLI to Claude —
  command reference, sample-data facts (Y-up meshes, zip layout, perf knobs),
  and `scripts/run_sample.py` one-shot ingest+compare per sample directory.
- Verified end-to-end on `Samples/Marvel2`.

## Rev E — 2026-07-17 — Compare command + end-to-end tests (PR #4)
- `photograham compare <before> <after> -o cmp.mp4`: synchronized side-by-side
  untextured turntable video, BEFORE/AFTER labels, divider.
- End-to-end tests driving the real CLI: ingest over a synthetic capture zip,
  compare over two generated meshes producing a playable MP4.
- MVP complete: suite 23 tests, ruff clean.

## Rev D — 2026-07-17 — Turntable renderer + video writer (PR #3)
- `photograham.render`: untextured turntable frames via dense point-splat
  z-buffer (pure numpy, no OpenGL); orthographic camera, Lambert shading,
  Y-up/Z-up support, 2× supersampling.
- `photograham.video`: raw-RGB pipe to system ffmpeg → H.264 MP4.
- 8 new unit tests (renderer geometry/rotation/axis; video encode/padding).

## Rev C — 2026-07-17 — Ingest stage (PR #2)
- `photograham ingest`: extracts `keyframes/images/*` from Polycam raw zips,
  decodes HEIF/HEIC to JPEG, skips zero-byte/corrupt frames, scores sharpness
  (variance of Laplacian), optional `--top N` blur cull, writes `manifest.json`.
- 5 new unit tests against a synthetic capture zip fixture.

## Rev B — 2026-07-17 — CLI scaffold (PR #1)
- `photograham` package: argparse CLI with `ingest` and `compare` subcommands.
- Packaging (`pyproject.toml`), console script, pytest suite, ruff lint config.

## Rev A — 2026-07-17 — Baseline
- Repository baseline: research document (`docs/refinement-research.md`), machine
  spec (`pc_specs.md`), internal wiki, changelog, ignore rules for capture data.
- No code yet.
