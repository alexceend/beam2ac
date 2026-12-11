"""Registra un exportador de Automation nuevo y clona a él las reglas de una versión «donante».

    python tools/catalog/clone_exporter_version.py DONANTE NUEVA [--dry-run]

Ej.: ``… 230110 180714``. Hace tres cosas, todas de solo añadir:
  1. añade NUEVA a ``catalog/families.json`` (familia ``automation_export``) y a ``KNOWN_EXPORTER_VERSIONS``;
  2. clona cada regla vigente cuyo ámbito de versión incluye el DONANTE a ``<id>_NUEVA@1`` (provisional,
     ámbito ``["NUEVA"]``, misma transformación; supuesto «clon de …: sin validar en NUEVA»);
  3. no toca nada que ya exista (se puede repetir sin efecto).
El donante se elige por la FIRMA DE CÓDIGO (mismo ``camsoEngine.lua``/``cefaero``, mismo tipo de motor), nunca
por el número de versión. Una regla clonada es una hipótesis: cada coche exportado conserva ``provisional``.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.attrs import schema as S  # noqa: E402
from src.attrs.store import REPO_CATALOG, Catalog, write_rule  # noqa: E402
from tools.rules_panel import VERSION, _versions_of, current_rules  # noqa: E402

AUTHOR = "claude (versiones nuevas del exportador, cobertura provisional)"
FAMILIES = REPO_CATALOG / "families.json"
IMPORTER = ROOT / "src" / "importers" / "automation.py"


def register(new: str, dry: bool) -> None:
    """Añade ``new`` a families.json y a KNOWN_EXPORTER_VERSIONS (si falta)."""
    text = FAMILIES.read_text("utf-8")
    doc = json.loads(text)
    done = False
    for fam in doc["families"] if isinstance(doc, dict) and "families" in doc else doc:
        for c in fam.get("membership", []):
            if c.get("fact") == VERSION and c.get("op") == "in":
                if new not in c["value"]:
                    c["value"].append(new)
                done = True
    if not done:
        raise SystemExit("families.json: no encuentro la condición de versión")
    src = IMPORTER.read_text("utf-8")
    m = re.search(r"KNOWN_EXPORTER_VERSIONS: tuple\[str, \.\.\.\] = \(([^)]*)\)", src)
    known = re.findall(r'"([^"]+)"', m.group(1))
    if dry:
        return
    FAMILIES.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", "utf-8")
    if new not in known:
        tup = ", ".join(f'"{v}"' for v in known + [new])
        src = src.replace(m.group(0), f"KNOWN_EXPORTER_VERSIONS: tuple[str, ...] = ({tup})")
        IMPORTER.write_text(src, "utf-8")


def plan(donor: str, new: str) -> list[S.Rule]:
    have = {p.stem for p in (REPO_CATALOG / "rules").glob("*.json")}
    out = []
    for d in current_rules():
        if donor not in (_versions_of(d) or []):
            continue
        new_id = (
            d["id"].replace(f"_{donor}", f"_{new}")
            if f"_{donor}" in d["id"]
            else f"{d['id']}_{new}"
        )
        if f"{new_id}@1" in have:
            continue
        old = f"{d['id']}@{d['version']}"
        d = copy.deepcopy(d)
        for c in d.get("conditions", []) + d.get("scope", {}).get("conditions", []):
            if c["fact"] == VERSION:
                c["op"], c["value"] = "in", [new]
        d.update(
            id=new_id,
            version=1,
            supersedes="",
            status="provisional",
            validations=[],
            notes=f"clon para {new}",
        )
        d["assumptions"] = list(d.get("assumptions", [])) + [
            f"clon de {old}: sin validar en el exportador {new}"
        ]
        d["history"] = [
            {
                "date": date.today().isoformat(),
                "author": AUTHOR,
                "action": "create",
                "reason": f"clon de {old} para el exportador {new}, sin validar",
                "status_from": "",
                "status_to": "provisional",
            }
        ]
        out.append(S.from_dict(d))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("donor")
    ap.add_argument("new")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    rules = plan(a.donor, a.new)
    print(f"{len(rules)} reglas {a.donor} -> {a.new}")
    register(a.new, a.dry_run)
    if not a.dry_run:
        for r in rules:
            write_rule(REPO_CATALOG, r)
        Catalog.load(REPO_CATALOG)
    return 0


if __name__ == "__main__":
    sys.exit(main())
