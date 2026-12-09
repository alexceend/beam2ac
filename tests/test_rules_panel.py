"""Panel de reglas: clonado a una versión nueva en un catálogo temporal."""

import shutil
import tempfile
import unittest
from pathlib import Path

from src.attrs.store import REPO_CATALOG, Catalog
from tools import rules_panel as rp


class RulesPanelTest(unittest.TestCase):
    def test_clone_and_register(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t) / "catalog"
            shutil.copytree(REPO_CATALOG, root)
            auto = Path(t) / "automation.py"
            shutil.copy(rp.AUTOMATION_PY, auto)
            plan, _ = rp.plan_clone("40340", "999999", "docs/x.md", root)
            self.assertGreater(len(plan), 50)
            for r in plan:
                self.assertEqual(
                    (r.status, r.validations, r.supersedes), ("provisional", [], "")
                )
                self.assertTrue(r.id.endswith("_999999") or "_999999" in r.id)
            rp.apply_clone(plan, root)
            with self.assertRaises(ValueError):  # la versión ya tiene reglas
                rp.plan_clone("40340", "999999", "d", root)
            with self.assertRaises(ValueError):  # versión ya conocida
                rp.plan_clone("40340", "38022", "d", root)
            self.assertEqual(
                rp.register_version("999999", root, auto),
                ["automation.py", "families.json"],
            )
            self.assertIn(
                "999999", rp.KNOWN_RE.search(auto.read_text("utf-8")).group(2)
            )
            self.assertIn("999999", Path(root, "families.json").read_text("utf-8"))
            Catalog.load(root)

    def test_needs_evidence(self):
        with self.assertRaises(ValueError):
            rp.plan_clone("40340", "999999", " ")

    def test_versions(self):
        g = rp.by_version(rp.current_rules())
        self.assertTrue({"38022", "40340", "200409"} <= set(g))


if __name__ == "__main__":
    unittest.main()


class AnalysisTest(unittest.TestCase):
    def test_analyze_levels(self):
        rows = rp.analyze("40340", "999999")
        self.assertEqual({r[0] for r in rows} - {"ok", "warn", "bad", "info"}, set())
        self.assertTrue(any(r[0] == "ok" for r in rows))
        self.assertTrue(any(r[1] == "Revisar a mano" for r in rows))

    def test_inspect_export_laxo(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "vehicles" / "x"
            d.mkdir(parents=True)
            (d / "info.json").write_text('{"ExporterVersion": 12345,}', "utf-8")
            (d / "camsoEngine.lua").write_text("-- nuevo", "utf-8")
            rows = rp.inspect_export(t)
            self.assertIn(("info", "ExporterVersion declarada", "12345"), rows)
            self.assertTrue(any(r[0] == "bad" and "camsoEngine" in r[1] for r in rows))


class GuardsTest(unittest.TestCase):
    def test_absolute_evidence_rejected(self):
        for bad in ("C:/Users/x/a.zip", "/home/x/a.zip", "../a"):
            with self.assertRaises(ValueError):
                rp.plan_clone("40340", "777777", bad)

    def test_base_without_rules(self):
        with self.assertRaises(ValueError):
            rp.analyze("nonexist", "777777")

    def test_empty_export_path(self):
        with self.assertRaises(ValueError):
            rp.inspect_export("")
