#!/usr/bin/env python3
"""Print a PDF or text file with the private numbers masked, so an AI can read it without seeing them.

  python3 redact.py W2.pdf
  python3 redact.py notes.txt
  python3 redact.py transactions.csv     also hides columns headed like "Account" or "SSN"

Masks Social Security numbers, ITINs and ATINs, employer IDs, bare 9-digit numbers, numbers of 11 or more
digits, and account or routing numbers close to words like "account" and "routing".

What it can't catch:
  - names, addresses, birth dates, phone numbers and email addresses, which it doesn't look for
  - an account number of 10 digits or fewer that isn't near one of those words
  - a number the PDF stores out of order, or mixed up with other text
  - numbers in pictures or scans. It has no text recognition. It refuses a file with no text, and warns about
    pages with no text and about form fields it can't show.
It would rather hide too much than too little, so a real amount is sometimes masked. Read those off the paper.
"""
import argparse
import csv
import io
import logging
import re
import sys
from pathlib import Path

# ID (Idaho) is left out of the states, because "account ID 12345" isn't a ZIP code.
DASH = "[-\u00ad\u2010-\u2015\u2212\uff0d]"
STATE = ("(?:A[KLRZ]|C[AOT]|D[CE]|FL|GA|HI|I[ALN]|K[SY]|LA|M[ADEINOST]|N[CDEHJMVY]|O[HKR]|PA|RI|S[CD]|T[NX]|UT|V[AT]|W[AIVY])")
CENTS = r"\.\d{2}(?!\d)"
SSN = [re.compile(p) for p in (
    rf"\d{{3}}\s*{DASH}\s*\d{{2}}\s*{DASH}\s*\d{{4}}",                         # 000-12-3456, even stuck to another number
    rf"(?<!\d)\d{{3}}\s*{DASH}\s*\d{{2}}\s?\d{{4}}(?!\d)",                      # 000-123456
    rf"(?<!\d)\d{{3}}\s\d{{2}}{DASH}\d{{4}}(?!\d)",                             # 000 12-3456
    rf"(?<!\d)(?<!\d,)\d{{3}}\s{{1,3}}\d{{2}}\s{{1,3}}\d{{4}}(?!\d|{CENTS}|,\d{{3}}(?!\d))",      # 000 12 3456
    r"(?<!\d)\d{3}\.\d{2}\.\d{4}(?!\d)",                                       # 000.12.3456
    rf"(?<!\d)\d\s\d\s\d\s(?:{DASH}\s)?\d\s\d\s(?:{DASH}\s)?\d\s\d\s\d\s\d(?!\d)",     # one digit per box
)]
NINE = re.compile(rf"(?<![\d$])\d{{9}}(?!\d|{CENTS})")
PARTLY_MASKED = re.compile(rf"[Xx*#\u2022]{{3}}\s?{DASH}?\s?[Xx*#\u2022]{{2}}\s?{DASH}?\s?\d{{4}}(?!\d)")
EIN = re.compile(rf"\d{{2}}\s?{DASH}\s?\d{{7}}(?!\d)|(?<!\d)(?<!\d,)\d{{2}} \d{{7}}(?!\d|{CENTS})")
ZIP_SHAPED = re.compile(rf"(\b{STATE},?\s+)?(?<!\d)\d{{5}}{DASH}\d{{4}}(?!\d)")
LONG = re.compile(rf"(?<![\d$])\d{{11,}}(?!\d|{CENTS})")

BANK_WORD = re.compile(r"\b(?:routing|accounts?|acct|a/c|rtn|aba|iban|direct\s+deposit)\b", re.I)
BANK_NUMBER = re.compile(
    r"(?P<keep>\$\s?\d[\d,]*(?:\.\d+)?"                                         # money
    r"|(?<![\w.,-])\d{1,3}(?:,\d{3})+(?:\.\d{2})?(?![\d,])|(?<![\w.,-])\d+\.\d{2}(?![\d.])"
    r"|(?<![\w-])(?:19|20)\d{2}-\d{2}-\d{2}(?![\w-])"                           # dates
    r"|(?<![\w-])(?:0?[1-9]|1[0-2])[-/](?:0?[1-9]|[12]\d|3[01])[-/](?:(?:19|20)\d{2}|\d{2})(?![\w-])"
    r"|(?<![\w-])(?:1040|1098|1099)(?:-[A-Z]{1,4})?(?![\w-])"                    # form names
    rf"|\b{STATE}\s+\d{{5}}(?:-\d{{4}})?(?!\d))"                                # ZIP codes
    r"|\d{3,}(?: \d{2,}(?!\d|[.,]\d))+"                                         # 1234 5678 9012
    rf"|(?=[A-Za-z]*\d)[A-Za-z0-9]+(?:{DASH}[A-Za-z0-9]+)*")


COLUMN = re.compile(r"\b(?:routing|accounts?|acct|card|iban|ssn|itin|ein|tin|tax\s*id|social\s*security)\b", re.I)


class CantRead(Exception):
    """The file can't be read. The message is safe to show."""


def looks_like_ssn(text):
    """True if any part of the text is shaped like an SSN. Phone numbers, ZIP+4 and dates aren't."""
    return any(p.search(text) for p in SSN) or bool(NINE.search(text))


def redact(text):
    for p in SSN:
        text = p.sub("[SSN hidden]", text)
    text = PARTLY_MASKED.sub("[SSN hidden]", text)
    text = EIN.sub("[EIN hidden]", text)
    text = ZIP_SHAPED.sub(lambda m: m.group() if m.group(1) else "[number hidden]", text)
    text = LONG.sub("[number hidden]", NINE.sub("[number hidden]", text))
    near = [(m.start() - 60, m.end() + 100) for m in BANK_WORD.finditer(text)]

    def bank(m):
        digits = re.sub(r"\D", "", m.group())
        year = re.fullmatch(r"(?:19|20)\d{2}", m.group())
        if m.group("keep") or len(digits) < 4 or year or not any(m.end() > a and m.start() < b for a, b in near):
            return m.group()
        return "[number hidden]"
    return BANK_NUMBER.sub(bank, text) if near else text


def mask_columns(text, delimiter):
    """Hide numbers in spreadsheet columns headed like "Account" or "SSN". The heading can be far from the number."""
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    except csv.Error:
        raise CantRead("This spreadsheet can't be read. Save it again as a CSV.") from None
    private = set()
    for row in rows:
        named = {i for i, cell in enumerate(row) if COLUMN.search(re.sub(r"[_-]", " ", cell)) and not re.search(r"\d{4}", cell)}
        headings = named and not any(re.search(r"\d{4}", cell) for cell in row)
        if headings:
            private |= named
            continue
        for i in private:
            if i < len(row) and len(re.sub(r"\D", "", row[i])) >= 4:
                row[i] = "[number hidden]"
    return "\n".join(" | ".join(row) for row in rows) + "\n"


def open_pdf(path):
    """A pypdf reader for the file, or CantRead with a plain reason. Never repeats what's in the file."""
    from pypdf import PdfReader
    from pypdf.errors import DependencyError
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    try:
        data = Path(path).read_bytes()
    except OSError as e:
        raise CantRead(f"Can't open the file: {e.strerror}.") from None
    if b"%PDF" not in data[:1024]:
        raise CantRead("This isn't a PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
        locked = reader.is_encrypted and not reader.decrypt("")
        if not locked:
            len(reader.pages)
    except (DependencyError, NotImplementedError):
        raise CantRead("This PDF uses AES encryption, which needs one more package. Run: python3 -m pip install cryptography\n"
                       "Or open the PDF, print it to a new PDF, and use that one.") from None
    except Exception:
        raise CantRead("This PDF is damaged or incomplete. Download it again.") from None
    if locked:
        raise CantRead("This PDF needs a password. Open it yourself, print it to a new PDF without one, and use that. "
                       "Don't share the password in chat.")
    return reader


def page_texts(reader):
    try:
        return [p.extract_text() or "" for p in reader.pages]
    except Exception:
        raise CantRead("The text in this PDF can't be read. It may be damaged. Download it again.") from None


def read(path):
    """Returns (text, warnings)."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise CantRead(f"Can't open the file: {e.strerror}.") from None
    if b"%PDF" not in data[:1024]:
        if str(path).lower().endswith(".pdf"):
            raise CantRead("This isn't a PDF, whatever its name says.")
        wide = data[:2] in (b"\xff\xfe", b"\xfe\xff")
        if not wide and b"\0" in data:
            raise CantRead("This isn't a PDF or a plain text file.")
        text = data.decode("utf-16" if wide else "utf-8-sig", errors="replace")
        kind = Path(path).suffix.lower()
        return (mask_columns(text, "\t" if kind == ".tsv" else ",") if kind in (".csv", ".tsv") else text), []
    reader = open_pdf(path)
    pages, warnings = page_texts(reader), []
    blank = [str(i) for i, t in enumerate(pages, 1) if len(re.findall(r"\w", t)) < 20]
    if len(blank) == len(pages):
        raise CantRead("This PDF has no text, so it's probably a scan or photo. Nothing can be masked in a picture. "
                       "Don't show it to an AI as it is. Cover the Social Security, employer ID and account numbers, "
                       "or type the box amounts in yourself.")
    if blank:
        warnings.append(f"Page {', '.join(blank)} has little or no text and may be a picture. It isn't shown in full here.")
    try:
        filled = any(f.get("/V") not in (None, "", "/Off") for f in (reader.get_fields() or {}).values())
    except Exception:
        filled = True
    if filled:
        warnings.append("This is a fillable form, and what's typed in its boxes isn't shown here. Type those amounts in yourself.")
    return "\n".join(f"[page {i}]\n{t}" for i, t in enumerate(pages, 1)), warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    a = ap.parse_args()
    try:
        text, warnings = read(a.file)
    except CantRead as e:
        print(f"STOP. {e}", file=sys.stderr)
        return 2
    except ImportError:
        print("The pypdf package is missing. Run: python3 -m pip install pypdf 'reportlab<5'", file=sys.stderr)
        return 5
    print(redact(text))
    for w in warnings:
        print(f"Note: {w}", file=sys.stderr)
    print("Note: masking can miss things. Names, addresses and birth dates aren't masked.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
