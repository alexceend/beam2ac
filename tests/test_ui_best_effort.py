"""Modo mejor esfuerzo en la aplicación: misma opción en la vista avanzada y en la guiada,
llega al proyecto y al motor, y la explicación de las aproximaciones se construye con datos reales.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.app import workspace as W
from src.app.workspace import Workspace, WorkspaceError
from src.project import explain

STATIC = Path("src/app/static")
IBIZA = Path("sample_beamng/vehicles/seat_ibiza_acfr")


class TestParity(unittest.TestCase):
    def setUp(self):
        self.adv = (STATIC / "desktop.js").read_text(encoding="utf-8")
        self.gui = (STATIC / "guided.js").read_text(encoding="utf-8")

    def test_both_views_share_the_export_logic_and_the_option(self):
        # la vista guiada no tiene su propia exportación: llama a la misma startExport
        self.assertIn("startExport(request", self.gui)
        self.assertIn(
            "extrasBlock()", self.gui
        )  # mismas opciones (ayudas, neumáticos, llamas…)
        # la misma casilla, confirmación y visor en las dos
        for name in ("bestEffortField(", "approxView(", "enableBestEffort("):
            self.assertIn(name, self.adv + self.gui)
        self.assertIn("bestEffortField(", self.adv)
        self.assertIn("bestEffortField(", self.gui)
        self.assertIn("approxView(", self.adv)
        self.assertIn("approxView(", self.gui)
        # y llega al servidor en el cuerpo de /api/export
        self.assertRegex(self.adv, r"best_effort: wantBE")


@unittest.skipUnless((IBIZA / "35b84.pc").is_file(), "muestra del Ibiza no disponible")
class TestBackend(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ws = Workspace(self.tmp / "p", [], [], None)
        (self.tmp / "p").mkdir(exist_ok=True)
        self.ws.create(
            {"name": "t1", "kind": "dir", "path": str(IBIZA), "pc": "35b84.pc"}
        )

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_option_is_persisted_and_needs_confirmation(self):
        self.assertFalse(self.ws.summary("t1")["best_effort"])
        with self.assertRaises(WorkspaceError):
            self.ws.set_best_effort("t1", {"enabled": True})
        self.ws.set_best_effort("t1", {"enabled": True, "confirm": True})
        self.assertTrue(self.ws.summary("t1")["best_effort"])
        meta = json.loads((self.tmp / "p" / "t1" / "project.json").read_text("utf-8"))
        self.assertIs(meta["best_effort"], True)
        self.ws.set_best_effort("t1", {"enabled": False})
        self.assertFalse(self.ws.summary("t1")["best_effort"])

    def test_export_option_reaches_the_project_and_lifts_the_precheck(self):
        errors = {"errors": [{"target": "ac:power.lut"}]}
        with (
            mock.patch.object(Workspace, "precheck", return_value=errors),
            mock.patch.object(W, "_require_ac_root", return_value="C:/x"),
            mock.patch.object(Workspace, "_start", return_value={"ok": 1}),
        ):
            with self.assertRaisesRegex(WorkspaceError, "bloqueantes"):
                self.ws.export("t1", {"confirm": True})
            self.assertEqual(
                self.ws.export("t1", {"confirm": True, "best_effort": True}), {"ok": 1}
            )
        self.assertTrue(self.ws.summary("t1")["best_effort"])


class TestExplain(unittest.TestCase):
    def test_uses_real_values_and_says_why(self):
        ctx = {
            "best_effort_filled": {
                "ac:suspensions.ini/FRONT/SPRING_RATE": "f = 1,2 Hz, 410 kg"
            },
            "best_effort_values": {"ac:suspensions.ini/FRONT/SPRING_RATE": "23296"},
            "approximations": [
                {
                    "kind": "exporter_version",
                    "where": "x",
                    "detail": "versión desconocida",
                    "fallback": "200409",
                },
                {
                    "kind": "nodeMove",
                    "where": "pieza",
                    "detail": "nodeMove = (0,-0.11,0)",
                    "fallback": "se suma",
                },
                {
                    "kind": "rule_relaxed",
                    "where": "ac:car.ini/BASIC/TOTALMASS",
                    "detail": "estado ambiguous",
                    "fallback": "se usa 1364",
                },
            ],
        }
        trace = [
            {
                "target": "ac:tyres.ini/FRONT/RADIUS",
                "rendered": "0.32",
                "epistemic": "inferido",
                "source": "rule",
                "rule": "tyre.radius@2",
            }
        ]
        e = explain.build(ctx, trace, "aproximado_no_fiel")
        row = e["atributos_no_obtenidos_del_origen"][0]
        self.assertEqual(row["valor"], "23296")
        self.assertIn("1,2 Hz", row["como_se_calculo"])
        self.assertIn("balanceo", row["impacto"])
        self.assertEqual(
            e["datos_reales"]["claves_resueltas_por_reglas_o_decisiones"], 1
        )
        self.assertIn("versión desconocida", " ".join(e["por_que_aproximado_no_fiel"]))
        self.assertIn("nodeMove", e["otras_aproximaciones"])
        self.assertIn("SPRING_RATE", explain.to_markdown(e))


if __name__ == "__main__":
    unittest.main()
