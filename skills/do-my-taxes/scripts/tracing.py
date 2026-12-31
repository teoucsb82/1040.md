"""Where every number came from: the documents behind it, how it was worked out, and the rule.

data/YEAR/trace/ has one list for each return, {form: {line: entry}}. CONTRIBUTING.md says how to write one.
"""
import json
import re

from common import SKILL, InputError

NOT_YET = {"federal", "AZ", "CA", "CO", "CT", "GA", "IL", "IN", "MA", "MD", "MI", "MN", "NC", "NJ", "NY", "OH", "OR", "PA", "UT", "VA", "WI"}      # no list written yet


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


def document(ret, place):
    """The file a number came from, "none" when they only said it, or None when nobody wrote it down."""
    found = {k: v for k, v in named(ret).items() if inside(place, k)}
    return found[max(found, key=len)] if found else None


def check_documents(ret):
    for place, name in named(ret).items():
        if not isinstance(name, str) or not name.strip():
            raise InputError(f'The document for {place} should be a file name, or "none" if they only said it.')
    places = inputs(ret)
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


def form_and_copy(row):
    """Form 8863 has a page for each student, written as "Form 8863, Ana"."""
    form, _, student = row.form.partition(", ") if row.section == "federal" else (row.form, "", "")
    return form, student or row.copy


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
    """{(section, form): {copy: {line: amount}}}. Several payers on one line add up."""
    out = {}
    for r in rows:
        form, copy = form_and_copy(r)
        lines = out.setdefault((r.section, form), {}).setdefault(copy, {})
        lines[key(r)] = lines.get(key(r), 0) + r.value
    return out


def where(known, section, form):
    """The (section, form) that a name in a formula means: the state's own form first, then the federal one."""
    if form.startswith("federal "):
        return "federal", form[8:]
    return (section, form) if (section, form) in known else ("federal", form)


def redo(tab, row, item):
    """The amount a formula gives, from the other printed lines. None for a sentence."""
    if "how" not in item:
        return None
    mine, copy = form_and_copy(row)

    def value(tree):
        kind, *parts = tree
        if kind == "zero":
            return 0
        if kind == "line":
            form, line = parts
            copies = tab.get(where(tab, row.section, form) if form else (row.section, mine), {})
            if not form and line in copies.get(copy, {}):
                return copies[copy][line]
            if not form and copy:
                return copies.get(0, {}).get(line, 0)
            return sum(x.get(line, 0) for x in copies.values())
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


def back_to(lists, section, form, line, seen=()):
    """Every place in the return file behind a line, through all the lines it's made of."""
    spot = (section, form, line)
    if spot in seen:
        raise ValueError("a circle: " + " > ".join(" ".join(s) for s in (*seen, spot)))
    item = (lists.get(section) or {}).get(form, {}).get(line)
    if item is None:
        raise ValueError(f"{section} {form} line {line} isn't written up" + (f". {seen[-1][1]} line {seen[-1][2]} uses it" if seen else ""))
    known = {(s, f) for s, lst in lists.items() for f in lst or ()}
    out = set(item.get("from", ()))
    for other, name in used(item):
        out |= back_to(lists, *(where(known, section, other) if other else (section, form)), name, (*seen, spot))
    return out
