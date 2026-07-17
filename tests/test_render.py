import numpy as np
import pytest
import trimesh

from photograham.render import load_mesh, render_turntable_frames


@pytest.fixture
def box_path(tmp_path):
    p = tmp_path / "box.stl"
    trimesh.creation.box(extents=(1, 2, 3)).export(p)
    return str(p)


def test_load_mesh_stl(box_path):
    mesh = load_mesh(box_path)
    assert len(mesh.faces) == 12


def test_load_mesh_obj_ignores_texture(tmp_path):
    p = tmp_path / "m.obj"
    trimesh.creation.icosphere(subdivisions=2).export(p)
    mesh = load_mesh(str(p))
    assert len(mesh.faces) > 0


def test_frames_shape_and_count(box_path):
    frames = render_turntable_frames(box_path, n_frames=4, size=96)
    assert len(frames) == 4
    for f in frames:
        assert f.shape == (96, 96, 3)
        assert f.dtype == np.uint8


def test_frames_show_object_and_rotation(box_path):
    frames = render_turntable_frames(box_path, n_frames=4, size=96)
    # object visible: some pixels brighter than background
    assert all(f.max() > 60 for f in frames)
    # rotation: a non-cubic box must change silhouette between 0° and 90°
    assert not np.array_equal(frames[0], frames[1])


def test_up_axis_changes_view(box_path):
    fz = render_turntable_frames(box_path, n_frames=1, size=96, up="z")[0]
    fy = render_turntable_frames(box_path, n_frames=1, size=96, up="y")[0]
    assert not np.array_equal(fz, fy)
