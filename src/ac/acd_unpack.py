"""Desempaquetado LOCAL de ``data.acd`` de un coche del propio usuario (2026-12-02, decisión del autor).

REQUISITO: el juego debe ser una copia del propio usuario, adquirida legítimamente. Los archivos de AC no son nuestros ni
se distribuyen: esto solo automatiza en local lo que se haría a mano con Content Manager o QuickBMS.
Solo se usa cuando el usuario pulsa el botón de la aplicación y ningún coche de ``content/cars`` tiene ``data/``
desempaquetado: se descifra el ``data.acd`` de UN coche de su instalación y se escribe su ``data/`` en una carpeta
local de ``output/`` (nunca en la instalación de AC, nunca en git: ``output/`` está fuera del repositorio). El
contenido es de Kunos: solo para esa copia local, sin redistribuir ni versionar. El formato es el de las
herramientas comunitarias de ``data.acd`` (clave derivada del nombre de la carpeta; cada byte va en 4 bytes).
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

from src.safe_paths import ensure_safe_output_path


class AcdError(ValueError):
    pass


def _c_div(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def key_for(folder: str) -> list[int]:
    """Ocho bytes de clave derivados del nombre de la carpeta del coche."""
    a = [ord(c) for c in folder]
    n = len(a)
    k1 = sum(a) & 0xFF
    k2 = 0
    for i in range(0, n - 1, 2):
        k2 = k2 * a[i] - a[i + 1]
    k3 = 0
    for i in range(1, n - 3, 3):
        k3 = _c_div(k3 * a[i], a[i + 1] + 0x1B) - 0x1B - a[i - 1]
    k4 = 0x1683
    for i in range(1, n):
        k4 -= a[i]
    k5 = 0  # no se calcula: se busca entre 256 valores (ver ``read_acd``)
    k6 = 0x65
    for i in range(0, n - 2, 2):
        k6 -= a[i]
    k7 = 0xAB
    for i in range(0, n - 2, 2):
        k7 %= a[i]
    k8 = 0xAB
    for i in range(1, n - 1):
        k8 = _c_div(k8, a[i]) + a[i + 1]
    return [k & 0xFF for k in (k1, k2, k3, k4, k5, k6, k7, k8)]


_RESERVED = re.compile(r"(?i)^(con|prn|aux|nul|com[0-9]|lpt[0-9])$")


def _safe_name(name: str) -> bool:
    """Nombre plano y seguro también en Windows: sin rutas, ``:``, ``..``, punto o espacio final ni nombres de
    dispositivo (``CON``, ``nul.ini``…)."""
    return bool(
        _NAME.fullmatch(name)
        and ".." not in name
        and not name.endswith((".", " "))
        and not _RESERVED.match(name.split(".")[0].strip())
    )


def _entries(raw: bytes) -> list[tuple[str, bytes]]:
    pos = 8 if len(raw) >= 8 and struct.unpack_from("<i", raw, 0)[0] == -1111 else 0
    out: list[tuple[str, bytes]] = []
    seen: set[str] = set()
    try:
        while pos < len(raw):
            (nl,) = struct.unpack_from("<i", raw, pos)
            pos += 4
            if not 0 < nl < 256:
                raise AcdError("nombre de entrada no válido")
            name = raw[pos : pos + nl].decode("utf-8")
            pos += nl
            (size,) = struct.unpack_from("<i", raw, pos)
            pos += 4
            if size < 0 or pos + size * 4 > len(raw):
                raise AcdError("tamaño de entrada no válido")
            if not _safe_name(name) or name.lower() in seen:
                raise AcdError(f"nombre de entrada sospechoso: {name!r}")
            seen.add(name.lower())
            out.append((name, raw[pos : pos + size * 4 : 4]))
            pos += size * 4
    except (struct.error, UnicodeDecodeError) as exc:
        raise AcdError(f"data.acd ilegible: {exc}") from None
    return out


def _decrypt(body: bytes, key: bytes) -> bytes:
    return bytes((b - key[i % len(key)]) & 0xFF for i, b in enumerate(body))


_NAME = re.compile(
    r"[A-Za-z0-9_][A-Za-z0-9_. \-]*"
)  # sin rutas, ``:`` ni ``..`` (mods = entrada no confiable)
_LUT_LINE = re.compile(
    r"^\s*-?[0-9.eE+\-]+\s*\|\s*-?[0-9.eE+\-]+\s*(;.*)?$|^\s*(;.*)?$"
)
_INI_LINE = re.compile(
    r"^(\[[A-Za-z0-9_]+\]\s*(;.*)?|[A-Za-z0-9_.:\- ]+=.*|[;/#].*|\s*)$"
)


def _is_ini(b: bytes) -> bool:
    """Líneas ``[SECCIÓN]`` (con comentario opcional), ``CLAVE=valor``, comentario o vacías; sin caracteres de control
    (un descifrado con la clave mal en un solo carácter deja basura que rompe alguna línea). Latin-1 para los acentos
    de los comentarios."""
    if not b or any(c < 32 and c not in (9, 10, 13) or c == 127 for c in b):
        return False
    return all(_INI_LINE.match(x) for x in b.decode("latin-1").splitlines())


def _valid(name: str, body: bytes) -> bool:
    if name.lower().endswith(".ini"):
        return _is_ini(body)
    try:
        text = body.decode("ascii")
    except UnicodeDecodeError:
        return False
    return all(_LUT_LINE.match(x) for x in text.splitlines())


def read_acd(path: Path, folder: str) -> dict[str, bytes]:
    """``{nombre: contenido}`` de un ``data.acd``; ``AcdError`` si el formato no es el esperado.

    La clave son 8 números (de ellos, ``k5`` se busca: el descifrado correcto del primer ``.ini`` es texto ASCII).
    """
    entries = _entries(path.read_bytes())
    probes = [(n, b) for n, b in entries if n.lower().endswith((".ini", ".lut")) and b]
    if not any(n.lower().endswith(".ini") for n, _ in probes):
        raise AcdError("sin ningún .ini con el que comprobar la clave")
    base = key_for(folder.lower())  # AC usa el nombre en minúsculas
    good = []
    for k5 in range(256):
        base[4] = k5
        cand = "-".join(str(k) for k in base).encode("ascii")
        if all(_valid(n, _decrypt(b, cand)) for n, b in probes):
            good.append(cand)
    if (
        len(good) != 1
    ):  # ninguna o ambigua: mejor fallar que escribir valores con un dígito cambiado
        raise AcdError(
            "clave no determinada: el data.acd no tiene el formato esperado"
            if not good
            else f"clave ambigua ({len(good)} candidatas)"
        )
    key = good[0]
    return {n: _decrypt(b, key) for n, b in entries}


def unpack_car(car_dir: Path, dest_root: Path) -> Path:
    """Escribe ``dest_root/<coche>/data/*`` desde ``car_dir/data.acd``; devuelve esa carpeta ``data``."""
    acd = car_dir / "data.acd"
    if not acd.is_file():
        raise AcdError(f"{car_dir.name}: sin data.acd")
    files = read_acd(acd, car_dir.name)
    if not any(n.lower() == "car.ini" for n in files):
        raise AcdError(f"{car_dir.name}: el descifrado no dio un data/ válido")
    out = dest_root / car_dir.name / "data"
    for name, body in files.items():
        target = ensure_safe_output_path(out / name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
    return out
