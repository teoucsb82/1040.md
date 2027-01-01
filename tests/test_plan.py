"""plan.py. Every person and number here is made up."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/do-my-taxes"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

MOVES = {"ira", "hsa", "gifts", "property_tax", "sell_at_loss", "found", "home_office", "phone", "vehicle"}
MEDIUM = {"home_office", "phone", "vehicle"}


def moves(year):
    return json.loads((SKILL / f"data/{year}/moves.json").read_text(encoding="utf-8"))


class Moves(unittest.TestCase):
    def test_every_move_is_complete(self):
        for year in (2025, 2026):
            listed = moves(year)
            self.assertEqual(set(listed), MOVES)
            for key, m in listed.items():
                self.assertEqual(set(m) - {"later"}, {"name", "risk", "deadline", "rule", "records"}, key)
                self.assertEqual(m["risk"], "medium" if key in MEDIUM else "low", key)
                self.assertIn(m["deadline"], ("due_date", "year_end", "none"), key)
                self.assertEqual(set(m["rule"]), {"section", "cite", "quote"}, key)
                self.assertTrue(m["name"] and m["records"], key)

    def test_quotes_are_in_the_law(self):
        plain = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
        for year in (2025, 2026):
            for key, m in moves(year).items():
                law = (SKILL / f"knowledge/us-code/s{m['rule']['section']}.md").read_text(encoding="utf-8")
                self.assertIn(plain(m["rule"]["quote"]), plain(law), key)
                self.assertIn(m["rule"]["section"], m["rule"]["cite"], key)


if __name__ == "__main__":
    unittest.main()
