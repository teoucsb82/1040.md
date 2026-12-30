"""Builds the PDF packet: cover sheet, mailing steps, completed forms."""
import io
import re
from datetime import date

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from reportlab.platypus import KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

import pdfkit
import states
from common import InputError
from engine import SKILL, dollars, money
from formmap import EXPLANATION_BOX, LATER, MAPS
from names import child_ssn, full_name, given, ssn, surname
from pdfkit import (BODY, FINE, H1, H2, LINE, ROW, SMALL, TINT, address_box, amount, late_note, lines, make_pdf, money_table, para, steps, tile, usd)

STATUS_NAME = {"single": "Single", "mfj": "Married filing jointly", "hoh": "Head of household", "qss": "Qualifying surviving spouse"}


# ------------------------------------------------------------ writing on forms

def fill(pdf_path, form, values):
    return pdfkit.fill(pdf_path, LATER.get(pdf_path.parent.name, {}).get(form) or MAPS[form], values)


def anyone_ssn(who, private):
    """Digits for "taxpayer", "spouse" or "dependent 1"."""
    if who in ("taxpayer", "spouse"):
        return private.get(f"{who}_ssn") or ""
    numbers, n = private.get("dependent_ssns") or [], int(who.split()[1])
    return numbers[n - 1] if n <= len(numbers) else ""


def in_three(tag, digits):
    return {f"{tag}_{i}": x for i, x in enumerate((digits[:3], digits[3:5], digits[5:]), 1)}


def provider_id(p, i, private):
    numbers = private.get("care_provider_ids") or []
    return "Tax-Exempt" if p.get("tax_exempt") else numbers[i] if i < len(numbers) else ""


def form_8863(q, folder, head, private):
    """Page 1 once, and page 2 for each student."""
    out, mine = [], private.get("taxpayer_ssn") or ""
    first = lines({k: x for k, x in q.items() if k != "students"}, ("8", "9", "18", "19"))
    if "1" in first:
        first.setdefault("8", 0)
    for s in q["students"]:
        v = {**first, "name": head["name"], **in_three("ssn", mine), "p2_name": head["name"], **in_three("p2_ssn", mine),
             "student": f"{s['first']} {s['last']}", **in_three("student_ssn", anyone_ssn(s["student"], private)), **{k: s.get(k) for k in ("27", "28", "29", "30", "31")}}
        for i, c in enumerate(s["schools"]):
            v.update({f"school{i}_name": c["name"], f"school{i}_address": c["address"]})
            for k, key in (("this", "form_1098t_this_year"), ("last", "form_1098t_last_year_box_7")):
                v[f"school{i}_{k}_{'yes' if c[key] else 'no'}"] = True
            v.update({f"school{i}_ein{j}": x for j, x in enumerate((c.get("ein") or "").replace("-", ""))})
        for k, last in (("23", True), ("24", False), ("25", True), ("26", True)):
            v[f"{k}_{'yes' if s[k] else 'no'}"] = True
            if s[k] == last:        # this answer sends them straight to line 31
                break
        pages = fill(folder / "f8863.pdf", "f8863", v)
        out += pages if not out else pages[1:]
    return out


def ruled(p, year):
    """A care provider's name and address, split to fit the ruled boxes on Form 2441."""
    m = re.fullmatch(r"(.+?), *([^,]+), *([A-Za-z]{2}) +(\d{5}(?:-\d{4})?)", p["address"].strip())
    if not m:
        return (p["name"], [p["address"], ""]) if year == "2025" else ([p["name"], ""], [p["address"], "", "", "", "", ""])
    street, city, state, zip_code = m.groups()
    if year == "2025":
        return p["name"], [street, f"{city}, {state} {zip_code}"]
    return [p["name"], ""], [street, "", "", city, state, zip_code]


def form_2441(x, folder, head, private):
    v = {**lines(x["lines"], ("3", "4", "5", "6", "11", "13", "14", "26")), **head, "deemed": x.get("deemed")}
    if not x["providers"]:
        v["p0_name"] = "None"
    for i, p in enumerate(x["providers"]):
        name, address = ruled(p, folder.name)
        v.update({f"p{i}_name": name, f"p{i}_address": address, f"p{i}_id": provider_id(p, i, private), f"p{i}_paid": p["paid"], f"p{i}_employee_no": True})
    for i, q in enumerate(x["people"]):
        v.update({f"q{i}_first": q["first"], f"q{i}_last": q["last"], f"q{i}_ssn": anyone_ssn(q["who"], private), f"q{i}_cost": q["expenses"], f"q{i}_over_12": q["over_12"]})
    return fill(folder / "f2441.pdf", "f2441", v)


def form_8962(q, folder, head):
    v = {**{k: x for k, x in q.items() if k != "rows" and (x or k in ("24", "25", "26"))}, **head}
    for n, row in q["rows"].items():
        v.update({f"{n}{c}": x for c, x in row.items()})
    return fill(folder / "f8962.pdf", "f8962", v)


def form_3506(x, L, folder, head, private):
    v = {**{k: a for k, a in L.items() if k != "funds"}, **head}
    for i, (what, a) in enumerate(L["funds"]):
        v[f"fund{i}_what"], v[f"fund{i}_amt"] = what, a
    for i, p in enumerate(x["providers"]):
        v.update({f"p{i}_{k}": p[k] for k in ("name", "address", "phone", "care_address", "paid")})
        v.update({f"p{i}_id": provider_id(p, i, private), f"p{i}_{p['kind']}": True})
    for i, q in enumerate(x["people"]):
        custody = q.get("custody_percent")
        v.update({f"q{i}_first": q["first"], f"q{i}_last": q["last"], f"q{i}_ssn": anyone_ssn(q["who"], private), f"q{i}_cost": q["expenses"],
                  f"q{i}_custody": f"{custody:g}" if custody else None})
        v.update({f"q{i}_disabled": True} if q["cannot_care_for_self"] else {f"q{i}_born": q["_born"].strftime("%m/%d/%Y")})
    return fill(folder / "2025-3506.pdf", "3506", v)


def dependents(fd, private):
    """The dependents section, which Forms 1040 and 1040-X share."""
    v, numbers = {}, private.get("dependent_ssns") or []
    for i, d in enumerate(fd["deps"]):
        lived = d["lived_with_you_over_half_year"]
        v.update({f"dep{i}_first": d["first"], f"dep{i}_last": d["last"], f"dep{i}_ssn": numbers[i] if i < len(numbers) else "",
                  f"dep{i}_rel": d["relationship"], f"dep{i}_lived": lived, f"dep{i}_us": lived and d["in_us"],
                  f"dep{i}_student": d["full_time_student"], f"dep{i}_disabled": d["disabled"], f"dep{i}_{d['_credit']}": True})
    return v


# The attachment sequence number printed at the top of each form.
SEQUENCE = {"Form 1040": 0, "Schedule 1": 1, "Schedule 1-A": 1.1, "Schedule 2": 2, "Schedule 3": 3, "Schedule A": 7, "Schedule B": 8, "Schedule C": 9, "Schedule D": 12, "Form 8949": 12.1,
            "Schedule SE": 17, "Form 2441": 21, "Schedule EIC": 43, "Schedule 8812": 47, "Form 8863": 50, "Form 8889": 52, "Form 8880": 54, "Form 8995": 55, "Form 8959": 71, "Form 8960": 72, "Form 8962": 73}


def in_order(forms):
    return sorted(forms, key=lambda f: SEQUENCE[f[0]])


def federal_forms(ret, fd, private):
    folder = SKILL / "forms" / str(ret["tax_year"])
    F, people, status = fd["f1040"], fd["people"], fd["status"]
    you, sp = people["taxpayer"], people.get("spouse")
    addr = ret["address"]
    cutoff = fd["data"]["born_before_for_65"]
    v = lines(F, ("9", "11a", "11b", "15", "16", "18", "22", "24", "25d", "33"))
    v.update({"first": given(you), "last": surname(you), "ssn": private.get("taxpayer_ssn"), "street": addr["street"],
              "apt": addr.get("apt"), "city": addr["city"], "state": addr["state"], "zip": addr["zip"],
              "us_home": ret["main_home_in_us_over_half_year"], status: True, "digital_no": not ret["digital_assets"], "digital_yes": ret["digital_assets"], "7b": F["7a"] > 0 and not fd["sd"],
              "claim_you": you["can_be_claimed_as_dependent"], "old": you["birth_date"] < cutoff, "blind": you["blind"],
              "occupation": you["occupation"], "phone": you.get("phone"), "email": you.get("email"),
              "lived_apart": ret.get("married_but_lived_apart"), "designee_no": True, "27c": fd["eic"]["27c"]})
    v.update({b: F[b] for a, b in (("4a", "4b"), ("5a", "5b"), ("6a", "6b")) if F.get(a)})
    if sp:
        v.update({"sp_first": given(sp), "sp_last": surname(sp), "sp_ssn": private.get("spouse_ssn"),
                  "claim_spouse": sp["can_be_claimed_as_dependent"], "sp_old": sp["birth_date"] < cutoff,
                  "sp_blind": sp["blind"], "sp_occupation": sp["occupation"]})
    if status in ("hoh", "qss"):
        v["qualifying_person"] = ret.get("qualifying_person_name")
    v.update(dependents(fd, private))
    if F["35a"] and private.get("routing"):
        v.update({"routing": private["routing"], "account": private["account"], private["account_type"]: True})
    names = " & ".join(full_name(p) for p in people.values())
    head = {"name": names, "ssn": ssn(private.get("taxpayer_ssn"))}
    s1a, s2 = fd["s1a"], fd["s2"]
    if ret["tax_year"] >= 2026:
        v["you_work_yes"], v["sp_work_yes"] = True, bool(sp)
        s1a, s2 = s1a and new_schedule_1a(ret, fd), s2 and new_schedule_2(fd)
    out = [("Form 1040", fill(folder / "f1040.pdf", "f1040", v))]
    if fd["s1"]:
        out.append(("Schedule 1", fill(folder / "f1040s1.pdf", "f1040s1", {**lines(fd["s1"]), **head, "7_box": bool(fd["s1"].get("7_repaid"))})))
    if fd["s1a"]:
        out.append(("Schedule 1-A", fill(folder / "f1040s1a.pdf", "f1040s1a", {**lines(s1a, s1a), **head})))
    if fd["s2"]:
        out.append(("Schedule 2", fill(folder / "f1040s2.pdf", "f1040s2", {**lines(s2), **head, "8_box": bool(s2.get("8"))})))
    if fd["s3"]:
        out.append(("Schedule 3", fill(folder / "f1040s3.pdf", "f1040s3", {**lines(fd["s3"]), **head})))
    x = fd["care"]
    if x and (x["lines"].get("11") or "12" in x["lines"]):
        out.append(("Form 2441", form_2441(x, folder, head, private)))
    if fd["s8863"]:
        out.append(("Form 8863", form_8863(fd["s8863"], folder, head, private)))
    if fd["s8880"]:
        out.append(("Form 8880", fill(folder / "f8880.pdf", "f8880", {**lines(fd["s8880"]), **head})))
    if fd["s8962"]:
        out.append(("Form 8962", form_8962(fd["s8962"], folder, head)))
    if fd["itemized"]:
        out.append(schedule_a_pages(fd, folder, head) if (folder / "f1040sa.pdf").exists() else ("Schedule A", placeholder("Schedule A", ret, [
            (n, fd["sa"].get(k, 0)) for n, k in SCHEDULE_A_NAMES if fd["sa"].get(k)])))
    if fd["sb"]:
        b, w = fd["sb"], dict(head)
        for kind, tag in (("interest", "int"), ("dividends", "div")):
            for i, (payer, amount) in enumerate(b[kind]):
                w[f"{tag}{i}_payer"], w[f"{tag}{i}_amt"] = payer, amount
        w.update(lines({k: b[k] for k in ("2", "4", "6")}))
        w.update({"7a_no": True, "8_no": True})
        out.append(("Schedule B", fill(folder / "f1040sb.pdf", "f1040sb", w)))
    numbers = {"taxpayer": ssn(private.get("taxpayer_ssn")), "spouse": ssn(private.get("spouse_ssn"))}
    for c in fd["sc"]:
        out.append(("Schedule C", schedule_c_pages(c, folder, {"name": full_name(people[c["owner"]]), "ssn": numbers[c["owner"]]})))
    if fd["sd"]:
        out.append(("Schedule D", fill(folder / "f1040sd.pdf", "f1040sd", {**lines(fd["sd"], ("7", "15", "16")), **head, "no_qof": True})))
    if fd["sales"]:
        out.append(("Form 8949", form_8949(fd["sales"], folder, head) if (folder / "f8949.pdf").exists() else placeholder("Form 8949", ret, [
            (f"Box {r['box']}: {r['a']}, bought {r['b'] or 'see statement'}, sold {r['c'] or 'see statement'}. Proceeds {usd(r['d'])}, cost {usd(r['e'])}"
             + (f", adjustment {usd(r['g'])}" if r["g"] else ""), r["h"]) for r in fd["sales"]])))
    for who, se in fd["se"].items():
        out.append(("Schedule SE", fill(folder / "f1040sse.pdf", "f1040sse", {**lines({k: x for k, x in se.items() if k != "7"}),
                                                                           "name": full_name(people[who]), "ssn": numbers[who]})))
    for who, x in fd["hsa"].items():
        out.append(("Form 8889", fill(folder / "f8889.pdf", "f8889", {**lines(x, ("3", "5", "6", "8", "12", "13")), "name": full_name(people[who]), "ssn": numbers[who]})))
    kids = fd["eic"]["children"]
    if kids:
        w = dict(head)
        for i, c in enumerate(kids):
            w.update({f"{i}_name": f"{c['first']} {c['last']}", f"{i}_ssn": ssn(child_ssn(c, ret, fd, private)), f"{i}_rel": c["relationship"],
                      f"{i}_months": str(c["months_lived_with_you"])})
            w.update({f"{i}_year{j}": digit for j, digit in enumerate(str(c["_born"].year))})
            if not c["_skip_4"]:
                w[f"{i}_4a_yes"], w[f"{i}_4a_no"] = c["_student_rule"], not c["_student_rule"]
                w[f"{i}_4b_yes"] = not c["_student_rule"]
        out.append(("Schedule EIC", fill(folder / "f1040sei.pdf", "f1040sei", w)))
    if fd["s8812"]:
        s = dict(fd["s8812"])
        s["12_no"] = not s["12_yes"]
        if "19_yes" in s:
            s["19_no"], s["16b_small"] = not s["19_yes"], not s["16b_big"]
        out.append(("Schedule 8812", fill(folder / "f1040s8.pdf", "f1040s8",
                                          {**lines(s, ("1", "3", "8", "10", "11", "12", "13", "14")), **head})))
    if fd["s8959"]:
        out.append(("Form 8959", fill(folder / "f8959.pdf", "f8959", {**lines(fd["s8959"], ("6", "7", "18", "22", "24")), **head})))
    if fd["s8960"]:
        out.append(("Form 8960", fill(folder / "f8960.pdf", "f8960", {**lines(fd["s8960"]), **head})))
    if fd["s8995"]:
        q = fd["s8995"]
        if not (folder / "f8995.pdf").exists():
            return in_order(out + [("Form 8995", placeholder("Form 8995", ret, [(f"Business income: {n}", a) for n, _, a in q["rows"]] + [
                (n, q[k]) for n, k in (("Loss carried in from last year", "3"), ("REIT dividends", "6"), ("Income limit (20%)", "14"), ("Deduction", "15")) if q.get(k)]))])
        w = {**lines({k: x for k, x in q.items() if k != "rows"}, ("4", "10", "11", "13", "14", "15")), **head}
        for i, (name, who, amt) in enumerate(q["rows"]):
            w[f"row{i}_name"], w[f"row{i}_id"], w[f"row{i}_amt"] = name, numbers[who], amt
        out.append(("Form 8995", fill(folder / "f8995.pdf", "f8995", w)))
    return in_order(out)


SCHEDULE_A_NAMES = (("Medical, over the 7.5% floor", "4"), ("State income or sales tax", "5a"), ("Real estate tax", "5b"), ("Personal property tax", "5c"),
                    ("State and local tax allowed after the cap", "7"), ("Mortgage interest", "8a"), ("Points not on Form 1098", "8c"),
                    ("Mortgage insurance", "8d"), ("Gifts, cash", "11"), ("Gifts, goods", "12"), ("Gifts allowed after the floor", "14"),
                    ("Total itemized deductions", "17"))


def placeholder(form, ret, rows):
    """One page of numbers for a form the IRS hasn't posted yet."""
    story = [para(f"{form}: placeholder", H1), para(f"The IRS hasn't posted the {ret['tax_year']} {form} yet. These numbers will go on it.", SMALL), Spacer(1, 10)]
    return make_pdf(story + [money_table([(escape(str(n)), x) for n, x in rows])], "Draft. Do not file.")


def new_schedule_1a(ret, fd):
    """From 2026, Schedule 1-A lists tips and overtime by employer."""
    s = dict(fd["s1a"])
    tips = [(t["employer"], dollars(money(t["amount"]))) for t in (ret.get("extra_deductions") or {}).get("qualified_tips") or []]
    overtime = [(w["employer"], dollars(money((w.get("box12") or {}).get("TT")))) for w in fd["w2s"] if money((w.get("box12") or {}).get("TT"))]
    for tag, rows, total in (("tip", tips, "4c"), ("ot", overtime, "14a")):
        if len(rows) <= 5 and sum(a for _, a in rows) == s.get(total):
            for i, (name, a) in enumerate(rows):
                s[f"{tag}{i}_name"], s[f"{tag}{i}_amt"] = name, a
    for tag in "ab":
        s[f"22{tag}_yes"] = f"22{tag}" in s
    return s


def new_schedule_2(fd):
    """From 2026, Schedule 2 separates income taxes from employment taxes."""
    s, m = dict(fd["s2"]), fd["s8959"] or {}
    s["se_medicare"], s["wage_medicare"] = m.get("13", 0), m.get("7", 0)
    s["income_total"] = s["4"] + s.get("8", 0) + s["12"] + s["se_medicare"] + s.get("18", 0)
    return s


def schedule_c_pages(c, folder, head):
    v = lines({k: x for k, x in c.items() if k not in ("owner", "other", "43")}, ("7", "28", "29", "31"))
    for i, (what, amt) in enumerate(c["other"]):
        v[f"other{i}_what"], v[f"other{i}_amt"] = what, amt
    v.update({f"43_{i}": x for i, x in enumerate(c.get("43", ()))})
    return fill(folder / "f1040sc.pdf", "f1040sc", {**v, **head})


def schedule_a_pages(fd, folder, head):
    return "Schedule A", fill(folder / "f1040sa.pdf", "f1040sa", {**lines(fd["sa"]), **head})


def form_8949(rows, folder, head):
    """One sheet has a short-term side and a long-term side. Each side holds 11 rows for one box."""
    sides = {1: [], 2: []}
    for side, boxes in ((1, "ABCGHI"), (2, "DEFJKL")):
        for box in boxes:
            mine = [r for r in rows if r["box"] == box]
            sides[side] += [(box, mine[i:i + 11]) for i in range(0, len(mine), 11)]
    pages = []
    for n in range(max(len(sides[1]), len(sides[2]))):
        v = {}
        for side in (1, 2):
            v.update({f"{side}_name": head["name"], f"{side}_ssn": head["ssn"]})
            if n < len(sides[side]):
                box, some = sides[side][n]
                v[box] = True
                for i, row in enumerate(some):
                    v.update({f"{side}_{i}_{k}": row[k] for k in "abcdefh"})
                    v[f"{side}_{i}_g"] = row["g"] or None
                v.update({f"{side}_total_{k}": sum(r[k] for r in some) for k in "degh"})
        pages += fill(folder / "f8949.pdf", "f8949", v)
    return pages


def california_forms(ret, fd, cd, private, folder):
    L, people, status = cd["f540"], fd["people"], fd["status"]
    you, sp, addr = people["taxpayer"], people.get("spouse"), ret["address"]

    def us(d):
        return date.fromisoformat(d).strftime("%m/%d/%Y")
    v = lines({k: x for k, x in L.items() if k != "96"}, ("13", "17", "19", "31", "35", "48", "64", "71", "78", "91", "95"))
    mine = ssn(private.get("taxpayer_ssn"))
    v.update({"first": you["first"], "mi": you.get("middle_initial"), "last": you["last"], "suffix": you.get("suffix"),
              "ssn": mine, "street": addr["street"], "apt": addr.get("apt"), "city": addr["city"], "state": addr["state"],
              "zip": addr["zip"], "dob": us(you["birth_date"]), "county": addr.get("county"),
              "same_address": ret["california"].get("mailing_address_is_home", True), status: True,
              "page_name": full_name(you), "page_ssn": mine, "31_schedule": not L["31_table"], "no_use_tax": L["91"] == 0,
              "coverage": True, "email": you.get("email"), "phone": you.get("phone"), "designee_no": True,
              "qss_year": ret.get("spouse_death_year") if status == "qss" else None})
    if sp:
        v.update({"sp_first": sp["first"], "sp_mi": sp.get("middle_initial"), "sp_last": sp["last"], "sp_suffix": sp.get("suffix"),
                  "sp_ssn": ssn(private.get("spouse_ssn")), "sp_dob": us(sp["birth_date"])})
    dep_ssn = private.get("dependent_ssns") or []
    for i, d in enumerate(fd["deps"]):
        v.update({f"dep{i}_first": d["first"], f"dep{i}_last": d["last"], f"dep{i}_rel": d["relationship"],
                  f"dep{i}_ssn": ssn(dep_ssn[i]) if i < len(dep_ssn) else ""})
    if L["115"] and private.get("routing"):
        v.update({"routing": private["routing"], "account": private["account"], private["account_type"]: True, "deposit": L["115"]})
    for k in ("7n", "8n", "9n", "10n"):
        v[k] = str(L[k]) if L[k] or k == "7n" else None
    out = [("Form 540", fill(folder / "2025-540.pdf", "540", v))]
    if cd["sca"]:
        out.append(("Schedule CA (540)", fill(folder / "2025-540-ca.pdf", "540-ca", {
            **lines(cd["sca"]), "1h_what": "HSA from employer" if cd["sca"]["1h_C"] else None, "name": " & ".join(full_name(p) for p in people.values()), "ssn": mine})))
    if cd["care"]:
        out.append(("FTB 3506", form_3506(fd["care"], cd["care"], folder, {"name": " & ".join(full_name(p) for p in people.values()), "ssn": mine}, private)))
    for who, x in cd["early"].items():
        p = people[who]
        out.append(("FTB 3805P", fill(folder / "2025-3805p.pdf", "3805p", {
            **x, "first": p["first"], "mi": p.get("middle_initial"), "last": surname(p), "ssn": ssn(private.get(f"{who}_ssn")), "street": addr["street"],
            "apt": addr.get("apt"), "city": addr["city"], "state": addr["state"], "zip": addr["zip"]})))
    return out


# ------------------------------------------------------------ cover and steps

def cover(ret, result, index, today, draft=False):
    fd, cd = result["federal"], result["california"]
    F, year = fd["f1040"], ret["tax_year"]
    names = " and ".join(full_name(p) for p in fd["people"].values())
    story = [para(f"{'Draft: your' if draft else 'Your'} {year} tax return at a glance", H1),
             para(f"{escape(names)}. {STATUS_NAME[fd['status']]}. Prepared {today:%B} {today.day}, {today.year}.", SMALL), Spacer(1, 10)]
    cells = [tile("Federal", F["34"], F["37"])]
    if cd:
        cells.append(tile("California", cd["f540"]["115"], cd["f540"]["111"]))
    cells += [tile(st["name"], st["refund"], st["owed"]) for st in result["states"].values()]
    t = Table([cells], colWidths=[504 / len(cells)] * len(cells))
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, LINE), ("INNERGRID", (0, 0), (-1, -1), 1, LINE), ("BACKGROUND", (0, 0), (-1, -1), TINT),
                           ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
    story.append(t)
    rows = [("Wages", F["1a"])] if fd["w2s"] else []
    if F["1e"]:
        rows.append(("Child care benefits from work, taxable part", F["1e"]))
    rows += [(n, F[k]) for n, k in (("Interest", "2b"), ("Dividends", "3b"), ("Capital gain or loss" if fd["sd"] else "Capital gain distributions", "7a")) if F[k]]
    rows += [(n, F[k]) for n, k in (("IRA withdrawals, taxable part", "4b"), ("Pensions and 401(k)s, taxable part", "5b"), ("Social Security, taxable part", "6b")) if F[k]]
    if fd["s1"]:
        rows += [(n, fd["s1"][k]) for n, k in (("Business profit or loss (Schedule C)", "3"), ("Unemployment", "7"), ("State tax refund", "1"), ("Crypto rewards", "8v"),
                                               ("HSA money not spent on medical care", "8f")) if fd["s1"].get(k)]
        rows += [(n + ", deducted", -fd["s1"][k]) for n, k in (("Half of self-employment tax", "15"), ("Teacher expenses", "11"), ("HSA contributions", "13"),
                                                               ("IRA contributions", "20"), ("Student loan interest", "21")) if fd["s1"].get(k)]
    rows += [("Adjusted gross income (line 11a)", F["11a"]), (("Itemized" if fd["itemized"] else "Standard") + " deduction (line 12e)", F["12e"])]
    if fd["s1a"]:
        rows += [(n, fd["s1a"].get(k, 0)) for n, k in (("Tips deduction", "13"), ("Overtime deduction", "21"), ("Car loan interest deduction", "30"),
                                                       ("Senior deduction", "37")) if fd["s1a"].get(k)]
    if F.get("12f"):
        rows.append(("Charity without itemizing (line 12f)", F["12f"]))
    if F.get("13a"):
        rows.append(("Qualified business income deduction (line 13a)", F["13a"]))
    rows += [("Taxable income (line 15)", F["15"]), ("Tax before credits (line 16)", F["16"])]
    if F["17"]:
        rows.append(("Marketplace insurance help to pay back (line 17)", F["17"]))
    if F["19"]:
        rows.append(("Child and dependent credits (line 19)", F["19"]))
    if fd["s3"]:
        rows += [(n, fd["s3"][k]) for n, k in (("Child care credit (Schedule 3, line 2)", "2"), ("Education credit (Schedule 3, line 3)", "3"),
                                               ("Saver's credit (Schedule 3, line 4)", "4")) if fd["s3"][k]]
    if F["23"]:
        extra = [n for n, k in (("self-employment", "4"), ("early withdrawal", "8"), ("HSA", "18"), ("extra Medicare", "11"), ("investment income", "12")) if fd["s2"].get(k)]
        rows.append((f"Other taxes: {', '.join(extra)} (line 23)", F["23"]))
    rows += [("Total tax (line 24)", F["24"]), ("Tax already withheld (line 25d)", F["25d"])]
    if F["26"]:
        rows.append(("Estimated payments (line 26)", F["26"]))
    if F["27a"]:
        rows.append(("Earned income credit (line 27a)", F["27a"]))
    if F["28"]:
        rows.append(("Refundable child tax credit (line 28)", F["28"]))
    if F["29"]:
        rows.append(("Refundable education credit (line 29)", F["29"]))
    if fd["s3"]:
        rows += [(n, fd["s3"][k]) for n, k in (("Marketplace premium credit (Schedule 3, line 9)", "9"), ("Extra Social Security tax withheld (Schedule 3, line 11)", "11")) if fd["s3"][k]]
    if draft:       # these lines were renumbered
        rows = [(n.replace("(line 13a)", "(line 13b)").replace("(line 24)", "(line 24a)"), x) for n, x in rows]
        waiting = fd["data"]["estimate_only"]
        story += [para(f"<b>Do not file this.</b> {escape(waiting['why'])} Your answers are saved in return.json. Once the forms are out, update the skill and "
                       "run it again to get the version you can mail."), Spacer(1, 6)]
    story += [para("Federal", H2), money_table(rows)]
    if cd:
        L = cd["f540"]
        rows = [("California adjusted gross income (line 17)", L["17"]), (("Itemized" if cd["itemized"] else "Standard") + " deduction (line 18)", L["18"]),
                ("Taxable income (line 19)", L["19"]), ("Total tax (line 64)", L["64"]), ("Tax already paid (line 78)", L["78"])]
        if L["40"]:
            rows.insert(3, ("Child care credit (line 40)", L["40"]))
        if L["46"]:
            rows.insert(3, ("Renter's credit (line 46)", L["46"]))
        if L["63"]:
            rows.insert(3, ("Tax on early withdrawals (line 63)", L["63"]))
        if L["91"]:
            rows.append(("Use tax (line 91)", L["91"]))
        story += [KeepTogether([para("California", H2), money_table(rows)])]
    story += [KeepTogether([para(st["name"], H2), money_table(st["cover"])]) for st in result["states"].values()]
    notes = list(result["notes"])
    for state, why in reversed(list(result["state_stops"].items())):
        notes.insert(0, f"No {state} state return is in this packet. {why}")
    if notes:
        story += [para("Read before you file", H2), ListFlowable([ListItem(para(escape(n), FINE), spaceAfter=2) for n in notes], bulletType="bullet", leftIndent=14)]
    story += [KeepTogether([para("What's in this packet", H2)] + [para(". ".join(index) + ".", FINE)])]
    story += [KeepTogether([para("Keep this sheet", H2), para(
        "Keep this sheet, a copy of the signed return, and every W-2 and 1099 for at least three years. "
        "You are responsible for what you sign, so compare each number with your own documents first. "
        "This packet was made with free software. No tax professional has reviewed it.", FINE)])]
    return make_pdf(story, "Draft. Do not file." if draft else "Keep for your records. Do not mail this page.")


def by_hand(private, people, deps, bank, where, more=False):
    out = []
    if not private.get("taxpayer_ssn") or ("spouse" in people and not private.get("spouse_ssn")) or (deps and len(private.get("dependent_ssns") or []) < len(deps)) or more:
        out.append(f"<b>Write in the Social Security numbers by hand.</b> {where} Use black ink.")
    if bank and not private.get("routing"):
        out.append(f"<b>For direct deposit,</b> write your routing and account numbers {bank} and check the account type. "
                   "If you leave them blank, your refund may be delayed.")
    return out


def care_ids(fd, private, where):
    x = fd["care"]
    if x and not all(provider_id(p, i, private) for i, p in enumerate(x["providers"])):
        return [f"<b>Write in each care provider's tax number</b> on {where}, and the number of each person cared for. Form W-10 or the year-end statement has it."]
    return []


def federal_steps(ret, fd, pages, names, private, today):
    F, data = fd["f1040"], fd["data"]
    group = next(g for g in data["mail"]["groups"] if ret["address"]["state"] in g["states"])
    due = date.fromisoformat(data["due_date"])
    joint = "spouse" in fd["people"]
    year = ret["tax_year"]
    s = [f"<b>Print packet pages {pages}.</b> Use plain white letter paper. Don't mail the cover sheet or this page.",
         "<b>Check every number</b> against your own forms and records."]
    s += by_hand(private, fd["people"], fd["deps"], "on Form 1040 page 2, lines 35b to 35d" if F["34"] else "",
                 "They go near the top of Form 1040, in the dependents section, and at the top of each schedule."
                 + (" Each child's number also goes on Schedule EIC, line 2." if fd["eic"]["children"] else ""),
                 not all(child_ssn(c, ret, fd, private) for c in fd["eic"]["children"]))
    s += care_ids(fd, private, "Form 2441, line 1")
    s.append("<b>Sign and date Form 1040, page 2,</b> in ink. " + ("Both spouses must sign. " if joint else "") + "An unsigned return gets sent back.")
    if fd["w2s"]:
        s.append("<b>Attach the federal copy (Copy B) of every W-2</b> to the front of Form 1040. Attach any 1099 that shows federal tax withheld.")
    else:
        s.append("<b>Attach any 1099 that shows federal tax withheld</b> to the front of Form 1040.")
    if any("M" in r["f"] for r in fd["sales"]):
        s.append("<b>Add your broker's list of trades</b> behind Form 8949, because the form points to it.")
    if len(names) > 1:
        s.append(f"<b>Stack the forms in this order:</b> {', '.join(names)}.")
    if F["37"]:
        s.append(f"<b>Pay {usd(F['37'])}.</b> The easiest way is online at irs.gov/payments, and then you use the first address below. "
                 f"To pay by check, make it out to \"United States Treasury\". Write your name, address, phone number, Social Security number and "
                 f"\"{year} Form 1040\" on it. Put it in the envelope without stapling it.")
    s.append("<b>Make a copy</b> of the signed return for yourself.")
    s.append("<b>Mail it with USPS Certified Mail</b> so you can prove the date. Have the envelope weighed, because more than five pages may need extra postage.")
    story = [para("How to file your federal return by mail", H1), para(f"Tax year {year}. Internal Revenue Service.", SMALL), Spacer(1, 8)]
    if today > due:
        story += [para(late_note(due, "IRS")), Spacer(1, 8)]
    story += [steps(s), para("Mail to" + (" (paid online, or not paying now)" if F["37"] else ""), H2), address_box(group["no_payment"])]
    if F["37"]:
        story += [KeepTogether([para("Mail to (check enclosed)", H2), address_box(group["with_payment"])])]
    story += [Spacer(1, 9), para("E-filing is faster if you can use it. The line-by-line sheet that came with this packet has every number "
                                "you'd type in. " + ("IRS Free File only takes the current filing season's return, so a late return needs other software "
                                "that accepts prior years, or the mail." if today > due else "Free options are at irs.gov/freefile."), SMALL)]
    return make_pdf(story, "Instructions. Do not mail this page.")


def california_steps(ret, fd, cd, pages, names, private, today):
    L, data = cd["f540"], cd["data"]
    due = date.fromisoformat(data["due_date"])
    joint = "spouse" in fd["people"]
    year = ret["tax_year"]
    s = [f"<b>Print packet pages {pages}.</b> California needs all six sides of Form 540, even blank ones. Don't mail this page.",
         "<b>Check every number</b> against your own forms and records."]
    s += by_hand(private, fd["people"], fd["deps"], "on Side 5, line 116" if L["115"] else "", "They go at the top of every side of Form 540, and in the dependents section on Side 2.")
    s += care_ids(fd, private, "form FTB 3506, line 1e") if cd["care"] else []
    s.append("<b>Sign and date Form 540 on Side 6,</b> in ink. " + ("Both spouses must sign." if joint else ""))
    if fd["w2s"]:
        s.append("<b>Attach the state copy of every W-2</b> to the lower front of Form 540. Attach any 1099 that shows California tax withheld.")
    else:
        s.append("<b>Attach any 1099 that shows California tax withheld</b> to the lower front of Form 540.")
    if L["63"]:
        s.append("<b>Write \"FTB 3805P\"</b> to the left of the amount on line 63, on Side 3 of Form 540.")
    s.append(f"<b>Stack the forms in this order:</b> {', '.join(names)}." + (
        " California wants the federal copy because your federal return includes extra schedules." if cd["attach_federal"] else
        " California wants Schedule A because you itemize there and not on the federal return." if cd["itemized"] and not fd["itemized"] else ""))
    if L["111"]:
        s.append(f"<b>Pay {usd(L['111'])}.</b> The easiest way is Web Pay at ftb.ca.gov/pay. To pay by check, make it out to \"Franchise Tax Board\" and write "
                 f"your Social Security number and \"{year} Form 540\" on it. Put it in the envelope without stapling it.")
    s.append("<b>Make a copy</b> for yourself.")
    s.append("<b>Mail it separately from your federal return,</b> with USPS Certified Mail so you can prove the date.")
    story = [para("How to file your California return by mail", H1), para(f"Tax year {year}. Franchise Tax Board.", SMALL), Spacer(1, 8)]
    if today > due:
        story += [para(late_note(due, "state")), Spacer(1, 8)]
    story += [steps(s), para("Mail to", H2), address_box(data["mail"]["amount_due" if L["111"] else "refund_or_zero"]), Spacer(1, 9),
              para("Many people can e-file free with CalFile instead: ftb.ca.gov/calfile. It uses the numbers in this packet.", SMALL)]
    return make_pdf(story, "Instructions. Do not mail this page.")


def form_1040x(ret, fd, change, private):
    people, L, addr = fd["people"], change["lines"], ret["address"]
    you, sp = people["taxpayer"], people.get("spouse")
    v = {"year": str(ret["tax_year"]), "first": given(you), "last": surname(you), "ssn": private.get("taxpayer_ssn"), "street": addr["street"],
         "apt": addr.get("apt"), "city": addr["city"], "state": addr["state"], "zip": addr["zip"], fd["status"]: True, "method": L["method"],
         **{f"from_{n}": n in change["credits_from"] for n in ("8812", "8863", "8962")}, "lived_apart": ret.get("married_but_lived_apart"), "occupation": you["occupation"],
         "phone": you.get("phone"), "email": you.get("email")}
    if sp:
        v.update(sp_first=given(sp), sp_last=surname(sp), sp_ssn=private.get("spouse_ssn"), sp_occupation=sp["occupation"])
    if fd["status"] in ("hoh", "qss"):
        v["qualifying_person"] = ret.get("qualifying_person_name")
    for line, x in L.items():
        if isinstance(x, tuple):
            if any(x):
                v.update({f"{line}_A": x[0], f"{line}_C": x[2]})
                if x[1]:
                    v[f"{line}_B"] = x[1]
        elif line not in ("method", "20", "21"):
            v[line] = x
    v["20" if L["20"] else "21"] = L["20"] or L["21"]
    if L["21"]:
        v["22"] = L["21"]
    v.update(dependents(fd, private))
    pages = fill(SKILL / "forms" / str(ret["tax_year"]) / "f1040x.pdf", "f1040x", v)
    x0, y0, x1, y1 = EXPLANATION_BOX
    for size in (10, 9, 8, 7):
        text = Paragraph(escape(change["why"]).replace("\n", "<br/>"), ParagraphStyle("why", fontName="Helvetica", fontSize=size, leading=size * 1.3))
        _, high = text.wrap(x1 - x0 - 8, y1 - y0)
        if high <= y1 - y0 - 6:
            break
    else:
        raise InputError("amend.explanation is too long for the form. Shorten it.")
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    text.drawOn(c, x0 + 4, y1 - high - 3)
    c.save()
    pages[1].merge_page(PdfReader(io.BytesIO(buf.getvalue())).pages[0])
    return pages


def amended_cover(ret, fd, change, today):
    L, year = change["lines"], ret["tax_year"]
    t = Table([[tile("Federal, extra", L["21"], L["20"])]], colWidths=[504])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, LINE), ("BACKGROUND", (0, 0), (-1, -1), TINT), ("TOPPADDING", (0, 0), (-1, -1), 9),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 11)]))
    story = [para(f"Your amended {year} tax return at a glance", H1),
             para(f"{escape(' and '.join(full_name(p) for p in fd['people'].values()))}. Prepared {today:%B} {today.day}, {today.year}.", SMALL),
             Spacer(1, 10), t, para("What changed", H2)]
    names = (("1", "Adjusted gross income"), ("2", "Standard or itemized deduction"), ("4a", "Business income deduction"), ("4b", "Schedule 1-A deductions"),
             ("5", "Taxable income"), ("6", "Tax"), ("7", "Credits"), ("10", "Other taxes"), ("11", "Total tax"), ("12", "Withheld, with extra Social Security tax"),
             ("13", "Estimated payments"), ("14", "Earned income credit"), ("15", "Other refundable credits"))
    rows = [[para(x, ROW) for x in ("Form 1040-X line", "As filed", "Change", "Corrected")]]
    rows += [[para(f"{name} (line {n})", ROW)] + [para(f'<para align="right">{amount(x)}</para>', ROW) for x in L[n]] for n, name in names if L[n][1]]
    table = Table(rows, colWidths=[264, 80, 80, 80])
    table.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    notes = [f"To get money back, the IRS generally has to receive this by {change['refund_deadline']:%B} {change['refund_deadline'].day}, "
             f"{change['refund_deadline'].year}, or within 2 years after the tax was paid if that's later."] if L["21"] else [
             "The IRS charges interest from the original due date, and may add penalties. This packet doesn't include them. Paying sooner costs less."]
    if change["changed_since"]:
        notes.append("You said the IRS changed this return, or you amended it before. The \"as filed\" column has to show the numbers after that change.")
    notes += ["If you filed a state return, it probably needs amending too. That isn't in this packet. "
              "California uses a corrected Form 540 marked as amended, with Schedule X.",
              "You are responsible for what you sign, so compare each number with your own documents first. No tax professional has reviewed this.",
              "Keep this sheet, a copy of what you mail, and your records for at least three years."]
    story += [table, para("Read before you file", H2), ListFlowable([ListItem(para(escape(n), FINE), spaceAfter=2) for n in notes], bulletType="bullet", leftIndent=14)]
    return make_pdf(story, "Keep for your records. Do not mail this page.")


def amended_steps(ret, fd, change, pages, names, private):
    L, year = change["lines"], ret["tax_year"]
    group = next(g for g in fd["data"]["amended_mail"] if ret["address"]["state"] in g["states"])
    both = "Both spouses must sign both forms. " if "spouse" in fd["people"] else ""
    s = [f"<b>Print packet pages {pages}.</b> Use plain white letter paper. Don't mail the cover sheet or this page.",
         "<b>Check every number</b> against your own forms, and check column A against the return you filed.",
         "<b>Read Part II on Form 1040-X, page 2.</b> It should say what changed and why, in your words."]
    s += by_hand(private, fd["people"], fd["deps"], "", "They go near the top of Forms 1040-X and 1040, in both dependents sections, and at the top of each schedule."
                 + (" Each child's number also goes on Schedule EIC, line 2." if fd["eic"]["children"] else ""),
                 not all(child_ssn(c, ret, fd, private) for c in fd["eic"]["children"]))
    s += ["<b>Sign and date Form 1040-X, page 2, and Form 1040, page 2,</b> in ink. " + both,
          "<b>Attach any W-2 or W-2c that supports a change</b> to the front of Form 1040-X. Add a 1099-R only if tax was withheld.",
          f"<b>Stack the forms in this order:</b> {', '.join(names)}. Put supporting statements last. Don't attach a copy of the original return."]
    if L["20"]:
        s.append(f"<b>Pay {usd(L['20'])}.</b> The easiest way is online at irs.gov/payments. To pay by check, make it out to \"United States Treasury\", write your "
                 f"name, address, phone number, Social Security number and \"{year} Form 1040-X\" on it, and put it in the envelope without stapling it.")
    else:
        s.append("<b>Expect a check.</b> The IRS doesn't use direct deposit for amended returns filed on paper.")
    s += ["<b>Make a copy</b> of the signed return for yourself.", "<b>Mail it with USPS Certified Mail</b> so you can prove the date."]
    story = [para("How to file your amended return by mail", H1), para(f"Tax year {year}. Internal Revenue Service.", SMALL), Spacer(1, 8), steps(s),
             para("Mail to", H2), address_box(group["address"]), Spacer(1, 9),
             para("If you're answering an IRS notice, mail it to the address on the notice instead. You can also e-file an amended return with software "
                  "that supports it.", SMALL)]
    return make_pdf(story, "Instructions. Do not mail this page.")


def build_amended(ret, result, change, private, today=None):
    today, fd = today or date.today(), result["federal"]
    private = {k: v for k, v in private.items() if k not in ("routing", "account", "account_type")}      # paper amendments get a check
    forms = [("Form 1040-X", form_1040x(ret, fd, change, private))] + federal_forms(ret, fd, private)
    first = amended_cover(ret, fd, change, today)

    def layout(n):
        start = len(first) + n + 1
        return amended_steps(ret, fd, change, f"{start} to {start + sum(len(p) for _, p in forms) - 1}", [n for n, _ in forms], private)
    out = PdfWriter()
    for page in first + layout(len(layout(1))) + [p for _, x in forms for p in x]:
        out.add_page(page)
    out.add_metadata({"/Title": f"Amended {ret['tax_year']} tax return packet"})
    buf = io.BytesIO()
    out.write(buf)
    return buf.getvalue()


def build_draft(ret, result, today=None):
    """For a year whose forms aren't all out: a cover sheet and every form that is, each page marked as a draft."""
    fed = federal_forms(ret, result["federal"], {})
    index = ["Page 1: this summary"] + [f"Then: {', '.join(n for n, _ in fed)}"]
    out = PdfWriter()
    for page in cover(ret, result, index, today or date.today(), draft=True) + [p for _, x in fed for p in x]:
        w, h = float(page.mediabox.width), float(page.mediabox.height)
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(w, h))
        c.setFillColor(colors.Color(0.75, 0.1, 0.1, alpha=0.16))
        c.translate(w / 2, h / 2)
        c.rotate(50)
        c.setFont("Helvetica-Bold", 62)
        c.drawCentredString(0, 14, "DRAFT")
        c.drawCentredString(0, -52, "DO NOT FILE")
        c.showPage()
        c.save()
        page = out.add_page(page)
        page.merge_page(PdfReader(io.BytesIO(buf.getvalue())).pages[0])
    out.add_metadata({"/Title": f"DRAFT {ret['tax_year']} tax return, do not file"})
    buf = io.BytesIO()
    out.write(buf)
    return buf.getvalue()


def mailing(ret, fd, code, st, pages, names, private, today):
    """The mailing page for any state in the states folder."""
    state, x, year = states.STATES[code], states.STATES[code].filing(ret, fd, st, private), ret["tax_year"]
    due = date.fromisoformat(st["data"]["due_date"])
    s = [f"<b>Print packet pages {pages}.</b> Use plain white letter paper, one side only. Don't mail this page.", "<b>Check every number</b> against your own forms and records."]
    s += by_hand(private, fd["people"], fd["deps"], x.get("bank_where") or "", x["ssn_where"])
    s += [escape(t) for t in x.get("write") or []]
    s.append(f"<b>Sign and date {x['sign']},</b> in ink. " + ("Both spouses must sign." if "spouse" in fd["people"] else ""))
    s += [escape(t) for t in x.get("attach") or []]
    s.append(f"<b>Stack the forms in this order:</b> {', '.join(names)}.")
    if st["owed"]:
        s.append(f"<b>Pay {usd(st['owed'])}.</b> {escape(x['pay'])}")
    s += ["<b>Make a copy</b> for yourself.", "<b>Mail it separately from your federal return,</b> with USPS Certified Mail so you can prove the date."]
    story = [para(f"How to file your {state.NAME} return by mail", H1), para(f"Tax year {year}. {state.AGENCY}.", SMALL), Spacer(1, 8)]
    if x.get("warning"):
        story += [para(escape(x["warning"])), Spacer(1, 8)]
    if today > due:
        story += [para(late_note(due, "state")), Spacer(1, 8)]
    story += [steps(s), para("Mail to", H2), address_box(x["address"])]
    if x.get("online"):
        story += [Spacer(1, 9), para(escape(x["online"]), SMALL)]
    return make_pdf(story, "Instructions. Do not mail this page.")


def build(ret, result, private, folder, today=None):
    """Returns PDF bytes. folder("illinois") is where a state's blank forms are.

    Page ranges depend on page counts, so the instructions are laid out twice."""
    today = today or date.today()
    fd, cd = result["federal"], result["california"]
    fed = federal_forms(ret, fd, private)
    copy = [p for _, pages in fed for p in pages]
    parts = []                                      # (state's name, its forms, its mailing page)
    if cd:
        cal = california_forms(ret, fd, cd, private, folder("california"))
        if cd["attach_federal"]:
            cal.append((states.FEDERAL_COPY, copy))
        if cd["itemized"] and not fd["itemized"]:
            head = {"name": " & ".join(full_name(p) for p in fd["people"].values()), "ssn": ssn(private.get("taxpayer_ssn"))}
            cal.append(("a copy of federal Schedule A", schedule_a_pages(fd, SKILL / "forms" / str(ret["tax_year"]), head)[1]))
        parts.append(("California", cal, lambda r, forms: california_steps(ret, fd, cd, r, [n for n, _ in forms], private, today)))
    for code, st in result["states"].items():
        state = states.STATES[code]
        forms = [(n, copy if p is None else p) for n, p in state.forms(ret, fd, st, private, folder(state.KEY))]
        parts.append((state.NAME, forms, lambda r, forms, code=code, st=st: mailing(ret, fd, code, st, r, [n for n, _ in forms], private, today)))

    def count(forms):
        return sum(len(p) for _, p in forms)

    def layout(sizes):
        """sizes: pages in the cover, the federal instructions, and each state's instructions."""
        at = sizes[0] + sizes[1] + 1
        r1 = f"{at} to {at + count(fed) - 1}"
        index = ["Page 1: this summary", f"Page {sizes[0] + 1}: how to file your federal return", f"Pages {r1}: federal forms to mail"]
        at += count(fed)
        pages = []
        for (name, forms, steps_for), size in zip(parts, sizes[2:]):
            r = f"{at + size} to {at + size + count(forms) - 1}"
            index += [f"Page {at}: how to file your {name} return", f"Pages {r}: {name} forms to mail"]
            pages.append(steps_for(r, forms))
            at += size + count(forms)
        return [cover(ret, result, index, today), federal_steps(ret, fd, r1, [n for n, _ in fed], private, today)] + pages
    text = layout([1] * (2 + len(parts)))
    text = layout([len(p) for p in text])
    out = PdfWriter()
    order = text[0] + text[1] + copy
    for steps_pages, (_, forms, _) in zip(text[2:], parts):
        order += steps_pages + [p for _, x in forms for p in x]
    for page in order:
        out.add_page(page)
    out.add_metadata({"/Title": f"{ret['tax_year']} tax return packet"})
    buf = io.BytesIO()
    out.write(buf)
    return buf.getvalue()
