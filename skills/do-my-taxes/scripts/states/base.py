"""What every state return shares. A state's own file inherits from State and changes only what's different there."""
from decimal import Decimal as D

import pdfkit
from common import SKILL, InputError, Unsupported, dollars, load, money
from names import given, ssn, surname

FEDERAL_COPY = "a copy of your federal return"
SCHEDULE_A_COPY = "a copy of federal Schedule A"


class State:
    """Set these, then write compute(), forms() and filing(). Override anything else that works differently there.

    compute() returns a dict that forms() and filing() get back as st. It needs these keys:
      refund, owed    dollars
      cover           [(label, amount)] for the cover sheet
      sheets          {form name: {line: (label, amount)}} for the line-by-line file
    """
    CODE = ""               # "IL"
    NAME = ""               # "Illinois"
    KEY = ""                # "illinois": its section in the return file, its data file, and the start of keys like illinois_withheld
    AGENCY = ""             # "Illinois Department of Revenue"
    SAME_TAX = ()           # states whose wages are taxed only at home, by agreement
    MAPS = {}               # {form in the data file: {our name for a box: the PDF's name for it, with /state for a checkbox}}
    OPTIONAL = ()           # answers in its section that can be left out
    WANTS_EMPLOYER_IDS = True   # does a form there ask for each employer's tax number?
    FULL_NAMES = False      # the PDFs' box names have periods, so MAPS needs each box's whole name
    PRINTS = True           # False when the state locks its blank forms: the packet then lists what to type on each line (see "Numbers only" in CONTRIBUTING.md)
    WRITE = staticmethod(pdfkit.amount)     # 1,234 and (500). Use str for a state that wants 1234 and -500
    PART_YEAR = "Part-year residents and nonresidents file a different form there, which this skill doesn't prepare yet."

    # ------------------------------------------------ what each state writes

    def compute(self, ret, fd, q, data, notes):
        """The math. ret is the return file, fd the federal result, q the state's answers, data its data file."""
        raise NotImplementedError

    def forms(self, ret, fd, st, private, folder):
        """[(form name, pages)] in mailing order. (FEDERAL_COPY, None) adds the federal return, and (SCHEDULE_A_COPY, None) only its Schedule A.
        With PRINTS = False, only what's mailed besides the state's own forms."""
        if self.PRINTS:
            raise NotImplementedError
        return []

    def filing(self, ret, fd, st, private):
        """What the mailing page says: sign, ssn_where, address, and optionally print, bank_where, write, attach, stack, pay, online, warning.
        A step in write or attach is text, or (the part in bold, the rest). ssn_where can be that too, for a state that doesn't take handwritten numbers.
        With PRINTS = False also fill_in: what to put in the boxes that don't hold an amount, one step each."""
        raise NotImplementedError

    # ------------------------------------------------ the same for every state

    def prepare(self, ret, fd, residency, notes):
        year = ret["tax_year"]
        if not (SKILL / "data" / str(year) / f"{self.KEY}.json").exists():
            raise Unsupported(f"{self.NAME}'s {year} forms and amounts aren't in this skill yet.")
        if residency != "full_year":
            raise Unsupported(self.PART_YEAR)
        q = ret.get(self.KEY)
        if not isinstance(q, dict):
            raise InputError(f"They want {'an' if self.NAME[0] in 'AEIOU' else 'a'} {self.NAME} return, but the {self.KEY} section is missing. See references/states/{self.CODE.lower()}.md.")
        data = load(year, self.KEY)
        st = self.compute(ret, fd, q, data, notes)
        return dict(st, data=data, name=self.NAME)

    def amount(self, q, key, why):
        """A dollar amount that has to be answered, even if it's 0. key can be a path that's already been followed, like property_tax.paid."""
        x = q.get(key.rsplit(".", 1)[-1])
        if x is None:
            raise InputError(f"{self.KEY}.{key} is missing. {why} Enter 0 if none.")
        return dollars(money(x, f"{self.KEY}.{key}"))

    def w2s(self, fd):
        """[(W-2, wages here, tax here)]. Stops when another state taxed the pay."""
        out = []
        for i, w in enumerate(fd["w2s"], 1):
            rows = w.get("state") or []
            for r in rows:
                if r.get("state") not in (self.CODE, *self.SAME_TAX):
                    raise Unsupported(f"W-2 #{i} shows {r.get('state') or 'a blank state'}, so the return may need {self.NAME}'s credit for tax paid to another state. This skill doesn't do that yet.")
            mine = [r for r in rows if r.get("state") == self.CODE]
            out.append((w, sum((money(r.get("wages")) for r in mine), D(0)), sum((money(r.get("tax")) for r in mine), D(0))))
        return out

    def payers(self, ret, people):
        """Every 1099 that shows tax withheld for this state: (kind, whose, payer, income, withheld)."""
        out = []
        for kind, section, box in (("INT", "interest", "amount"), ("DIV", "dividends", "ordinary"), ("R", "retirement_income", "box1"), ("G", "unemployment", "amount"), ("SSA", "ssa_1099", "box5")):
            for i, x in enumerate(ret.get(section) or [], 1):
                held = money(x.get(f"{self.KEY}_withheld"), f"{section} #{i} {self.KEY}_withheld")
                if not held:
                    continue
                if kind == "SSA":
                    raise InputError(f"{self.NAME} tax isn't withheld from Social Security. Check {self.KEY}_withheld on the SSA-1099.")
                who = x.get("owner") or ("taxpayer" if len(people) == 1 else None)
                if who not in people:
                    raise InputError(f"{section} #{i}: owner is missing. {self.NAME} wants to know whose withholding it is: taxpayer or spouse.")
                out.append((kind, who, x.get("payer") or "", dollars(money(x.get(box))), held))
        return out

    def estimated(self, ret):
        return dollars(money((ret.get("estimated_payments") or {}).get(self.KEY), f"estimated_payments.{self.KEY}"))

    def use_tax(self, q, income, table):
        """Tax on untaxed purchases: their own number, or the state's table for people without records."""
        x = q.get("use_tax")
        if x is None:
            raise InputError(f"{self.KEY}.use_tax is missing. It's tax on things bought without sales tax. Enter the amount, 0 if none, or \"table\" to use the state's estimate.")
        if x != "table":
            return dollars(money(x, f"{self.KEY}.use_tax"))
        for top, tax in table["rows"]:
            if income <= top:
                return tax
        tax = dollars(D(income) * D(table["percent_above"]) / 100)
        return min(tax, table["most"]) if "most" in table else tax

    def government_interest(self, fd, q):
        """Interest from US government debt, held directly or through a fund. States can't tax it."""
        total = dollars(sum((money(x.get("us_treasury")) for x in fd["interest"]), D(0)))
        if fd["dividends"]:
            part = self.amount(q, "us_government_dividends", "It's the part of fund dividends that came from US government bonds. The fund's yearly tax notice says how much.")
            if part > fd["f1040"]["3b"]:
                raise InputError(f"{self.KEY}.us_government_dividends is more than all the dividends.")
            total += part
        return total

    def person_values(self, ret, fd, private):
        """Names, numbers and address, under the names every state's field map uses."""
        you, sp, a = fd["people"]["taxpayer"], fd["people"].get("spouse"), ret["address"]
        v = {"first": given(you), "last": surname(you), "ssn": ssn(private.get("taxpayer_ssn")), "dob": you["_born"].strftime("%m/%d/%Y"),
             "street": a["street"], "apt": a.get("apt"), "city": a["city"], "state": a["state"], "zip": a["zip"], "county": ret[self.KEY].get("county") or a.get("county"), "email": you.get("email"), fd["status"]: True}
        if sp:
            v.update({"sp_first": given(sp), "sp_last": surname(sp), "sp_ssn": ssn(private.get("spouse_ssn")), "sp_dob": sp["_born"].strftime("%m/%d/%Y")})
        phone = "".join(c for c in str(you.get("phone") or "") if c.isdigit())
        if len(phone) == 10:
            v.update({"phone_area": phone[:3], "phone": f"{phone[3:6]}-{phone[6:]}"})
        return v

    def bank_values(self, private):
        return {"deposit": True, "routing": private["routing"], "account": private["account"], private["account_type"]: True} if private.get("routing") else {}

    def employer_id(self, fd, private, w):
        """The employer's tax number, if the taxpayer put it in the private file."""
        ids = private.get("employer_ids") or []
        at = next(i for i, x in enumerate(fd["w2s"]) if x is w)
        return f"{ids[at][:2]}-{ids[at][2:]}" if at < len(ids) and ids[at] else ""

    def fill(self, folder, st, form, values):
        """Fill one of the forms listed in the state's data file."""
        return pdfkit.fill(folder / st["data"]["forms"][form]["url"].rsplit("/", 1)[-1], self.MAPS[form], values, self.FULL_NAMES, self.WRITE)
