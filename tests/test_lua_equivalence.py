"""Scripts distintos de los conocidos: mismo código se acepta solo; código distinto, solo si se pide."""

import unittest

from src.importers import automation
from src.importers.lua_equivalence import PREFERRED, adapt, fingerprint, known

LUA = """-- cabecera
local function idle(a)
  return a * 2 -- doble
end

local function throttle(t)
  local s = "-- no es un comentario"
  return max(1, t)
end
"""
CANON = "c" * 64
TABLE = {CANON: {"name": "camsoEngine", **fingerprint(LUA)}}


def run(text: str, allow: bool = False):
    return adapt(
        {"lua/camsoEngine.lua": "f" * 64}, {"lua/camsoEngine.lua": text}, allow, TABLE
    )


class TestAdapt(unittest.TestCase):
    def test_comments_and_spaces_are_the_same_code(self) -> None:
        text = "--[[ nota\nfunction falsa() ]]\n" + LUA.replace(
            "  return", "    return"
        )
        eff, rep = run(text)
        self.assertEqual(eff["lua/camsoEngine.lua"], CANON)
        self.assertEqual(rep["unverified"], [])

    def test_changed_code_needs_opt_in(self) -> None:
        text = LUA.replace("max(1, t)", "max(0, t)")
        eff, rep = run(text)
        self.assertEqual(eff["lua/camsoEngine.lua"], "f" * 64)
        item = rep["unverified"][0]
        self.assertEqual(
            (item["changed"], item["functions"], item["used"]), (1, 2, False)
        )
        eff, rep = run(text, allow=True)
        self.assertEqual(eff["lua/camsoEngine.lua"], CANON)
        self.assertTrue(rep["unverified"][0]["used"])

    def test_tie_prefers_the_40340_engine(self) -> None:
        table = {
            "4" * 64: TABLE[CANON],
            PREFERRED[0]: TABLE[CANON],
        }
        eff, _ = adapt(
            {"lua/camsoEngine.lua": "f" * 64},
            {"lua/camsoEngine.lua": LUA.replace("max(1, t)", "max(2, t)")},
            True,
            table,
        )
        self.assertEqual(eff["lua/camsoEngine.lua"], PREFERRED[0])

    def test_continued_string_in_a_crlf_file_is_not_a_comment(self) -> None:
        head = 'local s = "a' + chr(92) + chr(13) + chr(10) + ' -- cola" y = '
        self.assertNotEqual(
            fingerprint(head + "1")["code"], fingerprint(head + "2")["code"]
        )

    def test_strings_are_code(self) -> None:
        _, rep = run(LUA.replace("no es un comentario", "otra cosa"))
        self.assertEqual(len(rep["unverified"]), 1)

    def test_every_known_script_has_a_fingerprint(self) -> None:
        wanted = set(automation.ENGINE_LUA_VERSION)
        for digests in automation.KNOWN_LUA.values():
            wanted |= digests
        self.assertEqual(wanted - set(known()), set())


if __name__ == "__main__":
    unittest.main()
