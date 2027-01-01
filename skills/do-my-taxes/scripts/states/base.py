"""What every state return shares. A state's own file inherits from State and changes only what's different there."""
from decimal import Decimal as D

import pdfkit
from common import SKILL, InputError, Unsupported, dollars, flag, load, money
from names import given, ssn, surname

FEDERAL_COPY = "a copy of your federal return"
SCHEDULE_A_COPY = "a copy of federal Schedule A"


def percent(amount, rate):
    """Rounded to dollars. rate is from a data file, like 4.25."""
    return dollars(D(amount) * D(str(rate)) / 100)


def up_to(rows, x, past_end):
    """For a table of [top, value] that says "but not over": the first row x doesn't go over."""
    return next((value for top, value in rows if x <= top), past_end)


def under(rows, x, past_end):
    """For a table of [top, value] that says "but less than": the first row x is below."""
    return next((value for top, value in rows if x < top), past_end)


def part_of(x, key, name, most, why):
    """An exact amount that has to be answered and can't be more than the whole. name is what x is, like "interest #2"."""
    if x.get(key) is None:
        raise InputError(f"{name}: {key} is missing. {why} Enter 0 if none.")
    n = money(x[key], f"{name} {key}")
    if n > most:
        raise InputError(f"{name}: {key} is more than the whole amount.")
    return n


def line_sheets(labels, values, always=None):
    """The sheets compute() returns, from {form: {line: label}} and {form: {line: amount}}. Zeros are left out, apart from the lines in always: {form: lines}."""
    out = {form: {k: (label, values[form][k]) for k, label in names.items() if values.get(form, {}).get(k) or k in (always or {}).get(form, ()) and k in values.get(form, {})} for form, names in labels.items()}
    return {form: x for form, x in out.items() if x}


def file_name(form):
    """Of a form in the data file. Most links end in the file's name. When one doesn't, the data file has it as "file"."""
    return form.get("file") or form["url"].rsplit("/", 1)[-1]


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
    PRINTS = True           # False when a program can't fill the state's blank forms: the packet then lists what goes on each line (see "Numbers only" in CONTRIBUTING.md)
    WHY_NO_FORMS = "the state locks its blank forms so that programs can't fill them"      # with PRINTS = False
    SHEETS_TO_MAIL = ()     # with PRINTS = False: names in sheets that people write on their own paper and mail, not worksheets to keep
    BY_HAND = False         # True when those forms have no boxes to type in, so people print them and write on paper
    WRITE = staticmethod(pdfkit.amount)     # 1,234 and (500). Use str for a state that wants 1234 and -500
    PART_YEAR = "Part-year residents and nonresidents file a different form there, which this skill doesn't prepare yet."
    TAXES_UNEMPLOYMENT = True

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
        """What the mailing page says: sign, ssn_where, address, and optionally print, bank_where, write, attach, stack, pay, online, warning, mail_step.
        address_from is (a day, another address) for a return mailed on that day or later. late_from is (a day, a warning) shown from then on.
        A step in write or attach is text, or (the part in bold, the rest). ssn_where can be that too, for a state that doesn't take handwritten numbers.
        mail_step replaces the step about Certified Mail. With BY_HAND, forms_step replaces "Print the forms", for a state that only takes forms it printed.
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
        if self.TAXES_UNEMPLOYMENT and any(x.get("railroad") or "railroad" in str(x.get("payer") or "").lower() for x in ret["unemployment"]):
            raise Unsupported("Federal law doesn't let states tax unemployment or sickness pay from the Railroad Retirement Board (45 USC 352(e)), and this skill can't take it out yet.")
        data = load(year, self.KEY)
        st = self.compute(ret, fd, q, data, notes)
        return dict(st, data=data, name=self.NAME)

    def amount(self, q, key, why):
        """A dollar amount that has to be answered, even if it's 0. key can be a path that's already been followed, like property_tax.paid."""
        x = q.get(key.rsplit(".", 1)[-1])
        if x is None:
            raise InputError(f"{self.KEY}.{key} is missing. {why} Enter 0 if none.")
        return dollars(money(x, f"{self.KEY}.{key}"))

    def people_in(self, q, key, people, why):
        """{person: answer}, for the people it applies to. {} means nobody."""
        x = q.get(key)
        if not isinstance(x, dict):
            like = "" if "{" in why else ' like {"taxpayer": 400},'
            raise InputError(f"{self.KEY}.{key} is missing. {why} Answer by person,{like} or {{}} if none.")
        if set(x) - set(people):
            raise InputError(f"{self.KEY}.{key} is by person: {' or '.join(people)}. {why}")
        return x

    def by_person(self, q, key, people, why, limit=None):
        """{person: dollars}, up to a limit for each. Leaves out anyone with zero."""
        out = {who: dollars(money(x, f"{self.KEY}.{key}")) for who, x in self.people_in(q, key, people, why).items()}
        return {who: x if limit is None else min(x, limit) for who, x in out.items() if x}

    def stop_on(self, q, **reasons):
        """Yes or no answers that mean this skill can't do the return: stop_on(q, other_credits="They have a credit that ...")."""
        for key, why in reasons.items():
            if flag(q, key, self.KEY):
                raise Unsupported(why)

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

    def withheld(self, ret, fd):
        """{person: exact tax withheld for this state, on W-2s and 1099s}."""
        out = dict.fromkeys(fd["people"], D(0))
        for w, _, tax in self.w2s(fd):
            out[w["owner"]] += tax
        for _, who, _, _, tax in self.payers(ret, fd["people"]):
            out[who] += tax
        return out

    def withheld_elsewhere(self, fd):
        """[(employer, state)] for each state in SAME_TAX that took tax out of pay it doesn't tax. They have to file there to get it back."""
        return list(dict.fromkeys((w["employer"], r["state"]) for w in fd["w2s"] for r in w.get("state") or [] if r.get("state") in self.SAME_TAX and money(r.get("tax"))))

    def wages(self, fd, who):
        """One person's exact federal wages."""
        return sum((money(w["box1"]) for w in fd["w2s"] if w["owner"] == who), D(0))

    def taxed_retirement(self, ret, F):
        """[(1099-R, its name, dollars)] for each one the federal return taxes."""
        out = []
        for i, x in enumerate(ret["retirement_income"], 1):
            moved = dollars(money(x.get("rolled_over"))) + dollars(money(x.get("charity_direct")))
            taxed = 0 if str(x.get("code")).upper() in ("G", "Q") else dollars(money(x["box1"] if x["kind"] == "ira" else x["box2a"])) - moved
            if taxed:
                out.append((x, f"retirement_income #{i}", taxed))
        if sum(taxed for *_, taxed in out) != F["4b"] + F["5b"]:
            raise Unsupported(f"The 1099-Rs don't add up to the retirement income on the federal return, so {self.NAME}'s part can't be worked out.")
        return out

    def other_bonds(self, ret, why):
        """[(entry, its name, exact amount this state taxes)] for tax-exempt interest. why says what's exempt here. Add them up before rounding."""
        out = []
        for i, x in enumerate(ret["tax_exempt_interest"], 1):
            name, whole = f"tax_exempt_interest #{i}", money(x.get("amount"))
            out.append((x, name, whole - part_of(x, f"{self.KEY}_exempt", name, whole, f"{why} {self.NAME} taxes the rest.")))
        return out

    def extension(self, q):
        return dollars(money(q.get("extension_payment"), f"{self.KEY}.extension_payment"))

    def extended(self, q):
        """Did they get more time to file, from the IRS or the state?"""
        return "federal_extension" in q and flag(q, "federal_extension", self.KEY) or bool(self.extension(q))

    def last_years_credit(self, q, where=""):
        """where can add the line of last year's form."""
        return self.amount(q, "credit_from_last_year", f"It's the part of last year's {self.NAME} refund they left with the state for this year.{where and ' ' + where}")

    def estimated(self, ret):
        return dollars(money((ret.get("estimated_payments") or {}).get(self.KEY), f"estimated_payments.{self.KEY}"))

    def use_tax(self, q, income, table):
        """Tax on untaxed purchases: their own number, or the state's table for people without records."""
        x = q.get("use_tax")
        if x is None:
            raise InputError(f"{self.KEY}.use_tax is missing. It's tax on things bought without sales tax. Enter the amount, 0 if none, or \"table\" to use the state's estimate.")
        if x != "table":
            return dollars(money(x, f"{self.KEY}.use_tax"))
        tax = up_to(table["rows"], income, None)
        if tax is None:
            tax = min(percent(income, table["percent_above"]), table.get("most", D("Infinity")))
        return tax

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

    def blank(self, folder, st, form):
        """Where the downloaded form is."""
        return folder / file_name(st["data"]["forms"][form])

    def fill(self, folder, st, form, values):
        """Fill one of the forms listed in the state's data file."""
        return pdfkit.fill(self.blank(folder, st, form), self.MAPS[form], values, self.FULL_NAMES, self.WRITE)
