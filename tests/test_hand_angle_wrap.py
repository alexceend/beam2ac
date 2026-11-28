"""Manos: el ángulo base (atan2, −180..180) puede estar a una vuelta del tramo de agarre."""

import unittest

from src.ac.hand_over_hand import HandCycle


class TestAngleWrap(unittest.TestCase):
    def test_base_one_turn_away_still_grips_at_centre(self) -> None:
        # mano derecha del perfil genérico: agarra 140..225°; −152° es 208°
        for base in (-152.3, 207.7):
            angle, lift, grip = HandCycle(140.0, 85.0, 40.0, base).state(0.0)
            self.assertTrue(grip)
            self.assertEqual(lift, 0.0)
            self.assertAlmostEqual((angle - base) % 360.0, 0.0, places=6)

    def test_base_just_outside_the_window_is_not_moved_a_turn(self) -> None:
        # 5° antes del agarre: sigue siendo −60°, no 300° (que caería a mitad del traslado)
        for a_min, base in ((-55.0, -60.0), (140.0, 130.0), (140.0, 100.0)):
            cycle = HandCycle(a_min, 85.0, 40.0, base)
            tau = (base - a_min) % cycle.period
            angle, _, grip = cycle.state(0.0)
            self.assertEqual(grip, tau < cycle.grip)
            if grip:
                self.assertAlmostEqual(angle, a_min + tau, places=9)
            else:
                self.assertLess(abs(angle - (a_min + cycle.grip / 2)), 180.0)

    def test_base_inside_the_window_is_unchanged(self) -> None:
        angle, _, grip = HandCycle(-55.0, 85.0, 40.0, 15.9).state(0.0)
        self.assertTrue(grip)
        self.assertAlmostEqual(angle, 15.9, places=9)


if __name__ == "__main__":
    unittest.main()
