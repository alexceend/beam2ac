"""Volante exportado como ``prop`` (``func`` «steering»): colocación y relevo del perfil que no encaja."""

import math
import unittest
from types import SimpleNamespace

from src.mesh.flexbody import apply, collect_steering_props, prop_matrix
from src.project.local_driver import profile_wheel_mounted

IDENTITY = (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)


class TestPropMatrix(unittest.TestCase):
    def test_node_frame_node_scale_and_units(self) -> None:
        ref = (0.3, -0.6, 1.0)
        # X = idX − idRef, Z = idY − idRef, Y = Z × X; el nodo del DAE escala su eje Y por 2
        scaled = IDENTITY[:5] + (2,) + IDENTITY[6:]
        m = prop_matrix(ref, (0.4, -0.6, 1.0), (0.3, -0.6, 1.1), scaled, 0.01)
        for got, want in zip(apply(m, (10.0, 10.0, 10.0)), (0.4, -0.4, 1.1)):
            self.assertTrue(math.isclose(got, want, abs_tol=1e-9), (got, want))

    def test_node_translation_is_in_dae_units(self) -> None:
        moved = IDENTITY[:3] + (100,) + IDENTITY[4:]
        m = prop_matrix((0, 0, 0), (1, 0, 0), (0, 0, 1), moved, 0.01)
        self.assertAlmostEqual(apply(m, (0.0, 0.0, 0.0))[0], 1.0)

    def test_unverified_frames_are_rejected(self) -> None:
        self.assertIsNone(prop_matrix((0, 0, 0), (1, 0, 0), (1, 0, 1), None, 0.01))
        self.assertIsNone(prop_matrix((0, 0, 0), (0, 0, 0), (0, 0, 1), None, 0.01))


class TestOddProps(unittest.TestCase):
    def test_unreadable_props_do_not_break_the_model(self) -> None:
        part = SimpleNamespace(data={"props": "no es una tabla"})
        resolved = SimpleNamespace(
            active=[SimpleNamespace(name="p", part=part)],
            variable_values=lambda: {},
        )
        self.assertEqual(collect_steering_props(resolved), [])


class TestProfileWheel(unittest.TestCase):
    def test_profile_only_rules_when_its_wheel_was_mounted(self) -> None:
        prof = {"path": "src/ac/vehicle_profiles/x.json"}
        mounted = {"profile": prof, "steering_wheel": {"rim_centre": [0, 0, 0]}}
        self.assertTrue(profile_wheel_mounted(mounted))
        fallback = {"profile": prof, "steering_wheel": {"detected": {}}}
        self.assertFalse(profile_wheel_mounted(fallback))
        self.assertFalse(
            profile_wheel_mounted({"profile": prof, "steering_wheel": None})
        )
        self.assertFalse(profile_wheel_mounted({"steering_wheel": {"x": 1}}))


if __name__ == "__main__":
    unittest.main()
