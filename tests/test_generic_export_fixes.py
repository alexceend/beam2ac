"""Arreglos genéricos tras la prueba en AC del 2026-11-28: motor 38022, bloqueo, collider."""

import unittest

from src.ac.collider_profile import FLOOR_MIN, OVERHANG_MIN, generic_stations
from src.ac.kn5_write import profile_prism_mesh
from src.attrs.store import Catalog, REPO_CATALOG
from src.project.details import apply_to_ui
from src.project.export import _blocker_severity


class TestEngineData(unittest.TestCase):
    def test_both_camso_versions_have_family_rules(self) -> None:
        cat = Catalog.load(REPO_CATALOG)
        for key in ("inertia", "limiter", "minimum"):
            rules = cat.rules_for(f"ac:engine.ini/ENGINE_DATA/{key.upper()}")
            family = {r.id for r in rules if r.scope.level == "family"}
            self.assertLessEqual(
                {f"eng.{key}_camso47437", f"eng.{key}_camso91392"}, family
            )

    def test_missing_engine_data_blocks(self) -> None:
        for key in ("INERTIA", "LIMITER", "MINIMUM"):
            blocker = {"target": f"ac:engine.ini/ENGINE_DATA/{key}"}
            self.assertEqual(_blocker_severity(blocker, {}), "error")


class TestDefaultBrand(unittest.TestCase):
    def test_empty_brand_gets_a_default_and_others_win(self) -> None:
        for start, details, want in (
            ({"brand": ""}, {}, "beam2ac"),
            ({}, {}, "beam2ac"),
            ({"brand": "Seat"}, {}, "Seat"),
            ({"brand": ""}, {"brand": "Mia"}, "Mia"),
        ):
            apply_to_ui(start, details)
            self.assertEqual(start["brand"], want)


class TestGenericCollider(unittest.TestCase):
    def test_floor_is_raised_and_mesh_is_within_sdk_limit(self) -> None:
        # carrocería que baja hasta 5 cm en toda su longitud
        body = [
            (x, y, z / 10)
            for x in (-0.9, 0.9)
            for y in (0.05, 1.4)
            for z in range(-22, 23)
        ]
        half, st, _ = generic_stations(body, body, (0.8, 0.3, 1.3), (0.8, 0.3, -1.3))
        self.assertGreaterEqual(min(low for _, low, _ in st), FLOOR_MIN)
        self.assertEqual((st[0][1], st[-1][1]), (OVERHANG_MIN, OVERHANG_MIN))
        mesh = profile_prism_mesh("GEO_collider", st, half)
        self.assertLessEqual(len(mesh.indices) // 3, 60)


if __name__ == "__main__":
    unittest.main()
