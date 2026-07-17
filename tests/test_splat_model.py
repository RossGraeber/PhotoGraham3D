import numpy as np
import trimesh

from photograham.render import SplatModel


def _model(**kw):
    return SplatModel(trimesh.creation.box(extents=(1, 1, 2)), **kw)


def test_render_shape_dtype():
    img = _model(samples=50_000).render(azimuth=0.0, elev_deg=20, size=96)
    assert img.shape == (96, 96, 3)
    assert img.dtype == np.uint8


def test_render_deterministic():
    m = _model(samples=50_000)
    a = m.render(azimuth=0.5, elev_deg=20, size=96)
    b = m.render(azimuth=0.5, elev_deg=20, size=96)
    assert np.array_equal(a, b)


def test_azimuth_and_elevation_change_image():
    m = _model(samples=50_000)
    base = m.render(azimuth=0.0, elev_deg=20, size=96)
    assert not np.array_equal(base, m.render(azimuth=1.0, elev_deg=20, size=96))
    assert not np.array_equal(base, m.render(azimuth=0.0, elev_deg=60, size=96))


def test_zoom_changes_image():
    m = _model(samples=50_000)
    near = m.render(azimuth=0.0, elev_deg=20, size=96, zoom=2.0)
    far = m.render(azimuth=0.0, elev_deg=20, size=96, zoom=0.5)
    assert (near > 40).sum() > (far > 40).sum()  # zoomed-in covers more pixels


def test_points_style_differs_from_solid():
    m = _model(samples=200_000)
    solid = m.render(azimuth=0.3, elev_deg=20, size=96, style="solid")
    points = m.render(azimuth=0.3, elev_deg=20, size=96, style="points")
    assert not np.array_equal(solid, points)
    # point cloud is sparse: fewer foreground pixels than the closed surface
    assert (points > 30).sum() < (solid > 30).sum()


def test_points_style_deterministic():
    m = _model(samples=200_000)
    a = m.render(azimuth=0.3, size=96, style="points")
    b = m.render(azimuth=0.3, size=96, style="points")
    assert np.array_equal(a, b)


def test_invalid_style_rejected():
    import pytest

    with pytest.raises(ValueError):
        _model(samples=10_000).render(style="wireframe")


def test_turntable_wrapper_still_works():
    from photograham.render import render_turntable_frames

    frames = render_turntable_frames(trimesh.creation.box(), n_frames=3, size=64)
    assert len(frames) == 3 and frames[0].shape == (64, 64, 3)
