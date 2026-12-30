#!/usr/bin/env python3
"""Check that this computer is ready, before anyone types in a number. Changes nothing.

  python3 check_setup.py

Prints what's wrong and one command that fixes it. Exits 1 if something is missing.
"""
import re
import sys
import sysconfig
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
OLDEST = (3, 9)
PACKAGES = "pypdf 'reportlab<5'"


def install_command():
    """Some Pythons, such as Homebrew's, refuse pip outside a virtual environment."""
    if sys.prefix == sys.base_prefix and (Path(sysconfig.get_path("stdlib")) / "EXTERNALLY-MANAGED").exists():
        return ("python3 -m venv ~/.venvs/1040md && ~/.venvs/1040md/bin/python -m pip install " + PACKAGES
                + "\n     Then run the skill's scripts with ~/.venvs/1040md/bin/python instead of python3.")
    return "python3 -m pip install " + PACKAGES


def python_problem(version):
    if tuple(version[:2]) < OLDEST:
        return f"Python {version[0]}.{version[1]} is too old. Install {OLDEST[0]}.{OLDEST[1]} or later from https://www.python.org/downloads/"
    return None


def package_problem():
    try:
        import pypdf  # noqa: F401
        import reportlab  # noqa: F401
    except ImportError as e:
        return f"{e.name} isn't installed. Run:\n     {install_command()}"
    return None


def pdf_problem():
    """Open the blank Form 1040 and write a page, which is what building a packet needs."""
    from pypdf import PdfReader
    from reportlab.pdfgen import canvas
    form = SKILL / "forms/2025/f1040.pdf"
    if not form.exists():
        return "The blank Form 1040 is missing, so the install didn't finish. Install the skill again."
    try:
        if len(PdfReader(str(form)).pages) != 2:
            return "The blank Form 1040 can't be read. Install the skill again."
        with tempfile.TemporaryDirectory() as tmp:
            page = canvas.Canvas(str(Path(tmp) / "test.pdf"))
            page.drawString(72, 720, "test")
            page.save()
    except Exception as e:
        return f"Making a test PDF failed: {e}"
    return None


def main():
    problem = python_problem(sys.version_info) or package_problem() or pdf_problem()
    if problem:
        print(f"NOT READY: {problem}")
        return 1
    version = re.search(r'version: "([\d.]+)"', (SKILL / "SKILL.md").read_text(encoding="utf-8")).group(1)
    print(f"READY: Python {sys.version_info[0]}.{sys.version_info[1]}, do-my-taxes {version}. Say \"do my taxes\" or \"review my 2025 return\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
