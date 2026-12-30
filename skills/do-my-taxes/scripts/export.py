"""Exports for people who'd rather e-file: a line-by-line sheet, a TurboTax import file, and an OpenTaxSolver input file."""
import csv
import io
import json
import re
from decimal import Decimal as D

from engine import SKILL, money

LABELS = {
    "Form 1040": ("f1040", {"1a": "Wages from W-2 box 1", "1e": "Taxable dependent care benefits", "1z": "Total of lines 1a to 1h", "2a": "Tax-exempt interest", "2b": "Taxable interest", "4a": "IRA distributions, total", "4b": "IRA distributions, taxable", "5a": "Pensions and annuities, total",
                            "5b": "Pensions and annuities, taxable", "6a": "Social Security benefits, total", "6b": "Social Security benefits, taxable", "3a": "Qualified dividends",
                            "3b": "Ordinary dividends", "8": "Additional income from Schedule 1", "10": "Adjustments from Schedule 1",
                            "13a": "Qualified business income deduction", "7a": "Capital gain or loss. Check box 7b if there is no Schedule D", "9": "Total income",
                            "11a": "Adjusted gross income", "11b": "Adjusted gross income", "12e": "Standard or itemized deduction",
                            "13b": "Additional deductions from Schedule 1-A", "14": "Total deductions", "15": "Taxable income", "16": "Tax",
                            "17": "Amount from Schedule 2, line 3", "18": "Line 16 plus line 17", "19": "Child tax credit or credit for other dependents", "20": "Credits from Schedule 3", "21": "Total credits", "22": "Tax after credits",
                            "23": "Other taxes from Schedule 2", "24": "Total tax", "25a": "Federal tax withheld, W-2s", "25b": "Federal tax withheld, 1099s", "25c": "Additional Medicare Tax withheld", "25d": "Total withheld",
                            "26": "Estimated tax payments", "27a": "Earned income credit", "28": "Additional child tax credit", "29": "Refundable American opportunity credit", "31": "Payments and credits from Schedule 3", "32": "Refundable credits", "33": "Total payments",
                            "34": "Overpaid", "35a": "Refund", "37": "Amount you owe"}),
    "Schedule 1": ("s1", None),
    "Schedule 1-A": ("s1a", None),
    "Schedule 2": ("s2", None),
    "Schedule A": ("sa", None),
    "Schedule D": ("sd", None),
    "Schedule 8812": ("s8812", None),
    "Schedule 3": ("s3", None),
    "Form 8863": ("s8863", None),
    "Form 8880": ("s8880", None),
    "Form 8962": ("s8962", None),
    "Form 8959": ("s8959", None),
    "Form 8960": ("s8960", None),
    "Form 8995": ("s8995", None),
    "Form 540": ("f540", {"7": "Personal exemption", "8": "Blind exemption", "9": "Senior exemption", "10": "Dependent exemptions", "11": "Exemption amount",
                          "12": "State wages", "13": "Federal AGI", "14": "Subtractions from Schedule CA", "15": "Line 13 minus line 14",
                          "17": "California AGI", "18": "Standard or itemized deduction", "19": "Taxable income", "31": "Tax", "32": "Exemption credits",
                          "33": "Tax after exemption credits", "35": "Tax", "40": "Child care credit (FTB 3506)", "46": "Renter's credit", "47": "Total credits", "48": "Tax after credits", "63": "Other taxes: early withdrawals (FTB 3805P)", "16": "Additions from Schedule CA",
                          "64": "Total tax", "71": "California tax withheld", "72": "Estimated payments", "78": "Total payments", "91": "Use tax",
                          "93": "Payments balance", "94": "Use tax balance", "95": "Payments after penalty", "97": "Overpaid tax", "99": "Overpaid tax available",
                          "100": "Tax due", "111": "Amount you owe", "114": "Total amount due", "115": "Refund"}),
}


def line_sheet(result):
    """CSV of every number, in form order, for typing into Free File Fillable Forms, CalFile or any tax software."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["form", "line", "description", "amount"])
    fd, cd = result["federal"], result["california"]
    if fd["sb"]:
        for kind, line in (("interest", "1"), ("dividends", "5")):
            for payer, amount in fd["sb"][kind]:
                w.writerow(["Schedule B", line, payer, amount])
    for r in fd["sales"]:
        w.writerow(["Form 8949", f"box {r['box']}", f"{r['a']}; acquired {r['b'] or 'see statement'}; sold {r['c'] or 'see statement'}; "
                    f"proceeds {r['d']}; cost {r['e']}; code {r['f'] or 'none'}; adjustment {r['g']}", r["h"]])
    for form, parts in (("Schedule C", fd["sc"]), ("Schedule SE", fd["se"].values()), ("Form 8889", fd["hsa"].values()),
                        ("Form 2441", [fd["care"]["lines"]] if fd["care"] else []), ("FTB 3506", [cd["care"]] if cd and cd["care"] else [])):
        for n, part in enumerate(parts, 1):
            title = f"{form} #{n}" if len(parts) > 1 else form
            for line, value in part.items():
                if isinstance(value, int) and not isinstance(value, bool) and value:
                    w.writerow([title, line, "", value])
            for what, amount in part.get("other", ()):
                w.writerow([title, "Part V", what, amount])
    for s in (fd["s8863"] or {}).get("students", ()):
        for line in ("27", "28", "29", "30", "31"):
            if s.get(line):
                w.writerow([f"Form 8863, {s['first']}", line, "", s[line]])
    for n, row in (fd["s8962"] or {}).get("rows", {}).items():
        for column, value in row.items():
            w.writerow(["Form 8962", n, f"column {column}", value])
    for form, (key, labels) in LABELS.items():
        if key == "sa" and not (fd["itemized"] or (cd and cd["itemized"])):
            continue
        data = (cd or {}).get(key) if key == "f540" else fd.get(key)
        for line, value in (data or {}).items():
            if isinstance(value, bool) or not isinstance(value, int) or (labels is not None and line not in labels):
                continue
            w.writerow([form, line.replace("_count", " (number of children)"), (labels or {}).get(line, ""), value])
    for st in result["states"].values():
        for form, rows in st["sheets"].items():
            for line, (label, value) in rows.items():
                w.writerow([form, line, label, value])
    return buf.getvalue()


def trade(r, year):
    """It sorts trades by date, so rows without dates get stand-ins with the right holding period."""
    def d(text):
        m, dd, y = text.split("/")
        return f"{int(m)}-{int(dd)}-{y}"
    sold = d(r["c"]) if r["c"] else f"12-31-{year}"
    bought = d(r["b"]) if "/" in r["b"] else f"1-2-{year}" if r["box"] in "ABCGHI" else "1-1-2000"
    name = re.sub("[{};]", " ", r["a"])
    return f"-{r['e']}\t{bought}\t{{ {name} }}\n\t{r['d']}\t{sold}\n\t{r['f'] or '~'}\t{r['g'] if r['f'] else '~'}"


def opentaxsolver_1040(ret, fd):
    """Input for OpenTaxSolver 2025's US_1040 program. It needs every label, in its own order.

    Names and Social Security numbers are left out on purpose.
    """
    path = SKILL / "data" / str(ret["tax_year"]) / "opentaxsolver_labels.json"
    F, p, s = fd["f1040"], fd["people"], fd["s1a"] or {}
    sp, sd = p.get("spouse"), fd["sd"]
    cutoff = fd["data"]["born_before_for_65"]

    def yn(x):
        return "Y" if x else "N"

    def rows(items, key):
        """One amount per line, with the payer as a comment, which is what its Schedule B needs."""
        return "\n\t".join(f"{x.get(key) or 0}\t{{ {re.sub('[{};]', ' ', x.get('payer') or x.get('employer'))} }}" for x in items) + ("\n\t" if items else "")
    values = {
        "Status": {"single": "Single", "mfj": "Married/Joint", "hoh": "Head_of_House", "qss": "Widow(er)"}[fd["status"]],
        "You_65+Over?": yn(p["taxpayer"]["birth_date"] < cutoff), "You_Blind?": yn(p["taxpayer"]["blind"]),
        "Spouse_65+Over?": yn(sp and sp["birth_date"] < cutoff), "Spouse_Blind?": yn(sp and sp["blind"]),
        "Dependents": len(fd["deps"]), "CkHomeInUS": yn(ret["main_home_in_us_over_half_year"]), "VirtCurr?": yn(ret["digital_assets"]),
        "L1a": rows(fd["w2s"], "box1"), "L2b": rows(fd["interest"], "amount"),
        "L3a": rows(fd["dividends"], "qualified"), "L3b": rows(fd["dividends"], "ordinary"),
        "L19": F["19"], "L25a": F["25a"], "L25b": F["25b"], "L25c": F["25c"], "L26": F["26"], "L27": F["27a"], "L28": F["28"], "D13": sd["13"] if sd else F["7a"],
        "S1A_4a": s.get("4c"), "S1A_14a": s.get("14a"), "S1A_22a": s.get("22a_vin"), "S1A_22aiii": s.get("22a"),
        "S1A_22b": s.get("22b_vin"), "S1A_22biii": s.get("22b"),
    }
    if sd:
        values.update({"D1ad": sd.get("1a_d"), "D1ae": sd.get("1a_e"), "D8ad": sd.get("8a_d"), "D8ae": sd.get("8a_e"), "D6": sd["6"], "D14": sd["14"]})
        for boxes in ("AD", "BE", "CF", "GJ", "HK", "IL"):
            values[f"CapGains-{boxes[0]}/{boxes[1]}"] = "\n\t".join(trade(r, ret["tax_year"]) for r in fd["sales"] if r["box"] in boxes)
    values.update({f"L{k}": F.get(k) for k in ("2a", "4b", "5b", "6a")})
    values.update({f"L{a}": F.get(a, F[b]) for a, b in (("4a", "4b"), ("5a", "5b"))})
    a = fd["sa"]
    values.update({"A1": a["1"], "A5a": a["5a"], "CheckBoxA5a": yn(a["5a_sales"]), "A5b": a["5b"], "A5c": a["5c"], "A8a": a["8a"],
                   "A8c": a["8c"], "A11": a["11"], "A12": a["12"]})
    if fd["s1"]:
        values.update({f"S1_{k}": fd["s1"].get(k) for k in ("1", "3", "7", "8f", "8v", "11", "13", "15", "20")})
        values["S1_21"] = ret["adjustments"].get("student_loan_interest")       # it works out the limit itself
    values["L13a"] = F.get("13a")
    values.update({"L1e": F["1e"], "L29": F["29"], "S2_1a": F["17"]})
    values.update({f"S3_{k}": (fd["s3"] or {}).get(k) for k in ("2", "3", "4", "9", "11")})
    if fd["s2"]:
        values.update({f"S2_{k}": fd["s2"].get(k) for k in ("4", "8", "17c")})
        values.update({"S2_11": fd["s2"]["11"], "S2_12": fd["s2"]["12"]})
    out = ["Title:  US Federal 1040 Tax Form - 2025", ""]
    for label, end, default in json.loads(path.read_text(encoding="utf-8")):
        text = str(values.get(label) or default)
        if not text and not end:
            text = "{ blank }"          # its parser needs a comment to recognize an empty answer
        out.append(f"{label}\t{text}\t{end}".rstrip())
    return "\n".join(out) + "\n"


# Tax Exchange Format, version 042. Codes are from the "By Form" list and the layout from the specification,
# both at taxdataexchange.org/docs/txf/v042/index.html.
TXF_W2 = {"taxpayer": ("466", "460", "461", "462", "480", "464"), "spouse": ("513", "506", "507", "508", "510", "511")}
TXF_SALE = {"A": "321", "B": "711", "C": "712", "D": "323", "E": "713", "F": "714"}
TXF_ITEMIZED = (("medical_expenses", "484"), ("other_state_income_tax", "275"), ("real_estate_tax", "276"), ("personal_property_tax", "535"),
                ("mortgage_interest", "283"), ("points_not_on_1098", "284"), ("charity_cash", "280"), ("charity_noncash", "485"))


def turbotax_txf(ret, result, today):
    """(file text, [what the file can't carry]). Income is positive, and payments and deductions are negative."""
    fd, by_hand = result["federal"], ["names, addresses, birth dates, filing status and dependents",
                                      "the rest of each W-2: employer ID and address, and boxes 3, 5, 7, 12 and 14 to 20"]
    out = ["V042", "A1040.md", f"D{today:%m/%d/%Y}", "^"]

    def clean(text):
        return re.sub(r"[^ -~]|\^", " ", str(text)).strip()

    def record(code, copy, line, *fields, kind="S"):
        out.extend([f"T{kind}", f"N{code}", f"C{copy}", f"L{line}", *fields, "^"])

    def amount(x):
        return f"${x:.2f}"

    for i, w in enumerate(fd["w2s"], 1):
        payer, *codes = TXF_W2[w["owner"]]
        record(payer, i, 1, "P" + clean(w["employer"]))
        state = sum((money(s.get("tax")) for s in w.get("state") or []), D(0))
        values = (money(w["box1"]), -money(w["box2"]), -money(w["box4"]), -money(w["box6"]), -state)
        for code, x in zip(codes, values):
            if x:
                record(code, i, 1, amount(x))

    lines = {}

    def payer_line(code, x, name):
        if x:
            lines[code] = lines.get(code, 0) + 1
            record(code, 1, lines[code], amount(x), "P" + clean(name))
    for x in fd["interest"]:
        treasury = money(x.get("us_treasury"))
        payer_line("287", money(x.get("amount")) - treasury, x["payer"])
        payer_line("288", treasury, x["payer"])
        payer_line("616", -money(x.get("federal_withheld")), x["payer"])
    for x in fd["dividends"]:
        payer_line("286", money(x.get("ordinary")), x["payer"])
        payer_line("683", money(x.get("qualified")), x["payer"])
        payer_line("488", money(x.get("capital_gain_distributions")), x["payer"])
        payer_line("615", -money(x.get("federal_withheld")), x["payer"])
    if any(money(x.get(k)) for x in fd["dividends"] for k in ("section_199a", "foreign_tax_paid")):
        by_hand.append("1099-DIV section 199A dividends and foreign tax paid")
    if any(money(v) for x in fd["withholders"] for k, v in x.items() if k.endswith("_withheld") and k != "federal_withheld"):
        by_hand.append("state tax withheld on 1099s")

    left_out = 0
    if any(r["box"] > "F" for r in fd["sales"]):
        by_hand.append("crypto sales, because the format has no codes for them")
    for r in fd["sales"]:
        if r["box"] > "F":
            continue
        if "M" in r["f"] or "B" in r["f"]:
            left_out += 1
            continue
        record(TXF_SALE[r["box"]], 1, 1, "P" + clean(r["a"]), "D" + (r["b"] if "/" in r["b"] else ""), "D" + r["c"],
               amount(r["e"]), amount(r["d"]), amount(r["g"]) if r["g"] else "$", kind="D")
    if any("/" not in r["b"] and "M" not in r["f"] for r in fd["sales"]):
        by_hand.append("purchase dates for shares marked VARIOUS or INHERITED")
    if left_out:
        by_hand.append(f"{left_out} Form 8949 row(s) with a corrected cost or a statement total")
    sd = fd["sd"] or {}
    if any(k in sd for k in ("1a_d", "8a_d")):
        by_hand.append("sales entered as broker totals (import them from the broker instead)")
    if sd.get("6") or sd.get("14"):
        by_hand.append("stock losses carried over from last year")

    x = ret["itemized_deductions"]
    for key, code in TXF_ITEMIZED:
        if money(x.get(key)):
            record(code, 1, 1, amount(-money(x[key])))
    if money(x.get("sales_tax")):
        by_hand.append("sales tax")
    if fd["sc"]:
        by_hand.append("each business (Schedule C), including inventory, vehicle and home office")
    if fd["s1"] and fd["s1"]["8v"]:
        by_hand.append("crypto rewards (Schedule 1, line 8v)")
    for key, what in (("retirement_income", "each 1099-R"), ("ssa_1099", "Social Security (SSA-1099)"), ("unemployment", "unemployment (1099-G)"), ("state_refund", "the state tax refund"),
                      ("tax_exempt_interest", "tax-exempt interest"), ("hsa", "health savings accounts (Form 8889)"), ("adjustments", "student loan interest, teacher expenses and IRA contributions"), ("education", "college costs (Form 8863)"),
                      ("care", "child care (Form 2441)"), ("marketplace", "Marketplace insurance (Form 1095-A)")):
        if ret[key]:
            by_hand.append(what)
    if fd["s8880"]:
        by_hand.append("the saver's credit questions (Form 8880)")
    if fd["s1a"]:
        by_hand.append("tips, overtime, car loan and age 65+ deductions (Schedule 1-A)")
    paid = ret.get("estimated_payments") or {}
    if money(paid.get("federal")):
        record("268", 1, 1, amount(-money(paid["federal"])))
    if any(money(x) for k, x in paid.items() if k != "federal"):
        by_hand.append("state estimated payments")
    if result["california"]:
        by_hand.append("California answers: health coverage, renter's credit and use tax")
    by_hand += [f"{st['name']} answers" for st in result["states"].values()]
    return "\r\n".join(out) + "\r\n", by_hand
