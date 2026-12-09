"""Doble clic: abre el panel de reglas sin ventana de consola."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.rules_panel import gui  # noqa: E402

gui()
