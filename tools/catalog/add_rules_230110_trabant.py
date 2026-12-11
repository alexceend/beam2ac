"""Reglas del exportador 230110 que faltaban tras las réplicas del Trabant (2026-12-11).

    python tools/catalog/add_rules_230110_trabant.py [--dry-run]

NO volver a ejecutar tras escribir (reglas inmutables; ya omite las existentes). Añade, provisionales y sin validar en AC:
  * ``dt.traction_230110``: FWD/RWD (clon de ``dt.traction@3``, que cubre solo 38022/40340);
  * ``eng.power_lut_combustion_na_230110``: ``power.lut`` de un combustionEngine ASPIRADO (la regla de 200409 exige
    ``forced_induction``); misma transformación, ``forced_induction = False``;
  * ``aero.*_cefaero_230110``: el aero de los 230110 con Lua ``cefaero`` (clon de ``*_cefaero_40340``; las de
    230110 existentes son de ``triangles``).
Evidencia: ``docs/research/exportador_230110_2026-12-10.md`` (8 réplicas del Trabant; sin medidas de banco).
"""

from __future__ import annotations

import argparse
import copy
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.attrs import schema as S  # noqa: E402
from src.attrs.store import REPO_CATALOG, Catalog, write_rule  # noqa: E402
from tools.rules_panel import VERSION, current_rules  # noqa: E402

NEW = "230110"
DOC = "docs/research/exportador_230110_2026-12-10.md"
AUTHOR = "claude (exportador 230110, réplicas del Trabant)"


def _clone(d: dict, new_id: str, why: str, **cond_override) -> S.Rule:
    old = f"{d['id']}@{d['version']}"
    d = copy.deepcopy(d)
    for c in d.get("conditions", []) + d.get("scope", {}).get("conditions", []):
        if c["fact"] == VERSION:
            c["op"], c["value"] = "in", [NEW]
        for fact, value in cond_override.items():
            if c["fact"].endswith("." + fact):
                c["value"] = value
    d.update(
        id=new_id,
        version=1,
        supersedes="",
        status="provisional",
        validations=[],
        notes=f"clon para {NEW}: {why}",
    )
    d["assumptions"] = list(d.get("assumptions", [])) + [
        f"clon de {old}: sin validar en el exportador {NEW}"
    ]
    d["evidence"] = list(d.get("evidence", [])) + [
        {"type": "report", "path": DOC, "locator": "", "sha256": "", "note": ""}
    ]
    d["history"] = [
        {
            "date": date.today().isoformat(),
            "author": AUTHOR,
            "action": "create",
            "reason": f"clon de {old} para {NEW}: {why}; sin validar",
            "status_from": "",
            "status_to": "provisional",
        }
    ]
    return S.from_dict(d)


def plan() -> list[S.Rule]:
    have = {p.stem for p in (REPO_CATALOG / "rules").glob("*.json")}
    cur = {f"{d['id']}@{d['version']}": d for d in current_rules()}
    out: list[S.Rule] = []

    def add(src: str, new_id: str, why: str, **ov) -> None:
        if f"{new_id}@1" not in have:
            out.append(_clone(cur[src], new_id, why, **ov))

    add("dt.traction@3", "dt.traction_230110", "FWD/RWD")
    add(
        "eng.power_lut_combustion_230110@1",
        "eng.power_lut_combustion_na_230110",
        "motor aspirado",
        forced_induction=False,
    )
    for key, d in sorted(cur.items()):
        if d["id"].endswith("_cefaero_40340"):
            add(key, d["id"].replace("_40340", "_230110"), "aero cefaero")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    rules = plan()
    print(f"{len(rules)} reglas")
    if not dry:
        for r in rules:
            write_rule(REPO_CATALOG, r)
        Catalog.load(REPO_CATALOG)
    return 0


if __name__ == "__main__":
    sys.exit(main())
