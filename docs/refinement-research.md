# Photogrammetry Model Refinement — Deep Research & Tool Plan

Date: 2026-07-17. Target machine: i7-12700, 64 GB RAM, RTX 3060 12 GB (see `pc_specs.md`).

## 1. Problem statement

Inputs per capture (Polycam on iPhone):

| Asset | Content | Trust level |
|---|---|---|
| Raw zip (`keyframes/images/*.heif` + `keyframes/gravity/*.json`) | 100–363 iPhone photos + gravity vectors | **Photos = only ground truth** |
| `.ply` | RGB point cloud (~1.3 M pts, binary LE, doubles, no normals) | Approximate |
| `.stl` / `.obj` + textures | Polycam fused mesh | Inaccurate — the thing to refine |
| `.mp4` | Turntable render | Ignore |

Observed sample layout (`Samples/LK1`, `Marvel1`, `Marvel2`, `NYPL`). **The raw zips contain no camera poses, no depth maps** — only images + gravity. Poses must be re-estimated. Note: Polycam *can* export `keyframes/cameras/*.json` (intrinsics + extrinsics, ARKit gravity-aligned convention) and per-frame depth/confidence, but only for **LiDAR/ROOM-mode captures with Developer Mode enabled**, exported from the capture device ([Polycam raw data docs](https://learn.poly.cam/hc/en-us/articles/38276871185044-How-to-Extract-Raw-Data-and-What-Is-Included), [PolyCam/polyform](https://github.com/PolyCam/polyform)). Polycam claims its globally optimized poses match or beat COLMAP. **Action item: enable Developer Mode for future captures — free poses + depth.**

Data quality flag: `LK1/Pride Rock Relief (1).zip` contains several **0-byte `*.HEIC` entries** alongside valid `.heif` files. Ingest must skip empty/corrupt frames.

Goal: a tool that takes {photos, point cloud, bad mesh} → outputs a maximally accurate, high-quality textured mesh, where photographs are the sole source of truth and the existing 3D assets serve only as priors/initialization.

## 2. Core insight from the literature

The problem is **analysis-by-synthesis**: optimize a 3D representation so its renders match the photographs. Two viable families on this hardware:

1. **Gaussian-splatting surface reconstruction** (2024–2026 SOTA): optimize Gaussians against photos, extract mesh via TSDF/level set. Best accuracy-per-GPU-hour today.
2. **Direct photometric mesh refinement**: start from the existing (Polycam or extracted) mesh, deform vertices via differentiable rasterization until renders match photos. Uses the inaccurate mesh productively.

The winning pipeline combines both, with classic SfM (COLMAP) supplying poses.

## 3. Survey

### 3.1 Camera poses (Structure-from-Motion)

| Tool | Notes | Verdict |
|---|---|---|
| **COLMAP** (+ GLOMAP global mapper) | Industry standard, Windows binaries, CUDA. Sequential matching suits video-like keyframe streams. | **Primary** |
| **MASt3R / MASt3R-SfM** ([repo](https://github.com/naver/mast3r), [paper](https://arxiv.org/abs/2409.19152)) | Learned two-view geometry + SfM; robust on low-texture/casual captures, up to ~1000 images. **CC BY-NC-SA license** on code+weights. | Fallback when COLMAP fails; non-commercial only |
| **VGGT** ([repo](https://github.com/facebookresearch/vggt)) | CVPR 2025 best paper; feed-forward poses+depth in seconds. Memory grows fast with frame count; hundreds of frames need big VRAM. | Optional fast-preview / rescue path, subsampled frames |
| Polycam Developer-Mode poses | ARKit-optimized, exported per keyframe | Use when present; skips SfM entirely |

### 3.2 Surface reconstruction (photos → geometry)

Gaussian-splatting surface methods, ranked by fit here:

| Method | Accuracy (DTU Chamfer ↓) | VRAM | Verdict |
|---|---|---|---|
| **PGSR** ([repo](https://github.com/zju3dv/PGSR), [page](https://zju3dv.github.io/pgsr/)) | 0.53 mm — best of established trio; T&T F1 ≈ Neuralangelo at >100× speed | Fits 12 GB on object scenes with `--opacity_cull_threshold`, densification tuning | **Primary geometry engine** |
| **MILo** ([repo](https://github.com/Anttwo/MILo), [paper](https://arxiv.org/abs/2506.24096)) | Mesh-in-the-loop, differentiable Gaussians→mesh; order-of-magnitude fewer vertices | **Base model ~10 GB** (dense 17 GB — no) | Strong alternative; base config fits |
| **2DGS** ([repo](https://github.com/hbb1/2d-gaussian-splatting)) | 0.76–0.82 mm; fastest, simplest; over-smooths detail | Lowest; community VRAM-reduction PR exists | Fast fallback / smoke test |
| GOF | 0.80 mm; unbounded-scene strength | Heavy training + mesh extraction | Skip (objects, not scenes) |
| RaDe-GS | 0.68 mm | moderate | Optional (MILo supports its rasterizer) |
| QGS / GS-2M / GVGS (2025–26) | QGS −33% CD vs 2DGS; GVGS = PGSR + Depth Anything V2 priors | varies | Watch list; GVGS confirms "PGSR + mono priors" recipe |

Neural SDF methods:

| Method | Verdict on 12 GB |
|---|---|
| **Neuralangelo** ([repo](https://github.com/nvlabs/neuralangelo)) | Needs 24 GB default; documented 12 GB config (`dict_size=21, dim=4`) costs quality; days of training. Skip. |
| **NeuS2** ([paper](https://arxiv.org/abs/2212.05231)) | CUDA-native, minutes per object, small footprint. Viable secondary engine, but GS methods now match/beat it. |
| sdfstudio ([repo](https://github.com/autonomousvision/sdfstudio)) | Flexible (MonoSDF w/ mono priors good for low-texture), OOM-prone variants. Optional. |

Classic MVS:

- **COLMAP MVS + OpenMVS** ([repo](https://github.com/cdcseacave/openMVS)): `DensifyPointCloud → ReconstructMesh → RefineMesh → TextureMesh`. **`RefineMesh` is a direct photometric mesh refiner** (Vu et al. 2012 visibility-consistent refinement) — takes an existing mesh + posed images, optimizes vertices to maximize photo-consistency. CUDA-capable, modest VRAM, Windows builds. This is literally "refine an inaccurate mesh from photographs" as a mature CLI tool.

### 3.3 Refining the *existing* mesh directly (differentiable rendering)

| Tool | Fit |
|---|---|
| **OpenMVS `RefineMesh`** | Feed Polycam OBJ (aligned into COLMAP frame) + poses → photometrically refined mesh. Cheapest, most proven path. |
| **Neural Deferred Shading** ([repo](https://github.com/fraunhoferhhi/neural-deferred-shading), CVPR 2022) | Accepts **initial mesh** + posed images + masks; jointly optimizes vertices + neural shader with remeshing (nvdiffrast + Botsch-Kobbelt remesher). Best research-grade "refine my mesh" fit. |
| **nvdiffrec / nvdiffrecmc** ([repo](https://github.com/NVlabs/nvdiffrec), [mc page](https://nvlabs.github.io/nvdiffrecmc/)) | DMTet topology + **PBR material + lighting decomposition**. Needs masks. Use when relightable assets wanted. |
| NeRF2Mesh ([paper](https://arxiv.org/abs/2303.02091)) | NeRF→mesh + adaptive surface refinement; superseded by GS methods for this use. |

### 3.4 Monocular priors (Hugging Face / open models)

- **Depth Anything V2** — relative depth prior; regularizes low-texture regions (used by GVGS, DepthSplat).
- **MoGe-2** ([repo](https://github.com/microsoft/MoGe), [HF space](https://huggingface.co/spaces/Ruicheng/MoGe-2), MIT license) — **metric-scale** point maps + normals from single images; sanity-check scale, densify weak regions.
- **DN-Splatter** ([repo](https://github.com/maturk/dn-splatter), [paper](https://arxiv.org/abs/2403.17822)) — nerfstudio-based GS + depth/normal prior losses + meshing; demonstrated on casual iPhone captures. Good integration reference (supports Depth Anything V2, StableNormal, Omnidata).
- **StableNormal / Marigold / Omnidata** — per-image normal priors; normals matter more than depth for surface quality.
- **SAM 2 / rembg** — object masks (needed by NDS/nvdiffrec; also improve GS background suppression for turntable-style object captures).

All of the above run comfortably on 12 GB for inference.

### 3.5 Alignment & scale

- Polycam PLY from LiDAR carries **metric scale**; COLMAP output is scale-free. Estimate similarity transform (scale+R+t): coarse via FGR/RANSAC on FPFH features, fine via point-to-plane ICP (**Open3D**, MIT). Aligning COLMAP sparse cloud → Polycam PLY yields metric scale AND brings the old mesh/point cloud into the reconstruction frame in one step.
- Evaluation: chamfer distance new-mesh↔PLY (consistency only — PLY isn't truth), plus **held-out photo reprojection** (PSNR/SSIM of renders vs ~10% of photos excluded from optimization) as the honest accuracy metric, since photos are the only ground truth.

## 4. Hardware feasibility summary (RTX 3060 12 GB)

| Stage | Tool | Fits? |
|---|---|---|
| SfM | COLMAP/GLOMAP CUDA | Yes |
| GS training | PGSR (object scenes, culling flags), MILo base (~10 GB), 2DGS, gsplat (≈4× less mem than reference 3DGS) | Yes with tuning |
| Mesh extraction | TSDF @ 1024³ | Yes (watch RAM, 64 GB fine) |
| Photometric refine | OpenMVS RefineMesh, NDS, nvdiffrec (reduced res) | Yes |
| Priors inference | Depth Anything V2, MoGe-2, StableNormal, SAM2 | Yes |
| Not feasible | Neuralangelo default, GOF full, MILo dense, VGGT on 300+ frames | — |

Practical caps: train at ≤1600 px long edge; cap Gaussians (~1.5 M) via cull/densify flags; batch=1 everywhere. 476 GB SSD is the real constraint — keep workspaces on HDD, hot cache on SSD.

## 5. Proposed tool: `photograham` pipeline

Python CLI orchestrator wrapping external engines, per-stage cached outputs, resumable.

```
photograham ingest <capture.zip> [--ply x.ply --mesh x.obj]
photograham poses      # COLMAP (or import Polycam cameras/ if present)
photograham align      # scale + register PLY/mesh into COLMAP frame (Open3D)
photograham priors     # masks (SAM2/rembg), normals (StableNormal), depth (Depth Anything V2 / MoGe-2)
photograham reconstruct --engine pgsr|milo|2dgs|openmvs   # init from aligned PLY
photograham refine     --engine openmvs|nds [--input polycam-mesh|extracted-mesh]
photograham texture    # OpenMVS TextureMesh (or nvdiffrecmc for PBR)
photograham report     # held-out PSNR/SSIM, chamfer heatmap vs PLY, before/after renders
```

Stage detail:

1. **Ingest**: unzip; HEIF→JPEG via `pillow-heif`; drop 0-byte frames; blur-score cull (Laplacian variance) to ~150–250 best frames.
2. **Poses**: COLMAP sequential matching + `SIMPLE_RADIAL`; GLOMAP mapper for speed. If `keyframes/cameras/` exists (Developer-Mode export), convert ARKit poses (row-major 3×4, gravity-aligned, per [polyform](https://github.com/PolyCam/polyform)) → COLMAP model, run point triangulation + bundle-adjust refinement only.
3. **Align**: similarity ICP of COLMAP sparse → Polycam PLY. Store one 4×4+scale; apply to PLY (GS init) and OBJ (refinement init).
4. **Priors** (optional but recommended for figurines with glossy/low-texture areas): masks always; normals for the refine stage regularizer.
5. **Reconstruct**: default **PGSR** seeded with aligned PLY instead of random/sparse init (better convergence, geometry anchored to LiDAR scale); TSDF mesh extraction. `--engine openmvs` gives a pure-classic path (Densify→ReconstructMesh) as a no-ML baseline.
6. **Refine**: default **OpenMVS RefineMesh** applied to whichever mesh (extracted or original Polycam) scores better on held-out photos; `--engine nds` for the research-grade deformation path.
7. **Report**: honest numbers — held-out view PSNR/SSIM/LPIPS, chamfer-to-PLY heatmap (consistency), vertex displacement heatmap old vs new mesh.

Build order (each step already useful alone):

- **M1**: ingest + COLMAP + align + OpenMVS end-to-end (Densify/Reconstruct/Refine/Texture). Pure classic, no ML, low risk. Immediately produces refined versions of the four samples.
- **M2**: PGSR/2DGS engine + TSDF extraction + PLY-seeded init; report module.
- **M3**: priors + NDS refinement of the Polycam mesh; nvdiffrecmc PBR texture option; MILo engine.

## 6. Risks / notes

- **Licenses**: MASt3R (CC BY-NC-SA), 3DGS reference rasterizer (Inria non-commercial for commercial use — prefer **gsplat**, Apache-2.0, for anything shipped); PGSR/MILo inherit Gaussian-splatting license terms — check per-repo before commercializing. OpenMVS (AGPL for some builds — verify), COLMAP (BSD), Open3D (MIT), MoGe (MIT).
- **Glossy figurines** (Marvel samples): specular highlights are the known failure mode of all photo-consistency methods; masks + normal priors + cross-polarized or diffuse-light recapture help most.
- **Windows**: COLMAP/OpenMVS ship Windows binaries; GS repos build with VS2022+CUDA 11.8/12.x — pin a conda env. WSL2 is the fallback if native builds fight.
- Polycam PLY has no normals — estimate via Open3D before ICP/Poisson use.
- Photos-only truth means "accuracy" is measured on held-out views, not against the PLY; the report must not treat PLY as ground truth.

## 7. Key sources

- [PGSR](https://github.com/zju3dv/PGSR) · [paper](https://arxiv.org/html/2406.06521v1) — planar GS surface recon, DTU 0.53 mm
- [MILo](https://github.com/Anttwo/MILo) · [paper](https://arxiv.org/abs/2506.24096) — mesh-in-the-loop GS, SIGGRAPH Asia 2025
- [2DGS](https://arxiv.org/abs/2403.17888) · [GOF](https://arxiv.org/pdf/2404.10772) · [QGS](https://arxiv.org/html/2411.16392) · [GS-2M](https://arxiv.org/html/2509.22276v2)
- [OpenMVS](https://github.com/cdcseacave/openMVS) — Densify/ReconstructMesh/RefineMesh/TextureMesh
- [Neural Deferred Shading](https://github.com/fraunhoferhhi/neural-deferred-shading) — refine initial mesh vs posed photos
- [nvdiffrec](https://github.com/NVlabs/nvdiffrec) · [nvdiffrecmc](https://nvlabs.github.io/nvdiffrecmc/) — PBR decomposition
- [NeRF2Mesh](https://arxiv.org/pdf/2303.02091) — adaptive surface refinement from NeRF
- [Neuralangelo](https://github.com/nvlabs/neuralangelo) (24 GB default; 12 GB config documented) · [NeuS2](https://arxiv.org/abs/2212.05231) · [sdfstudio](https://github.com/autonomousvision/sdfstudio)
- [VGGT](https://github.com/facebookresearch/vggt) — feed-forward poses/depth, CVPR 2025 best paper
- [MASt3R / MASt3R-SfM](https://github.com/naver/mast3r) · [paper](https://arxiv.org/abs/2409.19152) — learned SfM, NC license
- [DN-Splatter](https://github.com/maturk/dn-splatter) · [paper](https://arxiv.org/abs/2403.17822) — depth/normal priors + meshing, iPhone demos
- [DepthSplat](https://github.com/cvg/depthsplat) · [MoGe-2](https://github.com/microsoft/MoGe) ([HF](https://huggingface.co/spaces/Ruicheng/MoGe-2)) — metric mono geometry, MIT
- [Polycam raw data spec](https://learn.poly.cam/hc/en-us/articles/38276871185044-How-to-Extract-Raw-Data-and-What-Is-Included) · [PolyCam/polyform](https://github.com/PolyCam/polyform) · [Developer Mode](https://learn.poly.cam/hc/en-us/articles/34295907278996-How-to-Access-Developer-Mode)
- [gsplat](https://github.com/nerfstudio-project/gsplat) — Apache-2.0 rasterizer, ~4× less VRAM
- [FastGS / Fast-PGSR](https://github.com/fastgs/FastGS) — CVPR 2026, memory-efficient PGSR variant
