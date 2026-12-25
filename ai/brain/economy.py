"""SamurAI's economy: what to build next, how much her people eat and how high the tax may be.

The four buildings of the growth phase stay where they are (growth.py, next to this file). This adds one mercenary post,
the only building she needs to recruit, and the gold that pays for the recruits.

The gold follows the strategy eco.growth_first of the catalog (ai/catalog/strategies.json; Daniel 06.10. and
20.12.2026 "ja genau"): while her castle grows, her people shall come as fast as they can, so her popularity must not
fall - she takes the tax her other gains pay for (ecs.growth: the game's table of arrivals gives the top speed from a
popularity of 95). Those gains she makes from food: more rations for popularity, and the popularity for tax
(eco.rations_for_tax). When her castle has stopped growing she takes low taxes also without a gain, as long as her
popularity has room above 50 (eco.tax_low_first).
What she has no use for she sells at a market (the catalog's ability eco.trade): fruit beyond what her people eat in
a month at double rations, wood beyond her dearest building.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import importlib.util
import math
import os


def _beside(name):
    """A module that lies next to this file. This file is loaded by its path, not as part of a package."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


growth = _beside("growth")
works = growth.works

POST = "BT_MERCENARYPOST"  # VillageStudio/lib/gebaeude.json, "laufzeitName" of the entry with mapper 86
POST_TYPE = 8  # source: the same entry, "laufzeit"
POST_AFTER_PEOPLE = 10  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
MARKET = (
    "BT_MARKETPLACE"  # VillageStudio/lib/gebaeude.json, "laufzeitName" of the entry with mapper 77
)
MARKET_TYPE = 26  # source: the same entry, "laufzeit"
LOT = 5  # source: altbestand 4 (ProcessBuyOrSell 0x00465E60) - a trade command buys or sells five pieces
SALE_STEPS = (
    (200, 50),
    (100, 20),
    (50, 10),
    (5, 5),
)  # source: shc-lexicon buildings/marketplace.json (the market's code) - from a stock of so many pieces on, one
# sale takes so many. Lots of five were seen in vanilla (team probe 9, 24.12.2026), the larger ones not yet
SOLD_WHOLE = (
    works.STONE,
    works.IRON,
    works.BOWS,
    works.SPEARS,
    works.ALE,
)  # wares she has no use for herself: every lot of them is for sale
WOOD_WARE, FRUIT_WARE = (
    2,
    13,
)  # source: altbestand 4 (the game's goods table) - ware numbers as the trade command
# takes them; the eye's list holds ware n at entry n - 1
NO_TAX = 3  # source: measured 24.12.2026, team probe 3 - the level every castle starts with; it reads +25 hundredths a
# week. Below it the castle pays its people gold
LOW_TAX = 4  # source: ai/catalog/tactics.json eco.tax_low_first - 'Niedrige Steuern', the cheapest gold per popularity
PEOPLE_STAY_FROM = 50  # source: ai/catalog/abilities.json ecs.growth - with a popularity of at least 50 the population grows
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
NORMAL, DOUBLE = (
    2,
    4,
)  # source: shc-lexicon popularity_rules.json food.rations - the ration levels 0 to 4: none, half,
# normal, extra, double. Below normal she never goes: on a computer place the game may have set none before she came
# (measured 24.12.2026, team probe 3: level 0 at tick 300 on a place without a granary), and she sets that back
MONTH_TICKS = (
    800  # source: the same file, food.month_ticks (calendar: a week has 200 ticks, a month 4 weeks)
)
WEEK_TICKS = 200  # source: the same file, calendar.week_ticks
FOOD_PER_PERSON = (
    3  # source: the same file, food.per_person - what each person adds to the food clock per tick
)
FOOD_CLOCK = 15000  # source: the same file, food.unit_clock - one unit of food is eaten each time the clock passes it
AI_FOOD_PERCENT = 180  # source: the same file, food.per_person_ai_percent - a computer player's people eat that much.
# Whether the game counts a place she holds as one is not measured: she reckons with it, the careful side
RATION_SHARE = (
    (0, 1),
    (1, 2),
    (1, 1),
    (3, 2),
    (2, 1),
)  # source: the same file, food.rations - numerator and denominator of what is eaten at level 0 to 4
HARVEST_MONTHS = 2.25  # source: shc-lexicon tactics_rules.json seasoning - an apple tree is ripe 500 + 300 + 200 tree updates after
# it was planted, about one update a tick (measured 24.12.2026, team probe 8): 1000 ticks, a game month and a quarter.
# Food that does not last that long and a month of harvest on top does not last until a new farm feeds her people
PAYBACK_MONTHS = 12  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: gold she turns into wood
# once the gold for her host is set aside has to be back within a game year
TOP_ARRIVALS_FROM = 95  # source: the same file, arrivals.skirmish - the peasant clock runs at its top step (40) from
# index 19, and the index is the popularity / 5


INN, CHAPEL = (
    "BT_INN",
    "BT_CHAPEL",
)  # VillageStudio/lib/gebaeude.json and shc-lexicon mapper_types.json
WELL = "BT_WELL"  # VillageStudio/lib/gebaeude.json, "laufzeitName" of the entry with mapper 330 (M_MAPPER_WELL)
INN_COVERS = 30  # source: shc-lexicon popularity_rules.json, ale.per_inn 3000: a working inn covers 30 people fully
ALE_STEPS = (
    (100, 200),
    (75, 150),
    (50, 100),
    (25, 50),
)  # source: the same file, parts "ale" - from this share of her people covered (%), so many hundredths a week
TAX_GOLD = 0.2  # source: the same file, taxes.monthly - a month's tax is (level - 1) x population x 0.2 gold
PURPOSE = {
    growth.HUT: "wood",  # wood is what she builds with
    growth.GRANARY: "food_store",  # food has nowhere to go without it
    growth.APPLE_FARM: "food",  # food for her people - and with it popularity, and with that tax
    growth.HOVEL: "room",  # more people can come
    POST: "recruiting",  # the only building she needs to recruit
    works.ARMOURY: "weapon_store",  # the weapons her workshops make lie there until she sells them
    MARKET: "selling",  # what she has no use for becomes gold
    INN: "popularity",  # ale for her people: popularity that carries the tax
    CHAPEL: "popularity",  # a priest who blesses her people: popularity that carries the tax
    WELL: "fire_watch",  # its fire watch is the only one who puts a burning building out
}  # what each building of her plan is for (Daniel 24.12.2026: no expense without a purpose)
GOODS_OF = {growth.HUT: WOOD_WARE, growth.APPLE_FARM: FRUIT_WARE}  # the ware a workplace brings


def purpose(code, selling=()):
    """What she builds this building for. A workplace whose ware she already sells at her market is built for the
    gold it brings ("income"): she has enough of the ware itself."""
    return "income" if GOODS_OF.get(code) in selling else PURPOSE[code]


def numbers(view, me, types):
    """growth.state for a view as the eye writes it: an empty table of units or buildings arrives as an empty list."""
    tables = {key: view[key] or {} for key in ("units", "buildings")}
    return growth.state(dict(view, **tables), me, types)


def counted(s, view, me, types):
    """numbers() with her peasants counted right: the ones at the camp fire, as the list of units shows them. The
    eye's own count of her peasants also holds the ones who have just come and still stand at her keep (situation.py,
    AT_THE_KEEP) and the ones on their way to a workplace - with them she asked for more recruits than could come (team
    probe 7, 24.12.2026: 'Von 3 ... sind 1 gekommen', order after order). Without the list (the picture's count is
    None) the eye's count stays."""
    reckoned = numbers(view, me, types)
    if s["waiting_peasants"] is not None:
        reckoned["peasants"] = s["waiting_peasants"]
    return reckoned


def next_build(s, reckoned, cost, blocked=(), work=None):
    """The code name of the next building, or None. `s` is the picture of situation.read, `reckoned` the numbers of
    counted(); `cost` maps a code name to its wood, the mercenary post and the market among them. The post comes
    first as soon as she has the people and the wood for it, the market after it. While the wood is missing she goes
    on growing and does not save up for either. `work` is the workplace her reckoning names for a free peasant
    (ai/brain/works.py)."""
    people, have = s["population"] >= POST_AFTER_PEOPLE, s["buildings"]
    if people and s["wood"] >= cost[POST] and not have.get(POST_TYPE) and POST not in blocked:
        return POST
    post_settled = have.get(POST_TYPE) or POST in blocked
    if people and post_settled and s["wood"] >= cost[MARKET] and not have.get(MARKET_TYPE):
        if MARKET not in blocked:
            return MARKET
    return growth.next_build(reckoned, cost, blocked, work)


def lot(stock):
    """How many pieces one sale takes from a stock of so many (SALE_STEPS); what is left of fewer than five."""
    for least, pieces in SALE_STEPS:
        if stock >= least:
            return pieces
    return stock


def surplus(s, cost, built_with=None, keep=None):
    """What she can sell a lot of right now: [(ware, her stock of it, what she keeps)]. Fruit beyond what her people
    eat in a month at double rations - so her rations can always go a step up (ration_level). Wood beyond what she
    built with in the month before (`built_with`) and beyond the dearest building of her plan: "nur so viel lagern,
    wie der nächste Bau braucht" (Daniel 15.11.2026, the PC's notes) - and her next builds are many while she grows.
    Without a month behind her (`built_with` None) she sells no wood: in team probe 9 (24.12.2026) she sold 30 of her
    start wood in the first 1600 ticks and then built nothing for 2000 ticks, with seven idle peasants.
    Of her food the kind she has most of goes first, so that her people keep eating every kind she has. Stone, iron,
    weapons and ale she has no use for herself: every lot beyond what she keeps of them (`keep`: ware -> pieces).
    Nothing without a market."""
    if not s["buildings"].get(MARKET_TYPE):
        return []
    goods = s.get("goods") or {FRUIT_WARE: s["fruit"], WOOD_WARE: s["wood"]}
    keep, found = keep or {}, []
    kept = math.ceil(eaten_a_month(s["population"], DOUBLE))
    kind = max(works.FOOD, key=lambda ware: (goods.get(ware, 0), ware))
    stock = goods.get(kind, 0)
    if stock >= LOT and s["food"] - lot(stock) >= kept:
        found.append((kind, stock, kept))
    if built_with is not None:
        kept = max(built_with, max(cost.values()))
        if s["wood"] - lot(s["wood"]) >= kept:
            found.append((WOOD_WARE, s["wood"], kept))
    for ware in SOLD_WHOLE:
        stock, kept = goods.get(ware, 0), keep.get(ware, 0)
        if stock >= LOT and stock - lot(stock) >= kept:
            found.append((ware, stock, kept))
    return found


def eaten_a_month(population, level, percent=AI_FOOD_PERCENT):
    """Units of food that many people eat in a game month at a ration level (the game's food clock). `percent`: 180
    for a computer player's people - what she reckons with for her rations, the careful side there; 100 is what
    a human's people eat, the least it can be (her books of what her farms brought take that one)."""
    num, den = RATION_SHARE[level]
    return population * FOOD_PER_PERSON * percent * num * MONTH_TICKS / (100 * den * FOOD_CLOCK)


def ale_gain(inns, population):
    """What so many working inns add to her popularity, in hundredths a week (the game's steps by coverage)."""
    if population <= 0:
        return 0
    covered = min(100, inns * INN_COVERS * 100 // population)
    return next((gain for share, gain in ALE_STEPS if covered >= share), 0)


def tax_gold(level, population):
    """The gold a month a tax level brings (the game's own rule); nothing at the levels without a tax."""
    return (level - 1) * population * TAX_GOLD if level > NO_TAX else 0


def inn_pays(s, inns, worker, growing=True):
    """Whether one more inn pays: with it - or with as many more as the next step of coverage takes, the steps
    are coarse - her popularity carries a tax level that brings more gold a month than their innkeepers would
    bring elsewhere (`worker`: the gold a month of a worker in the best chain she knows). `s` is the picture: its
    weekly gain without tax holds what her working inns give now ("ale")."""
    people = s["population"]
    without = s["weekly_change_without_tax"] - s.get("ale", 0)

    def gold(number):
        spare = without + ale_gain(number, people) / HUNDREDTHS
        return tax_gold(tax_level(dict(s, weekly_change_without_tax=spare), growing), people)

    now, full = gold(inns), -(-people // INN_COVERS)
    return any(gold(inns + more) - now > more * worker for more in range(1, full - inns + 1))


def ration_level(s, grown):
    """The ration level for the game month that begins - the catalog's tactic eco.rations_for_tax: food she has to
    spare buys popularity, and tax_level() turns that popularity into gold. `grown` is by how much her food stock
    changed in the month that has ended; None while no month of this match lies behind her - then what stands stays.
    One step up when her stock grew by at least what the higher level eats more in a month, and holds a month at
    that level; one step down when it shrank and no longer holds a month at this level. A level below normal is set
    back to normal at once."""
    level = s["rations"]
    if level < NORMAL:
        return NORMAL
    if grown is None:
        return level
    if level < DOUBLE:
        more = eaten_a_month(s["population"], level + 1)
        if grown >= more - eaten_a_month(s["population"], level) and s["food"] >= more:
            return level + 1
    if level > NORMAL and grown < 0 and s["food"] < eaten_a_month(s["population"], level):
        return level - 1
    return level


def tax_level(s, growing=True):
    """The tax level. She never pays her people gold (the levels below NO_TAX).
    While her castle grows (`growing`: people can still come, or more of them lived there at the end of the last month
    than at its start): the highest level her other gains in popularity pay for - and no tax at all while her
    popularity is below the top speed of arrivals, so that it climbs back.
    When it has stopped growing: that level, and at least 'Niedrige Steuern' while her popularity has room above 50
    (eco.tax_low_first: the first step is the cheapest gold per popularity).
    Three earlier rules of 24.12.2026 and what the game showed: the highest level that kept the popularity at 60 took
    level 11 at the first tick and let the popularity fall from 100 to 60 within 1400 ticks (team probe 4); no tax
    without other gains left her without any gold after her start gold was spent (team probe 5, the checker's
    reading); low taxes whenever her houses were full flipped the tax with every new hovel, 13 orders in 6000 ticks
    (team probe 8)."""
    spare = s["weekly_change_without_tax"]
    held = [
        level
        for level, change in enumerate(TAX_CHANGE)
        if level >= NO_TAX and spare + change / HUNDREDTHS >= 0
    ]
    level = max(held, default=NO_TAX)
    if growing:
        return level if s["popularity"] >= TOP_ARRIVALS_FROM else NO_TAX
    after_a_week = s["popularity"] + spare + TAX_CHANGE[LOW_TAX] / HUNDREDTHS
    if level < LOW_TAX and after_a_week >= PEOPLE_STAY_FROM:
        level = LOW_TAX
    return level
