"""Where every number came from: the documents behind it, how it was worked out, and the rule.

data/YEAR/trace/ has one list for each return, {form: {line: entry}}. CONTRIBUTING.md says how to write one.
"""
import copy
import functools
import json
import re

from common import SKILL, InputError, Unsupported


# ------------------------------------------------ the answers, and their documents

def inputs(ret):
    """{place: answer} for the whole return file. Lists count from 1, like w2s[1].box1."""
    out = {}

    def walk(x, place):
        if isinstance(x, dict):
            for k, v in x.items():
                if not str(k).startswith("_") and k != "document" and not (k == "documents" and not place):
                    walk(v, f"{place}.{k}" if place else str(k))
        elif isinstance(x, list):
            for i, v in enumerate(x, 1):
                walk(v, f"{place}[{i}]")
        else:
            out[place] = x
    walk(ret, "")
    return out


@functools.lru_cache(maxsize=None)
def pattern(place):
    """w2s[2].box1 is w2s[].box1."""
    return re.sub(r"\[\d+\]", "[]", place)


def named(ret):
    """{place: document}, from both ways to write one."""
    out = {}

    def walk(x, place):
        if isinstance(x, dict):
            if "document" in x and place:
                out[place] = x["document"]
            for k, v in x.items():
                if not (k == "documents" and not place):
                    walk(v, f"{place}.{k}" if place else str(k))
        elif isinstance(x, list):
            for i, v in enumerate(x, 1):
                walk(v, f"{place}[{i}]")
    walk(ret, "")
    more = ret.get("documents")
    if more is not None and not isinstance(more, dict):
        raise InputError('documents should look like {"utah.use_tax": "receipts.pdf"}.')
    return {**out, **(more or {})}


def inside(place, whole):
    return place == whole or place.startswith((whole + ".", whole + "["))


def fits(place, pat):
    """Does a pattern in a list cover this place? {state} is any state's name, but not federal."""
    if "{state}" in pat:
        return "federal" not in place and re.fullmatch(re.escape(pat).replace(r"\{state\}", "[a-z_]+"), place) is not None
    return inside(place, pat)


def document(ret, place, papers=None):
    """The file a number came from, "none" when they only said it, or None when nobody wrote it down. papers is named(ret), to look up many."""
    papers = named(ret) if papers is None else papers
    while place and place not in papers:                # the closest name wins
        place = place[:max(place.rfind("."), place.rfind("["), 0)]
    return papers.get(place) if place else None


def check_documents(ret):
    for place, name in named(ret).items():
        if not isinstance(name, str) or not name.strip():
            raise InputError(f'The document for {place} should be a file name, or "none" if they only said it.')
    places = {*inputs(ret), *(k for k, v in ret.items() if v in ({}, []))}
    for place in ret.get("documents") or {}:
        if not any(inside(p, place) for p in places):
            raise InputError(f"documents has {place}, which isn't a place in this file. Write it like w2s[1] or utah.use_tax.")


# ------------------------------------------------ the lists

def load_list(year, section):
    from states import STATES
    path = SKILL / "data" / str(year) / "trace" / f"{'federal' if section == 'federal' else STATES[section].KEY}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def key(row):
    """What a printed line is called in the lists. Form 8962 has columns, and Form 8949 has a box letter for each sale."""
    if row.form == "Form 8962" and row.label.startswith("column "):
        return f"{row.line} {row.label}"
    return "box" if row.form == "Form 8949" else str(row.line)


PAGES = ("Form 8863", "Schedule C", "Schedule CS", "I-319", "I-360", "I-361")       # these have a page for each person or business, written as "Form 8863, Ana"


def form_and_copy(row):
    form, _, name = row.form.partition(", ")
    return (form, name) if name and form in PAGES else (row.form, row.copy)


def entry(lst, row):
    return (lst or {}).get(form_and_copy(row)[0], {}).get(key(row))


# ------------------------------------------------ formulas

TOKEN = re.compile(r"\s*(?:\[([^\[\]:]*):([^\[\]]+)\]|([0-9A-Za-z_.]+)|([-+(),]))")


def parse(how):
    """A formula as nested tuples. A line is ("line", form, name), where form "" is the same form."""
    tokens, at = [], 0
    text = how.rstrip()
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m:
            raise ValueError(f"not a formula: {how}")
        form, other, word, sign = m.groups()
        tokens.append(("line", form.strip(), other.strip()) if other else ("word", word) if word else ("sign", sign))
        at = m.end()

    def take(want=None):
        if not tokens or (want and tokens[0] != ("sign", want)):
            raise ValueError(f"not a formula: {how}")
        return tokens.pop(0)

    def one():
        t = take()
        if t[0] == "line":
            return t
        if t == ("sign", "("):
            x = total()
            take(")")
            return x
        if t[0] == "sign":
            raise ValueError(f"not a formula: {how}")
        if t[1] in ("max", "min"):
            take("(")
            parts = [total()]
            while tokens and tokens[0] == ("sign", ","):
                take()
                parts.append(total())
            take(")")
            if len(parts) < 2:
                raise ValueError(f"not a formula: {how}")
            return (t[1], *parts)
        return ("zero",) if t[1] == "0" else ("line", "", t[1])

    def total():
        x = one()
        while tokens and tokens[0] in (("sign", "+"), ("sign", "-")):
            x = (take()[1], x, one())
        return x
    tree = total()
    if tokens:
        raise ValueError(f"not a formula: {how}")
    return tree


def table(rows):
    """{(section, form): {copy: {line: amount}}}. Several payers on one line add up. A line that's text, such as a rate, stays as it is."""
    out = {}
    for r in rows:
        form, copy = form_and_copy(r)
        lines = out.setdefault((r.section, form), {}).setdefault(copy, {})
        lines[key(r)] = lines.get(key(r), 0) + r.value if is_number(r.value) else r.value
    return out


def where(known, section, form):
    """known is {section: forms}. The (section, form) that a name in a formula means: the state's own form first, then the federal one."""
    if form.startswith("federal "):
        return "federal", form[8:]
    return (section, form) if form in (known.get(section) or ()) else ("federal", form)


def redo(tab, row, item, forms=None):
    """The amount a formula gives, from the other printed lines. None for a sentence."""
    if "how" not in item:
        return None
    mine, copy = form_and_copy(row)
    if forms is None:
        forms = {}
        for s, f in tab:
            forms.setdefault(s, set()).add(f)

    def value(tree):
        kind, *parts = tree
        if kind == "zero":
            return 0
        if kind == "line":
            form, line = parts
            copies = tab.get(where(forms, row.section, form) if form else (row.section, mine), {})
            if not form and line in copies.get(copy, {}):
                return copies[copy][line]
            if not form and copy:
                return copies.get(0, {}).get(line, 0)
            found = [x[line] for x in copies.values() if line in x]
            return sum(found) if all(map(is_number, found)) else found[-1]
        a = [value(p) for p in parts]
        return a[0] + a[1] if kind == "+" else a[0] - a[1] if kind == "-" else (max if kind == "max" else min)(a)
    return value(parse(item["how"]))


def lines_in(tree):
    if tree[0] == "line":
        return [tree[1:]]
    return [x for part in tree[1:] for x in lines_in(part)]


def used(item):
    """[(form, line)] that an entry works from. Form "" is the same form."""
    if "how" in item:
        return lines_in(parse(item["how"]))
    return [x for name in item.get("lines", ()) for x in lines_in(parse(name))]


def back_to(lists, section, form, line, seen=(), done=None, only=None):
    """Every place in the return file behind a line, through all the lines it's made of. done remembers lines already followed, so pass the same dict to follow many.
    only is the lines on this return, {(section, form, line)}: the others are blank, and lead nowhere."""
    spot, done = (section, form, line), {} if done is None else done
    if spot in done:
        return done[spot]
    if spot in seen:
        raise ValueError("a circle: " + " > ".join(" ".join(s) for s in (*seen, spot)))
    item = (lists.get(section) or {}).get(form, {}).get(line)
    if item is None:
        raise ValueError(f"{section} {form} line {line} isn't written up" + (f". {seen[-1][1]} line {seen[-1][2]} uses it" if seen else ""))
    out = set(item.get("from", ()))
    for other, name in used(item):
        there = where(lists, section, other) if other else (section, form)
        if only is None or (*there, name) in only:
            out |= back_to(lists, *there, name, (*seen, spot), done, only)
    done[spot] = out
    return out


# ------------------------------------------------ in words

KINDS = {"w2s": ("W-2", "employer"), "interest": ("1099-INT", "payer"), "dividends": ("1099-DIV", "payer"), "sales": ("Sale", "description"), "retirement_income": ("1099-R", "payer"),
         "ssa_1099": ("SSA-1099", "owner"), "unemployment": ("1099-G", "payer"), "tax_exempt_interest": ("Tax-exempt interest", "payer"), "businesses": ("Business", "what"),
         "hsa": ("Health savings account", "owner"), "education": ("Student", "student"), "digital_income": ("Crypto income", "what"), "dependents": ("Dependent", "first")}
NOT_DOLLARS = re.compile(r"(?:miles(?:\[\])?|\bmonths|_months(?:\[\])?|months\.[^.]+\[\]|months_lived_with_you|months_before_october_1991|square_feet|acres|grade|days|_years|tax_year|model_year|child_care_stars\.[^.]+|child_care_staff\.[^.]+|unborn_dependents|others_sharing|expenses(?:\[\d*\])?\.type"
                         r"|(?:^|[._])children(?:_last_year)?|(?:^|[._])people|students|_certificates|military_w2s(?:\[\])?|claimed_by_others_at_home|boxes_last_year|exemptions(?:\[\])?|_percent|itemized_split)$")
PERCENTS = ("_percent", "itemized_split")
RECORDS = re.compile(r"(?:miles(?:\[\])?|square_feet|acres|days)$")        # not dollars, and still something to have a record of
MOST = 8                # inputs shown under a line that's made of other lines
A_CELL = 12               # answers in one table cell, because a cell can't run onto the next page


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def words(text):
    text = re.sub(r"\[(\d+)\]", r" #\1", text)
    return re.sub(r"\bbox(\d+)", r"box \1", text).replace("_", " ").replace(".", ", ")


def describe(ret, place):
    """w2s[1].box1 is "W-2 #1 Example Hospital, box 1". The number is there when there are several."""
    m = re.match(r"(\w+)\[(\d+)\]\.?(.*)", place)
    if not m or m[1] not in KINDS:
        return words(place)
    (kind, name), entries, rest = KINDS[m[1]], ret[m[1]], m[3]
    x = entries[int(m[2]) - 1]
    state = re.match(r"state\[(\d+)\]\.(.*)", rest)
    if state and m[1] == "w2s":
        rest = f"{x['state'][int(state[1]) - 1].get('state')} {state[2]}"
    return f"{kind}{f' #{m[2]}' if len(entries) > 1 else ''} {x.get(name) or ''}".rstrip() + (f", {words(rest)}" if rest else "")


def shown(place, x):
    if isinstance(x, bool):
        return "yes" if x else "no"
    if not is_number(x):
        return str(x)
    if place.endswith(PERCENTS):
        return f"{x}%"
    if NOT_DOLLARS.search(pattern(place)):
        return str(x) if place.endswith(("tax_year", "model_year")) else f"{x:,}"
    return f"${x:,.2f}".replace(".00", "")


def paper(ret, place, papers=None):
    name = document(ret, place, papers)
    if name is None or name.strip().lower() == "none":
        return "NOT RECORDED" if name is None else "NO DOCUMENT"
    return re.sub(r"\d{3}_\d{2}_\d{4}|(?<!\d)(?!(?:19|20)\d{6}(?!\d))\d{7,}", lambda m: "#" * (len(m[0]) - 4) + m[0][-4:], name)        # an account number. 20250131 is a date


def is_amount(place, x):
    """Dollars, or something else that needs a record, like miles. Not a date, a name or a count."""
    return is_number(x) and (not NOT_DOLLARS.search(pattern(place)) or RECORDS.search(pattern(place)) is not None)


def answers(places, patterns):
    """The answers in the file that these patterns mean, without the empty ones."""
    return [p for p, x in places.items() if x not in (None, "", 0) or x is False if any(fits(pattern(p), pat) for pat in patterns)]


def line_name(line):
    """What the form calls it. Schedule D's 1a_d is line 1a, column (d). So is Form 8962's "11 column b"."""
    line = re.sub(r"^s2([ab])-(\d+)$", lambda m: f"{m[2]}, column ({m[1].upper()})", str(line))       # Wisconsin's Schedule 2
    line = re.sub(r"^s\d-", "", line)
    line = {"23a_income": "23a", "c2a": "2a of Schedule C-1", "7_repaid": "7, repaid"}.get(line, line)
    m = re.fullmatch(r"(\w+?)(?:_| column )([a-h])", str(line))
    return f"{m[1]}, column ({m[2]})" if m else str(line)


def put(ret, changes):
    """A copy of the return with some answers changed. changes is {place: answer}."""
    ret = copy.deepcopy(ret)
    for place, value in changes.items():
        at, steps = ret, [int(n) - 1 if n else word for word, n in re.findall(r"([^.\[\]]+)(?![^\[]*\])|\[(\d+)\]", place)]
        for s in steps[:-1]:
            at = at[s]
        at[steps[-1]] = value
    return ret


class Movers:
    """Which answers really change a line. A W-2 can be behind "wages" and still not behind the other spouse's wages, so this changes one answer at a time and works the return out again."""
    MOST = 1500                                         # returns to work out, so a long list of sales doesn't take minutes

    def __init__(self, ret):
        self.ret, self.known, self.left, self.gave_up = ret, {}, self.MOST, False
        self.places, self.before = inputs(ret), self.lines({})

    def lines(self, changes):
        """{(section, form): {copy: {line: [values]}}}, or None when the return stops."""
        import engine
        import export
        self.left -= 1
        try:
            rows = export.rows(engine.compute(put(self.ret, changes)))
        except (InputError, Unsupported, KeyError, IndexError, TypeError):
            return None
        out = {}
        for r in rows:
            form, copy_of = form_and_copy(r)
            out.setdefault((r.section, form), {}).setdefault(copy_of, {}).setdefault(key(r), []).append(r.value)
        return out

    def variants(self, place, held):
        """The return worked out with other amounts in one place. held are places set to 1, to get them out of the way."""
        if (place, held) not in self.known:
            x, small = self.places[place], NOT_DOLLARS.search(pattern(place))
            news = [n for n in ((x + 1, x - 1) if small else (x + 100, x + 5000, 1)) if n != x and n >= 0]
            if self.left < len(news) + 1:
                self.gave_up = True
                return None, []
            base = self.lines(dict.fromkeys(held, 1)) if held else self.before
            self.known[place, held] = base, [self.lines({**dict.fromkeys(held, 1), place: n}) for n in news]
        return self.known[place, held]

    def moves(self, spot, place, held=frozenset()):
        """True, False, or None when there's no telling. spot is (section, form, copy, line, which one of that name)."""
        section, form, copy_of, line, n = spot
        base, others = self.variants(place, held)
        old = ((base or {}).get((section, form)) or {})
        answer = None
        for x in others:
            new = (x or {}).get((section, form)) or {}
            if set(new) != set(old) or copy_of not in old:
                continue                                # another number of pages, so they can't be matched
            a, b = old[copy_of].get(line, []), new[copy_of].get(line, [])
            if len(a) != len(b) and max(len(a), len(b)) > 1:
                continue
            if len(a) != len(b) or a and a[n] != b[n]:
                return True
            answer = False
        return answer

    def only(self, spot, some):
        """These answers, without the ones from another person, payer or item. An answer goes only if one like it moves the line and it doesn't."""
        places, groups, entries, gone = self.places, {}, {}, set()
        numbers = [p for p in some if is_number(places[p])]
        for p in numbers:
            groups.setdefault(pattern(p), []).append(p)
            entries.setdefault(pattern(entry_of(p)), {}).setdefault(entry_of(p), []).append(p)
        for group in groups.values():                   # box 3 of one W-2 or another
            if len(group) > 1:
                moved = {p: self.moves(spot, p) for p in group}
                held = frozenset(p for p in group if moved[p])
                gone |= {p for p in group if held and moved[p] is False and not self.moves(spot, p, held)}          # held: over a limit, a W-2 only counts once the other one is gone
        for alike in entries.values():                  # one sale or another. The cost doesn't move the proceeds, but it's from the same sale
            if len(alike) > 1:
                moved = {e: [self.moves(spot, p) for p in mine] for e, mine in alike.items()}
                held = frozenset(p for e, mine in alike.items() for p, m in zip(mine, moved[e]) if m)
                gone |= {p for e, mine in alike.items() if held and not any(moved[e]) and False in moved[e] and not any(self.moves(spot, p, held) for p in mine) for p in mine}
        empty = {entry_of(p) for p in gone} - {entry_of(p) for p in numbers if p not in gone}
        return [p for p in some if p not in gone and (is_number(places[p]) or entry_of(p) not in empty)]


def entry_of(place):
    """w2s[2].state[1].tax is in w2s[2].state[1]."""
    return place[:place.rfind("]") + 1]


def in_words(tree):
    kind, *parts = tree
    if kind == "zero":
        return "0"
    if kind == "line":
        return f"{parts[0]} line {line_name(parts[1])}".strip()
    plain = ("line", "zero") if kind in ("max", "min") else ("line", "zero", "+", "-")
    say = [in_words(p) if p[0] in (plain if i == 0 else ("line", "zero")) else f"({in_words(p)})" for i, p in enumerate(parts)]
    if kind in ("max", "min"):
        most = {"max": ("larger", "largest"), "min": ("smaller", "smallest")}[kind][len(say) > 2]
        return f"the {most} of {', '.join(say[:-1])} and {say[-1]}"
    return f"{say[0]} {kind} {say[1]}"


def source_name(key):
    """form_tc_40 is "Form TC 40"."""
    first, *rest = key.split("_")
    return " ".join([first.capitalize(), *(w.upper() if len(w) < 3 or any(c.isdigit() for c in w) else w for w in rest)])


def money(n):
    return f"{'-' if n < 0 else ''}${abs(n):,}"


def worth(row, item):
    """What a line shows: dollars, a count, or text such as a rate."""
    return row.value if not is_number(row.value) else f"{row.value:,}" if item.get("count") else money(row.value)


def build(ret, result):
    """The PDF, as bytes. A line that can't be explained says so, and never stops the return."""
    import io
    from xml.sax.saxutils import escape

    from pypdf import PdfWriter
    from reportlab.platypus import CondPageBreak, KeepTogether, ListFlowable, ListItem, Spacer, Table, TableStyle

    import export
    from pdfkit import FINE, H1, H2, LINE, ROW, SMALL, make_pdf, para
    from states import STATES

    year, rows, places = ret["tax_year"], export.rows(result), inputs(ret)
    papers = named(ret)
    lists = {s: load_list(year, s) for s in ("federal", *result["states"])}
    sources = {"federal": result["federal"]["data"]["sources"], **{code: st["data"]["sources"] for code, st in result["states"].items()}}
    tab, behind, done = table(rows), set(), {}
    printed = {(s, f, line) for (s, f), copies in tab.items() for lines in copies.values() for line in lines}

    def with_paper(place):
        x = places[place]
        text = describe(ret, place)
        if text.endswith(f", {place.rsplit('.')[-1]}") and text.rsplit(", ", 1)[0].endswith(f" {x}"):
            text = text.rsplit(", ", 1)[0]                  # "Dependent #1 Ana", not "Dependent #1 Ana, first: Ana"
        else:
            text += f": {shown(place, x)}"
        if is_amount(place, x) or document(ret, place, papers) is not None:
            text += f" ({paper(ret, place, papers)})"
        return text

    movers, seen, which = Movers(ret), {}, {}
    for r in rows:                                      # two payers can both be on a line 1
        spot = (r.section, *form_and_copy(r), key(r))
        which[id(r)] = (*spot, seen.setdefault(spot, 0))
        seen[spot] += 1

    def explain(row):
        """[(heading, HTML)] for one line."""
        item = entry(lists[row.section], row)
        if not item:
            return [("", "Not written up yet. Please report it, with the form and line.")]
        out, form = [], form_and_copy(row)[0]
        if "how" in item:
            how, value = in_words(parse(item["how"])), redo(tab, row, item, lists)
            if value != row.value:
                how += f". These lines give {worth(row._replace(value=value), item)}, not {worth(row, item)}. Check this one, and please report it."
        else:
            how = item["say"]
        out.append(("How", escape(how)))
        direct = answers(places, item.get("from", ()))
        try:
            found = back_to(lists, row.section, form, key(row), done=done, only=printed)
        except ValueError:
            found = set(item.get("from", ()))
        movers.gave_up = False
        mine = set(movers.only(which[id(row)], list(dict.fromkeys(direct + answers(places, found)))))
        direct = [p for p in direct if p in mine]
        rest = [p for p in answers(places, found) if p in mine and p not in direct and is_amount(p, places[p])]        # facts are shown only on the lines that use them directly
        behind.update(direct, rest)
        room = max(0, MOST - len(direct))
        listed = [escape(with_paper(p)) for p in direct + rest[:room]]
        if rest[room:]:
            listed.append(f"and {len(rest) - room} more, shown on the lines it uses")
        if movers.gave_up:
            listed.append("There are too many entries to check one by one, so some of these may belong to other lines.")
        if listed or not used(item):
            out += [("" if i else "From", "<br/>".join(listed[i:i + A_CELL]) or "Nothing entered") for i in range(0, max(1, len(listed)), A_CELL)]
        rule = item["rule"]
        url = sources[row.section].get(rule["source"], "")
        at = f"PDF page {rule['page']}" if rule.get("page") else f"section {rule['section']}" if rule.get("section") else ""
        link = url + (f"#page={rule['page']}" if rule.get("page") else "")
        out.append(("Rule", f'<link href="{escape(link)}" color="#1f5fa8">{escape(source_name(rule["source"]))}{", " * bool(at)}{escape(str(at))}</link>: "{escape(rule["quote"])}"'))
        return out

    def block(row):
        item = entry(lists[row.section], row) or {}
        label = row.label or item.get("label", "")
        cells = [[para(f"<b>Line {escape(line_name(row.line))}{': ' * bool(label)}{escape(label)}</b>", ROW), para(f'<para align="right"><b>{escape(worth(row, item))}</b></para>', ROW)]]
        cells += [[para(f"{f'<b>{head}:</b> ' if head else ''}{text}", FINE), ""] for head, text in explain(row)]
        t = Table(cells, colWidths=[404, 100])
        t.setStyle(TableStyle([("SPAN", (0, i), (1, i)) for i in range(1, len(cells))] + [("LINEABOVE", (0, 0), (-1, 0), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 1), ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2)]))
        return t

    body = []
    for section in ("federal", *result["states"]):
        mine = [r for r in rows if r.section == section]
        name = "Federal" if section == "federal" else STATES[section].NAME
        body += [CondPageBreak(160), Spacer(1, 8), para(escape(name), H1)]
        last = None
        zeros = {}
        for r in mine:
            title = f"{r.form} #{r.copy}" if r.copy else r.form
            if not r.value:
                zeros.setdefault(title, []).append(str(r.line))
                continue
            body += [KeepTogether(([para(escape(title), H2)] if title != last else []) + [block(r)]), Spacer(1, 5)]
            last = title
        if zeros:
            body += [para("Lines that came to $0", H2)] + [para(f"{escape(title)}: {escape(', '.join(dict.fromkeys(some)))}", FINE) for title, some in zeros.items()]
    for code, why in result["state_stops"].items():
        body.append(KeepTogether([para(escape(code), H1), para(f"No return was made. {escape(why)}", FINE)]))

    need = [p for p in places if p in behind and is_amount(p, places[p])]
    top = [para("Where every number came from", H1), para(f"Tax year {year}. Keep this with your records. Don't mail it.", SMALL), Spacer(1, 6),
           para("Each line shows how it was worked out, the answers behind it with the document each one came from, and the official rule. Amounts here still need checking against your documents.", FINE),
           para("Numbers without a document", H2)]
    if need and not any(document(ret, p, papers) for p in need):
        top.append(para("Nobody wrote down where any of these numbers came from. The return still works. To fix it, tell your assistant which file each one is in.", FINE))
    elif not any(paper(ret, p, papers) in ("NO DOCUMENT", "NOT RECORDED") for p in need):
        top.append(para("Every number behind these lines has a document.", FINE))
    else:
        for mark, what in (("NO DOCUMENT", "NO DOCUMENT: you said it, and there's no paper behind it. Find one if you can."), ("NOT RECORDED", "NOT RECORDED: nobody wrote down which file it's in.")):
            some = [p for p in need if paper(ret, p, papers) == mark]
            if some:
                top += [para(what, FINE), ListFlowable([ListItem(para(escape(f"{describe(ret, p)}: {shown(p, places[p])}"), FINE)) for p in some], bulletType="bullet", leftIndent=14), Spacer(1, 4)]
    out = PdfWriter()
    for page in make_pdf(top + [Spacer(1, 10)] + body, "Keep this with your records. Don't mail it."):
        out.add_page(page)
    out.add_metadata({"/Title": f"{year}: where every number came from"})
    buf = io.BytesIO()
    out.write(buf)
    return buf.getvalue()
