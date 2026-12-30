#!/usr/bin/env python3
"""Rebuild the bundled knowledge base from official government sources.

Maintainers only. People who install the skill never need to run this.

  build_knowledge.py us-code  usc26.zip        XML zip from uscode.house.gov
  build_knowledge.py ca-law                    reads leginfo's bulk zip in place (needs curl)
  build_knowledge.py irs      DIR              folder of IRS instruction PDFs (needs pdftotext)
  build_knowledge.py corporate DIR             the same for the corporate skill, plus Delaware's law (needs curl)
"""
import csv, html, io, json, re, shutil, subprocess, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "skills/do-my-taxes/knowledge"
CA_ZIP = "https://downloads.leginfo.legislature.ca.gov/pubinfo_2025.zip"
SKIP = {"notes", "note", "sourceCredit", "toc", "ref-note"}
LEVELS = {"subsection": 0, "paragraph": 1, "subparagraph": 2, "clause": 3, "subclause": 4, "item": 5, "subitem": 6}
IRS_DOCS = {
    "i1040gi": "Instructions for Form 1040 (and Schedules 1, 1-A, 2 and 3)",
    "i1040s8": "Instructions for Schedule 8812",
    "i1040sb": "Instructions for Schedule B",
    "i1040sc": "Instructions for Schedule C, Profit or Loss From Business",
    "i1040sse": "Instructions for Schedule SE, Self-Employment Tax",
    "i1040sca": "Instructions for Schedule A, Itemized Deductions",
    "i1040sd": "Instructions for Schedule D, Capital Gains and Losses",
    "i2441": "Instructions for Form 2441, Child and Dependent Care Expenses",
    "i5329": "Instructions for Form 5329, Additional Taxes on Qualified Plans",
    "i8863": "Instructions for Form 8863, Education Credits",
    "i8889": "Instructions for Form 8889, Health Savings Accounts (HSAs)",
    "i8949": "Instructions for Form 8949, Sales of Capital Assets",
    "i8959": "Instructions for Form 8959, Additional Medicare Tax",
    "i8960": "Instructions for Form 8960, Net Investment Income Tax",
    "i8962": "Instructions for Form 8962, Premium Tax Credit",
    "i8995": "Instructions for Form 8995, Qualified Business Income Deduction",
    "i1040x": "Instructions for Form 1040-X, Amended Return",
    "p17": "Publication 17, Your Federal Income Tax",
    "p334": "Publication 334, Tax Guide for Small Business",
    "p501": "Publication 501, Dependents, Standard Deduction, and Filing Information",
    "p505": "Publication 505, Tax Withholding and Estimated Tax",
    "p596": "Publication 596, Earned Income Credit",
}

CORPORATE = ROOT.parent.parent / "do-corporate-taxes/knowledge"
CORPORATE_DOCS = {
    "i1120": "Instructions for Form 1120, U.S. Corporation Income Tax Return",
    "i4562": "Instructions for Form 4562, Depreciation and Amortization",
}
DELAWARE = [("chapter-5", "8 Del. C. chapter 5, Corporation Franchise Tax", "c005"), ("fees", "8 Del. C. 391, Taxes and fees", "c001/sc18")]


def tag(el):
    return el.tag.rsplit("}", 1)[-1]


def squash(text):
    return re.sub(r"\s+", " ", text or "").strip()


def inline(el):
    """All text under el, leaving out notes and footnote markers."""
    out = [el.text or ""]
    for child in el:
        if tag(child) not in SKIP:
            out.append(inline(child))
        out.append(child.tail or "")
    return "".join(out)


def render(el, depth, lines):
    """Render one element of USLM XML as indented plain text."""
    name = tag(el)
    if name in SKIP:
        return
    pad = "  " * depth
    if name == "table":
        for row in el.iter():
            if tag(row) == "tr":
                cells = [squash(inline(c)) for c in row if tag(c) in ("td", "th")]
                if any(cells):
                    lines.append(pad + " | ".join(cells))
        return
    if name in LEVELS:
        depth = LEVELS[name]
        pad = "  " * depth
        num = head = ""
        rest = []
        for child in el:
            t = tag(child)
            if t == "num" and not num:
                num = squash(inline(child))
            elif t == "heading" and not head:
                head = squash(inline(child))
            else:
                rest.append(child)
        first = len(lines)
        label = " ".join(x for x in (num, head) if x)
        lines.append(pad + label)
        for child in rest:
            render(child, depth, lines)
        # Put "(1)" and its text on one line.
        if not head and len(lines) > first + 1 and lines[first + 1].startswith(pad):
            lines[first] = f"{lines[first]} {lines[first + 1].strip()}"
            del lines[first + 1]
        return
    blocks = set(LEVELS) | {"table", "p", "chapeau", "continuation", "content", "layout", "quotedContent"}
    if any(tag(d) in blocks for d in el.iter() if d is not el):
        if squash(el.text):
            lines.append(pad + squash(el.text))
        for child in el:
            render(child, depth, lines)
            if squash(child.tail):
                lines.append(pad + squash(child.tail))
        return
    text = squash(inline(el))
    if text:
        lines.append(pad + text)


def write_index(folder, rows):
    with open(folder / "index.tsv", "w", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["section", "heading", "file"])
        w.writerows(rows)


def us_code(path):
    out = ROOT / "us-code"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    root = ET.fromstring(zipfile.ZipFile(path).read("usc26.xml"))
    release = next(e.text for e in root.iter() if tag(e) == "docPublicationName").split("@")[-1]
    rows = []

    def walk(el, trail):
        for child in el:
            name = tag(child)
            if name in SKIP:
                continue
            if name == "section":
                num = next(c for c in child if tag(c) == "num").get("value")
                head = next((squash(inline(c)) for c in child if tag(c) == "heading"), "")
                body = []
                for c in child:
                    if tag(c) not in ("num", "heading"):
                        render(c, 0, body)
                status = child.get("status")
                if status or not body:
                    rows.append([num, f"{head} [{status or 'no text'}]", ""])
                    continue
                fn = f"s{num}.md"
                (out / fn).write_text(
                    f"# 26 U.S.C. § {num}: {head}\n\nLocation: {' > '.join(trail)}\n"
                    f"Release: Public Law {release}. Amendment notes removed.\n\n" + "\n".join(body) + "\n")
                rows.append([num, head, fn])
            else:
                t = trail
                if name in ("subtitle", "chapter", "subchapter", "part", "subpart"):
                    bits = [squash(inline(c)) for c in child if tag(c) in ("num", "heading")]
                    t = trail + [" ".join(bits)]
                walk(child, t)

    walk(next(e for e in root.iter() if tag(e) == "main"), [])
    write_index(out, rows)
    print(f"us-code: {sum(1 for r in rows if r[2])} sections, release {release}")


class RemoteFile(io.RawIOBase):
    """Read-only view of a remote file through HTTP range requests, using curl."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        head = subprocess.run(["curl", "-sfI", url], capture_output=True, text=True, check=True).stdout
        self.size = int(re.search(r"(?im)^content-length:\s*(\d+)", head).group(1))

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos

    def seek(self, off, whence=0):
        self.pos = off + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size:
            return 0
        end = min(self.size, self.pos + len(buf)) - 1
        data = subprocess.run(["curl", "-sf", "--max-time", "120", "--retry", "3", "-r", f"{self.pos}-{end}", self.url],
                              capture_output=True, check=True).stdout
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)


def ca_law():
    out = ROOT / "ca-law"
    remote = RemoteFile(CA_ZIP)
    archive = zipfile.ZipFile(io.BufferedReader(remote, 8 << 20))
    table = archive.read("LAW_SECTION_TBL.dat").decode("utf-8", "replace")
    want = []
    for line in table.split("\n"):
        c = [x.strip("`") for x in line.split("\t")]
        # Revenue and Taxation Code, Division 2, Part 10 (income tax) and Part 10.2 (administration)
        if len(c) > 15 and c[1] == "RTC" and c[8] == "2." and c[10] in ("10.", "10.2.") and c[15] == "Y":
            want.append((archive.getinfo(c[14]), c))
    want.sort(key=lambda w: w[0].header_offset)
    texts, i = {}, 0
    while i < len(want):                      # group neighbours so one request covers many sections
        j, start = i, want[i][0].header_offset
        while j + 1 < len(want) and want[j + 1][0].header_offset - want[j][0].header_offset < 400_000:
            j += 1
        end = want[j][0].header_offset + want[j][0].compress_size + 4096
        remote.seek(start)
        chunk = io.BytesIO()
        while remote.pos < min(end, remote.size):
            buf = bytearray(min(8 << 20, end - remote.pos))
            n = remote.readinto(buf)
            chunk.write(buf[:n])
        data = chunk.getvalue()
        for info, c in want[i:j + 1]:
            o = info.header_offset - start
            assert data[o:o + 4] == b"PK\x03\x04"
            skip = 30 + int.from_bytes(data[o + 26:o + 28], "little") + int.from_bytes(data[o + 28:o + 30], "little")
            blob = data[o + skip:o + skip + info.compress_size]
            if info.compress_type:
                import zlib
                blob = zlib.decompress(blob, -15)
            texts.setdefault(c[2].rstrip("."), []).append((c, blob.decode("utf-8", "replace")))
        i = j + 1
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    rows = []
    for num in sorted(texts, key=lambda n: [int(x) for x in n.split(".")]):
        body, hist = [], []
        for c, xml in texts[num]:
            xml = re.sub(r"<(/?)(p|br|tr|div)\b[^>]*>", "\n", xml, flags=re.I)
            xml = re.sub(r"<span class=\"EnSpace\"\s*/>", " ", xml)
            text = ET.fromstring("<x>" + re.sub(r"<[^>]+>", " ", xml).replace("&nbsp;", " ") + "</x>").text or ""
            body.append("\n".join(filter(None, (squash(l) for l in text.split("\n")))))
            hist.append(squash(c[13]))
        (out / f"s{num}.md").write_text(
            f"# California Revenue and Taxation Code § {num}\n\nSource: leginfo.legislature.ca.gov bulk data. "
            f"History: {' / '.join(hist)}\n\n" + "\n\n--- alternate version ---\n\n".join(body) + "\n")
        rows.append([num, body[0].replace("\n", " ")[:110], f"s{num}.md"])
    write_index(out, rows)
    print(f"ca-law: {len(rows)} sections")


def irs(folder, year="2025", docs=IRS_DOCS, root=ROOT):
    out = root / "irs" / year
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    rows = []
    for name, title in docs.items():
        pdf = Path(folder) / f"{name}.pdf"
        text = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
        pages = text.split("\f")
        body = "".join(f"\n[[page {i}]]\n{re.sub(chr(10) + '{3,}', chr(10) * 2, p.strip())}\n"
                       for i, p in enumerate(pages, 1) if p.strip())
        (out / f"{name}.md").write_text(f"# {title} ({year})\n\nSource: https://www.irs.gov/pub/irs-prior/{name}--{year}.pdf\n{body}")
        rows.append([name, title, f"{name}.md"])
    write_index(out, rows)
    print(f"irs {year}: {len(rows)} documents")


def corporate(folder):
    irs(folder, docs=CORPORATE_DOCS, root=CORPORATE)
    out = CORPORATE / "de-law"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    rows = []
    for name, title, page in DELAWARE:
        url = f"https://delcode.delaware.gov/title8/{page}/index.html"
        raw = subprocess.run(["curl", "-sSfL", url], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        raw = re.sub(r"(?s)<(script|style)\b.*?</\1>", "", raw)
        text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</?(p|div|br|li|h\d)\b[^>]*>", "\n", raw)))
        text = re.sub(r"[ \t\xa0]+", " ", text)
        text = re.sub(r"\s*\n\s*", "\n", text[text.index("CHAPTER"):])
        (out / f"{name}.md").write_text(f"# {title}\n\nSource: {url}\n\n{text.strip()}\n")
        rows.append([name, title, f"{name}.md"])
    write_index(out, rows)
    print(f"delaware: {len(rows)} documents")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "us-code": us_code(sys.argv[2])
    elif cmd == "ca-law": ca_law()
    elif cmd == "irs": irs(*sys.argv[2:4])
    elif cmd == "corporate": corporate(sys.argv[2])
    else: sys.exit(__doc__)
