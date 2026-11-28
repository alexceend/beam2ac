"""Aceptar y retirar un script nuevo: catálogo de solo añadir."""

import tempfile
import unittest
from pathlib import Path

from src.importers import script_equivalences as SE
from src.importers.lua_equivalence import adapt, fingerprint
from src.project.stages import STAGES

KNOWN = "c" * 64
NEW = "f" * 64
LUA = "local function a()\n  return 1\nend\n"
TABLE = {KNOWN: {"name": "camsoEngine", **fingerprint(LUA)}}


class TestAcceptRevoke(unittest.TestCase):
    def test_accept_then_revoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "eq.jsonl"
            record = {"sha256": NEW, "file": "lua/camsoEngine.lua", "as": KNOWN}
            entry = SE.accept(record, "2026-11-28", f)
            text = LUA.replace("return 1", "return 2")
            args = ({"lua/camsoEngine.lua": NEW}, {"lua/camsoEngine.lua": text}, False)
            eff, rep = adapt(*args, TABLE, SE.active(f))
            self.assertEqual(eff["lua/camsoEngine.lua"], KNOWN)
            self.assertEqual((len(rep["accepted"]), rep["unverified"]), (1, []))
            with self.assertRaises(SE.EquivalenceError):
                SE.accept(record, "2026-11-28", f)
            SE.revoke(entry["id"], "2026-11-29", f)
            eff, rep = adapt(*args, TABLE, SE.active(f))
            self.assertEqual(eff["lua/camsoEngine.lua"], NEW)
            self.assertEqual(len(rep["unverified"]), 1)
            self.assertEqual(len(SE.entries(f)), 2)  # solo se añade

    def test_unknown_target_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "eq.jsonl"
            SE.accept({"sha256": NEW, "file": "x.lua", "as": "e" * 64}, "d", f)
            with self.assertRaises(SE.EquivalenceError):
                SE.check({KNOWN}, f)

    def test_accepting_changes_the_stage_key(self) -> None:
        source = next(s for s in STAGES if s.name == "source")
        self.assertIn("catalog/script_equivalences.jsonl", source.code)


if __name__ == "__main__":
    unittest.main()
