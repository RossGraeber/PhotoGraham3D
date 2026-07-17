# Changelog

Revision letters track repository state. Each merged PR advances one letter.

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
