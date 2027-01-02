"""SamurAI's economy: what to build next, how much her people eat and how high the tax may be.

What she builds first, and in which order, is growth.py's business (next to this file). This adds the gold: what she
sells, how much her people eat and what tax they pay - it is what pays for her recruits and for the wood she buys.

The gold follows the strategy eco.growth_first of the catalog (ai/catalog/strategies.json; Daniel 06.10. and
20.12.2026 "ja genau"): while her castle grows, her people shall come as fast as they can, so her popularity must not
fall - she takes the tax her other gains pay for (ecs.growth: the game's table of arrivals gives the top speed from a
popularity of 95). Those gains she makes from food: more rations for popularity, and the popularity for tax
(eco.rations_for_tax). When her castle has stopped growing she takes low taxes also without a gain, as long as her
popularity has room above 50 (eco.tax_low_first).
What she has no use for she sells at a market (the catalog's ability eco.trade): food beyond her cushion (food_kept), wood
beyond her dearest building.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import importlib.util
import math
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


def _corpus():
    """Load ai.corpus once as singleton package even when economy.py is loaded standalone."""
    module = sys.modules.get("ai.corpus")
    if module is not None:
        return module
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    if root not in sys.path:
        sys.path.insert(0, root)
    import ai.corpus as corpus

    return corpus


_CORPUS = _corpus()
_PHYS = _CORPUS.openshc_physics
_SCHEMA = _CORPUS.schema
VANILLA = _SCHEMA.VANILLA
_VANILLA_BALANCE_FP = _CORPUS.balance_fingerprint(VANILLA)

# Canonical Vanilla 1.41 executable byte sizes (original CD/HD 8,383,664 vs Steam HD 8,376,320)
# that share byte-identical .text/.rdata/.data/.rsrc sections (`ai/catalog/worths.json`).
VANILLA_EXE_BYTES = frozenset({8383664, 8376320})
VANILLA_LEGACY_PRIOR_KEYS = ("vanilla", "vanilla:8383664", "vanilla:8376320")

POST, MARKET = growth.POST, growth.MARKET
BARRACKS = "BT_BARRACKS"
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
SOLD_WHOLE_EXTENDED = SOLD_WHOLE + (
    _FACTS.WARE_RT["PITCH"],
    _FACTS.WARE_RT["PIKES"],
    _FACTS.WARE_RT["MACES"],
    _FACTS.WARE_RT["SWORDS"],
    _FACTS.WARE_RT["LEATHER"],
    _FACTS.WARE_RT["IRON_ARMOR"],
)  # full export catalog including Ascension / European workshops & pitch


def export_wares(rules=None):
    """Wares eligible for full lot-by-lot export (classic SOLD_WHOLE for Vanilla/None, extended for modded rules)."""
    if rules is None or rules is VANILLA or not rules.is_modded:
        return SOLD_WHOLE
    return SOLD_WHOLE_EXTENDED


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
PEASANT_CLOCK_MAX = 4000  # OpenSHC processPeasantSpawnAndDespawnCycle threshold
PEASANT_CLOCK_RESET = 2000  # OpenSHC resets vclock to 2000 after each spawn or despawn
PEASANT_CLOCK_CYCLE = PEASANT_CLOCK_MAX - PEASANT_CLOCK_RESET  # 2000 steady-state cycle
CAMPFIRE_LIMIT = 24  # OpenSHC determinePeasantSitPosition.cpp: max 24 waiting peasants at campfire
LEAVE_ABOVE = 4  # OpenSHC popularity_rules.json: with <= 4 peasants+workers nobody despawns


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
FOOD_KEPT, FOOD_KEPT_FOR_TEN = (
    10,
    2,
)  # source: Daniel 30.12.2026 - ten pieces, and two more for every ten of her people


def food_kept(population):
    """The pieces of food she keeps as a cushion; what lies beyond them she sells, for gold and her people's favour are worth more. For
    60 people 22, what these eat in two game months at normal rations. Until 30.12.2026 it was 30 for everybody."""
    return FOOD_KEPT + FOOD_KEPT_FOR_TEN * int(population // 10)


FLAGONS, ALE_RATE = (
    160,
    36,
)  # source: the same file, ale.flagons_per_ale and ale.ale_rate - a barrel fills 160 flagons, an inn pours one
# every 36 ticks
PURPOSE = {
    growth.HUT: "wood",  # wood is what she builds with
    growth.GRANARY: "food_store",  # food has nowhere to go without it
    growth.APPLE_FARM: "food",  # food for her people - and with it popularity, and with that tax
    works.DAIRY_FARM: "food",
    works.HUNTER: "food",
    works.WHEAT_FARM: "food",
    works.MILL: "food",
    works.BAKERY: "food",
    growth.HOVEL: "room",  # more people can come
    POST: "recruiting",  # the only building she needs to recruit
    BARRACKS: "recruiting",  # European barracks for crossbows/swordsmen when workshops run
    works.ARMOURY: "weapon_store",  # the weapons her workshops make lie there until she sells them
    works.FLETCHER: "income",
    works.POLETURNER: "income",
    works.BLACKSMITH: "income",
    works.ARMOURER: "income",
    works.TANNER: "income",
    works.QUARRY: "income",
    works.OX_TETHER: "income",
    works.IRON_MINE: "income",
    works.PITCH_RIG: "income",
    MARKET: "selling",  # what she has no use for becomes gold
    INN: "popularity",  # ale for her people: popularity that carries the tax
    works.HOP_FARM: "popularity",  # built for her inns when a barrel of her own costs less than one she buys
    works.BREWERY: "popularity",
    CHAPEL: "popularity",  # a priest who blesses her people: popularity that carries the tax
    WELL: "fire_watch",  # its fire watch is the only one who puts a burning building out
    PILE: "goods_store",  # another block of her stockpile: each of its parts holds one kind of ware
}  # what each building of her plan is for (Daniel 24.12.2026: no expense without a purpose)
for _bid in (*_CORPUS.schema.BAD_FEAR_BUILDINGS, *_CORPUS.schema.GOOD_FEAR_BUILDINGS):
    _bcode = _CORPUS.schema.BUILDING_CODE_BY_ID.get(_bid)
    if _bcode:
        PURPOSE.setdefault(_bcode, "popularity")
GOODS_OF = {
    growth.HUT: WOOD_WARE,
    growth.APPLE_FARM: FRUIT_WARE,
    works.DAIRY_FARM: works.CHEESE,
    works.HUNTER: works.MEAT,
}  # the ware a workplace brings


def purpose(code, selling=()):
    """What she builds this building for. A workplace whose ware she already sells at her market is built for the
    gold it brings ("income"): she has enough of the ware itself."""
    return "income" if GOODS_OF.get(code) in selling else PURPOSE.get(code, "income")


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


def wood_buffer(
    built_with,
    cost,
    *,
    wood_buy_price=0.0,
    wood_sell_price=0.0,
    pending_wood=0,
    rules=None,
):
    """Wood stock to retain before selling surplus wood (guards against 1g-sell / 4g-buy churn).

    When `wood_buy_price` and `wood_sell_price` (or `rules`) indicate a market spread, adds a
    churn-prevention margin proportional to `buy / sell` so she never dumps wood she will soon
    repurchase at 3-4x the price.
    """
    base_keep = max(built_with or 0, max(cost.values(), default=0), int(pending_wood or 0))
    if rules is not None and not wood_buy_price and not wood_sell_price:
        wood_buy_price = rules.buy_unit_price(WOOD_WARE)
        wood_sell_price = rules.sell_unit_price(WOOD_WARE)
    if wood_buy_price > 0 and wood_sell_price > 0 and wood_buy_price > wood_sell_price:
        spread = wood_buy_price / wood_sell_price
        # Hold extra buffer scaled by spread (e.g., 4/1 -> +1.5x max building cost, at least +20 wood)
        guard = max(20, int(round(max(cost.values(), default=10) * (spread - 1.0) * 0.5)))
        return base_keep + guard
    return base_keep


def surplus(
    s,
    cost,
    built_with=None,
    keep=None,
    *,
    rules=None,
    wood_guard=False,
    pending_wood=0,
):
    """What she can sell a lot of right now: [(ware, her stock of it, what she keeps)]. Food beyond her cushion (food_kept)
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
    kept = max(food_kept(s["population"]), sum(keep.get(w, 0) for w in works.FOOD))
    kind = max(works.FOOD, key=lambda ware: (goods.get(ware, 0), ware))
    stock = goods.get(kind, 0)
    if stock >= LOT and s["food"] - lot(stock) >= kept:
        found.append((kind, stock, kept))
    if built_with is not None:
        if wood_guard or rules is not None:
            kept = wood_buffer(built_with, cost, pending_wood=pending_wood, rules=rules or VANILLA)
        else:
            kept = max(built_with, max(cost.values()))
        if s["wood"] - lot(s["wood"]) >= kept:
            found.append((WOOD_WARE, s["wood"], kept))
    for ware in export_wares(rules):
        stock, kept = goods.get(ware, 0), keep.get(ware, 0)
        if stock >= LOT and stock - lot(stock) >= kept:
            found.append((ware, stock, kept))
    return found


def eaten_a_month(population, level, percent=HELD_FOOD_PERCENT, rules=None):
    """Units of food that many people eat in a game month at a ration level (the game's food clock). `percent`: 100
    is what a human's people eat, and by the game's code the people of a place she holds (HELD_FOOD_PERCENT); a
    computer player's people eat AI_FOOD_PERCENT of that."""
    if rules is None:
        num, den = RATION_SHARE[level]
        return population * FOOD_PER_PERSON * percent * num * MONTH_TICKS / (100 * den * FOOD_CLOCK)
    num, den = rules.food.ration_share[level]
    return (
        population
        * rules.food.per_person
        * percent
        * num
        * MONTH_TICKS
        / (100 * den * rules.food.food_clock)
    )


def ale_gain(inns, population, rules=None):
    """What so many working inns add to her popularity, in hundredths a week (the game's steps by coverage)."""
    if rules is not None:
        return _PHYS.ale_popularity_weekly(rules, inns, population)
    if population <= 0:
        return 0
    covered = min(100, inns * INN_COVERS * 100 // population)
    return next((gain for share, gain in ALE_STEPS if covered >= share), 0)


def tax_gold(level, population, rules=None):
    """The gold a month a tax level brings (the game's own rule); nothing at the levels without a tax."""
    if rules is not None:
        return _PHYS.tax_gold_income(rules, level, population)
    return (level - 1) * population * TAX_GOLD if level > NO_TAX else 0


def carried(s, rations, ale, rules=None):
    """Her weekly gain in popularity before the tax, in points, at another ration level and with another gain from
    her inns: what the eye shows now, less what her rations and her inns give now, plus what they would give then.
    What her food gives beyond the ration level itself - the game's bonus for several kinds eaten - stays; without
    rations the game gives none. With an empty granary the game's part for food is the same at every level."""
    ration_change = RATION_CHANGE if rules is None else rules.food.ration_pop
    food = s["food_part"]
    rest = s["weekly_change_without_tax"] - food - s.get("ale", 0)
    if s["food"] <= 0:
        return rest + food + ale
    bonus = food - ration_change[s["rations"]] / HUNDREDTHS
    if rations == 0:
        bonus = min(bonus, 0)
    return rest + ration_change[rations] / HUNDREDTHS + bonus + ale


def household(
    s,
    growing,
    food_price,
    ale=None,
    made=None,
    percent=HELD_FOOD_PERCENT,
    buy=0,
    gold=0,
    rules=None,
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
    ration_change = RATION_CHANGE if rules is None else rules.food.ration_pop
    tax_change = TAX_CHANGE if rules is None else rules.tax.pop_weekly
    top_arrivals = TOP_ARRIVALS_FROM if rules is None else rules.top_arrivals_popularity()
    now, people = s["rations"], s["population"]
    ale = s.get("ale", 0) if ale is None else ale
    # OpenSHC `updatePopularity.cpp` only auto-resets popularity when `pop <= 3`; a raided castle
    # pinned at `pop = 4..24` with `popularity < 50` and `normal rations (0/wk)` stalls forever
    # unless bought EXTRA/DOUBLE rations (+4/+8/wk) pull popularity back above 50 so peasants return.
    sub50_recovery = (
        s["popularity"] < PEOPLE_STAY_FROM
        and 0 < people <= 24
        and (s["food"] <= 0 or carried(s, NORMAL, ale, rules=rules) <= 0)
    )
    if made is None:
        levels = {max(now, NORMAL): 0}
    else:
        levels = {}  # level -> the pieces she has to buy for a month of it
        for level in range(len(ration_change)):
            eaten = eaten_a_month(people, level, percent, rules=rules)
            lacking = max(0, eaten - made)
            if not lacking or (level <= now and s["food"] >= eaten):
                levels[level] = 0
            elif (
                buy
                and (level <= NORMAL or sub50_recovery)
                and math.ceil(lacking / LOT) * LOT * buy <= gold
            ):
                # OpenSHC `ProcessBuyOrSell.cpp:16-23` buys in discrete 5-piece market lots (`LOT = 5`)
                # for every purchased ration level (up to normal rations, or extra/double during sub-50 stall recovery)
                levels[level] = lacking
    found = []
    for level, bought in levels.items():
        if sub50_recovery and s["food"] <= 0 and bought > 0 and level > 0:
            rest = s["weekly_change_without_tax"] - s["food_part"] - s.get("ale", 0)
            spare = rest + ration_change[level] / HUNDREDTHS + ale
        else:
            spare = carried(s, level, ale, rules=rules)
        tax = tax_level(dict(s, weekly_change_without_tax=spare), growing, rules=rules)
        own = eaten_a_month(people, level, percent, rules=rules) - bought
        left = tax_gold(tax, people, rules=rules) - own * food_price - bought * buy
        found.append((level, tax, left, spare + tax_change[tax] / HUNDREDTHS))
    holding = [entry for entry in found if entry[3] >= 0]
    climbing = growing and s["popularity"] < top_arrivals
    if climbing or not holding:
        level, tax, left = max(found, key=lambda entry: (entry[3], entry[0]))[:3]
        return level, tax, left, "popularity"
    # of two that leave the same gold the one nearer to what stands, then the higher level
    level, tax, left = max(holding, key=lambda entry: (entry[2], -abs(entry[0] - now), entry[0]))[
        :3
    ]
    return level, tax, left, "gold"


def drunk_a_month(rules=None):
    """The barrels of ale one inn pours in a game month (the game's rate: a flagon every ALE_RATE ticks)."""
    if rules is not None:
        return MONTH_TICKS / (rules.ale.flagons_per_barrel * rules.ale.ale_rate)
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
    rules=None,
):
    """How many inns more pay now; 0 when none does. With them her household (the best rations and tax her
    popularity then carries) leaves more gold a month than now - after what their innkeepers would bring elsewhere
    (`worker`: the gold a month of a worker in the best chain she knows; 0 while peasants sit at her fire whom no
    workplace waits for), what the ale they pour costs her (`barrel`: the gold a barrel costs her at the market), and what a new inn costs to build (`price`), spread over the game months within which that has to come
    back (`months`). The steps of coverage are coarse: she looks at every number of inns up to one for every 30 of her
    people and takes the one that leaves most. `buy`, `gold`: as household takes them.
    Until 25.12.2026 an inn was reckoned against the tax alone, and only once ale lay in her store - which it never
    did: her books paid the ale chain by the market price of its barrels (0.6 gold a worker and month), and she
    built no hop farm. And the price of an inn was left out: for 100 people four inns cost 720 gold and brought 22
    gold a month (the sixth checker's T7); in Daniel's match of that noon she built her first inn with 14 people."""
    people = s["population"]
    covers = INN_COVERS if rules is None else max(1, rules.ale.coverage_per_inn // 100)
    full = -(-people // covers)

    def left(number):
        gain = ale_gain(number, people, rules=rules) / HUNDREDTHS
        month = household(
            s, growing, food_price, ale=gain, made=made, buy=buy, gold=gold, rules=rules
        )[2]
        running = number * (worker + drunk_a_month(rules=rules) * barrel)
        return month - running - (number - inns) * price / months

    best = max(range(inns, full + 1), key=lambda number: (left(number), -number), default=inns)
    return best - inns


def inn_pays_in(
    s,
    inns,
    more,
    growing,
    food_price,
    worker,
    barrel,
    made=None,
    price=0,
    buy=0,
    gold=0,
    rules=None,
):
    """Within how many ticks so many inns more have brought their price back (inns_that_pay); None when they never do."""

    def month(number):
        gain = ale_gain(number, s["population"], rules=rules) / HUNDREDTHS
        left = household(
            s, growing, food_price, ale=gain, made=made, buy=buy, gold=gold, rules=rules
        )[2]
        return left - number * (worker + drunk_a_month(rules=rules) * barrel)

    gain = month(inns + more) - month(inns) if more > 0 else 0.0
    return MONTH_TICKS * more * price / gain if gain > 0 else None


def chapels_that_pay(
    s,
    chapels,
    growing,
    food_price,
    worker,
    made=None,
    price=None,
    months=PAYBACK_MONTHS,
    buy=0,
    gold=0,
    rules=None,
    *,
    has_church=False,
    has_cathedral=False,
    has_inn=False,
    avg_walk_tiles=10.0,
):
    """How many additional chapels pay now by OpenSHC Religion ROI (`UpdatePriest.cpp` 8000-tick bless).

    Evaluates 0..max_chapels priests against worker opportunity cost + amortized chapel build cost
    (defaults to `rules.building_cost(BT_CHAPEL)` at opportunity material value when `price is None`).
    """
    active = VANILLA if rules is None else rules
    people = s["population"]
    if people <= 0:
        return 0
    if price is None:
        w, st, ir, pi, g = active.building_cost(_CORPUS.schema.BT_CHAPEL)

        def _mat_val(ware):
            sp = active.sell_unit_price(ware)
            return sp if sp > 0 else active.buy_unit_price(ware)

        price = (
            g
            + w * _mat_val(_CORPUS.schema.RT_WOOD)
            + st * _mat_val(_CORPUS.schema.RT_STONE)
            + ir * _mat_val(_CORPUS.schema.RT_IRON)
            + pi * _mat_val(_CORPUS.schema.RT_PITCH)
        )
    now_rel = s.get("religion", 0.0)
    # Cap sweep once 100% blessed coverage is reached
    max_extra = min(10, max(1, -(-people // 15)))
    cap = chapels + max_extra

    def left(number):
        pct = _PHYS.priest_blessed_pct(
            number, people, active, avg_walk_tiles=avg_walk_tiles, has_inn=has_inn
        )
        rel_pts = (
            _PHYS.religion_popularity_weekly(active, pct, has_church, has_cathedral) / HUNDREDTHS
        )
        adjusted = dict(
            s,
            religion=rel_pts,
            weekly_change_without_tax=s["weekly_change_without_tax"] - now_rel + rel_pts,
        )
        month = household(
            adjusted, growing, food_price, made=made, buy=buy, gold=gold, rules=active
        )[2]
        running = number * worker
        return month - running - (number - chapels) * price / max(1.0, months)

    best = max(range(chapels, cap + 1), key=lambda n: (left(n), -n), default=chapels)
    return best - chapels


def variety_plan(
    s,
    growing,
    food_price,
    buying,
    made=None,
    gold=0,
    rules=None,
    food_stocks=None,
    percent=HELD_FOOD_PERCENT,
):
    """Evaluate buying 5-piece lots of missing food types to capture OpenSHC variety bonuses.

    OpenSHC `updatePopularity.cpp` awards `variety_pop[types_eaten - 2]` (+25/+50/+75 Vanilla,
    +25/+75/+125 Ascension) whenever 2, 3, or 4 distinct food types are in the granary and
    rations > 0. Returns a plan dict naming which missing food wares pay to keep stocked.
    """
    active = VANILLA if rules is None else rules
    raw_goods = food_stocks if food_stocks is not None else (s.get("goods") or {})
    goods = growth._SCHEMA.normalize_goods(raw_goods)
    present = [ware for ware in works.FOOD if goods.get(ware, 0) > 0]
    missing = [ware for ware in works.FOOD if goods.get(ware, 0) <= 0 and buying.get(ware, 0) > 0]
    missing.sort(key=lambda ware: (buying[ware], ware))

    cur_types = len(present)
    cur_var_pts = (
        active.food.variety_pop[min(len(active.food.variety_pop) - 1, cur_types - 2)] / HUNDREDTHS
        if cur_types >= 2
        else 0.0
    )

    def _net_for(extra_wares):
        total_types = cur_types + len(extra_wares)
        new_var_pts = (
            active.food.variety_pop[min(len(active.food.variety_pop) - 1, total_types - 2)]
            / HUNDREDTHS
            if total_types >= 2
            else 0.0
        )
        delta_var = new_var_pts - cur_var_pts
        adjusted = dict(
            s,
            food_part=s["food_part"] + delta_var,
            weekly_change_without_tax=s["weekly_change_without_tax"] + delta_var,
        )
        upfront = sum(LOT * buying[ware] for ware in extra_wares)
        if gold and upfront > gold:
            return float("-inf"), upfront, new_var_pts
        # Granary eats round-robin across all `total_types` stocked foods, so the true
        # marginal cost per unit eaten is the exact blended average across own + bought foods.
        blended_price = (
            (cur_types * food_price + sum(buying[ware] for ware in extra_wares)) / total_types
            if total_types > 0
            else food_price
        )
        # Bought lots top up granary supply for the extra types, so raise effective monthly
        # food availability proportionally when evaluating candidate ration levels.
        eff_made = (
            made * (total_types / max(1, cur_types))
            if (made is not None and extra_wares and cur_types > 0)
            else made
        )
        rations, _tax, hh_gold, _by = household(
            adjusted, growing, blended_price, made=eff_made, percent=percent, rules=active
        )
        if rations <= 0 and extra_wares:
            return float("-inf"), upfront, new_var_pts
        return hh_gold, upfront, new_var_pts

    base_net, _, _ = _net_for(())
    best_wares: tuple[int, ...] = ()
    best_net = base_net
    best_bonus = cur_var_pts
    best_upfront = 0.0
    for k in range(1, len(missing) + 1):
        cand = tuple(missing[:k])
        cand_net, upfront, bonus = _net_for(cand)
        if cand_net > best_net + 1e-6:
            best_net = cand_net
            best_wares = cand
            best_bonus = bonus
            best_upfront = upfront

    return {
        "wares_to_buy": best_wares,
        "current_types": cur_types,
        "target_types": cur_types + len(best_wares),
        "monthly_net_gain": round(best_net - base_net, 4),
        "upfront_gold": round(best_upfront, 2),
        "bonus_weekly": round(best_bonus, 4),
    }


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


def tax_level(s, growing=True, rules=None):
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
    no_tax = NO_TAX if rules is None else rules.tax.neutral_level
    low_tax = LOW_TAX if rules is None else rules.tax.low_tax_level
    tax_change = TAX_CHANGE if rules is None else rules.tax.pop_weekly
    top_arrivals = TOP_ARRIVALS_FROM if rules is None else rules.top_arrivals_popularity()
    spare = s["weekly_change_without_tax"]
    held = [
        level
        for level, change in enumerate(tax_change)
        if level >= no_tax and spare + change / HUNDREDTHS >= 0
    ]
    level = max(held, default=no_tax)
    if growing:
        return level if s["popularity"] >= top_arrivals else no_tax
    after_a_week = s["popularity"] + spare + tax_change[low_tax] / HUNDREDTHS
    if level < low_tax and after_a_week >= PEOPLE_STAY_FROM:
        level = low_tax
    return level


def _step_peasant_clock(
    clk: int,
    step: int,
    ticks: int,
    pop_n: int,
    free_room: int | None,
    camp_free: int | None,
) -> tuple[int, int, int, int | None, int | None]:
    """Exact OpenSHC `processPeasantSpawnAndDespawnCycle` advance over `ticks` with constant `step`.

    Clock runs in `[0, 4000]` and resets to `2000` after every spawn (`>= 4000`) or despawn (`<= 0`).
    Spawns require housing room (`free_room > 0`) and `< 24` waiting campfire peasants (`camp_free > 0`);
    when blocked, the clock stalls at `4000`. Despawns stop once `pop_n <= 4`, stalling the clock at `0`.
    Returns `(gained, lost, new_clk, new_free_room, new_camp_free)`.
    """
    clk = max(0, min(PEASANT_CLOCK_MAX, int(clk)))
    if ticks <= 0:
        return 0, 0, clk, free_room, camp_free
    if step == 0:
        # OpenSHC `processPeasantSpawnAndDespawnCycle.cpp:67-68`: neutral step=0 resets clock to 2000.
        return 0, 0, PEASANT_CLOCK_RESET, free_room, camp_free
    if step > 0:
        cap: int | None
        if free_room is None and camp_free is None:
            cap = None
        elif free_room is None:
            cap = max(0, camp_free)
        elif camp_free is None:
            cap = max(0, free_room)
        else:
            cap = max(0, min(free_room, camp_free))
        if cap == 0:
            return 0, 0, min(PEASANT_CLOCK_MAX, clk + step * ticks), free_room, camp_free
        first_ticks = (
            1 if clk >= PEASANT_CLOCK_MAX else (PEASANT_CLOCK_MAX - clk + step - 1) // step
        )
        if first_ticks > ticks:
            return 0, 0, clk + step * ticks, free_room, camp_free
        rem_ticks = ticks - first_ticks
        cycle_ticks = (PEASANT_CLOCK_CYCLE + step - 1) // step
        extra = rem_ticks // cycle_ticks
        potential = 1 + extra
        if cap is None or potential <= cap:
            gained = potential
            leftover = rem_ticks - extra * cycle_ticks
            new_clk = PEASANT_CLOCK_RESET + leftover * step
        else:
            gained = cap
            used = first_ticks + (cap - 1) * cycle_ticks
            leftover = ticks - used
            new_clk = min(PEASANT_CLOCK_MAX, PEASANT_CLOCK_RESET + leftover * step)
        new_free = None if free_room is None else free_room - gained
        new_camp = None if camp_free is None else camp_free - gained
        return gained, 0, new_clk, new_free, new_camp

    # step < 0: despawns (stops at pop_n <= LEAVE_ABOVE = 4, clock stalls at 0)
    neg = -step
    cap_lost = max(0, pop_n - LEAVE_ABOVE)
    if cap_lost == 0:
        return 0, 0, max(0, clk - neg * ticks), free_room, camp_free
    first_ticks = 1 if clk <= 0 else (clk + neg - 1) // neg
    if first_ticks > ticks:
        return 0, 0, clk - neg * ticks, free_room, camp_free
    rem_ticks = ticks - first_ticks
    cycle_ticks = (PEASANT_CLOCK_CYCLE + neg - 1) // neg
    extra = rem_ticks // cycle_ticks
    potential = 1 + extra
    if potential <= cap_lost:
        lost = potential
        leftover = rem_ticks - extra * cycle_ticks
        new_clk = PEASANT_CLOCK_RESET - leftover * neg
    else:
        lost = cap_lost
        used = first_ticks + (cap_lost - 1) * cycle_ticks
        leftover = ticks - used
        new_clk = max(0, PEASANT_CLOCK_RESET - leftover * neg)
    new_free = None if free_room is None else free_room + lost
    new_camp = None if camp_free is None else min(CAMPFIRE_LIMIT, camp_free + lost)
    return 0, lost, new_clk, new_free, new_camp


def forecast_peasant_arrivals(
    popularity: float,
    ticks: int = WEEK_TICKS,
    *,
    rules=None,
    peasant_clock: int = PEASANT_CLOCK_RESET,
    housing_free: int | None = None,
    campfire_peasants: int | None = None,
    population: int = 20,
) -> dict:
    """Forecast peasant arrivals/despawns over `ticks` using OpenSHC's exact `2000 -> 4000` cycle.

    `popularity` may be passed in UI points (`0..100`) or hundredths (`> 100`, up to `10000`).
    Distinguishes `ticks_to_next_arrival` (from `peasant_clock` to `4000`) from steady-state
    `ticks_per_arrival` (from `2000` reset to `4000`), and respects both housing and the 24-peasant
    campfire cap.
    """
    active = VANILLA if rules is None else rules
    pgr = active.peasant_clock_skirmish
    pop_h = int(round(popularity)) if popularity > 100 else int(round(popularity * HUNDREDTHS))
    band = max(0, min(len(pgr) - 1, pop_h // 500))
    step = pgr[band]
    init_clk = max(0, min(PEASANT_CLOCK_MAX, int(peasant_clock)))
    free_room = None if housing_free is None else max(0, int(housing_free))
    camp_free = (
        None
        if campfire_peasants is None
        else max(0, CAMPFIRE_LIMIT - max(0, int(campfire_peasants)))
    )
    gained, lost, end_clk, _, _ = _step_peasant_clock(
        init_clk, step, max(0, int(ticks)), max(0, int(population)), free_room, camp_free
    )
    can_arrive = (
        step > 0 and (free_room is None or free_room > 0) and (camp_free is None or camp_free > 0)
    )
    ticks_next = (
        (1 if init_clk >= PEASANT_CLOCK_MAX else math.ceil((PEASANT_CLOCK_MAX - init_clk) / step))
        if can_arrive
        else None
    )
    ticks_steady = math.ceil(PEASANT_CLOCK_CYCLE / step) if step > 0 else None
    return {
        "step": step,
        "arrivals": gained,
        "despawns": lost,
        "end_clock": end_clk,
        "ticks_to_next_arrival": ticks_next,
        "ticks_per_arrival": ticks_steady,
    }


def solve_household_4week(
    population: int,
    current_pop: int,
    gold: int,
    food_available: float,
    working_inns: int,
    blessed_pct: int,
    fear_level: int,
    rules=None,
    *,
    food_types_eaten: int = 1,
    crowding: int = 100,
    has_church: bool = False,
    has_cathedral: bool = False,
    fair: bool = False,
    visible_event_delta: int = 0,
    food_inflow_per_week: float = 0.0,
    food_unit_price: float = 0.0,
    percent: int = HELD_FOOD_PERCENT,
    week_in_month: int = 0,
    income_acc: int = 0,
    bribe_acc: int = 0,
    growing: bool = True,
    housing_free: int | None = None,
    campfire_peasants: int | None = None,
    peasant_clock: int = PEASANT_CLOCK_RESET,
    arrival_value_gold: float = 0.0,
    min_end_pop: int | None = None,
    require_steady: bool = False,
    allow_bribes: bool = True,
    allowed_rations: tuple[int, ...] | None = None,
    weeks: int = 4,
) -> dict:
    """Simultaneous 4-week OpenSHC household solver in exact integer hundredths (Section 3.1).

    Enumerates all feasible `(ration, tax_level)` tuples over `weeks` (default 4) weekly
    boundaries following `OpenSHC/Game/GameStateStructures/processSingleTimeTick.cpp` order:
      1. Food withdrawal during the week (detecting granary outage prior to sample)
      2. `updateTaxing()` weekly accumulator + month-change integer settlement (`acc // 10`)
      3. `updatePopularity()` in integer hundredths (`0..10000`) using post-taxing cash
         (enforcing zero-gold bribe clamp, no-food / zero-pop branches, crowding, ale,
         religion, variety, fear, and visible events)
      4. `processPeasantSpawnAndDespawnCycle()` lookup `peasant_clock_skirmish[clamp(pop//500, 0, 20)]`

    Does not assume monotone tax tables. When no tuple meets the popularity floor, maximizes
    minimum popularity over the recovery horizon, then survival liquidity.
    """
    active = VANILLA if rules is None else rules
    pop_n = max(0, int(population))
    start_pop = max(0, min(10000, int(current_pop)))
    start_gold = max(0, int(gold))
    n_weeks = max(1, int(weeks))
    phase = int(week_in_month) % 4
    neutral = active.tax.neutral_level
    top_arrivals_pop = active.top_arrivals_popularity() * HUNDREDTHS
    pgr = active.peasant_clock_skirmish
    max_band = len(pgr) - 1

    ration_choices = (
        tuple(allowed_rations)
        if allowed_rations is not None
        else tuple(range(len(active.food.ration_pop)))
    )
    tax_choices = tuple(
        t for t in range(len(active.tax.pop_weekly)) if allow_bribes or t >= neutral
    )

    if min_end_pop is not None:
        floor_pop = max(0, min(10000, int(min_end_pop)))
    elif growing:
        floor_pop = (
            top_arrivals_pop if start_pop >= top_arrivals_pop else min(top_arrivals_pop, start_pop)
        )
    else:
        floor_pop = PEOPLE_STAY_FROM * HUNDREDTHS

    # Precompute loop invariants once across all `(ration, tax)` pairs (exact OpenSHC integer parity)
    ration_pop = active.food.ration_pop
    max_r = len(ration_pop) - 1
    ration_share = active.food.ration_share
    food_per_person = active.food.per_person
    food_clock = active.food.food_clock
    variety_pop = active.food.variety_pop
    max_v = len(variety_pop) - 1
    ftypes = int(food_types_eaten)
    tax_pop = active.tax.pop_weekly
    max_t = len(tax_pop) - 1
    tax_gold_x100 = active.tax.gold_x100
    max_tg = len(tax_gold_x100) - 1
    is_vanilla_tax = neutral == 3 and tax_gold_x100 == VANILLA.tax.gold_x100

    inns_clamped = max(0, int(working_inns))
    base_inv = (
        _PHYS.crowding_penalty_weekly(active, int(crowding))
        + (400 if fair else 0)
        + _PHYS.religion_popularity_weekly(
            active,
            max(0, min(100, int(blessed_pct))),
            bool(has_church),
            bool(has_cathedral),
        )
        + active.fear.pop_weekly[max(0, min(len(active.fear.pop_weekly) - 1, int(fear_level) + 5))]
        + int(visible_event_delta)
    )
    ale_cache: dict[int, int] = {}
    ale_pop_fn = _PHYS.ale_popularity_weekly

    inflow_w = max(0.0, float(food_inflow_per_week))
    food_price_f = float(food_unit_price)
    arrival_val_f = float(arrival_value_gold)
    init_inc = max(0, int(income_acc))
    init_bribe = max(0, int(bribe_acc))
    init_food = max(0.0, float(food_available))
    init_clk = max(0, min(PEASANT_CLOCK_MAX, int(peasant_clock)))
    if housing_free is not None:
        init_free_room: int | None = max(0, int(housing_free))
    elif not growing or require_steady:
        init_free_room = 0
    else:
        init_free_room = None
    init_camp_free: int | None = (
        None
        if campfire_peasants is None
        else max(0, CAMPFIRE_LIMIT - max(0, int(campfire_peasants)))
    )
    settle_week_flags = tuple((phase + w) % 4 == 3 for w in range(n_weeks))

    # Precompute tax-level lookup tuples once across all ration choices
    tax_specs = []
    for t in tax_choices:
        t_clamped = max(0, min(max_t, t))
        tp_pos = tax_pop[t_clamped]
        tp_zero = tax_pop[neutral] if t_clamped < neutral else tp_pos
        if tax_gold_x100:
            t_glvl = max(0, min(max_tg, int(t)))
            t_rate = abs(int(tax_gold_x100[t_glvl]))
        else:
            t_glvl = neutral
            t_rate = 0
        tax_specs.append((t, tp_pos, tp_zero, t_glvl, t_rate))

    candidates: list[dict] = []
    for r in ration_choices:
        r_idx = max(0, min(max_r, int(r)))
        num, den = ration_share[r_idx]
        food_num = food_per_person * percent * num * MONTH_TICKS
        food_den = 100 * den * food_clock
        var_bonus = variety_pop[min(max_v, ftypes - 2)] if (r_idx > 0 and ftypes >= 2) else 0
        food_pop_has = ration_pop[r_idx] + var_bonus
        food_pop_none = ration_pop[0]
        food_pop_zero_has = ration_pop[-1] + var_bonus
        food_pop_zero_none = ration_pop[-1]

        for t, tp_pos, tp_zero, t_glvl, t_rate in tax_specs:
            sim_pop_n = pop_n
            sim_pop = start_pop
            sim_gold = start_gold
            sim_inc = init_inc
            sim_bribe = init_bribe
            food_stock = init_food
            total_eaten = 0.0
            outage_weeks = 0
            bribe_clamped_weeks = 0
            low_pop_reset_hit = False
            weekly_pops: list[int] = []
            weekly_deltas: list[int] = []
            weekly_steps: list[int] = []
            weekly_populations: list[int] = []
            clk = init_clk
            arrivals = 0
            despawns = 0
            free_room = init_free_room
            camp_free = init_camp_free

            for w in range(n_weeks):
                weekly_populations.append(sim_pop_n)
                # 1. Food flow & consumption during week w (using current updated population!)
                food_stock += inflow_w
                if r_idx > 0 and sim_pop_n > 0 and food_num > 0:
                    eaten_week = (sim_pop_n * food_num / food_den) / 4.0
                    if eaten_week > 0.0:
                        consumed = food_stock if food_stock < eaten_week else eaten_week
                        food_stock -= consumed
                        total_eaten += consumed
                has_food = food_stock > 1e-9
                if not has_food:
                    outage_weeks += 1

                # 2. updateTaxing() runs BEFORE updatePopularity() in processSingleTimeTick.cpp
                if sim_pop_n > 0 and tax_gold_x100:
                    if t_glvl > neutral:
                        if is_vanilla_tax:
                            sim_inc += ((t_glvl - 1) * sim_pop_n) // 2
                        else:
                            sim_inc += (t_rate * sim_pop_n) // 40
                    elif t_glvl < neutral and sim_gold > 0:
                        if is_vanilla_tax:
                            sim_bribe += ((5 - t_glvl) * sim_pop_n) // 2
                        else:
                            sim_bribe += (t_rate * sim_pop_n) // 40
                if settle_week_flags[w]:
                    sim_gold = sim_gold + (sim_inc // 10) - (sim_bribe // 10)
                    if sim_gold < 0:
                        sim_gold = 0
                    sim_inc = 0
                    sim_bribe = 0

                # 3. updatePopularity() in integer hundredths with post-taxing cash
                if t < neutral and sim_gold <= 0:
                    bribe_clamped_weeks += 1

                if sim_pop_n <= 3 and sim_pop < 5000:
                    # OpenSHC updatePopularity.cpp:42-46 low-population rescue reset
                    low_pop_reset_hit = True
                    new_pop = 7500
                    dp = new_pop - sim_pop
                else:
                    if sim_pop_n <= 0:
                        food_delta = food_pop_zero_has if has_food else food_pop_zero_none
                    elif has_food:
                        food_delta = food_pop_has
                    else:
                        food_delta = food_pop_none
                    tax_delta = tp_pos if sim_gold > 0 else tp_zero
                    ale_delta = ale_cache.get(sim_pop_n)
                    if ale_delta is None:
                        ale_delta = ale_pop_fn(active, inns_clamped, sim_pop_n)
                        ale_cache[sim_pop_n] = ale_delta
                    dp = base_inv + food_delta + tax_delta + ale_delta
                    new_pop = sim_pop + dp
                    if new_pop < 0:
                        new_pop = 0
                    elif new_pop > 10000:
                        new_pop = 10000

                sim_pop = new_pop
                weekly_pops.append(sim_pop)
                weekly_deltas.append(dp)

                # 4. processPeasantSpawnAndDespawnCycle() (exact 2000 -> 4000 OpenSHC reset cycle)
                band = sim_pop // 500
                if band < 0:
                    band = 0
                elif band > max_band:
                    band = max_band
                step = pgr[band]
                weekly_steps.append(step)
                gained, lost, clk, free_room, camp_free = _step_peasant_clock(
                    clk, step, WEEK_TICKS, sim_pop_n, free_room, camp_free
                )
                if gained:
                    arrivals += gained
                    sim_pop_n += gained
                elif lost:
                    despawns += lost
                    sim_pop_n -= lost

            min_pop_seen = min(weekly_pops)
            min_delta_seen = min(weekly_deltas)
            cash_delta = sim_gold - start_gold
            net_pop_change = arrivals - despawns
            net_value = cash_delta - total_eaten * food_price_f + net_pop_change * arrival_val_f
            next_step = weekly_steps[0]
            can_arrive_next = (
                next_step > 0
                and (init_free_room is None or init_free_room > 0)
                and (init_camp_free is None or init_camp_free > 0)
            )
            ticks_next = (
                (
                    1
                    if init_clk >= PEASANT_CLOCK_MAX
                    else math.ceil((PEASANT_CLOCK_MAX - init_clk) / next_step)
                )
                if can_arrive_next
                else None
            )
            ticks_steady = math.ceil(PEASANT_CLOCK_CYCLE / next_step) if next_step > 0 else None

            # Feasibility check (never plan to collapse into the <=3 pop reset exception)
            if low_pop_reset_hit and start_pop >= 5000:
                is_feasible = False
            elif require_steady:
                is_feasible = min_delta_seen >= 0 and min_pop_seen >= floor_pop
            elif min_end_pop is not None:
                is_feasible = min_pop_seen >= floor_pop and sim_pop >= floor_pop
            elif growing and start_pop < top_arrivals_pop:
                is_feasible = sim_pop > start_pop and min_pop_seen >= min(start_pop, floor_pop)
            else:
                is_feasible = min_pop_seen >= floor_pop

            candidates.append(
                {
                    "rations": r_idx,
                    "tax_level": t,
                    "feasible": is_feasible,
                    "end_pop": sim_pop,
                    "min_pop": min_pop_seen,
                    "min_weekly_delta": min_delta_seen,
                    "weekly_pops": tuple(weekly_pops),
                    "weekly_deltas": tuple(weekly_deltas),
                    "weekly_populations": tuple(weekly_populations),
                    "end_population": sim_pop_n,
                    "final_gold": sim_gold,
                    "cash_delta": cash_delta,
                    "pending_income_acc": sim_inc,
                    "pending_bribe_acc": sim_bribe,
                    "food_consumed": round(total_eaten, 4),
                    "food_remaining": round(food_stock, 4),
                    "food_outage_weeks": outage_weeks,
                    "bribe_clamped_weeks": bribe_clamped_weeks,
                    "low_pop_reset_hit": low_pop_reset_hit,
                    "next_arrival_step": next_step,
                    "final_arrival_step": weekly_steps[-1],
                    "ticks_to_next_arrival": ticks_next,
                    "ticks_per_arrival": ticks_steady,
                    "projected_arrivals": arrivals,
                    "projected_despawns": despawns,
                    "net_population_change": net_pop_change,
                    "net_value": round(net_value, 4),
                }
            )

    feasible = [c for c in candidates if c["feasible"]]
    climbing = (
        growing and start_pop < top_arrivals_pop and min_end_pop is None and not require_steady
    )
    if feasible:
        if climbing:
            feasible.sort(
                key=lambda c: (
                    c["end_pop"] >= top_arrivals_pop,
                    c["end_pop"],
                    c["net_value"],
                    c["bribe_clamped_weeks"] == 0,
                    c["min_pop"],
                    -c["food_consumed"],
                ),
                reverse=True,
            )
        else:
            feasible.sort(
                key=lambda c: (
                    c["net_value"],
                    c["bribe_clamped_weeks"] == 0,
                    c["end_pop"],
                    c["min_pop"],
                    -c["food_consumed"],
                    c["tax_level"],
                ),
                reverse=True,
            )
        best = feasible[0]
    else:
        # Recovery fallback (Section 3.1): maximize min popularity over recovery horizon, then liquidity
        candidates.sort(
            key=lambda c: (
                c["min_pop"],
                c["end_pop"],
                c["final_gold"],
                c["bribe_clamped_weeks"] == 0,
                c["rations"],
            ),
            reverse=True,
        )
        best = candidates[0]

    return {
        **best,
        "candidates_evaluated": len(candidates),
        "feasible_count": len(feasible),
        "candidates": tuple(feasible if feasible else candidates),
    }


# ---------------------------------------------------------------------------
# Balance-Agnostic Next-Workplace Distance Valuation (`value_by_way`)
# & Canonical Balance-Qualified Prior Keying (`canonical_prior_key`)
# ---------------------------------------------------------------------------

_WORKSHOP_WARE_SET = frozenset(_PHYS.WORKSHOP_CRAFT_TICKS.keys())
_WARE_DEFAULT_CHAIN_CODES = {
    _SCHEMA.RT_WOOD: (works.HUT,),
    _SCHEMA.RT_APPLE: (works.APPLE_FARM,),
    _SCHEMA.RT_CHEESE: (works.DAIRY_FARM,),
    _SCHEMA.RT_MEAT: (works.HUNTER,),
    _SCHEMA.RT_PITCH: (works.PITCH_RIG,),
    _SCHEMA.RT_IRON: (works.IRON_MINE,),
    _SCHEMA.RT_STONE: (works.QUARRY, works.OX_TETHER),
    _SCHEMA.RT_BREAD: (works.WHEAT_FARM, works.MILL, works.BAKERY),
    _SCHEMA.RT_ALE: (works.HOP_FARM, works.BREWERY),
    _SCHEMA.RT_BOW: (works.FLETCHER,),
    _SCHEMA.RT_CROSSBOW: (works.FLETCHER,),
    _SCHEMA.RT_SPEAR: (works.POLETURNER,),
    _SCHEMA.RT_PIKE: (works.POLETURNER,),
    _SCHEMA.RT_MACE: (works.BLACKSMITH,),
    _SCHEMA.RT_SWORD: (works.BLACKSMITH,),
    _SCHEMA.RT_LEATHERARMOR: (works.TANNER,),
    _SCHEMA.RT_IRONARMOR: (works.ARMOURER,),
}


def _material_opportunity_price(rules, ware: int, buy_prices=None) -> float:
    """Resolve live gold value of a material unit from explicit `buy_prices` or `rules`."""
    if buy_prices and ware in buy_prices and buy_prices[ware]:
        return float(buy_prices[ware])
    bp = rules.buy_unit_price(ware)
    if bp > 0:
        return float(bp)
    sp = rules.sell_unit_price(ware)
    return float(sp) if sp > 0 else 0.0


def _building_gold_cost(code: str, rules, buy_prices=None) -> float:
    w, st, ir, pi, g = rules.building_cost(code)
    return (
        float(g)
        + float(w) * _material_opportunity_price(rules, _SCHEMA.RT_WOOD, buy_prices)
        + float(st) * _material_opportunity_price(rules, _SCHEMA.RT_STONE, buy_prices)
        + float(ir) * _material_opportunity_price(rules, _SCHEMA.RT_IRON, buy_prices)
        + float(pi) * _material_opportunity_price(rules, _SCHEMA.RT_PITCH, buy_prices)
    )


def marginal_chain_value(
    ware,
    way: float,
    rules=None,
    *,
    sell_price: float | None = None,
    buy_prices=None,
    fear_level: int = 0,
    skirmish: bool = True,
    payback_months: float = PAYBACK_MONTHS,
    delivered: float = 1.0,
    include_build_cost: bool = True,
    secondary_way: float | None = None,
) -> dict:
    """Balance-agnostic expected marginal gold/worker/month at the next placement distance `way`.

    Generalizes upstream `by_its_way` across ALL Vanilla 1.41 and modded/Ascension chains
    (wood, stone, iron, pitch, apple, dairy, meat, hops/ale, wheat/bread, and all weapon/armor
    workshops) directly from OpenSHC physics (`openshc_physics`) and live `rules` prices,
    building costs, skirmish bonuses, and fear modifiers.
    """
    active = VANILLA if rules is None else rules
    ware_id = _PHYS._resolve_chain_ware(ware)
    d = max(1.0, float(way))
    d2 = max(1.0, float(secondary_way)) if secondary_way is not None else min(d, 10.0)
    months = max(0.5, float(payback_months))
    horizon_ticks = months * float(MONTH_TICKS)
    obs_mult = max(0.0, float(delivered))

    price = float(sell_price) if sell_price is not None else float(active.sell_unit_price(ware_id))
    scale = (
        1.0
        if fear_level <= 0
        else _PHYS.fear_throughput_multiplier(active, ware_id, fear_level, skirmish)
    )
    deliv = _PHYS.effective_delivery(active, ware_id, fear_level, skirmish)

    workers = 1.0
    begins_ticks = 0.0
    gross_per_worker = 0.0
    build_cost_gold = 0.0

    if price > 0.0:
        if ware_id == _SCHEMA.RT_WOOD:
            cycle = _PHYS.WOOD_WORK_TICKS + _PHYS.WOOD_TILE_TICKS * d
            pieces = deliv * MONTH_TICKS / cycle * scale
            begins_ticks = cycle * 0.5
            gross_per_worker = pieces * price
            build_cost_gold = _building_gold_cost(works.HUT, active, buy_prices)
        elif ware_id == _SCHEMA.RT_APPLE:
            cycle = _PHYS.APPLE_WORK_TICKS + _PHYS.APPLE_TILE_TICKS * d
            pieces = deliv * MONTH_TICKS / cycle * scale
            # Apple trees ripen in 1,000 ticks before first harvest arrives (`tactics_rules.json`)
            begins_ticks = 1000.0 + _PHYS.APPLE_TILE_TICKS * d
            gross_per_worker = pieces * price
            build_cost_gold = _building_gold_cost(works.APPLE_FARM, active, buy_prices)
        elif ware_id == _SCHEMA.RT_CHEESE:
            cycle = _PHYS.DAIRY_WORK_TICKS + _PHYS.DAIRY_TILE_TICKS * d
            pieces = deliv * MONTH_TICKS / cycle * scale
            begins_ticks = cycle
            gross_per_worker = pieces * price
            build_cost_gold = _building_gold_cost(works.DAIRY_FARM, active, buy_prices)
        elif ware_id == _SCHEMA.RT_MEAT:
            cycle = _PHYS.HUNTER_WORK_TICKS + _PHYS.HUNTER_TILE_TICKS * d
            pieces = deliv * MONTH_TICKS / cycle * scale
            begins_ticks = cycle
            gross_per_worker = pieces * price
            build_cost_gold = _building_gold_cost(works.HUNTER, active, buy_prices)
        elif ware_id == _SCHEMA.RT_PITCH:
            cycle = _PHYS.PITCH_WORK_TICKS + _PHYS.PITCH_TILE_TICKS * d
            pieces = deliv * MONTH_TICKS / cycle * scale
            begins_ticks = cycle
            gross_per_worker = pieces * price
            build_cost_gold = _building_gold_cost(works.PITCH_RIG, active, buy_prices)
        elif ware_id == _SCHEMA.RT_IRON:
            workers = 2.0
            dig_ticks = (
                2.0 * _PHYS.IRON_DIG_TICKS if active.iron_double_pickup else _PHYS.IRON_DIG_TICKS
            )
            trip_ticks = max(dig_ticks, _PHYS.IRON_CARRIER_BASE_TICKS + _PHYS.IRON_TILE_TICKS * d)
            pieces_mine = deliv * MONTH_TICKS / trip_ticks * scale
            begins_ticks = trip_ticks
            gross_per_worker = (pieces_mine * price) / workers
            build_cost_gold = _building_gold_cost(works.IRON_MINE, active, buy_prices)
        elif ware_id == _SCHEMA.RT_STONE:
            oxen_req = _PHYS.quarry_ox_ratio(d, active, fear_level, skirmish)
            workers = 3.0 + oxen_req
            cut_month = _PHYS.quarry_stone_output(active, fear_level, skirmish)
            stone_month = _PHYS.quarry_delivered_stone_per_month(
                cut_month, active, fear_level, skirmish, raw_per_ox=8
            )
            begins_ticks = _PHYS.OX_LOAD_BASE_TICKS + _PHYS.OX_TILE_TICKS * d
            gross_per_worker = (stone_month * price) / workers
            build_cost_gold = _building_gold_cost(
                works.QUARRY, active, buy_prices
            ) + oxen_req * _building_gold_cost(works.OX_TETHER, active, buy_prices)
        elif ware_id == _SCHEMA.RT_BREAD:
            wheat_cycle = _PHYS.WHEAT_WORK_TICKS + _PHYS.WHEAT_TILE_TICKS * d
            wheat_out = (
                _PHYS.effective_delivery(active, _SCHEMA.RT_WHEAT, fear_level, skirmish)
                * MONTH_TICKS
                / wheat_cycle
            )
            mill_out = _PHYS.mill_mutex_flour_cap(active, fear_level, d2, skirmish)
            baker_cycle = _PHYS.BAKER_WORK_TICKS + _PHYS.BAKER_TILE_TICKS * d2
            baker_cycles = MONTH_TICKS / baker_cycle
            workers_per_flour = (
                (1.0 / max(0.1, wheat_out))
                + (3.0 / max(0.1, mill_out))
                + (1.0 / max(0.1, baker_cycles))
            )
            workers = workers_per_flour
            bread_per_worker = (deliv / workers_per_flour) * scale
            begins_ticks = wheat_cycle + baker_cycle
            gross_per_worker = bread_per_worker * price
            build_cost_gold = (
                (1.0 / max(0.1, wheat_out))
                * _building_gold_cost(works.WHEAT_FARM, active, buy_prices)
                + (1.0 / max(0.1, mill_out)) * _building_gold_cost(works.MILL, active, buy_prices)
                + (1.0 / max(0.1, baker_cycles))
                * _building_gold_cost(works.BAKERY, active, buy_prices)
            )
        elif ware_id == _SCHEMA.RT_ALE:
            hops_cycle = _PHYS.HOPS_WORK_TICKS + _PHYS.HOPS_TILE_TICKS * d
            hops_out = (
                _PHYS.effective_delivery(active, _SCHEMA.RT_HOPS, fear_level, skirmish)
                * MONTH_TICKS
                / hops_cycle
            )
            brew_cycle = _PHYS.BREWER_WORK_TICKS + _PHYS.BREWER_TILE_TICKS * d2
            brew_cycles = MONTH_TICKS / brew_cycle
            workers_per_hop = (1.0 / max(0.1, hops_out)) + (1.0 / max(0.1, brew_cycles))
            workers = workers_per_hop
            ale_per_worker = (deliv / workers_per_hop) * scale
            begins_ticks = hops_cycle + brew_cycle
            gross_per_worker = ale_per_worker * price
            build_cost_gold = (1.0 / max(0.1, hops_out)) * _building_gold_cost(
                works.HOP_FARM, active, buy_prices
            ) + (1.0 / max(0.1, brew_cycles)) * _building_gold_cost(
                works.BREWERY, active, buy_prices
            )
        elif ware_id in _WORKSHOP_WARE_SET:
            craft = _PHYS.WORKSHOP_CRAFT_TICKS[ware_id]
            w_in = _PHYS.WORKSHOP_WOOD_INPUT.get(ware_id, 0)
            i_in = _PHYS.WORKSHOP_IRON_INPUT.get(ware_id, 0)
            inputs = w_in + i_in + (1 if ware_id == _SCHEMA.RT_LEATHERARMOR else 0)
            armoury_d = float(secondary_way) if secondary_way is not None else d
            round_t = (
                craft
                + inputs * (2.0 * d * _PHYS.WORKSHOP_TILE_TICKS + _PHYS.WORKSHOP_LOAD_TICKS)
                + 2.0 * armoury_d * _PHYS.WORKSHOP_TILE_TICKS
                + _PHYS.WORKSHOP_DEPOSIT_TICKS
            )
            cow_cost = 0.0
            if ware_id == _SCHEMA.RT_LEATHERARMOR:
                cheese_deliv = _PHYS.effective_delivery(
                    active, _SCHEMA.RT_CHEESE, fear_level, skirmish
                )
                cow_cost = (
                    2.5 * cheese_deliv / max(1, active.leather_per_cow)
                ) * active.sell_unit_price(_SCHEMA.RT_CHEESE)
            wood_in_price = _material_opportunity_price(active, _SCHEMA.RT_WOOD, buy_prices)
            iron_in_price = (
                float(buy_prices[_SCHEMA.RT_IRON])
                if (buy_prices and buy_prices.get(_SCHEMA.RT_IRON))
                else float(active.sell_unit_price(_SCHEMA.RT_IRON))
            )
            net_round = deliv * price - w_in * wood_in_price - i_in * iron_in_price - cow_cost
            begins_ticks = round_t
            gross_per_worker = max(0.0, (net_round * MONTH_TICKS / round_t) * scale)
            codes = _WARE_DEFAULT_CHAIN_CODES.get(ware_id, ())
            build_cost_gold = sum(_building_gold_cost(c, active, buy_prices) for c in codes)

    # Ramp-up window over `payback_months` (nothing arrives before `begins_ticks`)
    active_frac = max(0.0, min(1.0, (horizon_ticks - begins_ticks) / horizon_ticks))
    gross_adj = max(0.0, gross_per_worker * active_frac * obs_mult)
    amortized_cost = (
        (build_cost_gold / (max(1e-6, workers) * months)) if include_build_cost else 0.0
    )
    net_val = max(0.0, gross_adj - amortized_cost) if include_build_cost else gross_adj
    return {
        "ware": ware_id,
        "way": d,
        "gross_gold_per_worker_month": round(gross_adj, 4),
        "amortized_build_cost_per_worker_month": round(amortized_cost, 4),
        "net_gold_per_worker_month": round(net_val, 4),
        "build_cost_gold": round(build_cost_gold, 2),
        "workers": round(workers, 4),
        "payback_months": months,
        "effective_delivery": round(deliv, 4),
        "active_horizon_fraction": round(active_frac, 4),
    }


def value_by_way(
    ware,
    way: float,
    rules=None,
    *,
    sell_price: float | None = None,
    buy_prices=None,
    fear_level: int = 0,
    skirmish: bool = True,
    payback_months: float = PAYBACK_MONTHS,
    delivered: float = 1.0,
    include_build_cost: bool = False,
    secondary_way: float | None = None,
) -> float:
    """Return expected marginal gold/worker/month at candidate placement distance `way`."""
    res = marginal_chain_value(
        ware,
        way,
        rules=rules,
        sell_price=sell_price,
        buy_prices=buy_prices,
        fear_level=fear_level,
        skirmish=skirmish,
        payback_months=payback_months,
        delivered=delivered,
        include_build_cost=include_build_cost,
        secondary_way=secondary_way,
    )
    return (
        float(res["net_gold_per_worker_month"])
        if include_build_cost
        else float(res["gross_gold_per_worker_month"])
    )


def canonical_prior_key(
    rules=None,
    instance_name: str | None = None,
    exe_bytes: int | str | None = None,
) -> str:
    """Resolve a canonical balance-qualified prior key isolating Vanilla from modded balances.

    Guarantees:
    - All Vanilla 1.41 instances (`hillclimb-vanilla:8376320`, `steam:8376320`,
      `vanilla:8383664`, `vanilla:8376320`) under Vanilla rules resolve identically to
      `"vanilla:<vanilla_balance_fp>"`.
    - Modded/Ascension rulesets resolve to `"ascension:<balance_fp>"` (or `"mod:<balance_fp>"`)
      even when launched on the identical 8,376,320-byte Steam executable — strictly preventing
      Vanilla priors from contaminating Ascension or vice versa!
    """
    parsed_inst = (instance_name or "").strip()
    if ":" in parsed_inst and exe_bytes is None:
        left, right = parsed_inst.split(":", 1)
        parsed_inst = left.strip()
        if right.strip().isdigit():
            exe_bytes = int(right.strip())
    inst_lower = parsed_inst.lower()

    if rules is None:
        # Fail-closed when unprobed instance name explicitly denotes Ascension/modded play
        if "ascension" in inst_lower:
            return "ascension:unprobed"
        return f"vanilla:{_VANILLA_BALANCE_FP}"

    bal_fp = _CORPUS.balance_fingerprint(rules)
    if bal_fp == _VANILLA_BALANCE_FP:
        return f"vanilla:{_VANILLA_BALANCE_FP}"

    rules_name = str(getattr(rules, "name", "") or "").strip().lower()
    if "ascension" in rules_name or "ascension" in inst_lower:
        return f"ascension:{bal_fp}"
    return f"mod:{bal_fp}"


def prior_key_aliases(
    rules=None,
    instance_name: str | None = None,
    exe_bytes: int | str | None = None,
) -> tuple[str, ...]:
    """Return ordered canonical + legacy prior keys accepted for `(rules, instance_name, exe_bytes)`.

    Vanilla resolves canonical `"vanilla:<fp>"` PLUS legacy `worths.json` keys
    (`"vanilla:8383664"`, `"vanilla:8376320"`, `"vanilla"`). Ascension/modded balances ONLY
    accept their exact balance-qualified key (never Vanilla legacy aliases!).
    """
    key = canonical_prior_key(rules, instance_name=instance_name, exe_bytes=exe_bytes)
    if key == f"vanilla:{_VANILLA_BALANCE_FP}":
        aliases = [key, *VANILLA_LEGACY_PRIOR_KEYS]
        if instance_name:
            raw = str(instance_name).strip()
            if raw not in aliases:
                aliases.append(raw)
            if exe_bytes is not None and ":" not in raw:
                combo = f"{raw}:{exe_bytes}"
                if combo not in aliases:
                    aliases.append(combo)
        return tuple(aliases)
    return (key,)


def resolve_prior_entry(
    measured_entries,
    rules=None,
    *,
    instance_name: str | None = None,
    exe_bytes: int | str | None = None,
) -> dict[int, float]:
    """Resolve `{ware_id: gold_per_worker_month}` from `worths.json` `measured` entries.

    `measured_entries` may be a list of entry dicts or a top-level `{"measured": [...]}` dict.
    Strictly isolates Ascension/modded rules from Vanilla priors while unifying all Vanilla
    instance/exe aliases (`hillclimb-vanilla:8376320`, `steam:8376320`, `vanilla:8383664`).
    """
    if isinstance(measured_entries, dict):
        entries = measured_entries.get("measured") or ()
    else:
        entries = measured_entries or ()
    accepted = set(prior_key_aliases(rules, instance_name=instance_name, exe_bytes=exe_bytes))
    bal_fp = _CORPUS.balance_fingerprint(VANILLA if rules is None else rules)
    is_vanilla = canonical_prior_key(rules, instance_name=instance_name, exe_bytes=exe_bytes) == (
        f"vanilla:{_VANILLA_BALANCE_FP}"
    )
    wares_by_name = {name: ware for ware, name in works.ALL_NAMES.items()}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        entry_keys = {entry.get("game"), *(entry.get("same_code") or ())}
        entry_fp = entry.get("balance_fingerprint")
        matched = bool(entry_keys & accepted) or (
            entry_fp is not None
            and str(entry_fp) == bal_fp
            and (not is_vanilla or "vanilla" in str(entry.get("game", "")).lower())
        )
        if not matched:
            continue
        worth_map = entry.get("worth") or {}
        return {
            wares_by_name[name]: float(val)
            for name, val in worth_map.items()
            if name in wares_by_name
        }
    return {}
