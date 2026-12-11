"""Orquestación del audio: WAV de origen → plan → banco de sonido listo para AC, sin programas externos.

La salida (``<out>/prebuilt/{<car_id>.bank, GUIDs.txt, audio_build.json}``) es exactamente lo
que ``src.ac.audio.load_prebuilt`` y ``export --audio-bank`` ya consumen: un banco generado y
uno manual siguen el MISMO camino de exportación. El banco se genera en Python
(:mod:`src.audio.engine_gen`) sobre el esqueleto versionado de ``src/audio/data``.
"""

from __future__ import annotations

import array
import hashlib
import json
import math
import shutil
from pathlib import Path
from typing import Any

from src.audio.plan import build_plan
from src.extract.audio_sources import scan_audio
from src.safe_paths import new_output_dir

BUILD_META = "audio_build.json"

# Los WAV de cada coche llegan a niveles muy distintos (pico -25…0 dBFS); los más
# flojos sonaban ~20 dB bajo los coches de Kunos. Ganancia = TARGET/pico, solo hacia
# arriba y con tope. -6 dBFS: con -3 el evento interior saturaba al renderizar.
TARGET_PEAK = 10 ** (-6 / 20)
MAX_GAIN = 10 ** (30 / 20)  # +30 dB: no amplificar sin límite un WAV casi mudo


def normalize(
    wavs: dict[str, tuple[int, bytes]],
) -> tuple[dict[str, tuple[int, bytes]], float]:
    """(WAV amplificados, ganancia en dB). UNA ganancia para todo el coche: la
    diferencia entre carga y retención y los fundidos entre rpm se conservan."""
    peak = max(
        (abs(v) for _, pcm in wavs.values() for v in array.array("h", pcm)), default=0
    )
    gain = min(max(TARGET_PEAK * 32767 / peak, 1.0), MAX_GAIN) if peak else 1.0
    if gain == 1.0:
        return wavs, 0.0
    out = {
        f: (
            rate,
            array.array(
                "h", [round(v * gain) for v in array.array("h", pcm)]
            ).tobytes(),
        )
        for f, (rate, pcm) in wavs.items()
    }
    return out, 20 * math.log10(gain)


class _Reused(Exception):
    """Salida del bloque de construcción cuando se reutiliza un banco."""


def ladder(
    plan_status: str = "sin_fuente",
    project: bool = False,
    bank: bool = False,
    installed: bool = False,
    detected: bool | None = None,
) -> dict[str, Any]:
    """Escalera única de estados (informe de exportación, inspección y UI). Cada peldaño solo
    es cierto si ocurrió; «escuchado» y «validado en AC» nunca los marca el código."""
    usable = plan_status in ("listo", "listo_con_fallback")
    st = {
        "detectado": plan_status != "sin_fuente" if detected is None else detected,
        "validado": usable,
        "plan_generado": usable,
        "proyecto_generado": project,
        "banco_construido": bank,
        "instalado_en_exportacion": installed,
        "escuchado": False,
        "validado_en_ac": False,
        "validado_acusticamente": False,
    }
    reached = [k for k, v in st.items() if v]
    return {"stages": st, "state": reached[-1] if reached else "sin_fuente"}


MAX_ZIP_MEMBER = (
    512 << 20
)  # un WAV de motor pesa decenas de MiB; esto frena una bomba de compresión
MAX_ZIP_AUDIO = 2 << 30
MAX_ZIP_ENTRIES = 20000


def extract_zip_audio(zip_path: Path | str, dest: Path) -> Path:
    """Copia ``art/sound/`` de un zip de mod a ``dest`` (si ya existe, se reutiliza) y devuelve la raíz
    que espera ``scan_audio``. Solo extrae miembros bajo ``art/sound/`` y nunca fuera de ``dest``.
    """
    import zipfile

    from src.safe_paths import ensure_safe_output_path

    dest = ensure_safe_output_path(dest)
    done = dest / ".extraido"  # sin la marca, una extracción interrumpida se rehace
    if done.is_file():
        return dest
    total = 0
    with zipfile.ZipFile(zip_path) as z:
        if len(z.infolist()) > MAX_ZIP_ENTRIES:
            raise ValueError(f"el zip tiene más de {MAX_ZIP_ENTRIES} entradas")
        for info in z.infolist():
            parts = Path(info.filename.replace("\\", "/")).parts
            low = [p.lower() for p in parts]
            # el mod puede llevar una carpeta raíz antes de art/sound
            i = next(
                (k for k in range(len(low) - 1) if low[k : k + 2] == ["art", "sound"]),
                None,
            )
            if info.is_dir() or i is None or ".." in parts:
                continue
            target = dest.joinpath(*parts[i:])
            if not target.resolve().is_relative_to(dest.resolve()):
                continue
            total += info.file_size
            if info.file_size > MAX_ZIP_MEMBER or total > MAX_ZIP_AUDIO:
                raise ValueError(f"audio del zip demasiado grande ({total >> 20} MiB)")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
    done.parent.mkdir(parents=True, exist_ok=True)
    done.write_text("ok", "utf-8")
    return dest


def _build(spec: dict[str, Any], out: Path, car_id: str) -> tuple[Path, float]:
    """Banco de coche (``engine_gen`` sobre el esqueleto versionado) en ``out/prebuilt``."""
    from src.ac.audio import AudioInputError, load_prebuilt
    from src.audio import bank_graph, engine_gen
    from src.audio.bank_patch import read_wav_mono16

    wavs, gain_db = normalize(
        {f: read_wav_mono16(Path(f)) for f in spec["audio_files"]}
    )
    raw, guids = engine_gen.generate_from_skeleton(spec, wavs.__getitem__)
    problems = bank_graph.check_consistency(raw)
    if problems:
        raise ValueError(f"banco generado incoherente: {problems[:3]}")
    dst = out / "prebuilt"
    dst.mkdir(exist_ok=False)
    (dst / f"{car_id}.bank").write_bytes(raw)
    (dst / "GUIDs.txt").write_text(guids, encoding="utf-8")
    try:
        audio = load_prebuilt(dst, car_id)
    except AudioInputError as exc:
        raise ValueError(f"banco inválido: {exc}") from exc
    expected = set(spec["secondary"]) | set(spec["engine"])
    if set(audio.events) != expected:
        raise ValueError("los eventos del banco no coinciden con el spec")
    (out / "spec.json").write_text(json.dumps(spec, indent=1), encoding="utf-8")
    (dst / BUILD_META).write_text(
        json.dumps(
            {
                "generator": "src.audio.engine_gen",
                "car_id": car_id,
                "skeleton": json.loads(
                    (engine_gen.DATA / "skeleton_provenance.json").read_text("utf-8")
                ),
                "bank_sha256": hashlib.sha256(raw).hexdigest(),
                "reuse_key": None,
                "gain_db": round(gain_db, 2),
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    return dst, gain_db


def _audio_root(vehicle_dir: Path) -> Path:
    root = Path(vehicle_dir)
    if not (root / "art" / "sound").is_dir() and root.parent.name == "vehicles":
        root = root.parent.parent
    return root


def ensure_wavs(
    vehicle_dir: Path | str, work: Path, car_id: str
) -> tuple[Path, str | None]:
    """Las exportaciones recientes de Automation (230110…) guardan las muestras de motor
    como MP3/Ogg con extensión ``.wav`` (cabecera ``ID3``/``OggS``): el generador de bancos
    exige RIFF/WAVE y las descartaba TODAS (el coche salía sin sonido). Si hay alguna así y
    ``ffmpeg`` está en el PATH, se hace una copia de ``art/sound`` con WAV PCM reales y se
    devuelve su raíz; si no hay ``ffmpeg`` se devuelve el origen y el motivo."""
    import shutil
    import subprocess

    root = _audio_root(Path(vehicle_dir))
    snd = root / "art" / "sound"
    if not snd.is_dir():
        return Path(vehicle_dir), None
    bad = []
    for f in snd.rglob("*"):
        if not f.is_file() or f.suffix.lower() not in (".wav", ".ogg", ".mp3", ".flac"):
            continue
        with open(f, "rb") as fh:
            head = fh.read(12)
        if head[:4] != b"RIFF" or head[8:12] != b"WAVE":
            bad.append(f)
    if not bad:
        return Path(vehicle_dir), None
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return Path(vehicle_dir), (
            f"{len(bad)} muestras .wav no son RIFF/WAVE (MP3/Ogg con extensión .wav) y no "
            "hay ffmpeg en el PATH para convertirlas"
        )
    from src.safe_paths import claim_output_dir

    new_root = claim_output_dir(Path(work) / f"_wavsrc_{car_id}")
    dst_snd = new_root / "art" / "sound"
    failed: list[str] = []
    for f in snd.rglob("*"):
        if not f.is_file():
            continue
        rel = f.relative_to(snd)
        tgt = dst_snd / rel
        tgt.parent.mkdir(parents=True, exist_ok=True)
        if f in bad:
            if tgt.exists():
                continue
            r = subprocess.run(
                [
                    ffmpeg,
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(f),
                    "-acodec",
                    "pcm_s16le",
                    "-f",
                    "wav",
                    str(tgt),
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if r.returncode != 0:
                failed.append(f"{rel}: {r.stderr.strip()[:120]}")
                tgt.unlink(missing_ok=True)
        elif not tgt.exists():
            shutil.copyfile(f, tgt)
    note = f"{len(bad) - len(failed)} muestras MP3/Ogg convertidas a WAV con ffmpeg"
    if failed:
        note += f"; {len(failed)} no se pudieron convertir ({failed[0]})"
    return new_root, note


def run(
    vehicle_dir: Path | str,
    car_id: str,
    out: Path | str,
    idle_rpm: float | None = None,
    limiter_rpm: float | None = None,
    build: bool = True,
) -> dict[str, Any]:
    """Genera ``out`` (carpeta NUEVA). Con ``build=False`` solo deja el plan (``spec.json``) sin
    generar el banco; no simula nada."""
    vehicle_dir, transcode_note = ensure_wavs(vehicle_dir, Path(out).parent, car_id)
    scan = scan_audio(vehicle_dir)
    if transcode_note:
        scan.setdefault("problems", []).append(transcode_note)
    plan = build_plan(scan, car_id, idle_rpm, limiter_rpm)
    report: dict[str, Any] = {
        "car_id": car_id,
        "source": scan.get("root"),
        "plan_status": plan["status"],
        "warnings": plan.get("warnings", []),
        "dropped": plan.get("dropped", []),
        "rpm_range": plan.get("rpm_range"),
        "series_used": plan.get("series_used"),
        "wav": plan.get("wav", {}),
        "error": None,
    }
    project = bank = False
    out = Path(out)
    if plan["status"] in ("listo", "listo_con_fallback"):
        out = new_output_dir(out)
        try:
            if build:
                prebuilt, gain_db = _build(plan["spec"], out, car_id)
                report["prebuilt"] = str(prebuilt)
                report["gain_db"] = round(gain_db, 2)
                project = bank = True
                report["note"] = (
                    f"banco generado (src.audio.engine_gen), volumen {gain_db:+.1f} dB"
                )
            else:
                (out / "spec.json").write_text(
                    json.dumps(plan["spec"], indent=1), encoding="utf-8"
                )
                project = True
                report["note"] = "construcción no pedida: solo el plan (spec.json)"
        except (
            Exception
        ) as exc:  # noqa: BLE001 - cualquier fallo del generador se informa
            report["error"] = f"{type(exc).__name__}: {exc}"
            shutil.rmtree(out, ignore_errors=True)
    report.update(ladder(plan["status"], project, bank))
    if project:
        (out / "audio_report.json").write_text(
            json.dumps(report, indent=1, default=str), encoding="utf-8"
        )
    report["out"] = str(out)
    return report
