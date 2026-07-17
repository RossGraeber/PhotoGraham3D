import json
import zipfile

import numpy as np
import pytest
from PIL import Image

from photograham.ingest import blur_score, ingest


def _make_capture_zip(path, n_sharp=3, n_blurry=2, n_empty=1):
    """Synthetic Polycam raw zip: keyframes/images/*.heif + gravity/*.json."""
    import pillow_heif

    pillow_heif.register_heif_opener()
    rng = np.random.default_rng(42)
    with zipfile.ZipFile(path, "w") as z:
        ts = 1000
        for i in range(n_sharp):
            arr = (rng.random((64, 64, 3)) * 255).astype(np.uint8)  # noise = sharp
            img = Image.fromarray(arr)
            tmp = path.parent / f"sharp{i}.heif"
            img.save(tmp, format="HEIF")
            z.write(tmp, f"keyframes/images/{ts}.heif")
            z.writestr(f"keyframes/gravity/{ts}.json", json.dumps({"x": 0, "y": -1, "z": 0}))
            ts += 100
        for i in range(n_blurry):
            arr = np.full((64, 64, 3), 128, dtype=np.uint8)  # flat = blurry
            img = Image.fromarray(arr)
            tmp = path.parent / f"flat{i}.heif"
            img.save(tmp, format="HEIF")
            z.write(tmp, f"keyframes/images/{ts}.heif")
            ts += 100
        for _ in range(n_empty):
            z.writestr(f"keyframes/images/{ts}.HEIC", b"")  # corrupt 0-byte frame
            ts += 100
    return path


@pytest.fixture
def capture_zip(tmp_path):
    return _make_capture_zip(tmp_path / "capture.zip")


def test_blur_score_orders_sharp_above_flat():
    rng = np.random.default_rng(0)
    sharp = (rng.random((64, 64)) * 255).astype(np.float64)
    flat = np.full((64, 64), 128.0)
    assert blur_score(sharp) > blur_score(flat)


def test_ingest_extracts_and_skips_empty(capture_zip, tmp_path):
    out = tmp_path / "work"
    result = ingest(str(capture_zip), str(out))
    assert result["kept"] == 5
    assert result["skipped"] == 1
    images = list((out / "images").glob("*.jpg"))
    assert len(images) == 5


def test_ingest_writes_manifest_with_scores(capture_zip, tmp_path):
    out = tmp_path / "work"
    ingest(str(capture_zip), str(out))
    manifest = json.loads((out / "manifest.json").read_text())
    assert len(manifest["frames"]) == 5
    assert all("blur_score" in f for f in manifest["frames"])
    assert len(manifest["skipped"]) == 1


def test_ingest_top_keeps_sharpest(capture_zip, tmp_path):
    out = tmp_path / "work"
    result = ingest(str(capture_zip), str(out), top=3)
    assert result["kept"] == 3
    manifest = json.loads((out / "manifest.json").read_text())
    # the 3 sharp (noise) frames are source timestamps 1000,1100,1200
    assert {f["source"] for f in manifest["frames"]} == {"1000", "1100", "1200"}


def test_ingest_names_ordinal_and_lexically_ordered(capture_zip, tmp_path):
    """COLMAP sorts images lexicographically; output names must preserve
    capture order under string sort (Polycam timestamps don't)."""
    out = tmp_path / "work"
    ingest(str(capture_zip), str(out))
    manifest = json.loads((out / "manifest.json").read_text())
    names = [f["name"] for f in manifest["frames"]]
    sources = [int(f["source"]) for f in manifest["frames"]]
    assert names == sorted(names)  # lexical order == capture order
    assert sources == sorted(sources)
    assert names[0] == "f00000.jpg"
