"""Lectura mínima de archivos COLLADA (.dae), solo biblioteca estándar.

Lee lo necesario para validar transformaciones: unidad, eje vertical,
nodos de escena (nombre → geometría, matriz) y posiciones de vértices de cada
geometría. No lee normales, UV ni materiales (eso lo lee ``src.mesh.pure_kn5``).
"""

from __future__ import annotations

import io
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from src import lenient
from src.jbeam.sources import ZipMember

Vec3 = tuple[float, float, float]


class DaeError(ValueError):
    """El DAE no tiene la estructura esperada."""


@dataclass
class DaeGeometry:
    id: str
    name: str | None
    positions: list[Vec3]  # en unidades del archivo
    nonfinite: dict[str, int] = field(default_factory=dict)  # fuente -> nº NaN/inf
    # G2.18: índices de posición usados por alguna cara (``<p>`` de ``triangles``,
    # ``polylist`` o ``polygons``, entrada VERTEX); ``None`` si no hay primitivas.
    # Un vértice suelto no llega al KN5 (el escritor solo exporta caras).
    face_vertices: frozenset[int] | None = None


@dataclass
class DaeNode:
    name: str
    geometry_url: str | None
    matrix: tuple[float, ...] | None  # 16 valores, fila a fila, tal cual


@dataclass
class DaeFile:
    path: Path | ZipMember
    unit_meter: float
    up_axis: str
    geometries: dict[str, DaeGeometry] = field(default_factory=dict)
    nodes: dict[str, DaeNode] = field(default_factory=dict)

    def geometry_for_node(self, node_name: str) -> DaeGeometry:
        node = self.nodes.get(node_name)
        if node is None or not node.geometry_url:
            raise DaeError(f"{self.path.name}: no hay nodo con geometría '{node_name}'")
        gid = node.geometry_url.lstrip("#")
        if gid not in self.geometries:
            raise DaeError(f"{self.path.name}: geometría '{gid}' inexistente")
        return self.geometries[gid]


IDENTITY = (1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def read_dae(path: str | Path | ZipMember) -> DaeFile:
    """Lee un DAE de una carpeta o de dentro de un zip (``ZipMember``, en memoria y en
    solo lectura: el zip no se extrae ni se modifica)."""
    if isinstance(path, ZipMember):
        tree = ET.parse(io.BytesIO(path.read_bytes()))
    else:
        path = Path(path)
        tree = ET.parse(path)
    root = tree.getroot()
    unit_meter, up_axis = 1.0, "Y_UP"  # valores por defecto de COLLADA
    for el in root.iter():
        tag = _local(el.tag)
        if tag == "unit" and "meter" in el.attrib:
            unit_meter = float(el.attrib["meter"])
        elif tag == "up_axis" and el.text:
            up_axis = el.text.strip()
    dae = DaeFile(path, unit_meter, up_axis)

    for geom in root.iter():
        if _local(geom.tag) != "geometry":
            continue
        gid = geom.attrib.get("id")
        sources = {}
        nonfinite = {}
        position_source = None
        face_vertices: set[int] | None = None
        for el in geom.iter():
            tag = _local(el.tag)
            if tag in ("triangles", "polylist", "polygons"):
                inputs = [c for c in el if _local(c.tag) == "input"]
                voff = [
                    int(c.attrib.get("offset", 0))
                    for c in inputs
                    if c.attrib.get("semantic") == "VERTEX"
                ]
                if voff:
                    stride = max(int(c.attrib.get("offset", 0)) for c in inputs) + 1
                    face_vertices = face_vertices or set()
                    for c in el:
                        if _local(c.tag) == "p" and c.text:
                            idx = c.text.split()
                            face_vertices.update(map(int, idx[voff[0] :: stride]))
            if tag == "source":
                arr = next((c for c in el if _local(c.tag) == "float_array"), None)
                if arr is not None and arr.text:
                    sources[el.attrib.get("id")] = arr.text
                    low = arr.text.lower()
                    if "nan" in low or "inf" in low:  # casi nunca: evita contar
                        nonfinite[el.attrib.get("id")] = sum(
                            1 for tok in low.split() if "nan" in tok or "inf" in tok
                        )
            elif tag == "vertices":
                for inp in el:
                    if (
                        _local(inp.tag) == "input"
                        and inp.attrib.get("semantic") == "POSITION"
                    ):
                        position_source = inp.attrib.get("source", "").lstrip("#")
        if gid is None or position_source not in sources:
            if lenient.enabled():
                lenient.note(
                    "dae_empty_geometry",
                    path.name,
                    f"geometría {gid!r} sin posiciones",
                    "se ignora (una malla que la use se omite)",
                )
                continue
            raise DaeError(f"{path.name}: geometría {gid!r} sin posiciones")
        if position_source in nonfinite:
            if lenient.enabled():
                lenient.note(
                    "dae_nonfinite",
                    path.name,
                    f"{gid}: posiciones con NaN/inf",
                    "se ignora la geometría (una malla que la use se omite)",
                )
                continue
            raise DaeError(f"{path.name}: {gid}: posiciones con NaN/inf")
        values = list(map(float, sources[position_source].split()))
        if len(values) % 3:
            raise DaeError(f"{path.name}: {gid}: posiciones no múltiplo de 3")
        pts = [tuple(values[i : i + 3]) for i in range(0, len(values), 3)]
        dae.geometries[gid] = DaeGeometry(
            gid,
            geom.attrib.get("name"),
            pts,  # type: ignore[arg-type]
            nonfinite,
            frozenset(face_vertices) if face_vertices is not None else None,
        )

    for node in root.iter():
        if _local(node.tag) != "node":
            continue
        name = node.attrib.get("name") or node.attrib.get("id")
        url = matrix = None
        for child in node:
            tag = _local(child.tag)
            if tag == "instance_geometry":
                url = child.attrib.get("url")
            elif tag == "matrix" and child.text:
                matrix = tuple(float(v) for v in child.text.split())
            elif tag in ("translate", "rotate", "scale") and child.text:
                # COLLADA: transformaciones en orden de aparicion, M = M1 * M2 * ...
                matrix = _compose(matrix, _elementary(tag, child.text.split()))
        if name:
            if name in dae.nodes:
                if lenient.enabled():
                    lenient.note(
                        "dae_duplicate_node",
                        path.name,
                        f"nodo repetido '{name}'",
                        "se conserva el primero",
                    )
                    continue
                raise DaeError(f"{path.name}: nodo repetido '{name}'")
            dae.nodes[name] = DaeNode(name, url, matrix)
    return dae


def _elementary(tag: str, v: list[str]) -> tuple[float, ...]:
    """Matriz 4x4 (fila a fila) de un <translate>/<rotate>/<scale> de COLLADA
    (rotate = eje x y z + angulo en grados, Rodrigues)."""
    import math

    f = [float(x) for x in v]
    if tag == "translate" and len(f) == 3:
        return (1, 0, 0, f[0], 0, 1, 0, f[1], 0, 0, 1, f[2], 0, 0, 0, 1)
    if tag == "scale" and len(f) == 3:
        return (f[0], 0, 0, 0, 0, f[1], 0, 0, 0, 0, f[2], 0, 0, 0, 0, 1)
    if tag == "rotate" and len(f) == 4:
        n = math.sqrt(f[0] ** 2 + f[1] ** 2 + f[2] ** 2) or 1.0
        x, y, z = f[0] / n, f[1] / n, f[2] / n
        a = math.radians(f[3])
        c, s_, t = math.cos(a), math.sin(a), 1 - math.cos(a)
        return (
            t * x * x + c, t * x * y - s_ * z, t * x * z + s_ * y, 0,
            t * x * y + s_ * z, t * y * y + c, t * y * z - s_ * x, 0,
            t * x * z - s_ * y, t * y * z + s_ * x, t * z * z + c, 0,
            0, 0, 0, 1,
        )  # fmt: skip
    raise DaeError(f"<{tag}> con {len(f)} valores")


def _compose(a: tuple[float, ...] | None, b: tuple[float, ...]) -> tuple[float, ...]:
    if a is None:
        return b
    return tuple(
        sum(a[4 * i + k] * b[4 * k + j] for k in range(4))
        for i in range(4)
        for j in range(4)
    )


def bounds(points: list[Vec3]) -> tuple[Vec3, Vec3]:
    if not points:
        raise DaeError("sin puntos")
    columns = [[p[i] for p in points] for i in range(3)]  # listas: más rápido
    lo = tuple(map(min, columns))
    hi = tuple(map(max, columns))
    return lo, hi  # type: ignore[return-value]


def material_names(path: str | Path | ZipMember) -> frozenset[str]:
    """Nombres (``name``, o ``id`` si falta) de ``library_materials``: los que se
    dan a los materiales del KN5, antes de recortarlos a 63 bytes (G2.24)."""
    if isinstance(path, ZipMember):
        tree = ET.parse(io.BytesIO(path.read_bytes()))
    else:
        tree = ET.parse(Path(path))
    out = set()
    for el in tree.getroot().iter():
        if _local(el.tag) == "material":
            name = el.attrib.get("name") or el.attrib.get("id")
            if name:
                out.add(name)
    return frozenset(out)
