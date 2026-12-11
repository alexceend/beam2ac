"""Modo mejor esfuerzo: prepara un zip de BeamNG para convertirlo (solo lectura del origen).

Genera un zip DERIVADO con un único vehículo (``vehicles/<id>/…``) que el resto del
proyecto lee como cualquier zip, y deja constancia de lo que se hizo:

* un zip con varios vehículos (pack) → se elige uno (el que trae la pieza raíz y más
  configuraciones); ``vehicles/common`` no cuenta;
* un mod que solo AÑADE piezas (sin pieza ``slotType: main``) → se superpone sobre el coche
  base de la instalación de BeamNG (``<id>.zip``), como hace el juego: el mod pisa al base;
* rutas con una carpeta raíz delante de ``vehicles/`` → se recortan.

Del coche base solo se copian los tipos que el conversor lee (JBeam, .pc, JSON, DAE, Lua,
materials.cs); sus texturas no se copian. Nada se escribe fuera de ``output/``.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

from src.safe_paths import PROJECT_ROOT, ensure_safe_output_path, new_output_dir

_VEH = re.compile(r"(?:.*/)?(vehicles/([^/]+)/.*)")
_BASE_SUFFIXES = (".jbeam", ".pc", ".json", ".dae", ".lua", ".cs")
_MAIN = re.compile(rb'"slotType"\s*:\s*"main"')


MAX_ENTRIES = 200_000
MAX_MEMBER = 512 * 1024 * 1024  # un miembro mayor se ignora
MAX_TOTAL = 4 * 1024**3


def _guard(zf: zipfile.ZipFile) -> None:
    """Zip no confiable: tope de entradas y de tamaño total declarado."""
    infos = zf.infolist()
    if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_TOTAL * 4:
        raise ValueError("zip demasiado grande o con demasiadas entradas")


def _read(zf: zipfile.ZipFile, name: str) -> bytes:
    if zf.getinfo(name).file_size > MAX_MEMBER:
        return b""
    return zf.read(name)


def _entries(zf: zipfile.ZipFile) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for n in zf.namelist():
        m = _VEH.match(n)
        if m and not n.endswith("/") and m.group(2) != "common":
            out.setdefault(m.group(2), {})[m.group(1)] = n
    return out


def prepare(
    vehicle_zip: str | Path,
    name: str,
    beamng_vehicles: Path | None = None,
    vehicle_id: str | None = None,
) -> tuple[Path, list[str]]:
    """(zip derivado, notas). ``name``: nombre de la carpeta de trabajo (el del proyecto)."""
    vehicle_zip = Path(vehicle_zip)
    notes: list[str] = []
    with zipfile.ZipFile(vehicle_zip) as zi:
        _guard(zi)
        vehicles = _entries(zi)
        if not vehicles:
            raise ValueError(f"{vehicle_zip.name}: no contiene ningún vehicles/<id>/")

        def has_main(entries: dict[str, str]) -> bool:
            return any(
                rel.endswith(".jbeam") and _MAIN.search(_read(zi, src))
                for rel, src in entries.items()
            )

        def score(vid: str) -> tuple[int, int, int]:
            e = vehicles[vid]
            pcs = sum(r.endswith(".pc") for r in e)
            jb = sum(r.endswith(".jbeam") for r in e)
            return (int(pcs > 0 and jb > 0), int(has_main(e)), pcs)

        if vehicle_id is not None and vehicle_id not in vehicles:
            raise ValueError(
                f"el zip no contiene el vehículo {vehicle_id!r}: {sorted(vehicles)}"
            )
        vid = vehicle_id or max(sorted(vehicles), key=score)
        if len(vehicles) > 1:
            notes.append(
                f"el zip contiene {len(vehicles)} vehículos {sorted(vehicles)}: se convierte '{vid}'"
            )
        files = {rel: _read(zi, src) for rel, src in vehicles[vid].items()}
        # recursos compartidos que el propio mod trae en vehicles/common/…: el proyecto solo
        # lee vehicles/<id>/, así que se reubican debajo (JBeam, mallas y materiales)
        n_common = 0
        for n in zi.namelist():
            m = _VEH.match(n)
            if (
                m
                and m.group(2) == "common"
                and not n.endswith("/")
                and n.lower().endswith((".jbeam", ".dae", ".json", ".lua", ".cs"))
            ):
                rest = m.group(1).split("/", 2)[2]
                files[f"vehicles/{vid}/_modcommon/{rest}"] = _read(zi, n)
                n_common += 1
        # muestras de motor (art/sound): sin ellas el coche se exporta sin sonido
        audio_bytes = 0
        for n in zi.namelist():
            parts = n.replace("\\", "/").split("/")
            low = [x.lower() for x in parts]
            k = next(
                (i for i in range(len(low) - 1) if low[i : i + 2] == ["art", "sound"]),
                None,
            )
            if k is None or n.endswith("/") or ".." in parts:
                continue
            size = zi.getinfo(n).file_size
            if size > MAX_MEMBER or audio_bytes + size > MAX_TOTAL // 4:
                continue
            files["/".join(parts[k:])] = zi.read(n)
            audio_bytes += size
        if audio_bytes:
            notes.append(
                f"{audio_bytes >> 20} MiB de art/sound conservados para el audio"
            )
        if n_common:
            notes.append(
                f"{n_common} archivos del propio mod en vehicles/common reubicados "
                f"bajo vehicles/{vid}/_modcommon"
            )
        mod_has_main = any(
            rel.endswith(".jbeam") and _MAIN.search(b) for rel, b in files.items()
        )
    base_used = None
    if not mod_has_main:
        if beamng_vehicles is None:
            from src.steam_paths import find_game

            root = find_game("BeamNG.drive")
            if root is None:
                raise ValueError("no se encuentra la instalación de BeamNG.drive")
            beamng_vehicles = root / "content" / "vehicles"
        base = Path(beamng_vehicles) / f"{vid}.zip"
        if not base.is_file():
            raise ValueError(
                f"'{vid}' no trae pieza raíz (slotType 'main') y el coche base "
                f"{vid}.zip no está en la instalación de BeamNG: no hay con qué completarlo"
            )
        merged: dict[str, bytes] = {}
        with zipfile.ZipFile(base) as zb:
            _guard(zb)
            for n in zb.namelist():
                m = _VEH.match(n)
                if (
                    m
                    and m.group(2) == vid
                    and not n.endswith("/")
                    and n.lower().endswith(_BASE_SUFFIXES)
                ):
                    merged[m.group(1)] = _read(zb, n)
        merged.update(files)  # el mod pisa al coche base
        files = merged
        base_used = base.name
        notes.append(
            f"sin pieza raíz propia: se superpone sobre el coche base {base.name} de BeamNG "
            "(el mod pisa al original; texturas del base no copiadas)"
        )
    out_dir = new_output_dir(PROJECT_ROOT / "output" / "_derived_sources" / name)
    out = ensure_safe_output_path(out_dir / f"{vid}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        for rel, data in sorted(files.items()):
            zo.writestr(rel, data)
    notes.append(
        f"zip derivado con un solo vehículo: {out.name}"
        + (f" + base {base_used}" if base_used else "")
    )
    return out, notes
