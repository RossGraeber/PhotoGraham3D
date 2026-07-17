import numpy as np
import pytest
import trimesh

from photograham import refine as refine_mod
from photograham.refine import (
    align_mesh,
    best_submodel,
    find_tools,
    plan_dense,
    plan_sfm,
    refine,
)


def _fake_tools(tmp_path):
    colmap = tmp_path / "colmap.exe"
    colmap.write_bytes(b"")
    mvs = tmp_path / "mvs"
    mvs.mkdir()
    for exe in ("InterfaceCOLMAP.exe", "DensifyPointCloud.exe",
                "ReconstructMesh.exe", "RefineMesh.exe"):
        (mvs / exe).write_bytes(b"")
    return {"colmap": colmap, "openmvs": mvs}


def test_find_tools_env_override(tmp_path, monkeypatch):
    t = _fake_tools(tmp_path)
    monkeypatch.setenv("PHOTOGRAHAM_COLMAP", str(t["colmap"]))
    monkeypatch.setenv("PHOTOGRAHAM_OPENMVS", str(t["openmvs"]))
    found = find_tools()
    assert found["colmap"] == t["colmap"]
    assert found["openmvs"] == t["openmvs"]


def test_find_tools_missing_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("PHOTOGRAHAM_COLMAP", str(tmp_path / "nope.exe"))
    monkeypatch.delenv("PHOTOGRAHAM_OPENMVS", raising=False)
    monkeypatch.setattr(refine_mod, "_REPO_TOOLS", tmp_path / "empty")
    with pytest.raises(FileNotFoundError):
        find_tools()


def test_plan_sfm_stage_sequence(tmp_path):
    t = _fake_tools(tmp_path)
    plan = plan_sfm(tmp_path / "work", t, n_images=100, max_image_size=1600)
    assert [s for s, _ in plan] == ["colmap_features", "colmap_match", "colmap_map"]
    cmds = {s: c for s, c in plan}
    assert str(t["colmap"]) in cmds["colmap_features"][0]
    assert "--ImageReader.single_camera" in cmds["colmap_features"]


def test_plan_sfm_matcher_choice(tmp_path):
    t = _fake_tools(tmp_path)
    small = dict(plan_sfm(tmp_path / "w", t, n_images=250))["colmap_match"]
    large = dict(plan_sfm(tmp_path / "w", t, n_images=400))["colmap_match"]
    assert "exhaustive_matcher" in small  # Polycam-scale captures stay exhaustive
    assert "sequential_matcher" in large


def test_registered_count_reads_uint64(tmp_path):
    import struct

    from photograham.refine import registered_count

    d = tmp_path / "model"
    d.mkdir()
    (d / "images.bin").write_bytes(struct.pack("<Q", 78) + b"junk")
    assert registered_count(d) == 78


def test_refine_rejects_weak_reconstruction(tmp_path, monkeypatch):
    """2/152 registered must raise, not silently build a garbage mesh."""
    import struct

    t = _fake_tools(tmp_path)

    def ok_run(cmd, **kw):
        class R:
            returncode = 0
        return R()

    monkeypatch.setattr(refine_mod.subprocess, "run", ok_run)
    work = tmp_path / "work"
    (work / "images").mkdir(parents=True)
    for i in range(152):
        (work / "images" / f"f{i:05d}.jpg").write_bytes(b"")
    sub = work / "colmap" / "sparse" / "0"
    sub.mkdir(parents=True)
    (sub / "images.bin").write_bytes(struct.pack("<Q", 2))
    with pytest.raises(RuntimeError, match="2/152"):
        refine(work, tools=t)


def test_plan_dense_stage_sequence(tmp_path):
    t = _fake_tools(tmp_path)
    plan = plan_dense(tmp_path / "work", t, tmp_path / "work" / "sparse" / "1")
    assert [s for s, _ in plan] == [
        "colmap_undistort", "mvs_interface", "mvs_densify", "mvs_mesh", "mvs_refine",
    ]
    cmds = dict(plan)
    assert str(tmp_path / "work" / "sparse" / "1") in cmds["colmap_undistort"]
    assert "RefineMesh.exe" in cmds["mvs_refine"][0]


def test_best_submodel_picks_largest(tmp_path):
    sparse = tmp_path / "sparse"
    for name, size in (("0", 100), ("1", 5000), ("2", 300)):
        d = sparse / name
        d.mkdir(parents=True)
        (d / "images.bin").write_bytes(b"x" * size)
    assert best_submodel(sparse).name == "1"


def test_best_submodel_empty_raises(tmp_path):
    (tmp_path / "sparse").mkdir()
    import pytest as _pytest

    with _pytest.raises(RuntimeError):
        best_submodel(tmp_path / "sparse")


def test_refine_runs_plan_and_reports(tmp_path, monkeypatch):
    t = _fake_tools(tmp_path)
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd[0])

        class R:
            returncode = 0
        return R()

    monkeypatch.setattr(refine_mod.subprocess, "run", fake_run)
    # fake pipeline outputs: images, a sparse submodel, the final mesh
    work = tmp_path / "work"
    (work / "images").mkdir(parents=True)
    (work / "images" / "f00000.jpg").write_bytes(b"")
    import struct

    (work / "colmap" / "sparse" / "0").mkdir(parents=True)
    (work / "colmap" / "sparse" / "0" / "images.bin").write_bytes(struct.pack("<Q", 3))
    (work / "mvs").mkdir(parents=True)
    (work / "mvs" / "model_dense_mesh_refine.ply").write_bytes(b"ply")
    events = []
    out = refine(work, tools=t, progress=lambda s, d, tot: events.append((s, d)))
    assert out.name == "model_dense_mesh_refine.ply"
    assert len(calls) == 8  # 3 sfm + 5 dense stages
    assert ("colmap_features", 0) in events and ("mvs_refine", 1) in events


def test_refine_raises_on_stage_failure(tmp_path, monkeypatch):
    t = _fake_tools(tmp_path)

    def fail_run(cmd, **kw):
        class R:
            returncode = 1
        return R()

    monkeypatch.setattr(refine_mod.subprocess, "run", fail_run)
    with pytest.raises(RuntimeError, match="colmap_features"):
        refine(tmp_path / "work", tools=t)


def test_align_mesh_recovers_similarity_transform(tmp_path):
    target = trimesh.creation.icosphere(subdivisions=3)
    target.apply_scale([1.0, 1.3, 0.8])  # break symmetry
    source = target.copy()
    T = trimesh.transformations.compose_matrix(
        scale=[2.5, 2.5, 2.5], angles=[0.2, 0.4, 0.1], translate=[3, -2, 5]
    )
    source.apply_transform(T)
    src_path = tmp_path / "src.ply"
    tgt_path = tmp_path / "tgt.ply"
    out_path = tmp_path / "aligned.ply"
    source.export(src_path)
    target.export(tgt_path)
    align_mesh(src_path, tgt_path, out_path)
    aligned = trimesh.load(out_path, force="mesh")
    # aligned source should sit on the target surface
    d = trimesh.proximity.closest_point(target, aligned.vertices[::50])[1]
    assert np.mean(d) < 0.05
