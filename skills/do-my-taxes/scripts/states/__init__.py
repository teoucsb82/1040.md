"""The index of states. base.py has what they share, and each state's file has only what's different.

To add one: write xx.py with a class that inherits from base.State, add data/YEAR/<state>.json and references/states/xx.md, and list it here.
California is older and still lives in engine.py and packet.py.
"""
from states.base import FEDERAL_COPY  # noqa: F401
from states.il import Illinois
from states.ny import NewYork

STATES = {s.CODE: s() for s in (Illinois, NewYork)}
