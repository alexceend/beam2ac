"""``car.ini [BASIC] INERTIA``: caja de inercia (ancho, alto, largo) que dibuja el showroom (2026-12-02).

AC (SDK de Kunos: «generic width, height, length») y Content Manager dibujan una caja alrededor del coche con estas
tres dimensiones. Aquí se miden en el KN5 del coche (ejes AC: X ancho, Y alto, Z largo): extensión de todas las mallas
salvo las del volante y la cabina (``STEER_``/``COCKPIT_``), que no cambian la envolvente. La física de AC usa
``[EXPLICIT_INERTIA]`` cuando existe (la caja solo se dibuja); sin validar la posición exacta en el showroom.
"""

from __future__ import annotations

from pathlib import Path

from src.ac.kn5_inspect import read_kn5

EXCLUDE = ("STEER_", "COCKPIT_")


def measure(kn5_path: Path) -> tuple[float, float, float]:
    """(ancho, alto, largo) en metros de la envolvente del modelo."""
    kn5 = read_kn5(kn5_path)
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    for n in kn5.nodes:
        if n.type != 2 or not n.vertices:
            continue
        names, node = [n.name], n
        while node.parent >= 0:
            node = kn5.nodes[node.parent]
            names.append(node.name)
        if any(t in x for x in names for t in EXCLUDE):
            continue
        for v in kn5.mesh_world_vertices(n):
            for i in range(3):
                lo[i] = min(lo[i], v[i])
                hi[i] = max(hi[i], v[i])
    if lo[0] == float("inf"):
        raise ValueError("el KN5 no tiene mallas")
    return tuple(hi[i] - lo[i] for i in range(3))  # type: ignore[return-value]


def line(dims: tuple[float, float, float]) -> str:
    w, h, ln = dims
    return (
        f"INERTIA={w:.3f}, {h:.3f}, {ln:.3f}\t\t; caja de inercia: ancho, alto, largo "
        "medidos en el modelo (beam2ac)"
    )
