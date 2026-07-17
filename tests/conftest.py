import zipfile

import pytest
import trimesh

from tests.test_ingest import _make_capture_zip


@pytest.fixture
def sample_dir(tmp_path):
    """Mini Samples/<X> directory: raw zip, mesh zip with obj, stl."""
    d = tmp_path / "Sample1"
    d.mkdir()
    _make_capture_zip(d / "thing (1).zip")
    trimesh.creation.box(extents=(1, 1, 2)).export(d / "thing.stl")
    obj_src = tmp_path / "m.obj"
    trimesh.creation.icosphere(subdivisions=2).export(obj_src)
    with zipfile.ZipFile(d / "thing.zip", "w") as z:
        z.write(obj_src, "thing.obj")
    return d
