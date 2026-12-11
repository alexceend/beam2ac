"""Panel de reglas por ExporterVersion (ventana tkinter, solo biblioteca estándar).

    python tools/rules_panel.py

Muestra qué versiones del exportador tienen reglas, las reglas vigentes de cada una y permite
crear una versión nueva clonando las de otra (mismo método que ``tools/catalog/clone_rules_to_38022.py``).
Reglas del clon: ``<id>_<nueva>@1``, estado ``provisional``, sin ``validations``, con historial y la evidencia
que indique el usuario. Escribe solo con ``store.write_rule`` (nunca sobrescribe). Las reglas con una lista de
versiones (``in [..]``) o sin sufijo de versión en el id NO se clonan: se avisan para revisarlas a mano.
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
import re
import tkinter as tk
import zipfile
import sys
from datetime import date
from typing import Any
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.attrs import schema as S  # noqa: E402
from src.attrs.store import REPO_CATALOG, Catalog, write_rule  # noqa: E402

VERSION = "ir.formats.exporter_version"
AUTHOR = "panel de reglas (tools/rules_panel.py)"
AUTOMATION_PY = ROOT / "src" / "importers" / "automation.py"
KNOWN_RE = re.compile(
    r"(KNOWN_EXPORTER_VERSIONS: tuple\[str, \.\.\.\] = \()([^)]*)(\))"
)


def _versions_of(d: dict) -> list[str] | None:
    for c in d.get("conditions", []) + d.get("scope", {}).get("conditions", []):
        if c["fact"] == VERSION and c["op"] in ("eq", "in"):
            v = c["value"]
            return list(v) if isinstance(v, list) else [v]
    return None


def current_rules(root: Path = REPO_CATALOG) -> list[dict]:
    """Última versión de cada regla no sustituida ni rechazada."""
    docs = [
        json.loads(p.read_text("utf-8"))
        for p in sorted((Path(root) / "rules").glob("*.json"))
    ]
    old = {d["supersedes"] for d in docs if d.get("supersedes")}
    return [
        d
        for d in docs
        if f"{d['id']}@{d['version']}" not in old
        and d["status"] not in ("rejected", "superseded")
    ]


def by_version(rules: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for d in rules:
        for v in _versions_of(d) or ["(sin versión)"]:
            out.setdefault(v, []).append(d)
    return out


def hardcoded(root: Path = REPO_CATALOG) -> dict[str, list[str]]:
    """Dónde se declaran a mano las versiones conocidas (lo que bloquea una versión nueva aunque haya reglas)."""
    m = KNOWN_RE.search(AUTOMATION_PY.read_text("utf-8"))
    known = re.findall(r'"([^"]+)"', m.group(2)) if m else []
    fam_v: set[str] = set()

    def walk(o):
        if isinstance(o, dict):
            if o.get("fact") == VERSION and isinstance(o.get("value"), list):
                fam_v.update(o["value"])
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    walk(json.loads((Path(root) / "families.json").read_text("utf-8")))
    return {
        "KNOWN_EXPORTER_VERSIONS (automation.py)": known,
        "families.json": sorted(fam_v),
    }


def plan_clone(
    base: str, new: str, doc: str, root: Path = REPO_CATALOG, need_doc: bool = True
) -> tuple[list[S.Rule], list[str]]:
    """Clones listos (validados, sin escribir) y avisos de lo omitido."""
    if re.match("^([A-Za-z]:|[/" + chr(92) * 2 + "])", doc.strip()) or ".." in doc:
        raise ValueError(
            "la evidencia debe ser una ruta relativa al repositorio o un nombre de archivo, no una ruta absoluta"
        )
    if need_doc and not doc.strip():
        raise ValueError(
            "indica el documento de evidencia (ruta a informe o info.json de la nueva exportación)"
        )
    if not re.fullmatch(r"[1-9][0-9]{0,11}", new) or new in {
        v for v in by_version(current_rules(root))
    }:
        raise ValueError(
            "la versión nueva debe ser numérica, sin ceros a la izquierda y no tener reglas ya"
        )
    have = {p.stem for p in (Path(root) / "rules").glob("*.json")}
    out, skipped = [], []
    for d in current_rules(root):
        vs = _versions_of(d) or []
        if base in vs and vs != [base]:
            skipped.append(
                f"{d['id']}@{d['version']}: aplica a varias versiones {vs}; ampliar a mano"
            )
            continue
        if vs != [base]:
            continue
        if d["id"].startswith("dt.awd_") and "_lsd" in d["id"]:
            skipped.append(
                f"{d['id']}@{d['version']}: LSD de tracción total solo con veredicto de AC de esa versión"
            )
            continue
        if not re.search(rf"_{base}(?![0-9])", d["id"]):
            skipped.append(f"{d['id']}@{d['version']}: el id no lleva sufijo _{base}")
            continue
        old = f"{d['id']}@{d['version']}"
        d = copy.deepcopy(d)
        for c in d.get("conditions", []) + d.get("scope", {}).get("conditions", []):
            if c["fact"] == VERSION:
                c["op"], c["value"] = "in", [new]
        d.update(
            id=d["id"].replace(f"_{base}", f"_{new}"),
            version=1,
            supersedes="",
            status="provisional",
            validations=[],
            notes=f"clon para {new}",
        )
        d["assumptions"] = list(d.get("assumptions", [])) + [
            f"clon de {old}: sin validar en el exportador {new}"
        ]
        d["evidence"] = list(d.get("evidence", [])) + [
            {
                "type": "report",
                "path": doc.strip(),
                "locator": "",
                "sha256": "",
                "note": "",
            }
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
        r = S.from_dict(d)
        if r.key in have:
            skipped.append(f"{r.key}: ya existe")
            continue
        out.append(r)
    return out, skipped


def apply_clone(rules: list[S.Rule], root: Path = REPO_CATALOG) -> str:
    for (
        r
    ) in (
        rules
    ):  # shortcut: sin deshacer si falla a medias (las reglas son nuevas; borrar los archivos _<versión>@1)
        write_rule(root, r)
    Catalog.load(root)  # validación cruzada del catálogo completo
    return f"escritas {len(rules)} reglas; catálogo válido"


def _read(p: Path) -> str:
    return p.read_text("utf-8").replace("\r\n", "\n")


def _write(p: Path, text: str) -> None:
    """Escribe conservando los finales de línea (CRLF) que ya tenía el archivo."""
    crlf = b"\r\n" in p.read_bytes()
    p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def register_version(
    new: str, root: Path = REPO_CATALOG, automation_py: Path = AUTOMATION_PY
) -> list[str]:
    """Añade la versión a KNOWN_EXPORTER_VERSIONS y a families.json (a la vez, como exige el proyecto)."""
    done = []
    src = _read(automation_py)
    m = KNOWN_RE.search(src)
    if not m:
        raise RuntimeError(
            "no encuentro KNOWN_EXPORTER_VERSIONS en automation.py; añádela a mano"
        )
    vs = re.findall(r'"([^"]+)"', m.group(2))
    if new not in vs:
        body = ", ".join(f'"{v}"' for v in vs + [new]) + (
            "," if len(vs) + 1 == 1 else ""
        )
        _write(
            automation_py,
            src[: m.start()] + m.group(1) + body + m.group(3) + src[m.end() :],
        )
        done.append("automation.py")
    fp = Path(root) / "families.json"
    data = json.loads(_read(fp))
    hit = False

    def walk(o):
        nonlocal hit
        if isinstance(o, dict):
            if (
                o.get("fact") == VERSION
                and o.get("op") == "in"
                and isinstance(o["value"], list)
                and "200409" in o["value"] + vs
            ):
                if new not in o["value"]:
                    o["value"].append(new)
                    hit = True
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    walk(data)
    if hit:
        _write(fp, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
        done.append("families.json")
    return done


def coverage(rules: list[dict]) -> dict[str, set[str]]:
    """versión -> destinos con regla vigente."""
    out: dict[str, set[str]] = {}
    for d in rules:
        for v in _versions_of(d) or []:
            out.setdefault(v, set()).add(d["target"])
    return out


def _attribute_ids(root: Path = REPO_CATALOG) -> set[str]:
    data = json.loads(
        (Path(root) / "attributes" / "assettocorsa.json").read_text("utf-8")
    )
    return {a["id"] for a in data}


def inspect_export(path: str) -> list[tuple[str, str, str]]:
    """(nivel, tema, detalle) de una exportación de Automation (zip o carpeta), solo lectura.
    Compara ExporterVersion y las firmas del Lua con las conocidas (``automation.py``).
    """
    from src.importers import automation as A

    from src.jbeam import lax_json

    def parse(b: bytes) -> dict:  # info.json de Automation: JSON laxo (comas finales)
        try:
            v = lax_json.loads(b.decode("utf-8", "replace")).value
        except Exception:  # noqa: BLE001
            return {}
        return v if isinstance(v, dict) else {}

    if not str(path).strip():
        raise ValueError("indica una exportación (zip o carpeta)")
    p = Path(path)
    cap = 5_000_000  # tope por archivo: un zip no confiable no debe llenar la memoria
    files: dict[str, bytes] = {}
    big: list[str] = []
    if p.is_dir():
        for f in itertools.islice(p.rglob("*"), 5000):
            if f.is_file() and (
                f.suffix.lower() == ".lua" or f.name.lower() == "info.json"
            ):
                if f.stat().st_size > cap:
                    big.append(f.name)
                else:
                    files[f.relative_to(p).as_posix()] = f.read_bytes()
    else:
        with zipfile.ZipFile(p) as z:
            for zi in z.infolist()[:5000]:
                n = zi.filename
                if (
                    n.lower().endswith(".lua")
                    or n.lower().endswith("/info.json")
                    or n.lower() == "info.json"
                ):
                    if zi.file_size > cap:
                        big.append(n.rsplit("/", 1)[-1])
                    else:
                        files[n] = z.read(zi)
    rows: list[tuple[str, str, str]] = [
        ("warn", "Archivo demasiado grande, ignorado", f) for f in big
    ]
    info = next(
        (
            parse(b)
            for n, b in sorted(files.items())
            if n.lower().endswith("info.json") and "vehicles/" in "/" + n.lower()
        ),
        None,
    )
    if info is None:
        info = next(
            (parse(b) for n, b in files.items() if n.lower().endswith("info.json")), {}
        )
    raw = info.get("ExporterVersion", "")
    ver = (
        str(raw).strip()
        if isinstance(raw, (str, int)) and not isinstance(raw, bool)
        else ""
    )
    rows.append(("info", "ExporterVersion declarada", ver or "(no declara)"))
    if ver:
        rows.append(
            (
                "ok" if ver in A.KNOWN_EXPORTER_VERSIONS else "warn",
                "¿Versión conocida por la app?",
                (
                    "sí"
                    if ver in A.KNOWN_EXPORTER_VERSIONS
                    else "NO: hay que registrarla (crear versión nueva lo hace)"
                ),
            )
        )
    for n, b in sorted(files.items()):
        if not n.lower().endswith(".lua"):
            continue
        name, dig = (
            n.rsplit("/", 1)[-1].removesuffix(".lua"),
            hashlib.sha256(b).hexdigest(),
        )
        if name == "camsoEngine":
            k = A.ENGINE_LUA_VERSION.get(dig)
            rows.append(
                (
                    "ok" if k else "bad",
                    f"{name}.lua",
                    (
                        f"igual que el del exportador {k}"
                        if k
                        else f"NUEVO o cambiado ({dig[:12]})"
                    ),
                )
            )
        elif name in A.KNOWN_LUA:
            ok = dig in A.KNOWN_LUA[name]
            rows.append(
                (
                    "ok" if ok else "bad",
                    f"{name}.lua",
                    "conocido" if ok else f"NUEVO o cambiado ({dig[:12]})",
                )
            )
        else:
            rows.append(("warn", f"{name}.lua", f"sin firma conocida ({dig[:12]})"))
    if not any(n.lower().endswith(".lua") for n in files):
        rows.append(
            (
                "info",
                "Lua del vehículo",
                "no hay (como la familia 200409, motor combustionEngine)",
            )
        )
    return rows


def analyze(
    base: str, new: str, root: Path = REPO_CATALOG
) -> list[tuple[str, str, str]]:
    """Filas (nivel, tema, detalle) para la nueva versión respecto a las anteriores.
    Niveles: ok (se copia solo), warn (revisar), bad (falta / sin definir), info."""
    rules = current_rules(root)
    cov = coverage(rules)
    if base not in cov:
        raise ValueError(f"la versión base {base!r} no tiene reglas")
    rows: list[tuple[str, str, str]] = []
    plan, skipped = plan_clone(base, new, "(pendiente)", root)
    rows.append(
        (
            "ok",
            f"Se clonarán {len(plan)} reglas de {base}",
            "provisionales, sin validar; se ven en el catálogo como _" + new + "@1",
        )
    )
    for s in skipped:
        rows.append(("warn", "Revisar a mano", s))
    mine, others = cov.get(base, set()), {
        v: t for v, t in cov.items() if v != base and not v.startswith("(")
    }
    for t in sorted(set().union(*others.values()) - mine if others else set()):
        rows.append(
            (
                "bad",
                "Falta (otras versiones lo definen)",
                f"{t}  ←  {', '.join(sorted(v for v, ts in others.items() if t in ts))}",
            )
        )
    covered = set().union(*cov.values()) if cov else set()
    for t in sorted(_attribute_ids(root) - covered):
        rows.append(("bad", "Sin definir en ninguna versión", t))
    # diferencias de método entre la base y otra versión (informativo)
    by_t: dict[tuple[str, str], str] = {}
    for d in rules:
        for v in _versions_of(d) or []:
            by_t.setdefault(
                (v, d["target"]), json.dumps(d.get("transform"), sort_keys=True)
            )
    for t in sorted(mine):
        diff = [v for v in others if (v, t) in by_t and by_t[(v, t)] != by_t[(base, t)]]
        if diff:
            rows.append(
                (
                    "info",
                    "Método distinto entre versiones",
                    f"{t}: {base} difiere de {', '.join(sorted(diff))}",
                )
            )
    return rows


# --------------------------------------------------------------------------- ventana
# Paleta de la app (src/app/static/style.css, tema oscuro Catppuccin)
BG, PANEL, TEXT, MUTED, LINE, ACCENT, ON_ACCENT = (
    "#1e1e2e",
    "#181825",
    "#cdd6f4",
    "#a6adc8",
    "#45475a",
    "#cba6f7",
    "#11111b",
)
GOOD, WARN, BAD = "#a6e3a1", "#f9e2af", "#f38ba8"
NOTICE = (
    "Zona delicada: estas reglas deciden cómo se convierte CADA coche. Mira y compara con libertad; "
    "para crear o cambiar algo marca la casilla de abajo solo si sabes lo que estás haciendo."
)


HELP = """# Qué es este panel
Las conversiones de beam2ac se rigen por reglas (catalog/rules/*.json). Cada regla dice cómo calcular un valor de Assetto Corsa (su «destino», p. ej. ac:car.ini/BASIC/TOTALMASS) a partir de lo que trae una exportación de Automation. Una regla solo se aplica si su condición de ExporterVersion se cumple. El panel enseña qué versiones tienen reglas y ayuda a preparar una versión nueva copiando las de otra.

# Barra lateral (VERSIONES)
Cada línea es una ExporterVersion y, entre paréntesis, cuántas reglas vigentes la mencionan. «(sin versión)» son reglas que no dependen de la versión. Debajo se ven las versiones declaradas a mano en el código (KNOWN_EXPORTER_VERSIONS en automation.py y families.json): si una versión no está ahí, la app no la reconoce como Automation aunque tenga reglas.

# Pestaña «Reglas de la versión»
Elige una versión a la izquierda. La tabla muestra:
- Regla: id@versión (una regla publicada nunca se edita; un cambio es una versión nueva @2, @3…).
- Destino: el valor de AC que calcula.
- Estado: pending / provisional / validated. Una regla «provisional» no está probada en el juego.
- Versiones: a qué ExporterVersion aplica.
El cuadro de arriba filtra por cualquier texto.

# Pestaña «Nueva versión»: cómo crear un set de reglas
1. Copiar reglas de: la versión más parecida a la nueva (normalmente la más reciente).
2. Versión nueva: el número de ExporterVersion (solo cifras). Si no la sabes, usa «Elegir exportación…» y se rellena sola.
3. Evidencia: informe o archivo que demuestra la versión (por ejemplo info.json o un informe de docs/research). Ruta relativa o solo el nombre; nunca una ruta con tu usuario.
Opcional: «Elegir exportación…» lee un zip o carpeta de Automation (solo lectura) y compara su ExporterVersion y sus Lua con los conocidos.
La lista de resultados se actualiza sola:
- ✓ (verde): reglas que se copiarán. Nacen «provisional», sin validaciones, con historial y con tu evidencia, con el id acabado en _<versión>@1.
- ! (amarillo): reglas que NO se copian solas, p. ej. las que aplican a varias versiones a la vez (abs.*…). Hay que ampliarlas a mano con una versión nueva de la regla.
- ✗ (rojo): huecos. «Falta» = otras versiones definen ese destino y la base no. «Sin definir» = ninguna versión tiene regla. La versión nueva nacerá con ese hueco.
- · (gris): el método de cálculo difiere entre versiones; es informativo.
- Con una exportación elegida salen filas «Exportación · …»: un Lua marcado NUEVO o cambiado significa que Automation ha cambiado su código; la copia de reglas puede no ser válida.
Para crear: marca «Sé lo que hago», rellena la evidencia y pulsa «Crear versión nueva». Se escriben las reglas con el escritor oficial (nunca sobrescribe), se valida el catálogo entero y se registra la versión en automation.py y families.json.

# Después de crear
1. python -m src.attrs check
2. python tools/run_tests.py habitual
3. Convierte un coche de la versión nueva y compáralo con lo esperado: las reglas copiadas son una hipótesis, no un hecho.
4. Cuando una regla se compruebe con datos reales, publica una versión nueva suya con estado validated y la evidencia.
Si la creación falla a medias, quedan reglas nuevas: bórralas (archivos catalog/rules/*_<versión>@1.json) y reintenta.

# Qué NO hace el panel
- No edita ni borra reglas existentes (son inmutables).
- No toca las firmas de código del exportador (ENGINE_LUA_VERSION, KNOWN_LUA en automation.py): una versión con Lua nuevo necesita análisis manual.
- No valida nada en Assetto Corsa: «sin errores» no es «funciona».

# Cuándo NO usarlo
Si no conoces el sistema de reglas, solo mira. Las reglas afectan a todos los coches de esa versión.
"""


def _rounded(
    c: "tk.Canvas", x1: float, y1: float, x2: float, y2: float, r: float, **kw: Any
):
    """Rectángulo con esquinas redondeadas (polígono suavizado)."""
    pts = [
        x1 + r,
        y1,
        x2 - r,
        y1,
        x2,
        y1,
        x2,
        y1 + r,
        x2,
        y2 - r,
        x2,
        y2,
        x2 - r,
        y2,
        x1 + r,
        y2,
        x1,
        y2,
        x1,
        y2 - r,
        x1,
        y1 + r,
        x1,
        y1,
    ]
    return c.create_polygon(pts, smooth=True, **kw)


class Round(tk.Canvas):
    """Tarjeta con borde redondeado; el contenido va en ``.inner``."""

    def __init__(
        self, parent, fill=PANEL, outline=LINE, radius=12, auto_height=False, bg=BG
    ):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0)
        self.fill, self.outline, self.r, self.pad = (
            fill,
            outline,
            radius,
            max(6, radius // 2 + 2),
        )
        self.inner = tk.Frame(self, bg=fill)
        self._win = self.create_window(
            self.pad, self.pad, window=self.inner, anchor="nw"
        )
        self.bind("<Configure>", self._draw)
        if auto_height:
            self.inner.bind(
                "<Configure>",
                lambda e: self.configure(
                    height=self.inner.winfo_reqheight() + 2 * self.pad
                ),
            )

    def _draw(self, _e=None):
        w, h = self.winfo_width(), self.winfo_height()
        self.delete("bg")
        _rounded(
            self,
            1,
            1,
            w - 1,
            h - 1,
            self.r,
            fill=self.fill,
            outline=self.outline,
            tags="bg",
        )
        self.tag_lower("bg")
        self.itemconfigure(
            self._win, width=max(1, w - 2 * self.pad), height=max(1, h - 2 * self.pad)
        )


class RoundButton(tk.Canvas):
    """Botón con esquinas redondeadas (primario = acento de la app)."""

    def __init__(
        self, parent, text, command=None, primary=False, state="normal", bg=BG
    ):
        font = ("Segoe UI", 10, "bold" if primary else "normal")
        tmp = tk.Label(parent, text=text, font=font)
        w, h = tmp.winfo_reqwidth() + 28, tmp.winfo_reqheight() + 14
        tmp.destroy()
        super().__init__(
            parent, width=w, height=h, bg=bg, highlightthickness=0, bd=0, cursor="hand2"
        )
        self._cmd, self._primary, self._state, self._hover, self._text, self._font = (
            command,
            primary,
            state,
            False,
            text,
            font,
        )
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._click)
        self.bind("<Configure>", lambda e: self._paint())
        self._paint()

    def _set_hover(self, on):
        self._hover = on
        self._paint()

    def _click(self, e):
        if (
            self._state == "normal"
            and self._cmd
            and 0 <= e.x <= self.winfo_width()
            and 0 <= e.y <= self.winfo_height()
        ):
            self._cmd()

    def _paint(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4:
            w, h = int(self["width"]), int(self["height"])
        off = self._state != "normal"
        fill = (
            LINE
            if off
            else (
                "#d8b9ff"
                if self._primary and self._hover
                else ACCENT if self._primary else LINE if self._hover else PANEL
            )
        )
        fg = MUTED if off else (ON_ACCENT if self._primary else TEXT)
        self.delete("all")
        _rounded(
            self,
            1,
            1,
            w - 1,
            h - 1,
            10,
            fill=fill,
            outline=LINE if not self._primary or off else fill,
        )
        self.create_text(w / 2, h / 2, text=self._text, fill=fg, font=self._font)
        tk.Canvas.configure(self, cursor="arrow" if off else "hand2")

    def configure(self, cnf=None, **kw):
        for k, attr in (("state", "_state"), ("command", "_cmd"), ("text", "_text")):
            if k in kw:
                setattr(self, attr, kw.pop(k))
        r = super().configure(cnf, **kw) if (cnf or kw) else None
        self._paint()
        return r

    config = configure


def _entry(parent, var, width=20):
    """Campo de texto con borde redondeado (devuelve la tarjeta; colócala con grid/pack)."""
    card = Round(parent, radius=10)
    e = tk.Entry(
        card.inner,
        textvariable=var,
        width=width,
        bg=PANEL,
        fg=TEXT,
        insertbackground=TEXT,
        relief="flat",
        highlightthickness=0,
        font=("Segoe UI", 10),
    )
    e.pack(fill="x", padx=4, pady=2)
    card.configure(height=34)
    return card


def _dark_titlebar(win) -> None:
    """Barra de título oscura (y esquinas redondas) en Windows 10/11; ignora el resto de sistemas."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()

        def attr(n: int, v: int) -> None:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, n, ctypes.byref(ctypes.c_int(v)), 4
            )

        def bgr(h: str) -> int:
            return int(h[5:7] + h[3:5] + h[1:3], 16)

        attr(20, 1)  # modo oscuro (Win10 2004+/11)
        attr(19, 1)  # versiones anteriores
        attr(35, bgr(BG))  # color de la barra (Win11)
        attr(36, bgr(TEXT))  # color del título
        attr(34, bgr(LINE))  # borde
        attr(33, 2)  # esquinas redondeadas
        win.withdraw()
        win.deiconify()  # fuerza el repintado de la barra
    except Exception:  # noqa: BLE001 - decorativo
        pass


def _app_icon(win) -> None:
    """Icono propio (cuadrado redondeado morado con la lista de reglas) en barra de título y barra de tareas."""
    try:
        import base64
        import io

        from PIL import Image, ImageDraw

        im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((4, 4, 124, 124), radius=28, fill=ACCENT)
        for y in (38, 64, 90):
            d.ellipse((26, y - 6, 38, y + 6), fill=ON_ACCENT)
            d.rounded_rectangle((50, y - 5, 102, y + 5), radius=5, fill=ON_ACCENT)
        buf = io.BytesIO()
        im.save(buf, "PNG")
        win._icon = tk.PhotoImage(
            data=base64.b64encode(buf.getvalue())
        )  # referencia viva
        win.iconphoto(True, win._icon)
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "beam2ac.rules_panel"
            )
    except Exception:  # noqa: BLE001 - sin Pillow o sin pantalla: sin icono
        pass


def _detach_console() -> bool:
    """Desde python.exe relanza el panel con pythonw (sin ventana de comandos) y termina."""
    if (
        sys.platform != "win32"
        or "--child" in sys.argv
        or Path(sys.executable).name.lower() != "python.exe"
    ):
        return False
    import subprocess

    w = Path(sys.executable).with_name("pythonw.exe")
    if not w.exists():
        return False
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
        subprocess, "DETACHED_PROCESS", 0
    )
    subprocess.Popen(
        [str(w), "-m", "tools.rules_panel", "--child"],
        cwd=ROOT,
        creationflags=flags,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def gui() -> None:
    from tkinter import filedialog, messagebox, ttk

    win = tk.Tk()
    win.title("beam2ac · reglas por versión del exportador")
    win.geometry("1060x700")
    win.minsize(820, 540)
    win.configure(bg=BG)
    _app_icon(win)
    _dark_titlebar(win)
    st = ttk.Style(win)
    st.theme_use("clam")
    st.configure(
        ".",
        background=BG,
        foreground=TEXT,
        fieldbackground=PANEL,
        bordercolor=LINE,
        lightcolor=BG,
        darkcolor=BG,
        troughcolor=PANEL,
        font=("Segoe UI", 10),
    )
    st.configure("TFrame", background=BG)
    st.configure("TLabel", background=BG, foreground=TEXT)
    st.configure("Muted.TLabel", foreground=MUTED)
    st.configure(
        "TCheckbutton",
        background=BG,
        foreground=WARN,
        indicatorbackground=PANEL,
        indicatorforeground=ACCENT,
        bordercolor=LINE,
        lightcolor=PANEL,
        darkcolor=PANEL,
    )
    st.map(
        "TCheckbutton",
        background=[("active", BG)],
        indicatorbackground=[("selected", PANEL)],
    )
    st.configure(
        "TCombobox",
        fieldbackground=PANEL,
        foreground=TEXT,
        arrowcolor=TEXT,
        bordercolor=LINE,
        padding=4,
    )
    st.configure(
        "TNotebook",
        background=BG,
        bordercolor=BG,
        lightcolor=BG,
        darkcolor=BG,
        tabmargins=(0, 0, 0, 0),
    )
    st.configure(
        "TNotebook.Tab",
        background=BG,
        foreground=MUTED,
        padding=(14, 6),
        bordercolor=BG,
    )
    st.map(
        "TNotebook.Tab",
        background=[("selected", BG)],
        foreground=[("selected", ACCENT)],
    )
    st.configure(
        "Treeview",
        background=PANEL,
        fieldbackground=PANEL,
        foreground=TEXT,
        rowheight=24,
        borderwidth=0,
    )
    st.configure("Treeview.Heading", background=PANEL, foreground=MUTED, relief="flat")
    st.map("Treeview", background=[("selected", LINE)], foreground=[("selected", TEXT)])
    st.configure(
        "Vertical.TScrollbar",
        background=LINE,
        troughcolor=PANEL,
        bordercolor=PANEL,
        arrowcolor=TEXT,
    )
    st.map(
        "TCombobox",
        fieldbackground=[("readonly", PANEL)],
        foreground=[("readonly", TEXT)],
        selectbackground=[("readonly", PANEL)],
        selectforeground=[("readonly", TEXT)],
        background=[("readonly", PANEL)],
    )
    st.map(
        "TNotebook.Tab",
        lightcolor=[("selected", LINE), ("!selected", BG)],
        darkcolor=[("selected", LINE), ("!selected", BG)],
        bordercolor=[("selected", LINE), ("!selected", BG)],
    )
    win.option_add("*TCombobox*Listbox.background", PANEL)
    win.option_add("*TCombobox*Listbox.foreground", TEXT)

    banner = Round(win, fill="#2a2618", outline="#5c5226", auto_height=True)
    banner.pack(fill="x", padx=10, pady=(10, 4))
    tk.Label(
        banner.inner,
        text=NOTICE,
        bg="#2a2618",
        fg=WARN,
        wraplength=980,
        justify="left",
        font=("Segoe UI", 10),
    ).pack(fill="x", padx=8, pady=6)
    unlock = tk.BooleanVar(value=False)
    ttk.Checkbutton(
        win, text="Sé lo que hago: permitir crear versiones nuevas", variable=unlock
    ).pack(anchor="w", padx=14)

    body = ttk.Frame(win)
    body.pack(fill="both", expand=True, padx=10, pady=8)
    side = ttk.Frame(body)
    side.pack(side="left", fill="y", padx=(0, 10))
    ttk.Label(side, text="VERSIONES", style="Muted.TLabel").pack(
        anchor="w", pady=(0, 4)
    )
    vcard = Round(side, radius=12)
    vcard.configure(width=190)
    vcard.pack(fill="y", expand=True)
    vl = tk.Listbox(
        vcard.inner,
        exportselection=False,
        bg=PANEL,
        fg=TEXT,
        selectbackground=LINE,
        selectforeground=TEXT,
        highlightthickness=0,
        relief="flat",
        font=("Segoe UI", 11),
        activestyle="none",
    )
    vl.pack(fill="both", expand=True, padx=4, pady=4)
    hard = ttk.Label(side, style="Muted.TLabel", wraplength=180, justify="left")
    hard.pack(anchor="w", pady=4)

    nb = ttk.Notebook(body)
    nb.pack(side="right", fill="both", expand=True)
    tab_rules, tab_new, tab_help = ttk.Frame(nb), ttk.Frame(nb), ttk.Frame(nb)
    nb.add(tab_rules, text="Reglas de la versión")
    nb.add(tab_new, text="Nueva versión")
    nb.add(tab_help, text="Ayuda")

    # --- pestaña ayuda
    hcard = Round(tab_help, radius=12)
    hcard.pack(fill="both", expand=True, padx=2, pady=6)
    ht = tk.Text(
        hcard.inner,
        wrap="word",
        bg=PANEL,
        fg=TEXT,
        relief="flat",
        padx=14,
        pady=10,
        font=("Segoe UI", 10),
        highlightthickness=0,
        spacing3=3,
    )
    sb = ttk.Scrollbar(hcard.inner, command=ht.yview)
    ht.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    ht.pack(fill="both", expand=True)
    ht.tag_configure("h", foreground=ACCENT, font=("Segoe UI", 12, "bold"), spacing1=10)
    for line in HELP.splitlines():
        head = line.startswith("# ")
        ht.insert("end", (line[2:] if head else line) + chr(10), "h" if head else "")
    ht.configure(state="disabled")

    # --- pestaña reglas
    q = tk.StringVar()
    qe = _entry(tab_rules, q)
    qe.pack(fill="x", padx=2, pady=6)
    rcard = Round(tab_rules, radius=12)
    rcard.pack(fill="both", expand=True, padx=2, pady=(0, 6))
    rt = ttk.Treeview(
        rcard.inner,
        columns=("regla", "destino", "estado", "versiones"),
        show="headings",
    )
    for c, w in (("regla", 250), ("destino", 290), ("estado", 80), ("versiones", 110)):
        rt.heading(c, text=c.capitalize())
        rt.column(c, width=w)
    rt.pack(fill="both", expand=True, padx=3, pady=3)

    # --- pestaña nueva versión
    f = ttk.Frame(tab_new)
    f.pack(fill="x", padx=2, pady=8)
    f.columnconfigure(1, weight=1)
    base_v, new_v, ev_v = tk.StringVar(), tk.StringVar(), tk.StringVar()
    ttk.Label(f, text="1. Copiar reglas de").grid(row=0, column=0, sticky="w")
    base_cb = ttk.Combobox(f, textvariable=base_v, state="readonly", width=14)
    base_cb.grid(row=0, column=1, sticky="w", padx=8, pady=4)
    ttk.Label(f, text="2. Versión nueva").grid(row=1, column=0, sticky="w")
    _entry(f, new_v, 16).grid(row=1, column=1, sticky="w", padx=8, pady=4)
    ttk.Label(f, text="3. Evidencia (informe o info.json)").grid(
        row=2, column=0, sticky="w"
    )
    _entry(f, ev_v, 52).grid(row=2, column=1, sticky="we", padx=8, pady=4)
    ttk.Label(
        f,
        text="Opcional: lee una exportación de la versión nueva (zip o carpeta) y la compara con lo conocido",
        style="Muted.TLabel",
    ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
    btn_zip = RoundButton(f, "Elegir exportación…")
    btn_zip.grid(row=4, column=0, sticky="w", pady=4)
    acard = Round(tab_new, radius=12)
    acard.pack(fill="both", expand=True, padx=2, pady=4)
    at = ttk.Treeview(
        acard.inner, columns=("tema", "detalle"), show="tree headings", height=12
    )
    at.heading("#0", text="")
    at.column("#0", width=30, stretch=False)
    at.heading("tema", text="Qué")
    at.column("tema", width=250)
    at.heading("detalle", text="Detalle")
    at.column("detalle", width=420)
    for tag, col in (("ok", GOOD), ("warn", WARN), ("bad", BAD), ("info", MUTED)):
        at.tag_configure(tag, foreground=col)
    at.pack(fill="both", expand=True, padx=3, pady=3)
    bar = ttk.Frame(tab_new)
    bar.pack(fill="x", padx=2, pady=(0, 8))
    msg = ttk.Label(bar, style="Muted.TLabel", wraplength=560, justify="left")
    msg.pack(side="left")
    create = RoundButton(bar, "Crear versión nueva", primary=True, state="disabled")
    create.pack(side="right")

    state: dict = {"groups": {}, "ok": False}
    ICON = {"ok": "✓", "warn": "!", "bad": "✗", "info": "·"}

    def reload() -> None:
        rules = current_rules()
        state["groups"] = by_version(rules)
        vl.delete(0, "end")
        for v in sorted(state["groups"]):
            vl.insert("end", f"{v}   ({len(state['groups'][v])})")
        names = [v for v in sorted(state["groups"]) if not v.startswith("(")]
        base_cb["values"] = names
        if names and not base_v.get():
            base_v.set(names[-1])
        hard.config(
            text="Declaradas a mano:\n"
            + "\n".join(
                f"{k.split(' ')[0]}: {', '.join(v)}" for k, v in hardcoded().items()
            )
        )

    def show_rules(*_: object) -> None:
        rt.delete(*rt.get_children())
        sel = vl.curselection()
        if not sel:
            return
        v = vl.get(sel[0]).rsplit("   (", 1)[0]
        key = q.get().lower()
        for d in sorted(state["groups"][v], key=lambda d: d["id"]):
            row = (
                f"{d['id']}@{d['version']}",
                d["target"],
                d["status"],
                ",".join(_versions_of(d) or []),
            )
            if key in " ".join(row).lower():
                rt.insert("", "end", values=row)

    def refresh(*_: object) -> None:
        at.delete(*at.get_children())
        state["ok"] = False
        b, n = base_v.get(), new_v.get().strip()
        if not b or not n:
            msg.config(
                text="Elige la versión base y escribe la nueva (o lee una exportación)."
            )
        else:
            try:
                for lvl, tema, det in analyze(b, n):
                    at.insert(
                        "", "end", text=ICON[lvl], values=(tema, det), tags=(lvl,)
                    )
                state["ok"] = True
                msg.config(
                    text="✓ = se copia solo · ! = revisar a mano · ✗ = falta o está sin definir (la versión nueva nacerá con ese hueco)."
                )
            except Exception as e:  # noqa: BLE001
                msg.config(text=str(e))
        gate()

    def gate(*_: object) -> None:
        create.config(
            state=(
                "normal"
                if unlock.get() and state["ok"] and ev_v.get().strip()
                else "disabled"
            )
        )

    def pick_export() -> None:
        path = filedialog.askopenfilename(
            title="Exportación de Automation (zip)",
            filetypes=[("zip", "*.zip"), ("todos", "*.*")],
        ) or filedialog.askdirectory(title="…o carpeta de la exportación")
        if not path:
            return
        try:
            rows = inspect_export(path)
        except Exception as e:  # noqa: BLE001
            return messagebox.showerror("No se puede leer", str(e))
        ver = next((d for _, t, d in rows if t == "ExporterVersion declarada"), "")
        if ver.isdigit():
            new_v.set(ver)
        ev_v.set(ev_v.get() or Path(path).name)
        refresh()
        for i, (lvl, tema, det) in enumerate(rows):
            at.insert(
                "",
                i,
                text=ICON[lvl],
                values=("Exportación · " + tema, det),
                tags=(lvl,),
            )

    def do_create() -> None:
        b, n, doc = base_v.get(), new_v.get().strip(), ev_v.get().strip()
        try:
            plan, skipped = plan_clone(b, n, doc)
            if not KNOWN_RE.search(AUTOMATION_PY.read_text("utf-8")):
                raise RuntimeError(
                    "no encuentro KNOWN_EXPORTER_VERSIONS en automation.py; añádela a mano"
                )
        except Exception as e:  # noqa: BLE001
            return messagebox.showerror("No se puede crear", str(e))
        if not messagebox.askyesno(
            "Confirmar cambio en el catálogo",
            f"Se escribirán {len(plan)} reglas nuevas (provisionales, de {b} a {n}) y se registrará {n} en automation.py "
            f"y families.json.\n\nEsto afecta a todas las conversiones de esa versión. ¿Continuar?",
            icon="warning",
        ):
            return
        try:
            res = (
                apply_clone(plan)
                + "; registrada en: "
                + ", ".join(register_version(n) or ["(ya estaba)"])
            )
        except Exception as e:  # noqa: BLE001
            return messagebox.showerror("Error", str(e))
        reload()
        refresh()
        messagebox.showinfo(
            "Hecho",
            res
            + "\n\nSiguiente: python -m src.attrs check y python tools/run_tests.py habitual.",
        )

    btn_zip.config(command=pick_export)
    create.config(command=do_create)
    vl.bind("<<ListboxSelect>>", show_rules)
    q.trace_add("write", show_rules)
    for var in (base_v, new_v):
        var.trace_add("write", lambda *_: refresh())
    ev_v.trace_add("write", gate)
    unlock.trace_add("write", gate)
    reload()
    win.mainloop()


if __name__ == "__main__":
    if not _detach_console():
        gui()
