"""Scripts nuevos que el usuario ha aceptado como equivalentes a uno conocido, tras probar un coche en el juego.

``catalog/script_equivalences.jsonl`` es de SOLO AÑADIR (como las decisiones del catálogo): una línea por script, y
para retirar una aceptación se añade otra con ``status: revoked`` y ``supersedes``. Solo guarda huellas, nunca el
código de Automation. Guía: ``knowledge_base/md/09_Mantenimiento_de_versiones.md``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.attrs.store import REPO_CATALOG, _writable

PATH = REPO_CATALOG / "script_equivalences.jsonl"


class EquivalenceError(ValueError):
    pass


def entries(path: Path | None = None) -> list[dict[str, Any]]:
    path = path or PATH
    if not path.is_file():
        return []
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise EquivalenceError(f"{path.name}:{n}: {exc}") from None
    return out


def active(path: Path | None = None) -> dict[str, dict[str, Any]]:
    """sha256 aceptado → su entrada vigente."""
    all_ = entries(path)
    gone = {e.get("supersedes") for e in all_ if e.get("supersedes")}
    return {
        e["sha256"]: e
        for e in all_
        if e["id"] not in gone and e.get("status") == "accepted"
    }


def _append(entry: dict[str, Any], path: Path) -> None:
    try:
        target = _writable(path)
        with open(target, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    except (OSError, ValueError) as exc:
        raise EquivalenceError(
            f"no se puede escribir en el catálogo ({exc}). Usa «Convertir de todos modos» en cada proyecto."
        ) from None


def accept(
    record: dict[str, Any], date: str, path: Path | None = None
) -> dict[str, Any]:
    """``record``: ``sha256``, ``file``, ``as`` (sha conocido o "" = ignorar el script), ``fingerprint``,
    ``exporter_version``, ``evidence``."""
    path = path or PATH
    if record["sha256"] in active(path):
        raise EquivalenceError("ese script ya está aceptado")
    entry = {
        **record,
        "id": f"alias-{record['sha256'][:16]}-{len(entries(path)) + 1}",
        "date": date,
        "author": "usuario (asistente de versiones)",
        "status": "accepted",
        "supersedes": "",
    }
    _append(entry, path)
    return entry


def revoke(entry_id: str, date: str, path: Path | None = None) -> dict[str, Any]:
    path = path or PATH
    old = next((e for e in active(path).values() if e["id"] == entry_id), None)
    if old is None:
        raise EquivalenceError(f"no hay ninguna aceptación vigente {entry_id!r}")
    entry = {
        "id": f"{entry_id}-revoked",
        "sha256": old["sha256"],
        "file": old["file"],
        "date": date,
        "author": "usuario (asistente de versiones)",
        "status": "revoked",
        "supersedes": entry_id,
    }
    _append(entry, path)
    return entry


def check(known: set[str], path: Path | None = None) -> None:
    """Cada aceptación vigente debe apuntar a un script conocido (o a ninguno)."""
    for e in active(path).values():
        if e.get("as") and e["as"] not in known:
            raise EquivalenceError(
                f"{e['id']}: apunta a un script desconocido {str(e['as'])[:12]}"
            )
