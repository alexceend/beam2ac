"""Modo mejor esfuerzo: elige la configuración (.pc) de un zip que mejor se resuelve.

Un mod con decenas de configuraciones suele traer algunas que citan piezas de otros mods
o que no existen; elegir la primera por orden alfabético puede dar un coche sin ruedas.
Se resuelven todas contra el mismo índice de piezas y se elige la de menos piezas
ausentes (y, a igualdad, la que activa más piezas). Solo lectura.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src import lenient


def best_config(
    vehicle_zip: str | Path, common_zip: str | Path | None
) -> tuple[str, str]:
    """(nombre del .pc elegido, motivo)."""
    from src.jbeam import ZipMember, ZipSource, load_pc, resolve, vehicle_dirs_in_zip
    from src.pipeline.physics_preview import load_vehicle_zip

    vehicle_zip = Path(vehicle_zip)
    prefix = vehicle_dirs_in_zip(vehicle_zip)[0]
    names = sorted(m.name for m in ZipSource(vehicle_zip, prefix).members(".pc"))
    if len(names) == 1:
        return names[0], "única configuración"
    with lenient.session(True):
        vs = load_vehicle_zip(vehicle_zip, common_zip, names[0])
        scored: list[tuple[tuple[int, int], str, Any]] = []
        for n in names:
            try:
                r = resolve(vs.index, load_pc(ZipMember(vehicle_zip, prefix + n)))
                scored.append(((len(r.missing), -len(r.active)), n, r))
            except Exception:  # noqa: BLE001 - una config rota no impide elegir otra
                continue
        if not scored:
            return names[0], "ninguna se resuelve: se toma la primera"
        scored.sort(key=lambda t: t[0])
        # entre las mejores resueltas, la primera con ≥ 4 ruedas montadas (un coche, no
        # media carrocería ni un eje suelto); si ninguna, la que más ruedas tiene
        best_wheels = (-1, 0)
        for key, n, r in scored[:16]:
            try:
                from src.extract.nodes import collect_nodes
                from src.extract.wheels import collect_wheels

                count = len(collect_wheels(r, collect_nodes(r)))
            except Exception:  # noqa: BLE001
                count = 0
            if count >= 4:
                return n, (
                    f"{-key[1]} piezas activas, {key[0]} ausentes, {count} ruedas "
                    f"(de {len(names)} configuraciones)"
                )
            if count > best_wheels[0]:
                best_wheels = (count, scored.index((key, n, r)))
        key, n, r = scored[max(best_wheels[1], 0)]
    return n, (
        f"{-key[1]} piezas activas, {key[0]} ausentes, {max(best_wheels[0], 0)} ruedas "
        f"(ninguna con 4; de {len(names)} configuraciones)"
    )
