"""SamurAI's economy: what to build next, and how high the tax may be.

The four buildings of the growth phase stay where they are (growth.py, next to this file). This adds one mercenary post,
the only building she needs to recruit, and the tax that pays for the recruits.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import importlib.util
import os


def _beside(name):
    """A module that lies next to this file. This file is loaded by its path, not as part of a package."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


growth = _beside("growth")

POST = "BT_MERCENARYPOST"  # VillageStudio/lib/gebaeude.json, "laufzeitName" of the entry with mapper 86
POST_TYPE = 8  # source: the same entry, "laufzeit"
POST_AFTER_PEOPLE = 10  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
NO_TAX = 3  # source: measured 24.12.2026, team probe 3 - the level every castle starts with; it reads +25 hundredths a
# week. Below it the castle pays its people gold
TAX_CHANGE = (
    175,
    125,
    75,
    25,
    -50,
    -100,
    -150,
    -200,
    -300,
    -400,
    -500,
    -600,
)  # source: altbestand 4, vanilla - popularity per week at tax level 0 to 11, in hundredths
HUNDREDTHS = 100  # source: altbestand 4, the game counts popularity in hundredths
RATIONS = 2  # source: altbestand 4, the ration levels 0 to 4 - 2 is the normal one. She keeps it there: on a computer
# place the game may have set none before she came (measured 24.12.2026, team probe 3: level 0 at tick 300 on a place
# without a granary), and on a place that is hers nobody sets it back for her


def numbers(view, me, types):
    """growth.state for a view as the eye writes it: an empty table of units or buildings arrives as an empty list."""
    tables = {key: view[key] or {} for key in ("units", "buildings")}
    return growth.state(dict(view, **tables), me, types)


def counted(s, view, me, types):
    """numbers() with her peasants counted right: the ones at the camp fire, as the list of units shows them. The
    eye's own count of her peasants also holds a few who stand at her keep for the whole match and never take a
    workplace (situation.py, AT_THE_FIRE) - with them she built workplaces for people she did not have. Without the
    list (the picture's count is None) the eye's count stays."""
    reckoned = numbers(view, me, types)
    if s["waiting_peasants"] is not None:
        reckoned["peasants"] = s["waiting_peasants"]
    return reckoned


def next_build(s, reckoned, cost, blocked=()):
    """The code name of the next building, or None. `s` is the picture of situation.read, `reckoned` the numbers of
    counted(); `cost` maps a code name to its wood, the mercenary post among them. The post comes first as soon as she
    has the people and the wood for it. While the wood is missing she goes on growing and does not save up for it."""
    ready = s["population"] >= POST_AFTER_PEOPLE and s["wood"] >= cost[POST]
    if ready and not s["buildings"].get(POST_TYPE) and POST not in blocked:
        return POST
    return growth.next_build(reckoned, cost, blocked)


def tax_level(s):
    """The highest tax level her other gains pay for: the popularity must not fall. Without such gains that is no tax -
    she never pays her people gold (the levels below NO_TAX).
    Her first rule took the highest level that kept the popularity at 60. Measured 24.12.2026 (team probe 4): it set
    level 11 at the first tick, the popularity fell from 100 to 60 within 1400 ticks, and it stayed there for the rest
    of the match - for a handful of gold, about 16 a month with ten people."""
    spare = s["weekly_change_without_tax"]
    held = [
        level
        for level, change in enumerate(TAX_CHANGE)
        if level >= NO_TAX and spare + change / HUNDREDTHS >= 0
    ]
    return max(held, default=NO_TAX)
