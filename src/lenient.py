"""Modo «mejor esfuerzo» (opt-in): convertir coches que no encajan con ninguna versión
conocida del exportador / formato.

Por defecto NO está activo: lo no resuelto sigue siendo un bloqueo, nunca un 0. Con
``Project.best_effort`` cada punto que antes lanzaba un error por «semántica no
verificada» o datos ausentes puede, en su lugar, tomar un valor de reserva y dejar un
registro con :func:`note`. Los registros se guardan por etapa (``approximations.json``) y
el exportador los sube al informe y al manifiesto: el veredicto nunca es «completo».
"""

from __future__ import annotations

import contextlib
import contextvars
import re
from typing import Iterator

_NOTES: contextvars.ContextVar[list[dict[str, str]] | None] = contextvars.ContextVar(
    "beam2ac_lenient_notes", default=None
)


_ABS_PATH = re.compile(r"""[A-Za-z]:[\\/][^\s'"<>|]*|/(?:home|Users)/[^\s'"<>|]*""")
_SEP = re.compile(r"[\\/]")


def _clean(text: str) -> str:
    """Quita rutas absolutas (privacidad): deja solo el último componente."""
    return _ABS_PATH.sub(
        lambda m: _SEP.split(m.group(0).rstrip(chr(92) + "/"))[-1], text
    )


def enabled() -> bool:
    return _NOTES.get() is not None


def note(kind: str, where: str, detail: str, fallback: str) -> None:
    """Registra una aproximación (no hace nada fuera del modo mejor esfuerzo)."""
    notes = _NOTES.get()
    if notes is not None:
        item = {
            "kind": kind,
            "where": _clean(str(where)),
            "detail": _clean(str(detail)),
            "fallback": _clean(str(fallback)),
        }
        if item not in notes:
            notes.append(item)


@contextlib.contextmanager
def session(active: bool) -> Iterator[list[dict[str, str]]]:
    """Activa el modo durante una etapa y devuelve la lista de aproximaciones."""
    notes: list[dict[str, str]] = []
    token = _NOTES.set(notes if active else None)
    try:
        yield notes
    finally:
        _NOTES.reset(token)
