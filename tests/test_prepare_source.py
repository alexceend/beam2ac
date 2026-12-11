"""Modo mejor esfuerzo: preparación del zip de origen (src/project/prepare_source.py)."""

import shutil
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path

from src.project.prepare_source import prepare
from src.safe_paths import PROJECT_ROOT

MAIN = '{"car": {"slotType": "main", "slots2": []}}'
ADDON = '{"addon": {"slotType": "x"}}'


def _zip(path: Path, files: dict[str, str]) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    return path


class PrepareSource(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.name = "t_prepare_" + uuid.uuid4().hex[:8]

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        shutil.rmtree(
            PROJECT_ROOT / "output" / "_derived_sources" / self.name, ignore_errors=True
        )

    def names(self, p: Path) -> set[str]:
        return set(zipfile.ZipFile(p).namelist())

    def test_pack_picks_vehicle_with_main_and_relocates_common(self):
        src = _zip(
            self.tmp / "pack.zip",
            {
                "vehicles/a/a.jbeam": ADDON,
                "vehicles/b/b.jbeam": MAIN,
                "vehicles/b/cfg.pc": "{}",
                "vehicles/c/c.jbeam": MAIN,
                "vehicles/common/shared/w.jbeam": ADDON,
            },
        )
        out, notes = prepare(src, self.name)
        n = self.names(out)
        self.assertIn("vehicles/b/cfg.pc", n)
        self.assertIn("vehicles/b/_modcommon/shared/w.jbeam", n)
        self.assertFalse(any(x.startswith(("vehicles/a/", "vehicles/c/")) for x in n))
        self.assertTrue(any("vehículos" in x for x in notes))

    def test_addon_is_overlaid_on_stock_base_and_mod_wins(self):
        base_dir = self.tmp / "game"
        base_dir.mkdir()
        _zip(
            base_dir / "car.zip",
            {
                "vehicles/car/car.jbeam": MAIN,
                "vehicles/car/stock.pc": "{}",
                "vehicles/car/x.jbeam": '{"x": {"slotType": "OLD"}}',
                "vehicles/car/tex.dds": "no se copia",
            },
        )
        mod = _zip(
            self.tmp / "mod.zip",
            {
                "vehicles/car/x.jbeam": '{"x": {"slotType": "NEW"}}',
                "vehicles/car/m.pc": "{}",
            },
        )
        out, _ = prepare(mod, self.name, base_dir)
        z = zipfile.ZipFile(out)
        self.assertIn("NEW", z.read("vehicles/car/x.jbeam").decode())
        self.assertIn("vehicles/car/stock.pc", z.namelist())
        self.assertNotIn("vehicles/car/tex.dds", z.namelist())

    def test_addon_without_stock_base_says_why(self):
        mod = _zip(
            self.tmp / "mod.zip",
            {"vehicles/zz/x.jbeam": ADDON, "vehicles/zz/m.pc": "{}"},
        )
        with self.assertRaises(ValueError) as cm:
            prepare(mod, self.name, self.tmp)
        self.assertIn("coche base", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
