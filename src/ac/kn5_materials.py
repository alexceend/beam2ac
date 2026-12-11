"""Texturas difusas para un KN5 ya exportado, a partir de los materiales de BeamNG.

El KN5 que construye ``src.mesh.pure_kn5`` no lleva texturas: sus materiales ``ksPerPixel``
no tienen ranura ``txDiffuse`` y AC los pinta negros
(docs/research/informe_prueba_manual_2026-10-24.md).
Este módulo reescribe SOLO los bloques de texturas y materiales; los bytes de los nodos
(geometría, UV, jerarquía) se copian sin tocar.

Formato del KN5 (v5/v6, el mismo que leen :mod:`src.ac.kn5_inspect` y
``tools/kn5-obj-converter-main/convert.py``)::

    "sc6969" + uint32 versión (+ int32 extra si versión > 5)
    int32 nº texturas; por textura: int32 activa, cadena nombre, int32 tamaño, bytes
    int32 nº materiales; por material:
        cadena nombre, cadena shader, byte alphaBlendMode, byte alphaTested,
        int32 depthMode (versión > 4),
        int32 nº propiedades; por propiedad: cadena nombre, 10 float (valor, v2, v3, v4)
        int32 nº ranuras; por ranura: cadena sampler, int32 slot, cadena textura
    nodos (árbol)

Correspondencia BeamNG → AC (solo color difuso; sin PBR, mapas normales ni opacidad):
    1. ``diffuseMap`` del primer stage → se embebe el DDS original tal cual; una textura
       neutra de ``vehicles/common`` (:data:`NEUTRAL_COMMON_TEXTURES`, ``null.dds``
       blanco) cuenta como sin textura (paso 3: ``diffuseColor``).
    2. ``instanceDiffuse`` (pintura) → color sólido = pintura × ``diffuseColor``.
       Sin pintura resuelta (``paint_rgb=None``) el material se deja SIN textura
       (``kind="pintura_sin_resolver"``): no se inventa un color.
    3. resto → color sólido = ``diffuseColor``.
    4. ``opacityMap`` (decales: logos, letras, insignias; el mapa es una máscara de un canal) →
       textura RGBA (color del paso 1-3 con la máscara como alfa; luminancia, NO el canal alfa del DDS) y
       ``alphaBlendMode`` 1. Solo si el material NO lleva ``opacityMapUseUV`` (segundo juego de UV: el
       recorte de huecos, que se aplica a la geometría: :func:`cutout_masks`). Una máscara que no se puede leer deja el material
       como antes y lo anota en ``note``.
    Componente de 0..1 → byte ``round(c·255)``, sin conversión de gamma (no verificada).
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import struct
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Iterable

from src.jbeam import lax_json
from src.mesh.cutout import Mask, load_mask, uses_stamp
from src.safe_paths import ensure_safe_output_path

KN5_MAGIC = b"sc6969"
DUP_SUFFIX = re.compile(r"\.\d{3}$")  # duplicados de nombre: "nombre.001"


class Kn5FormatError(ValueError):
    """KN5 no válido o no soportado."""


@dataclass
class Kn5Texture:
    name: str
    data: bytes
    active: int = 1


@dataclass
class Kn5Material:
    name: str
    shader: str
    blend: int
    alpha_tested: int
    depth: int | None
    props: list[tuple[str, tuple[float, ...]]] = field(default_factory=list)
    slots: list[tuple[str, int, str]] = field(default_factory=list)


@dataclass
class Kn5Parts:
    version: int
    extra: bytes  # int32 adicional de la versión > 5 (vacío si no hay)
    textures: list[Kn5Texture]
    materials: list[Kn5Material]
    nodes: bytes  # árbol de nodos, sin interpretar


class _Cursor:
    def __init__(self, data: bytes):
        self.data, self.pos = data, 0

    def raw(self, n: int) -> bytes:
        if n < 0 or self.pos + n > len(self.data):
            raise Kn5FormatError("fin de archivo inesperado")
        out = self.data[self.pos : self.pos + n]
        self.pos += n
        return out

    def i32(self) -> int:
        return struct.unpack("<i", self.raw(4))[0]

    def string(self) -> str:
        return self.raw(self.i32()).decode("utf-8")


def _s(text: str) -> bytes:
    data = text.encode("utf-8")
    return struct.pack("<i", len(data)) + data


def split_kn5(data: bytes) -> Kn5Parts:
    c = _Cursor(data)
    if c.raw(6) != KN5_MAGIC:
        raise Kn5FormatError("cabecera inválida")
    version = struct.unpack("<I", c.raw(4))[0]
    extra = c.raw(4) if version > 5 else b""
    textures = []
    for _ in range(c.i32()):
        active = c.i32()
        name = c.string()
        textures.append(Kn5Texture(name, c.raw(c.i32()), active))
    materials = []
    for _ in range(c.i32()):
        name, shader = c.string(), c.string()
        blend, alpha = c.raw(2)
        depth = c.i32() if version > 4 else None
        props = []
        for _ in range(c.i32()):
            pname = c.string()
            props.append((pname, struct.unpack("<10f", c.raw(40))))
        slots = []
        for _ in range(c.i32()):
            sampler = c.string()
            slot = c.i32()
            slots.append((sampler, slot, c.string()))
        materials.append(Kn5Material(name, shader, blend, alpha, depth, props, slots))
    return Kn5Parts(version, extra, textures, materials, data[c.pos :])


def build_kn5(parts: Kn5Parts) -> bytes:
    # lista + join: con ``bytes +=`` cada textura copiaba todo lo anterior (cuadrático)
    out = [KN5_MAGIC, struct.pack("<I", parts.version), parts.extra]
    out.append(struct.pack("<i", len(parts.textures)))
    for t in parts.textures:
        out += (
            struct.pack("<i", t.active),
            _s(t.name),
            struct.pack("<i", len(t.data)),
            t.data,
        )
    out.append(struct.pack("<i", len(parts.materials)))
    for m in parts.materials:
        out += (
            _s(m.name),
            _s(m.shader),
            bytes([m.blend & 0xFF, m.alpha_tested & 0xFF]),
        )
        if parts.version > 4:
            out.append(struct.pack("<i", m.depth or 0))
        out.append(struct.pack("<i", len(m.props)))
        for pname, vals in m.props:
            out += (_s(pname), struct.pack("<10f", *vals))
        out.append(struct.pack("<i", len(m.slots)))
        for sampler, slot, tex in m.slots:
            out += (_s(sampler), struct.pack("<i", slot), _s(tex))
    out.append(parts.nodes)
    return b"".join(out)


def solid_dds(rgb: tuple[int, int, int], size: int = 4, alpha: int = 255) -> bytes:
    """DDS sin comprimir A8R8G8B8 (sin mipmaps) de un color sólido (opaco salvo ``alpha``)."""
    if not all(0 <= c <= 255 for c in rgb):
        raise ValueError(f"color fuera de rango {rgb}")
    flags = 0x1 | 0x2 | 0x4 | 0x8 | 0x1000  # CAPS|HEIGHT|WIDTH|PITCH|PIXELFORMAT
    header = struct.pack("<7I", 124, flags, size, size, size * 4, 0, 0) + b"\0" * 44
    pixfmt = struct.pack(
        "<8I", 32, 0x41, 0, 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000
    )  # DDPF_RGB | DDPF_ALPHAPIXELS
    caps = struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    pixel = bytes([rgb[2], rgb[1], rgb[0], alpha])  # BGRA
    return b"DDS " + header + pixfmt + caps + pixel * (size * size)


DECAL_MAX_SIDE = 2048  # lado máximo de la textura RGBA de un decal (DXT5 con mipmaps)


def _dxt5_mips(img) -> bytes:
    """DDS DXT5 con cadena completa de mipmaps (sin ellos el texto pequeño centellea). Pillow comprime cada
    nivel; la cabecera del nivel 0 se completa con el número de mipmaps."""
    from PIL import Image

    sizes = [img.size]
    while sizes[-1] != (1, 1):
        w, h = sizes[-1]
        sizes.append((max(1, w // 2), max(1, h // 2)))

    def level(size: tuple[int, int]) -> bytes:
        cur = img if size == img.size else img.resize(size, Image.LANCZOS)
        buf = io.BytesIO()
        cur.save(buf, "DDS", pixel_format="DXT5")
        return buf.getvalue()

    img.load()
    # cada nivel se reduce desde la imagen completa (mismo coste todos) y Pillow suelta
    # el GIL: en paralelo, con el mismo resultado
    with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        raws = list(pool.map(level, sizes))
    levels = [raw[128:] for raw in raws]
    hd = bytearray(raws[0][:128])
    hd[8:12] = struct.pack(
        "<I", struct.unpack_from("<I", hd, 8)[0] | 0x20000
    )  # DDSD_MIPMAPCOUNT
    hd[28:32] = struct.pack("<I", len(levels))
    hd[108:112] = struct.pack(
        "<I", struct.unpack_from("<I", hd, 108)[0] | 0x400008
    )  # COMPLEX|MIPMAP
    return bytes(hd) + b"".join(levels)


def _decal_source(
    name: str,
    base: str,
    st: dict,
    rgb: tuple[int, int, int],
    vehicle_dir: Path,
) -> tuple[DiffuseSource | None, str]:
    """Textura RGBA de un decal (``opacityMap`` como máscara). Devuelve ``(fuente, "")`` o ``(None, motivo)``
    si hay que dejar el material como estaba (máscara o difuso ilegibles)."""
    try:
        from PIL import Image
    except ImportError:  # pragma: no cover - Pillow figura en requirements.txt
        return None, "decal sin máscara de opacidad: falta Pillow"
    mfile = str(st["opacityMap"]).replace(chr(92), "/").split("/")[-1]
    mpath = vehicle_dir / mfile
    if not mpath.is_file():
        return None, f"opacityMap {mfile} ausente: material opaco"
    try:
        mask = Image.open(mpath).convert("L")
        dfile = ""
        colour_img = None
        if "diffuseMap" in st:
            dfile = str(st["diffuseMap"]).replace(chr(92), "/").split("/")[-1]
            dpath = vehicle_dir / dfile
            if dpath.is_file():
                colour_img = Image.open(dpath).convert("RGB")
            else:
                dfile = ""  # textura virtual o ausente: color plano
        size = colour_img.size if colour_img else mask.size
        if max(size) > DECAL_MAX_SIDE:
            k = DECAL_MAX_SIDE / max(size)
            size = (max(1, round(size[0] * k)), max(1, round(size[1] * k)))
        if mask.size != size:
            mask = mask.resize(size, Image.LANCZOS)
        if colour_img is None:
            colour_img = Image.new("RGB", size, rgb)
        elif colour_img.size != size:
            colour_img = colour_img.resize(size, Image.LANCZOS)
        rgba = colour_img.copy()
        rgba.putalpha(mask)
        data = _dxt5_mips(rgba)
    except (OSError, ValueError, SyntaxError) as exc:
        return (
            None,
            f"opacityMap {mfile} ilegible ({type(exc).__name__}): material opaco",
        )
    key = f"{mfile}|{dfile}|{rgb}|{size}"
    tex = "beam2ac_dec_%s.dds" % hashlib.sha1(key.encode()).hexdigest()[:12]
    note = f"decal: máscara {mfile}" + (
        f" sobre {dfile}" if dfile else f" con color {rgb}"
    )
    return DiffuseSource(name, base, "decal", tex, data, note, 1, 0), ""


def to_byte(c: float) -> int:
    return max(0, min(255, round(float(c) * 255)))


@dataclass
class DiffuseSource:
    material: str  # nombre en el KN5
    beamng_material: str
    kind: str  # "diffuseMap" | "pintura" | "diffuseColor" | "pintura_sin_resolver"
    texture_name: str | None  # None = el material se deja como estaba
    data: bytes
    note: str = ""
    # transparencia de BeamNG (material.translucent / alphaTest) → alphaBlendMode / alphaTested de AC
    # (Kunos: cristales = alphaBlendMode 1, alphaTested 0). 0 = no cambia lo que trae el KN5.
    blend: int = 0
    alpha_tested: int = 0
    # reflejos/especular heurísticos desde roughness/metallic/clearCoat de BeamNG (G2.55; sin probar en AC)
    shader: str = ""
    props: tuple[tuple[str, float], ...] = ()
    # mapa normal de BeamNG (opcional, ``normal_maps``): textura embebida y ligada a ``txNormal`` (slot 1)
    normal_name: str = ""
    normal_data: bytes = b""


# G2.24: texturas de ``vehicles/common`` (common.zip de BeamNG, no incluidas en la
# exportación) que son NEUTRAS para el color difuso: el color resultante es
# ``diffuseColor``. Lista CERRADA con el contenido comprobado (solo lectura) en
# <BeamNG.drive>/content/vehicles/common.zip:
# null.dds = 32×32 DXT5, todos los bloques ``ffff 000000000000`` (alfa 255) y
# ``ffff 0000 00000000`` (color 0xFFFF = blanco): blanco opaco ⇒ blanco × diffuseColor.
NEUTRAL_COMMON_TEXTURES: dict[str, str] = {
    "vehicles/common/null.dds": "blanco opaco 32×32 DXT5 (common.zip, G2.24)",
}


def specular_look(
    stage: dict, glossy_lens: bool = False
) -> tuple[str, tuple[tuple[str, float], ...]]:
    """(shader, props) de AC para un material de BeamNG según ``roughnessFactor``, ``metallicFactor`` y
    ``clearCoatFactor`` (+ ``instanceDiffuse`` = pintura con laca). Valores en la escala de los materiales de
    Kunos (``EXT_body`` ksSpecular 0,5, EXP 50, fresnelMaxLevel 0,5; ``EXT_glass`` EXP 550). Heurística:
    reflectante = laca > 0,3, o metal con rugosidad ≤ 0,7, o rugosidad < 0,3 (cristal, cromo).
    Los vidrios de luz no se tocan (``glossy_lens``)."""
    if glossy_lens:
        return "", ()
    clamp = lambda v, lo, hi: max(lo, min(hi, v))  # noqa: E731
    rough = float(stage.get("roughnessFactor", 1.0))
    metal = float(stage.get("metallicFactor", 0.0))
    coat = float(stage.get("clearCoatFactor", 0.0))
    if stage.get("instanceDiffuse") and coat == 0:
        coat = 1.0
    gloss = 1.0 - clamp(rough, 0.0, 1.0)
    if coat > 0.3 or (metal >= 0.5 and rough <= 0.7) or rough < 0.3:
        spec = 1.0 if coat > 0.3 else clamp(1.2 * gloss + 0.2 * metal, 0.2, 1.0)
        exp = 150.0 if coat > 0.3 else 8.0 + 450.0 * gloss * gloss
        fres = (
            0.6
            if coat > 0.3
            else clamp(0.1 + 0.5 * metal * gloss + 0.3 * gloss, 0.05, 0.8)
        )
        return "ksPerPixelReflection", (
            ("ksSpecular", round(spec, 3)),
            ("ksSpecularEXP", round(exp, 1)),
            ("fresnelC", 0.1),
            ("fresnelEXP", 3.5),
            ("fresnelMaxLevel", round(fres, 3)),
            ("isAdditive", 0.0),
        )
    return "", (
        ("ksSpecular", round(clamp(0.3 * gloss, 0.02, 0.3), 3)),
        ("ksSpecularEXP", round(8.0 + 60.0 * gloss, 1)),
    )


_VIRTUAL_COLOUR = re.compile(r"_col_0x[0-9a-fA-F]{8}\.dds$")


MAX_NORMAL_PX = 1024  # los mapas mayores se reducen (se toma 1 de cada 2, 4… píxeles) para acotar KN5 y tiempo


def _bc4_block(b: bytes) -> list[int]:
    """16 valores 0-255 de un bloque BC4 (8 bytes), orden de filas."""
    r0, r1 = b[0], b[1]
    if r0 > r1:
        pal = [r0, r1] + [((7 - i) * r0 + i * r1) // 7 for i in range(1, 7)]
    else:
        pal = [r0, r1] + [((5 - i) * r0 + i * r1) // 5 for i in range(1, 5)] + [0, 255]
    bits = int.from_bytes(b[2:8], "little")
    return [pal[(bits >> (3 * k)) & 7] for k in range(16)]


def bc5_to_rgba_dds(data: bytes) -> bytes:
    """DDS BC5 (``ATI2``) → DDS A8R8G8B8 sin comprimir con la normal completa: x = R, y = G, z = √(1 − x² − y²).
    Solo el nivel 0; se reduce hasta ``MAX_NORMAL_PX``. Comprobado por bloques frente a la definición de BC4 (tests).
    """
    h, w = struct.unpack_from("<II", data, 12)
    bw, bh = (w + 3) // 4, (h + 3) // 4
    step = 1
    while max(w, h) // step > MAX_NORMAL_PX:
        step *= 2
    ow, oh = w // step, h // step
    pix = [bytearray(ow * 4) for _ in range(oh)]
    for by in range(bh):
        for bx in range(bw):
            off = 128 + (by * bw + bx) * 16
            r = _bc4_block(data[off : off + 8])
            g = _bc4_block(data[off + 8 : off + 16])
            for k in range(16):
                px, py = bx * 4 + k % 4, by * 4 + k // 4
                if px % step or py % step or px // step >= ow or py // step >= oh:
                    continue
                x, y = r[k] / 127.5 - 1.0, g[k] / 127.5 - 1.0
                z = max(0.0, 1.0 - x * x - y * y) ** 0.5
                o = (px // step) * 4
                pix[py // step][o : o + 4] = bytes(
                    (round((z + 1) * 127.5), g[k], r[k], 255)
                )  # BGRA
    flags = 0x1 | 0x2 | 0x4 | 0x8 | 0x1000
    head = struct.pack("<7I", 124, flags, oh, ow, ow * 4, 0, 0) + bytes(44)
    pf = struct.pack(
        "<8I", 32, 0x41, 0, 32, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000
    )
    return (
        b"DDS "
        + head
        + pf
        + struct.pack("<5I", 0x1000, 0, 0, 0, 0)
        + b"".join(bytes(r) for r in pix)
    )


def _normal_map(stage: dict, vehicle_dir: Path) -> tuple[str, bytes]:
    """(nombre, bytes) del ``normalMap`` real del material o ``("", b"")``: se omiten los colores virtuales de
    Automation (``camso_col_0xff8080ff.dds`` = normal plana), los de ``vehicles/common`` y los ausentes o no DDS.
    Convención de la normal (BeamNG DirectX vs AC) SIN verificar en AC."""
    ref = str(stage.get("normalMap") or "")
    if not ref or _VIRTUAL_COLOUR.search(ref) or ref.startswith("vehicles/common"):
        return "", b""
    fname = ref.replace(chr(92), "/").split("/")[
        -1
    ]  # solo el nombre: sin rutas con ".." ni de otra unidad
    path = Path(vehicle_dir) / fname
    if not fname or not path.is_file():
        return "", b""
    data = path.read_bytes()
    if data[:4] != b"DDS ":
        return "", b""
    if data[84:88] in (
        b"ATI2",
        b"BC5U",
    ):  # BC5: dos canales, sin B: ``ksPerPixelNM`` lee xyz (Kunos usa DXT5/DXT1/RGB)
        data = bc5_to_rgba_dds(data)
    return path.name, data


def find_texture(root: Path, fname: str) -> Path | None:
    """Textura por nombre en cualquier subcarpeta. BeamNG cita ``x.color.png`` y el
    archivo real es ``x.color.DDS`` (o al revés): se prueba la misma base con
    ``.dds``/``.png`` sin distinguir mayúsculas."""
    stem = fname.rsplit(".", 1)[0].lower()
    exts = {fname.rsplit(".", 1)[-1].lower(), "dds", "png"}
    for p in root.rglob("*"):
        if p.is_file() and p.suffix[1:].lower() in exts and p.stem.lower() == stem:
            return p
    return None


def load_materials(path: Path) -> dict:
    """Materiales de BeamNG con la forma de ``<config>.materials.json``: el JSON tal
    cual o ``materials.cs`` del exportador 200409 (:mod:`src.extract.materials_cs`)."""
    if Path(path).suffix.lower() == ".cs":
        from src.extract.materials_cs import load

        return load(path).materials
    return _legacy_aliases(lax_json.load(path).value)


def _legacy_aliases(materials: dict) -> dict:
    """Materiales PBR de BeamNG (``version`` 1.5, coches actuales): el color base va en
    ``baseColorMap``/``colorMap`` y ``baseColorFactor`` en vez de ``diffuseMap`` y
    ``diffuseColor``. Se añaden esos alias (sin tocar lo que ya exista) para que el resto
    del módulo, escrito para el formato antiguo/Automation, los lea. Las exportaciones de
    Automation no llevan estas claves: sin efecto en ellas."""
    if not isinstance(materials, dict):
        return materials
    for mat in materials.values():
        for st in (mat.get("Stages") or []) if isinstance(mat, dict) else []:
            if not isinstance(st, dict):
                continue
            if "diffuseMap" not in st:
                for k in ("baseColorMap", "colorMap"):
                    if isinstance(st.get(k), str) and st[k]:
                        st["diffuseMap"] = st[k]
                        break
            if "diffuseColor" not in st and isinstance(st.get("baseColorFactor"), list):
                st["diffuseColor"] = st["baseColorFactor"]
    return materials


def material_key(
    name: str, bm: dict, dae_materials: Iterable[str] | None = None
) -> str | None:
    """Material de BeamNG de un nombre del KN5: sin el sufijo de duplicado
    (``.001``) y, si no existe tal cual, el ÚNICO nombre de BeamNG que se recorta a
    ese nombre (63 bytes, ``src.mesh.plan.trim_name``; nombres largos del 200409).

    El recorte puede juntar un material con sus variantes de luz (``…_on``, ``…_off``):
    ``dae_materials`` (``src.mesh.dae.material_names``) limita los candidatos a los que
    usa el DAE, que es de donde sale el nombre. Ambiguo ⇒ ``None`` (error)."""
    from src.mesh.plan import trim_name

    base = DUP_SUFFIX.sub("", name)
    if base in bm:
        return base
    allowed = set(dae_materials) if dae_materials is not None else None
    hits = [k for k in bm if trim_name(k) == base and (allowed is None or k in allowed)]
    return hits[0] if len(hits) == 1 else None


def upper_layer_paint(
    kn5_material_names: list[str],
    materials: Path,
    dae_materials: Iterable[str] | None = None,
) -> list[str]:
    """Materiales del KN5 con ``instanceDiffuse`` en una capa distinta de la 0. Su
    mezcla de capas no está verificada: :func:`diffuse_sources` usa la capa 0 (decisión
    del usuario en G2.24) y quien llama debe avisar."""
    bm = load_materials(materials)
    out = []
    for name in kn5_material_names:
        key = material_key(name, bm, dae_materials)
        stages = ((bm.get(key) or {}).get("Stages") or [{}]) if key else [{}]
        if any(isinstance(s, dict) and s.get("instanceDiffuse") for s in stages[1:]):
            out.append(name)
    return out


def cutout_masks(
    kn5_material_names: list[str],
    materials_json: Path,
    vehicle_dir: Path,
    dae_materials: Iterable[str] | None = None,
) -> tuple[dict[str, Mask], list[str]]:
    """``({material del KN5: máscara de recorte}, avisos)`` según la capa 0 (:mod:`src.mesh.cutout`)."""
    bm = load_materials(materials_json)
    out: dict[str, Mask] = {}
    cache: dict[str, Mask | None] = {}
    issues: list[str] = []
    for name in kn5_material_names:
        key = material_key(name, bm, dae_materials)
        stage = ((bm.get(key) or {}).get("Stages") or [{}])[0] if key else {}
        if not uses_stamp(stage):
            continue
        fname = str(stage["opacityMap"]).replace(chr(92), "/").split("/")[-1]
        if fname not in cache:
            try:
                cache[fname] = load_mask(Path(vehicle_dir) / fname)
            except (OSError, ValueError, SyntaxError) as exc:
                cache[fname] = None
                issues.append(
                    f"recorte {fname} ilegible ({type(exc).__name__}): sin huecos"
                )
        mask = cache[fname]
        if mask is not None:
            out[name] = mask
    return out, issues


def diffuse_sources(
    kn5_material_names: list[str],
    materials_json: Path,
    vehicle_dir: Path,
    paint_rgb: tuple[float, float, float] | None,
    dae_materials: Iterable[str] | None = None,
    opaque_materials: Iterable[str] = (),
    translucent_glass: bool = False,
    specular: bool = True,
    normal_maps: bool = False,
    lens_functions: dict[str, str] | None = None,
    decals: bool = True,
) -> list[DiffuseSource]:
    """Fuente de color difuso de cada material del KN5.

    ``lens_functions`` (material de luz → función, de ``lights.light_functions``; solo coches sin perfil
    propio): un vidrio de luz (``fixtureglass``) translúcido en BeamNG se deja translúcido (``alphaBlendMode``
    1, alfa de ``diffuseColor``) si OTRO material de luz (bombilla, reflector) con la misma función lleva
    el brillo; si no, sigue opaco (su emisión no se atenúa). Sin probar en AC.

    Falla si algún material no tiene equivalente en BeamNG. ``paint_rgb`` solo se usa
    en los materiales ``instanceDiffuse``; con ``None`` esos quedan sin textura.
    ``materials_json`` puede ser también ``materials.cs`` (:func:`load_materials`).
    """
    bm = load_materials(materials_json)
    opaque = set(
        opaque_materials
    )  # p. ej. vidrios de luz del glowMap: su emisión no debe atenuarse con el alfa
    out: list[DiffuseSource] = []
    decal_failed: dict[str, str] = {}
    decal_memo: dict[tuple, tuple[DiffuseSource | None, str]] = {}
    for name in kn5_material_names:
        base = material_key(name, bm, dae_materials)
        if base is None:
            from src import lenient

            if not lenient.enabled():
                raise Kn5FormatError(f"material sin equivalente en BeamNG: {name}")
            lenient.note(
                "material_missing",
                name,
                "material del DAE sin definición en los materials.json",
                "se deja el material por defecto del KN5 (sin textura)",
            )
            out.append(
                DiffuseSource(
                    name, name, "sin_definicion", None, b"", "sin definición en BeamNG"
                )
            )
            continue
        stages = bm[base].get("Stages") or [{}]
        st = stages[0]
        colour = list(st.get("diffuseColor", [1, 1, 1, 1]))[:3]
        # vidrios de luz: los del glowMap y, por nombre, los ``fixtureglass`` de Automation (también si el
        # glowMap no se pudo leer o en la ruta de ``assemble``): su emisión no debe atenuarse con el alfa
        is_lens = base in opaque or "fixtureglass" in base.lower()
        # DESACTIVADO por defecto (2026-11-25): el cristal de BeamNG tiene alfa 0,10 (``carwindows_transparent``) y
        # en AC deja el habitáculo «completamente transparente»; opaco oscuro se veía bien (prueba del usuario)
        translucent = (
            translucent_glass and bool(bm[base].get("translucent")) and not is_lens
        )
        if (
            lens_functions
            and "fixtureglass" in base.lower()
            and bm[base].get("translucent")
            and base in lens_functions
        ):
            carrier = {
                f
                for m, f in lens_functions.items()
                if "fixtureglass" not in m.lower() and f == lens_functions[base]
            }
            translucent = bool(carrier)
        # 200409 (nombres ``tempNN``): el cristal ahumado de una lámpara, con alfa propia; opaco tapa su interior
        # lámpara = tiene variante encendida ``_on`` (las ventanas no); no depende de que salgan las luces
        if (
            f"{base}_on" in bm
            and "fixture" not in base.lower()
            and bm[base].get("translucent")
            and uses_stamp(st)
            and any(a < 0.9 for a in list(st.get("diffuseColor", []))[3:4])
        ):
            translucent = True
        blend = 1 if translucent else 0
        # alphaTest NO se traslada: el exportador de Automation lo pone en true en casi todos los materiales
        # (alphaRef 84/255) aunque sean opacos, y con la alfa del DDS (a veces brillo) abriría agujeros
        alpha_tested = 0
        # opacidad de un material translúcido de color plano: alfa de diffuseColor (o opacityFactor)
        a_src = st.get(
            "opacityFactor", (st.get("diffuseColor") or [1, 1, 1, 1])[3:4] or [1]
        )
        a_src = a_src if isinstance(a_src, (int, float)) else a_src[0]
        if translucent:
            from src import lenient as _len

            if _len.enabled():  # cristal tintado, no invisible (BeamNG: alfa ~0,1)
                a_src = max(float(a_src), 0.35)
        alpha8 = to_byte(a_src) if translucent else 255
        if str(st.get("diffuseMap", "")) in NEUTRAL_COMMON_TEXTURES:
            st = {k: v for k, v in st.items() if k != "diffuseMap"}
        if decals and st.get("opacityMap") and not uses_stamp(st):
            if st.get("instanceDiffuse") and paint_rgb is not None:
                drgb = tuple(to_byte(p * c) for p, c in zip(paint_rgb, colour))
            else:
                drgb = tuple(to_byte(c) for c in colour)
            if st.get("instanceDiffuse") and paint_rgb is None:
                src, why = None, ""  # sin pintura: sigue el camino de siempre
            else:
                # solo dependen de los dos mapas y del color: comprimir una vez
                dkey = (str(st["opacityMap"]), str(st.get("diffuseMap")), drgb)
                if dkey not in decal_memo:
                    decal_memo[dkey] = _decal_source(
                        name, base, st, drgb, vehicle_dir  # type: ignore[arg-type]
                    )
                src, why = decal_memo[dkey]
                if src is not None:
                    src = replace(src, material=name, beamng_material=base)
            if src is not None:
                out.append(src)
                continue
            if why:
                decal_failed[name] = why
        if "diffuseMap" in st:
            fname = str(st["diffuseMap"]).replace(chr(92), "/").split("/")[-1]
            path = vehicle_dir / fname
            if not path.is_file():
                from src import lenient as _len

                if (
                    _len.enabled()
                ):  # mejor esfuerzo: la textura puede estar en otra carpeta
                    hit = find_texture(Path(vehicle_dir), fname)
                    if hit is not None:
                        path, fname = hit, hit.name
            if not path.is_file():
                # textura virtual de BeamNG (``<base>_lerpto_0xAARRGGBB_<%>.dds``: la genera el
                # juego): un material sin ese fichero no debe tirar TODAS las texturas. Cualquier
                # otro fichero ausente sigue siendo error (no se degrada en silencio).
                m = re.search(r"_lerpto_0x([0-9a-fA-F]{8})_(\d+)\.dds$", fname)
                from src import lenient as _len

                if not m and not _len.enabled():
                    raise Kn5FormatError(f"{name}: falta {path}")
                if (
                    m is None
                ):  # mejor esfuerzo: textura ausente, color plano del material
                    rgb = tuple(to_byte(c) for c in colour)
                    why = f"textura {fname} ausente: color plano del material"
                    _len.note("texture_missing", name, f"falta {fname}", "color plano")
                elif (
                    int(m[2]) == 100
                ):  # 100 %: el color destino, sin depender de la base
                    argb = int(m[1], 16)
                    rgb = ((argb >> 16) & 255, (argb >> 8) & 255, argb & 255)
                    why = (
                        f"textura virtual {fname} (lerp 100 %): color plano del destino"
                    )
                else:  # la base no se conoce: el color del material
                    rgb = tuple(to_byte(c) for c in colour)
                    why = f"textura virtual {fname} (lerp parcial): color plano del material"
                out.append(
                    DiffuseSource(
                        name,
                        base,
                        "diffuseColor",
                        "beam2ac_col_%02x%02x%02x.dds" % rgb,
                        solid_dds(rgb),  # type: ignore[arg-type]
                        why,
                        blend,
                        alpha_tested,
                    )
                )
                continue
            data = path.read_bytes()
            if data[:4] != b"DDS ":
                from src import lenient as _len

                if not (_len.enabled() and data[1:4] == b"PNG"):
                    raise Kn5FormatError(f"{name}: {fname} no es DDS")
            note = (
                ""
                if all(abs(c - 1) < 1e-6 for c in colour)
                else (f"diffuseColor {colour} no aplicado sobre la textura")
            )
            out.append(
                DiffuseSource(
                    name, base, "diffuseMap", fname, data, note, blend, alpha_tested
                )
            )
            continue
        if st.get("instanceDiffuse"):
            if paint_rgb is None:
                out.append(
                    DiffuseSource(
                        name,
                        base,
                        "pintura_sin_resolver",
                        None,
                        b"",
                        "instanceDiffuse sin pintura resuelta: sin textura",
                    )
                )
                continue
            rgb = tuple(to_byte(p * c) for p, c in zip(paint_rgb, colour))
            kind = "pintura"
        else:
            rgb = tuple(to_byte(c) for c in colour)
            kind = "diffuseColor"
        tex = "beam2ac_col_%02x%02x%02x.dds" % rgb
        if alpha8 != 255:
            tex = tex[:-4] + "_a%02x.dds" % alpha8
        dds = solid_dds(rgb, alpha=alpha8)  # type: ignore[arg-type]
        out.append(DiffuseSource(name, base, kind, tex, dds, "", blend, alpha_tested))
    for i, d in enumerate(out):
        if d.material in decal_failed:
            out[i] = replace(d, note=(d.note + " " + decal_failed[d.material]).strip())
    if specular:
        for i, d in enumerate(out):
            if d.texture_name is None:
                continue
            st0 = (bm[d.beamng_material].get("Stages") or [{}])[0]
            lens = (
                d.beamng_material in opaque
                or "fixtureglass" in d.beamng_material.lower()
            )
            shader, props = specular_look(st0, glossy_lens=lens)
            nn, nd = "", b""
            # ``ksPerPixelReflection`` (Kunos) no usa txNormal: solo materiales sin reflejo propio
            if normal_maps and shader != "ksPerPixelReflection" and not lens:
                nn, nd = _normal_map(st0, vehicle_dir)
                if nn:
                    shader = "ksPerPixelNM"
                    props = props + (("nmObjectSpace", 0.0),)
            out[i] = replace(
                d, shader=shader, props=props, normal_name=nn, normal_data=nd
            )
    return out


def paint_dependent_materials(
    kn5_material_names: list[str],
    materials_json: Path,
    dae_materials: Iterable[str] | None = None,
) -> list[str]:
    """Materiales del KN5 cuyo color depende de la pintura (``instanceDiffuse`` en el
    primer stage, el mismo criterio que :func:`diffuse_sources`)."""
    bm = load_materials(materials_json)
    out = []
    for name in kn5_material_names:
        key = material_key(name, bm, dae_materials)
        m = bm.get(key) if key else None
        stages = (m or {}).get("Stages") or [{}]
        if isinstance(stages[0], dict) and stages[0].get("instanceDiffuse"):
            out.append(name)
    return out


def apply_diffuse(parts: Kn5Parts, sources: list[DiffuseSource]) -> Kn5Parts:
    """Embebe cada textura una vez y liga ``txDiffuse`` (slot 0) en cada material."""
    by_mat = {s.material: s for s in sources}
    if set(by_mat) != {m.name for m in parts.materials}:
        raise Kn5FormatError("las fuentes no cubren exactamente los materiales del KN5")
    textures = list(parts.textures)
    known = {t.name: t.data for t in textures}
    materials = []
    for m in parts.materials:
        s = by_mat[m.name]
        if s.texture_name is None:  # sin fuente decidida: material intacto
            materials.append(m)
            continue
        if s.texture_name in known and known[s.texture_name] != s.data:
            raise Kn5FormatError(
                f"dos texturas distintas con el nombre {s.texture_name}"
            )
        if s.texture_name not in known:
            textures.append(Kn5Texture(s.texture_name, s.data))
            known[s.texture_name] = s.data
        slots = [x for x in m.slots if x[0] != "txDiffuse"] + [
            ("txDiffuse", 0, s.texture_name)
        ]
        if s.normal_name:
            if s.normal_name in known and known[s.normal_name] != s.normal_data:
                raise Kn5FormatError(
                    f"dos texturas distintas con el nombre {s.normal_name}"
                )
            if s.normal_name not in known:
                textures.append(Kn5Texture(s.normal_name, s.normal_data))
                known[s.normal_name] = s.normal_data
            slots = [x for x in slots if x[0] != "txNormal"] + [
                ("txNormal", 1, s.normal_name)
            ]
        props = list(m.props)
        for pname, value in s.props:  # sustituye o añade (las demás se conservan)
            props = [p for p in props if p[0] != pname]
            props.append((pname, (float(value),) + (0.0,) * 9))
        if s.shader and s.shader == "ksPerPixelReflection":
            for pname, value in (("ksAlphaRef", 0.0), ("ksEmissive", 0.0)):
                if not any(p[0] == pname for p in props):
                    props.append((pname, (value,) + (0.0,) * 9))
        materials.append(
            Kn5Material(
                m.name,
                s.shader or m.shader,
                s.blend or m.blend,
                s.alpha_tested or m.alpha_tested,
                m.depth,
                props,
                slots,
            )
        )
    return Kn5Parts(parts.version, parts.extra, textures, materials, parts.nodes)


def mark_transparent_meshes(kn5: bytes) -> bytes:
    """Marca como transparentes las mallas de materiales con ``alphaBlendMode``: AC las dibuja después de las opacas
    (así lo llevan los KN5 de Kunos); sin la marca tapan o desaparecen según el orden de dibujo.
    """
    from src.ac.kn5_tree import dump, load, read_mesh, walk

    parts, root = load(kn5)
    changed = False
    for node, _ in walk(root):
        if node.type == 2 and parts.materials[read_mesh(node).material].blend:
            node.payload = node.payload[:2] + b"" + node.payload[3:]
            changed = True
    return dump(parts, root) if changed else kn5


def write_with_diffuse(src: Path, dst: Path, sources: list[DiffuseSource]) -> Path:
    parts = split_kn5(Path(src).read_bytes())
    target = ensure_safe_output_path(dst)
    target.write_bytes(build_kn5(apply_diffuse(parts, sources)))
    return target
