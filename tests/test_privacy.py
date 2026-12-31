"""Checks the promises in SECURITY.md: no networking code, and no private numbers where they don't belong."""
import ast
import contextlib
import copy
import io
import json
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/do-my-taxes/scripts"
sys.path.insert(0, str(SCRIPTS))
from pypdf import PdfReader  # noqa: E402

import prepare  # noqa: E402

DOWNLOADER = "setup_state.py"
MODULES = {"urllib", "urllib3", "http", "socket", "socketserver", "ssl", "requests", "httpx", "aiohttp", "ftplib", "smtplib", "poplib",
           "imaplib", "nntplib", "telnetlib", "xmlrpc", "webbrowser", "asyncio", "select", "selectors", "subprocess", "multiprocessing",
           "concurrent", "pty", "ctypes", "importlib", "runpy", "paramiko", "websocket", "websockets", "pycurl"}
CALLS = re.compile(r"system|popen\w*|spawn\w*|posix_spawn\w*|exec[lv]\w*|fork\w*|startfile|import_module")
BUILTINS = {"__import__", "eval", "exec", "compile"}


def problems(source):
    """Anything in the code that could reach the network or start a program."""
    out = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names if a.name.split(".")[0] in MODULES]
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in MODULES:
                out.append(node.module)
            out += [a.name for a in node.names if node.module in ("os", "posix", "nt") and CALLS.fullmatch(a.name)]
            if node.module == "setup_state":
                out += [a.name for a in node.names if a.name not in ("folder", "ready", "KEYS", "YEAR")]
        elif isinstance(node, ast.Attribute):
            if CALLS.fullmatch(node.attr):
                out.append(node.attr)
            if isinstance(node.value, ast.Name) and node.value.id == "setup_state" and node.attr not in ("folder", "ready", "KEYS", "YEAR"):
                out.append(f"setup_state.{node.attr}")
        elif isinstance(node, ast.Name) and node.id in BUILTINS:
            out.append(node.id)
    return out


class Offline(unittest.TestCase):
    def test_no_networking_or_processes(self):
        files = sorted(SCRIPTS.rglob("*.py"))
        self.assertGreater(len(files), 7)
        for path in files:
            if path.name != DOWNLOADER:
                with self.subTest(path.name):
                    self.assertEqual(problems(path.read_text(encoding="utf-8")), [])

    def test_the_check_catches_things(self):
        for bad in ("import urllib.request", "from http import client", "import os\nos.system('x')", "from os import popen", "import socket as s",
                    "def f():\n    import subprocess", "__import__('ssl')", "import setup_state\nsetup_state.fetch('x')"):
            self.assertTrue(problems(bad), bad)
        self.assertEqual(problems("import os, re\nos.open('x', 0)\nre.compile('x')"), [])

    def test_downloader_only_names_government_sites(self):
        text = (SCRIPTS / DOWNLOADER).read_text(encoding="utf-8")
        urls = re.findall(r"https?://[^\s\"'<>)]+", text)
        for path in (SCRIPTS.parent / "data").glob("*/*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            if "mail" in data and path.stem != "federal":
                self.assertTrue(data["forms"] or data.get("blank_forms"), path)
                urls += [f["url"] for f in data["forms"].values()] + list(data.get("blank_forms", {}).values())
        self.assertGreater(len(urls), 5)
        for url in urls:
            parts = urlsplit(url)
            self.assertEqual(parts.scheme, "https", url)
            self.assertRegex(parts.hostname, r"\.(gov|state\.[a-z]{2}\.us)$")
        for node in ast.walk(ast.parse(text)):       # a bare host name would count too
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                for host in re.findall(r"\b[\w-]+(?:\.[\w-]+)*\.(?:com|org|net|gov|io|dev)\b", node.value):
                    self.assertRegex(host, r"\.gov$")


class PrivateNumbers(unittest.TestCase):
    SSNS = ("000-12-3456", "000-98-7654", "000-11-2222")
    BANK = {"routing": "021000021", "account": "000123456789", "account_type": "checking"}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def save(self, data, name):
        path = self.folder / name
        path.write_text(json.dumps(data))
        return path

    def example(self, name="single"):
        return json.loads((ROOT / "examples" / f"{name}.json").read_text())

    def run_prepare(self, ret, *args):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["prepare.py", str(self.save(ret, "return.json")), *map(str, args)]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = prepare.main()
        return code, out.getvalue()

    def assert_clean(self, text, *numbers):
        digits = re.sub(r"[\s-]", "", text)
        for n in numbers:
            self.assertNotIn(re.sub(r"\D", "", n), digits)

    def test_only_the_pdf_has_them(self):
        ret = self.example("family")
        ret.pop("california")
        ret["states"] = []
        ret["address"].update(state="TX", zip="78701")
        for w in ret["w2s"]:
            w.pop("state", None)
        private = self.save({"taxpayer_ssn": self.SSNS[0], "spouse_ssn": self.SSNS[1], "dependent_ssns": [self.SSNS[2]], **self.BANK}, "p.json")
        out = self.folder / "out"
        blocked = mock.Mock(side_effect=AssertionError("tried to use the network or start a program"))
        with mock.patch.object(socket, "socket", blocked), mock.patch.object(subprocess, "Popen", blocked):
            code, shown = self.run_prepare(ret, "--out", out, "--private", private)
        self.assertEqual(code, 0, shown)
        secrets = (*self.SSNS, self.BANK["routing"], self.BANK["account"])
        self.assert_clean(shown.replace(str(self.folder), ""), *secrets)
        files = sorted(out.iterdir())
        self.assertEqual(len(files), 5)
        for path in files:
            if path.name.endswith("came-from.pdf"):
                self.assert_clean(" ".join(p.extract_text() for p in PdfReader(str(path)).pages), *secrets)
        for path in files:
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            if path.suffix != ".pdf":
                self.assert_clean(path.read_text(), *secrets)
        text = " ".join(p.extract_text() for p in PdfReader(str(out / "2025-tax-packet.pdf")).pages)
        self.assertIn(self.SSNS[0].replace("-", ""), re.sub(r"[\s-]", "", text))

    def test_private_errors_dont_repeat_the_number(self):
        for private, number in (({"taxpayer_ssn": "000-12-34567"}, "000-12-34567"), ({"routing": "021000022"}, "021000022"),
                                ({"routing": "021000021", "account": "000123456789012345"}, "000123456789012345"),
                                ({"routing": "021000021", "account": "000123456789", "account_type": "x"}, "000123456789")):
            code, shown = self.run_prepare(self.example(), "--out", self.folder / "out", "--private", self.save(private, "p.json"))
            self.assertEqual(code, 2)
            self.assert_clean(shown.replace(str(self.folder), ""), number)

    def test_return_file_with_a_private_number_stops(self):
        def put(path, value):
            r = copy.deepcopy(self.example())
            spot = r
            for k in path[:-1]:
                spot = spot[k]
            spot[path[-1]] = value
            return r
        cases = [
            (("taxpayer", "last"), "Example 000-12-3456", "return.taxpayer.last"),
            (("taxpayer", "phone"), "000123456", "return.taxpayer.phone"),
            (("taxpayer", "occupation"), "000 12 3456", "return.taxpayer.occupation"),
            (("w2s", 0, "box1"), 123456789, "return.w2s #1.box1"),
            (("w2s", 0, "box1"), 123456789.0, "return.w2s #1.box1"),
            (("w2s", 0, "box12"), {"000-12-3456": 1}, "an entry in return.w2s #1.box12"),
            (("taxpayer", "ssn"), "", "return.taxpayer.ssn"),
            (("taxpayer", "taxpayerSSN"), "x", "return.taxpayer.taxpayerSSN"),
            (("taxpayer", "social_security_number"), "x", "return.taxpayer.social_security_number"),
            (("bank",), {"routing": 1}, "return.bank.routing"),
            (("bank_account",), "87654321", "return.bank_account"),
            (("account 87654321",), 1, "an entry in return"),
        ]
        for path, value, where in cases:
            with self.subTest(path=path):
                code, shown = self.run_prepare(put(path, value), "--check")
                self.assertEqual(code, 2)
                self.assertIn(where, shown)
                self.assertNotIn("Federal:", shown)
                self.assert_clean(shown, "000123456", "123456789", "87654321")

    def test_ordinary_values_pass(self):
        r = self.example()
        r["extra_deductions"] = {"car_loans": [{"vin": "1HGCM123456789012", "interest": 0}]}
        for phone in ("555-555-0100", "(555) 555-0100", "5555550100", "+1 555 555 0100", "555.555.0100"):
            r["taxpayer"]["phone"] = phone
            self.assertEqual(prepare.find_private(r), [])
        for code in ("78701", "78701-1234", "787011234"):
            r["address"]["zip"] = code
            self.assertEqual(self.run_prepare(r, "--check")[0], 0)
        for path in (ROOT / "examples").glob("*.json"):
            self.assertEqual(prepare.find_private(json.loads(path.read_text())), [])


if __name__ == "__main__":
    unittest.main()
