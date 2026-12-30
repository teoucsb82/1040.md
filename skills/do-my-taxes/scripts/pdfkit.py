"""Drawing on blank forms, and the cover-sheet styles. No tax rules in here.

skills/do-corporate-taxes has an exact copy, because each skill has to work when it's installed alone. tests/test_shared.py compares them.
"""
import io

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Table, TableStyle
from xml.sax.saxutils import escape

INK, GRAY, LINE, TINT = colors.HexColor("#1d2733"), colors.HexColor("#5a6572"), colors.HexColor("#c9d0d8"), colors.HexColor("#eef2f6")
COMB = 1 << 24


def usd(n):
    return f"${n:,}"


def amount(n):
    """Losses go in parentheses, the way the forms ask."""
    return f"{n:,}" if n >= 0 else f"({-n:,})"


def widgets(page, full=False):
    """Every box on a page. full joins a box's name to its parents' names, for forms whose names have periods in them."""
    for ref in page.get("/Annots") or []:
        a = ref.get_object()
        if a.get("/Subtype") != "/Widget":
            continue
        parent = a["/Parent"].get_object() if "/Parent" in a else {}
        name = a.get("/T") or parent.get("/T") or ""
        # IRS radio groups keep the group name on the kids; California keeps it on the parent.
        name = str(name).split("[")[0]
        if full:
            parts, at = [], a
            while at:
                parts += [str(at["/T"])] if "/T" in at else []
                at = at["/Parent"].get_object() if "/Parent" in at else None
            name = ".".join(reversed(parts))
        flags = int(a.get("/Ff", parent.get("/Ff", 0)) or 0)
        states = []
        if "/AP" in a and "/N" in a["/AP"] and (a.get("/FT") or parent.get("/FT")) == "/Btn":
            states = [str(k)[1:].strip() for k in a["/AP"]["/N"].keys() if k != "/Off"]
        x0, y0, x1, y1 = (float(x) for x in a["/Rect"])
        yield name, [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], states, a.get("/MaxLen") or parent.get("/MaxLen"), flags


def draw_text(c, rect, text, maxlen, flags, right):
    x0, y0, x1, y1 = rect
    text = str(text)
    if flags & COMB and maxlen:
        text = text.replace("-", "")
        step = (x1 - x0) / int(maxlen)
        c.setFont("Courier", 10)
        for i, ch in enumerate(text[:int(maxlen)]):
            c.drawCentredString(x0 + step * (i + 0.5), y0 + 2.5, ch)
        return
    if y1 - y0 >= 18 and stringWidth(text, "Helvetica", 6) > x1 - x0 - 4:     # tall boxes hold several lines
        for size in (9, 8, 7, 6, 5):
            rows = simpleSplit(text, "Helvetica", size, x1 - x0 - 4)
            if len(rows) * size * 1.15 <= y1 - y0:
                break
        c.setFont("Helvetica", size)
        for i, row in enumerate(rows):
            c.drawString(x0 + 2, y1 - size * (1 + 1.15 * i), row)
        return
    size = min(10, (y1 - y0) * 0.82)
    while size > 5 and stringWidth(text, "Helvetica", size) > x1 - x0 - 4:
        size -= 0.25
    c.setFont("Helvetica", size)
    y = y0 + max(2, (y1 - y0 - size) / 2 + size * 0.14)
    if right:
        c.drawRightString(x1 - 3, y, text)
    else:
        c.drawString(x0 + 2, y, text)


def fill(pdf_path, fields, values, full=False, write=amount, ovals=()):
    """Print values onto a blank form and drop the interactive fields. Every value must land somewhere. write turns a number into text.
    ovals has the keys of ovals to fill in, for forms that don't take an X."""
    todo, pages = {}, PdfReader(str(pdf_path)).pages
    names = {name for page in pages for name, *_ in widgets(page, full)}
    for key, value in values.items():
        if value is None or value is False or value == "":
            continue
        spots = fields[key]
        for spot in (spots,) if isinstance(spots, str) else spots:
            target, _, state = (spot, "", "") if spot in names else spot.rpartition("/")     # some names have a slash of their own
            todo.setdefault(target, []).append((key, state, value))
    out, placed = PdfWriter(), set()
    for page in pages:
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(float(page.mediabox.width), float(page.mediabox.height)))
        for name, rect, states, maxlen, flags in widgets(page, full):
            for key, state, value in todo.get(name, ()):
                if state:
                    if any(s == state or s.startswith(state + " ") for s in states):
                        if key in ovals:
                            c.roundRect(rect[0] + 1, rect[1] + 1, rect[2] - rect[0] - 2, rect[3] - rect[1] - 2, (rect[3] - rect[1]) / 2 - 1, stroke=0, fill=1)
                        else:
                            x, y = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
                            c.setFont("Helvetica-Bold", 10)
                            c.drawCentredString(x, y - 3.4, "X")
                        placed.add((name, key))
                elif isinstance(value, list):  # a box ruled into rows, one item per row
                    step = (rect[3] - rect[1]) / len(value)
                    for i, row in enumerate(value):
                        if row:
                            draw_text(c, (rect[0], rect[3] - step * (i + 1), rect[2], rect[3] - step * i), row, None, 0, False)
                    placed.add((name, key))
                else:
                    number = isinstance(value, int) and not isinstance(value, bool)
                    draw_text(c, rect, write(value) if number else value, maxlen, flags, number)
                    placed.add((name, key))
        c.showPage()
        c.save()
        page = out.add_page(page)
        page.merge_page(PdfReader(io.BytesIO(buf.getvalue())).pages[0])
        if "/Annots" in page:
            del page[NameObject("/Annots")]
    lost = {(name, k) for name, items in todo.items() for k, _, _ in items} - placed
    if lost:
        raise RuntimeError(f"{pdf_path.name}: no place on the form for {sorted(lost)}")
    return list(out.pages)


def lines(d, zeros=()):
    return {k: v for k, v in d.items() if v or (k in zeros and v == 0)}


BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=10.5, leading=15, textColor=INK)
ROW = ParagraphStyle("row", parent=BODY, fontSize=9.5, leading=11.5)
FINE = ParagraphStyle("fine", parent=BODY, fontSize=9, leading=12)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=9, leading=12.5, textColor=GRAY)
H1 = ParagraphStyle("h1", parent=BODY, fontName="Helvetica-Bold", fontSize=20, leading=25, spaceAfter=3)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=12.5, leading=16, spaceBefore=9, spaceAfter=4)
TILE = ParagraphStyle("tile", parent=BODY, fontSize=9.5, alignment=TA_CENTER, textColor=GRAY)
BIG = ParagraphStyle("big", parent=BODY, fontName="Helvetica-Bold", fontSize=22, leading=27, alignment=TA_CENTER)


def para(text, style=BODY):
    return Paragraph(text, style)


def make_pdf(story, footer):
    buf = io.BytesIO()

    def foot(c, _doc):
        c.setFont("Helvetica", 8.5)
        c.setFillColor(GRAY)
        c.drawCentredString(letter[0] / 2, 30, footer)
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=46, bottomMargin=52, title="Tax return packet")
    doc.build(story, onFirstPage=foot, onLaterPages=foot)
    return list(PdfReader(io.BytesIO(buf.getvalue())).pages)


def tile(label, refund, owed):
    head = "Refund" if refund else ("You owe" if owed else "Nothing due")
    return [para(f"{label}: {head.lower()}", TILE), para(usd(refund or owed), BIG)]


def money_table(rows):
    t = Table([[para(a, ROW), para(f'<para align="right">{"-" if b < 0 else ""}{usd(abs(b))}</para>', ROW)] for a, b in rows], colWidths=[380, 124])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                           ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
    return t


def steps(items):
    return ListFlowable([ListItem(para(t), spaceAfter=7) for t in items], bulletType="1", bulletFontName="Helvetica-Bold",
                        bulletFontSize=10.5, leftIndent=20)


def address_box(rows):
    t = Table([[para("<br/>".join(escape(r) for r in rows), ParagraphStyle("a", parent=BODY, fontName="Helvetica-Bold", fontSize=12, leading=17))]],
              colWidths=[300], hAlign="LEFT")
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, INK), ("BACKGROUND", (0, 0), (-1, -1), TINT), ("LEFTPADDING", (0, 0), (-1, -1), 14),
                           ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
    return t


def late_note(due, agency):
    return (f"<b>The {due:%B} {due.day}, {due.year} deadline has passed.</b> File anyway, as soon as you can. If you owe, "
            f"the {agency} will add penalties and interest and send a bill. This packet does not include them.")
