"""Clona al exportador 230110 las reglas vigentes del 200409 que el panel de reglas no copia (2026-12-10).

    python tools/catalog/clone_rules_to_230110_rest.py [--dry-run]

NO volver a ejecutar tras escribir (reglas inmutables). Complementa ``tools/rules_panel.plan_clone`` (que clona
las que llevan el sufijo ``_200409`` y solo ese exportador): aquí van las de varios exportadores (``in [200409,
40340, 38022]``) y las de id sin sufijo (``eng.limiter_combustion``…). Cada clon ``<id>_230110@1`` es idéntico salvo
el ámbito (``["230110"]``), el estado (``provisional``) y un supuesto: sin validar en el exportador 230110.
Se omiten las reglas LSD de la tracción total (sin veredicto de AC para 230110).
Evidencia: ``docs/research/exportador_230110_2026-12-10.md`` (exportación de réplicas del Trabant; sin medidas de banco).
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
from tools.rules_panel import VERSION, _versions_of, current_rules  # noqa: E402

BASE, NEW = "200409", "230110"
DOC = "docs/research/exportador_230110_2026-12-10.md"
AUTHOR = "claude (exportador 230110, cobertura provisional)"


def plan() -> list[S.Rule]:
    have = {p.stem for p in (REPO_CATALOG / "rules").glob("*.json")}
    out = []
    for d in current_rules():
        if BASE not in (_versions_of(d) or []):
            continue
        # LSD en tracción total: solo con veredicto de AC por versión (tests/test_g221_lsd.py); 230110 no lo tiene
        if d["id"].startswith("dt.awd_") and "_lsd" in d["id"]:
            continue
        new_id = (
            d["id"].replace(f"_{BASE}", f"_{NEW}")
            if f"_{BASE}" in d["id"]
            else f"{d['id']}_{NEW}"
        )
        if f"{new_id}@1" in have:
            continue
        old = f"{d['id']}@{d['version']}"
        d = copy.deepcopy(d)
        for c in d.get("conditions", []) + d.get("scope", {}).get("conditions", []):
            if c["fact"] == VERSION:
                c["op"], c["value"] = "in", [NEW]
        d.update(
            id=new_id,
            version=1,
            supersedes="",
            status="provisional",
            validations=[],
            notes=f"clon para {NEW}",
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
                "reason": f"clon de {old} para el exportador {NEW}, sin validar",
                "status_from": "",
                "status_to": "provisional",
            }
        ]
        out.append(S.from_dict(d))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true")
    rules = plan()
    print(f"{len(rules)} reglas")
    if not ap.parse_args().dry_run:
        for r in rules:
            write_rule(REPO_CATALOG, r)
        Catalog.load(REPO_CATALOG)
    return 0


if __name__ == "__main__":
    sys.exit(main())
