"""Huecos de faros/parrilla: máscara sobre el segundo juego de UV (src/mesh/cutout.py)."""

import pytest

from src.mesh.cutout import Mask, cut_triangle, plausible_uv, uses_stamp

Image = pytest.importorskip("PIL.Image")


def _mask() -> Mask:
    """64×64 blanca con la mitad IZQUIERDA de ARRIBA negra (t > 0,5 y s < 0,5)."""
    im = Image.new("L", (64, 64), 255)
    im.paste(0, (0, 0, 32, 32))
    return Mask(im)


def _v(s: float, t: float) -> list[float]:
    return [s, t, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, s, t]


def _area(tris) -> float:
    return sum(
        ((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2
        for a, b, c in tris
    )


def test_hole_is_removed_and_winding_kept():
    quad = [(_v(0, 0), _v(1, 0), _v(1, 1)), (_v(0, 0), _v(1, 1), _v(0, 1))]
    out = [p for t in quad for p in cut_triangle(t, _mask())]
    assert _area(out) == pytest.approx(0.75, abs=0.01)
    assert all(_area([t]) >= -1e-9 for t in out)


def test_untouched_and_fully_hidden_triangles():
    mask = _mask()
    solid = (_v(0.6, 0.1), _v(0.9, 0.1), _v(0.9, 0.4))
    assert cut_triangle(solid, mask)[0] is solid
    assert cut_triangle((_v(0.1, 0.7), _v(0.3, 0.7), _v(0.3, 0.9)), mask) == []


def test_both_exporter_spellings():
    assert uses_stamp({"opacityMap": "a_stamp0.dds", "opacityMapUseUV": 1})
    assert uses_stamp({"opacityMap": "a_stamp0.dds", "opacityMapUV": "1"})
    assert not uses_stamp({"opacityMap": "badge.dds"})
    assert uses_stamp({"opacityMap": "a_logo_atlas.dds", "opacityMapUV": "1"})


def test_garbage_stamp_uv_is_not_plausible():
    tri = (_v(0.0, 1.0), _v(1.0, 1.0), _v(0.0, 0.0))
    assert plausible_uv(tri)
    small = tuple([v[0] / 10, v[1] / 10, *v[2:]] for v in tri)  # el atlas en 10 cm
    assert not plausible_uv(small)


def test_no_degenerate_triangles():
    out = cut_triangle((_v(0.45, 0.45), _v(0.9, 0.45), _v(0.45, 0.9)), _mask())
    assert out and all(len({tuple(v[:3]) for v in t}) == 3 for t in out)
