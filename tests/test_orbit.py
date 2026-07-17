from photograham.gui import LinkedOrbitState


def test_defaults():
    o = LinkedOrbitState()
    assert o.azimuth == 0.0
    assert o.elev_deg == 20.0
    assert o.zoom == 1.0


def test_drag_updates_both_axes():
    o = LinkedOrbitState()
    o.drag(dx=100, dy=50)
    assert o.azimuth != 0.0
    assert o.elev_deg != 20.0


def test_elevation_clamped():
    o = LinkedOrbitState()
    o.drag(dx=0, dy=100000)
    assert o.elev_deg <= 85.0
    o.drag(dx=0, dy=-1000000)
    assert o.elev_deg >= -85.0


def test_zoom_bounded():
    o = LinkedOrbitState()
    for _ in range(100):
        o.zoom_by(1.2)
    assert o.zoom <= 8.0
    for _ in range(200):
        o.zoom_by(0.8)
    assert o.zoom >= 0.2
