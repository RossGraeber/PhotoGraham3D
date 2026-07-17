# Algorithms and Citations

Every non-trivial algorithm or library in this codebase, with its source.
Update this page in the same PR that introduces the dependency.

## Implemented in this repo

| Where | Algorithm | Source |
|---|---|---|
| `photograham/ingest.py` | Blur detection via variance of the Laplacian | Pech-Pacheco et al., *Diatom autofocusing in brightfield microscopy: a comparative study*, ICPR 2000. Popularized for photogrammetry frame culling. |
| `photograham/render.py` | Dense surface point-splat rendering with z-buffer | Splat-based rendering after Rusinkiewicz & Levoy, *QSplat: A Multiresolution Point Rendering System for Large Meshes*, SIGGRAPH 2000. Implemented as vectorized numpy z-buffer scatter. |
| `photograham/render.py` | Lambertian (diffuse) shading from face normals | Lambert, *Photometria*, 1760; standard graphics formulation. |
| `photograham/render.py` | Uniform surface sampling of triangle meshes | Area-weighted triangle selection + uniform barycentric sampling (Osada et al., *Shape Distributions*, TOG 2002). Provided by `trimesh.sample.sample_surface`. |

## Libraries

| Library | Role | License | Link |
|---|---|---|---|
| trimesh | Mesh IO (STL/OBJ/PLY/GLB), surface sampling | MIT | https://github.com/mikedh/trimesh |
| numpy | All array math, software rasterization | BSD | https://numpy.org |
| Pillow + pillow-heif | Image IO; HEIF/HEIC decode (libheif bindings) | MIT-CMU / BSD (libheif LGPL) | https://github.com/bigcat88/pillow_heif |
| FFmpeg (system binary) | Frame sequence → H.264 MP4 | GPL/LGPL build-dependent | https://ffmpeg.org |
| rich | Terminal progress bars (TUI) | MIT | https://github.com/Textualize/rich |
| tkinter (stdlib) | Desktop GUI (folder pick, progress, interactive viewer) | PSF | https://docs.python.org/3/library/tkinter.html |
| pytest | Test runner | MIT | https://pytest.org |
| ruff | Lint + format | MIT | https://github.com/astral-sh/ruff |

## Pipeline algorithms planned (not yet in code)

See [docs/refinement-research.md](../docs/refinement-research.md) §7 for the full
source list: COLMAP/GLOMAP (SfM), PGSR (arXiv:2406.06521), MILo (arXiv:2506.24096),
OpenMVS RefineMesh (Vu et al., *High Accuracy and Visibility-Consistent Dense
Multiview Stereo*, PAMI 2012), Neural Deferred Shading (Worchel et al., CVPR 2022),
DN-Splatter (arXiv:2403.17822), MoGe-2 (arXiv:2507.02546), Depth Anything V2.
