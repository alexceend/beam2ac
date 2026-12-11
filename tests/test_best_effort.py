"""Modo mejor esfuerzo (src/lenient.py, src/ac/best_effort.py): opt-in; el modo estricto
sigue bloqueando por defecto."""

import unittest

from src import lenient
from src.ac.best_effort import fill, read_generic_powertrain
from src.ac.gearbox_templates import read_ini

FACTS = {
    "ir.mass.total": {"value": 1400.0},
    "ir.dimensions.wheelbase": {"value": 2.7},
    "ir.dimensions.track_front": {"value": 1.55},
    "ir.dimensions.front_axle_fraction": {"value": 0.58},
    "ir.dimensions.cog_height": {"value": 0.52},
    "ir.tyres.axles.front.radius": {"value": 0.31},
    "ir.declared.drivetrain": {"value": "FWD"},
}


class LenientSession(unittest.TestCase):
    def test_off_by_default_and_scoped(self):
        self.assertFalse(lenient.enabled())
        lenient.note("x", "w", "d", "f")  # sin sesión: no hace nada
        with lenient.session(False) as notes:
            self.assertFalse(lenient.enabled())
        with lenient.session(True) as notes:
            self.assertTrue(lenient.enabled())
            lenient.note("k", "w", "d", "f")
            lenient.note("k", "w", "d", "f")  # sin duplicados
        self.assertEqual(len(notes), 1)
        self.assertFalse(lenient.enabled())

    def test_strict_node_scale_still_raises(self):
        from src.extract.nodes import UnsupportedGeometry, collect_nodes
        from src.jbeam import PartIndex, parse_pc, resolve
        import tempfile
        from pathlib import Path

        text = (
            '{"car": {"slotType": "main", "scalenodeWeight": 0.9, '
            '"nodes": [["id","posX","posY","posZ"], {"nodeWeight": 10}, '
            '["a", 0, 0, 0]]}}'
        )
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "c.jbeam").write_text(text)
            r = resolve(
                PartIndex.from_directories(d),
                parse_pc({"format": 2, "parts": {"main": "car"}, "vars": {}}),
            )
        with self.assertRaises(UnsupportedGeometry):
            collect_nodes(r)
        with lenient.session(True) as notes:
            (n,) = collect_nodes(r)
        self.assertAlmostEqual(n.mass, 9.0)
        self.assertEqual(notes[0]["kind"], "scalenodeWeight")


class FillTests(unittest.TestCase):
    def test_fills_critical_keys_without_zeros_and_keeps_existing(self):
        texts = {"brakes.ini": "[DATA]\nMAX_TORQUE=1234\n"}
        res = fill(texts, FACTS, None)
        self.assertEqual(
            read_ini(res.texts["brakes.ini"])[("DATA", "MAX_TORQUE")], "1234"
        )
        ini = {}
        for name, text in res.texts.items():
            if name.endswith(".ini"):
                ini.update({(name, *k): v for k, v in read_ini(text).items()})
        for key in (
            ("suspensions.ini", "FRONT", "SPRING_RATE"),
            ("suspensions.ini", "REAR", "TYPE"),
            ("drivetrain.ini", "TRACTION", "TYPE"),
            ("drivetrain.ini", "GEARS", "FINAL"),
            ("aero.ini", "WING_0", "NAME"),
            ("car.ini", "CONTROLS", "STEER_RATIO"),
            ("engine.ini", "ENGINE_DATA", "INERTIA"),
        ):
            self.assertIn(key, ini)
            self.assertNotIn(ini[key], ("0", "0.0", ""))
        self.assertIn("power.lut", res.texts)
        self.assertEqual(ini[("drivetrain.ini", "TRACTION", "TYPE")], "FWD")
        self.assertTrue(all(f.why for f in res.filled))
        self.assertNotIn(
            "ac:brakes.ini/DATA/MAX_TORQUE", [f.target for f in res.filled]
        )

    def test_generic_powertrain_without_resolved_is_empty(self):
        class PV:
            resolved = None

        self.assertIsNone(read_generic_powertrain(PV())["engine"])


class LenientFormats(unittest.TestCase):
    def test_dotted_variables_and_nil(self):
        from src.jbeam.expr import ExpressionError, evaluate

        v = {"$components": {"cab": {"w": 3}}}
        self.assertEqual(evaluate("$=7+$components.cab.w", v), 10)
        self.assertIsNone(evaluate("$=$components.x.y", {}))
        with self.assertRaises(ExpressionError):
            evaluate("$=2*$nada", {})
        with lenient.session(True):
            self.assertEqual(evaluate("$=2*$nada", {}), 0)

    def test_lua_table_pc_and_bare_words_only_when_lenient(self):
        from src.jbeam.lax_json import JBeamSyntaxError, loads

        for text in ('{a="b", ["c"]="d"}', '{"x": RWD}'):
            with self.assertRaises(JBeamSyntaxError):
                loads(text)
        with lenient.session(True):
            self.assertEqual(loads('{a="b", ["c"]="d"}').value, {"a": "b", "c": "d"})
            self.assertEqual(loads('{"x": RWD}').value, {"x": "RWD"})
            nl = chr(10)
            self.assertEqual(
                loads('{"a": "x' + nl + 'y"}').value, {"a": "x" + nl + "y"}
            )


class Textures(unittest.TestCase):
    def test_pbr15_aliases_and_png_to_dds_lookup(self):
        import tempfile
        from pathlib import Path

        from src.ac.kn5_materials import _legacy_aliases, find_texture

        m = _legacy_aliases(
            {
                "a": {
                    "Stages": [
                        {
                            "baseColorMap": "v/x_b.color.png",
                            "baseColorFactor": [1, 0, 0, 1],
                        }
                    ]
                }
            }
        )
        st = m["a"]["Stages"][0]
        self.assertEqual(st["diffuseMap"], "v/x_b.color.png")
        self.assertEqual(st["diffuseColor"], [1, 0, 0, 1])
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "sub").mkdir()
            (Path(d) / "sub" / "x_b.color.DDS").write_bytes(b"DDS ")
            self.assertEqual(
                find_texture(Path(d), "x_b.color.png").name, "x_b.color.DDS"
            )
            self.assertIsNone(find_texture(Path(d), "otra.dds"))


if __name__ == "__main__":
    unittest.main()
