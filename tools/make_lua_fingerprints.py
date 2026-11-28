"""Regenera ``src/importers/lua_fingerprints.json`` desde las exportaciones locales (solo lectura).

    python tools/make_lua_fingerprints.py [carpeta o zip ...]

Sin argumentos usa ``sample_beamng/``, ``samples_beamng/`` y los mods de BeamNG. Solo guarda huellas de los Lua cuyo
sha256 ya está reconocido en ``src/importers/automation.py``; nunca el código (es de terceros).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.importers import automation  # noqa: E402
from src.importers.lua_equivalence import FINGERPRINTS, fingerprint  # noqa: E402


def lua_files(path: Path) -> Iterator[tuple[str, bytes]]:
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith(".lua"):
                    yield n, z.read(n)
    else:
        for p in sorted(path.rglob("*.lua")):
            yield p.as_posix(), p.read_bytes()


def main(argv: list[str]) -> int:
    sources = [Path(a) for a in argv]
    if not sources:
        mods = (
            Path(os.environ.get("LOCALAPPDATA", ""))
            / "BeamNG/BeamNG.drive/current/mods"
        )
        sources = [
            ROOT / "sample_beamng",
            ROOT / "samples_beamng",
            *sorted(mods.rglob("*.zip")),
        ]
    wanted = set(automation.ENGINE_LUA_VERSION)
    for digests in automation.KNOWN_LUA.values():
        wanted |= digests
    old = json.loads(FINGERPRINTS.read_text("utf-8")) if FINGERPRINTS.is_file() else {}
    found = dict(old)
    for source in sources:
        if not source.exists():
            continue
        for name, data in lua_files(source):
            digest = hashlib.sha256(data).hexdigest()
            if digest in wanted:
                stem = name.rsplit("/", 1)[-1].removesuffix(".lua")
                found[digest] = {
                    "name": stem,
                    **fingerprint(data.decode("utf-8", "replace")),
                }
    FINGERPRINTS.write_text(
        json.dumps(found, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"{len(found)} de {len(wanted)} scripts conocidos; faltan:",
        sorted(d[:12] for d in wanted - set(found)),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
