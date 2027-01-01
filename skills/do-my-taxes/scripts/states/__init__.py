"""The index of states. base.py has what they share, and each state's file has only what's different.

To add one: write xx.py with a class that inherits from base.State, add data/YEAR/<state>.json and references/states/xx.md, and list it here.
"""
from states.base import FEDERAL_COPY, SCHEDULE_A_COPY  # noqa: F401
from states.al import Alabama
from states.ar import Arkansas
from states.az import Arizona
from states.ca import California
from states.co import Colorado
from states.ct import Connecticut
from states.dc import DistrictOfColumbia
from states.de import Delaware
from states.ga import Georgia
from states.hi import Hawaii
from states.ia import Iowa
from states.id import Idaho
from states.il import Illinois
from states.in_ import Indiana
from states.ks import Kansas
from states.ky import Kentucky
from states.la import Louisiana
from states.ma import Massachusetts
from states.md import Maryland
from states.me import Maine
from states.mi import Michigan
from states.mn import Minnesota
from states.mo import Missouri
from states.ms import Mississippi
from states.mt import Montana
from states.nc import NorthCarolina
from states.nd import NorthDakota
from states.ne import Nebraska
from states.nj import NewJersey
from states.nm import NewMexico
from states.ny import NewYork
from states.oh import Ohio
from states.ok import Oklahoma
from states.or_ import Oregon
from states.pa import Pennsylvania
from states.ri import RhodeIsland
from states.sc import SouthCarolina
from states.ut import Utah
from states.va import Virginia
from states.vt import Vermont
from states.wi import Wisconsin
from states.wv import WestVirginia

STATES = {s.CODE: s() for s in (Alabama, Arizona, Arkansas, California, Colorado, Connecticut, Delaware, DistrictOfColumbia, Georgia, Hawaii, Idaho, Illinois, Indiana, Iowa, Kansas, Kentucky, Louisiana, Maine, Maryland, Massachusetts, Michigan, Minnesota, Mississippi, Missouri, Montana, Nebraska, NewJersey, NewMexico, NewYork, NorthCarolina, NorthDakota, Ohio, Oklahoma, Oregon, Pennsylvania, RhodeIsland, SouthCarolina, Utah, Vermont, Virginia, WestVirginia, Wisconsin)}
