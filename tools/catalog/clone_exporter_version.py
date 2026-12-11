"""Registra un exportador de Automation nuevo y clona a él las reglas de una versión «donante».

    python tools/catalog/clone_exporter_version.py DONANTE[,DONANTE2…] NUEVA [--dry-run]

Ej.: ``… 230110,200409,40340,38022 180714`` (varios donantes: el segundo solo aporta lo que el primero no cubre). Hace tres cosas, todas de solo añadir:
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
        src = src.replace(
            m.group(0), f"KNOWN_EXPORTER_VERSIONS: tuple[str, ...] = ({tup})"
        )
        IMPORTER.write_text(src, "utf-8")


def _logical(rule_id: str, versions: list[str]) -> str:
    """Id sin el sufijo de versión (``susp.x_200409`` → ``susp.x``)."""
    for v in sorted(versions, key=len, reverse=True):
        if rule_id.endswith(f"_{v}"):
            return rule_id[: -len(v) - 1]
    return rule_id


def _key(d: dict, versions: list[str]) -> str:
    """Identidad lógica de una regla: id sin versión + condiciones sin la de versión."""
    conds = [
        (c["fact"], c["op"], c["value"])
        for c in d.get("conditions", []) + d.get("scope", {}).get("conditions", [])
        if c["fact"] != VERSION
    ]
    return json.dumps([_logical(d["id"], versions), conds], sort_keys=True, default=str)


def plan(donors: list[str], new: str) -> list[S.Rule]:
    """Reglas a clonar. ``donors`` por prioridad: de otro donante solo entra lo que el anterior no cubre
    (misma identidad lógica = mismo id sin versión + mismas condiciones salvo la versión).
    """
    have = {p.stem for p in (REPO_CATALOG / "rules").glob("*.json")}
    cur = current_rules()
    seen = {_key(d, [new]) for d in cur if (_versions_of(d) or []) == [new]}
    out = []
    for donor in donors:
        for d in cur:
            vs = _versions_of(d) or []
            if donor not in vs:
                continue
            # LSD de tracción total: solo con veredicto de AC por versión (tests/test_g221_lsd.py)
            if d["id"].startswith("dt.awd_") and "_lsd" in d["id"]:
                continue
            k = _key(d, vs)
            if k in seen:
                continue
            seen.add(k)
            base = _logical(d["id"], vs)
            new_id = f"{base}_{new}"
            if f"{new_id}@1" in have:
                new_id = f"{base}_{new}_from{donor}"
            if f"{new_id}@1" in have:
                continue
            have.add(f"{new_id}@1")
            out.append(_clone(d, new_id, donor, new))
    out += _fitted_siblings(cur, out, new, have)
    out += _locked_center_siblings(cur, out, new, have)
    return out


_LINK = re.compile(r"^ir\.suspension\.axles\.(front|rear)\.linkage$")
_EQUIV = ["dwb_5link", "dwb_equivalent"]


def _fitted_siblings(
    cur: list[dict], cloned: list[S.Rule], new: str, have: set[str]
) -> list[S.Rule]:
    """Para cada regla de ``new`` con linkage ``dwb_5link/dwb_equivalent`` crea la gemela ``dwb_fitted``.

    Precedente: ``susp.*_fitted_38022/40340`` son copias exactas (misma transformación y entradas) de las
    de ``dwb_5link/dwb_equivalent`` con otra condición de ``linkage``: los puntos de chasis AJUSTADOS son
    equivalentes, no los anclajes físicos (``src/extract/linkage.py``, ``dwb_fitted``). Una regla de
    esas solo se crea si el eje trasero/delantero de algún coche lo necesita; aquí se crean para ambos ejes.
    """
    rules = [d for d in cur if (_versions_of(d) or []) == [new]] + [
        S.to_dict(r) for r in cloned
    ]
    seen = {_key(d, [new]) for d in rules}
    out = []
    for d in rules:
        conds = d.get("conditions", [])
        if not any(
            _LINK.match(c["fact"]) and c["op"] == "in" and c["value"] == _EQUIV
            for c in conds
        ):
            continue
        d2 = copy.deepcopy(d)
        for c in d2["conditions"]:
            if _LINK.match(c["fact"]):
                c["value"] = ["dwb_fitted"]
        base = _logical(d["id"], [new])
        d2["id"] = f"{base}_fitted"
        if _key(d2, [new]) in seen:
            continue
        seen.add(_key(d2, [new]))
        new_id = f"{base}_fitted_{new}"
        if f"{new_id}@1" in have:
            continue
        have.add(f"{new_id}@1")
        out.append(_clone(d2, new_id, f"{new}+dwb_fitted", new))
    return out


_CENTER = "ir.drivetrain.differentials.center.kind"
_DEVICE = "ir.engine.device_type"


def _locked_center_siblings(
    cur: list[dict], cloned: list[S.Rule], new: str, have: set[str]
) -> list[S.Rule]:
    """Diferenciales delantero/trasero VISCOSOS con el central BLOQUEADO (``center.kind == locked``).

    Las reglas ``dt.awd_{front,rear}_diff_*_viscous_*`` (40340 + camsoEngine) piden ``center.kind == viscous``, pero
    lo que calculan solo depende del diferencial delantero/trasero (``viscous: sin término dependiente del par``,
    precarga desde el par viscoso del propio diferencial): el central no entra en sus entradas. Se crea la gemela
    para ``center.kind == locked`` y para cualquier motor (camsoEngine o combustionEngine). El central bloqueado
    ya lo cubren ``dt.awd_center_diff_*_lockc_*``.
    """
    rules = [d for d in cur if (_versions_of(d) or []) == [new]] + [
        S.to_dict(r) for r in cloned
    ]
    seen = {_key(d, [new]) for d in rules}
    out = []
    for d in rules:
        if not d["id"].startswith(("dt.awd_front_diff_", "dt.awd_rear_diff_")):
            continue
        conds = d.get("conditions", [])
        if not any(c["fact"] == _CENTER and c["value"] == "viscous" for c in conds):
            continue
        d2 = copy.deepcopy(d)
        for c in d2["conditions"]:
            if c["fact"] == _CENTER:
                c["value"] = "locked"
            if c["fact"] == _DEVICE:
                c["op"], c["value"] = "in", ["camsoEngine", "combustionEngine"]
        base = _logical(d["id"], [new])
        d2["id"] = f"{base}_lockedcenter"
        if _key(d2, [new]) in seen:
            continue
        seen.add(_key(d2, [new]))
        new_id = f"{base}_lockedcenter_{new}"
        if f"{new_id}@1" in have:
            continue
        have.add(f"{new_id}@1")
        out.append(_clone(d2, new_id, f"{new}+center_locked", new))
    return out


def _clone(d: dict, new_id: str, donor: str, new: str) -> S.Rule:
    old = f"{d['id']}@{d['version']}"
    if donor.endswith("+dwb_fitted"):
        old = f"{old} (linkage dwb_fitted)"
    if donor.endswith("+center_locked"):
        old = f"{old} (diferencial central bloqueado, cualquier motor)"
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
    return S.from_dict(d)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("donors", help="donantes por prioridad, separados por comas")
    ap.add_argument("new")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    rules = plan(a.donors.split(","), a.new)
    print(f"{len(rules)} reglas {a.donors} -> {a.new}")
    register(a.new, a.dry_run)
    if not a.dry_run:
        for r in rules:
            write_rule(REPO_CATALOG, r)
        Catalog.load(REPO_CATALOG)
    return 0


if __name__ == "__main__":
    sys.exit(main())
