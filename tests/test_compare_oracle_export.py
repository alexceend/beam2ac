"""tools/analysis/compare_oracle_export.py: claves equivalentes de dos exportaciones, con tolerancia."""

import tempfile
import unittest
from pathlib import Path

from tools.analysis.compare_oracle_export import compare, to_markdown


def _car(root: Path, limiter: str, mass: str, peak: str) -> Path:
    d = root / "data"
    d.mkdir(parents=True)
    (d / "engine.ini").write_text(
        f"[ENGINE_DATA]\nLIMITER={limiter}\nMINIMUM=900\n", "utf-8"
    )
    (d / "car.ini").write_text(f"[BASIC]\nTOTALMASS={mass}\n", "utf-8")
    (d / "drivetrain.ini").write_text(
        "[GEARS]\nCOUNT=2\nGEAR_R=-3\nGEAR_1=3.5\nGEAR_2=2\nFINAL=4\n", "utf-8"
    )
    (d / "power.lut").write_text(f"1000|50\n5000|{peak}\n7000|80\n", "utf-8")
    return root


class TestCompareOracle(unittest.TestCase):
    def test_equal_and_different_keys(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            a = _car(Path(t) / "a", "7000", "1200", "100")
            b = _car(Path(t) / "b", "7100", "1500", "120")
            rep = compare(a, b)
            st = {r["key"]: r["status"] for r in rep["rows"]}
            self.assertEqual(
                st["engine.ini:ENGINE_DATA.LIMITER"], "igual"
            )  # 1.4 % < 2 %
            self.assertEqual(st["car.ini:BASIC.TOTALMASS"], "diferente")  # 20 %
            self.assertEqual(st["drivetrain.ini:GEARS.GEAR_2"], "igual")
            self.assertEqual(
                st["power.lut:peak_value"], "diferente"
            )  # 100 frente a 120
            self.assertEqual(st["suspensions.ini:BASIC.WHEELBASE"], "falta_en_beam2ac")
            self.assertIn("fuera de tolerancia", to_markdown(rep))


if __name__ == "__main__":
    unittest.main()
