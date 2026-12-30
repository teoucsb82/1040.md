"""Exports for people who'd rather e-file: a line-by-line sheet, and OpenTaxSolver input files."""
import csv
import io
import json
import re

from engine import SKILL

LABELS = {
    "Form 1040": ("f1040", {"1a": "Wages from W-2 box 1", "1z": "Total of lines 1a to 1h", "2b": "Taxable interest", "3a": "Qualified dividends",
                            "3b": "Ordinary dividends", "7a": "Capital gain (check box 7b, Schedule D not required)", "9": "Total income",
                            "11a": "Adjusted gross income", "11b": "Adjusted gross income", "12e": "Standard deduction",
                            "13b": "Additional deductions from Schedule 1-A", "14": "Total deductions", "15": "Taxable income", "16": "Tax",
                            "18": "Line 16 plus line 17", "19": "Child tax credit or credit for other dependents", "21": "Total credits", "22": "Tax after credits",
                            "24": "Total tax", "25a": "Federal tax withheld, W-2s", "25b": "Federal tax withheld, 1099s", "25d": "Total withheld",
                            "26": "Estimated tax payments", "27a": "Earned income credit", "28": "Additional child tax credit", "32": "Refundable credits", "33": "Total payments",
                            "34": "Overpaid", "35a": "Refund", "37": "Amount you owe"}),
    "Schedule 1-A": ("s1a", None),
    "Schedule 8812": ("s8812", None),
    "Form 540": ("f540", {"7": "Personal exemption", "8": "Blind exemption", "9": "Senior exemption", "10": "Dependent exemptions", "11": "Exemption amount",
                          "12": "State wages", "13": "Federal AGI", "14": "Subtractions from Schedule CA", "15": "Line 13 minus line 14",
                          "17": "California AGI", "18": "Standard deduction", "19": "Taxable income", "31": "Tax", "32": "Exemption credits",
                          "33": "Tax after exemption credits", "35": "Tax", "46": "Renter's credit", "47": "Total credits", "48": "Tax after credits",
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
    for form, (key, labels) in LABELS.items():
        data = (cd or {}).get(key) if key == "f540" else fd.get(key)
        for line, value in (data or {}).items():
            if isinstance(value, bool) or not isinstance(value, int) or (labels is not None and line not in labels):
                continue
            w.writerow([form, line.replace("_count", " (number of children)"), (labels or {}).get(line, ""), value])
    return buf.getvalue()


def opentaxsolver_1040(ret, fd):
    """Input for OpenTaxSolver 2025's US_1040 program. It needs every label, in its own order.

    Names and Social Security numbers are left out on purpose.
    """
    path = SKILL / "data" / str(ret["tax_year"]) / "opentaxsolver_labels.json"
    F, p, s = fd["f1040"], fd["people"], fd["s1a"] or {}
    sp = p.get("spouse")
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
        "Dependents": len(fd["deps"]), "CkHomeInUS": yn(ret["main_home_in_us_over_half_year"]), "VirtCurr?": "N",
        "L1a": rows(fd["w2s"], "box1"), "L2b": rows(fd["interest"], "amount"),
        "L3a": rows(fd["dividends"], "qualified"), "L3b": rows(fd["dividends"], "ordinary"),
        "L19": F["19"], "L25a": F["25a"], "L25b": F["25b"], "L26": F["26"], "L27": F["27a"], "L28": F["28"], "D13": F["7a"],
        "S1A_4a": s.get("4c"), "S1A_14a": s.get("14a"), "S1A_22a": s.get("22a_vin"), "S1A_22aiii": s.get("22a"),
        "S1A_22b": s.get("22b_vin"), "S1A_22biii": s.get("22b"),
    }
    out = ["Title:  US Federal 1040 Tax Form - 2025", ""]
    for label, end, default in json.loads(path.read_text(encoding="utf-8")):
        text = str(values.get(label) or default)
        if not text and not end:
            text = "{ blank }"          # its parser needs a comment to recognize an empty answer
        out.append(f"{label}\t{text}\t{end}".rstrip())
    return "\n".join(out) + "\n"
