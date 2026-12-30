"""SamurAI's economy: what to build next, how much her people eat and how high the tax may be.

What she builds first, and in which order, is growth.py's business (next to this file). This adds the gold: what she
sells, how much her people eat and what tax they pay - it is what pays for her recruits and for the wood she buys.

The gold follows the strategy eco.growth_first of the catalog (ai/catalog/strategies.json; Daniel 06.10. and
20.12.2026 "ja genau"): while her castle grows, her people shall come as fast as they can, so her popularity must not
fall - she takes the tax her other gains pay for (ecs.growth: the game's table of arrivals gives the top speed from a
popularity of 95). Those gains she makes from food: more rations for popularity, and the popularity for tax
(eco.rations_for_tax). When her castle has stopped growing she takes low taxes also without a gain, as long as her
popularity has room above 50 (eco.tax_low_first).
What she has no use for she sells at a market (the catalog's ability eco.trade): food beyond FOOD_KEPT pieces, wood
beyond her dearest building.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import importlib.util
import os
import sys


def _beside(name):
    """A module that lies next to this file, loaded once and shared via sys.modules."""
    key = "samurai_" + name
    module = sys.modules.get(key)
    if module is not None:
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location(key, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get(key) is module:
            del sys.modules[key]
        raise
    return module


def _facts():
    """Load ai/facts.py once as singleton 'samurai_facts'."""
    module = sys.modules.get("samurai_facts") or sys.modules.get("ai.facts")
    if module is not None:
        sys.modules.setdefault("samurai_facts", module)
        return module
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "facts.py")
    spec = importlib.util.spec_from_file_location("samurai_facts", os.path.abspath(path))
    module = importlib.util.module_from_spec(spec)
    sys.modules["samurai_facts"] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        if sys.modules.get("samurai_facts") is module:
            del sys.modules["samurai_facts"]
        raise
    return module


_FACTS = _facts()
growth = _beside("growth")
works = growth.works

POST, MARKET = growth.POST, growth.MARKET
POST_TYPE = _FACTS.POST_TYPE  # source: ai/facts.py / gebaeude.json ("laufzeit" of mapper 86)
MARKET_TYPE = _FACTS.MARKET_TYPE  # source: ai/facts.py / gebaeude.json ("laufzeit" of mapper 77)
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
    works.CROSSBOWS,
    works.SPEARS,
    works.ALE,
)  # wares she has no use for herself: every lot of them is for sale
WOOD_WARE, FRUIT_WARE = (
    _FACTS.WARE_RT["WOOD"],
    _FACTS.WARE_RT["FRUIT"],
)  # source: ai/facts.py WARE_RT (1-based trade command ware numbers; eye.json lists ware n at index n - 1)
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
HUNDREDTHS = _FACTS.HUNDREDTHS  # source: ai/facts.py, the game counts popularity in hundredths
NORMAL, DOUBLE = (
    2,
    4,
)  # source: shc-lexicon popularity_rules.json food.rations - the ration levels 0 to 4: none, half,
# normal, extra, double. Before a game month of her own lies behind her she does not go below normal: on a computer
# place the game may have set none before she came (measured 24.12.2026, team probe 3: level 0 at tick 300 on a place
# without a granary), and she sets that back. After that her household reckoning may name any level
MONTH_TICKS = (
    _FACTS.MONTH_TICKS  # source: ai/facts.py (calendar: a week has 200 ticks, a month 4 weeks)
)
WEEK_TICKS = _FACTS.WEEK_TICKS  # source: ai/facts.py, calendar.week_ticks
FOOD_PER_PERSON = (
    3  # source: the same file, food.per_person - what each person adds to the food clock per tick
)
FOOD_CLOCK = 15000  # source: the same file, food.unit_clock - one unit of food is eaten each time the clock passes it
AI_FOOD_PERCENT = 60  # source: the game's code, function 00458ad0 processFoodConsumption, lines 33 and 37 of the PC's
# reference export: "*piVar4 = iVar2 * 3" for everybody, and for a computer player "*piVar4 = (iVar2 * 0xb4) / 100"
# in its place - 1.8 a head instead of 3, so 60 % of what a human's people eat. The lexicon's
# food.per_person_ai_percent (180) is that 0xb4. Until 25.12.2026 this read "180 % of a human's" (the sixth checker's
# T9). A place she holds is no computer player by the game's code (HELD_FOOD_PERCENT below) - she does not use this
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
PILE = "BT_STOCKPILE"  # the same file, "laufzeitName" of the entry with mapper 52 (M_MAPPER_STORES)
INN_COVERS = 30  # source: shc-lexicon popularity_rules.json, ale.per_inn 3000: a working inn covers 30 people fully
ALE_STEPS = (
    (100, 200),
    (75, 150),
    (50, 100),
    (25, 50),
)  # source: the same file, parts "ale" - from this share of her people covered (%), so many hundredths a week
TAX_GOLD = 0.2  # source: the same file, taxes.monthly - a month's tax is (level - 1) x population x 0.2 gold
RATION_CHANGE = (
    -200,
    -100,
    0,
    100,
    200,
)  # source: the same file, part "food" - what the ration levels 0 to 4 give or take, in hundredths a week
HELD_FOOD_PERCENT = 100  # source: the game's code, read 25.12.2026 from the PC's reference export (functions 00458ad0
# processFoodConsumption lines 34-38, 004010b0 isAIPlayer): the 180 % hold only for a player whose human entry is
# -1, and a place she holds has that entry at 1 (hands.take_over_commands). Read, not measured in the game
FOOD_KEPT = 30  # source: Daniel 25.12.2026 sells whatever lies beyond some thirty pieces: a granary the enemy tears
# down then loses no costly food, and there is always gold in hand. So many pieces of food she keeps; what lies
# beyond them she sells
FLAGONS, ALE_RATE = (
    160,
    36,
)  # source: the same file, ale.flagons_per_ale and ale.ale_rate - a barrel fills 160 flagons, an inn pours one
# every 36 ticks
PURPOSE = {
    growth.HUT: "wood",  # wood is what she builds with
    growth.GRANARY: "food_store",  # food has nowhere to go without it
    growth.APPLE_FARM: "food",  # food for her people - and with it popularity, and with that tax
    growth.HOVEL: "room",  # more people can come
    POST: "recruiting",  # the only building she needs to recruit
    works.ARMOURY: "weapon_store",  # the weapons her workshops make lie there until she sells them
    MARKET: "selling",  # what she has no use for becomes gold
    INN: "popularity",  # ale for her people: popularity that carries the tax
    works.HOP_FARM: "popularity",  # built for her inns when a barrel of her own costs less than one she buys
    works.BREWERY: "popularity",
    CHAPEL: "popularity",  # a priest who blesses her people: popularity that carries the tax
    WELL: "fire_watch",  # its fire watch is the only one who puts a burning building out
    PILE: "goods_store",  # another block of her stockpile: each of its parts holds one kind of ware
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
    counted(); `cost` maps a code name to its wood. The order is growth.py's, with one exception: without a mercenary post
    she can recruit nobody. So it goes first while an enemy's army comes at her - and once her market stands as soon as she has
    gold for fighters (`s["means"]`): whether the first who come to her fire are raised or go to work is hers to reckon
    (strike.py, first), and without the post they can only go to work. Until 27.12.2026 it was the last building of her
    opening, behind 17 workplaces. `work` is the workplace her reckoning names for a free peasant (ai/brain/works.py)."""
    alarmed = any((s.get("approaching") or {}).values())
    raises = reckoned["have"].get(MARKET) and (s.get("means") or {}).get("gold", 0) > 0
    if (alarmed or raises) and POST not in blocked and not reckoned["have"].get(POST):
        if s["wood"] >= cost[POST]:
            return POST
    return growth.next_build(reckoned, cost, blocked, work)


def lot(stock):
    """How many pieces one sale takes from a stock of so many (SALE_STEPS); what is left of fewer than five."""
    for least, pieces in SALE_STEPS:
        if stock >= least:
            return pieces
    return stock


def surplus(s, cost, built_with=None, keep=None):
    """What she can sell a lot of right now: [(ware, her stock of it, what she keeps)]. Food beyond FOOD_KEPT pieces
    (Daniel 25.12.2026: a granary the enemy tears down loses no costly food, and the gold is a cushion; a ration
    level is carried by what her farms bring in a month, not by a stock - household). Wood beyond the most she has
    built with in one game month (`built_with`) and beyond the dearest building of her plan: "nur so viel lagern,
    wie der nächste Bau braucht" (Daniel 15.11.2026, the PC's notes) - and her next builds are many while she grows.
    Until 26.12.2026 it was the month before, and after a quiet month she sold what the next one took: of the wood
    she sold at 1 gold in 51 long matches she bought three quarters back at 4 (evidence:
    DD-Berichte/SAI/belege/2026-12-25_eroeffnung/holz_verkauft_und_zurueckgekauft.txt).
    Without a month behind her (`built_with` None) she sells no wood: in team probe 9 (24.12.2026) she sold 30 of her
    start wood in the first 1600 ticks and then built nothing for 2000 ticks, with seven idle peasants.
    Of her food the kind she has most of goes first, so that her people keep eating every kind she has. Stone, iron,
    weapons and ale she has no use for herself: every lot beyond what she keeps of them (`keep`: ware -> pieces).
    Nothing without a market."""
    if not s["buildings"].get(MARKET_TYPE):
        return []
    goods = s.get("goods") or {FRUIT_WARE: s["fruit"], WOOD_WARE: s["wood"]}
    keep, found = keep or {}, []
    kept = FOOD_KEPT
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


def eaten_a_month(population, level, percent=HELD_FOOD_PERCENT):
    """Units of food that many people eat in a game month at a ration level (the game's food clock). `percent`: 100
    is what a human's people eat, and by the game's code the people of a place she holds (HELD_FOOD_PERCENT); a
    computer player's people eat AI_FOOD_PERCENT of that."""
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


def carried(s, rations, ale):
    """Her weekly gain in popularity before the tax, in points, at another ration level and with another gain from
    her inns: what the eye shows now, less what her rations and her inns give now, plus what they would give then.
    What her food gives beyond the ration level itself - the game's bonus for several kinds eaten - stays; without
    rations the game gives none. With an empty granary the game's part for food is the same at every level."""
    food = s["food_part"]
    rest = s["weekly_change_without_tax"] - food - s.get("ale", 0)
    if s["food"] <= 0:
        return rest + food + ale
    bonus = food - RATION_CHANGE[s["rations"]] / HUNDREDTHS
    if rations == 0:
        bonus = min(bonus, 0)
    return rest + RATION_CHANGE[rations] / HUNDREDTHS + bonus + ale


def household(
    s, growing, food_price, ale=None, made=None, percent=HELD_FOOD_PERCENT, buy=0, gold=0
):
    """(rations, tax, gold, by): the ration level and the tax level that leave most gold a game month, that gold -
    the tax her popularity then carries (tax_level) less the food her people then eat, at what the market pays for a
    piece of it (`food_price`; 0 without a market: food she cannot sell costs her nothing to eat) -, and what she
    chose by: "gold", or "popularity" when she took the level that gains most a week. One reckoning in place of
    three rules that knew nothing of each other (rations, tax, inn - until 25.12.2026).
    `ale`: what her inns give a week, in points - as the eye shows it unless given. `made`: the pieces of food her
    farms brought in the month that ended. A level is open when her people eat no more at it than that - or, for
    the level that stands and the ones below it, while her stock holds a month of it - or when she can buy what her
    farms leave open, up to normal rations: `buy` is what the market takes for a piece of its cheapest food (0: she
    cannot buy), `gold` what she can spend on it in a month. What she buys is reckoned at that price. No rations
    are always open: nobody eats then, and a store never holds less than nothing.
    None while no month of this match lies behind her: the level stays, one below normal goes to normal (on a
    computer place the game may have set none before she came - team probe 3, 24.12.2026).
    Only levels at which her popularity does not fall count. While it has to climb - below the top speed of
    arrivals while her castle grows; tax_level takes no tax then - or when no level holds it, she takes the level
    that gains most a week.
    The sixth checker's T3 (25.12.2026): without a harvest and with less than a month in store "none" was the only
    open level; her popularity fell to 0 beside 20000 gold, and normal rations would have cost 128 gold a month
    (Daniel 25.12.2026: in an emergency).
    By the game's rules for a castle with one kind of food and nothing else that moves her popularity: without ale
    double rations and tax level 7 (-0.08 gold a head and month), with ale for all normal rations and tax level 7
    (+0.56) - Daniel 25.12.2026 names that one as the best for gold. The table:
    Documents/DD-Berichte/SAI/SAI_2026-12-25_plan-bier-beliebtheit.html."""
    now, people = s["rations"], s["population"]
    ale = s.get("ale", 0) if ale is None else ale
    if made is None:
        levels = {max(now, NORMAL): 0}
    else:
        levels = {}  # level -> the pieces she has to buy for a month of it
        for level in range(len(RATION_CHANGE)):
            eaten = eaten_a_month(people, level, percent)
            lacking = max(0, eaten - made)
            if not lacking or (level <= now and s["food"] >= eaten):
                levels[level] = 0
            elif buy and level <= NORMAL and lacking * buy <= gold:
                # she buys up to normal rations, never beyond: buying is for the gap
                levels[level] = lacking
    found = []
    for level, bought in levels.items():
        spare = carried(s, level, ale)
        tax = tax_level(dict(s, weekly_change_without_tax=spare), growing)
        own = eaten_a_month(people, level, percent) - bought
        left = tax_gold(tax, people) - own * food_price - bought * buy
        found.append((level, tax, left, spare + TAX_CHANGE[tax] / HUNDREDTHS))
    holding = [entry for entry in found if entry[3] >= 0]
    climbing = growing and s["popularity"] < TOP_ARRIVALS_FROM
    if climbing or not holding:
        level, tax, left = max(found, key=lambda entry: (entry[3], entry[0]))[:3]
        return level, tax, left, "popularity"
    # of two that leave the same gold the one nearer to what stands, then the higher level
    level, tax, left = max(holding, key=lambda entry: (entry[2], -abs(entry[0] - now), entry[0]))[
        :3
    ]
    return level, tax, left, "gold"


def drunk_a_month():
    """The barrels of ale one inn pours in a game month (the game's rate: a flagon every ALE_RATE ticks)."""
    return MONTH_TICKS / (FLAGONS * ALE_RATE)


def inns_that_pay(
    s,
    inns,
    growing,
    food_price,
    worker,
    barrel,
    made=None,
    price=0,
    months=PAYBACK_MONTHS,
    buy=0,
    gold=0,
):
    """How many inns more pay now; 0 when none does. With them her household (the best rations and tax her
    popularity then carries) leaves more gold a month than now - after what their innkeepers would bring elsewhere
    (`worker`: the gold a month of a worker in the best chain she knows; 0 while peasants sit at her fire whom no
    workplace waits for), what the ale they pour costs her (`barrel`: the gold a barrel costs her, bought or
    brewed), and what a new inn costs to build (`price`), spread over the game months within which that has to come
    back (`months`). The steps of coverage are coarse: she looks at every number of inns up to one for every 30 of her
    people and takes the one that leaves most. `buy`, `gold`: as household takes them.
    Until 25.12.2026 an inn was reckoned against the tax alone, and only once ale lay in her store - which it never
    did: her books paid the ale chain by the market price of its barrels (0.6 gold a worker and month), and she
    built no hop farm. And the price of an inn was left out: for 100 people four inns cost 720 gold and brought 22
    gold a month (the sixth checker's T7); in Daniel's match of that noon she built her first inn with 14 people."""
    people = s["population"]
    full = -(-people // INN_COVERS)

    def left(number):
        gain = ale_gain(number, people) / HUNDREDTHS
        month = household(s, growing, food_price, ale=gain, made=made, buy=buy, gold=gold)[2]
        running = number * (worker + drunk_a_month() * barrel)
        return month - running - (number - inns) * price / months

    best = max(range(inns, full + 1), key=lambda number: (left(number), -number), default=inns)
    return best - inns


def brews(value, sale, buy, worker, monthly, chain):
    """Whether she brews the ale for her inns herself instead of buying it at the market - reckoned from the prices
    the game names, so that another balance gets another answer (Daniel 25.12.2026: in the base game players buy
    ale instead of a hop farm and a brewery, for it is so much cheaper; in the Team-Liga ale is dear).
    `value`: the gold a month a worker of her ale chain brings by her books, his barrels at what the market PAYS
    (`sale`); `buy`: what the market TAKES for a barrel. A barrel of her own saves her that, so her chain is worth
    value x buy / sale a worker - she brews when that beats a worker of her best chain (`worker`).
    Without a number for her own ale she tries it once, when the ale her inns pour in a month (`monthly` barrels)
    costs more at the market than the workers of the least chain (`chain` of them) bring elsewhere.
    Without a market price she can only brew."""
    if not buy:
        return True
    if value is None or not sale:
        return monthly * buy > chain * worker
    return value * buy / sale > worker


def cheapest_food(buying):
    """The kind of food the market sells cheapest, or None when it names no price for any: what she buys when her
    granary stands empty. Of two at the same price the one with the higher ware number - fruit, which she grows."""
    priced = [ware for ware in works.FOOD if buying.get(ware)]
    return min(priced, key=lambda ware: (buying[ware], -ware), default=None)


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
