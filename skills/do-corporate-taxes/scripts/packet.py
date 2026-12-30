"""Builds the PDF packet: cover sheet, steps, completed forms and the statements they ask for."""
import io
from datetime import date
from xml.sax.saxutils import escape

from pypdf import PdfWriter
from reportlab.platypus import KeepTogether, ListFlowable, ListItem, Spacer, Table, TableStyle

import pdfkit
from common import SKILL
from formmap import MAPS
from pdfkit import FINE, H1, H2, LINE, ROW, SMALL, TINT, address_box, amount, late_note, lines, make_pdf, money_table, para, steps, tile, usd


def fill(path, form, values):
    return pdfkit.fill(path, MAPS[form], values)


def answers(yes, no):
    return {**{f"{k}_yes": True for k in yes.split()}, **{f"{k}_no": True for k in no.split()}}


def long_date(d):
    return f"{d:%B} {d.day}, {d.year}"


def percent(x):
    return f"{x:f}".rstrip("0").rstrip(".") if "." in f"{x:f}" else f"{x:f}"


def statement(title, head, sections):
    """A plain attachment: a title, the company, and tables of text and amounts."""
    story = [para(escape(title), H1), para(escape(f"{head['name']}   EIN {head['ein'] or '____________________'}"), SMALL), Spacer(1, 8)]
    for name, columns, rows in sections:
        wide = 504 - 88 * (len(columns) - 1)
        cells = [[para(f"<b>{escape(columns[0])}</b>", ROW)] + [para(f'<para align="right"><b>{escape(c)}</b></para>', ROW) for c in columns[1:]]]
        cells += [[para(escape(str(r[0])), ROW)] + [para(f'<para align="right">{amount(v) if isinstance(v, int) else escape(str(v))}</para>', ROW) for v in r[1:]] for r in rows]
        t = Table(cells, colWidths=[wide] + [88] * (len(columns) - 1), repeatRows=1)
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        story += [para(escape(name), H2), t]
    return make_pdf(story, title)


def federal_statement(fed, year, head):
    F, out = fed["f1120"], []
    if fed["other_income"]:
        out.append(("Form 1120, line 10: other income", ("Kind", "Amount"), fed["other_income"] + [("Total", F["10"])]))
    if fed["other"]:
        out.append(("Form 1120, line 26: other deductions", ("Kind", "Amount"), fed["other"] + [("Total", F["26"])]))
    if fed["gifts_given"] or fed["gifts_used"] or fed["gifts_left"]:
        rows = [(f"Given in {year}", fed["gifts_given"])] + [(f"Deducted now, from {y}", a) for y, a in fed["gifts_used"]] + [(f"Carried to later years, from {y}", a) for y, a in fed["gifts_left"]]
        out.append(("Form 1120, line 19: charitable contributions (10% limit)", ("", "Amount"), rows))
    if fed["losses"]:
        out.append(("Form 1120, line 29a: net operating loss deduction", ("Year of loss", "Carried in", "Used now", "Left"),
                    [(str(r["year"]), r["had"], r["used"], r["left"]) for r in fed["losses"]]
                    + [("Limit: 80% of taxable income before this deduction", "", max(0, round(F["28"] * fed["data"]["loss_limit"])), "")]))
    if fed["goods"] and fed["goods"]["other"]:
        out.append(("Form 1125-A, line 5: other costs", ("Kind", "Amount"), fed["goods"]["other"] + [("Total", fed["goods"]["lines"]["5"])]))
    return statement(f"Statement for Form 1120, tax year {year}", head, out) if out else []


def owner_ssn(name, private):
    n = (private.get("owner_ssns") or {}).get(name) or ""
    return f"{n[:3]}-{n[3:5]}-{n[5:]}" if n else ""


def period(fed, year):
    """Only a short first year needs its dates written in."""
    return (fed["begins"], date(year, 12, 31)) if fed["begins"] != date(year, 1, 1) else None


def federal_forms(ret, fed, private, year):
    folder, F, co, addr = SKILL / "forms" / str(year), fed["f1120"], ret["company"], ret["company"]["address"]
    own, a = fed["owners"], ret["answers"]
    head = {"name": co["name"], "ein": private.get("ein") or ""}
    v = {**lines(F, ("1c", "3", "11", "27", "28", "29c", "30", "31", "33")), **{f"J{k}": x for k, x in fed["schedule_j"].items() if x or k in ("1a", "2", "4", "7", "11a", "12", "19", "23")}}
    v.update({**head, "street": addr["street"], "room": addr.get("room"), "city": addr["city"], "state": addr["state"], "country": "USA", "zip": addr["zip"],
              "formed": fed["formed"].strftime("%m/%d/%Y"), "assets": fed["assets"], "initial": fed["first_return"], "name_change": co["name_changed"], "address_change": co["address_changed"],
              "personal_service": co["personal_service"], "holding_company": bool(fed["ph"]), "title": ret["officer"]["title"], co["accounting"]: True,
              "K2a": co["business_code"], "K2b": co["business_activity"], "K2c": co["product_or_service"], "K9": fed["exempt_interest"] or None,
              "K10": a["number_of_shareholders"] if a["number_of_shareholders"] <= 100 else None, "K12": fed["loss_available"] or None, "K13": 0})
    if period(fed, year):
        first, last = period(fed, year)
        v.update({"begin": f"{first:%B} {first.day}", "end": f"{last:%B} {last.day}", "end_year": str(year)[2:]})
    if F["4"]:
        v.update({"C20": F["4"], "C23": F["4"]})
    v.update(answers("K13 K29c", "K3 K4a K5a K5b K6 K7 K14 K16 K17 K18 K19 K20 K21 K22 K23 K24 K25 K26 K27 K28 K29a K30a K30b K30c K31"))
    v["K4b_yes" if own["big"] else "K4b_no"] = True
    v["K15a_yes" if a["made_payments_that_need_1099s"] else "K15a_no"] = True
    if a["made_payments_that_need_1099s"]:
        v["K15b_yes" if a["sent_required_1099s"] else "K15b_no"] = True
    if F["37b"] and private.get("routing"):
        v.update({"routing": private["routing"], "account": private["account"], private["account_type"]: True})
    out = [("Form 1120", fill(folder / "f1120.pdf", "f1120", v))]
    if own["big"]:
        w = dict(head)
        for i, o in enumerate(own["big"]):
            w.update({f"p{i}_name": o["name"], f"p{i}_ssn": owner_ssn(o["name"], private), f"p{i}_country": o["citizenship"], f"p{i}_percent": percent(o["percent"]) + "%"})
        out.append(("Schedule G", fill(folder / "f1120sg.pdf", "f1120sg", w)[:1]))
    if fed["ph"]:
        w, top = {**head, **lines(fed["ph"], ("13", "26"))}, []
        for o in sorted((o for o in own["all"] if o["kind"] == "individual"), key=lambda o: -o["percent"])[:5]:
            top.append(o)
            if sum(x["percent"] for x in top) > fed["data"]["holding_company_owners"]:
                break
        for i, o in enumerate(top):
            w.update({f"p{i}_name": o["name"], f"p{i}_address": o.get("address"), f"p{i}_percent": percent(o["percent"])})
        w["total_common"] = percent(sum(o["percent"] for o in top))
        out.append(("Schedule PH", fill(folder / "f1120sph.pdf", "f1120sph", w)))
    if fed["goods"]:
        out.append(("Form 1125-A", fill(folder / "f1125a.pdf", "f1125a", {**head, **lines(fed["goods"]["lines"], ("6", "8")), "cost": True, "263a_no": True, "changed_no": True})[:1]))
    am = fed["amortization"]
    if am["total"]:
        w = {**head, "activity": co["business_activity"], "43": am["old"] or None, "44": am["total"]}
        for i, r in enumerate(am["rows"]):
            w.update({f"r{i}_{k}": r[k] for k in ("what", "begins", "cost", "section", "period", "amount")})
        out.append(("Form 4562", fill(folder / "f4562.pdf", "f4562", w)))
    extra = federal_statement(fed, year, head)
    if extra:
        out.append(("the statement", extra))
    return out


def california_forms(ret, fed, ca, private, folder, year):
    L, c, co, addr, d = ca["form100"], ca["answers"], ret["company"], ret["company"]["address"], ca["data"]
    head = {"name": co["name"], "ca_number": c.get("corporation_number"), "ein": private.get("ein") or ""}
    v = {**lines(L, ("1", "9", "17", "18", "22", "23", "28", "30", "36")), **head, "sos_number": c.get("secretary_of_state_number"), "street": " ".join(x for x in (addr["street"], addr.get("room")) if x),
         "city": addr["city"], "state": addr["state"], "zip": addr["zip"], "rate": f"{d['tax_rate'] * 100:.2f}", "F_code": co["business_code"], "F_activity": co["business_activity"],
         "F_product": co["product_or_service"], "G_date": fed["formed"].strftime("%m/%d/%Y"), "G_state": co["state_of_incorporation"], "G_country": "USA", "H": ca["started"].strftime("%m/%d/%Y"),
         "Q": f"{addr['street']}, {addr['city']}, {addr['state']} {addr['zip']}", f"R_{co['accounting']}": True, "title": ret["officer"]["title"], "phone": ret["officer"].get("phone"),
         "email": ret["officer"].get("email"), {"yes": "Z_yes", "no": "Z_no", "not needed": "Z_na"}[c["information_returns_filed"]]: True,
         "P_in" if addr["state"].upper() == "CA" else "P_out": True}
    if period(fed, year):
        v.update({"begin": period(fed, year)[0].strftime("%m/%d/%Y"), "end": period(fed, year)[1].strftime("%m/%d/%Y")})
    majority = max((o["percent"] for o in fed["owners"]["all"]), default=0) > 50
    v.update(answers("", "B1 B4 C1 C2 C3 E L2 M N S T U V1 W X Y AA BB CC"))
    for k, yes in (("I", c["inactive_everywhere"]), ("J", c["first_california_year"]), ("L1", majority), ("L3", c["same_people_control_other_companies"]), ("DD1", c["filed_unclaimed_property_report"])):
        v[f"{k}_yes" if yes else f"{k}_no"] = True
    if c["filed_unclaimed_property_report"]:
        v.update({"DD_date": c["last_unclaimed_property_report"], "DD_amount": c["last_unclaimed_property_amount"]})
    if majority or c["same_people_control_other_companies"]:
        v["L_country"] = "USA"
    if L["43"] and private.get("routing"):
        v.update({"routing": private["routing"], "account": private["account"], private["account_type"]: True})
    sections, taxes = [], [(t["what"], t["paid_to"], t["amount"], 0 if t["kind"] == "not_on_income" else t["amount"]) for t in fed["taxes"]]
    if taxes:
        if len(taxes) > 2:
            sections.append(("Form 100, Schedule A: taxes deducted", ("Tax and who it was paid to", "Total", "Added back"), [(f"{w}, {t}", a, b) for w, t, a, b in taxes]))
            taxes = [("See attached statement", "", sum(t[2] for t in taxes), sum(t[3] for t in taxes))]
        for i, (what, to, total, back) in enumerate(taxes):
            v.update({f"A{i}_what": what, f"A{i}_to": to, f"A{i}_total": total, f"A{i}_back": back or None})
        v.update({"A_total": sum(t[2] for t in taxes), "A_back": sum(t[3] for t in taxes)})
    if L["8"]:
        sections.append(("Form 100, line 8: other additions", ("Kind", "Amount"), [("Charitable contributions deducted on the federal return", L["8"])]))
    if L["14"] or ca["gifts_left"]:
        sections.append(("Form 100, line 14: charitable contributions (10% limit)", ("", "Amount"), [(f"Deducted now, from {y}", a) for y, a in ca["gifts_used"]]
                         + [(f"Carried to later years, from {y}", a) for y, a in ca["gifts_left"]]))
    if majority or c["same_people_control_other_companies"]:
        sections.append(("Form 100, question L: who owns the stock", ("Name and address", "Taxpayer ID", "Percent"),
                         [(f"{o['name']}, {o.get('address') or ''}", owner_ssn(o["name"], private) or "__________", percent(o["percent"])) for o in fed["owners"]["all"]]))
    out = [("Form 100", fill(folder / "2025-100.pdf", "100", v))]
    if ca["losses"] or ca["new_loss"]:
        used, w = L["19"], {**head, "c_corp": True}
        if ca["new_loss"]:
            kind, n = ca["new_loss_type"], ca["new_loss"]
            w.update({"I1": n, "I3": n, "I4a": n if kind == "NB" else None, "I4b": n if kind == "ESB" else None, "I4c": n if kind != "GEN" else 0, "I5": n if kind == "GEN" else 0, "I6": n,
                      "new_sic": c.get("sic_code") if kind != "GEN" else None, "new_type": kind, "new_loss": n, "new_left": n})
        w["II1"] = max(0, L["18"])
        for i, r in enumerate(ca["losses"]):
            w.update({f"r{i}_{k}": str(r[k]) if k == "year" else r[k] for k in ("year", "sic", "type", "original", "had", "used", "balance", "left")})
        w.update({"III1": used, "III2": 0, "III3": used, "IV1": sum(r["left"] for r in ca["losses"]) + ca["new_loss"]})
        out.append(("FTB 3805Q", fill(folder / "2025-3805q.pdf", "3805q", w)))
    if sections:
        out.append(("the statement", statement(f"Statement for California Form 100, taxable year {year}", head, sections)))
    return out


def bullets(notes):
    return ListFlowable([ListItem(para(escape(n), FINE), spaceAfter=2) for n in notes], bulletType="bullet", leftIndent=14)


def cover(ret, r, index, today):
    fed, ca, de, year = r["federal"], r["california"], r["delaware"], r["year"]
    F = fed["f1120"]
    cells = [tile("Federal", F["36"], F["35"])]
    if ca:
        cells.append(tile("California", ca["form100"]["41"], ca["form100"]["45"]))
    if de:
        cells.append(tile("Delaware", 0, de["total"]))
    t = Table([cells], colWidths=[504 / len(cells)] * len(cells))
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, LINE), ("INNERGRID", (0, 0), (-1, -1), 1, LINE), ("BACKGROUND", (0, 0), (-1, -1), TINT), ("TOPPADDING", (0, 0), (-1, -1), 9),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
    story = [para(f"{escape(ret['company']['name'])}: {year} taxes at a glance", H1), para(f"C corporation. Prepared {long_date(today)}.", SMALL), Spacer(1, 10), t]
    rows = [("Sales, after refunds (line 1c)", F["1c"])] + [(n, F[k]) for n, k in (("Cost of goods sold (line 2)", "2"), ("Dividends (line 4)", "4"), ("Interest (line 5)", "5"), ("Other income (line 10)", "10")) if F[k]]
    rows += [("Total deductions (line 27)", F["27"]), ("Profit or loss (line 28)", F["28"])]
    if F["29a"]:
        rows.append(("Old losses used (line 29a)", F["29a"]))
    rows += [("Taxable income (line 30)", F["30"]), ("Total tax (line 31)", F["31"]), ("Already paid (line 33)", F["33"])]
    story += [para("Federal, Form 1120", H2), money_table(rows)]
    if ca:
        L = ca["form100"]
        rows = [("Profit or loss for California (line 18)", L["18"])] + ([("Old losses used (line 19)", L["19"])] if L["19"] else []) + [("Total tax (line 30)", L["30"]), ("Already paid (line 36)", L["36"])]
        story.append(KeepTogether([para("California, Form 100", H2), money_table(rows)]))
    if de:
        story.append(KeepTogether([para("Delaware, annual report", H2), money_table([(f"Franchise tax ({de['method']} method)", de["tax"]), ("Report filing fee", de["fee"])])]))
    notes = [f"No {s} state filing is in this packet. {why}" for s, why in r["state_stops"].items()] + r["notes"]
    if notes:
        story += [para("Read before you file", H2), bullets(notes)]
    story += [KeepTogether([para("What's in this packet", H2), para(". ".join(index) + ".", FINE)]),
              KeepTogether([para("Keep this sheet", H2), para("Keep this sheet, a copy of everything you send, and the company's records. Whoever signs is responsible for what it says, so compare each "
                                                              "number with the books first. This packet was made with free software. No tax professional has reviewed it.", FINE)])]
    return make_pdf(story, "Keep for the company's records. Do not mail this page.")


def missing(private, more):
    out = []
    if not private.get("ein"):
        out.append("<b>Write in the company's EIN by hand,</b> in black ink, at the top of every form and statement.")
    if more:
        out.append(more)
    return out


def federal_steps(ret, r, pages, names, private, today):
    fed, year = r["federal"], r["year"]
    F, d = fed["f1120"], fed["data"]
    group = next((g for g in d["mail"] if ret["company"]["address"]["state"].upper() in g["states"]), None)
    due = date.fromisoformat(d["due_date"])
    must_efile = ret["answers"]["files_10_or_more_returns"]
    s = [f"<b>Print packet pages {pages}.</b> Use plain white letter paper. Don't mail the cover sheet or this page.", "<b>Check every number</b> against the company's books."]
    ssns = fed["owners"]["big"] and not all(owner_ssn(o["name"], private) for o in fed["owners"]["big"])
    s += missing(private, "<b>Write in each owner's Social Security number</b> on Schedule G, Part II." if ssns else None)
    if F["37b"] and not private.get("routing"):
        s.append("<b>For direct deposit,</b> write the company's routing and account numbers on lines 37c to 37e.")
    s.append(f"<b>Have an officer sign and date Form 1120, page 1,</b> in ink. {escape(ret['officer']['name'])} is listed as {escape(ret['officer']['title'])}. An unsigned return doesn't count as filed.")
    if len(names) > 1:
        s.append(f"<b>Stack the forms in this order:</b> {', '.join(names)}.")
    if F["35"]:
        s.append(f"<b>Pay {usd(F['35'])} online</b> at irs.gov/payments, from the company's bank account. Companies have to pay electronically.")
    s += ["<b>Make a copy</b> of the signed return for the company.", "<b>Mail it with USPS Certified Mail</b> so you can prove the date."]
    story = [para("How to file the federal return by mail", H1), para(f"Form 1120, tax year {year}. Internal Revenue Service.", SMALL), Spacer(1, 8)]
    if must_efile:
        story += [para("<b>Don't mail this one.</b> A company that files 10 or more returns of any kind in the year, counting W-2s, 1099s and payroll returns, has to e-file Form 1120. "
                       "Type the numbers from the line-by-line sheet into business tax software."), Spacer(1, 8)]
    if today > due:
        story += [para(late_note(due, "IRS")), Spacer(1, 4), para(f"If it's more than 60 days late, the smallest penalty is ${d['late_minimum']} or the tax due, whichever is less. "
                  f"With no tax due, that comes to $0. If the company filed Form 7004 on time, the deadline was {long_date(date.fromisoformat(d['extended_due_date']))}.", SMALL), Spacer(1, 6)]
    story += [steps(s), para("Mail to", H2), address_box(group["address"]) if group else para("The IRS address for this location isn't in this skill. Look under \"Where to File\" in the Form 1120 instructions.")]
    return make_pdf(story, "Instructions. Do not mail this page.")


def california_steps(ret, r, pages, names, private, today):
    ca, year = r["california"], r["year"]
    L, d = ca["form100"], ca["data"]
    due = date.fromisoformat(d["due_date"])
    number = ca["answers"].get("corporation_number")
    later = date.fromisoformat(d["extended_due_date"])
    first = [f"<b>Easiest: e-file.</b> Type the numbers from packet pages {pages} into business tax software that supports Form 100. The line-by-line sheet has them in order.",
             "<b>To mail it instead, ask for a waiver first.</b> Go to ftb.ca.gov and search for \"business e-file waiver\". Cost and technology limits are accepted reasons. Ask every year.",
             f"<b>Mailing without a waiver</b> can bring a ${d['efile_penalty_first']} penalty the first time and ${d['efile_penalty_later']} each time after, unless there's a good reason (R&amp;TC 19171)."]
    s = [f"<b>Print packet pages {pages},</b> in black ink. California needs all six sides of Form 100, even blank ones."]
    more = [x for x, there in (("the California corporation number", number), ("each owner's Social Security number in the statement", "the statement" not in names or all(
        owner_ssn(o["name"], private) for o in r["federal"]["owners"]["big"]))) if not there]
    s += missing(private, f"<b>Write in {' and '.join(more)}.</b>" if more else None)
    s += ["<b>Have an officer sign and date Side 3.</b>", f"<b>Stack the forms in this order:</b> {', '.join(names)}. Don't staple them.", "<b>Make a copy</b> for the company."]
    story = [para("How to file the California return", H1), para(f"Form 100, taxable year {year}. Franchise Tax Board.", SMALL), Spacer(1, 6),
             para("California requires business returns made with software to be e-filed. This packet counts as software."), Spacer(1, 6)]
    if today > due:
        story += [para(f"<b>Tax was due {long_date(due)}.</b> " + (f"California gives everyone until {long_date(later)} to send the return, but not to pay." if today <= later else
                  f"The automatic extension ended {long_date(later)} too. File as soon as you can. The state will bill any penalties and interest, which aren't in this packet.")), Spacer(1, 6)]
    story += [steps(first)]
    if L["45"]:
        story += [para(f"<b>Pay {usd(L['45'])}</b> with Web Pay for Businesses at ftb.ca.gov/pay. You can pay before you file."), Spacer(1, 4)]
    story += [para("If you have a waiver and are mailing it", H2), steps(s), KeepTogether([para("Mail to" + (" (paid online)" if L["45"] else ""), H2), address_box(d["mail"]["no_payment"])])]
    if L["45"]:
        story.append(para(f"Paying by check? Use Sacramento, CA {d['mail']['with_payment'][2][-10:]} instead, make it out to \"Franchise Tax Board\", and write the corporation number and \"{year} Form 100\" on it.", SMALL))
    return make_pdf(story, "Instructions. Do not mail this page.")


def delaware_sheet(ret, r, today):
    de, year = r["delaware"], r["year"]
    d, x, addr = de["data"], de["details"], ret["company"]["address"]
    due = date.fromisoformat(d["due_date"])

    def show(v):
        return "not possible, no shares issued" if v is None else f"${v:,.2f}"
    s = [f"<b>Go to {d['file_at'].replace('https://', '')}</b> and choose the option to file an annual report. You need the company's seven-digit Delaware file number. It's on the certificate of incorporation or the notice sent to the registered agent.",
         "<b>Enter the stock details below,</b> with issued shares and gross assets. Without those two, Delaware charges the authorized shares method.",
         f"<b>Check that the tax comes to about {usd(de['tax'])},</b> plus the {usd(de['fee'])} report fee.",
         "<b>List every director</b> with an address, and the officer who signs.", "<b>Pay online and save the receipt.</b> Nothing gets mailed."]
    story = [para("Delaware annual report and franchise tax", H1), para(f"Report for {year}. Delaware Division of Corporations.", SMALL), Spacer(1, 8)]
    if today > due:
        story += [para(f"<b>This was due {long_date(due)}.</b> Expect a ${d['late_penalty']} late penalty and {d['late_interest_monthly'] * 100:.1f}% interest a month on the unpaid tax. They aren't included here."), Spacer(1, 8)]
    rows = [("Authorized shares method", show(de["by_shares"])), ("Assumed par value method", show(de["by_value"]))]
    if de["per_share"] is not None:
        rows += [("Gross assets divided by issued shares", f"${de['per_share']:.6f}"), ("Assumed par value capital", f"${de['capital']:,.0f}")]
    if de["part_of_year"] < 1:
        rows.append(("Part of the year the company existed", f"{de['part_of_year'] * 100:.1f}%"))
    if not de["active"]:
        rows.append(("Half rate for a year with no business", "50%"))
    facts = [("Principal place of business", f"{addr['street']}, {addr['city']}, {addr['state']} {addr['zip']}"), ("Nature of business", ret["company"]["business_activity"])]
    facts += [(f"{n}: authorized shares, par value", f"{k:,}, " + ("no par" if p is None else f"${p.normalize():f}")) for n, k, p in de["stock"]]
    facts += [("Issued shares", f"{de['issued']:,}"), ("Total gross assets", f"${de['assets']:,.0f}")]
    facts += [("Director", f"{p['name']}, {p['address']}") for p in x.get("directors") or []]
    facts.append(("Officer signing", f"{ret['officer']['name']}, {ret['officer']['title']}"))

    def table(rows):
        t = Table([[para(escape(a), ROW), para(escape(b), ROW)] for a, b in rows], colWidths=[210, 294])
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        return t
    story += [steps(s), KeepTogether([para("What to enter", H2), table(facts)]), KeepTogether([para("How the tax was worked out", H2), table(rows), Spacer(1, 5),
              para("Amounts are for a full year. Delaware charges the lower of the two (8 Del. C. 503). The state's site has the final number.", SMALL)])]
    return make_pdf(story, "Instructions. Do not mail this page.")


def build(ret, r, private, ca_folder, today=None):
    today, year = today or date.today(), r["year"]
    fed = federal_forms(ret, r["federal"], private, year)
    cal = california_forms(ret, r["federal"], r["california"], private, ca_folder, year) if r["california"] else []
    names = [n for n, _ in fed]
    if cal:
        cal.append(("a copy of the federal return", [p for _, x in fed for p in x]))
    cal_names = [n for n, _ in cal]
    dela = delaware_sheet(ret, r, today) if r["delaware"] else []

    def count(forms):
        return sum(len(p) for _, p in forms)

    def layout(c, f, s):
        f1 = c + f + 1
        s1 = f1 + count(fed) + s
        r1, r2 = f"{f1} to {f1 + count(fed) - 1}", f"{s1} to {s1 + count(cal) - 1}"
        index = ["Page 1: this summary", f"Page {c + 1}: how to file the federal return", f"Pages {r1}: federal forms to mail"]
        end = f1 + count(fed)
        if cal:
            index += [f"Page {end}: how to file the California return", f"Pages {r2}: California forms"]
            end = s1 + count(cal)
        if dela:
            index.append(f"Page {end}: the Delaware report")
        return cover(ret, r, index, today), federal_steps(ret, r, r1, names, private, today), california_steps(ret, r, r2, cal_names, private, today) if cal else []
    parts = layout(1, 1, 1)
    parts = layout(*(len(p) for p in parts))
    out = PdfWriter()
    for page in parts[0] + parts[1] + [p for _, x in fed for p in x] + parts[2] + [p for _, x in cal for p in x] + dela:
        out.add_page(page)
    out.add_metadata({"/Title": f"{year} corporate tax packet"})
    buf = io.BytesIO()
    out.write(buf)
    return buf.getvalue()
