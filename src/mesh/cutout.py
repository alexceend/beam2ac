"""Recortes de Automation: huecos de carrocería para faros, parrillas y pilotos.

La exportación no agujerea la malla: da una máscara (``<id>_stampN.dds``, negro = hueco) sobre el SEGUNDO juego de
UV (``opacityMap`` + ``opacityMapUseUV`` en materials.json, ``opacityMapUV = "1"`` en materials.cs). El KN5 solo
lleva un juego de UV, así que el hueco se recorta en la geometría: no depende de ningún shader ni de CSP.

Un vértice aquí es una lista ``[x, y, z, nx, ny, nz, u, v, s, t]`` (``s, t`` = UV de la máscara, tal cual el DAE).
Fila de la imagen = ``(1 − t)·alto``: la misma convención que las UV del KN5 (``v → −v``).
"""

from __future__ import annotations

import math
import re
from pathlib import Path

Vertex = list[float]
Triangle = tuple[Vertex, Vertex, Vertex]

LEAF_TEXELS = 12.0  # arista máxima de un triángulo que cruza el borde del hueco
# la máscara proyecta el coche entero (metros) sobre el atlas: más de 1 atlas por metro de chapa es basura
MAX_UV_PER_METRE = 1.0
_BISECT = 7  # 12 texels / 2^7 < 0,1 texel
_THRESHOLD = 128
_STAMP = re.compile(r"_stamp\d*\.dds$", re.I)


def uses_stamp(stage: dict) -> bool:
    """¿La capa recorta con una máscara sobre el segundo juego de UV? (huecos ``stampN`` y letras de logotipos)"""
    flag = stage.get("opacityMapUseUV", stage.get("opacityMapUV"))
    return bool(stage.get("opacityMap")) and str(flag) == "1"


class Mask:
    def __init__(self, image, stamp: bool = True):
        # shortcut: los atlas de logotipos multiplican triángulos por el contorno de cada letra (legion: ~500 000);
        # si pesa demasiado en AC, recortarlos con textura alfa en vez de geometría
        self.stamp = (
            stamp  # proyección del coche entero: sus UV tienen una densidad conocida
        )
        # binaria: 0 = hueco, 255 = chapa
        self.image = image.convert("L").point(lambda p: 255 if p >= _THRESHOLD else 0)
        self.width, self.height = self.image.size
        self._px = self.image.load()

    def _xy(self, s: float, t: float) -> tuple[int, int]:
        x = min(max(int(s * self.width), 0), self.width - 1)
        y = min(max(int((1.0 - t) * self.height), 0), self.height - 1)
        return x, y

    def solid(self, v: Vertex) -> bool:
        return self._px[self._xy(v[8], v[9])] != 0

    def extrema(self, tri: Triangle) -> tuple[int, int]:
        """(mínimo, máximo) de la máscara en la caja UV del triángulo."""
        xs, ys = zip(*(self._xy(v[8], v[9]) for v in tri))
        return self.image.crop(
            (min(xs), min(ys), max(xs) + 1, max(ys) + 1)
        ).getextrema()

    def length2(self, a: Vertex, b: Vertex) -> float:
        return ((a[8] - b[8]) * self.width) ** 2 + ((a[9] - b[9]) * self.height) ** 2


def load_mask(path: Path) -> Mask | None:
    """``None`` si la máscara no tiene ningún píxel negro (no recorta nada)."""
    from PIL import Image

    with Image.open(path) as im:
        mask = Mask(im, bool(_STAMP.search(path.name)))
    return mask if mask.image.getextrema()[0] == 0 else None


def plausible_uv(tri: Triangle) -> bool:
    """¿Son las UV de máscara de este triángulo creíbles? El exportador deja basura en algunos (prothean): fuera del
    atlas, no finitas o el atlas entero sobre unos centímetros. Esos se dejan enteros.
    """
    if not all(-0.01 <= c <= 1.01 for v in tri for c in v[8:]):
        return False
    return all(
        math.dist(a[8:], b[8:]) <= MAX_UV_PER_METRE * math.dist(a[:3], b[:3]) + 0.01
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0]))
    )


def _lerp(a: Vertex, b: Vertex, k: float) -> Vertex:
    return [p + (q - p) * k for p, q in zip(a, b)]


def _border(mask: Mask, solid: Vertex, hole: Vertex) -> Vertex:
    """Punto de la arista donde empieza el hueco (del lado de la chapa)."""
    lo, hi = 0.0, 1.0
    for _ in range(_BISECT):
        mid = (lo + hi) / 2
        if mask.solid(_lerp(solid, hole, mid)):
            lo = mid
        else:
            hi = mid
    return _lerp(solid, hole, lo)


def cut_triangle(tri: Triangle, mask: Mask) -> list[Triangle]:
    """Partes de ``tri`` fuera del hueco, con el mismo sentido de giro. ``[tri]`` (el mismo objeto) si no se toca."""
    out: list[Triangle] = []
    stack = [tri]
    while stack:
        t = stack.pop()
        low, high = mask.extrema(t)
        if low:
            out.append(t)
            continue
        if not high:
            continue
        lengths = [mask.length2(t[i], t[(i + 1) % 3]) for i in range(3)]
        i = max(range(3), key=lengths.__getitem__)
        a, b, c = t[i], t[(i + 1) % 3], t[(i + 2) % 3]
        if lengths[i] > LEAF_TEXELS**2:  # partir la arista más larga
            m = _lerp(a, b, 0.5)
            stack += [(a, m, c), (m, b, c)]
            continue
        # hoja: polígono de las esquinas de chapa y los cruces de borde
        poly: list[Vertex] = []
        for p, q in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            ps, qs = mask.solid(p), mask.solid(q)
            if ps:
                poly.append(p)
            if ps != qs:
                poly.append(_border(mask, p, q) if ps else _border(mask, q, p))
        # si el borde cae en la propia esquina de chapa, el polígono la repite: sin triángulos degenerados
        poly = [v for i, v in enumerate(poly) if v[:3] != poly[i - 1][:3]]
        out += [(poly[0], poly[k], poly[k + 1]) for k in range(1, len(poly) - 1)]
    return out
