"""Asistente de versiones de Automation: qué scripts de un proyecto no se reconocen, qué cambia frente al
conocido más parecido y aceptación (o retirada) para todos los coches."""

from __future__ import annotations

import datetime as _dt
import difflib
import hashlib
import json
import os
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from src.importers import automation, lua_equivalence
from src.importers import script_equivalences as SE

# lo que el usuario debe haber comprobado conduciendo antes de aceptar una versión
CHECKS = ("carga", "avanza", "frena", "cambia", "choca", "volante")
DIFF_LINES = 400


def _lua_in(path: Path) -> Iterator[bytes]:
    if path.suffix.lower() == ".zip":
        try:
            with zipfile.ZipFile(path) as z:
                for i in z.infolist():
                    if i.filename.endswith(".lua") and i.file_size < 4 << 20:
                        yield z.read(i)
        except (zipfile.BadZipFile, OSError):
            return
    else:
        for p in path.rglob("*.lua"):
            yield p.read_bytes()


def find_script(sha256: str, sources: list[Path]) -> str | None:
    """Texto del script con esa huella en las exportaciones locales (solo se lee, nunca se guarda)."""
    for source in sources:
        if source.exists():
            for data in _lua_in(source):
                if hashlib.sha256(data).hexdigest() == sha256:
                    return data.decode("utf-8", "replace")
    return None


def local_sources() -> list[Path]:
    from src.safe_paths import PROJECT_ROOT

    custom = os.environ.get("BEAM2AC_BEAMNG_MODS")  # lo pone «Ajustes»
    mods = (
        Path(custom)
        if custom
        else Path(os.environ.get("LOCALAPPDATA", ""))
        / "BeamNG/BeamNG.drive/current/mods"
    )
    return [
        PROJECT_ROOT / "sample_beamng",
        PROJECT_ROOT / "samples_beamng",
        *(sorted(mods.rglob("*.zip")) if mods.is_dir() else []),
    ]


def diff(old: str, new: str) -> str:
    lines = list(
        difflib.unified_diff(
            old.splitlines(), new.splitlines(), "conocido", "nuevo", lineterm="", n=2
        )
    )
    more = len(lines) - DIFF_LINES
    return "\n".join(
        lines[:DIFF_LINES] + ([f"… {more} líneas más"] if more > 0 else [])
    )


def version_name(sha256: str | None) -> str:
    return automation.ENGINE_LUA_VERSION.get(sha256 or "", "")


def read_texts(source_kind: str, path: str) -> dict[str, str]:
    """sha256 → texto de los Lua del origen del proyecto."""
    return {
        hashlib.sha256(d).hexdigest(): d.decode("utf-8", "replace")
        for d in _lua_in(Path(path))
    }


def describe(
    scripts: dict[str, Any], texts: dict[str, str], sources: list[Path]
) -> list[dict[str, Any]]:
    out = []
    for item in scripts.get("unverified", []):
        nearest = item.get("nearest")
        old = find_script(nearest, sources) if nearest else None
        new = texts.get(item["sha256"])
        out.append(
            {
                **item,
                "version": version_name(nearest),
                "diff": diff(old, new) if old is not None and new is not None else None,
            }
        )
    return out


def accept_all(
    scripts: dict[str, Any],
    texts: dict[str, str],
    exporter_version: str,
    evidence: dict[str, Any],
) -> list[dict[str, Any]]:
    """Acepta los scripts «sin verificar» que el proyecto está usando."""
    now = _dt.datetime.now().isoformat(timespec="seconds")
    done = []
    for item in scripts.get("unverified", []):
        if not item.get("used") or item["sha256"] in SE.active():
            continue
        done.append(
            SE.accept(
                {
                    "sha256": item["sha256"],
                    "file": item["file"],
                    "as": item.get("nearest") or "",
                    "fingerprint": lua_equivalence.fingerprint(
                        texts.get(item["sha256"], "")
                    ),
                    "exporter_version": exporter_version,
                    "evidence": evidence,
                },
                now,
            )
        )
    return done


def revoke(entry_id: str) -> dict[str, Any]:
    return SE.revoke(entry_id, _dt.datetime.now().isoformat(timespec="seconds"))


def accepted() -> list[dict[str, Any]]:
    return [
        {k: e.get(k) for k in ("id", "file", "date", "exporter_version")}
        | {"version": version_name(e.get("as"))}
        for e in SE.active().values()
    ]


def exported_unverified(report: Path, scripts: list[str]) -> bool:
    """¿Ese informe es de un coche sin bloqueos hecho con EXACTAMENTE esos scripts (sha256) sin verificar?"""
    if not scripts or not report.is_file():
        return False
    r = json.loads(report.read_text(encoding="utf-8"))
    text = " ".join(
        str(w.get("detail"))
        for w in r.get("warnings", [])
        if w.get("code") == "version.sin_verificar"
    )
    # solo vale si el coche se convirtió con la versión parecida, no si ese script quedó sin sustituir
    return not r.get("errors") and all(
        f"[{s[:16]}] (convertido" in text for s in scripts
    )
