"""Small pieces shared by the tax modules: errors, data files, and reading answers."""
import json
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent


class InputError(Exception):
    """The return file is incomplete or inconsistent."""


class Unsupported(Exception):
    """The return needs a form or rule this skill does not handle."""


def load(year, name):
    path = SKILL / "data" / str(year) / f"{name}.json"
    if not path.exists():
        have = sorted(p.name for p in (SKILL / "data").iterdir() if p.is_dir())
        raise Unsupported(f"Tax year {year} is not supported yet. Available: {', '.join(have)}.")
    return json.loads(path.read_text(encoding="utf-8"), parse_float=D)


def money(x, what="amount"):
    if x in (None, ""):
        return D(0)
    if isinstance(x, bool):
        raise InputError(f"{what} should be a number, not {x}.")
    try:
        v = D(str(x).replace(",", "").replace("$", ""))
    except Exception:
        raise InputError(f"{what} is not a number: {x!r}") from None
    if not v.is_finite() or v < 0:
        raise InputError(f"{what} must be zero or more: {x!r}")
    return v


def dollars(x):
    return int(D(x).quantize(D(1), ROUND_HALF_UP))


def day(text, what):
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        raise InputError(f"{what} must be a date like 1990-05-31.") from None


def by_status(table, status):
    return table.get(status, table.get("other"))


def flag(obj, key, where):
    v = obj.get(key)
    if not isinstance(v, bool):
        raise InputError(f"{where}.{key} must be true or false. Ask the taxpayer; don't guess.")
    return v
