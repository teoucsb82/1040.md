#!/usr/bin/env python3
"""Read last year's return from an IRS "Form 1040 Tax Return Transcript" PDF, free at irs.gov/account.

  python3 import_transcript.py transcript.pdf                          show a summary, write nothing
  python3 import_transcript.py transcript.pdf --out WORKING_FOLDER     also write prior-year.json

These are last year's facts, for the taxpayer to confirm. They're never this year's answers, and nothing here
touches return.json. The name, address, tracking number and masked SSN on the transcript are never shown or saved.
"""
import argparse
import json
import os
import re
import sys
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from redact import CantRead, open_pdf, page_texts  # noqa: E402

MAIN = ("Income", "Adjustments to Income", "Tax and Credits", "Other Taxes", "Payments", "Refund or Amount Owed")
OTHER_HEADINGS = ("Third Party Designee", "Medical/Dental", "Taxes Paid", "Interest Paid", "Charitable Contributions",
                  "Casualty and Theft Loss", "Jobs and Miscellaneous", "Other Miscellaneous", "Total Itemized Deductions")
ATTACHED = re.compile(r"(Schedule [A-Z0-9]+|Form \d{4}(?:-[A-Z]+)?) (?:--|-|\u2013|\u2014) ")
AMOUNT = re.compile(r"(-?)\$(-?)([\d,]+\.\d{2})")

# our key: (where on the transcript, exact label). Plain labels only, never the "per computer" twin.
TOTALS = {
    "wages": ("main", "Total wages"),
    "taxable_interest": ("main", "Taxable interest income (Schedule B)"),
    "tax_exempt_interest": ("main", "Tax-exempt interest"),
    "ordinary_dividends": ("main", "Ordinary dividend income (Schedule B)"),
    "qualified_dividends": ("main", "Qualified dividends"),
    "state_refunds": ("main", "Refunds of state/local taxes"),
    "business_income": ("main", "Business income or loss (Schedule C)"),
    "capital_gain_or_loss": ("main", "Capital gain or loss (Schedule D)"),
    "ira_distributions": ("main", "Total IRA distributions"),
    "pensions_and_annuities": ("main", "Total pensions and annuities"),
    "rental_partnership_estate": ("main", "Rent/royalty/partnership/estate (Schedule E)"),
    "unemployment": ("main", "Unemployment compensation"),
    "social_security_benefits": ("main", "Total Social Security benefits"),
    "other_income": ("main", "Other income"),
    "total_income": ("main", "Total income"),
    "hsa_deduction": ("main", "Health Savings Account deduction"),
    "student_loan_interest": ("main", "Student loan interest deduction"),
    "qualified_tips": ("main", "Deduction for Qualified Tips"),
    "qualified_overtime": ("main", "Deduction for Qualified Overtime"),
    "car_loan_interest": ("main", "Car Loan Interest Deduction"),
    "senior_deduction": ("main", "Deduction for Seniors"),
    "total_adjustments": ("main", "Total adjustments"),
    "agi": ("main", "Adjusted gross income"),
    "standard_deduction": ("main", "Standard deduction per computer"),      # the only version of this line
    "taxable_income": ("main", "Taxable income"),
    "tentative_tax": ("main", "Tentative tax"),
    "dependent_care_credit": ("main", "Child & dependent care credit"),
    "education_credit": ("main", "Education credit"),
    "child_credit": ("main", "Child and other dependent credit"),
    "total_credits": ("main", "Total credits"),
    "self_employment_tax": ("main", "Self employment tax"),
    "additional_medicare_tax": ("main", "Form 8959 additional Medicare tax"),
    "net_investment_income_tax": ("main", "Form 8960 net investment income tax"),
    "total_tax": ("main", "Total tax liability taxpayer figures"),
    "federal_withheld": ("main", "Federal income tax withheld"),
    "estimated_payments": ("main", "Estimated tax payments"),
    "earned_income_credit": ("main", "Earned income credit"),
    "additional_child_tax_credit": ("main", "Schedule 8812 additional child tax credit"),
    "total_payments": ("main", "Total payments"),
    "refund_amount": ("main", "Refund amount"),
    "applied_to_next_year": ("main", "Estimated tax credit applied to next year"),
    "state_income_or_sales_tax": ("Schedule A", "State and local income or sales taxes"),
    "real_estate_tax": ("Schedule A", "Real estate taxes"),
    "personal_property_tax": ("Schedule A", "Personal property taxes"),
    "taxes_deducted": ("Schedule A", "Schedule A tax deductions"),
    "mortgage_interest": ("Schedule A", "Mortgage interest (financial)"),
    "deductible_points": ("Schedule A", "Deductible points"),
    "itemized_deductions": ("Schedule A", "Total itemized deductions"),
    "net_short_term": ("Schedule D", "Net short-term gain/loss"),
    "net_long_term": ("Schedule D", "Net long-term gain/loss"),
}
REQUIRED = ("wages", "total_income", "agi", "taxable_income", "total_tax", "federal_withheld", "total_payments")
NEW_IN_2025 = ("qualified_tips", "qualified_overtime", "car_loan_interest", "senior_deduction")

OTHER_TRANSCRIPTS = (
    (r"record of account", "a Record of Account"),
    (r"wage (?:and|&) income", "a Wage & Income Transcript"),
    (r"account transcript", "an Account Transcript"),
    (r"verification of non-?\s?filing", "a Verification of Non-filing Letter"),
)
GET_THIS = ('Get the one called "Tax Return Transcript" (Form 1040) from your online account at irs.gov/account. It\'s free.')


def show(x):
    x = D(str(x))
    text = f"${abs(x):,.2f}"
    return "-" + text if x < 0 else text


def norm(label):
    return re.sub(r"\s+", " ", label).strip().lower()


def check_type(pages):
    top = [line.strip() for line in pages[0].splitlines() if line.strip()][:15]
    for pattern, name in OTHER_TRANSCRIPTS:
        if any(re.search(pattern, line, re.I) for line in top):
            raise CantRead(f"This is {name}, which doesn't have the lines this skill needs. {GET_THIS}")
    if not any(re.fullmatch(r"Form 1040(?:-?SR)? Tax Return Transcript", line, re.I) for line in top):
        raise CantRead(f"This isn't a Form 1040 Tax Return Transcript. {GET_THIS}")


def check_pages(pages):
    marks = [re.search(r"Page\s+(\d+)\s*/\s*(\d+)", t) for t in pages]
    found = [(int(m.group(1)), int(m.group(2))) for m in marks if m]
    if found and found != [(i, len(pages)) for i in range(1, len(pages) + 1)]:
        raise CantRead(f"Pages are missing or out of order: the transcript says it has {found[0][1]}, and this file has "
                       f"{len(pages)}. Download it again, with one transcript per file.")


def header(text):
    """(tax year, filing status)"""
    periods = set(re.findall(r"Tax Period Ending:\s*(\d{2}-\d{2})-(\d{4})", text))
    if len(periods) != 1:
        raise CantRead("Can't find one tax year on this transcript. Use a file with a single transcript in it.")
    (end, year), = periods
    if end != "12-31":
        raise CantRead("This transcript isn't for a calendar year, which this skill doesn't cover.")
    m = re.search(r"Filing status:\s*([^\n]*)", text, re.I)
    words = m.group(1).lower() if m else ""
    for word, code in (("separate", "mfs"), ("joint", "mfj"), ("head of household", "hoh"), ("surviving", "qss"),
                       ("widow", "qss"), ("single", "single")):
        if word in words:
            return int(year), code
    raise CantRead("Can't read the filing status on this transcript, so nothing was imported.")


def amounts(text):
    """Every dollar line as (section, label, amount). Text before the Income heading is ignored: it has the name and address."""
    rows, section, part = [], None, ""      # part is the first half of a label that wrapped
    known = {norm(h) for h in OTHER_HEADINGS}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or re.fullmatch(r"Page\s+\d+\s*/\s*\d+", line) or line == "This Product Contains Sensitive Taxpayer Data":
            continue                        # a label can wrap across a page break
        heading = ATTACHED.match(line)
        if line in MAIN:
            section, part = line, ""
        elif heading and ":" not in line:
            section, part = heading.group(1), ""
        elif section is None or norm(line) in known:
            part = ""
        elif ":" in line or AMOUNT.fullmatch(line):
            label, _, value = line.rpartition(":")
            if part.endswith(":"):
                label = label or part.rstrip(":")       # the amount alone wrapped
            elif len(part) >= 40 or (part and re.match(r"[a-z(]", label)):
                label = part + " " + label
            m = AMOUNT.fullmatch(value.strip())
            part = line if not value.strip() else ""
            if m:
                amount = D(m.group(3).replace(",", ""))
                rows.append((section, label.strip(), -amount if m.group(1) or m.group(2) else amount))
            elif "$" in value:
                raise CantRead("An amount on this transcript can't be read, so nothing was imported. Download it again.")
        else:
            part = line
    return rows


def plain(x):
    return int(x) if x == x.to_integral_value() else float(x)


def irs_changes(rows):
    """Lines where the IRS computer got a different figure from the one on the return."""
    out = []
    for i, (section, label, theirs) in enumerate(rows):
        base = re.sub(r"\s*per computer$", "", label, flags=re.I)
        if base == label:
            continue
        twins = [(abs(i - j), a) for j, (s, other, a) in enumerate(rows) if s == section and norm(other) == norm(base)]
        if twins and min(twins)[1] != theirs:
            out.append({"line": base, "on_the_return": plain(min(twins)[1]), "per_irs_computer": plain(theirs)})
    return out


def parse(pages):
    check_type(pages)
    check_pages(pages)
    text = "\n".join(pages)
    year, status = header(text)
    rows = amounts(text)
    totals, missing, repeated = {}, [], []
    attached = {s for s, _, _ in rows}
    for key, (where, label) in TOTALS.items():
        hits = [a for s, l, a in rows if (s in MAIN if where == "main" else s == where) and norm(l) == norm(label)]
        if hits:
            totals[key] = plain(hits[0])
            if len(set(hits)) > 1:
                repeated.append(label)
        elif (where == "main" or where in attached) and not (key in NEW_IN_2025 and year < 2025):
            missing.append(label)
    lost = [TOTALS[k][1] for k in REQUIRED if k not in totals]
    if lost:
        raise CantRead("This transcript is missing lines that every one should have, so nothing was imported: "
                       + ", ".join(lost) + ". Download it again. If that doesn't help, the IRS may have changed the layout.")
    carry, ask = hints(year, totals)
    return {
        "about": f"Facts from the {year} return, read from an IRS transcript. Confirm each one with the taxpayer. "
                 "They are not answers for any other year, and must not be copied into return.json.",
        "tax_year": year, "filing_status": status, "totals": totals, "irs_changed": irs_changes(rows),
        "not_found": missing, "repeated": repeated, "carry_over": carry, "ask": ask}


def book(page):
    return f"2025 Form 1040 instructions, page {page}"


# (keys, what it was, form to expect, source)
AGAIN = (
    (("wages",), "wages", "a W-2 from every job", book(24)),
    (("taxable_interest",), "taxable interest", "1099-INT or 1099-OID", book(25)),
    (("tax_exempt_interest",), "tax-exempt interest", "1099-INT box 8, or 1099-DIV box 12", book(25)),
    (("ordinary_dividends", "qualified_dividends"), "dividends", "1099-DIV", book(26)),
    (("business_income", "self_employment_tax"), "self-employment or business income", "1099-NEC, 1099-K, and your own records", book(89)),
    (("capital_gain_or_loss", "net_short_term", "net_long_term"), "investment sales or capital gain distributions",
     "1099-B, 1099-DA or 1099-DIV", f"{book(31)} and page 33"),
    (("ira_distributions",), "money from an IRA", "1099-R", book(26)),
    (("pensions_and_annuities",), "a pension, annuity or 401(k) payment", "1099-R", book(28)),
    (("rental_partnership_estate",), "rental, royalty, partnership, S corporation, estate or trust income",
     "Schedule K-1 or 1099-MISC, and your own rental records", "26 USC 61(a)"),
    (("unemployment",), "unemployment pay", "1099-G", book(89)),
    (("social_security_benefits",), "Social Security benefits", "SSA-1099", book(31)),
    (("state_refunds",), "a taxable state or local tax refund", "1099-G", book(88)),
    (("other_income",), "other income, such as prizes, gambling or jury pay", "W-2G, 1099-MISC, or your own records", book(91)),
    (("hsa_deduction",), "a health savings account deduction", "5498-SA, 1099-SA, and W-2 box 12 code W", book(93)),
    (("student_loan_interest",), "student loan interest", "1098-E", book(99)),
    (("qualified_tips",), "a deduction for tips", "W-2 and tip records", book(6)),
    (("qualified_overtime",), "a deduction for overtime", "W-2 and pay stubs", book(6)),
    (("car_loan_interest",), "a deduction for car loan interest", "a statement from the lender, and the VIN", book(6)),
    (("dependent_care_credit",), "a child or dependent care credit", "the care provider's details and receipts", book(115)),
    (("education_credit",), "an education credit", "1098-T", book(115)),
    (("mortgage_interest", "deductible_points"), "a mortgage interest deduction", "Form 1098", "26 USC 163(h)"),
    (("estimated_payments",), "estimated tax payments", "your payment records", book(39)),
)


def hints(year, t):
    """(carry_over, ask): what last year's return means for the next one, each with its source."""
    nxt, carry, ask = year + 1, [], []

    def hint(topic, text, source):
        carry.append({"topic": topic, "hint": text, "source": source})

    def question(topic, text, source, expect=None):
        ask.append({"topic": topic, "question": text, **({"expect": expect} if expect else {}), "source": source})

    if t.get("itemized_deductions", 0) > 0 and t.get("state_income_or_sales_tax", 0) > 0:
        source = f"26 USC 111; {book(88)}, and the State and Local Income Tax Refund Worksheet on page 90"
        hint("state refund", f"The {year} return itemized and deducted {show(t['state_income_or_sales_tax'])} of state and local income or "
             f"sales tax. If it was income tax, a state refund received in {nxt} may be taxable. If it was sales tax, it isn't.", source)
        question("state refund", f"Did you get a state or local income tax refund in {nxt}?", source, "1099-G")
        question("state refund", f"On the {year} Schedule A, did you deduct state income tax or sales tax? The transcript doesn't say. "
                 "Your own copy does.", "26 USC 164(b)(5)")

    # The allowed loss is read from the return itself, so there's no dollar limit here.
    gain, deducted = t.get("net_short_term", 0) + t.get("net_long_term", 0), min(0, t.get("capital_gain_or_loss", 0))
    source = "26 USC 1211(b) and 1212(b)"
    if gain < 0 and (gain < deducted or t["taxable_income"] <= 0):
        hint("capital loss", f"Schedule D shows a net short-term figure of {show(t.get('net_short_term', 0))} and a net long-term figure of "
             f"{show(t.get('net_long_term', 0))}. The {year} return deducted {show(-deducted)} of the loss, so some may carry over to {nxt}. "
             "The amount comes from the Capital Loss Carryover Worksheet in the Schedule D instructions. Don't estimate it.", source)
        question("capital loss", f"Do you have the {year} Capital Loss Carryover Worksheet, or a carryover figure from your tax software?", source)
    elif deducted and "net_short_term" not in t and "net_long_term" not in t:
        question("capital loss", f"The {year} return deducted a capital loss of {show(-deducted)}, but the transcript has no Schedule D detail. "
                 "Is there a loss left to carry over?", source)

    if t.get("applied_to_next_year"):
        amount, source = show(abs(t["applied_to_next_year"])), f"{book(39)}, line 26"
        hint("refund applied", f"{amount} of the {year} overpayment was applied to {nxt} estimated tax. It counts as a {nxt} payment.", source)
        question("refund applied", f"Did the IRS keep {amount} of the {year} refund as a {nxt} payment, with no later change?", source)

    hint("underpayment penalty", f"Total tax for {year} was {show(t['total_tax'])} and AGI was {show(t['agi'])}. Keep both. The penalty rules for "
         f"{nxt} compare payments with the {year} tax, after a few adjustments, and the percentage is higher when AGI is high.",
         f"26 USC 6654(d)(1); {book(65)}")
    hint("e-file identity check", f"AGI of {show(t['agi'])} from the {year} return, as first filed, is what the IRS asks for to verify an e-filed {nxt} "
         "return. Don't use a figure from an amended return.", book(66))

    for keys, what, expect, source in AGAIN:
        if any(t.get(k) for k in keys):
            question("again?", f"The {year} return had {what}. Do you have this again for {nxt}?", source, expect)

    question("anything new?", f"Is there any income in {nxt} that you didn't have in {year}?", "26 USC 61(a)")
    for topic, text in (
            ("birth dates", "What is each person's birth date?"),
            ("employers", f"Who did each person work for in {nxt}? The transcript only has the total."),
            ("dependents", "What are the dependents' names, relationships and birth dates, and where did each one live?"),
            ("state return", f"Do you have a copy of the {year} state return? It's a separate document from the state."),
            ("trades", f"If anything was sold, do you have the broker's statement? The {year} transcript has totals, not each sale."),
            ("changes", f"What changed in {nxt}: marriage, divorce, a birth, a death, a move or a new job?")):
        question(topic, text, "Not on the transcript")
    return carry, ask


def result_line(t):
    left, short = t.get("refund_amount", 0), t["total_tax"] - t["total_payments"]
    if left < 0:
        return f"Refund: {show(-left)}"
    if left > 0 and short > 0:
        return f"Amount owed: {show(left)}"
    if left:
        return f"Refund amount: {show(left)}. Check this against your copy, because the sign doesn't fit the tax and payments."
    if short > 0:
        return f"Refund: none. Total tax was {show(short)} more than payments."
    return "Refund: none shown"


def summary(p):
    t, year = p["totals"], p["tax_year"]
    print(f"LAST YEAR'S FACTS, tax year {year}. Confirm each with the taxpayer. These aren't answers for {year + 1}.\n")
    print(f"Filing status: {p['filing_status']}")
    for key, value in t.items():
        if value and key != "refund_amount":
            print(f"{TOTALS[key][1]}: {show(value)}")
    print(result_line(t))
    for c in p["irs_changed"]:
        print(f"The IRS changed this: {c['line']} was {show(c['on_the_return'])} on the return, and {show(c['per_irs_computer'])} per the IRS computer.")
    if p["repeated"]:
        print("Listed more than once with different amounts, so check against your copy: " + ", ".join(p["repeated"]))
    if p["not_found"]:
        print("Not found on this transcript, so ask: " + ", ".join(p["not_found"]))
    print("\nWhat may carry over:")
    for h in p["carry_over"]:
        print(f"- {h['hint']} [{h['source']}]")
    print("\nAsk:")
    for q in p["ask"]:
        print(f"- {q['question']}" + (f" Expect: {q['expect']}." if q.get("expect") else "") + f" [{q['source']}]")


def write(p, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "prior-year.json"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        os.chmod(path, 0o600)               # an older copy may have looser permissions
        json.dump(p, f, indent=2)
        f.write("\n")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--out")
    a = ap.parse_args()
    try:
        pages = page_texts(open_pdf(a.file))
        if not "".join(pages).strip():
            raise CantRead(f"This PDF has no text, so it's probably a scan or photo. {GET_THIS}")
        p = parse(pages)
    except CantRead as e:
        print(f"STOP. {e}", file=sys.stderr)
        return 2
    except ImportError:
        print("The pypdf package is missing. Run: python3 -m pip install pypdf 'reportlab<5'", file=sys.stderr)
        return 5
    summary(p)
    if a.out:
        print(f"\nWrote {write(p, a.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
