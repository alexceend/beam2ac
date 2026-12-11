"""Flexbodies de la configuración activa y su transformación a coordenadas BeamNG.

Fila de ``flexbodies``: ``["mesh", ["grupo", …], [nonFlexMaterials], {"pos", "rot",
"scale"}]``. Transformación de un vértice ``v`` del DAE (en unidades del archivo):

    p = pos + Rx(rot.x) · Ry(rot.y) · Rz(rot.z) · diag(scale) · (unit · v)

* ``unit`` = ``<unit meter>`` del DAE (0,01 en la muestra: centímetros).
* Ángulos en grados, rotaciones activas con la regla de la mano derecha, orden
  de matrices X·Y·Z (Z se aplica primero al vértice).

Estado [confirmado con la muestra; docs/research/mallas.md §2]: de las 12
combinaciones de orden/signo, solo esta alinea el eje de las 4 mallas de
neumático con el eje de rueda definido por los nodos (error < 0,06°; las demás
2–4°). Es coherente además con la caja de la carrocería frente a los nodos
``CarBody`` (2–3 cm) y con las pinzas abrazando el disco.

No soportado (``UnsupportedGeometry``): flexbody sin ``pos``/``rot``/``scale``
(valores por defecto de BeamNG no verificados), escalas no positivas (espejos:
no aparecen en la muestra), y piezas con flexbodies cuyo
``nodeOffset``/``nodeMove`` efectivo no es 0 (no se sabe si BeamNG lo aplica a
la malla).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from src import lenient
from src.extract.nodes import UnsupportedGeometry
from src.jbeam import (
    ExpressionError,
    ResolvedConfig,
    TableFormatError,
    evaluate,
    parse_table,
)

Vec3 = tuple[float, float, float]
Matrix4 = tuple[tuple[float, float, float, float], ...]  # fila a fila


@dataclass(frozen=True)
class Flexbody:
    part: str
    mesh: str
    groups: tuple[str, ...]
    pos: Vec3
    rot_deg: Vec3
    scale: Vec3


def _vec(raw: Any, variables, what: str, default: float = 0.0) -> Vec3:
    if not isinstance(raw, dict) or set(raw) - {"x", "y", "z"} or len(raw) != 3:
        raise UnsupportedGeometry(f"{what}: se esperaba {{x, y, z}}, no {raw!r}")
    out = []
    for axis in "xyz":
        value = evaluate(raw[axis], variables)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            if not lenient.enabled():
                raise UnsupportedGeometry(f"{what}.{axis} no numérico: {value!r}")
            lenient.note(
                "flexbody_value",
                what,
                f"{axis} no numérico: {value!r}",
                f"se usa {default} (valor neutro)",
            )
            value = default
        out.append(float(value))
    return tuple(out)  # type: ignore[return-value]


def collect_flexbodies(resolved: ResolvedConfig) -> list[Flexbody]:
    variables = resolved.variable_values()
    out = []
    for active in resolved.active:
        section = active.part.data.get("flexbodies")
        if section is None:
            continue
        rows = parse_table(section).rows
        if not rows:
            continue
        offset = active.node_offset or {}
        move = active.slot_options.get("nodeMove") or {}
        shift = [0.0, 0.0, 0.0]
        for raw in (offset, move):
            vals = {k: evaluate(v, variables) for k, v in raw.items()}
            if any(v not in (0, 0.0, None) for v in vals.values()):
                if not lenient.enabled():
                    raise UnsupportedGeometry(
                        f"'{active.name}': flexbodies bajo nodeOffset/nodeMove ≠ 0 "
                        "(no verificado si se aplica a la malla)"
                    )
                for i, axis in enumerate("xyz"):
                    v = vals.get(axis)
                    shift[i] += v if isinstance(v, (int, float)) else 0.0
                lenient.note(
                    "flexbody_offset",
                    active.name,
                    f"flexbodies bajo nodeOffset/nodeMove {vals}: no verificado",
                    "se suma el desplazamiento a la posición de la malla",
                )
        for row in rows:
            mesh = row.get("mesh")
            opts = row.inline
            where = f"'{active.name}' flexbody {mesh!r}"
            if not isinstance(mesh, str):
                raise UnsupportedGeometry(f"{where}: nombre de malla inválido")
            # BeamNG: pos/rot/scale opcionales (0, 0, 1) en la fila del flexbody
            z0 = {"x": 0, "y": 0, "z": 0}
            opts = {"pos": z0, "rot": z0, "scale": {"x": 1, "y": 1, "z": 1}, **opts}
            groups = row.get("[group]:") or []
            if isinstance(groups, str):
                groups = [groups]
            scale = _vec(opts["scale"], variables, f"{where}.scale", 1.0)
            if lenient.enabled() and any(c == 0 for c in scale):
                lenient.note(
                    "flexbody_hidden",
                    active.name,
                    f"{mesh!r}: escala {scale} (malla oculta en BeamNG)",
                    "el flexbody se omite",
                )
                continue
            if any(c <= 0 for c in scale):
                if not lenient.enabled() or any(c == 0 for c in scale):
                    raise UnsupportedGeometry(
                        f"{where}: escala no positiva {scale} (espejo no soportado)"
                    )
                lenient.note(
                    "flexbody_mirror",
                    active.name,
                    f"{mesh!r}: escala negativa {scale} (espejo no soportado)",
                    "se usa el valor absoluto (la malla no queda espejada)",
                )
                scale = tuple(abs(c) for c in scale)
            out.append(
                Flexbody(
                    part=active.name,
                    mesh=mesh,
                    groups=tuple(groups),
                    pos=tuple(
                        a + b
                        for a, b in zip(
                            _vec(opts["pos"], variables, f"{where}.pos"), shift
                        )
                    ),
                    rot_deg=_vec(opts["rot"], variables, f"{where}.rot"),
                    scale=scale,
                )
            )
    return out


@dataclass(frozen=True)
class SteeringProp:
    """Malla del volante que algunas exportaciones colocan como ``prop`` (``func`` «steering»), no como flexbody."""

    part: str
    mesh: str
    ref: str
    x_node: str
    y_node: str
    supported: bool  # sin giro ni traslación base (lo único verificado)


# volante y agujas del cuadro (estas quedan en reposo: su giro no se anima)
PROP_FUNCS = ("steering", "wheelspeed", "rpm", "fuel", "temp")


def collect_steering_props(resolved: ResolvedConfig) -> list[SteeringProp]:
    variables = resolved.variable_values()

    def zero(v: Any) -> bool:
        try:
            return v is None or (
                isinstance(v, dict)
                and all(evaluate(c, variables) in (0, 0.0) for c in v.values())
            )
        except ExpressionError:
            return False

    out = []
    for active in resolved.active:
        section = active.part.data.get("props")
        if section is None:
            continue
        try:
            rows = parse_table(section).rows
        except TableFormatError:
            continue  # «props» ilegible: no aporta volante, pero no impide el modelo
        for row in rows:
            if row.get("func") not in PROP_FUNCS:
                continue
            ids = [row.get(k) for k in ("mesh", "idRef:", "idX:", "idY:")]
            if not all(isinstance(i, str) for i in ids):
                continue
            base = ("baseRotation", "translation", "baseTranslation")
            plain = all(zero(row.inline.get(k, row.get(k))) for k in base)
            out.append(SteeringProp(active.name, *ids, supported=plain))
    return out


def prop_matrix(
    ref: Vec3, x_node: Vec3, y_node: Vec3, node_matrix, unit_meter: float
) -> Matrix4 | None:
    """Matriz de DAE a coordenadas BeamNG de un prop, o ``None`` si sus ejes no son perpendiculares.

        p = ref + [X | Z×X | Z] · (M_nodo · v) · unit,   X = unit(idX − idRef), Z = unit(idY − idRef)

    ``M_nodo`` = matriz del nodo del DAE (puede llevar escala: 1,956 en el eje Y del Ibiza). Verificado contra la
    exportación del mismo coche con el volante como flexbody (error máximo 0,09 mm).
    """

    def axis(to: Vec3) -> list[float]:
        d = [to[i] - ref[i] for i in range(3)]
        n = math.hypot(*d)
        return [c / n for c in d] if n > 1e-6 else [0.0, 0.0, 0.0]

    x, z = axis(x_node), axis(y_node)
    if abs(sum(a * b for a, b in zip(x, z))) > 1e-3 or not any(x) or not any(z):
        return None
    y = [
        z[1] * x[2] - z[2] * x[1],
        z[2] * x[0] - z[0] * x[2],
        z[0] * x[1] - z[1] * x[0],
    ]
    m = node_matrix or (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
    rows = []
    for i in range(3):
        frame = (x[i], y[i], z[i])
        row = [
            unit_meter * sum(frame[k] * m[4 * k + j] for k in range(3))
            for j in range(4)
        ]
        row[3] += ref[i]  # la traslación del nodo va en unidades del DAE
        rows.append(tuple(row))
    rows.append((0.0, 0.0, 0.0, 1.0))
    return tuple(rows)  # type: ignore[return-value]


def _mm(a, b):
    return [
        [sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)
    ]


def rotation_xyz(rot_deg: Vec3) -> list[list[float]]:
    """R = Rx · Ry · Rz (grados, mano derecha)."""
    x, y, z = (math.radians(a) for a in rot_deg)
    cx, sx, cy, sy, cz, sz = (
        math.cos(x),
        math.sin(x),
        math.cos(y),
        math.sin(y),
        math.cos(z),
        math.sin(z),
    )
    rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return _mm(_mm(rx, ry), rz)


def flexbody_matrix(fb: Flexbody, unit_meter: float) -> Matrix4:
    """Matriz 4×4 (fila a fila, columna = vector) de DAE a coordenadas BeamNG (m)."""
    r = rotation_xyz(fb.rot_deg)
    s = [c * unit_meter for c in fb.scale]
    rows = []
    for i in range(3):
        rows.append((r[i][0] * s[0], r[i][1] * s[1], r[i][2] * s[2], fb.pos[i]))
    rows.append((0.0, 0.0, 0.0, 1.0))
    return tuple(rows)  # type: ignore[return-value]


def apply(m: Matrix4, p: Vec3) -> Vec3:
    x, y, z = p[0], p[1], p[2]
    a, b, c = m[0], m[1], m[2]
    return (
        a[0] * x + a[1] * y + a[2] * z + a[3],
        b[0] * x + b[1] * y + b[2] * z + b[3],
        c[0] * x + c[1] * y + c[2] * z + c[3],
    )
