"""Scripts Lua de un vehículo que no coinciden byte a byte con los conocidos.

El conversor reconoce el código del exportador por su sha256 (``automation.ENGINE_LUA_VERSION`` y
``KNOWN_LUA``). Aquí se compara además por CONTENIDO, con huellas guardadas en ``lua_fingerprints.json``
(solo hashes: el Lua es de terceros y no se versiona; se regeneran con ``tools/make_lua_fingerprints.py``):

* mismo código (solo cambian comentarios o espacios): se trata como el script conocido, sin preguntar;
* código distinto: se queda como está (y bloquea), salvo que el usuario pida en el proyecto usar la versión más
  parecida, **sin verificar**: se sustituye por ella y el coche queda marcado.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from src.importers import script_equivalences

FINGERPRINTS = Path(__file__).resolve().parent / "lua_fingerprints.json"
# a igualdad de parecido se prefiere el camsoEngine del exportador 40340: es la versión con más coches y más reglas
PREFERRED = ("91392d703ac3d54a9c45dfa2fb6ba7ef1f87aa6df6c1e4e95f61a3763f8de8bb",)

_TOKEN = re.compile(
    r"""(?P<comment>--\[(?P<c>=*)\[.*?\](?P=c)\]|--[^\n]*)
      |(?P<string>\[(?P<s>=*)\[.*?\](?P=s)\]|"(?:\\(?:\r\n|.)|[^"\\\n])*"|'(?:\\(?:\r\n|.)|[^'\\\n])*')
      |(?P<word>\w+)
      |(?P<other>\S)""",
    re.S | re.X,
)
_FUNCTION = re.compile(r"^(?:local )?function\b", re.M)


def _tokens(text: str) -> list[str]:
    return [m.group() for m in _TOKEN.finditer(text) if m.lastgroup != "comment"]


def _hash(text: str) -> str:
    return hashlib.sha256("\x00".join(_tokens(text)).encode()).hexdigest()[:16]


def fingerprint(text: str) -> dict[str, Any]:
    """``code``: huella del archivo sin comentarios ni espacios; ``functions``: una por función de primer nivel
    (lo anterior a la primera cuenta como un bloque más)."""
    # los comentarios se quitan antes de trocear: un «function» comentado no abre un bloque
    plain = _TOKEN.sub(lambda m: "" if m.lastgroup == "comment" else m.group(), text)
    cuts = [0, *(m.start() for m in _FUNCTION.finditer(plain)), len(plain)]
    chunks = [plain[a:b] for a, b in zip(cuts, cuts[1:])]
    return {
        "code": _hash(plain),
        "functions": sorted(_hash(c) for c in chunks if c.strip()),
    }


def known() -> dict[str, dict[str, Any]]:
    """sha256 conocido → ``{"name", "code", "functions"}``."""
    return json.loads(FINGERPRINTS.read_text(encoding="utf-8"))


def adapt(
    lua_sha256: dict[str, str],
    texts: dict[str, str],
    allow_unverified: bool = False,
    table: dict[str, dict[str, Any]] | None = None,
    accepted: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, str], dict[str, Any]]:
    """(huellas efectivas, informe). ``lua_sha256``/``texts``: ruta relativa → huella real / contenido.

    El informe lista ``equivalent`` (mismo código), ``unverified`` (código distinto: ``used`` dice si se
    sustituyó) y ``ignored`` (script que no existe en ninguna versión conocida, solo al permitirlo).
    """
    table = known() if table is None else table
    # scripts que el usuario aceptó tras probar un coche (catalog/script_equivalences.jsonl)
    accepted = script_equivalences.active() if accepted is None else accepted
    effective = dict(lua_sha256)
    report: dict[str, Any] = {"equivalent": [], "accepted": [], "unverified": []}
    pending = []
    for rel, digest in sorted(lua_sha256.items()):
        if digest in table or rel not in texts:
            continue
        ok = accepted.get(digest)
        if ok and (not ok.get("as") or ok["as"] in table):
            if ok.get("as"):
                effective[rel] = ok["as"]
            else:  # programa sin equivalente, aceptado como prescindible
                effective.pop(rel)
            report["accepted"].append(
                {"file": rel, "sha256": digest, "as": ok.get("as"), "date": ok["date"]}
            )
            continue
        name = rel.rsplit("/", 1)[-1].removesuffix(".lua")
        mine = fingerprint(texts[rel])
        same = {k: v for k, v in table.items() if v["name"] == name}
        twin = next(
            (k for k, v in sorted(same.items()) if v["code"] == mine["code"]), None
        )
        if twin:
            effective[rel] = twin
            report["equivalent"].append({"file": rel, "sha256": digest, "as": twin})
            continue
        nearest, shared = None, 0
        for k, v in sorted(
            same.items(), key=lambda kv: (kv[0] not in PREFERRED, kv[0])
        ):
            n = len(set(mine["functions"]) & set(v["functions"]))
            if n > shared:
                nearest, shared = k, n
        pending.append(
            {
                "file": rel,
                "sha256": digest,
                "nearest": nearest,
                "changed": len(set(mine["functions"])) - shared,
                "functions": len(set(mine["functions"])),
            }
        )
    for item in pending:
        item["used"] = bool(allow_unverified)
        if allow_unverified:
            if item["nearest"]:
                effective[item["file"]] = item["nearest"]
            else:  # script sin equivalente: no se usa ninguna regla suya
                effective.pop(item["file"])
        report["unverified"].append(item)
    return effective, report
