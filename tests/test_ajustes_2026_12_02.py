"""Ajustes del 2026-12-02: brazos semitirados, ABS/TC on-off, caja de inercia y collider ajustado."""

import tempfile
import unittest
from pathlib import Path

from src.ac import acd_unpack, inertia_box, semitrailing
from src.project.export import default_ac_root
from src.ac.collider_profile import MAX_STATIONS, generic_stations
from src.ac.driver_aids import AidSpec, apply_driver_aids
from src.ac.kn5_write import box_mesh, profile_prism_mesh, write_simple_kn5

SUSP = "[REAR]\nTYPE=DWB\nTRACK=1.4\nSPRING_RATE=49100\nWBCAR_TOP_FRONT=0.07, -0.02, 0.4\nWBTYRE_TOP=0, 0.125, 0\n\n[ARB]\nFRONT=0\n"


class TestSemitrailing(unittest.TestCase):
    def test_detects_by_part_name(self) -> None:
        self.assertTrue(
            semitrailing.is_semitrailing("poubelle Semi Trailing Arm Rear Suspension")
        )
        self.assertFalse(
            semitrailing.is_semitrailing("ACFR Torsion Beam Rear Suspension")
        )
        self.assertFalse(semitrailing.is_semitrailing(None))

    def test_rear_becomes_strut_and_keeps_rates(self) -> None:
        out = semitrailing.apply(SUSP)
        rear = out.split("[ARB]")[0]
        for k in (
            "TYPE=STRUT",
            "SPRING_RATE=49100",
            "TRACK=1.4",
            "STRUT_CAR=0.130, 0.20, 0.018",
            "WBTYRE_STEER=0.141, -0.08, 0.450",
        ):
            self.assertIn(k, rear)
        self.assertNotIn("WBCAR_TOP", out)
        self.assertNotIn("WBTYRE_TOP", out)
        self.assertIn("[ARB]\nFRONT=0", out)

    def test_needs_rear_section(self) -> None:
        with self.assertRaises(ValueError):
            semitrailing.apply("[FRONT]\nTYPE=DWB\n")


class TestAidsToggle(unittest.TestCase):
    def test_toggle_has_no_curve_and_levels_do(self) -> None:
        text, luts, _ = apply_driver_aids(None, AidSpec("on", 0), AidSpec("on", 5))
        abs_sec = text.split("[TRACTION_CONTROL]")[0]
        self.assertNotIn("CURVE", abs_sec)
        self.assertIn("PRESENT=1", abs_sec)
        self.assertIn("CURVE=traction_control.lut", text)
        self.assertEqual(set(luts), {"traction_control.lut"})


class TestInertiaBox(unittest.TestCase):
    def test_measures_width_height_length(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.kn5"
            write_simple_kn5(
                p,
                [box_mesh("body", (-0.9, 0.1, -2.0), (0.9, 1.4, 2.2))],
                [("GL", "GL")],
                root="car",
            )
            w, h, ln = inertia_box.measure(p)
        self.assertAlmostEqual(w, 1.8, places=3)
        self.assertAlmostEqual(h, 1.3, places=3)
        self.assertAlmostEqual(ln, 4.2, places=3)
        self.assertTrue(
            inertia_box.line((w, h, ln)).startswith("INERTIA=1.800, 1.300, 4.200")
        )


class TestFittedCollider(unittest.TestCase):
    def test_roof_follows_a_low_trunk_and_stays_closed_form(self) -> None:
        # techo alto (1,4) entre z=-0,5 y 1,0 y capó/maletero bajos (0,8)
        body = [
            (x, y, z / 10)
            for x in (-0.8, 0.8)
            for z in range(-22, 23)
            for y in (0.3, 0.8 if not -5 <= z <= 10 else 1.4)
        ]
        half, st, _ = generic_stations(body, body, (0.8, 0.3, 1.3), (0.8, 0.3, -1.3))
        self.assertLessEqual(len(st), MAX_STATIONS)
        self.assertLessEqual(len(profile_prism_mesh("c", st, half).indices) // 3, 60)
        # el extremo trasero queda a la altura del maletero, no a la del techo
        self.assertLess(st[0][2], 1.0)
        self.assertLess(st[-1][2], 1.0)
        # y la poligonal nunca queda por debajo de la carrocería
        for z, _, y in ((v[2], 0, v[1]) for v in body):
            for (z0, _, t0), (z1, _, t1) in zip(st, st[1:]):
                if z0 <= z <= z1:
                    self.assertGreaterEqual(
                        t0 + (t1 - t0) * (z - z0) / (z1 - z0), y - 1e-6
                    )


class TestTransmissionLoss(unittest.TestCase):
    def test_power_lut_is_wheel_power_and_ui_keeps_crank(self) -> None:
        from src.project.export import PackageFile, _apply_transmission_loss

        texts = {"power.lut": "0|0\n1000|100\n2000|200 ; nota\n"}
        files = [
            PackageFile(
                "data/power.lut", texts["power.lut"].encode(), {"stage": "resolved_ini"}
            )
        ]
        ctx: dict = {}
        _apply_transmission_loss(files, texts, [], ctx)
        self.assertEqual(
            texts["power.lut"].splitlines(), ["0|0", "1000|87", "2000|174; nota"]
        )
        self.assertEqual(ctx["ui_power_lut"].splitlines()[1], "1000|100")  # cigueñal
        self.assertEqual(files[0].provenance["stage"], "resolved_ini")


_AC = default_ac_root()
REAL_AC = (_AC / "content" / "cars" / "ks_toyota_ae86") if _AC else Path("ausente")


class TestAcdUnpack(unittest.TestCase):
    @unittest.skipUnless(
        (REAL_AC / "data.acd").is_file() and (REAL_AC / "data").is_dir(),
        "sin coche de AC con data/ y data.acd",
    )
    def test_matches_the_unpacked_folder_of_the_same_car(self) -> None:
        files = acd_unpack.read_acd(REAL_AC / "data.acd", REAL_AC.name)
        self.assertTrue(files)
        for name, body in files.items():
            self.assertEqual((REAL_AC / "data" / name).read_bytes(), body, name)

    def test_rejects_unsafe_entry_names(self) -> None:
        import struct

        for bad in ("..\\x.ini", "a/b.ini", "x:y.ini", "..", ".hidden"):
            raw = (
                struct.pack("<i", len(bad))
                + bad.encode()
                + struct.pack("<i", 1)
                + bytes(4)
            )
            with self.assertRaises(acd_unpack.AcdError, msg=bad):
                acd_unpack._entries(raw)

    def test_rejects_garbage(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "data.acd"
            p.write_bytes(bytes([1, 0, 0, 0, 120]))
            with self.assertRaises(acd_unpack.AcdError):
                acd_unpack.read_acd(p, "car")


if __name__ == "__main__":
    unittest.main()
