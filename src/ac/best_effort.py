"""Modo «mejor esfuerzo»: completa con valores GENÉRICOS lo que ninguna regla resuelve.

Solo se usa con ``Project.best_effort`` (ver ``src/lenient.py``). Todo lo que se escribe aquí
es una ESTIMACIÓN con fórmulas de ingeniería elementales sobre lo medido en el coche (masa,
distancia entre ejes, vías, radio de rueda, curva de par del JBeam...), NO una
correspondencia demostrada entre BeamNG y AC. Cada clave rellenada se devuelve en
``Filled`` para que el exportador la marque en el informe y baje el veredicto a
``aproximado_no_fiel``. Nunca sustituye una clave que la cadena normal ya resolvió.

Fórmulas (todas hipótesis de diseño, sin medir en AC):

* muelle: frecuencia de la masa suspendida por rueda, k = (2π·f)²·m_s (f = 1,20 Hz delante,
  1,35 Hz detrás), m_s = (reparto del eje · (masa − 4·masa no suspendida)) / 2;
* amortiguador: c = 2·ζ·√(k·m_s), ζ = 0,25 en compresión lenta y 0,45 en extensión lenta,
  rápida = 50 % de la lenta;
* barra estabilizadora: 20 000 / 10 000 N·m escaladas con la masa / 1200 kg;
* geometría: doble trapecio genérico con brazos de 0,35-0,5 m alrededor de la rueda
  (coordenadas relativas al centro de la rueda, como los coches de Kunos);
* aerodinámica: un solo ala «BODY» de resistencia, área frontal ≈ 0,84·vía·(2·h_cdg), Cd 0,32;
* frenos: par máximo total = masa · 1,0 g · radio de rueda · 1,1 (frenada de ~1 g) repartido
  por ``FRONT_SHARE`` = fracción de peso delantera + 0,1.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from src.ac.gearbox_templates import read_ini, set_ini_keys

G = 9.81


@dataclass
class Filled:
    target: str  # p. ej. ac:suspensions.ini/FRONT/SPRING_RATE
    value: str
    why: str


@dataclass
class Result:
    texts: dict[str, str]
    filled: list[Filled] = field(default_factory=list)
    new_files: set[str] = field(default_factory=set)


def _f(facts: dict[str, Any], *ids: str, default: float | None = None) -> float | None:
    for i in ids:
        v = (facts.get(i) or {}).get("value")
        if (
            isinstance(v, (int, float))
            and not isinstance(v, bool)
            and math.isfinite(v)
            and v > 0
        ):
            return float(v)
    return default


def _pos(v: Any, default: float) -> float:
    """Número finito > 0 o el valor por defecto (entradas de fuentes no confiables)."""
    return (
        float(v)
        if isinstance(v, (int, float))
        and not isinstance(v, bool)
        and math.isfinite(v)
        and v > 0
        else default
    )


def _fmt(v: float) -> str:
    return f"{v:.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.4g}"


class _Writer:
    """Escribe solo las claves que faltan y anota cada una."""

    def __init__(self, texts: dict[str, str]) -> None:
        self.res = Result(dict(texts))

    def has(self, fname: str, section: str, key: str) -> bool:
        return (section.upper(), key.upper()) in read_ini(self.res.texts.get(fname, ""))

    def put(self, fname: str, section: str, key: str, value: Any, why: str) -> None:
        if self.has(fname, section, key):
            return
        if fname not in self.res.texts:
            self.res.new_files.add(fname)
        text = self.res.texts.get(fname, "; completado por beam2ac (mejor esfuerzo)\n")
        v = value if isinstance(value, str) else _fmt(float(value))
        self.res.texts[fname] = set_ini_keys(text, section, {key: v})
        self.res.filled.append(Filled(f"ac:{fname}/{section}/{key}", v, why))

    def raw(self, fname: str, text: str, why: str) -> None:
        if fname in self.res.texts:
            return
        self.res.texts[fname] = text
        self.res.new_files.add(fname)
        self.res.filled.append(Filled(f"ac:{fname}", "(archivo)", why))


# --- lectura genérica del tren motriz (se llama desde la etapa physics) ----------------


def read_generic_powertrain(pv: Any) -> dict[str, Any]:
    """Curva de par, marchas y relación final de cualquier coche de BeamNG, leídas del
    JBeam resuelto sin exigir la estructura de Automation. Cada campo es opcional."""
    out: dict[str, Any] = {"engine": None, "gearbox": None, "final": None}
    r = getattr(pv, "resolved", None)
    if r is None:
        return out
    from src.jbeam import evaluate
    from src.jbeam.unify import unify_dict_section

    var = r.variable_values()
    devices: list[tuple[str, str]] = []  # (tipo, nombre)
    for a in r.active:
        sec = a.part.data.get("powertrain")
        if not isinstance(sec, list):
            continue
        for row in sec[1:]:
            if isinstance(row, list) and len(row) >= 2 and isinstance(row[0], str):
                devices.append((row[0], str(row[1])))
    eng = next(
        (n for t, n in devices if t in ("combustionEngine", "camsoEngine")), None
    )
    try:
        ce = getattr(pv, "combustion_engine", None)
        if ce is not None:
            out["engine"] = {
                "idle_rpm": ce.idle_rpm,
                "max_rpm": ce.max_rpm,
                "inertia": ce.inertia,
                "curve": [[int(x), float(y)] for x, y in ce.net_curve],
                "source": "combustionEngine (src.extract.engine_combustion)",
            }
        elif eng:
            m = unify_dict_section(r, eng)
            tq = evaluate(m.get("torque"), var) if "torque" in m else None
            pts = [
                [float(p[0]), float(p[1])]
                for p in (tq or [])[1:]
                if isinstance(p, list) and len(p) >= 2
            ]
            if pts:
                out["engine"] = {
                    "idle_rpm": float(evaluate(m.get("idleRPM", 800), var)),
                    "max_rpm": float(evaluate(m.get("maxRPM", 6500), var)),
                    "inertia": float(evaluate(m.get("inertia", 0.2), var)),
                    "curve": pts,
                    "source": f"{eng}.torque (tabla del JBeam, sin fusiones)",
                }
    except Exception as exc:  # noqa: BLE001 - es opcional
        out["engine_error"] = f"{type(exc).__name__}: {exc}"
    try:
        gb = next(
            (
                n
                for t, n in devices
                if t
                in (
                    "manualGearbox",
                    "sequentialGearbox",
                    "automaticGearbox",
                    "dctGearbox",
                    "cvtGearbox",
                )
            ),
            None,
        )
        if gb:
            kind = next(t for t, n in devices if n == gb)
            m = unify_dict_section(r, gb)
            ratios = evaluate(m.get("gearRatios"), var) if "gearRatios" in m else None
            if isinstance(ratios, list) and len(ratios) >= 3:
                nums = [float(x) for x in ratios if isinstance(x, (int, float))]
                rev = next((x for x in nums if x < 0), None)
                fwd = [x for x in nums if x > 0]
                out["gearbox"] = {"kind": kind, "reverse": rev, "forward": fwd}
    except Exception as exc:  # noqa: BLE001
        out["gearbox_error"] = f"{type(exc).__name__}: {exc}"
    try:
        finals = []
        for t, n in devices:
            if t == "differential":
                m = unify_dict_section(r, n)
                if "gearRatio" in m:
                    finals.append(float(evaluate(m.get("gearRatio"), var)))
        if finals:
            out["final"] = finals[0]
    except Exception as exc:  # noqa: BLE001
        out["final_error"] = f"{type(exc).__name__}: {exc}"
    out["driven_layout_hint"] = [t for t, _ in devices]
    return out


# --- relleno ------------------------------------------------------------------------


def _synth_curve(power_kw: float | None, torque: float | None, idle: float, lim: float):
    """Curva de par genérica (parábola con pico a ~60 % del corte) escalada al par o
    potencia declarados; solo si el JBeam no trae curva."""
    peak_rpm = 0.6 * lim
    tmax = torque or (power_kw or 90.0) * 1000 / (0.85 * lim * 2 * math.pi / 60)
    pts = []
    for rpm in range(0, int(lim) + 250, 250):
        x = (rpm - peak_rpm) / max(peak_rpm, 1.0)
        pts.append((rpm, max(0.0, tmax * (1 - 0.65 * x * x))))
    return pts


def fill(
    texts: dict[str, str],
    facts: dict[str, Any],
    gp: dict[str, Any] | None,
    wanted: set[str] | None = None,
) -> Result:
    """Completa ``texts`` (nombre de archivo -> texto). ``wanted``: destinos que siguen
    sin resolver (``ac:archivo/SECCIÓN/CLAVE``); ``None`` = todo lo que falte."""
    w = _Writer(texts)
    gp = gp or {}
    mass = _f(facts, "ir.mass.total", "bng.mass.total", default=1300.0) or 1300.0
    wb = _f(facts, "ir.dimensions.wheelbase", default=2.6) or 2.6
    tr_f = _f(facts, "ir.dimensions.track_front", default=1.5) or 1.5
    tr_r = _f(facts, "ir.dimensions.track_rear", default=tr_f) or tr_f
    cog_h = _f(facts, "ir.dimensions.cog_height", default=0.5) or 0.5
    ffrac = _f(facts, "ir.dimensions.front_axle_fraction", default=0.5) or 0.5
    # AC espera la fracción del peso en el eje DELANTERO (CG_LOCATION)
    ffrac = min(max(ffrac, 0.3), 0.7)
    r_f = _f(facts, "ir.tyres.axles.front.radius", default=0.32) or 0.32
    r_r = _f(facts, "ir.tyres.axles.rear.radius", default=r_f) or r_f
    unspr_f = _f(
        facts, "ir.suspension.axles.front.unsprung_mass_per_wheel", default=45.0
    )
    unspr_r = _f(
        facts, "ir.suspension.axles.rear.unsprung_mass_per_wheel", default=45.0
    )

    # ---- motor -------------------------------------------------------------------
    eng = gp.get("engine")
    idle = _pos((eng or {}).get("idle_rpm"), 0) or _f(
        facts, "ir.engine.idle_speed", default=850.0
    )
    lim = _f(facts, "ir.engine.speed_ceiling") or _pos(
        (eng or {}).get("max_rpm"), 6500.0
    )
    if "power.lut" not in w.res.texts:
        curve = (eng or {}).get("curve")
        why = (eng or {}).get("source") or ""
        if not curve:
            curve = _synth_curve(
                _f(facts, "ir.declared.power", "bng.info.power"),
                _f(facts, "ir.declared.torque", "bng.info.torque"),
                idle,
                lim,
            )
            why = "curva genérica escalada al par/potencia declarados (sin tabla en el JBeam)"
        curve = sorted(
            {
                int(round(r)): float(t)
                for r, t in curve
                if _pos(r + 1, 0) and math.isfinite(t) and t >= 0
            }.items()
        )
        curve = [(r, t) for r, t in curve if r <= lim + 500] or curve
        w.raw(
            "power.lut",
            "\n".join(f"{r}|{t:.2f}" for r, t in curve) + "\n",
            f"mejor esfuerzo: {why}",
        )
    w.put("engine.ini", "HEADER", "VERSION", 1, "formato")
    w.put("engine.ini", "HEADER", "POWER_CURVE", "power.lut", "formato")
    w.put("engine.ini", "HEADER", "COAST_CURVE", "FROM_COAST_REF", "formato")
    w.put(
        "engine.ini",
        "ENGINE_DATA",
        "INERTIA",
        _pos((eng or {}).get("inertia"), 0)
        or _f(facts, "ir.engine.inertia", default=0.2),
        "inercia del motor del JBeam, o 0,2 kg·m² si no hay",
    )
    w.put("engine.ini", "ENGINE_DATA", "LIMITER", lim, "corte de revoluciones")
    w.put("engine.ini", "ENGINE_DATA", "MINIMUM", idle, "ralentí")
    w.put("engine.ini", "ENGINE_DATA", "LIMITER_HZ", 30, "valor típico")
    w.put("engine.ini", "ENGINE_DATA", "ALTITUDE_SENSITIVITY", 0.1, "valor típico")
    w.put("engine.ini", "COAST_REF", "RPM", lim, "ensayo de retención genérico")
    w.put(
        "engine.ini",
        "COAST_REF",
        "TORQUE",
        0.12 * max([t for _, t in (eng or {}).get("curve") or [(0, 150.0)]]),
        "12 % del par máximo",
    )
    w.put("engine.ini", "COAST_REF", "NON_LINEARITY", 0, "lineal")

    # ---- transmisión -------------------------------------------------------------
    layout = str(
        (
            facts.get("ir.declared.drivetrain")
            or facts.get("bng.info.drivetrain")
            or {}
        ).get("value", "")
    ).upper()
    cur = read_ini(w.res.texts.get("drivetrain.ini", "")).get(("TRACTION", "TYPE"))
    if cur:  # lo que ya decidieron las reglas manda
        layout = cur.upper()
    if layout not in ("FWD", "RWD", "AWD"):
        layout = (
            "AWD" if layout in ("4WD", "AWD", "4X4") else "RWD" if layout else "RWD"
        )
    w.put("drivetrain.ini", "HEADER", "VERSION", 3, "formato")
    w.put(
        "drivetrain.ini",
        "TRACTION",
        "TYPE",
        layout,
        f"tracción '{layout}' (ficha del coche; RWD si no la declara)",
    )
    gb = gp.get("gearbox") or {}
    fwd = gb.get("forward") or [3.6, 2.2, 1.5, 1.1, 0.9, 0.75]
    final = _pos(gp.get("final"), 0)
    if not final:
        # relación final para ~ 95 % del corte a la velocidad máxima declarada (o 200 km/h)
        vmax = _f(facts, "ir.declared.top_speed", default=200 / 3.6) or 200 / 3.6
        rwheel = r_r
        final = (0.95 * lim * 2 * math.pi / 60 * rwheel) / (vmax * fwd[-1])
        final = min(max(final, 2.2), 5.5)
        final_why = "calculada para alcanzar la velocidad máxima declarada con el corte"
    else:
        final_why = "diferencial del JBeam"
    try:  # si las reglas ya fijaron COUNT, las marchas que falten se extienden hasta él
        n_have = int(
            float(
                read_ini(w.res.texts.get("drivetrain.ini", "")).get(
                    ("GEARS", "COUNT"), 0
                )
            )
        )
    except ValueError:
        n_have = 0
    while n_have > len(fwd):
        fwd = fwd + [round(fwd[-1] * 0.85, 3)]
    w.put(
        "drivetrain.ini", "GEARS", "COUNT", len(fwd), "marchas del JBeam o 6 genéricas"
    )
    rev = gb.get("reverse") or -(fwd[0] * 1.2)
    w.put("drivetrain.ini", "GEARS", "GEAR_R", rev, "marcha atrás del JBeam o 1,2·1.ª")
    for i, g in enumerate(fwd, 1):
        w.put("drivetrain.ini", "GEARS", f"GEAR_{i}", g, "relación del JBeam")
    w.put("drivetrain.ini", "GEARS", "FINAL", final, final_why)
    w.put("drivetrain.ini", "GEARBOX", "INERTIA", 0.02, "caja genérica")
    w.put("drivetrain.ini", "DIFFERENTIAL", "POWER", 0.35, "autoblocante genérico")
    w.put("drivetrain.ini", "DIFFERENTIAL", "COAST", 0.15, "autoblocante genérico")
    w.put("drivetrain.ini", "DIFFERENTIAL", "PRELOAD", 20, "autoblocante genérico")
    if layout == "AWD":
        for k, v in (
            ("FRONT_SHARE", 0.4),
            ("CENTRE_DIFF_POWER", 0.2),
            ("CENTRE_DIFF_COAST", 0.1),
            ("CENTRE_DIFF_PRELOAD", 20),
            ("FRONT_DIFF_POWER", 0.2),
            ("FRONT_DIFF_COAST", 0.1),
            ("FRONT_DIFF_PRELOAD", 20),
            ("REAR_DIFF_POWER", 0.3),
            ("REAR_DIFF_COAST", 0.1),
            ("REAR_DIFF_PRELOAD", 20),
        ):
            w.put("drivetrain.ini", "AWD", k, v, "reparto genérico de tracción total")

    # ---- suspensión --------------------------------------------------------------
    w.put("suspensions.ini", "HEADER", "VERSION", 2, "formato")
    w.put("suspensions.ini", "BASIC", "WHEELBASE", wb, "medida")
    w.put(
        "suspensions.ini", "BASIC", "CG_LOCATION", ffrac, "fracción de peso delantera"
    )
    k_arb = mass / 1200.0
    w.put("suspensions.ini", "ARB", "FRONT", 20000 * k_arb, "barra genérica")
    w.put("suspensions.ini", "ARB", "REAR", 10000 * k_arb, "barra genérica")
    for sec, frac, trk, rad, uns, freq, steer in (
        ("FRONT", ffrac, tr_f, r_f, unspr_f, 1.20, True),
        ("REAR", 1 - ffrac, tr_r, r_r, unspr_r, 1.35, False),
    ):
        ms = max(frac * (mass - 4 * (uns or 45.0)) / 2, 80.0)
        k = (2 * math.pi * freq) ** 2 * ms
        crit = 2 * math.sqrt(k * ms)
        pre = f"suspensión genérica ({sec}: f = {freq} Hz, masa suspendida/rueda {ms:.0f} kg)"
        w.put("suspensions.ini", sec, "TYPE", "DWB", "doble trapecio genérico")
        w.put("suspensions.ini", sec, "TRACK", trk, "medida")
        w.put(
            "suspensions.ini",
            sec,
            "BASEY",
            -(cog_h - rad) if cog_h > rad else -0.1,
            "h_cdg − radio",
        )
        w.put("suspensions.ini", sec, "HUB_MASS", uns or 45.0, "masa no suspendida")
        w.put("suspensions.ini", sec, "ROD_LENGTH", 0.04, "valor típico")
        w.put("suspensions.ini", sec, "RIM_OFFSET", 0, "sin desfase")
        w.put("suspensions.ini", sec, "SPRING_RATE", k, pre)
        w.put("suspensions.ini", sec, "PROGRESSIVE_SPRING_RATE", 0, "lineal")
        w.put(
            "suspensions.ini", sec, "BUMP_STOP_RATE", 4 * k, "tope = 4 veces el muelle"
        )
        w.put("suspensions.ini", sec, "BUMPSTOP_UP", 0.085, "recorrido típico")
        w.put("suspensions.ini", sec, "BUMPSTOP_DN", 0.115, "recorrido típico")
        w.put("suspensions.ini", sec, "PACKER_RANGE", 0.14, "recorrido típico")
        w.put("suspensions.ini", sec, "DAMP_BUMP", 0.25 * crit, pre + " ζ=0,25")
        w.put("suspensions.ini", sec, "DAMP_REBOUND", 0.45 * crit, pre + " ζ=0,45")
        w.put(
            "suspensions.ini", sec, "DAMP_FAST_BUMP", 0.125 * crit, "50 % de la lenta"
        )
        w.put(
            "suspensions.ini",
            sec,
            "DAMP_FAST_REBOUND",
            0.225 * crit,
            "50 % de la lenta",
        )
        w.put("suspensions.ini", sec, "DAMP_FAST_BUMPTHRESHOLD", 0.10, "valor típico")
        w.put(
            "suspensions.ini", sec, "DAMP_FAST_REBOUNDTHRESHOLD", 0.11, "valor típico"
        )
        w.put(
            "suspensions.ini",
            sec,
            "STATIC_CAMBER",
            -1.0 if steer else -0.5,
            "valor típico",
        )
        w.put("suspensions.ini", sec, "TOE_OUT", 0, "sin convergencia")
        geo = "geometría de doble trapecio genérica (brazos de 0,35-0,5 m)"
        for key, v in (
            ("WBCAR_TOP_FRONT", "0.35, 0.12, 0.15"),
            ("WBCAR_TOP_REAR", "0.35, 0.12, -0.15"),
            ("WBCAR_BOTTOM_FRONT", "0.50, -0.12, 0.20"),
            ("WBCAR_BOTTOM_REAR", "0.50, -0.12, -0.20"),
            ("WBTYRE_TOP", "0.07, 0.15, 0.0"),
            ("WBTYRE_BOTTOM", "0.07, -0.13, 0.0"),
            ("WBCAR_STEER", "0.40, -0.05, -0.15" if steer else "0.40, -0.05, 0.15"),
            ("WBTYRE_STEER", "0.12, -0.05, -0.15" if steer else "0.12, -0.05, 0.15"),
            ("STRUT_CAR", "0.30, 0.45, 0.0"),
            ("STRUT_TYRE", "0.07, 0.15, 0.0"),
        ):
            w.put("suspensions.ini", sec, key, v, geo)

    # ---- frenos ------------------------------------------------------------------
    share = min(max(ffrac + 0.1, 0.55), 0.8)
    w.put(
        "brakes.ini", "DATA", "FRONT_SHARE", share, "fracción de peso delantera + 0,1"
    )
    w.put(
        "brakes.ini",
        "DATA",
        "MAX_TORQUE",
        mass * G * 1.0 * ((r_f + r_r) / 2) * 1.1,
        "par para ~1 g (masa·g·radio·1,1)",
    )
    w.put("brakes.ini", "DATA", "HANDBRAKE_TORQUE", 0.25 * mass, "valor típico")
    w.put("brakes.ini", "DATA", "COCKPIT_ADJUSTABLE", 0, "no ajustable")

    # ---- car.ini básico ----------------------------------------------------------
    w.put("car.ini", "HEADER", "VERSION", 2, "formato")
    w.put("car.ini", "BASIC", "TOTALMASS", mass, "masa medida en los nodos del JBeam")
    fuel = _f(facts, "ir.mass.fuel_capacity", default=50.0) or 50.0
    w.put(
        "car.ini",
        "FUEL",
        "FUEL",
        _f(facts, "ir.mass.fuel_start", default=fuel),
        "depósito",
    )
    w.put("car.ini", "FUEL", "MAX_FUEL", fuel, "capacidad del depósito")
    w.put("car.ini", "FUEL", "CONSUMPTION", 0.0007, "consumo típico")
    w.put(
        "car.ini",
        "EXPLICIT_INERTIA",
        "INERTIA",
        f"{tr_f + 0.25:.2f}, {2 * cog_h:.2f}, {wb + 1.1:.2f}",
        "caja de inercia aproximada (vía + 0,25; 2·h_cdg; batalla + 1,1)",
    )

    # ---- dirección ---------------------------------------------------------------
    lock = _f(facts, "ir.steering.steering_wheel_lock", default=540.0) or 540.0
    w.put(
        "car.ini", "CONTROLS", "STEER_LOCK", lock, "ángulo de volante del JBeam o 540°"
    )
    w.put("car.ini", "CONTROLS", "STEER_RATIO", lock / 33.0, "volante / 33° de rueda")
    w.put("car.ini", "CONTROLS", "FFMULT", 1.0, "valor típico")
    w.put("car.ini", "CONTROLS", "LINEAR_STEER_ROD_RATIO", 0, "sin biela lineal")

    # ---- neumáticos (modelo SCTM, VERSION 10; valores de un neumático de calle medio) ----
    w.put("tyres.ini", "HEADER", "VERSION", 10, "modelo SCTM")
    w.put("tyres.ini", "COMPOUND_DEFAULT", "INDEX", 0, "un solo compuesto")
    for sec, frac, rad, hub_f in (
        ("FRONT", ffrac, r_f, "front"),
        ("REAR", 1 - ffrac, r_r, "rear"),
    ):
        hub = (
            _f(facts, f"ir.tyres.axles.{hub_f}.hub_radius", default=rad - 0.12)
            or rad - 0.12
        )
        wid = _f(facts, f"ir.tyres.axles.{hub_f}.width", default=0.205) or 0.205
        psi = _f(facts, f"ir.tyres.axles.{hub_f}.pressure", default=32.0) or 32.0
        fz0 = max(mass * G * frac / 2.0, 1500.0)
        why = "neumático de calle genérico (valores medios, sin medir)"
        for key, val in (
            ("NAME", "Street"),
            ("SHORT_NAME", "S"),
            ("RADIUS", rad),
            ("RIM_RADIUS", hub),
            ("WIDTH", wid),
            ("PRESSURE_STATIC", psi),
            ("PRESSURE_IDEAL", psi),
            ("ANGULAR_INERTIA", 1.35 * (rad / 0.32) ** 2),
            ("DAMP", 500),
            ("RATE", 300000),
            ("FZ0", fz0),
            ("DX_REF", 1.2),
            ("DY_REF", 1.2),
            ("DX0", 1.2),
            ("DY0", 1.2),
            ("FALLOFF_LEVEL", 0.7),
            ("FALLOFF_SPEED", 2.75),
            ("FLEX_GAIN", 0.43),
            ("FRICTION_LIMIT_ANGLE", 28),
            ("LS_EXPX", 0.88),
            ("LS_EXPY", 0.83),
            ("CAMBER_GAIN", 0.13),
            ("RELAXATION_LENGTH", 0.0725),
            ("ROLLING_RESISTANCE_0", 7),
            ("BRAKE_DX_MOD", 0.0045),
            ("COMBINED_FACTOR", 1.9),
            ("CX_MULT", 1.6),
            ("SPEED_SENSITIVITY", 0.03),
        ):
            w.put("tyres.ini", sec, key, val, why)

    # ---- aerodinámica ------------------------------------------------------------
    area = 0.84 * tr_f * (2 * cog_h) * 1.05
    cd = 0.32
    w.put("aero.ini", "HEADER", "VERSION", 2, "formato")
    w.put("aero.ini", "WING_0", "NAME", "BODY", "resistencia genérica del coche")
    w.put("aero.ini", "WING_0", "CHORD", 1.0, f"área frontal ≈ {area:.2f} m²")
    w.put("aero.ini", "WING_0", "SPAN", area, f"área frontal ≈ {area:.2f} m²")
    w.put("aero.ini", "WING_0", "POSITION", f"0, {cog_h:.3f}, 0", "a la altura del CdG")
    w.put("aero.ini", "WING_0", "LUT_AOA_CL", "wing_body_cl.lut", "sin sustentación")
    w.put("aero.ini", "WING_0", "LUT_AOA_CD", "wing_body_cd.lut", f"Cd = {cd}")
    w.put("aero.ini", "WING_0", "CL_GAIN", 1, "neutro")
    w.put("aero.ini", "WING_0", "CD_GAIN", 1, "neutro")
    w.put("aero.ini", "WING_0", "ANGLE", 0, "sin ángulo")
    w.raw("wing_body_cl.lut", "-90|0\n0|0\n90|0\n", "sin sustentación (genérico)")
    w.raw(
        "wing_body_cd.lut",
        f"-90|{cd}\n0|{cd}\n90|{cd}\n",
        f"Cd constante {cd} (genérico)",
    )
    return w.res
