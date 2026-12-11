"""``collider.kn5`` con perfil lateral medido en el KN5 (variante v7).

Sustituye a la caja envolvente, cuyo fondo quedaba a 0,069 m en toda la longitud
(informe_prueba_manual_2026-10-24.md §B2). El método es el de v7 (validado en el
juego), en ejes AC y con el origen de Kunos ya aplicado:

* puntos «techo»: vértices en mundo de las mallas bajo la malla de carrocería del
  perfil (``body_mesh``);
* puntos «fondo»: vértices de todas las mallas salvo las que tienen en su cadena de
  nombres (ella misma o un antecesor) alguno de los ``exclude_tokens`` (ruedas,
  frenos, suspensión, cabina), limitados a ``|x| ≤`` semianchura de la carrocería;
* estaciones en ``z = [z_min] + z_cuts + [z_max]``; en cada tramo, fondo = mínimo y
  techo = máximo de ``y``; cada estación toma el mínimo/máximo de sus dos tramos;
* prisma de anchura constante ``±semianchura`` (:func:`profile_prism_mesh`).

Los cortes ``z_cuts`` son propios del coche (cambios de perfil medidos a mano para el
Ibiza): vienen del perfil del vehículo, no se suponen para otros coches.
El collider se mide en el KN5 BASE (antes de mover el volante), como en v7.
"""

from __future__ import annotations

import bisect

import math
from pathlib import Path
from typing import Any

from src.ac.kn5_inspect import Kn5File, read_kn5
from src.ac.kn5_write import profile_prism_mesh, write_simple_kn5

Vec3 = tuple[float, float, float]
EPS = 1e-9


class ColliderProfileError(ValueError):
    """No se puede derivar el perfil con los datos dados."""


def _chain(kn5: Kn5File, node) -> list[str]:
    names = [node.name]
    while node.parent >= 0:
        node = kn5.nodes[node.parent]
        names.append(node.name)
    return names


def body_points(
    kn5: Kn5File, body_mesh: str, exclude_tokens: list[str]
) -> tuple[list[Vec3], list[Vec3]]:
    """(puntos de la carrocería, puntos de todo salvo lo excluido), en mundo."""
    body: list[Vec3] = []
    rest: list[Vec3] = []
    for n in kn5.nodes:
        if n.type != 2 or not n.vertices:
            continue
        chain = _chain(kn5, n)
        if any(t in x for x in chain for t in exclude_tokens):
            continue
        vs = kn5.mesh_world_vertices(n)
        rest += vs
        if body_mesh in chain:
            body += vs
    if not body:
        raise ColliderProfileError(f"sin vértices bajo {body_mesh}")
    return body, rest


def stations_from_points(
    body: list[Vec3], rest: list[Vec3], z_cuts: list[float]
) -> tuple[float, list[tuple[float, float, float]], dict[str, Any]]:
    half = max(abs(v[0]) for v in body)
    low_pts = [v for v in rest if abs(v[0]) <= half + EPS]
    top_pts = body
    zmin = min(v[2] for v in low_pts + top_pts)
    zmax = max(v[2] for v in low_pts + top_pts)
    zs = [zmin, *z_cuts, zmax]
    if any(b <= a for a, b in zip(zs, zs[1:])):
        raise ColliderProfileError(f"cortes fuera de [{zmin}, {zmax}] o desordenados")

    def interval(pts, a, b):
        return [v[1] for v in pts if a - EPS <= v[2] <= b + EPS]

    lows, tops = [], []
    for a, b in zip(zs, zs[1:]):
        lo, hi = interval(low_pts, a, b), interval(top_pts, a, b)
        if not lo or not hi:
            raise ColliderProfileError(f"tramo vacío entre z={a} y z={b}")
        lows.append(min(lo))
        tops.append(max(hi))
    stations = []
    for i, z in enumerate(zs):
        adj = [j for j in (i - 1, i) if 0 <= j < len(lows)]
        stations.append((z, min(lows[j] for j in adj), max(tops[j] for j in adj)))

    def line(z, k):
        for (z0, *a), (z1, *b) in zip(stations, stations[1:]):
            if z0 - EPS <= z <= z1 + EPS:
                t = (z - z0) / (z1 - z0)
                return a[k] + t * (b[k] - a[k])
        raise AssertionError(z)

    below = sum(v[1] < line(v[2], 0) - 1e-6 for v in low_pts)
    above = sum(v[1] > line(v[2], 1) + 1e-6 for v in top_pts)
    stats = {
        "points_floor": len(low_pts),
        "points_roof": len(top_pts),
        "floor_points_below_profile": below,
        "roof_points_above_profile": above,
    }
    return half, stations, stats


# partes que no forman la carrocería: ruedas, suspensión, volante y cabina (nombres de AC, comunes a todos)
GENERIC_EXCLUDE = ["WHEEL_", "SUSP_", "STEER_", "COCKPIT_"]
FLOOR_MIN = 0.22  # m sobre el suelo bajo la batalla (el Celica de Kunos: 0,22)
OVERHANG_MIN = 0.32  # m en los extremos: ángulo de ataque, para no clavar las esquinas
ROOF_GAP = 0.10


MAX_STATIONS = 8  # 8·(N−1) + 4 ≤ 60 triángulos (SDK): ver ``profile_prism_mesh``
BIN_M = 0.04  # resolución de la envolvente lateral
MIN_GAP_M = 0.08  # separación mínima entre estaciones


def _envelope(
    pts: list[Vec3], lo: float, hi: float, pick, sign: float
) -> list[tuple[float, float]]:
    """Envolvente (z, y) por rejilla de ``BIN_M``: ``pick`` = max (techo) o min (fondo) de y en cada celda;
    las celdas sin puntos se rellenan por interpolación lineal de las vecinas."""
    n = max(2, math.ceil((hi - lo) / BIN_M - 1e-9) + 1)
    vals: list[float | None] = [None] * n
    for (
        v
    ) in (
        pts
    ):  # cada punto cuenta en las dos celdas vecinas: la poligonal lo cubre entre centros
        t = (v[2] - lo) / BIN_M
        for k in {min(n - 1, max(0, math.floor(t))), min(n - 1, max(0, math.ceil(t)))}:
            vals[k] = v[1] if vals[k] is None else pick(vals[k], v[1])
    known = [i for i, x in enumerate(vals) if x is not None]
    out = []
    for i in range(n):
        if vals[i] is None:
            lo_i = max((j for j in known if j < i), default=None)
            hi_i = min((j for j in known if j > i), default=None)
            if lo_i is None or hi_i is None:
                vals[i] = vals[known[0] if lo_i is None else known[-1]]
            else:
                t = (i - lo_i) / (hi_i - lo_i)
                vals[i] = vals[lo_i] * (1 - t) + vals[hi_i] * t
        out.append((lo + i * BIN_M, vals[i] * sign))
    return out


def _segments(zs: list[float], env: list[tuple[float, float]]):
    """(tramo, t, altura) de cada punto de la envolvente: solo dependen de ``zs``."""
    inner = zs[1:-1]
    out = []
    for z, e in env:
        i = max(0, min(len(zs) - 2, bisect.bisect_right(inner, z)))  # = nº de s ≤ z
        out.append((i, (z - zs[i]) / (zs[i + 1] - zs[i]), e))
    return out


def _cover(zs: list[float], env: list[tuple[float, float]]) -> list[float]:
    """Alturas en las estaciones ``zs`` para que la poligonal quede ≥ ``env`` en toda la envolvente (mínimo
    ascenso repartido entre los dos extremos del tramo; converge porque solo sube)."""
    h = [max(e for z, e in env if abs(z - s) <= BIN_M / 2 + 1e-9) for s in zs]
    segs = _segments(zs, env)
    for _ in range(400):
        moved = False
        for i, t, e in segs:
            p = h[i] * (1 - t) + h[i + 1] * t
            if p < e - 1e-9:
                d = (e - p) / ((1 - t) ** 2 + t**2)
                h[i] += d * (1 - t)
                h[i + 1] += d * t
                moved = True
        if not moved:
            break
    return h


def _excess(zs, env_top, env_low):
    top = _cover(zs, env_top)
    low = _cover(
        zs, env_low
    )  # env_low va con el signo cambiado: cubrir = quedar por debajo
    area = 0.0
    for (i, t, e), (_, f) in zip(_segments(zs, env_top), env_low):
        area += (top[i] * (1 - t) + top[i + 1] * t - e) + (
            (low[i] * (1 - t) + low[i + 1] * t) - f
        )
    return area, top, [-v for v in low]


def generic_stations(
    body: list[Vec3], rest: list[Vec3], front: Vec3, rear: Vec3
) -> tuple[float, list[tuple[float, float, float]], dict[str, Any]]:
    """Perfil lateral para cualquier coche, ajustado a la carrocería (2026-12-02).

    Envolvente de techo (puntos de la carrocería) y de fondo (todo salvo ruedas, suspensión, volante y cabina)
    por rejilla de 4 cm; ``MAX_STATIONS`` estaciones elegidas de forma voraz (la que más reduce el área
    sobrante entre la poligonal y la envolvente), con la poligonal siempre por fuera de la carrocería. Fondo
    elevado como antes (``FLOOR_MIN`` entre ejes, ``OVERHANG_MIN`` en los voladizos): la caja no toca el
    asfalto. Centros de rueda ``front``/``rear`` en mundo, radio = altura del centro, suelo y = 0.
    """
    half = max(abs(v[0]) for v in body)
    low_pts = [v for v in rest if abs(v[0]) <= half + EPS]
    zmin = min(v[2] for v in low_pts + body)
    zmax = max(v[2] for v in low_pts + body)
    env_top = _envelope(body, zmin, zmax, max, 1.0)
    # fondo con signo cambiado: «cubrir» = poligonal por debajo del fondo del coche
    env_low = _envelope(low_pts, zmin, zmax, min, -1.0)
    zs = [zmin, env_top[-1][0]]  # último centro de celda (≥ zmax, < 4 cm más)
    cand = [z for z, _ in env_top[1:-1]]
    while len(zs) < MAX_STATIONS:
        best = None
        for c in cand:
            if any(abs(c - s) < MIN_GAP_M for s in zs):
                continue
            trial = sorted(zs + [c])
            a = _excess(trial, env_top, env_low)[0]
            if best is None or a < best[0]:
                best = (a, c)
        if best is None:
            break
        zs = sorted(zs + [best[1]])
    _, top, low = _excess(zs, env_top, env_low)
    out = []
    for z, lo_, hi_ in zip(zs, low, top):
        inside = rear[2] - rear[1] <= z <= front[2] + front[1]
        edge = z in (zs[0], zs[-1])
        floor = max(lo_, OVERHANG_MIN if edge or not inside else FLOOR_MIN)
        out.append((z, floor, max(hi_, floor + ROOF_GAP)))
    stats = {
        "points_floor": len(low_pts),
        "points_roof": len(body),
        "stations": len(out),
    }
    return half, out, stats


def write_generic_collider(
    base_kn5: Path, path: Path, body_mesh: str
) -> dict[str, Any]:
    kn5 = read_kn5(base_kn5)
    body, rest = body_points(kn5, body_mesh, GENERIC_EXCLUDE)
    wheels = {n.name: n.translation for n in kn5.nodes if n.name.startswith("WHEEL_")}
    try:
        front, rear = wheels["WHEEL_LF"], wheels["WHEEL_LR"]
    except KeyError as exc:
        raise ColliderProfileError(f"sin el nodo {exc}") from None
    half, stations, stats = generic_stations(body, rest, front, rear)
    mesh = profile_prism_mesh("GEO_collider", stations, half)
    write_simple_kn5(path, [mesh], [("GL", "GL")], root="collider")
    return {
        "method": "perfil lateral genérico ajustado a la envolvente (≤ 8 estaciones) y fondo elevado",
        "source_object": body_mesh,
        "half_width": half,
        "stations": stations,
        "triangles": len(mesh.indices) // 3,
        **stats,
        "status": "derivado de la geometría; sin validar en el juego",
    }


def write_profile_collider(
    base_kn5: Path, path: Path, profile: dict[str, Any]
) -> dict[str, Any]:
    kn5 = read_kn5(base_kn5)
    body, rest = body_points(kn5, profile["body_mesh"], profile["exclude_tokens"])
    half, stations, stats = stations_from_points(body, rest, profile["z_cuts"])
    mesh = profile_prism_mesh("GEO_collider", stations, half)
    write_simple_kn5(path, [mesh], [("GL", "GL")], root="collider")
    return {
        "method": "perfil medido (v7): fondo/techo por tramos, anchura constante",
        "source_kn5": str(base_kn5),
        "half_width": half,
        "stations": stations,
        "triangles": len(mesh.indices) // 3,
        **stats,
        "status": "integrado (validado en el juego con v7)",
    }
