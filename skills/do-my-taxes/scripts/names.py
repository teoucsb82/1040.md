"""How people's names and numbers are written on forms."""


def full_name(p):
    return " ".join(x for x in (p["first"], p.get("middle_initial"), p["last"], p.get("suffix")) if x)


def given(p):
    return " ".join(x for x in (p["first"], p.get("middle_initial")) if x)


def surname(p):
    return " ".join(x for x in (p["last"], p.get("suffix")) if x)


def ssn(text):
    return f"{text[:3]}-{text[3:5]}-{text[5:]}" if text else ""


def couple(people):
    return " & ".join(full_name(p) for p in people.values())


def child_ssn(c, ret, fd, private):
    """Children on Schedule EIC are either dependents or listed under eitc.other_children."""
    for people, key in ((fd["deps"], "dependent_ssns"), ((ret.get("eitc") or {}).get("other_children") or [], "other_children_ssns")):
        numbers = private.get(key) or []
        for i, x in enumerate(people):
            if x is c:
                return numbers[i] if i < len(numbers) else ""
    return ""
