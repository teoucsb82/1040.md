"""Each skill has to work when it's installed alone, so some files are copied. They must stay identical."""
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parent.parent / "skills"


class Copies(unittest.TestCase):
    def test_identical(self):
        for name in ("common.py", "pdfkit.py"):
            a, b = ((SKILLS / s / "scripts" / name).read_bytes() for s in ("do-my-taxes", "do-corporate-taxes"))
            self.assertEqual(a, b, f"{name} differs. Copy the changed one over the other.")
