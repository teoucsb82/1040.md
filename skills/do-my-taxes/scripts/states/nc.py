"""North Carolina, full-year residents: Form D-400 with Schedules S and A. The state locks its forms, so the packet lists what to type on each line."""
from decimal import Decimal as D

from common import InputError, by_status, dollars, money
from states.base import FEDERAL_COPY, State, line_sheets, percent, up_to

KEY = "north_carolina"
LABELS = {
    "Form D-400": {"6": "Federal adjusted gross income", "7": "Additions, from Schedule S", "8": "Lines 6 and 7", "9": "Deductions, from Schedule S", "10a": "Number of qualifying children", "10b": "Child deduction",
                   "11": "Standard or itemized deduction", "12a": "Lines 9, 10b and 11", "12b": "Line 8 minus line 12a", "14": "North Carolina taxable income", "15": "Tax", "17": "Tax after credits", "18": "Use tax", "19": "Lines 17 and 18",
                   "20a": "Your North Carolina tax withheld", "20b": "Spouse's North Carolina tax withheld", "21a": "Estimated tax payments", "21b": "Paid with extension", "23": "Total payments", "25": "Payments after any earlier refund",
                   "26a": "Tax due", "27": "Amount due", "28": "Overpayment", "34": "Refund"},
    "Form D-400 Schedule S": {"1": "Interest from other states' bonds", "16": "Total additions", "17": "State income tax refund", "18": "US government interest", "19": "Taxable Social Security", "20": "Government pensions under the Bailey settlement",
                              "21": "Military and other uniformed services retirement", "41": "Total deductions"},
    "Form D-400 Schedule A": {"1": "Home mortgage interest", "2": "Real estate tax", "3": "Lines 1 and 2", "4": "Limit (already printed on the form)", "5": "Line 3 or line 4, whichever is less", "6": "Charity",
                              "7a": "Medical and dental costs", "7b": "Federal adjusted gross income", "7c": "7.5% of line 7b", "7d": "Medical costs above line 7c", "10": "Total itemized deductions"},
}
ALWAYS = ("6", "14", "15")       # typed even when they're zero
STATUS = {"single": "1, Single", "mfj": "2, Married Filing Jointly", "hoh": "4, Head of Household", "qss": "5, Qualifying Widow(er)"}


def itemized(sa, agi, data):
    """Schedule A. sa is the federal one, filled in even when the federal return takes the standard deduction."""
    r = data["itemized"]
    A = {"1": sa["8a"] + sa["8c"], "2": min(sa["5b"], r["real_estate_limit"]), "4": r["home_limit"], "6": sa["14"]}
    A["3"] = A["1"] + A["2"]
    A["5"] = min(A["3"], A["4"])
    if sa["1"]:
        A["7a"], A["7b"], A["7c"] = sa["1"], agi, percent(max(0, agi), r["medical_floor_percent"])
        A["7d"] = max(0, A["7a"] - A["7c"])
    A["10"] = A["5"] + A["6"] + A.get("7d", 0)
    return A


class NorthCarolina(State):
    CODE, NAME, KEY, AGENCY = "NC", "North Carolina", KEY, "North Carolina Department of Revenue"
    PRINTS = False
    OPTIONAL = ("extension_payment",)
    WANTS_EMPLOYER_IDS = False

    def adjustments(self, ret, fd, q):
        F, S = fd["f1040"], {}
        S["1"] = dollars(sum(taxed for _, _, taxed in self.other_bonds(ret, "It's the part from North Carolina and its counties and cities, or from Puerto Rico, Guam or the Virgin Islands.")))
        S["16"] = S["1"]
        S["17"], S["18"], S["19"] = (fd["s1"] or {}).get("1", 0), self.government_interest(fd, q), F["6b"]
        if ret["retirement_income"]:
            S["20"] = self.amount(q, "bailey_retirement", "It's the taxable part of a North Carolina or federal government pension, if the retiree had five years of service by August 12, 1989.")
            S["21"] = self.amount(q, "uniformed_services_retirement", "It's retired pay after at least 20 years in the military or another uniformed service, or after a medical retirement, and survivor benefits from it. Don't count anything already in bailey_retirement.")
            railroad = self.amount(q, "railroad_pension", "It's the taxable part of railroad retirement on a green Form RRB-1099-R. North Carolina doesn't tax it. Don't count it in the other two.")
            if railroad > F["5b"]:
                raise InputError(f"{KEY}.railroad_pension is more than all the taxable pensions.")
            S["19"] += railroad
            if S["20"] + S["21"] + railroad > F["4b"] + F["5b"]:
                raise InputError(f"{KEY}: bailey_retirement, uniformed_services_retirement and railroad_pension are more than all the taxable retirement income.")
        S["41"] = sum(S.get(k, 0) for k in ("17", "18", "19", "20", "21"))
        return S

    def own_use_tax(self, q, taxable, data):
        x = q.get("use_tax")
        if not isinstance(x, dict):
            return self.use_tax(q, taxable, data["use_tax"])
        for k, why in (("purchases", "It's what they paid, delivery included, for things bought without North Carolina sales tax."), ("sales_tax_paid", "It's sales tax they paid to another state on those things.")):
            self.amount(x, f"use_tax.{k}", why)
        bought, paid = money(x["purchases"]), money(x["sales_tax_paid"])
        rate = next((r["percent"] for r in data["use_tax_rates"] if q["county"] in r["counties"]), data["use_tax_other_counties_percent"])
        return dollars(max(D(0), bought * D(str(rate)) / 100 - paid))         # the worksheet rounds only at the end

    def compute(self, ret, fd, q, data, notes):
        F, people, status, year = fd["f1040"], fd["people"], fd["status"], ret["tax_year"]
        if q.get("county") not in data["counties"]:
            raise InputError(f"{KEY}.county must be the North Carolina county where they lived on December 31, {year}, spelled like \"New Hanover\".")
        self.stop_on(q, other_adjustments="Something they have needs a line of North Carolina's Schedule S or Schedule A that this skill doesn't do yet.",
                     other_credits="They have a North Carolina tax credit (Form D-400TC), which this skill doesn't do yet.")
        S, agi = self.adjustments(ret, fd, q), F["11a"]
        A, standard, limits = itemized(fd["sa"], agi, data), by_status(data["standard_deduction"], status), data["itemized"]
        if A["10"] <= standard:
            A = None
        elif A["1"] + min(A["2"], limits["booklet_real_estate_limit"]) < A["5"]:
            notes.append(f"North Carolina's {year} booklet stops real estate tax at ${limits['booklet_real_estate_limit']:,}. A state law from July 2026 lifted that for {year} returns, so this one counts more. Mortgage interest and real estate tax together still stop at ${limits['home_limit']:,}.")

        kids = [d for d in fd["deps"] if d["_credit"] == "child"]
        if kids and not F["19"] + F["28"]:
            notes.append("North Carolina's child deduction isn't claimed. It's only for children who got the federal child tax credit, and this federal return got none.")
            kids = []
        L = {"6": agi, "7": S["16"], "8": agi + S["16"], "9": S["41"], "10b": len(kids) * up_to(data["child_deduction"][status], agi, 0), "11": A["10"] if A else standard}
        L["10a"] = len(kids)
        L["12a"] = L["9"] + L["10b"] + L["11"]
        L["12b"] = L["14"] = L["8"] - L["12a"]
        L["15"] = L["17"] = percent(max(0, L["14"]), data["rate_percent"])
        L["18"] = self.own_use_tax(q, L["14"], data)
        L["19"] = L["17"] + L["18"]
        held = self.withheld(ret, fd)
        L["20a"], L["20b"] = dollars(held["taxpayer"]), dollars(held.get("spouse", 0))
        L["21a"], L["21b"] = self.estimated(ret), self.extension(q)
        L["23"] = L["25"] = L["20a"] + L["20b"] + L["21a"] + L["21b"]
        L["26a"] = L["27"] = max(0, L["19"] - L["25"])
        L["28"] = L["34"] = max(0, L["25"] - L["19"])
        if L["17"] - L["20a"] - L["20b"] >= data["underpayment_note_from"]:
            notes.append(f"North Carolina may charge interest for paying too little during {year}. Form D-422 on ncdor.gov works it out, and it goes on Form D-400, line 26e. There's none if they owed no North Carolina tax for {year - 1}. This packet leaves it out.")

        cover = [("Federal adjusted gross income (line 6)", agi)]
        cover += [(name, x) for name, x in (("Additions (line 7)", L["7"]), ("Income North Carolina doesn't tax (line 9)", -L["9"]), ("Child deduction (line 10b)", -L["10b"]), (("Itemized" if A else "Standard") + " deduction (line 11)", -L["11"])) if x]
        cover += [("North Carolina taxable income (line 14)", L["14"]), ("Tax (line 15)", L["15"])]
        cover += [(name, x) for name, x in (("Use tax (line 18)", L["18"]), ("North Carolina tax withheld (lines 20a and 20b)", L["20a"] + L["20b"]), ("Other payments (line 21)", L["21a"] + L["21b"])) if x]
        return {"refund": L["34"], "owed": L["27"], "cover": cover, "sheets": line_sheets(LABELS, {"Form D-400": L, "Form D-400 Schedule S": S, "Form D-400 Schedule A": A or {}}, {"Form D-400": ALWAYS}), "L": L, "S": S, "A": A}

    def forms(self, ret, fd, st, private, folder):
        """They only want the federal return when it shows an address outside North Carolina."""
        return [] if ret["address"]["state"] == "NC" else [(FEDERAL_COPY, None)]

    def filing(self, ret, fd, st, private):
        L, joint, year = st["L"], "spouse" in fd["people"], ret["tax_year"]
        county = ret[KEY]["county"]
        fill_in = ["Type in CAPITAL letters, with no commas or dollar signs. Use a minus sign for a number below zero.",
                   "Type the Social Security numbers at the top of page 1, and yours on every other page. Each later page also wants the first 10 letters of the last name.",
                   f"County, page 1: {county.upper()[:5]}. That's the first five letters of {county}, where you lived on December 31, {year}.",
                   f"Filing status: line {STATUS[fd['status']]}." + (" Also enter the year the spouse died." if fd["status"] == "qss" else ""),
                   "Residency Status: fill in Yes" + (" for both spouses" if joint else "") + ", North Carolina all year.",
                   "Federal Extension: fill it in only if the IRS gave more time to file.",
                   "Veteran Information: answering is a choice.",
                   f"Line 11: fill in the circle for {'N.C. Itemized Deductions' if st['A'] else 'N.C. Standard Deduction'}."]
        if not L["18"]:
            fill_in.append("Line 18: fill in the circle that says no use tax is due.")
        attach = [("Attach every W-2 and 1099 that shows North Carolina tax withheld.", "Use the copies the employer or payer sent. They don't take ones printed by tax software.")]
        if st["S"].get("20") or st["S"].get("21"):
            attach.append(("Attach the 1099-R", "for each pension on Schedule S, lines 20 and 21, even if no tax was withheld."))
        return {
            "sign": "Form D-400, page 2", "fill_in": fill_in,
            "print": "Use plain white letter paper, one side only. In the print window, set the page scaling to none and turn off \"Auto-Rotate and Center\". Leave out the first page, which is only instructions. Don't mail a photocopy.",
            "write": [("Don't write anything by hand except the signatures and dates.", "The state's web-fill forms have to be typed. Don't mix them with its handwritten versions.")],
            "attach": attach, "stack": "Staple all the pages together at the top left.",
            "pay": f"You can pay from a bank account for free at ncdor.gov. To pay by check, first make a payment voucher (Form D-400V) at eservices.dor.nc.gov/vouchers. Make the check out to \"N.C. Department of Revenue\", write \"{year} D-400\", your name, address and "
                   f"the last four digits of {'both Social Security numbers' if joint else 'your Social Security number'} on it, and mail it with the voucher and the return.",
            "address": st["data"]["mail"]["payment" if L["27"] or not L["34"] else "refund"],
            "online": "North Carolina only sends refunds by direct deposit when a return is e-filed. Some people can e-file for free: see ncdor.gov/filing.",
        }
