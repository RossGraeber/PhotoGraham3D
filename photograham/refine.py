"""Photogrammetric mesh refinement: COLMAP SfM/undistort -> OpenMVS densify /
mesh / photometric refine -> ICP alignment back into the Polycam mesh frame.

Pipeline follows docs/refinement-research.md M1 (classic path):
- COLMAP (Schönberger & Frahm, CVPR 2016) recovers camera poses from the
  ingested keyframes; photographs are the only ground truth.
- OpenMVS DensifyPointCloud/ReconstructMesh, then RefineMesh — the
  photometric, visibility-consistent refinement of Vu et al. (PAMI 2012).
- The refined mesh lives in COLMAP's arbitrary frame; align_mesh registers
  it onto the original Polycam mesh (trimesh ICP with scale) so before/after
  comparisons and downstream print/CNC exports share one frame.

External binaries are discovered via PHOTOGRAHAM_COLMAP / PHOTOGRAHAM_OPENMVS
env vars, the repo-local tools/ directory, or PATH.
"""

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import trimesh

_REPO_TOOLS = Path(__file__).resolve().parents[1] / "tools"
_MVS_EXES = ("InterfaceCOLMAP.exe", "DensifyPointCloud.exe", "ReconstructMesh.exe",
             "RefineMesh.exe")


def find_tools() -> dict:
    """Locate colmap.exe and the OpenMVS binary directory."""
    colmap = os.environ.get("PHOTOGRAHAM_COLMAP")
    colmap = Path(colmap) if colmap else _REPO_TOOLS / "bin" / "colmap.exe"
    if not colmap.exists():
        which = shutil.which("colmap")
        colmap = Path(which) if which else colmap

    openmvs = os.environ.get("PHOTOGRAHAM_OPENMVS")
    openmvs = Path(openmvs) if openmvs else _REPO_TOOLS / "openmvs"

    if not colmap.exists() or not all((openmvs / e).exists() for e in _MVS_EXES):
        raise FileNotFoundError(
            "COLMAP/OpenMVS binaries not found. Set PHOTOGRAHAM_COLMAP and "
            "PHOTOGRAHAM_OPENMVS, or place them under tools/ (see README)."
        )
    return {"colmap": colmap, "openmvs": openmvs}


_EXHAUSTIVE_LIMIT = 250  # below this, exhaustive matching is cheap on GPU and far
# more robust than sequential: Polycam keyframes mix passes, so capture order
# is not spatial adjacency (observed: sequential → 2/60 and 2/152 registered)
_MIN_REGISTRATION = 0.3  # fail loudly below this registered-image fraction —
# a 2-image "reconstruction" otherwise sails through and produces garbage


def plan_sfm(workdir, tools: dict, n_images: int, max_image_size: int = 1600) -> list:
    """COLMAP stages up to mapping. Pure function — unit-testable without binaries.

    Paths are absolute: OpenMVS resolves relative inputs against its -w
    working directory, which silently doubles the path.
    """
    workdir = Path(workdir).resolve()
    images = workdir / "images"
    db = workdir / "colmap" / "database.db"
    sparse = workdir / "colmap" / "sparse"
    colmap = str(tools["colmap"])

    if n_images <= _EXHAUSTIVE_LIMIT:
        match = ("colmap_match", [colmap, "exhaustive_matcher", "--database_path", str(db)])
    else:
        match = ("colmap_match", [
            colmap, "sequential_matcher",
            "--database_path", str(db),
            "--SequentialMatching.loop_detection", "0",
            "--SequentialMatching.overlap", "15",
        ])

    return [
        ("colmap_features", [
            colmap, "feature_extractor",
            "--database_path", str(db),
            "--image_path", str(images),
            "--ImageReader.single_camera", "1",
            "--ImageReader.camera_model", "SIMPLE_RADIAL",
            "--FeatureExtraction.max_image_size", str(max_image_size),  # COLMAP >= 4.x name
        ]),
        match,
        ("colmap_map", [
            colmap, "mapper",
            "--database_path", str(db),
            "--image_path", str(images),
            "--output_path", str(sparse),
        ]),
    ]


def registered_count(submodel_dir) -> int:
    """Number of registered images in a COLMAP binary model (images.bin
    starts with the image count as uint64 little-endian)."""
    import struct

    with open(Path(submodel_dir) / "images.bin", "rb") as f:
        return struct.unpack("<Q", f.read(8))[0]


def best_submodel(sparse_dir) -> Path:
    """Largest reconstructed submodel — COLMAP may fragment weak captures into
    several; hardcoding sparse/0 picks an arbitrary (often tiny) one."""
    sparse_dir = Path(sparse_dir)
    candidates = [d for d in sparse_dir.iterdir() if (d / "images.bin").exists()]
    if not candidates:
        raise RuntimeError(f"no reconstruction produced in {sparse_dir}")
    return max(candidates, key=lambda d: (d / "images.bin").stat().st_size)


def plan_dense(workdir, tools: dict, sparse_model, max_image_size: int = 1600) -> list:
    """Undistort + OpenMVS stages, given the chosen sparse submodel."""
    workdir = Path(workdir).resolve()
    images = workdir / "images"
    dense = workdir / "colmap" / "dense"
    mvs = workdir / "mvs"
    colmap = str(tools["colmap"])
    ovs = tools["openmvs"]

    return [
        ("colmap_undistort", [
            colmap, "image_undistorter",
            "--image_path", str(images),
            "--input_path", str(sparse_model),
            "--output_path", str(dense),
            "--max_image_size", str(max_image_size),
        ]),
        ("mvs_interface", [
            str(ovs / "InterfaceCOLMAP.exe"),
            "-i", str(dense),
            "-o", str(mvs / "model.mvs"),
            "--image-folder", str(dense / "images"),
            "-w", str(mvs),
        ]),
        # ponytail: tools/openmvs is the non-CUDA build — the shipped CUDA
        # binaries fail on RTX 3060 ("named symbol not found", code 500) and
        # ignore --cuda-device -1; swap builds when a fixed release exists
        ("mvs_densify", [
            str(ovs / "DensifyPointCloud.exe"),
            str(mvs / "model.mvs"),
            "-w", str(mvs),
            "--resolution-level", "2",
        ]),
        ("mvs_mesh", [
            str(ovs / "ReconstructMesh.exe"),
            str(mvs / "model_dense.mvs"),
            "-w", str(mvs),
        ]),
        ("mvs_refine", [
            str(ovs / "RefineMesh.exe"),
            str(mvs / "model_dense.mvs"),
            "-m", str(mvs / "model_dense_mesh.ply"),
            "-o", str(mvs / "model_dense_mesh_refine.mvs"),
            "-w", str(mvs),
            "--resolution-level", "2",
        ]),
    ]


def refine(workdir, tools: dict | None = None, max_image_size: int = 1600,
           progress=None) -> Path:
    """Run the full COLMAP -> OpenMVS chain. Returns the refined mesh path.

    progress(stage, done, total) fires at stage start (0,1) and end (1,1).
    """
    workdir = Path(workdir)
    tools = tools or find_tools()
    n_images = len(list((workdir / "images").glob("*.jpg")))

    (workdir / "colmap" / "sparse").mkdir(parents=True, exist_ok=True)
    (workdir / "mvs").mkdir(parents=True, exist_ok=True)

    log_path = workdir / "refine.log"

    def run_plan(plan, log):
        for stage, cmd in plan:
            if progress:
                progress(stage, 0, 1)
            log.write(f"\n=== {stage}: {' '.join(cmd)}\n")
            log.flush()
            r = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
            if r.returncode != 0:
                raise RuntimeError(
                    f"stage {stage} failed (exit {r.returncode}) — see {log_path}"
                )
            if progress:
                progress(stage, 1, 1)

    with open(log_path, "a", encoding="utf-8") as log:
        run_plan(plan_sfm(workdir, tools, n_images, max_image_size=max_image_size), log)
        sparse_model = best_submodel(workdir / "colmap" / "sparse")
        n_reg = registered_count(sparse_model)
        log.write(f"\n=== selected submodel: {sparse_model} ({n_reg}/{n_images} registered)\n")
        if n_reg < max(3, _MIN_REGISTRATION * n_images):
            raise RuntimeError(
                f"reconstruction too weak: {n_reg}/{n_images} images registered — "
                "capture likely lacks overlap or texture; refusing to build a "
                f"garbage mesh. See {log_path}"
            )
        run_plan(plan_dense(workdir, tools, sparse_model, max_image_size=max_image_size), log)

    mesh = workdir / "mvs" / "model_dense_mesh_refine.ply"
    if not mesh.exists():
        raise RuntimeError(f"refined mesh not produced — see {log_path}")
    return mesh


def align_mesh(source_path, target_path, out_path, samples: int = 500) -> np.ndarray:
    """Register source mesh onto target (similarity: scale+R+t) and save it.

    trimesh.registration.mesh_other: ICP with scaling enabled. Returns the
    4x4 transform applied to the source.
    """
    source = trimesh.load(str(source_path), force="mesh")
    target = trimesh.load(str(target_path), force="mesh")
    matrix, _cost = trimesh.registration.mesh_other(
        source, target, samples=samples, scale=True, icp_first=10, icp_final=50
    )
    source.apply_transform(matrix)
    source.export(str(out_path))
    return matrix
