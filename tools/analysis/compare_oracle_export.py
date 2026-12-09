"""Compara los INI de dos exportaciones del MISMO coche: la de beam2ac y la de un exportador que lee los
datos del coche dentro de Automation (p. ej. Auto-AC-Exporter, GPL-3.0, github.com/djadania/Auto-AC-Exporter).

    python tools/analysis/compare_oracle_export.py --ours <carpeta_coche_beam2ac> --oracle <carpeta_coche_oraculo> \
        --out output/<nueva>

Solo lectura de las dos carpetas. Cada diferencia por encima de la tolerancia apunta a una regla del catalogo
que revisar; NO dice cual de los dos acierta (el oraculo tambien tiene supuestos: p. ej. ``power.lut`` en rueda).
Claves comparadas: tabla ``KEYS`` (una a una). La informacion de las dos carpetas es la unica entrada.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.ac.car_validate import ac_get_float, read_ini_ac  # noqa: E402

# (archivo, seccion, clave, tolerancia relativa)
KEYS: list[tuple[str, str, str, float]] = [
    ("engine.ini", "ENGINE_DATA", "LIMITER", 0.02),
    ("engine.ini", "ENGINE_DATA", "MINIMUM", 0.15),
    ("car.ini", "BASIC", "TOTALMASS", 0.03),
    ("drivetrain.ini", "GEARS", "COUNT", 0.0),
    ("drivetrain.ini", "GEARS", "GEAR_R", 0.02),
    ("drivetrain.ini", "GEARS", "FINAL", 0.02),
    ("suspensions.ini", "BASIC", "WHEELBASE", 0.02),
    ("suspensions.ini", "BASIC", "CG_LOCATION", 0.05),
    ("suspensions.ini", "FRONT", "TRACK", 0.02),
    ("suspensions.ini", "REAR", "TRACK", 0.02),
    ("tyres.ini", "FRONT", "RADIUS", 0.03),
    ("tyres.ini", "REAR", "RADIUS", 0.03),
]
# CLAUDE.md: no se escribe en ellas (safe_paths no las cubre)
IMMUTABLE = {
    "research_automation_exe",
    "experimental_g3_tyres",
    "referencias_protegidas",
}
MAX_GEARS = 12  # GEAR_1..GEAR_n se leen hasta COUNT; tope para un archivo corrupto


def _num(path: Path, sec: str, key: str) -> float | None:
    if not path.is_file():
        return None
    f = ac_get_float(read_ini_ac(path), sec, key)
    return f.value if f.status == "número" else None


def power_peak(path: Path) -> tuple[float, float] | None:
    """(rpm, valor) del maximo de un ``power.lut`` (filas ``rpm|valor``)."""
    best: tuple[float, float] | None = None
    if not path.is_file():
        return None
    for line in path.read_text("utf-8", errors="replace").splitlines():
        a, sep, b = line.split(";")[0].partition("|")
        try:
            row = (float(a), float(b))
        except ValueError:
            continue
        if (
            sep
            and math.isfinite(row[0])
            and math.isfinite(row[1])
            and (best is None or row[1] > best[1])
        ):
            best = row
    return best


def _row(
    name: str, ours: float | None, ref: float | None, tol: float
) -> dict[str, Any]:
    if ours is None or ref is None:
        state = "falta_en_beam2ac" if ours is None else "falta_en_oraculo"
        return {"key": name, "ours": ours, "oracle": ref, "status": state}
    err = abs(ours - ref) / max(abs(ref), 1e-9)
    return {
        "key": name,
        "ours": ours,
        "oracle": ref,
        "rel_error": round(err, 5),
        "tolerance": tol,
        "status": "igual" if err <= tol else "diferente",
    }


def compare(ours: Path, oracle: Path) -> dict[str, Any]:
    rows = []
    for fname, sec, key, tol in KEYS:
        rows.append(
            _row(
                f"{fname}:{sec}.{key}",
                _num(ours / "data" / fname, sec, key),
                _num(oracle / "data" / fname, sec, key),
                tol,
            )
        )
    count = _num(oracle / "data" / "drivetrain.ini", "GEARS", "COUNT")
    for i in range(1, min(int(count or 0), MAX_GEARS) + 1):
        rows.append(
            _row(
                f"drivetrain.ini:GEARS.GEAR_{i}",
                _num(ours / "data" / "drivetrain.ini", "GEARS", f"GEAR_{i}"),
                _num(oracle / "data" / "drivetrain.ini", "GEARS", f"GEAR_{i}"),
                0.02,
            )
        )
    a, b = power_peak(ours / "data" / "power.lut"), power_peak(
        oracle / "data" / "power.lut"
    )
    rows.append(_row("power.lut:peak_rpm", a and a[0], b and b[0], 0.05))
    rows.append(_row("power.lut:peak_value", a and a[1], b and b[1], 0.05))
    diff = [r for r in rows if r["status"] != "igual"]
    return {"rows": rows, "different": len(diff), "total": len(rows)}


def to_markdown(rep: dict[str, Any]) -> str:
    out = [
        "# Comparacion con un exportador de referencia",
        "",
        f"{rep['different']} de {rep['total']} claves fuera de tolerancia.",
        "",
        "| clave | beam2ac | oraculo | error rel. | estado |",
        "|---|---|---|---|---|",
    ]
    for r in rep["rows"]:
        out.append(
            f"| {r['key']} | {r['ours']} | {r['oracle']} | {r.get('rel_error', '')} | {r['status']} |"
        )
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ours", type=Path, required=True)
    ap.add_argument("--oracle", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    from src.safe_paths import ProtectedPathError, new_output_dir

    if any(p in IMMUTABLE for p in args.out.resolve().parts):
        print(
            f"--out dentro de una carpeta inmutable ({sorted(IMMUTABLE)})",
            file=sys.stderr,
        )
        return 2
    rep = compare(args.ours, args.oracle)
    try:
        out = new_output_dir(args.out)
    except ProtectedPathError as exc:
        print(exc, file=sys.stderr)
        return 2
    (out / "oracle_comparison.json").write_text(json.dumps(rep, indent=1), "utf-8")
    (out / "oracle_comparison.md").write_text(to_markdown(rep), "utf-8")
    print(f"{rep['different']}/{rep['total']} fuera de tolerancia -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
