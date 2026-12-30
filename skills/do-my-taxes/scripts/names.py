"""How people's names and numbers are written on forms."""


def full_name(p):
    return " ".join(x for x in (p["first"], p.get("middle_initial"), p["last"], p.get("suffix")) if x)


def given(p):
    return " ".join(x for x in (p["first"], p.get("middle_initial")) if x)


def surname(p):
    return " ".join(x for x in (p["last"], p.get("suffix")) if x)


def ssn(text):
    return f"{text[:3]}-{text[3:5]}-{text[5:]}" if text else ""


def split_ssn(number, name="ssn"):
    """For a form with a box for each part of a Social Security number."""
    return {f"{name}_a": number[:3], f"{name}_b": number[3:5], f"{name}_c": number[5:]} if number else {}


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


def anyone_ssn(who, private):
    """Digits for "taxpayer", "spouse" or "dependent 1"."""
    if who in ("taxpayer", "spouse"):
        return private.get(f"{who}_ssn") or ""
    numbers, n = private.get("dependent_ssns") or [], int(who.split()[1])
    return numbers[n - 1] if n <= len(numbers) else ""


def provider_id(p, i, private):
    numbers = private.get("care_provider_ids") or []
    return "Tax-Exempt" if p.get("tax_exempt") else numbers[i] if i < len(numbers) else ""
