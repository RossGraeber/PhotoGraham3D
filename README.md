# PhotoGraham3D

Refine inaccurate photogrammetry meshes (Polycam iPhone captures) toward the real
object, using the capture photographs as the only source of truth.

Research background and pipeline design: [docs/refinement-research.md](docs/refinement-research.md).
Algorithm and library citations: [wiki/Algorithms-and-Citations.md](wiki/Algorithms-and-Citations.md).

## Status

MVP in progress. See [CHANGELOG.md](CHANGELOG.md) for revision history.

## Planned CLI

```
photograham ingest <capture.zip> -o <workdir>   # extract + decode + cull keyframes
photograham compare <before> <after> -o cmp.mp4 # side-by-side untextured turntable video
```

Later stages (poses, reconstruct, refine, texture) follow the design in the
research document.
