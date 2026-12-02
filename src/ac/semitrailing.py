"""Brazos semitirados (Automation «Semi Trailing Arm»): plantilla de ``[REAR]`` de AC (2026-12-02).

AC no tiene suspensión de brazo semitirado y el ajuste DWB del conversor no la representa. El autor aportó una
plantilla de ``suspensions.ini [REAR]`` que la aproxima como ``STRUT`` con el brazo inferior pivotando 0,45 m por delante
de la rueda (coordenadas relativas al centro de rueda, ejes AC como el resto de ``[REAR]``). Es una DECISIÓN DE DISEÑO del
autor, sin medir contra BeamNG ni probar en el juego: los puntos son fijos, no salen de la geometría del coche.

Qué cambia: ``TYPE=STRUT`` y los siete puntos de la plantilla; se retiran los puntos de DWB (``WBCAR_TOP_*``,
``WBTYRE_TOP``). Se conservan ``TRACK``, ``BASEY``, muelle, amortiguadores, topes y ``HUB_MASS`` (en rueda): el puntal de
la plantilla es vertical (``STRUT_CAR → STRUT_TYRE`` solo en Y), así que su relación de palanca es 1 y no hay que
reescalar rigidez ni recorrido como en un puntal inclinado.
"""

from __future__ import annotations

from src.ac.gearbox_templates import set_ini_keys

TEMPLATE_REAR: dict[str, str] = {
    "TYPE": "STRUT",
    "STRUT_CAR": "0.130, 0.20, 0.018",
    "STRUT_TYRE": "0.130, -0.08, 0.018",
    "WBCAR_BOTTOM_FRONT": "0.130, -0.08, 0.450",
    "WBCAR_BOTTOM_REAR": "0.380, -0.08, 0.450",
    "WBTYRE_BOTTOM": "0.090, -0.08, 0.0",
    "WBCAR_STEER": "1.125, -0.08, 0.450",
    "WBTYRE_STEER": "0.141, -0.08, 0.450",
}
DWB_ONLY = ("WBCAR_TOP_FRONT", "WBCAR_TOP_REAR", "WBTYRE_TOP")


def is_semitrailing(label: str | None) -> bool:
    """«… Semi Trailing Arm Rear Suspension» (nombre de la pieza de suspensión de Automation)."""
    norm = "".join(c for c in (label or "").lower() if c.isalnum())
    return "semitrailing" in norm


def apply(susp_text: str) -> str:
    """``suspensions.ini`` con ``[REAR]`` según la plantilla; ``ValueError`` si no hay sección ``[REAR]``."""
    lines = susp_text.splitlines()
    heads = [i for i, x in enumerate(lines) if x.strip().upper() == "[REAR]"]
    if not heads:
        raise ValueError("suspensions.ini sin [REAR]")
    start = heads[0]
    end = next(
        (i for i in range(start + 1, len(lines)) if lines[i].strip().startswith("[")),
        len(lines),
    )
    keep = [
        x
        for i, x in enumerate(lines)
        if not (
            start < i < end
            and x.split("=", 1)[0].strip().upper() in DWB_ONLY
            and "=" in x
        )
    ]
    return set_ini_keys("\n".join(keep), "REAR", TEMPLATE_REAR)
