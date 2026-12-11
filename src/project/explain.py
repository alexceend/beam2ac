"""Explicación, por coche, de lo que el modo «mejor esfuerzo» ha aproximado.

Se construye con los datos reales de la exportación (claves estimadas con su fórmula, reglas
aplicadas pese a validaciones fallidas, aproximaciones de lectura del modelo) y se guarda en el
intento como ``aproximaciones.json`` y ``aproximaciones.md``. Las dos vistas de la aplicación
leen el mismo JSON (``Workspace.export_detail``).
"""

from __future__ import annotations

import re
from typing import Any

# (patrón del destino, efecto en AC). La primera que encaje manda.
_IMPACT: list[tuple[str, str]] = [
    (r"power\.lut", "Curva de par: aceleración y velocidad punta del coche."),
    (
        r"engine\.ini/(ENGINE_DATA|COAST_REF)",
        "Inercia, ralentí, corte y freno motor: respuesta del motor al acelerar y al soltar.",
    ),
    (
        r"drivetrain\.ini/GEARS",
        "Relaciones de marcha y grupo final: aceleración por marcha y velocidad máxima.",
    ),
    (
        r"drivetrain\.ini/(TRACTION|AWD|DIFFERENTIAL)",
        "Tracción y diferenciales: salida de curva y reparto de par.",
    ),
    (
        r"drivetrain\.ini/(GEARBOX|CLUTCH)",
        "Embrague y caja: tacto y tiempos de cambio.",
    ),
    (
        r"suspensions\.ini/.*/(SPRING_RATE|BUMP|DAMP|PACKER|ROD|ARB)",
        "Rigidez y amortiguación: balanceo, cabeceo y comportamiento sobre baches.",
    ),
    (
        r"suspensions\.ini/.*/(WB|STRUT)",
        "Geometría de la suspensión: cambios de caída y convergencia al comprimir; es genérica, no la del coche.",
    ),
    (r"suspensions\.ini/", "Reparto de pesos y alturas: equilibrio y balanceo."),
    (
        r"tyres\.ini",
        "Neumático: agarre, rigidez vertical y respuesta; es el de un neumático de calle medio.",
    ),
    (r"brakes\.ini", "Frenos: distancia de frenada y reparto delante/detrás."),
    (
        r"aero\.ini|wing_body",
        "Aerodinámica: resistencia al avance y velocidad punta; sin sustentación ni apoyo.",
    ),
    (r"car\.ini/BASIC/TOTALMASS", "Masa: aceleración, frenada y paso por curva."),
    (
        r"car\.ini/(CONTROLS|EXPLICIT_INERTIA)",
        "Dirección e inercia: sensación del volante y de giro.",
    ),
    (r"car\.ini", "Datos generales del coche."),
]

_KIND_IMPACT: dict[str, str] = {
    "nodeMove": "Una pieza puede quedar desplazada respecto a su posición real (carrocería, suspensión).",
    "flexbody_offset": "La malla de una pieza se desplaza con su nodo sin haberse verificado: puede verse mal colocada.",
    "mesh_missing": "Falta una pieza visual (no existe la malla o su nombre es una expresión): el coche se ve incompleto.",
    "mesh_duplicate": "Mallas con el mismo nombre en varios archivos: se usa la primera.",
    "material_missing": "Material sin definición: se pinta con el material por defecto del KN5 (sin textura ni color propio).",
    "material_failed": "Material que no se pudo leer: queda sin textura.",
    "texture_missing": "Textura no encontrada: color plano del material.",
    "rule_relaxed": "Se usa el valor calculado por una regla de Automation aunque una validación del coche lo contradice o la propuesta no estaba aprobada.",
    "exporter_version": "El coche no es de una versión conocida del exportador: se aplican las reglas de la más parecida.",
    "family": "Pertenencia a la familia de reglas de Automation no demostrada: se aplican igualmente.",
    "axles": "Más de dos ejes: AC solo modela dos; se usan el delantero y el trasero extremos.",
    "wheel_props": "Propiedades de rueda ausentes: se usa un neumático de turismo medio.",
    "slot_filled": "Ranura de rueda vacía: se montó la primera pieza compatible.",
    "nodeWeight": "Masa de nodos por defecto supuesta: la masa total puede variar.",
    "common_materials": "Materiales/mallas tomados de common.zip de BeamNG.",
    "textures_fetched": "Texturas extraídas del coche base o de common.zip.",
}


def impact_of(target: str) -> str:
    for pat, text in _IMPACT:
        if re.search(pat, target, re.I):
            return text
    return "Valor de apoyo; efecto secundario."


def build(
    ctx: dict[str, Any], trace_keys: list[dict[str, Any]], verdict: str
) -> dict[str, Any]:
    estimated = ctx.get("best_effort_filled", {})
    values = ctx.get("best_effort_values", {})
    approx = ctx.get("approximations", [])
    est_rows = [
        {
            "atributo": t,
            "valor": values.get(t, ""),
            "origen": "estimación genérica (no sale del coche)",
            "como_se_calculo": why,
            "impacto": impact_of(t),
        }
        for t, why in estimated.items()
    ]
    relaxed = [
        {
            "atributo": a["where"],
            "detalle": a["detail"],
            "que_se_hizo": a["fallback"],
            "origen": "regla de Automation aplicada sin validar",
            "impacto": _KIND_IMPACT["rule_relaxed"],
        }
        for a in approx
        if a["kind"] == "rule_relaxed"
    ]
    other: dict[str, dict[str, Any]] = {}
    for a in approx:
        if a["kind"] == "rule_relaxed":
            continue
        o = other.setdefault(
            a["kind"],
            {
                "veces": 0,
                "impacto": _KIND_IMPACT.get(
                    a["kind"], "Aproximación en la lectura del modelo."
                ),
                "ejemplos": [],
            },
        )
        o["veces"] += 1
        if len(o["ejemplos"]) < 3:
            o["ejemplos"].append(
                {
                    "donde": a["where"],
                    "detalle": a["detail"],
                    "que_se_hizo": a["fallback"],
                }
            )
    by_epi: dict[str, int] = {}
    for k in trace_keys:
        by_epi[k.get("epistemic", "?")] = by_epi.get(k.get("epistemic", "?"), 0) + 1
    real = [
        {
            "atributo": k["target"],
            "valor": k.get("rendered"),
            "regla": k.get("rule") or k.get("decision"),
            "tipo": k.get("epistemic"),
        }
        for k in trace_keys
        if k.get("source") in ("rule", "decision")
    ]
    ver = next((a for a in approx if a["kind"] == "exporter_version"), None)
    reasons = []
    if ver:
        reasons.append(ver["detail"])
    if est_rows:
        reasons.append(
            f"{len(est_rows)} claves de los INI no se pudieron deducir del coche y se rellenaron con valores genéricos"
        )
    if relaxed:
        reasons.append(
            f"{len(relaxed)} reglas se aplicaron pese a que una validación del coche las contradecía o no estaban aprobadas"
        )
    omitted = sum(
        o["veces"]
        for k, o in other.items()
        if k
        in ("mesh_missing", "material_missing", "material_failed", "texture_missing")
    )
    if omitted:
        reasons.append(f"{omitted} mallas/materiales/texturas omitidos o sustituidos")
    return {
        "veredicto": verdict,
        "por_que_aproximado_no_fiel": reasons
        or [
            "el proyecto se creó en modo mejor esfuerzo: por definición nunca se clasifica como «completo»"
        ],
        "atributos_no_obtenidos_del_origen": est_rows,
        "reglas_aplicadas_sin_validar": relaxed,
        "otras_aproximaciones": other,
        "datos_reales": {
            "claves_resueltas_por_reglas_o_decisiones": len(real),
            "por_tipo_epistemico": by_epi,
            "ejemplos": real[:12],
            "nota": "«confirmado»/«inferido» salen del JBeam con una regla documentada; «requisito_de_formato» es obligatorio de AC; las estimaciones genéricas están arriba.",
        },
    }


def to_markdown(e: dict[str, Any]) -> str:
    L = [
        "# Aproximaciones de esta exportación (modo mejor esfuerzo)",
        "",
        f"Veredicto: **{e['veredicto']}**",
        "",
        "## Por qué `aproximado_no_fiel`",
        "",
    ]
    L += [f"- {r}" for r in e["por_que_aproximado_no_fiel"]]
    L += [
        "",
        "## Atributos que no se pudieron obtener de los archivos originales (valores genéricos)",
        "",
    ]
    L += ["| atributo | valor | cómo se calculó | impacto |", "|---|---|---|---|"]
    L += [
        f"| `{r['atributo']}` | {r['valor']} | {r['como_se_calculo']} | {r['impacto']} |"
        for r in e["atributos_no_obtenidos_del_origen"]
    ] or ["| (ninguno) | | | |"]
    L += ["", "## Reglas aplicadas sin validar", ""]
    L += [
        f"- `{r['atributo']}`: {r['detalle']} → {r['que_se_hizo']}"
        for r in e["reglas_aplicadas_sin_validar"]
    ] or ["- ninguna"]
    L += ["", "## Otras aproximaciones (lectura del coche y del modelo)", ""]
    for k, o in e["otras_aproximaciones"].items():
        L.append(f"- **{k}** ×{o['veces']}: {o['impacto']}")
        for ex in o["ejemplos"]:
            L.append(f"  - {ex['donde']}: {ex['detalle']} → {ex['que_se_hizo']}")
    d = e["datos_reales"]
    L += [
        "",
        "## Datos que sí proceden del coche",
        "",
        f"- Claves resueltas por reglas/decisiones: {d['claves_resueltas_por_reglas_o_decisiones']} ({d['por_tipo_epistemico']})",
        d["nota"],
    ]
    L += [f"- `{x['atributo']}` = {x['valor']} ({x['regla']})" for x in d["ejemplos"]]
    return "\n".join(L) + "\n"
