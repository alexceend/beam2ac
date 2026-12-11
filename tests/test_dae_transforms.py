"""<translate>/<rotate>/<scale> de COLLADA se componen en una matriz (antes: DaeError)."""

import math
import tempfile
import unittest
from pathlib import Path

from src.mesh.dae import read_dae

DAE = """<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema"><library_geometries>
<geometry id="g"><mesh><source id="p"><float_array id="a" count="9">0 0 0 1 0 0 0 1 0</float_array></source>
<vertices id="v"><input semantic="POSITION" source="#p"/></vertices></mesh></geometry></library_geometries>
<library_visual_scenes><visual_scene id="s"><node name="n"><translate>1 2 3</translate>
<rotate>0 0 1 90</rotate><instance_geometry url="#g"/></node></visual_scene></library_visual_scenes></COLLADA>"""


class DaeTransforms(unittest.TestCase):
    def test_translate_rotate(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.dae"
            p.write_text(DAE)
            m = read_dae(p).nodes["n"].matrix
        self.assertAlmostEqual(m[3], 1)
        self.assertAlmostEqual(m[7], 2)
        self.assertAlmostEqual(m[11], 3)
        self.assertAlmostEqual(m[0], math.cos(math.pi / 2), places=9)
        self.assertAlmostEqual(m[1], -1)


class LuaMath(unittest.TestCase):
    def test_rad_deg_atan2(self):
        from src.jbeam.expr import evaluate

        self.assertAlmostEqual(evaluate("$=deg(atan2(1,1))", {}), 45.0)
        self.assertAlmostEqual(evaluate("$=sin(rad(90))", {}), 1.0)


if __name__ == "__main__":
    unittest.main()
