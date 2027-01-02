"""SamurAI's army: whom to recruit, and what her fighters do.

Nothing here happens without a purpose: she recruits only for a need that is open, and every order has its reason, also the one
to wait for the others (Daniel asked for both on 12.11. and 24.12.2026). And nothing rests on a guess: every number below is
counted from the picture of situation.read - who stands where.

WHAT THEY GO AT is one reckoning (aims.py): his lord, his houses, this enemy or the other one, now or with more men - whatever
brings most for the time it takes. Until 26.12.2026 rules with fixed numbers stood here: against a lord not before a tick, not
with fewer than 24 swordsmen, the first strike before another tick, and a word in her selection file that she only defends and
raids. Daniel had them taken out that evening: what she goes at is hers to find, and no wall of rules is to grow here again.
One rule stays, because it is his: her own lord does not go at another lord unless he surely wins (_lord,
src/selfaware/execution/lordschutz.py).

WHOM SHE RECRUITS (needs), the most urgent first:
  defence     swordsmen against the army of an enemy that COMES AT HER: his fighters who have left his castle and to
              whom her keep is the nearest of all keeps (situation.py) - as many as win against them beside her
              shooters, by the reckoning of a fight; of several armies the one that takes most of hers. Only her
              men at her keep count for it. An army that stands at its castle, has just set off or goes at another
              castle she does not answer with men who stand idle: when both of her places answered the Snake's
              whole army head for head, their start gold was gone by tick 3000 (team probe 15, 25.12.2026), and
              when every host that walked out made the other place recruit, 79 of 91 swordsmen were recruited
              so (team probe 27). An army that comes gives her the time: recruits show after 32 to 64 ticks.
              The gold for it lies ready (watch_chest).
              The slaves of an enemy at her buildings are answered too, a melee unit for each: both of her places
              lost apple farms to the other's torches all through team probe 18, and nobody went for the slaves
  lord_guard  swordsmen beside her lord: so many that the assassins an enemy can have are too few to bring him down
              (guard.py). Against who sends none it is nobody
  raid        slaves, six at a time, from the peasants no work waits for (SPARE) - while a squad more is reckoned to
              cost an enemy more than the slaves are worth (raid.py). With so many peasants free it is gold her assassins
              wait for, and six slaves cost half of one
  strike      assassins: as many as the reckoning of what to go at next wants to have at home (strike.py, offer). When each of
              them brings more for a tick than a workplace does they take the peasants her workplaces wait for (first). And
              where only a moat keeps them from him, when these are there, the slaves who open his castle for them (sappers.py)
  escort      archers who go along when her assassins tear houses down, beyond the guard: as many as would have brought their
              price already (escort.py, Missed). Before the assassins when a piece of gold brings more in them
A need that is open takes the peasants at her fire before a new workplace does (her starter, run.py): in team probe 14
her workplaces took every peasant, and Daniel's ally stood without one swordsman until tick 7028 with 2764 gold.

WHAT HER FIGHTERS DO (Council.decide) - several things at once, each with as many units as it takes (Daniel asked on 19.10.
that not everybody defends what a few can, and on 25.12.2026 that nobody is drawn off an attack without need):
  defend   enemy fighters at her keep: while her lord holds against them, each gets the men who lose least against him and
           the others keep to what they do (_answer); when he is threatened, everybody at home goes at them (_spread).
           Against slaves alone a man for each
  sortie   enemy fighters at her buildings away from her keep, or shooters who reach her keep from beyond her
           radius, while nobody stands at her keep: as many of her men as win against everybody there, and her
           shooters to where they reach them (_sortie). Never to meet an army that is on its way to her keep
  help     enemy fighters at an ally's keep: as many of her melee units at home as he is short of - by the reckoning of a
           fight beside his own fighters there. An ally who holds his own gets nobody
  strike   her assassins gather out of everybody's sight before his castle and go in together: all of them at his lord, or
           one wave after the other at his houses. When his lord has fallen they go on to the next enemy (strike.py). Where
           his moat has no way over it slaves fill in a lane of it first (sappers.py)
  raid     her slaves go in squads and light the houses of an enemy: those that cost him most for the danger of
           their real way there (raid.py). They may fall on it
  guard    everybody else, at home; the swordsmen her lord needs stand right beside him and go nowhere else

An order is given once. A walking unit that gets its order again starts anew and never arrives (altbestand 3, L152), so
the council remembers each unit's last order and names a unit only when its order changes. An order that could not be
handed to the game is taken back with forget(), and the next picture brings it again.

A unit that fought on its way does not walk on by itself (measured 24.12.2026, team probe 4), so a unit that stands
with nothing to do, short of what it was sent for, gets its order again - once for the tile it stands at. A unit that
is to guard at home is in its place anywhere around her keep: on place 2 the game moved her gathered men off their
tile again and again, and she sent each of them back up to eight times (the second checker's P6, team probe 13).

An enemy her men were sent at and did not get to - an archer on a wall, a unit behind water - goes out of her
reckoning while he stands there: her men take the next one.

Rule "defend" is the catalog's mil.lord_first (Daniel 24.11.2026: her lord before everything else): whatever a threat at her
keep takes comes first.

A council belongs to one match as it stands. After a load or in a new match a new one is needed.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import bisect
import collections
import collections.abc
import dataclasses
import functools
import importlib.util
import math
import os
import statistics
import sys
import typing
import weakref


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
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
        sys.modules.pop(key, None)
        raise
    return module


battle = _beside("battle")
diplomacy = _beside("diplomacy")
escort = _beside("escort")
fortress = _beside("fortress")
guard = _beside("guard")
lookout = _beside("lookout")
raid = _beside("raid")
riders = _beside("riders")
situation = _beside("situation")
strike = _beside("strike")
units = _beside("units")
watch = _beside("watch")
weave = _beside("weave")
FIGHT = battle.numbers()  # the game's own table of health and melee damage (ai/catalog/fight.json)

# Vanilla 1.41 projectile baselines against UT_A_ASSASSIN (73), matching ai/catalog/fight.json
# (`shots[by][vic] = damage_to(vic) / baseline`, paired with volley.py RATES).
_VANILLA_ARROW_BASELINE = 1500.0
_VANILLA_BOLT_BASELINE = 8000.0
_VANILLA_STONE_BASELINE = 500.0
_ARROW_SHOOTERS = (22, 70, 74)
_BOLT_SHOOTERS = (23,)
_STONE_SHOOTERS = (72,)
_VANILLA_BASE_MELEE = {
    1: 2,
    3: 20,
    5: 25,
    22: 10,
    23: 10,
    24: 20,
    25: 20,
    26: 75,
    27: 100,
    28: 80,
    29: 2,
    30: 2,
    37: 50,
    55: 150,
    70: 10,
    71: 10,
    72: 20,
    73: 80,
    74: 20,
    75: 100,
    76: 15,
}
# Verified OpenSHC DAT_UnitPropertiesDefinedData::UNIT_MOVEMENT_SPEED_ARRAY[80] (SHC 1.41 HD).
# In OpenSHC `updateUnits.cpp:558`, movement ticks per 1/8-tile step scale with (speed_level + 1).
_VANILLA_UNIT_SPEED = {
    5: 1,
    22: 1,
    23: 2,
    24: 1,
    25: 2,
    26: 1,
    27: 4,
    28: 1,
    29: 1,
    30: 1,
    33: 2,
    37: 2,
    39: 6,
    40: 1,
    41: 1,
    55: 2,
    58: 3,
    59: 3,
    60: 1,
    61: 1,
    70: 1,
    71: 1,
    72: 1,
    73: 1,
    74: 1,
    75: 3,
    76: 2,
    77: 5,
}
_FIGHT_RULES_CACHE = collections.OrderedDict()
_FIGHT_RULES_CACHE_MAX = 64
# Weakref-backed O(1) identity cache for immutable frozen rulesets (e.g. LiveRuleset, CombatRules)
# whose MappingProxyType fields are unhashable: maps id(rules) -> (weakref, id(FIGHT), table).
_FIGHT_RULES_OBJ_CACHE: dict[int, tuple[weakref.ref, int, dict]] = {}


def _mapping_attr(obj, *names):
    """Return a shallow dict copy of the first attribute on `obj` that is a non-empty Mapping."""
    for name in names:
        val = getattr(obj, name, None)
        if isinstance(val, collections.abc.Mapping) and val:
            return dict(val)
    return {}


def _extract_unit_combat_maps(rules):
    """Extract normalized unit combat override mappings from LiveRuleset, CombatRules, or duck-typed rules."""
    health = _mapping_attr(rules, "unit_health", "unit_hp")
    arrow = _mapping_attr(rules, "unit_arrow_damage", "arrow_damage")
    bolt = _mapping_attr(rules, "unit_xbow_damage", "unit_bolt_damage", "bolt_damage")
    stone = _mapping_attr(rules, "unit_stone_damage", "unit_sling_damage", "stone_damage")
    base_melee = _mapping_attr(rules, "unit_base_melee", "melee_damage")
    raw_melee_vs = _mapping_attr(rules, "unit_melee_vs")
    melee_vs = {
        int(att): dict(row)
        for att, row in raw_melee_vs.items()
        if isinstance(row, collections.abc.Mapping) and row
    }
    unit_range = _mapping_attr(rules, "unit_range", "unit_nominal_range")
    unit_speed = _mapping_attr(rules, "unit_speed_level", "unit_speeds", "unit_speed")
    unit_prices = _mapping_attr(rules, "unit_gold_cost", "unit_prices")

    units_map = getattr(rules, "units", None)
    if isinstance(units_map, collections.abc.Mapping):
        for raw_uid, spec in units_map.items():
            try:
                uid = int(raw_uid)
            except (TypeError, ValueError):
                continue
            get = (
                spec.get
                if isinstance(spec, collections.abc.Mapping)
                else lambda k, d=None, obj=spec: getattr(obj, k, d)
            )
            hp_val = get("health") if get("health") is not None else get("hp")
            if hp_val is not None and uid not in health:
                health[uid] = hp_val
            arr_val = get("arrow_damage") if get("arrow_damage") is not None else get("arrowDamage")
            if arr_val is not None and uid not in arrow:
                arrow[uid] = arr_val
            bolt_val = (
                get("bolt_damage")
                if get("bolt_damage") is not None
                else (get("xbow_damage") if get("xbow_damage") is not None else get("xbowDamage"))
            )
            if bolt_val is not None and uid not in bolt:
                bolt[uid] = bolt_val
            stone_val = (
                get("stone_damage")
                if get("stone_damage") is not None
                else (
                    get("sling_damage") if get("sling_damage") is not None else get("stoneDamage")
                )
            )
            if stone_val is not None and uid not in stone:
                stone[uid] = stone_val
            melee_val = (
                get("base_melee")
                if get("base_melee") is not None
                else (
                    get("melee_damage")
                    if get("melee_damage") is not None
                    else get("baseMeleeDamage")
                )
            )
            if melee_val is not None and uid not in base_melee:
                base_melee[uid] = melee_val
            m_vs = get("melee_vs") or get("meleeDamageVs")
            if isinstance(m_vs, collections.abc.Mapping) and uid not in melee_vs:
                melee_vs[uid] = {int(k): v for k, v in m_vs.items() if v is not None}
            rng_val = get("range") if get("range") is not None else get("nominal_range")
            if rng_val is not None and uid not in unit_range:
                unit_range[uid] = rng_val
            spd_val = (
                get("speed_level")
                if get("speed_level") is not None
                else (get("speedLevel") if get("speedLevel") is not None else get("speed"))
            )
            if spd_val is not None and uid not in unit_speed:
                unit_speed[uid] = spd_val
            gold_val = (
                get("gold_cost")
                if get("gold_cost") is not None
                else (get("goldCost") if get("goldCost") is not None else get("price"))
            )
            if gold_val is not None and uid not in unit_prices:
                unit_prices[uid] = gold_val

    def _clean(mapping):
        return tuple(sorted((int(k), int(v)) for k, v in mapping.items() if v is not None))

    clean_melee_vs = tuple(
        sorted(
            (int(att), tuple(sorted((int(d), int(v)) for d, v in row.items() if v is not None)))
            for att, row in melee_vs.items()
            if row
        )
    )
    raw_melee_matrix = getattr(rules, "unit_melee_matrix", None)
    if (
        isinstance(raw_melee_matrix, (tuple, list))
        and len(raw_melee_matrix) >= 80
        and all(isinstance(row, (tuple, list)) and len(row) >= 80 for row in raw_melee_matrix[:80])
    ):
        melee_matrix_t = tuple(
            tuple(int(raw_melee_matrix[att][vic]) for vic in range(80)) for att in range(80)
        )
    else:
        melee_matrix_t = None

    return (
        _clean(health),
        _clean(arrow),
        _clean(bolt),
        _clean(stone),
        _clean(base_melee),
        clean_melee_vs,
        _clean(unit_range),
        _clean(unit_speed),
        _clean(unit_prices),
        melee_matrix_t,
    )


def fight_for_rules(rules):
    """Return a cached `FIGHT`-compatible combat table for `rules`, never mutating global `FIGHT`.

    Returns global `FIGHT` directly when `rules is None`, Vanilla (`is_modded is False` or
    `provenance == "openshc_141_base"`), or when `rules` carries no combat stat or unit price overrides.
    For modded rulesets (e.g. UCP3 Ascension 1.2.0), uses an O(1) weakref-backed cache per
    immutable `LiveRuleset` instance so hot ticks never rebuild sorted stat mappings.
    """
    if rules is None:
        return FIGHT
    if getattr(rules, "is_modded", None) is False:
        return FIGHT
    if getattr(rules, "provenance", None) == "openshc_141_base":
        return FIGHT

    is_frozen = bool(getattr(getattr(rules, "__dataclass_params__", None), "frozen", False))
    fight_id = id(FIGHT)
    if is_frozen:
        rid = id(rules)
        obj_entry = _FIGHT_RULES_OBJ_CACHE.get(rid)
        if obj_entry is not None:
            ref, cached_fight_id, cached_table = obj_entry
            if ref() is rules and cached_fight_id == fight_id:
                return cached_table

    def _remember_obj(tbl):
        if is_frozen:
            rid = id(rules)
            try:
                ref = weakref.ref(rules, lambda _r, _id=rid: _FIGHT_RULES_OBJ_CACHE.pop(_id, None))
                _FIGHT_RULES_OBJ_CACHE[rid] = (ref, fight_id, tbl)
            except TypeError:
                pass
        return tbl

    is_combat_rules = hasattr(rules, "unit_bolt_damage") or hasattr(rules, "unit_sling_damage")
    field_prov = getattr(rules, "field_provenance", None) or {}
    base_melee_is_vanilla_prov = field_prov.get("unit_base_melee") == "openshc_141_base"
    extracted = _extract_unit_combat_maps(rules)
    (
        health_t,
        arrow_t,
        bolt_t,
        stone_t,
        base_melee_t,
        melee_vs_t,
        range_t,
        speed_t,
        prices_t,
        melee_matrix_t,
    ) = extracted
    effective_range_t = tuple(
        (k, v) for k, v in range_t if k in FIGHT["reach"] and FIGHT["reach"][k] != v
    )
    effective_prices_t = tuple((k, v) for k, v in prices_t if k in PRICE and PRICE[k] != v)
    if not any(
        (
            health_t,
            arrow_t,
            bolt_t,
            stone_t,
            base_melee_t,
            melee_vs_t,
            effective_range_t,
            speed_t,
            effective_prices_t,
            melee_matrix_t is not None,
        )
    ):
        return _remember_obj(FIGHT)

    cache_key = (fight_id, is_combat_rules, base_melee_is_vanilla_prov, extracted)
    cached = _FIGHT_RULES_CACHE.get(cache_key)
    if cached is not None:
        _FIGHT_RULES_CACHE.move_to_end(cache_key)
        return _remember_obj(cached)

    health = dict(FIGHT["health"])
    for uid, hp in health_t:
        health[uid] = hp

    base_melee_map = dict(base_melee_t)
    melee_vs_map = {att: dict(vs_items) for att, vs_items in melee_vs_t}
    melee = {att: dict(row) for att, row in FIGHT["melee"].items()}
    for uid in health:
        melee.setdefault(uid, {})
    if melee_matrix_t is not None:
        # Canonical 80x80 melee matrix is authoritative for ALL emitted attacker/defender pairs,
        # including every explicit attacker/defender override from `base_melee_map` and
        # `melee_vs_map` (e.g. Woodcutter `[3][73]`, Quarry/Hunter `[8][5]`, Fire Ballista
        # `[77][29]`) as well as matrix-only overrides!
        for att in base_melee_map:
            melee.setdefault(att, {})
        for att in melee_vs_map:
            melee.setdefault(att, {})
        all_vics = set(health)
        for row in melee.values():
            all_vics.update(row)
        for vs_row in melee_vs_map.values():
            all_vics.update(vs_row)
        for att in melee:
            if 0 <= att < len(melee_matrix_t):
                m_row = melee_matrix_t[att]
                row = melee[att]
                for vic in all_vics:
                    if 0 <= vic < len(m_row):
                        row[vic] = m_row[vic]
                    elif vic not in row:
                        row[vic] = base_melee_map.get(att, _VANILLA_BASE_MELEE.get(att, 0))
    else:
        # Never zero-fill newly introduced defenders: populate missing cells with the attacker's
        # live or Vanilla base melee value (falling back to positive FIGHT baseline if present).
        for att, row in melee.items():
            fallback = base_melee_map.get(att, _VANILLA_BASE_MELEE.get(att, 0))
            if fallback == 0 and att in FIGHT["melee"]:
                pos = [v for v in FIGHT["melee"][att].values() if v > 0]
                if pos:
                    fallback = min(pos)
            for uid in health:
                if uid not in row:
                    row[uid] = fallback

        for att, dmg in base_melee_t:
            # Preserve Vanilla FIGHT["melee"] per-target specials ONLY when an inherited CombatRules
            # table carries unmodified Vanilla base melee (`openshc_141_base` provenance or full
            # inherited base table with active melee_vs exceptions intact). Never skip explicitly
            # supplied base melee overrides!
            preserve_vanilla_row = (
                is_combat_rules
                and att in FIGHT["melee"]
                and dmg == _VANILLA_BASE_MELEE.get(att)
                and (
                    base_melee_is_vanilla_prov
                    or (att in melee_vs_map and len(base_melee_t) >= len(_VANILLA_BASE_MELEE))
                )
            )
            if preserve_vanilla_row:
                continue
            row = melee.setdefault(att, {})
            for vic in health:
                row[vic] = dmg

        for att, vs_items in melee_vs_t:
            default_dmg = base_melee_map.get(att, _VANILLA_BASE_MELEE.get(att, 0))
            row = melee.setdefault(att, {vic: default_dmg for vic in health})
            for vic, dmg in vs_items:
                row[vic] = dmg

    shots = {shooter: dict(row) for shooter, row in FIGHT["shots"].items()}
    for vic, dmg in arrow_t:
        scaled = round(dmg / _VANILLA_ARROW_BASELINE, 4)
        for shooter in _ARROW_SHOOTERS:
            if shooter in shots:
                shots[shooter][vic] = scaled
    for vic, dmg in bolt_t:
        scaled = round(dmg / _VANILLA_BOLT_BASELINE, 4)
        for shooter in _BOLT_SHOOTERS:
            if shooter in shots:
                shots[shooter][vic] = scaled
    for vic, dmg in stone_t:
        scaled = round(dmg / _VANILLA_STONE_BASELINE, 4)
        for shooter in _STONE_SHOOTERS:
            if shooter in shots:
                shots[shooter][vic] = scaled

    reach = dict(FIGHT["reach"])
    for shooter, rng in range_t:
        if shooter in reach:
            reach[shooter] = rng

    # Scale movement pace proportionally using OpenSHC `updateUnits.cpp:558` step interval (speed + 1)
    pace = dict(FIGHT["pace"])
    for uid, spd in speed_t:
        new_spd = max(0, int(spd))
        van_spd = max(0, int(_VANILLA_UNIT_SPEED.get(uid, 1)))
        if uid in pace:
            pace[uid] = round(pace[uid] * (new_spd + 1) / (van_spd + 1), 2)
        else:
            pace[uid] = round((new_spd + 1) * 8.0, 2)

    prices = dict(PRICE)
    for uid, cost in prices_t:
        if uid in prices or cost >= 0:
            prices[uid] = cost

    table = {
        "health": health,
        "melee": melee,
        "shots": shots,
        "reach": reach,
        "pace": pace,
        "prices": prices,
        "lords": dict(FIGHT["lords"]),
        "assassins": {},
    }

    while len(_FIGHT_RULES_CACHE) >= _FIGHT_RULES_CACHE_MAX:
        _FIGHT_RULES_CACHE.popitem(last=False)
    _FIGHT_RULES_CACHE[cache_key] = table
    return _remember_obj(table)


def _resolve_fight(s=None, fight=None):
    """Resolve the active combat table: explicit `fight` > `s["fight"]` > `s["rules"]` > `FIGHT`."""
    if fight is not None:
        return fight
    if s is not None:
        if s.get("fight") is not None:
            return s["fight"]
        if s.get("rules") is not None:
            return fight_for_rules(s["rules"])
    return FIGHT


POST_TYPE = 8  # source: VillageStudio/lib/gebaeude.json, "laufzeit" of BT_MERCENARYPOST
ARAB_ARCHER, ARAB_SWORDSMAN, SLAVE = 70, 75, 71  # source: altbestand 2, the unit table
SLINGER = 72  # source: OpenSHC UnitType.hpp UT_A_SLINGER (72)
HORSE_ARCHER = 74  # source: OpenSHC UnitType.hpp UT_A_HARCHER (74)
FIRE_THROWER = 76  # source: OpenSHC UnitType.hpp UT_A_FIRETHROWER (76)
ASSASSIN = strike.ASSASSIN

# Verified OpenSHC UnitType IDs (OpenSHC/Map/Units/UnitType.hpp & ai/facts.py).
# Strictly combat & siege units — ZERO civilians, traders, wildlife, or animals.
_CAMPAIGN_MELEE = frozenset(
    {
        24,  # UT_E_SPEAR
        25,  # UT_E_PIKE
        26,  # UT_E_MACE
        27,  # UT_E_SWORD
        28,  # UT_E_KNIGHT
        37,  # UT_E_MONK
        75,  # UT_A_SWORDSMAN
    }
)
_HARASS_MELEE_THREATS = frozenset(
    (*fortress.facts.MELEE_UNITS, fortress.facts.FIRE_THROWER, fortress.facts.LORD)
)
_CAMPAIGN_RANGED = frozenset(
    {
        22,  # UT_E_ARCHER
        23,  # UT_E_XBOW
        70,  # UT_A_ARCHER
        72,  # UT_A_SLINGER
        74,  # UT_A_HARCHER
        76,  # UT_A_FIRETHROWER
    }
)
_CAMPAIGN_SIEGE = frozenset(
    {
        39,  # UT_S_CATAPULT
        40,  # UT_S_TREBUCHET
        41,  # UT_S_MANGONEL
        58,  # UT_S_TOWER
        59,  # UT_S_BATTERINGRAM
        60,  # UT_S_SHIELD
        61,  # UT_S_BALLISTA
        77,  # UT_S_FBALLISTA
    }
)
_STATIONARY_SIEGE_ARTILLERY = frozenset(
    {40}
)  # UT_S_TREBUCHET (OpenSHC UpdateTrebuchet.cpp:582-605: cannot move!)
_MOBILE_SIEGE_ARTILLERY = frozenset({39})  # UT_S_CATAPULT (mobile artillery)
_SIEGE_ARTILLERY = _MOBILE_SIEGE_ARTILLERY | _STATIONARY_SIEGE_ARTILLERY
_MOBILE_SIEGE_RAM = frozenset({59})  # UT_S_BATTERINGRAM (42 is UT_TRADER!)
_MOBILE_SIEGE = _MOBILE_SIEGE_ARTILLERY | _MOBILE_SIEGE_RAM
_CAMPAIGN_ACTIVE_SIEGE = _SIEGE_ARTILLERY | _MOBILE_SIEGE_RAM
_DEFAULT_SIEGE_RANGE = {
    39: 75,  # UT_S_CATAPULT (OpenSHC UpdateCatapult.cpp:476 Vanilla=75 / Ascension=57)
    40: 85,  # UT_S_TREBUCHET (OpenSHC UpdateTrebuchet.cpp:365 Vanilla=85 / Ascension=68)
}
# Baseline kit value (gold + weapon/armor/horse equivalent) used for combat-power weighting
# when live prices omit European equipment costs.
_DEFAULT_COMBAT_COST = {
    22: 25.0,  # UT_E_ARCHER
    23: 60.0,  # UT_E_XBOW
    24: 18.0,  # UT_E_SPEAR
    25: 55.0,  # UT_E_PIKE
    26: 40.0,  # UT_E_MACE
    27: 75.0,  # UT_E_SWORD
    28: 90.0,  # UT_E_KNIGHT
    37: 25.0,  # UT_E_MONK
    39: 150.0,  # UT_S_CATAPULT
    40: 150.0,  # UT_S_TREBUCHET
    59: 150.0,  # UT_S_BATTERINGRAM
    70: 75.0,  # UT_A_ARCHER
    71: 5.0,  # UT_A_SLAVE
    72: 12.0,  # UT_A_SLINGER
    73: 60.0,  # UT_A_ASSASSIN
    74: 80.0,  # UT_A_HARCHER
    75: 80.0,  # UT_A_SWORDSMAN
    76: 100.0,  # UT_A_FIRETHROWER
}
_EURO_BARRACKS_KINDS = frozenset({22, 23, 24, 25, 26, 27, 28})
_SECONDARY_MOBILE_KINDS = frozenset({HORSE_ARCHER, 28, ARAB_ARCHER, 22})
_WORKER_KINDS = frozenset({1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21})
# Verified OpenSHC BuildingType.hpp: BT_GATEHOUSELARGE=45, BT_GATEHOUSESMALL=46, wooden gates 47..48;
# BT_TOWER1..BT_TOWER5 = 74..78. Never include hidden traps 67/68!
_FORT_GATEHOUSES = frozenset({45, 46, 47, 48})
_FORT_TOWERS = frozenset({74, 75, 76, 77, 78})
_FORT_WEIGHTS = {
    45: 8.0,
    46: 6.0,
    47: 4.0,
    48: 4.0,
    74: 6.0,
    75: 8.0,
    76: 10.0,
    77: 12.0,
    78: 14.0,
}


def _fortification_score(val):
    """Scalar fortification weight from either a numeric score or a list of fortification dicts."""
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, (list, tuple)):
        total = 0.0
        for item in val:
            if isinstance(item, dict):
                btype = int(item.get("type", 0))
                total += float(_FORT_WEIGHTS.get(btype, 6.0))
            elif isinstance(item, (int, float)):
                total += float(item)
        return total
    return 0.0


def _target_fortifications(s, target):
    """Return `(gatehouses, towers, all_forts)` lists of live fortification dicts for `target`."""
    raw = (s.get("enemy_fortifications") or {}).get(target)
    if not isinstance(raw, (list, tuple)):
        return [], [], []
    gates, towers, all_forts = [], [], []
    for item in raw:
        if not isinstance(item, dict):
            continue
        btype = int(item.get("type", 0))
        if btype in (67, 68):  # L0 fairness: never target hidden traps
            continue
        hp = item.get("hp")
        if hp is not None and int(hp) < 0:
            continue
        if "nr" not in item or "x" not in item or "y" not in item:
            continue
        rec = {
            "nr": int(item["nr"]),
            "type": btype,
            "x": int(item["x"]),
            "y": int(item["y"]),
            "hp": int(hp) if hp is not None else 1,
        }
        all_forts.append(rec)
        if btype in _FORT_GATEHOUSES:
            gates.append(rec)
        elif btype in _FORT_TOWERS:
            towers.append(rec)
    return gates, towers, all_forts


def _target_walls(s, target):
    """Return `(wall_count, wall_entries)` for `target`, handling counts, tile lists, and dicts."""
    raw = (s.get("enemy_walls") or {}).get(target)
    raw_tiles = (s.get("enemy_wall_tiles") or {}).get(target)
    entries = []
    seen_xy = set()
    count = 0

    def _consume(obj):
        nonlocal count
        if isinstance(obj, (int, float)) and not isinstance(obj, bool):
            count = max(count, int(obj))
            return
        if not isinstance(obj, (list, tuple, set)):
            return
        for item in obj:
            if isinstance(item, dict):
                if "x" in item and "y" in item:
                    raw_nr = item.get("nr")
                    if raw_nr is None:
                        raw_nr = item.get("number")
                    wx, wy = int(item["x"]), int(item["y"])
                    nr_val = int(raw_nr) if raw_nr is not None else None
                    if (wx, wy) in seen_xy:
                        if nr_val is not None:
                            for prev in entries:
                                if prev["x"] == wx and prev["y"] == wy and prev["nr"] is None:
                                    prev["nr"] = nr_val
                                    break
                        continue
                    seen_xy.add((wx, wy))
                    entries.append(
                        {
                            "nr": nr_val,
                            "type": int(item.get("type", 73)),
                            "x": wx,
                            "y": wy,
                            "hp": int(item.get("hp", 1)),
                        }
                    )
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                wx, wy = int(item[0]), int(item[1])
                if (wx, wy) in seen_xy:
                    continue
                seen_xy.add((wx, wy))
                entries.append(
                    {
                        "nr": None,
                        "type": 73,
                        "x": wx,
                        "y": wy,
                        "hp": 1,
                    }
                )
        count = max(count, len(entries))

    _consume(raw)
    _consume(raw_tiles)
    return count, entries


def _select_breach_wall_tile(
    wall_entries,
    origin_pt,
    enemy_keep,
    *,
    max_range=None,
    escalated_tiles=(),
):
    """Select the nearest breachable wall entry `(nr_or_None, (wx, wy))` facing `origin_pt`."""
    if not wall_entries:
        return None, None
    ox, oy = float(origin_pt[0]), float(origin_pt[1])
    kx, ky = float(enemy_keep[0]), float(enemy_keep[1])
    ax, ay = ox - kx, oy - ky
    a_norm = math.hypot(ax, ay)
    best_key = None
    best_out = (None, None)
    for w in wall_entries:
        wx, wy = int(w["x"]), int(w["y"])
        pt = (wx, wy)
        if pt in escalated_tiles:
            continue
        d_orig = math.hypot(ox - wx, oy - wy)
        if max_range is not None and d_orig > float(max_range):
            continue
        # Prefer wall face on the side facing our approach vector, nearest to engine/force.
        facing_pen = 0.0
        if a_norm > 1e-6:
            vx, vy = wx - kx, wy - ky
            v_norm = math.hypot(vx, vy)
            if v_norm > 1e-6:
                cos_ang = (vx * ax + vy * ay) / (v_norm * a_norm)
                facing_pen = max(0.0, 1.0 - cos_ang) * 4.0
        w_nr = w.get("nr")
        key = (round(d_orig + facing_pen, 3), 0 if w_nr is not None else 1, wx, wy)
        if best_key is None or key < best_key:
            best_key = key
            best_out = (w_nr, pt)
    return best_out


def _house_is_outside_wall_ring(house_corner, house_side, enemy_keep, wall_entries):
    """True iff a house lies strictly OUTSIDE `target`'s wall ring (Opus B4).

    With a radius-15 closed wall ring around `enemy_keep`, houses at distance 9..15 lie INSIDE
    the wall and MUST NOT be targeted by melee; only truly exterior houses outside both the
    wall ring radius (`max(8, wall_outer_radius + 2)`), its bounding hull, and any blocking
    angular-sector wall tile are eligible!
    """
    kx, ky = int(enemy_keep[0]), int(enemy_keep[1])
    cx, cy = int(house_corner[0]), int(house_corner[1])
    side = max(1, int(house_side or 4))
    h_cheb = distance((cx, cy), (kx, ky))
    if not wall_entries:
        return h_cheb > 8

    hx, hy = cx + side * 0.5, cy + side * 0.5
    h_dx, h_dy = hx - kx, hy - ky
    h_euclid = math.hypot(h_dx, h_dy)
    min_wx = min_wy = 10**9
    max_wx = max_wy = -(10**9)
    wall_outer_radius = 0
    quads = 0
    for w in wall_entries:
        wx, wy = int(w["x"]), int(w["y"])
        if wx < min_wx:
            min_wx = wx
        if wx > max_wx:
            max_wx = wx
        if wy < min_wy:
            min_wy = wy
        if wy > max_wy:
            max_wy = wy
        r_cheb = distance((wx, wy), (kx, ky))
        if r_cheb > wall_outer_radius:
            wall_outer_radius = r_cheb
        wdx, wdy = wx - kx, wy - ky
        if wdx >= 0 and wdy >= 0:
            quads |= 1
        if wdx <= 0 and wdy >= 0:
            quads |= 2
        if wdx <= 0 and wdy <= 0:
            quads |= 4
        if wdx >= 0 and wdy <= 0:
            quads |= 8
        # Angular sector check: any wall tile within ~25 deg of house ray that is at or beyond
        # the house means the house sits behind/inside that wall!
        w_euclid = math.hypot(wdx, wdy)
        if h_euclid > 1e-6 and w_euclid >= h_euclid - 1.5 and w_euclid > 1e-6:
            cos_ang = (wdx * h_dx + wdy * h_dy) / (w_euclid * h_euclid)
            if cos_ang >= 0.90:
                return False

    # Enclosed ring (wall tiles in >= 3 quadrants): require strictly outside ring radius & bbox!
    if bin(quads).count("1") >= 3:
        min_outer_dist = max(8, wall_outer_radius + 2)
        if h_cheb <= min_outer_dist:
            return False
        if (min_wx - 1) <= cx <= (max_wx + 1) and (min_wy - 1) <= cy <= (max_wy + 1):
            return False
    return h_cheb > max(8, min(wall_outer_radius, 8))


_CAMPAIGN_PRIORITY_TARGETS = _CAMPAIGN_RANGED | _CAMPAIGN_SIEGE
PRICE = {
    kind: units.price(kind) for kind in (ARAB_ARCHER, ARAB_SWORDSMAN, SLAVE, ASSASSIN, riders.RIDER)
}  # whom she raises at the mercenary post (units.py)
# Full recruitable mercenary & European barracks Vanilla gold tables (Opus #3).
# Matchup choosers resolve live `rules.unit_gold_cost` over `MERC_PRICE` / `EURO_PRICE`
# across ALL recruitable unit types.
MERC_PRICE = {
    ARAB_ARCHER: 75,
    SLAVE: 5,
    SLINGER: 12,
    ASSASSIN: strike.COSTS,
    HORSE_ARCHER: 80,
    ARAB_SWORDSMAN: 80,
    FIRE_THROWER: 100,
}
EURO_PRICE = {
    22: 12,  # UT_E_ARCHER
    23: 20,  # UT_E_XBOW
    24: 8,  # UT_E_SPEAR
    25: 20,  # UT_E_PIKE
    26: 20,  # UT_E_MACE
    27: 40,  # UT_E_SWORD
    28: 40,  # UT_E_KNIGHT
}
ALL_RECRUIT_PRICE = {**MERC_PRICE, **EURO_PRICE}
MERC_CANDIDATES = (
    ARAB_ARCHER,
    SLAVE,
    SLINGER,
    ASSASSIN,
    HORSE_ARCHER,
    ARAB_SWORDSMAN,
    FIRE_THROWER,
)
EURO_CANDIDATES = (22, 23, 24, 25, 26, 27, 28)
_FRIENDLY_MELEE_FOR_FIRE_SAFETY = frozenset((*_CAMPAIGN_MELEE, SLAVE, ASSASSIN, 5, 30, 55))
LORD = 55  # source: src/selfaware/execution/lordschutz.py, type 55
LORD_AT_HOME = 10  # source: ai/brain/situation.py LORD_AT_HOME - tiles from his keep: farther off a lord has left it
LORD_KEEPS = 0.5  # source: Daniel 30.12.2026, asked in the session - so much of his health her lord has to keep even when it goes badly
LORD_FINISH_ENEMY_HP_FRAC = (
    0.35  # Opus B3: abort-override Lord-finish lock ONLY active when enemy Lord <= 35% HP
)
MAX_SIEGE_BREACH_WAIT_TICKS = (
    6000  # Opus B4: grace window while waiting for requested siege production
)

# Nothing lies in her chest that nobody may ever have. Until 27.12.2026 it was 200, for no purpose at all: in two duels of that day she
# had less than 330 gold in two of three half thousands of ticks (DD-Berichte/SAI/belege/2026-12-26_raubzug/nachmittag_gold_all.txt,
# probes 30 and 31), and place 3 of probe 31, with 3 wood after a raid, gave no building order for 2000 ticks
GOLD_RESERVE = 0  # source: own choice SAI 27.12.2026 - Daniel's to decide
WAVE = 5  # source: altbestand 2, the older controller recruited in waves of at most 5
SPARE = 20  # source: own choice SAI 26.12.2026 - Daniel's to decide: slaves are recruited
# only while so many peasants stand at her fire whom no work waits for. The fire holds 24, then nobody new comes any more:
# only such a peasant costs her nothing. With 8 the slaves took the people her workplaces would have had: 31 to 90 of them
# by tick 10,000 in probes 4 to 11 of that night, on place 3 with 135 to 165 people instead of 182 (woher_kommen_die_leute.txt)

ARRIVED = 8  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
_DEFENSE_REASSIGN_DWELL = (
    120  # ticks to damp non-urgent guard_home <-> rings_home <-> raid_at_home oscillation
)
_DEFENSE_NONURGENT = frozenset({"guard_home", "rings_home", "raid_at_home"})
# Cohesive staging gate parameters for combined-arms campaigns (fast & slow wave arrival sync)
_CAMPAIGN_STAGE_RADIUS = 16
_CAMPAIGN_STAGE_READY_FRAC = 0.75
_CAMPAIGN_STAGE_MAX_WAIT = 240
_LEAD_HOME_MAX_NEW_GOALS = 6  # per-look budget for new distinct safe-ground _lead_home destinations
_LEAD_HOME_MIN_NON_HARM_GOALS = (
    2  # guaranteed distinct non-harm goals per look so sustained fire_near never starves them
)
_LEAD_HOME_MAX_HARM_NEW_GOALS = (
    6  # hard per-look cap on new distinct reverse-tree searches for endangered units (Astra P0.4)
)
_LEAD_HOME_MAX_WEAVE_CALLS = (
    6  # hard per-look cap on expensive weave.corners() calls (eliminates 7-10s duel stalls)
)
_PARTIAL_RECALL_MIN_ARMY = 6  # Opus #1: relax < 16 floor so 0k/2k early armies use partial recall
_SIEGE_STALL_LOOKS = (
    3  # consecutive looks within <= 2 tiles of origin before rotating standoff waypoint
)
_SIEGE_STALL_TICKS = 250  # ticks within <= 2 tiles of origin before rotating standoff waypoint
_SIEGE_MAX_FAILED_WPS = 4  # failed waypoints per target before escalating to the next fortification
_SIEGE_ROTATION_DEGREES = (0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150)
SOON = 4  # source: DD-Berichte/SAI/belege/2026-12-26_raubzug/schlendern.txt - a slave who has so few tiles left to where he goes
# stands when the next order gets to him: 9 of 22 of them strolled from then on, 7 of 186 who had farther to go
SALLY_MARGIN = 10  # source: own choice SAI 25.12.2026, not measured - Daniel's to decide: how many tiles inside their
# own reach her shooters stand when they leave her keep for a band at her buildings
UNHEARD = 2  # source: own choice SAI 26.12.2026: at so many pictures after it an order counts as one the game has not carried
# out. At the first one it may still wait in the bridge's queue (QUEUE_STEP)
TAKEN = 2  # source: own choice SAI 26.12.2026: so near to the tile it was sent to a unit walks to that tile - the game moves it
# on to a free one beside it
QUEUE_STEP = 20  # source: the bridge's logik.lua, angriffSchlangeTick ("if not fertig and t - w.tick < 20 then return
# end"): an order for units that has gone out holds the next one in the bridge's queue back for at most 20 ticks. So an
# order at place n of that queue has gone into the game after n times that
CLASH = 24  # source: the PC's notes (Wissensregister S11, game command 70): a unit in the aggressive stance goes for an
# enemy within 24 tiles by itself. Not measured in vanilla - Daniel's to decide
KEEP_TILES = 7  # source: shc-lexicon mapper_types.json, M_MAPPER_KEEP2 (the keep of a skirmish castle): 7 by 7 tiles
HOME_RADIUS = 40  # source: ai/brain/situation.py THREAT_RADIUS - what stands that near a keep stands at that keep
BESIDE_KEEP = (
    3,
    13,
)  # source: measured 24.12.2026 (team probe 3, the way test around two keeps): the camp fire lies at +3,+10 to
# +3,+12 from a keep's place and is no destination; this is the first tile below it. Her hands still ask the game for
# the nearest tile it takes - a building may stand there later
MONTH_TICKS = 800  # source: shc-lexicon popularity_rules.json, calendar - a week has 200 ticks, a month 4 weeks
ARRIVAL_CLOCK = 4000  # source: shc-lexicon popularity_rules.json, arrivals.clock.max - a peasant comes each time
# the clock reaches 4000
ARRIVAL_START = (
    2000  # source: OpenSHC resetVariousCountsAndStatisticsAndStartGoodsAndResources.cpp:27
)
ARRIVAL_CLOCK_RESET = ARRIVAL_START  # popularity_rules.json arrivals.clock.start
ARRIVAL_CYCLE = (
    ARRIVAL_CLOCK - ARRIVAL_CLOCK_RESET
)  # 2000 steady-state cycle (50 ticks at +40/tick)
CAMPFIRE_LIMIT = 24  # source: OpenSHC determinePeasantSitPosition.cpp & popularity_rules.json arrivals.clock.camp_limit
ARRIVAL_STEPS = (
    -8,
    -6,
    -5,
    -4,
    -3,
    -3,
    -2,
    -2,
    -1,
    -1,
    10,
    12,
    14,
    16,
    20,
    24,
    28,
    32,
    36,
    40,
    40,
)  # source: the same file, arrivals.skirmish - what that clock gains every tick, by her popularity / 5

MODES = ("guard", "defend", "help", "raid", "strike", "dig")
REASONS = (
    "guard_home",  # her shooters, and her slaves without a target: they stand at her keep
    "guards_lord",  # the swordsmen beside her lord (guard.py)
    "lord_fights",  # her lord himself goes at an enemy at her keep (_lord)
    "lord_returns",  # and back to his keep
    "gather_for_strike",  # her assassins at home, and slaves who go with them: they wait for the others the next strike takes
    "watches_farms",  # her assassins and slaves at home: they wait at her farms and workplaces (lookout.py)
    "covers_strike",  # her shooters at those of his who would hit her assassins at their work (escort.py)
    "harries",  # her mounted archers at an enemy's workers (riders.py)
    "rings_home",  # her shooters at home stand in a ring around her keep (ring)
    "sets_out",  # men who have to be sent at a house before they are told to walk (_sent_out)
    "raid_gathers",  # her slaves on the way to the tile before his castle where they wait for each other
    "raid_covers",  # each of them on the way to a house of his own, where his shooters hit him least
    "raid_pays",  # at the house: lighting it costs him more than the slaves who fall for it are worth
    "digs_moat",  # her slaves at the moat of her ring (mason.py), while no raid waits for them
    "clears_moat",  # whoever keeps a marked tile of it from being dug by standing on it: one tile aside (run.py, off_the_moat)
    "threat_at_home",  # an enemy fighter stands at her keep
    "raid_at_home",  # fighters of an enemy are at her buildings away from her keep
    "unseen_at_home",  # somebody whom nobody sees tears her buildings down: assassins (_hunt)
    "ally_threatened",  # on the way to an ally with more enemies at his keep than he has fighters there
    "threat_at_ally",  # arrived there: at the enemy
    "campaign_assault",  # combined-arms frontline push (swordsmen + crossbows/horse archers) against an enemy castle/lord
    "campaign_harass",  # mobile horse-archer raid harassing an enemy's outer economy and siege engines
    *strike.REASONS,  # her assassins and the slaves who go with them: explained there
)
AIM = {
    "guard": "at",
    "move": "to",
    "attack": "target",
    "attack_ground": "to",
    "attack_building": "building",
    "burn": "building",
    "raze": "building",
    "dig": "to",
    "fill": "to",
}  # which field of an order says where it leads
RANK = (
    "defend",
    "help",
    "strike",
    "raid",
    "dig",
    "guard",
)  # what the council is said to play when it does several things at once: the first of these it has units in


PURPOSES = (
    "lord_guard",  # swordsmen beside her lord, against assassins nobody sees coming
    "strike",  # assassins who go at an enemy's lord or tear his castle down, and slaves who open it for them
    "escort",  # archers who go along with her assassins, beyond the guard (escort.py)
    "raid",  # slaves who light the buildings of an enemy's economy that nobody guards
    "harry",  # mounted archers who shoot an enemy's workers and ride off (riders.py)
    "moat",  # slaves who dig the moat of her ring (mason.py)
    "defence",  # melee units: as many fighters as her strongest enemy has
)  # what she recruits for; without one of them open nobody is recruited


def distance(a, b):
    """Chessboard distance, as ai/hands/hands.py counts it."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def ticks_per_peasant(popularity, *, rules=None, first_from_zero=False):
    """How many ticks pass between two peasants who come to her fire, by OpenSHC's clock of arrivals
    (threshold 4000, resets to 2000 after each arrival -> 2000 steady-state span; `first_from_zero=True`
    returns the 4000-tick cold-start span from clock 0); None while nobody comes."""
    steps = (
        getattr(rules, "peasant_clock_skirmish", None) or ARRIVAL_STEPS
        if rules is not None
        else ARRIVAL_STEPS
    )
    step = steps[max(0, min(len(steps) - 1, int(popularity // 5)))]
    if step <= 0:
        return None
    span = ARRIVAL_CLOCK if first_from_zero else ARRIVAL_CYCLE
    return math.ceil(span / step)


def here(s, nr):
    """Whether this man of hers is at home: near her keep, or out at her farms, where she has posted or sent him (Council.afield)."""
    return nr in s.get("posted", ()) or distance(s["positions"][nr], s["home"]) <= HOME_RADIUS


def fewest(s, free, his, far=None, fight=None):
    """As many of `free`, in that order, as lose least against these fighters of his, and of those the fewest: of the plans in
    which the aim falls the one with the fewest losses of her own (Daniel 24.11.2026) - counted in what the fallen have cost
    her (aims.SOLDIER). None when no squad wins; a fight nobody of hers outlives is not won.
    Not in it: what her men would bring elsewhere meanwhile. On 29.12.2026 that was in it for a few hours, as the same rent
    for every man, and the checker of that day found that it decided next to nothing and, where it did, let a man fall to
    spare three others the way."""
    table = _resolve_fight(s, fight)
    kinds, best, least = s["kinds"], None, math.inf
    for number in range(1, len(free) + 1):
        mine = collections.Counter(kinds.get(nr) for nr in free[:number])
        left, theirs = battle.fight(mine, his, table, far)
        if theirs or not left:
            continue
        fallen = sum(
            (sent - left.get(kind, 0)) * guard.aims.SOLDIER.get(kind, strike.COSTS)
            for kind, sent in mine.items()
        )
        if fallen < least:
            best, least = free[:number], fallen
        if not fallen:
            break
    return best


def at_home(s):
    """How many of her melee units stand at her keep or at her farms: the ones who can meet somebody there. Who is
    before another castle is not among them. Without the tiles of her units: all of them."""
    positions, home, melee = s.get("positions"), s.get("home"), s["army"]["melee"]
    if not positions or home is None:
        return len(melee)
    return sum(1 for nr in melee if nr in positions and here(s, nr))


def swordsmen_at_home(s):
    """Her swordsmen at her keep, those nearest to her lord first."""
    positions, home, kinds = s.get("positions") or {}, s.get("home"), s.get("kinds") or {}
    lord = s.get("own_lord")
    if home is None:
        return []
    middle = lord[0] if lord else home
    near = [
        nr
        for nr in s["army"]["melee"]
        if kinds.get(nr) == ARAB_SWORDSMAN
        and nr in positions
        and distance(positions[nr], home) <= HOME_RADIUS
    ]
    return sorted(near, key=lambda nr: (distance(positions[nr], middle), nr))


@functools.lru_cache(maxsize=2048)
def _winning(his, beside, kind):
    return battle.needed(dict(his), kind, FIGHT, beside=dict(beside))


def _told(kinds):
    return tuple(sorted((kind, n) for kind, n in kinds.items() if n > 0))


def _resolve_prices(s=None, fight=None, *, prices=None, rules=None):
    """Resolve live mercenary & barracks unit prices: explicit `prices` > `s["unit_prices"]` >
    `rules.unit_gold_cost` > `fight["prices"]` > Vanilla `ALL_RECRUIT_PRICE` fallback."""
    resolved = dict(ALL_RECRUIT_PRICE)
    resolved.update(PRICE)
    table_prices = fight.get("prices") if isinstance(fight, dict) else None
    if table_prices:
        for k, v in table_prices.items():
            if v is not None:
                resolved[k] = v
    active_rules = rules if rules is not None else (s.get("rules") if isinstance(s, dict) else None)
    if active_rules is not None:
        r_costs = getattr(active_rules, "unit_gold_cost", None) or getattr(
            active_rules, "unit_prices", None
        )
        if r_costs:
            for k, v in r_costs.items():
                if v is not None:
                    resolved[int(k)] = v
    if isinstance(s, dict) and s.get("unit_prices"):
        for k, v in s["unit_prices"].items():
            if v is not None:
                resolved[k] = v
    if prices:
        for k, v in prices.items():
            if v is not None:
                resolved[k] = v
    return resolved


def against_army(his, beside=None, fight=None, *, prices=None, rules=None):
    """(whom she needs against this army beside those she has, how many): swordsmen as long as they win, else the kind that does for the
    least gold - swordsmen never get at horse archers (battle.gets_at)."""
    table = fight if fight is not None else (fight_for_rules(rules) if rules is not None else FIGHT)
    price_map = _resolve_prices(None, table, prices=prices, rules=rules)
    his_t, beside_t = _told(his or {}), _told(beside or {})
    if table is FIGHT:
        number = _winning(his_t, beside_t, ARAB_SWORDSMAN)
    else:
        number = battle.needed(dict(his_t), ARAB_SWORDSMAN, table, beside=dict(beside_t))
    if number < battle.MOST:
        return ARAB_SWORDSMAN, number
    his_dict, beside_dict = dict(his_t), dict(beside_t)
    takes = {
        kind: (
            _winning(his_t, beside_t, kind)
            if table is FIGHT
            else battle.needed(his_dict, kind, table, beside=beside_dict)
        )
        for kind in PRICE
    }
    return min(
        takes.items(),
        key=lambda one: (one[1] >= battle.MOST, one[1] * price_map.get(one[0], PRICE[one[0]])),
    )


def fire_thrower_safe(beside=None, *, near_own_wooden=False, allow_fire_thrower=None):
    """Friendly-fire safety gate for `FIRE_THROWER (76)` (Opus #3).

    Fire throwers ignite own wooden buildings and burn friendly melee clumps. When
    `allow_fire_thrower` is `None` (auto-safety), returns `False` whenever fighting next to own
    wooden buildings (`near_own_wooden=True`) or alongside friendly melee units in `beside`.
    """
    if allow_fire_thrower is not None:
        return bool(allow_fire_thrower)
    if near_own_wooden:
        return False
    if beside:
        for k, cnt in beside.items():
            if cnt and cnt > 0 and int(k) in _FRIENDLY_MELEE_FOR_FIRE_SAFETY:
                return False
    return True


def cheapest(
    his,
    beside,
    least,
    gold,
    peasants,
    fight=None,
    *,
    prices=None,
    rules=None,
    candidates=None,
    include_all_mercs=False,
    allow_fire_thrower=None,
    near_own_wooden=False,
):
    """(whom she raises against these fighters, how many): of eligible recruitable kinds those who
    win beside `beside`, `least` of them at any rate, for the smallest part of what she has.

    Uses live `prices`/`rules`/`fight["prices"]` when provided. Pass `include_all_mercs=True` to
    search all 7 mercenary post types (or explicit `candidates=(...)` for any subset including
    European barracks units), automatically enforcing friendly-fire safety gating on Fire Throwers
    (`76`) when fighting near own wooden buildings or friendly melee units.
    """
    table = fight if fight is not None else (fight_for_rules(rules) if rules is not None else FIGHT)
    price_map = _resolve_prices(None, table, prices=prices, rules=rules)
    if candidates is not None:
        pool = tuple(int(k) for k in candidates)
    elif include_all_mercs:
        pool = MERC_CANDIDATES
    else:
        pool = tuple(PRICE)
    if FIRE_THROWER in pool and not fire_thrower_safe(
        beside, near_own_wooden=near_own_wooden, allow_fire_thrower=allow_fire_thrower
    ):
        filtered = tuple(k for k in pool if k != FIRE_THROWER)
        if filtered:
            pool = filtered

    his_t, beside_t, found = _told(his), _told(beside), []
    his_dict, beside_dict = dict(his_t), dict(beside_t)
    for kind in pool:
        price = price_map.get(kind, ALL_RECRUIT_PRICE.get(kind, 80))
        if table is FIGHT:
            needed_count = _winning(his_t, beside_t, kind)
        else:
            needed_count = battle.needed(his_dict, kind, table, beside=beside_dict)
        number = max(0, least, needed_count)
        part = max(number * price / max(1, gold), number / max(1, peasants))
        found.append((number >= battle.MOST, part, number * price, kind, number))
    *_, kind, number = min(found)
    return kind, number


def _euro_max_trainable(
    unit_type: int,
    *,
    buildings=None,
    goods=None,
    gold: int = 1000,
    idle_peasants: int = 20,
    available_horses: int = 0,
    pending_recruits=None,
    price_map=None,
    skirmish_troops_cost_gold: bool = True,
) -> int:
    """Return max trainable count for European barracks `unit_type` under F2/OpenSHC prerequisites."""
    req = fortress.facts.EURO_UNIT_REQUIREMENTS.get(int(unit_type))
    if req is None:
        return 0
    if buildings is not None:
        if int(buildings.get(fortress.facts.BARRACKS_TYPE, 0) or 0) < 1:
            return 0
        if int(buildings.get(fortress.facts.ARMOURY_TYPE, 0) or 0) < 1:
            return 0
        if req["horse"] and int(buildings.get(fortress.facts.STABLES_TYPE, 0) or 0) < 1:
            return 0
    pending = pending_recruits or {}
    pend_total = sum(max(0, int(v or 0)) for v in pending.values())
    avail_peasants = max(0, int(idle_peasants) - pend_total)
    if avail_peasants < 1:
        return 0
    # Compute remaining weapon, armor, horse, and gold after pending recruits
    goods_map = goods if goods is not None else {}
    used_goods: dict[int, int] = {}
    used_horses = 0
    used_gold = 0
    for pk, pcnt in pending.items():
        cnt = max(0, int(pcnt or 0))
        if cnt <= 0:
            continue
        preq = fortress.facts.EURO_UNIT_REQUIREMENTS.get(int(pk))
        if preq is None:
            continue
        used_goods[preq["weapon"]] = used_goods.get(preq["weapon"], 0) + cnt
        if preq["armor"] is not None:
            used_goods[preq["armor"]] = used_goods.get(preq["armor"], 0) + cnt
        if preq["horse"]:
            used_horses += cnt
        if skirmish_troops_cost_gold:
            pcost = int((price_map or {}).get(int(pk), preq["gold"]))
            used_gold += pcost * cnt

    limit = avail_peasants
    if goods is not None:
        w_rt = req["weapon"]
        w_avail = max(0, int(goods_map.get(w_rt, 0) or 0) - used_goods.get(w_rt, 0))
        limit = min(limit, w_avail)
        if req["armor"] is not None:
            a_rt = req["armor"]
            a_avail = max(0, int(goods_map.get(a_rt, 0) or 0) - used_goods.get(a_rt, 0))
            limit = min(limit, a_avail)
    if req["horse"]:
        limit = min(limit, max(0, int(available_horses) - used_horses))
    if limit <= 0:
        return 0
    if skirmish_troops_cost_gold:
        unit_cost = int((price_map or {}).get(int(unit_type), req["gold"]))
        avail_gold = max(0, int(gold) - used_gold)
        if unit_cost > 0:
            limit = min(limit, avail_gold // unit_cost)
    return max(0, int(limit))


def _stat_efficiency_score(kind: int, table, price_map, *, role_pref: float = 1.0) -> float:
    """Balance-agnostic solo value proxy when no concrete enemy unit composition is observed yet."""
    hp = float((table.get("health") or {}).get(kind, 10000))
    melee_row = (table.get("melee") or {}).get(kind) or {}
    melee_dps = float(sum(melee_row.values())) / float(len(melee_row)) if melee_row else 15.0
    shot_row = (table.get("shots") or {}).get(kind) or {}
    rng = float((table.get("reach") or {}).get(kind, 0))
    ranged_dps = 0.0
    if shot_row and rng > 0:
        avg_shot = float(sum(shot_row.values())) / float(len(shot_row))
        scale = 120.0 if kind == 23 else (45.0 if kind == SLINGER else 70.0)
        ranged_dps = avg_shot * scale * (0.75 + 0.25 * min(1.3, rng / 48.0))
    dps = max(10.0, melee_dps, ranged_dps)
    price = max(5.0, float(price_map.get(kind, ALL_RECRUIT_PRICE.get(kind, 60))))
    # Penalize ultra-frail 1-peasant chaff when peasants are scarce via sqrt(hp * dps) / price^0.75
    return (math.sqrt(hp * dps) / (price**0.72)) * role_pref


def choose_counter_unit(
    enemy_kinds,
    *,
    beside=None,
    least: int = 0,
    gold: int = 1000,
    peasants: int = 20,
    candidates=None,
    fight=None,
    prices=None,
    rules=None,
    near_own_wooden: bool = False,
    allow_fire_thrower=None,
    buildings=None,
    goods=None,
    available_horses: int = 0,
    pending_recruits=None,
    skirmish_troops_cost_gold: bool = True,
    max_trainable=None,
    preferred_kinds=(),
):
    """Unified matchup-based unit chooser across Mercenary Post & European Barracks units (Opus #3).

    Evaluates every trainable unit in `candidates` (default: all 7 mercenary post types) against
    observed `enemy_kinds` using live `rules` prices, live combat table (`fight_for_rules`),
    peasant & gold budget, weapon stocks (for European barracks units), and Fire Thrower (`76`)
    friendly-fire safety gating.

    Returns `(unit_type, needed_count)` or `None` when no candidate is trainable.
    """
    table = fight if fight is not None else (fight_for_rules(rules) if rules is not None else FIGHT)
    price_map = _resolve_prices(None, table, prices=prices, rules=rules)
    pool = tuple(int(k) for k in (candidates if candidates is not None else MERC_CANDIDATES))
    if FIRE_THROWER in pool and not fire_thrower_safe(
        beside, near_own_wooden=near_own_wooden, allow_fire_thrower=allow_fire_thrower
    ):
        pool = tuple(k for k in pool if k != FIRE_THROWER)

    trainable: list[tuple[int, int]] = []
    for k in pool:
        if max_trainable is not None and k in max_trainable:
            cap = int(max_trainable[k] or 0)
        elif k in _EURO_BARRACKS_KINDS:
            cap = _euro_max_trainable(
                k,
                buildings=buildings,
                goods=goods,
                gold=gold,
                idle_peasants=peasants,
                available_horses=available_horses,
                pending_recruits=pending_recruits,
                price_map=price_map,
                skirmish_troops_cost_gold=skirmish_troops_cost_gold,
            )
        else:
            unit_p = int(price_map.get(k, ALL_RECRUIT_PRICE.get(k, 80)))
            cap = peasants if unit_p <= 0 else min(peasants, max(0, int(gold)) // unit_p)
        if cap > 0:
            trainable.append((k, cap))
    if not trainable:
        return None

    clean_his = {int(k): int(v) for k, v in (enemy_kinds or {}).items() if v and int(v) > 0}
    clean_beside = {int(k): int(v) for k, v in (beside or {}).items() if v and int(v) > 0}
    pref_set = frozenset(int(k) for k in preferred_kinds)

    if not clean_his:
        best_k = max(
            trainable,
            key=lambda item: (
                _stat_efficiency_score(
                    item[0],
                    table,
                    price_map,
                    role_pref=(1.15 if item[0] in pref_set else 1.0),
                ),
                item[1],
                -item[0],
            ),
        )[0]
        return best_k, max(1, int(least))

    his_t = tuple(sorted(clean_his.items()))
    beside_t = tuple(sorted(clean_beside.items()))
    eff_gold = max(1, int(gold))
    eff_peasants = max(1, int(peasants))
    raw_needs: list[tuple[int, int, int]] = []
    for k, cap in trainable:
        if table is FIGHT:
            needed_cnt = _winning(his_t, beside_t, k)
        else:
            needed_cnt = battle.needed(clean_his, k, table, beside=clean_beside)
        raw_needs.append((k, cap, int(needed_cnt)))

    # When existing `beside` forces already beat `clean_his` (`needed_cnt == 0` for every candidate)
    # and `least == 0` (e.g. offensive army scaling), score each candidate by its pure matchup
    # against `clean_his` alone rather than tying every unit at 0 and picking by enum ID!
    score_pure_matchup = (
        bool(clean_beside) and int(least) <= 0 and all(n == 0 for _, _, n in raw_needs)
    )

    scored = []
    for k, cap, needed_cnt in raw_needs:
        price = max(0, int(price_map.get(k, ALL_RECRUIT_PRICE.get(k, 80))))
        ret_number = max(0, int(least), needed_cnt)
        if score_pure_matchup:
            eval_cnt = (
                _winning(his_t, (), k)
                if table is FIGHT
                else int(battle.needed(clean_his, k, table))
            )
            eval_number = max(1, int(eval_cnt))
        else:
            eval_number = ret_number
        # Combined gold & peasant scarcity + slight bonus if trainable stock covers meaningful share
        gold_part = (eval_number * price) / float(eff_gold)
        peasant_part = eval_number / float(eff_peasants)
        part = max(gold_part, peasant_part) + 0.15 * min(gold_part, peasant_part)
        # Prefer units with enough stock to field the counter wave (without discarding strong counters)
        stock_coverage = min(1.0, cap / float(max(1, min(eval_number, WAVE))))
        if stock_coverage < 1.0:
            part *= 1.0 + 0.35 * (1.0 - stock_coverage)
        if k in pref_set:
            part *= 0.94
        scored.append(
            (
                eval_number >= battle.MOST,
                round(part, 6),
                eval_number * price,
                eval_number,
                k,
                ret_number,
            )
        )
    scored.sort()
    _, _, _, _, best_kind, best_num = scored[0]
    return best_kind, best_num


def choose_barracks_unit(
    enemy_kinds=None,
    *,
    role: str | None = None,
    buildings=None,
    goods=None,
    gold: int = 1000,
    idle_peasants: int = 20,
    available_horses: int = 0,
    beside=None,
    rules=None,
    fight=None,
    prices=None,
    pending_recruits=None,
    skirmish_troops_cost_gold: bool = True,
):
    """Balance-aware European Barracks matchup unit chooser for Stage 2 (`ai/run.py`) (Opus #3).

    Evaluates all 7 European barracks units `(22..28)` that satisfy F2 prerequisites (Barracks,
    Armoury, weapon/armor stock, Stables/horses for Knights, gold & peasants) against live
    `enemy_kinds`, live `rules` prices & stats, and optional Mind `role`.

    Returns `(unit_type, max_trainable)` or `None` when no barracks unit is trainable.
    """
    table = fight if fight is not None else (fight_for_rules(rules) if rules is not None else FIGHT)
    price_map = _resolve_prices(None, table, prices=prices, rules=rules)
    caps = {}
    for k in EURO_CANDIDATES:
        cap = _euro_max_trainable(
            k,
            buildings=buildings,
            goods=goods,
            gold=gold,
            idle_peasants=idle_peasants,
            available_horses=available_horses,
            pending_recruits=pending_recruits,
            price_map=price_map,
            skirmish_troops_cost_gold=skirmish_troops_cost_gold,
        )
        if cap > 0:
            caps[k] = cap
    if not caps:
        return None

    role_pref_map = {
        "ranged_dps": (23, 22),
        "heavy_melee": (27, 25, 26, 28, 24),
        "mobile_skirmish": (28, 26, 22),
        "siege_breach": (27, 25, 23, 26),
        "stealth_strike": (26, 27, 23),
        "fire_raider": (26, 24, 22),
    }
    pref = role_pref_map.get(str(role or ""), ())
    has_obs_enemies = bool(enemy_kinds and any(v and int(v) > 0 for v in enemy_kinds.values()))
    if not has_obs_enemies and pref:
        role_caps = tuple(k for k in caps if k in pref)
        cand_pool = role_caps if role_caps else tuple(caps.keys())
    else:
        cand_pool = tuple(caps.keys())
    chosen = choose_counter_unit(
        enemy_kinds,
        beside=beside,
        gold=gold,
        peasants=idle_peasants,
        candidates=cand_pool,
        fight=table,
        prices=price_map,
        rules=rules,
        max_trainable=caps,
        preferred_kinds=pref,
    )
    if chosen is None:
        return None
    kind, _needed = chosen
    return kind, caps[kind]


_ROLE_UNIFIED_CANDIDATES = {
    "stealth_strike": (ASSASSIN,),
    "fire_raider": (SLAVE, FIRE_THROWER),
    "mobile_skirmish": (HORSE_ARCHER, 28, ARAB_ARCHER),
    "ranged_dps": (23, 22, ARAB_ARCHER, HORSE_ARCHER, SLINGER),
    "heavy_melee": (27, 25, 28, 26, ARAB_SWORDSMAN, 24),
    "siege_breach": (27, ARAB_SWORDSMAN, 23, ARAB_ARCHER, 25, HORSE_ARCHER),
}


def choose_role_unit(
    role: str,
    *,
    enemy_kinds=None,
    has_merc_post: bool = True,
    has_barracks: bool = False,
    buildings=None,
    goods=None,
    gold: int = 1000,
    idle_peasants: int = 20,
    available_horses: int = 0,
    beside=None,
    rules=None,
    fight=None,
    prices=None,
    pending_recruits=None,
    near_own_wooden: bool = False,
    allow_fire_thrower=None,
    skirmish_troops_cost_gold: bool = True,
):
    """Unified balance-aware role unit chooser across BOTH Mercenary Post & European Barracks (Opus #3).

    For example, for `heavy_melee` when Barracks + weapons are stocked and Ascension prices
    `ARAB_SWORDSMAN` at 140g, evaluates European Swordsmen (`27`), Pikemen (`25`), Knights (`28`),
    and Macemen (`26`) right alongside Arab Swordsmen (`75`) using live `rules` prices, stats,
    weapon stocks, and observed `enemy_kinds`.

    Returns `(unit_type, source)` where `source` is `"barracks"` or `"mercenary"`, or `None`.
    """
    table = fight if fight is not None else (fight_for_rules(rules) if rules is not None else FIGHT)
    price_map = _resolve_prices(None, table, prices=prices, rules=rules)
    if buildings is not None:
        has_merc_post = bool(has_merc_post and int(buildings.get(POST_TYPE, 0) or 0) >= 1)
        has_barracks = bool(
            int(buildings.get(fortress.facts.BARRACKS_TYPE, 0) or 0) >= 1
            and int(buildings.get(fortress.facts.ARMOURY_TYPE, 0) or 0) >= 1
        )
    raw_cands = _ROLE_UNIFIED_CANDIDATES.get(str(role or ""), (ARAB_ARCHER, 23, 22))
    pool = []
    caps = {}
    for k in raw_cands:
        if k in _EURO_BARRACKS_KINDS:
            if not has_barracks:
                continue
            cap = _euro_max_trainable(
                k,
                buildings=buildings,
                goods=goods,
                gold=gold,
                idle_peasants=idle_peasants,
                available_horses=available_horses,
                pending_recruits=pending_recruits,
                price_map=price_map,
                skirmish_troops_cost_gold=skirmish_troops_cost_gold,
            )
            if cap > 0:
                pool.append(k)
                caps[k] = cap
        else:
            if not has_merc_post:
                continue
            if k == FIRE_THROWER and not fire_thrower_safe(
                beside, near_own_wooden=near_own_wooden, allow_fire_thrower=allow_fire_thrower
            ):
                continue
            p = price_map.get(k)
            if p is None:
                continue
            cap = idle_peasants if int(p) <= 0 else min(idle_peasants, max(0, int(gold)) // int(p))
            if cap > 0:
                pool.append(k)
                caps[k] = cap
    if not pool:
        return None

    has_obs_enemies = bool(enemy_kinds and any(v and int(v) > 0 for v in enemy_kinds.values()))
    if not has_obs_enemies and str(role or "") == "ranged_dps" and SLINGER in pool:
        non_slinger = [k for k in pool if k != SLINGER]
        if non_slinger:
            pool = non_slinger

    chosen = choose_counter_unit(
        enemy_kinds,
        beside=beside,
        gold=gold,
        peasants=idle_peasants,
        candidates=tuple(pool),
        fight=table,
        prices=price_map,
        rules=rules,
        near_own_wooden=near_own_wooden,
        allow_fire_thrower=allow_fire_thrower,
        max_trainable=caps,
        preferred_kinds=(pool[0],),
    )
    if chosen is None:
        return None
    kind, _needed = chosen
    source = "barracks" if kind in _EURO_BARRACKS_KINDS else "mercenary"
    return kind, source


def there(s):
    """{kind: how many} of her men who can meet somebody at her keep or her farms, those on their way to her post among them."""
    kinds, positions = s.get("kinds") or {}, s.get("positions") or {}
    coming = {k: n for k, n in (s.get("coming") or {}).items() if k in ALL_RECRUIT_PRICE}
    if not kinds or s.get("home") is None:
        shooters = s.get("home_kinds") or {ARAB_ARCHER: len(s["army"]["ranged"])}
        found = collections.Counter({ARAB_SWORDSMAN: at_home(s)}) + collections.Counter(shooters)
    else:
        found = collections.Counter(k for nr, k in kinds.items() if nr in positions and here(s, nr))
    return found + collections.Counter(coming)


def needs(s, fight=None):
    """What she needs fighters for, the most urgent first: [{"purpose", "unit_type", "missing", "size", "against"}], and for a
    strike "what" - his "lord", his "houses" or, for the slaves who open his castle, his "moat". `s` is the picture with the
    recruits the game took already counted as there: her archers in "units", her swordsmen, assassins and slaves on their way
    in "coming".
    For the defence only the men at her keep count (at_home): with her host before another castle and 20 swordsmen
    of a third place at her keep, nobody was recruited (the third checker's P6, 25.12.2026). And every enemy's army
    in the field is reckoned on its own - the one that takes most of hers decides, not the one with most heads (P10).
    Her keep comes before her raids and her strikes: the peasants at her fire go to her defence first. Team probe 38
    (25.12.2026): while 24 swordsmen came at her she recruited 14 slaves, with 1 to 18 peasants free."""
    table = _resolve_fight(s, fight)
    live_prices = _resolve_prices(s, table)
    found = []

    def need(purpose, kind, size, missing, against=None, **more):
        entry = {"purpose": purpose, "unit_type": kind, "size": size}
        found.append(dict(entry, missing=missing, against=against, **more))

    coming = s.get("coming", {})
    mine = there(s)
    ranged = sum(n for kind, n in mine.items() if kind in table["shots"])
    guard = mine.total() - ranged
    # enemy -> kinds of those at her houses (or staging a siege camp within live siege alarm range!)
    # who are not on their way to her keep: her shooters there do not reach them.
    out, both = {}, {}
    seen_band_ids: set[tuple[int, tuple[int, ...]]] = set()
    for band in (*raiding(s), *siege_camp_bands(s)):
        b_key = (int(band.get("owner", 0)), tuple(band.get("units") or ()))
        if b_key in seen_band_ids:
            continue
        seen_band_ids.add(b_key)
        if band["heads_for"] is None or band["heads_for"] != s.get("me"):
            for told in (out, both) if band.get("comes") else (out,):
                told.setdefault(band["owner"], collections.Counter()).update(band["kinds"])
    wanted = []  # (what they cost, whom, how many, against)
    # his fighters who come at her (situation: comes_at_her); a picture that does not tell, all he has in the field
    kinds_of = s.get("approaching_kinds", s.get("field_kinds", {}))
    heads_of = s.get("approaching", s.get("field", {}))
    nobody = collections.Counter()
    against = []  # (enemy, his kinds, who of hers fights them, how many more of hers at least)
    front = collections.Counter({kind: n for kind, n in mine.items() if kind not in table["shots"]})
    unseen = hunted(s)
    for place in s["enemies"]:
        away = out.get(place, nobody)
        if unseen and unseen[1] == place:
            away = away + collections.Counter({ASSASSIN: unseen[2]})
        comers = collections.Counter(kinds_of.get(place)) - both.get(place, nobody)
        # a man for each whom none of her shooters is left for: whoever wins but comes to them one after the other lets the others
        # burn and tear down meanwhile. Those at her houses her shooters at the keep do not reach
        heads = (
            max(0, heads_of.get(place, 0) - both.get(place, nobody).total() - ranged) + away.total()
        )
        # those at her houses are reckoned on their own: her shooters at the keep are no help against them
        against += [(place, comers, mine, heads - guard, False)] if comers or not away else []
        against += [(place, away, front, heads - guard, True)] if away else []
    include_all_mercs = bool(s.get("include_all_mercs", False))
    near_own_wooden_opt = s.get("near_own_wooden")
    for place, kinds, beside, least, at_houses in against:
        if (
            not kinds and least > 0
        ):  # of whom she knows only how many they are: a swordsman for each
            wanted.append((least * live_prices[ARAB_SWORDSMAN], least, ARAB_SWORDSMAN, -place))
        elif kinds:
            has = s.get("gold", 0) - GOLD_RESERVE, s.get("idle_peasants", 0)
            eff_near_wooden = (
                bool(near_own_wooden_opt)
                if near_own_wooden_opt is not None
                else bool(at_houses or s.get("mine") or s.get("estate"))
            )
            kind, number = cheapest(
                kinds,
                beside,
                least,
                *has,
                fight=table,
                prices=live_prices,
                include_all_mercs=include_all_mercs,
                near_own_wooden=eff_near_wooden,
            )
            wanted.append((number * live_prices[kind], number, kind, -place))
    _, missing, kind, place = max(wanted, default=(0, 0, None, 0))
    if missing > 0:
        need("defence", kind, missing + mine[kind], missing, -place)
    # what a wave of slaves more would bring (raid.Raids.offer), and how many wait for it at her keep already
    offer, slaves = s.get("raid"), s.get("raiders_waiting", 0) + coming.get(SLAVE, 0)
    # those who wait for a raid dig meanwhile, but when it sets out they are gone. How many are worth it the ring itself has reckoned,
    # with what it costs that they leave her fire (mason.choose). They come before the swordsmen beside her lord: once it is closed
    # he needs none, and all of them together cost what one or two of these do
    crew, dig = s.get("diggers", 0) + (0 if offer else slaves), s.get("moat_men", 0)
    if crew < dig:
        need("moat", SLAVE, dig, dig - crew, ring=True)
    beside_him = s.get("lord_guard")  # guard.wanted
    if beside_him:
        enemy, _, men = beside_him
        have = len(swordsmen_at_home(s)) + coming.get(ARAB_SWORDSMAN, 0)
        if have < men:
            need("lord_guard", ARAB_SWORDSMAN, men, men - have, enemy)
    if offer and slaves < offer[2] and s["idle_peasants"] >= SPARE:
        need("raid", SLAVE, offer[2], offer[2] - slaves, offer[0])
    # how many assassins the next strike takes (strike.Strikes.offer), and who waits for it
    strikes, ready = s.get("strike"), s.get("strikers_waiting", 0) + coming.get(ASSASSIN, 0)
    # The moat around her granary (ditch.py) takes whom her strikes cannot have now: when nobody is missing for them, when there is no
    # gold for another assassin, or when more than enough people sit at her fire. Who digs there raids afterwards
    crew, dig, short = (
        crew + (slaves if offer else 0),
        s.get("ditch", 0),
        strikes and ready < strikes[1],
    )
    spare = s.get("gold", 0) - GOLD_RESERVE < live_prices[ASSASSIN] or s["idle_peasants"] >= SPARE
    if crew < dig and (not short or spare):
        need("moat", SLAVE, dig, dig - crew)
    shooters = s.get("escort")  # Council.wants_shooters
    archers = s["units"].get(ARAB_ARCHER, 0)

    def along():
        enemy, size, _ = shooters
        need("escort", ARAB_ARCHER, size, size - archers, enemy)

    more = shooters and archers < shooters[1]
    if more and shooters[2]:
        along()
    harry, mounted = s.get("harry"), s["units"].get(riders.RIDER, 0)  # Council.wants_riders
    late = harry and mounted < harry[1] and not harry[2]
    if harry and mounted < harry[1] and harry[2]:
        need("harry", riders.RIDER, harry[1], harry[1] - mounted, harry[0])
    if short:
        enemy, men, what = strikes
        need("strike", ASSASSIN, men, men - ready, enemy, what=what)
    if s.get("opening"):  # strike.Strikes.wants_slaves
        enemy, men, ready = s["opening"]
        ready += coming.get(SLAVE, 0)
        if ready < men:
            need("strike", SLAVE, men, men - ready, enemy, what="moat")
    if more and not shooters[2]:
        along()
    if late:
        need("harry", riders.RIDER, harry[1], harry[1] - mounted, harry[0])
    return found


@functools.lru_cache(maxsize=512)
def _swordsmen(kinds):
    return battle.needed(dict(kinds), ARAB_SWORDSMAN, FIGHT)


def swordsmen_against(kinds, fight=None):
    """The fewest of her swordsmen that win on open ground against those of these fighters they get at
    (battle.caught, battle.needed), remembered: her starter asks at every view for armies that have hardly changed."""
    table = FIGHT if fight is None else fight
    caught_his = battle.caught(kinds or {}, ARAB_SWORDSMAN, table)
    if table is FIGHT:
        return _swordsmen(tuple(sorted(caught_his.items())))
    return battle.needed(caught_his, ARAB_SWORDSMAN, table)


def harder(one, other, fight=None, *, rules=None, prices=None):
    """Whether the first army takes more gold of hers than the second (against_army) under live `fight`/`rules`.
    Heads do not tell: after 20 swordsmen, 21 archers were "the largest army"."""
    table = fight if fight is not None else (fight_for_rules(rules) if rules is not None else FIGHT)
    price_map = _resolve_prices(None, table, prices=prices, rules=rules)

    def gold(army):
        kind, number = against_army(army, fight=table, prices=price_map, rules=rules)
        return number * price_map.get(kind, PRICE[kind])

    return gold(one) > gold(other)


# OpenSHC-verified units capable of digging friendly moats (`UnitType.hpp`, excludes Assassin 73:
# in real match 20261230T142528Z an assassin standing on a marked moat tile blocked slaves from digging it).
DIGS_MOATS = frozenset(kind for kind, unit in units.UNITS.items() if unit.fills_moats)
# OpenSHC-verified units capable of filling enemy moats (UIT_FILL_MOAT):
# Euro Archer (22), Spearman (24), Pikeman (25), Maceman (26), Engineer (30), Slave (71),
# and Assassin (73, verified in OpenSHC UpdateAssassin.cpp:743).
FILLS_MOATS = DIGS_MOATS | frozenset({ASSASSIN})


def meet(s, kind, place):
    """How many of her men of a kind other than swordsmen are there against this enemy: at home, on their way, and the assassins out
    against him (watch_need)."""
    return there(s)[kind] + ((s.get("out") or {}).get(place, 0) if kind == ASSASSIN else 0)


def armies(s):
    """The two armies of each enemy she reckons with (`watch_need` / `spared_by_ring`):
    `[(place, {kind: number}, how many of her swordsmen are there against it already)]`."""
    at_castle, afield = s.get("defence_kinds") or {}, s.get("field_kinds") or {}
    shown, out = s.get("field_most") or {}, s.get("out") or {}
    have = at_home(s) + s.get("coming", {}).get(ARAB_SWORDSMAN, 0)
    found = []
    for place in s["enemies"]:
        now = dict(at_castle.get(place, {}))
        for kind, number in afield.get(place, {}).items():
            now[kind] = now.get(kind, 0) + number
        both = (now, shown.get(place))
        found += [(place, his, have + out.get(place, 0)) for his in both if his]
    return found


def spared_by_ring(s, wall, moat, *, fight=None, rules=None, prices=None):
    """Balance-agnostic stake spared by a closed ring around her lord (`s["stake"]`).

    Uses live `fight`/`rules` combat stats, live defender prices (NO static `PRICE`), live
    moat-filler walk pace from `table["pace"]`, `against_army`/`meet` for horse-archer armies,
    and OpenSHC-accurate `FILLS_MOATS` (including assassins per UpdateAssassin.cpp:743)."""
    resolved_fight = (
        fight
        if fight is not None
        else (fight_for_rules(rules) if rules is not None else _resolve_fight(s, None))
    )
    price_map = _resolve_prices(s, resolved_fight, prices=prices, rules=rules)
    means, worst = s.get("means") or {}, 0.0
    pace_tbl = resolved_fight.get("pace") or {}
    filler_pace = float(pace_tbl.get(SLAVE) or pace_tbl.get(24) or raid.SLAVE_PACE)
    reach_tbl = resolved_fight.get("reach") or {}
    keeps, home = s.get("keeps") or {}, s.get("home")

    def nobody_for(place, his, have, ticks):
        if not his:
            return 0, 0
        gold = means.get("gold", 0.0) + max(0.0, means.get("income", 0.0)) * max(0.0, ticks)
        kind, takes = against_army(
            his, s.get("home_kinds"), fight=resolved_fight, prices=price_map, rules=rules
        )
        have = have if kind == ARAB_SWORDSMAN else meet(s, kind, place)
        unit_price = max(1.0, float(price_map.get(kind, PRICE[kind])))
        return takes, max(0, takes - have - int(max(0.0, gold) / unit_price))

    for place, his, have in armies(s):
        takes, open_now = nobody_for(place, his, have, 0)
        if not open_now or takes <= 0:
            continue
        engines = {kind for kind in his if kind in situation.ENGINES}
        far = {k: n for k, n in his.items() if k in reach_tbl or situation.ENGINES.get(k)}
        holds = moat if engines else wall + moat
        if moat and not (FILLS_MOATS & set(his)) and place in keeps and home is not None:
            holds += distance(keeps[place], home) * filler_pace
        held = nobody_for(place, his, have, holds)[1]
        far_open = nobody_for(place, far, have, 0)[1] if far else 0
        worst = max(worst, (open_now - max(held, far_open)) / takes)
    return max(0.0, float(s.get("stake", 0.0)) * worst)


def watch_need(s, fight=None):
    """(the swordsmen she would be short of if the army she reckons with came at her now, the enemy whose army that
    is, how many fighters it has) - or (0, None, 0).

    Uses `against_army` / `meet` for uncatchable horse-archer armies AND combines overlapping
    incoming forces from allied coalition enemies (`team > 0`), ignoring remote idle corners."""
    table = _resolve_fight(s, fight)
    live_prices = _resolve_prices(s, table)
    sword_price = max(1.0, float(live_prices[ARAB_SWORDSMAN]))
    worst = (-math.inf, None, 0)
    for place, his, have in armies(s):
        kind, takes = against_army(his, s.get("home_kinds"), fight=table, prices=live_prices)
        short = takes - have
        if kind != ARAB_SWORDSMAN:  # swordsmen never win: as many as those who do cost
            short = math.ceil((takes - meet(s, kind, place)) * live_prices[kind] / sword_price)
        worst = max(worst, (short, place, sum(his.values())), key=lambda found: found[0])

    # Coalition overlapping incoming threat: combine actively approaching/keep-threatening forces
    # belonging to allied enemies on the SAME team (`team > 0`), ignoring remote idle corners.
    teams = s.get("teams") or {}
    approaching_kinds = s.get("approaching_kinds") or {}
    me = s.get("me")
    threats_me = (s.get("threats") or {}).get(me, ()) if me is not None else ()
    bands = s.get("bands") or ()
    out = s.get("out") or {}
    have_base = at_home(s) + s.get("coming", {}).get(ARAB_SWORDSMAN, 0)
    by_team: dict[int, list[int]] = {}
    for place in s["enemies"]:
        t_id = int(teams.get(place, 0))
        if t_id > 0:
            by_team.setdefault(t_id, []).append(place)
    for members in by_team.values():
        if len(members) < 2:
            continue
        incoming_by_member: dict[int, collections.Counter] = {}
        for place in members:
            inc = collections.Counter(approaching_kinds.get(place) or {})
            if not inc:
                for band in bands:
                    if band.get("owner") == place and (
                        band.get("at_her_keep") or (me is not None and band.get("heads_for") == me)
                    ):
                        inc.update(band.get("kinds") or {})
                if not inc and threats_me:
                    for unit in threats_me:
                        if unit.get("owner") == place:
                            inc[unit["type"]] += 1
            if inc:
                incoming_by_member[place] = inc
        if len(incoming_by_member) >= 2:
            combined = collections.Counter()
            coalition_out = 0
            lead_place = None
            lead_heads = -1
            for place in sorted(incoming_by_member):
                inc = incoming_by_member[place]
                combined.update(inc)
                coalition_out += out.get(place, 0)
                heads = inc.total()
                if heads > lead_heads:
                    lead_heads = heads
                    lead_place = place
            kind, takes = against_army(
                dict(combined), s.get("home_kinds"), fight=table, prices=live_prices
            )
            if kind == ARAB_SWORDSMAN:
                short = takes - have_base - coalition_out
            else:
                have_kind = there(s)[kind] + (coalition_out if kind == ASSASSIN else 0)
                short = math.ceil((takes - have_kind) * live_prices[kind] / sword_price)
            worst = max(worst, (short, lead_place, combined.total()), key=lambda found: found[0])

    return max(0, worst[0]), worst[1], worst[2]


def watch_chest(s, fight=None):
    """The gold she keeps for her defence: the price of the swordsmen watch_need names. She does not recruit them
    before an army comes (needs): recruits show 32 to 64 ticks after the order, and an army walks for thousands of
    ticks - until then the peasants work, and the gold lies ready (Daniel keeps such a cushion in his own play, he said
    on 25.12.2026). Her assassins may use it (needs): while they gather they guard her keep, and an enemy whose lord they
    go at needs his men himself.
    What it holds back, looked at every 1500 ticks of Daniel's third match of 25.12.2026 (place 2, two Snakes;
    Documents/DD-Berichte/SAI/belege/2026-12-25_verteidigung/SAI_2026-12-25_messung_abwehr-ruecklage_ganze-partie
    .txt): nothing at tick 256, 80 gold at tick 1763, 560 from tick 3263 to 6292, and to the end of that match
    never more than the price of 13 swordsmen (1040 gold) less her men at home. So her start gold is free for her
    economy while the enemy has no army yet, and a chest stands ready before his first attack.
    From 13:20 to 14:20 on 25.12.2026 only the largest army he had had in the field counted - by that the same
    match held back nothing before tick 10800 and 240 gold after: his first attack would have met an empty chest.
    I had taken the rule before it for one that locks half of her start gold, on an estimate; measured it is the
    numbers above.
    Not measured in the game: whether the time an army takes is always enough."""
    table = _resolve_fight(s, fight)
    live_prices = _resolve_prices(s, table)
    return watch_need(s, fight=table)[0] * live_prices[ARAB_SWORDSMAN]


def at_hand(s, fire, open_jobs):
    """How many of the peasants at her fire she can recruit: those no workplace waits for. While an army is heading for
    her castle, or enemies are at her buildings, every one of them: the game hands out work only once in 200 ticks
    (DD-Berichte/SAI/belege/2026-12-25_eroeffnung/arbeitsvergabe_takt.txt), the post takes a man at any tick, and a
    workplace can wait. Without that the 17 workplaces of her opening left no man over: the tenth checker's V1 - with
    eight archers on their way from tick 500 her first fighter stood there at tick 1200."""
    alarm = any((s.get("approaching") or {}).values()) or bool(raiding(s))
    return fire if alarm else fire - open_jobs


def kept_from(s, need):
    """The gold these men may not have: what her castle has a use for now (`s["castle_gold"]`), when they are for a strike and it brings
    more there (`s["strike_first"]`, strike.Strikes.first)."""
    waits = need["purpose"] in ("strike", "escort") and not s.get("strike_first")
    return GOLD_RESERVE + (s.get("castle_gold", 0) if waits else 0)


def may_take(s, need):
    """How many of the peasants at her fire she can have for this need: those no work waits for (at_hand). For a strike
    `s["strike_peasants"]` and for the ring around her keep `s["ring_peasants"]`: who reckoned these men counted what it costs that
    they come before the workplaces that are open."""
    key = "strike_peasants" if need["purpose"] == "strike" else need.get("ring") and "ring_peasants"
    return max(s["idle_peasants"], s.get(key, s["idle_peasants"]))


def recruit(s, fight=None):
    """(unit type, how many, the need they are for) or None. Only for her most urgent open need: gold and peasants are
    not spent on a later one while it waits, and with no need open nobody is recruited. Whom of the peasants at her
    fire she can take, may_take says: a need that is open comes before a new workplace."""
    if not s["buildings"].get(POST_TYPE):
        return None
    table = _resolve_fight(s, fight)
    prices = _resolve_prices(s, table)
    try:
        open_needs = needs(s, fight=table)
    except TypeError:
        open_needs = needs(s)
    for need in open_needs:
        kind = need["unit_type"]
        unit_price = prices[kind] if kind in prices and prices[kind] is not None else PRICE[kind]
        free = may_take(s, need)
        if unit_price <= 0:
            affordable = free
        else:
            affordable = max(0, (s["gold"] - kept_from(s, need)) // unit_price)
        number = min(WAVE, need["missing"], affordable, free)
        return (kind, number, need) if number > 0 else None
    return None


def levy(s, fire, fight=None):
    """(unit type, how many, how many of the `fire` peasants at her fire the open workplaces get, the need they are for): what
    recruit() goes by, for a hand that raises whoever comes to her fire until she looks again (hands.Press). None: nobody."""
    if not s["buildings"].get(POST_TYPE):
        return None
    for need in needs(s, fight=fight):
        return need["unit_type"], need["missing"], max(0, fire - may_take(s, need)), need
    return None


class Moat(typing.NamedTuple):
    """What there is to dig at her granary (ditch.py) or at her ring (mason.py)."""

    men: int  # how many are worth it
    kept: int  # how many of those at home a raid waits for
    spades: typing.Callable  # (who stands about: his tile, the tiles the others are at) -> {a tile: who goes to dig there}


def beside(keep):
    return keep[0] + BESIDE_KEEP[0], keep[1] + BESIDE_KEEP[1]


def centre(units, positions):
    """The middle of a group. The median: a few who fell behind do not hold the others back (altbestand 5, L116)."""
    return tuple(statistics.median(positions[nr][axis] for nr in units) for axis in (0, 1))


def ring(home, number, reach):
    """The tiles around her keep where so many shooters stand who have nothing else to do. As far out as nobody passes between two of
    them unseen: an assassin shows within lookout.SEEN tiles of a soldier, so two neighbours stand at most twice that apart. And
    no farther than half of what they shoot, so that everyone has all of the ring in his reach. On her keep they see an assassin
    20 tiles from her lord; eight in a ring see him 47 tiles from her keep. [] for fewer than two."""
    if number < 2:
        return []
    out = min(lookout.SEEN / math.sin(math.pi / number), reach / 2)
    turns = [2 * math.pi * n / number for n in range(number)]
    return [(round(home[0] + out * math.cos(t)), round(home[1] + out * math.sin(t))) for t in turns]


class _EstateSpatialIndex:
    """O(E) spatial index over own estate building tiles using `situation.soldier_grid` (Astra P0.4).

    Drops `at_hers` / `raiding` hostile-vs-estate scanning from O(H * E) (~470k pair evaluations in
    2v2) to O(H + E) with 100% exact Chebyshev (`<= CLASH`) and Euclidean (`<= far`) parity.
    """

    __slots__ = ("_clash_grid", "_buckets", "_cell_size", "empty")

    def __init__(self, estate):
        pts = [tuple(mine) for mine in estate] if estate else []
        self.empty = not pts
        if self.empty:
            self._clash_grid = None
            self._buckets = {}
            self._cell_size = CLASH
            return
        self._clash_grid = situation.soldier_grid(pts, radius=CLASH)
        cell_size = CLASH
        buckets: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for mx, my in pts:
            buckets.setdefault((mx // cell_size, my // cell_size), []).append((mx, my))
        self._buckets = buckets
        self._cell_size = cell_size

    def hit_by(self, at, far_reach=0):
        if self.empty:
            return False
        ax, ay = at[0], at[1]
        if self._clash_grid.sees(ax, ay):
            return True
        if far_reach and far_reach > CLASH:
            r_sq = far_reach * far_reach
            span = math.ceil(far_reach / self._cell_size)
            bx = ax // self._cell_size
            by = ay // self._cell_size
            buckets = self._buckets
            for gx in range(bx - span, bx + span + 1):
                for gy in range(by - span, by + span + 1):
                    pts = buckets.get((gx, gy))
                    if pts is None:
                        continue
                    for mx, my in pts:
                        dx = ax - mx
                        dy = ay - my
                        if dx * dx + dy * dy <= r_sq:
                            return True
        return False


def at_hers(band, estate, *, _estate_index=None):
    """Whether one of the band does harm to a building of hers from where he stands: he is within CLASH tiles of it, or shoots as far
    (situation: "far"). `estate`: the tiles of her buildings."""
    if not estate:
        return False
    tiles = band["tiles"]
    if not tiles:
        return False
    far = band.get("far", {})
    if _estate_index is None:
        # Build spatial index whenever pair product makes O(H + E) faster than direct scan
        if len(tiles) * len(estate) >= 64:
            _estate_index = _EstateSpatialIndex(estate)
        else:
            return any(
                distance(at, mine) <= CLASH or math.dist(at, mine) <= far.get(nr, 0)
                for nr, at in tiles.items()
                for mine in estate
            )
    hit_by = _estate_index.hit_by
    for nr, at in tiles.items():
        if hit_by(at, far.get(nr, 0)):
            return True
    return False


SIEGE_ALARM_SAFETY_MARGIN = 6
SIEGE_CAMP_ENGINE_TYPES = frozenset(
    {
        fortress.facts.CATAPULT,
        fortress.facts.TREBUCHET,
        fortress.facts.MANGONEL,
        fortress.facts.SIEGE_TOWER,
        fortress.facts.BATTERING_RAM,
        fortress.facts.BALLISTA,
        fortress.facts.FIRE_BALLISTA,
    }
)
_SIEGE_ARTILLERY_TYPES = frozenset(
    {
        fortress.facts.CATAPULT,
        fortress.facts.TREBUCHET,
        fortress.facts.MANGONEL,
        fortress.facts.BALLISTA,
        fortress.facts.FIRE_BALLISTA,
    }
)


def siege_alarm_radius(
    s=None, *, rules=None, safety_margin: int = SIEGE_ALARM_SAFETY_MARGIN
) -> int:
    """Live max enemy siege-engine reach + safety margin (Opus Wave 14 #3).

    Vanilla 1.41: `max(85, 75, 85) + 6 = 91` tiles.
    Ascension 1.2.0: `max(68, 57, 68) + 6 = 74` tiles.
    """
    eff_rules = rules if rules is not None else (s.get("rules") if isinstance(s, dict) else None)
    u_rng = getattr(eff_rules, "unit_range", None) if eff_rules is not None else None
    if isinstance(u_rng, collections.abc.Mapping):
        treb = int(u_rng.get(fortress.facts.TREBUCHET, 85) or 85)
        cat = int(u_rng.get(fortress.facts.CATAPULT, 75) or 75)
        bal = int(u_rng.get(fortress.facts.BALLISTA, 85) or 85)
    elif isinstance(s, dict) and s.get("siege_camp_alarm_radius"):
        return int(s["siege_camp_alarm_radius"])
    else:
        treb, cat, bal = 85, 75, 85
    return max(treb, cat, bal) + max(0, int(safety_margin))


def siege_camp_bands(s):
    """Enemy bands with siege engines staging within live `siege_alarm_radius(s)` of `home` (Opus Wave 14 #3).

    Closes the 40-tile siege blind spot so Catapults/Trebuchets/Ballistas/Siege Towers staging
    at 41..91 tiles (Vanilla) or 41..74 tiles (Ascension) immediately trigger anti-siege defense
    recruitment (`needs`) and proactive anti-siege sorties (`Council._sortie`).
    """
    home = s.get("home")
    bands = s.get("bands") or ()
    if home is None or not bands:
        return []
    alarm_rad = siege_alarm_radius(s)
    keeps = s.get("keeps") or {}
    eff_rules = s.get("rules")
    u_rng = getattr(eff_rules, "unit_range", None) if eff_rules is not None else None
    found = []
    for b in bands:
        if b.get("at_her_keep"):
            continue
        kinds_b = b.get("kinds") or {}
        if not any(int(k) in SIEGE_CAMP_ENGINE_TYPES for k in kinds_b):
            continue
        tiles = b.get("tiles") or {}
        if not tiles:
            continue
        owner = b.get("owner")
        e_keep = keeps.get(owner)
        # Check whether any tile in the siege band lies within `alarm_rad` of `home`
        d_home = min(distance(at, home) for at in tiles.values())
        if d_home > alarm_rad:
            continue
        d_own = min(distance(at, e_keep) for at in tiles.values()) if e_keep is not None else 10**6
        has_artillery = any(int(k) in _SIEGE_ARTILLERY_TYPES for k in kinds_b)
        max_eng_reach = max(
            (
                int(
                    (u_rng.get(int(k)) if isinstance(u_rng, collections.abc.Mapping) else None)
                    or situation.RANGE.get(int(k), 0)
                    or 0
                )
                for k in kinds_b
                if int(k) in SIEGE_CAMP_ENGINE_TYPES
            ),
            default=0,
        )
        if not has_artillery and d_own <= 20 and d_home > 45:
            continue
        if (
            d_own > 20
            or d_home < d_own
            or d_home <= max(HOME_RADIUS, max_eng_reach + SIEGE_ALARM_SAFETY_MARGIN)
        ):
            found.append(b)
    return found


def raiding(s):
    """The bands of her enemies at her buildings away from her keep, whatever they are."""
    estate = s.get("estate") or ()
    if not estate:
        return []
    bands = s.get("bands") or ()
    if not bands:
        return []
    idx = _EstateSpatialIndex(estate)
    return [b for b in bands if not b["at_her_keep"] and at_hers(b, estate, _estate_index=idx)]


def hunted(s):
    """(the tile, the enemy, how many of them) when assassins nobody sees tear her houses down, or None. Whose they are nobody
    sees either: of him she knows most of, and when she has seen none yet, of the nearest standing enemy who has or had a
    mercenary post (`s["posts"]`, F14 fairness). When none ever had one, it is something else."""
    at = s.get("struck_unseen")
    if not at:
        return None
    enemy = guard.can_come(s)[0]
    if enemy is None:
        keeps = s.get("keeps") or {}
        posts = [e for e in s.get("enemies", ()) if e in keeps and e in (s.get("posts") or ())]
        if posts:
            enemy = min(posts, key=lambda e: (distance(at[0], keeps[e]), e))
    return (at[0], enemy, at[1]) if enemy is not None else None


@dataclasses.dataclass
class CampaignState:
    """Durable combined-arms campaign ownership state persisted across Council observations."""

    target: int | None = None
    unit_ids: set[int] = dataclasses.field(default_factory=set)
    phase: str = "assemble"  # "assemble" | "march" | "stage" | "breach" | "storm" | "finish"
    launch_tick: int = 0
    best_dist: float = math.inf
    last_progress_tick: int = 0
    rally_point: tuple[int, int] | None = None
    last_recall_reason: str | None = None
    mode: str = "assault"  # "assault" | "harass"
    known_gatehouses: set[int] = dataclasses.field(default_factory=set)
    lord_finish_lock: int | None = None
    siege_target_nr: int | None = None
    siege_waypoint: tuple[int, int] | None = None
    last_siege_escalation: dict[str, typing.Any] | None = None
    stage_start_tick: int | None = None
    stage_released: bool = False
    stage_wait_cap: int | None = None
    stage_best_lag: float = math.inf
    stage_last_progress_tick: int | None = None
    staging_units: set[int] = dataclasses.field(default_factory=set)
    stage_class_best_lag: dict[int, float] = dataclasses.field(default_factory=dict)
    stage_class_last_progress_tick: dict[int, int] = dataclasses.field(default_factory=dict)
    needs_siege_breach: bool = False
    breach_reason: str | None = None
    last_partial_recall_units: tuple[int, ...] = ()
    recalled_home_units: set[int] = dataclasses.field(default_factory=set)
    siege_breach_start_tick: int | None = None


class _Goal(tuple):
    """Goal tuple for Press: 4-tuple for normal units, 5-tuple with own_lord=True for her own lord."""

    __slots__ = ()

    def __new__(cls, verb, aim, past, to, own_lord=False):
        values = (verb, aim, past, to, True) if own_lord else (verb, aim, past, to)
        return super().__new__(cls, values)

    @property
    def own_lord(self):
        return len(self) > 4 and bool(self[4])


class Council:
    """What each of her fighters was last told, and who is out. decide() gives the new orders for a picture; each order
    carries the "mode" of the thing it belongs to, and `mode` names the most urgent of them. `learnt`: what the storms of
    her earlier matches cost against what she had reckoned (aims.Aims.learn), one list for the councils of all her places."""

    def __init__(self, learnt=None, fight=None, rules=None):
        self.fight = (
            fight if fight is not None else (fight_for_rules(rules) if rules is not None else None)
        )
        self.mode = "guard"
        self.playing = {"guard"}  # everything her fighters do at this picture (MODES)
        self.given = {}  # unit -> (verb, where or whom) of its last order
        self.stood = {}  # unit -> the tile it stood at when it last got an order
        # unit -> [at which picture it last got one, the tile the game took for it, how many times it was the same as before]
        self.told = {}
        self.pictures = 0  # how many she has seen
        self.melee = ()  # her men who fight hand to hand, as the last picture showed them
        self.helpers = None  # the units sent to an ally: {"goal": ("help", place), "units": [...], "arrived": bool}
        self.prey = {}  # place whose keep is threatened -> the enemy fighter attacked there now
        self.marks = {}  # her man at home -> the enemy fighter at her keep he goes at (_spread)
        # enemy unit -> (the tick of her last order to attack it, that order's place in the bridge's queue)
        self.struck = {}
        self.out_of_reach = {}  # enemy fighters her men were sent at and did not get to -> the tile they stand at
        self.raids = raid.Raids()  # her slaves: which house each of them goes at
        self.strikes = strike.Strikes(learnt)  # her assassins: who is out, and what each goes at
        # her men out against each band at her buildings: {"units": [...], "foe": the fighter they are at, "band": its units} (_sortie)
        self.outings = []
        # her men out at her houses, for assassins nobody sees: {"units": [...], "tile": where, "enemy": whose} (_hunt)
        self.hunt = None
        self.sally = None  # the tile her shooters have gone out to (_sally)
        self.escort = escort.Escort()  # her shooters who go along with a strike
        self.riders = riders.Riders()  # her mounted archers
        self.lookouts = lookout.Lookouts()  # her assassins at home: where each of them waits
        self.scouts = lookout.Lookouts(1)  # and her slaves without a raid
        self.ring = {}  # shooter at home -> his tile in the ring around her keep (_ring)
        self.ring_tiles, self.ringed = (
            [],
            None,
        )  # its tiles, and (how many, their reach, when) they were looked for
        self.diggers = set()  # her slaves at the moat (_dig)
        self.defending = set()  # her slaves who go at an enemy at home (_tasks)
        self.by_lord = (
            set()
        )  # the swordsmen who stay beside her lord whatever else there is (_beside_lord)
        self.post = None  # the tile her lord stood on when they were told where to stand
        # man of hers who is led home around what would hit him -> (the tile he was sent to, the tiles of his way, those on which he turns) (_lead_home)
        self.led = {}
        self._pending_lead_home = {}  # unit -> defer age for distinct-goal budget in _lead_home (fair starvation-free scheduling)
        self.lord_out = False  # whether her lord has been sent down from his keep (_lord)
        self.lord_nr = None  # unit number of her own lord when sent to fight (_lord)
        self.held = False  # whether everybody is needed at her keep (_lord_in_danger)
        self.lord_safety = None  # last fortress.LordSafetyDecision from _lord_wins
        self.ffa_ranking = []  # last diplomacy.score_ffa_targets ranking in multi-enemy matches
        self.ffa_target = None  # top-ranked enemy slot from ffa_ranking
        self.sandwich = None  # last diplomacy.SandwichAssessment in multi-enemy matches
        self._enemy_last_combat = {}  # enemy slot -> last tick combat/march activity was seen
        self._enemy_last_lord_hp = {}  # enemy slot -> last observed visible lord HP
        self.relief_plans = []  # last diplomacy.plan_ally_relief plans in 2v2/team matches
        self.campaign_out = (
            set()
        )  # frontline units committed to a combined-arms assault or horse-archer harass
        self._campaign_target = (
            None  # enemy slot currently targeted by an active combined-arms push
        )
        self._campaign_state = CampaignState()
        self._campaign_reconciled_pic = -1
        self._campaign_aborted_pic = -1
        self._campaign_last_count = 0
        self._secondary_front_units = (
            set()
        )  # auxiliary units persistently owned by secondary multi-front harassment
        self._secondary_front_target = None  # enemy slot targeted by secondary front
        self._explicit_target_units = (
            set()
        )  # own units holding explicit targeted offensive/secondary orders
        self._unit_kinds = {}  # unit nr -> last observed unit kind (detects slot/UID reuse)
        self._unit_uids = {}  # unit nr -> last observed entity uid (when supplied in picture)
        self._siege_watchdog = {}  # mobile siege unit nr -> per-engine progress & waypoint state
        self._siege_stuck_now = set()  # mobile siege engines flagged stuck on this look
        self.last_siege_escalation = None  # latest siege target escalation record for telemetry
        self._def_role_state = {}  # unit nr -> (last_reason, tick) for defensive reassignment hysteresis
        self._harass_kiting_units = (
            set()
        )  # harass-mode units currently kiting away from melee threats
        self._ring_pullback_tick = None  # last tick ring shooters pulled back to keep
        self.trouble = []  # what went wrong in a part of her army at this picture: [(which part, what)] (_part)

    @property
    def secondary_front_units(self):
        """Read-only view of own units persistently owned by the secondary multi-front squad."""
        return frozenset(self._secondary_front_units)

    @property
    def secondary_front_target(self):
        """Enemy slot currently targeted by the secondary multi-front squad, or None."""
        return self._secondary_front_target

    @property
    def explicit_target_units(self):
        """Read-only view of own units currently holding explicit Council attack/raze/front targets."""
        return frozenset(self._explicit_target_units)

    @property
    def multi_front_assignments(self):
        """Active `{target_slot: [unit_ids]}` mapping when multi-front allocation is active."""
        if not self._secondary_front_units or self._secondary_front_target is None:
            return {}
        out = {}
        if self._campaign_target is not None and self.campaign_out:
            out[int(self._campaign_target)] = sorted(self.campaign_out)
        out[int(self._secondary_front_target)] = sorted(self._secondary_front_units)
        return out

    def reset(self):
        """Reset all per-match state (call on new match / reload so zero stale IDs leak across matches)."""
        self.mode = "guard"
        self.playing = {"guard"}
        self.given.clear()
        self.stood.clear()
        self.told.clear()
        self.pictures = 0
        self.melee = ()
        self.helpers = None
        self.prey.clear()
        self.marks.clear()
        self.struck.clear()
        self.out_of_reach.clear()
        self.raids = raid.Raids()
        self.strikes = strike.Strikes(self.strikes.aims.learnt)
        self.outings = []
        self.hunt = None
        self.sally = None
        self.escort = escort.Escort()
        self.riders = riders.Riders()
        self.lookouts = lookout.Lookouts()
        self.scouts = lookout.Lookouts(1)
        self.ring = {}
        self.ring_tiles, self.ringed = [], None
        self.diggers.clear()
        self.defending.clear()
        self.by_lord.clear()
        self.post = None
        self.led.clear()
        self._pending_lead_home.clear()
        self.lord_out = False
        self.lord_nr = None
        self.held = False
        self.lord_safety = None
        self.ffa_ranking = []
        self.ffa_target = None
        self.sandwich = None
        self._enemy_last_combat.clear()
        self._enemy_last_lord_hp.clear()
        self.relief_plans = []
        self.campaign_out = set()
        self._campaign_target = None
        self._campaign_state = CampaignState()
        self._campaign_reconciled_pic = -1
        self._campaign_aborted_pic = -1
        self._campaign_last_count = 0
        self._secondary_front_units.clear()
        self._secondary_front_target = None
        self._explicit_target_units.clear()
        self._unit_kinds.clear()
        self._unit_uids.clear()
        self._siege_watchdog.clear()
        self._siege_stuck_now.clear()
        self.last_siege_escalation = None
        self._def_role_state.clear()
        self._harass_kiting_units.clear()
        self._ring_pullback_tick = None
        self.trouble = []

    @staticmethod
    def _unit_effective_reach(s, kind, table):
        """Conservative live shooting reach (tiles) strictly inside OpenSHC `_rangeSquared`.

        OpenSHC `acquireShootTarget.cpp:104-110`: for human-controlled seats
        (`currentPlayerFullIDArray[owner] != -1`), `UIT_UNIT_ATTACK_UNIT` returns `FALSE`
        when `dx^2 + dy^2 > _rangeSquared` — the shooter stands IDLE instead of walking in!
        Subtracting a 3-tile margin absorbs micro-tile rounding and moving targets.
        """
        raw_reach = None
        rules = s.get("rules")
        if rules is not None:
            unit_rng = getattr(rules, "unit_range", None) or getattr(
                rules, "unit_nominal_range", None
            )
            if isinstance(unit_rng, collections.abc.Mapping) and kind in unit_rng:
                cand = unit_rng[kind]
                if cand is not None and float(cand) > 0:
                    raw_reach = float(cand)
        if raw_reach is None:
            raw_reach = float(table["reach"].get(kind, 40))
        return max(4.0, raw_reach - 3.0)

    @staticmethod
    def _current_unit_uids(s):
        """Return `{unit_nr: uid}` combining `s["unit_uids"]` with `s["siege_engines"]` `uid` fields."""
        uids = {}
        for eng in s.get("siege_engines") or ():
            if isinstance(eng, collections.abc.Mapping):
                enr = eng.get("nr")
                euid = eng.get("uid")
                if enr is not None and euid is not None:
                    uids[enr] = euid
        raw_uids = s.get("unit_uids")
        if isinstance(raw_uids, collections.abc.Mapping):
            for nr, uid in raw_uids.items():
                if uid is not None:
                    uids[nr] = uid
        return uids

    @staticmethod
    def _snap_walkable_tile(s, tile, toward, ref_pos, max_dist, *, origin=None, kind=None):
        """Snap `tile` to a walkable tile staying strictly within `max_dist` of `ref_pos`.

        When `origin` (or `toward`) is known and `s["road"]` provides `.way`, validates that
        `road.way(kind, origin, cand)` returns a valid path (not `None`), returning `None`
        when `tile` (e.g. inside a closed 5x5 rock block) is unreachable so callers can rotate
        to another angle or candidate tile.
        """
        road = s.get("road")
        check_origin = origin if origin is not None else toward
        way_fn = getattr(road, "way", None) if road is not None else None
        way_kind = kind if kind is not None else ARAB_ARCHER
        orig_int = (
            (round(check_origin[0]), round(check_origin[1])) if check_origin is not None else None
        )

        def _reachable(cand):
            if not callable(way_fn) or orig_int is None:
                return True
            cand_int = (round(cand[0]), round(cand[1]))
            try:
                return way_fn(way_kind, orig_int, cand_int) is not None
            except Exception:
                return True

        if road is not None and hasattr(road, "footing"):
            try:
                snapped = road.footing(tile, toward)
            except Exception:
                snapped = None
            if (
                snapped is not None
                and math.hypot(snapped[0] - ref_pos[0], snapped[1] - ref_pos[1]) <= max_dist
                and _reachable(snapped)
            ):
                return tuple(snapped)
        ground_fn = s.get("ground")
        if callable(ground_fn):
            try:
                snapped_list = ground_fn([tile])
            except Exception:
                snapped_list = None
            if snapped_list and snapped_list[0] is not None:
                cand_tile = tuple(snapped_list[0])
                if math.hypot(
                    cand_tile[0] - ref_pos[0], cand_tile[1] - ref_pos[1]
                ) <= max_dist and _reachable(cand_tile):
                    return cand_tile
        if not _reachable(tile):
            return None
        return tile

    def _split_ranged_attack(
        self,
        s,
        units,
        target_nr,
        target_pos,
        mode,
        reason,
        place,
        table,
        *,
        snap_fn=None,
        front=None,
        role=None,
    ):
        """Split `units` into melee (`attack`), in-range shooters (`attack`), and out-of-range
        shooters (`move` to a walkable standoff tile inside `eff_reach * 0.80` of `target_pos`).

        Guarantees ZERO human-controlled shooters ever receive an out-of-range `attack` order
        that OpenSHC `acquireShootTarget.cpp:104-110` silently drops into IDLE, and reuses
        an existing valid standoff waypoint when the target shifted <= 4 tiles so chasing
        shooters do not churn move orders every look.
        """
        if not units:
            return []
        ranged_set = set((s.get("army") or {}).get("ranged", ()))
        kinds = s.get("kinds") or {}
        positions = s.get("positions") or {}
        shot_kinds = table.get("shots", ())

        melee_units = []
        ranged_units = []
        for nr in units:
            kind = kinds.get(nr)
            if nr in ranged_set or kind in _CAMPAIGN_RANGED or kind in shot_kinds:
                ranged_units.append(nr)
            else:
                melee_units.append(nr)

        result = []
        if melee_units:
            result.append(
                (
                    melee_units,
                    self._order(
                        s, mode, "attack", target_nr, reason, place, front=front, role=role
                    ),
                )
            )
        if not ranged_units:
            return result

        if target_pos is None:
            target_pos = (s.get("hostile") or {}).get(target_nr)
        if target_pos is None:
            result.append(
                (
                    ranged_units,
                    self._order(
                        s, mode, "attack", target_nr, reason, place, front=front, role=role
                    ),
                )
            )
            return result

        tx, ty = target_pos
        in_range = []
        out_by_reach: dict[int, list[int]] = {}
        for nr in ranged_units:
            pos = positions.get(nr)
            if pos is None:
                in_range.append(nr)
                continue
            eff_reach = self._unit_effective_reach(s, kinds.get(nr), table)
            if math.hypot(pos[0] - tx, pos[1] - ty) <= eff_reach:
                in_range.append(nr)
            else:
                out_by_reach.setdefault(max(4, int(round(eff_reach))), []).append(nr)

        if in_range:
            result.append(
                (
                    in_range,
                    self._order(
                        s, mode, "attack", target_nr, reason, place, front=front, role=role
                    ),
                )
            )
        for bucket_reach, group in sorted(out_by_reach.items()):
            located = [nr for nr in group if nr in positions]
            origin = centre(located, positions) if located else (s.get("home") or (tx, ty))
            standoff_dist = max(4.0, float(bucket_reach) * 0.80)
            dx, dy = origin[0] - tx, origin[1] - ty
            dist = math.hypot(dx, dy) or 1.0
            scale = min(1.0, standoff_dist / dist)
            raw_wp = (
                max(6, min(393, round(tx + dx * scale))),
                max(6, min(393, round(ty + dy * scale))),
            )
            sample_kind = kinds.get(group[0], ARAB_ARCHER)
            base_angle = math.atan2(origin[1] - ty, origin[0] - tx)
            wp = None
            for deg in (0, 30, -30, 60, -60, 90, -90, 120, -120):
                if deg == 0:
                    cand_raw = raw_wp
                else:
                    ang = base_angle + math.radians(deg)
                    cand_raw = (
                        max(6, min(393, round(tx + standoff_dist * math.cos(ang)))),
                        max(6, min(393, round(ty + standoff_dist * math.sin(ang)))),
                    )
                if snap_fn is not None:
                    try:
                        cand = snap_fn(
                            cand_raw,
                            origin,
                            target_pos,
                            float(bucket_reach),
                            origin=origin,
                            kind=sample_kind,
                        )
                    except TypeError:
                        cand = snap_fn(cand_raw, origin, target_pos, float(bucket_reach))
                else:
                    cand = self._snap_walkable_tile(
                        s,
                        cand_raw,
                        origin,
                        target_pos,
                        float(bucket_reach),
                        origin=origin,
                        kind=sample_kind,
                    )
                if cand is not None and math.hypot(cand[0] - tx, cand[1] - ty) <= float(
                    bucket_reach
                ):
                    wp = cand
                    break
            if wp is None:
                wp = raw_wp
            # Hysteresis (Opus P2 #5): reuse an existing valid standoff waypoint when the target
            # shifted only slightly so chasing shooters do not churn move orders every look.
            reused_by_wp: dict[tuple[int, int], list[int]] = {}
            fresh_group: list[int] = []
            max_reuse_reach = float(bucket_reach) * 0.90
            for nr in group:
                prev = self.given.get(nr)
                if (
                    prev is not None
                    and prev[0] == "move"
                    and isinstance(prev[1], (tuple, list))
                    and len(prev[1]) == 2
                ):
                    pg = (int(prev[1][0]), int(prev[1][1]))
                    if math.hypot(pg[0] - tx, pg[1] - ty) <= max_reuse_reach and (
                        distance(pg, wp) <= 4
                    ):
                        reused_by_wp.setdefault(pg, []).append(nr)
                        continue
                fresh_group.append(nr)
            for pg, sub in sorted(reused_by_wp.items()):
                result.append(
                    (sub, self._order(s, mode, "move", pg, reason, place, front=front, role=role))
                )
            if fresh_group:
                result.append(
                    (
                        fresh_group,
                        self._order(s, mode, "move", wp, reason, place, front=front, role=role),
                    )
                )
        return result

    def _fight(self, s=None):
        """Return active combat table for this picture (`s["fight"]` > `s["rules"]` > `self.fight` > `FIGHT`)."""
        if s is not None:
            if s.get("fight") is not None:
                return s["fight"]
            if s.get("rules") is not None:
                return fight_for_rules(s["rules"])
        return self.fight if self.fight is not None else FIGHT

    def _ranged_reach(self, s, ranged=None, table=None):
        """Resolve live maximum shooter reach (tiles) for `ranged` under active combat rules."""
        active = self._fight(s) if table is None else table
        if active is not FIGHT:
            kinds = s.get("kinds") or {}
            pool = ranged if ranged is not None else (s.get("army") or {}).get("ranged", ())
            reach_map = active["reach"]
            reaches = [reach_map[kinds[nr]] for nr in pool if kinds.get(nr) in reach_map]
            if reaches:
                return max(reaches)
        return s.get("reach", 0)

    def _live_shooters(self, s, table=None):
        """Enemy shooters `[(tile, reach)]` using live `table["reach"]` when modded rules are active."""
        active = self._fight(s) if table is None else table
        raw = s.get("shooters", ())
        if active is FIGHT:
            return raw
        hostile = s.get("hostile")
        hostile_kinds = s.get("hostile_kinds")
        if hostile and hostile_kinds:
            reach_map = active["reach"]
            from_hostile = [
                (pos, reach_map[hostile_kinds[nr]])
                for nr, pos in hostile.items()
                if hostile_kinds.get(nr) in reach_map
            ]
            if from_hostile:
                return from_hostile
        return raw

    def _part(self, name, decide, s):
        """What her strikes or her raids decide. A part in which something goes wrong gives no orders at this picture, and her
        starter says so: her defence does not wait for it. An enemy who was beaten while her assassins stood in his
        castle had taken every order from all her fighters (the eleventh checker's R1, 26.12.2026)."""
        try:
            return decide(s)
        except Exception as error:  # whatever it is: it must not cost her the defence
            tb = error.__traceback__
            while tb is not None and tb.tb_next is not None:
                tb = tb.tb_next
            if tb is not None:
                fname = os.path.basename(tb.tb_frame.f_code.co_filename)
                lineno = tb.tb_lineno
                msg = f"{type(error).__name__} ({fname}:{lineno}): {error}"
            else:
                msg = f"{type(error).__name__}: {error}"
            self.trouble.append((name, msg))
            return []

    def decide(self, s):
        """The new orders for this picture. Without the list of units she changes nothing and forgets nothing."""
        self.strikes.told()
        if s["blind"] or s["home"] is None:
            return []
        melee, ranged, raiders = (s["army"][part] for part in ("melee", "ranged", "raiders"))
        mobile_siege = self._mobile_siege_units(s)
        self.melee = tuple(melee)
        mine = melee + ranged + raiders + mobile_siege
        if s.get("lord_unit"):
            mine = [*mine, s["lord_unit"]["nr"]]
        mine_set = set(mine)
        # Evict stale state for any unit slot whose kind or entity UID changed (UID reuse, e.g. Slave -> Catapult)
        cur_kinds = s.get("kinds") or {}
        cur_ms_kinds = s.get("mobile_siege_kinds") or {}
        cur_uids = self._current_unit_uids(s)
        reused = set()
        for nr in mine_set:
            new_kind = cur_ms_kinds.get(nr, cur_kinds.get(nr))
            prev_kind = self._unit_kinds.get(nr)
            new_uid = cur_uids.get(nr)
            prev_uid = self._unit_uids.get(nr)
            if (prev_kind is not None and new_kind is not None and prev_kind != new_kind) or (
                prev_uid is not None and new_uid is not None and prev_uid != new_uid
            ):
                reused.add(nr)
            if new_kind is not None:
                self._unit_kinds[nr] = new_kind
            if new_uid is not None:
                self._unit_uids[nr] = new_uid
        for dead in [nr for nr in self._unit_kinds if nr not in mine_set]:
            self._unit_kinds.pop(dead, None)
            self._unit_uids.pop(dead, None)
            self._siege_watchdog.pop(dead, None)
            self._def_role_state.pop(dead, None)
            self._harass_kiting_units.discard(dead)
            self._pending_lead_home.pop(dead, None)
            self._secondary_front_units.discard(dead)
            self._explicit_target_units.discard(dead)
        for nr in reused:
            self.given.pop(nr, None)
            self.stood.pop(nr, None)
            self.told.pop(nr, None)
            self.led.pop(nr, None)
            self._pending_lead_home.pop(nr, None)
            self._siege_watchdog.pop(nr, None)
            self._def_role_state.pop(nr, None)
            self._harass_kiting_units.discard(nr)
            self.marks.pop(nr, None)
            self.ring.pop(nr, None)
            self.by_lord.discard(nr)
            self.campaign_out.discard(nr)
            self._campaign_state.unit_ids.discard(nr)
            self._campaign_state.recalled_home_units.discard(nr)
            self._secondary_front_units.discard(nr)
            self._explicit_target_units.discard(nr)
        self._siege_stuck_now = set()
        self.given = {nr: aim for nr, aim in self.given.items() if nr in mine_set}
        self.stood = {nr: tile for nr, tile in self.stood.items() if nr in self.given}
        self.told = {nr: told for nr, told in self.told.items() if nr in self.given}
        self._def_role_state = {
            nr: st_role for nr, st_role in self._def_role_state.items() if nr in mine_set
        }
        self._harass_kiting_units &= mine_set
        mobile_watchdog_ids = {
            nr
            for nr in mobile_siege
            if cur_ms_kinds.get(nr, cur_kinds.get(nr)) in _MOBILE_SIEGE_ARTILLERY
        }
        self._siege_watchdog = {
            nr: wd for nr, wd in self._siege_watchdog.items() if nr in mobile_watchdog_ids
        }
        self.pictures += 1
        self._bury(melee, ranged)
        self._weed(s)
        self.trouble = []
        s = dict(s, posted=self.afield())
        # whether everybody is needed at her keep: her strikes wait for that, and for no less (strike.py, _set_off)
        self._beside_lord(s)
        emergency_veto = bool(s.get("mind_emergency_defense") or s.get("emergency_defense"))
        self.held = emergency_veto or (s["me"] in s["threats"] and self._lord_in_danger(s))
        if self.is_ffa(s) or bool(s.get("ffa_meta")):
            self.evaluate_ffa(s)
        else:
            self.ffa_ranking = []
            self.ffa_target = None
            self.sandwich = None
        offense_locked = self._defense_lock_active(s, include_held=False)
        striking = [] if offense_locked else self._part("strike", self._strike, s)
        out = self.strikes.out
        if out:
            # who is on a strike has nothing to do with what follows: her defence and her guard at home
            melee = [nr for nr in melee if nr not in out]
            s = dict(s, army=dict(s["army"], melee=melee))
        # Reconcile persistent campaign AND secondary-front ownership BEFORE _tasks() so
        # committed offensive units are excluded from ordinary guard_home, raid_at_home, and
        # discretionary tasks unless an explicit recall/crisis condition aborts them.
        self._reconcile_campaign(s, melee, ranged)
        self._reconcile_secondary_front(s, melee, ranged)
        self._campaign_reconciled_pic = self.pictures
        committed_fronts = set(self._campaign_state.unit_ids) | set(self._secondary_front_units)
        if committed_fronts:
            tasks_melee = [nr for nr in melee if nr not in committed_fronts]
            tasks_ranged = [nr for nr in ranged if nr not in committed_fronts]
            s_tasks = dict(s, army=dict(s["army"], melee=tasks_melee, ranged=tasks_ranged))
        else:
            tasks_melee, tasks_ranged, s_tasks = melee, ranged, s
        plan = self._tasks(s_tasks)
        used = {nr for units, _order in plan for nr in units}
        rest = [nr for nr in tasks_melee if nr not in used]
        gather = beside(s["home"])
        # her assassins wait out where her farms are, whether a strike is planned or not
        idle = [nr for nr in rest if s["kinds"].get(nr) == ASSASSIN]
        for tile, men in self._pairs(self.lookouts.told(s, idle, not self._stalked(s))):
            plan.append((men, self._order(s, "guard", "move", tile, "watches_farms", s["me"])))
        rest = [nr for nr in rest if nr not in self.lookouts.at]
        # her assassins at home wait for the others the next strike takes, everybody else guards her keep
        enemy = self.strikes.waits_against()
        told = set(self.strikes.waits(s)) if enemy is not None else set()
        waiting = [nr for nr in rest if nr in told]
        spades = [nr for nr in self.strikes.spades if nr in raiders and enemy is not None]
        if waiting or spades:
            why = "gather_for_strike"
            plan.append((waiting + spades, self._order(s, "guard", "guard", gather, why, enemy)))
        rest = [nr for nr in rest if nr not in told]
        by_lord = [nr for nr in rest if nr in self.by_lord]
        if by_lord:
            whom = s["lord_guard"][0]
            plan.append((by_lord, self._order(s, "guard", "move", self.post, "guards_lord", whom)))
        rest = [nr for nr in rest if nr not in self.by_lord]
        garrisoned = set(s.get("garrisoned_units") or ())
        on_keep = [nr for nr in tasks_ranged if nr not in used]
        cover_pool = [nr for nr in on_keep if nr not in garrisoned and nr not in self.riders.out]
        plan += self._part("strike", lambda seen: self._cover(seen, cover_pool), s)
        on_keep = [nr for nr in on_keep if nr not in self.escort.out]
        ride_pool = [nr for nr in on_keep if nr not in garrisoned]
        plan += self._part("riders", lambda seen: self._ride(seen, ride_pool), s)
        on_keep = [nr for nr in on_keep if nr not in self.riders.out]
        camp_plan = self._part("campaign", lambda seen: self._campaign(seen, rest, on_keep), s)
        if camp_plan:
            rest = [nr for nr in rest if nr not in self.campaign_out]
            on_keep = [nr for nr in on_keep if nr not in self.campaign_out]
        if garrisoned:
            rest = [nr for nr in rest if nr not in garrisoned]
            on_keep = [nr for nr in on_keep if nr not in garrisoned]
        sec_plan = self._part(
            "secondary_front",
            lambda seen: self._secondary_front(seen, rest, on_keep, camp_plan, garrisoned),
            s,
        )
        if camp_plan:
            if sec_plan:
                camp_plan = [
                    (
                        u_list,
                        dict(
                            ord_d,
                            because=dict(ord_d["because"], front="primary"),
                        ),
                    )
                    for u_list, ord_d in camp_plan
                    if u_list
                ]
            plan += camp_plan
        if sec_plan:
            plan += sec_plan
            rest = [nr for nr in rest if nr not in self._secondary_front_units]
            on_keep = [nr for nr in on_keep if nr not in self._secondary_front_units]
        plan.append((rest, self._order(s, "guard", "guard", gather, "guard_home", s["me"])))
        for tile, men in self._pairs(self._ring(s, on_keep)):
            plan.append((men, self._order(s, "guard", "move", tile, "rings_home", s["me"])))
        on_keep = [nr for nr in on_keep if nr not in self.ring]
        plan.append((on_keep, self._order(s, "guard", "guard", s["home"], "guard_home", s["me"])))
        digging = self._part("moat", self._dig, s)
        raiding = [] if offense_locked else self._part("raid", self._raid, self.without_diggers(s))
        plan += striking + raiding + digging
        self.playing = {order["mode"] for units, order in plan if units} or {"guard"}
        self.mode = min(self.playing, key=RANK.index)
        orders, everybody = [], s
        hers = self._part("lord", lambda seen: self._lord(seen, plan), s)
        if hers:
            lord = s["lord_unit"]
            idle = [*s["idle"], lord["nr"]] if lord.get("idle") else s["idle"]
            tiles = {**s["positions"], lord["nr"]: (lord["x"], lord["y"])}
            s = dict(s, positions=tiles, idle=idle)
        urgent_home = bool(self.held or s["me"] in s.get("threats", ()))
        now_tick = int(s.get("tick", 0))
        planned_all = self._sent_out(s, plan) + hers
        for units, order in planned_all:
            aim = (order["verb"], order[AIM[order["verb"]]])
            reason = order["because"]["reason"]
            new = [nr for nr in units if self.given.get(nr) != aim or self._stalled(s, nr, aim)]
            if not new:
                continue
            # Defensive reassignment hysteresis: damp non-urgent guard_home <-> rings_home <->
            # raid_at_home oscillation without ever delaying urgent threats or safety pull-backs.
            if not urgent_home and reason in _DEFENSE_NONURGENT:
                damped = []
                for nr in new:
                    prev_aim = self.given.get(nr)
                    prev_reason, prev_tick = self._def_role_state.get(nr, (None, None))
                    within_dwell = (
                        prev_tick is not None and 0 < now_tick - prev_tick < _DEFENSE_REASSIGN_DWELL
                    )
                    if prev_aim is not None and within_dwell and prev_reason in _DEFENSE_NONURGENT:
                        # Safety pull-backs to guard_home are ALWAYS allowed immediately;
                        # damp rapid re-expansion into rings_home or rings_home tile churn!
                        if reason == "rings_home" and prev_reason in (
                            "guard_home",
                            "raid_at_home",
                            "rings_home",
                        ):
                            continue
                    damped.append(nr)
                new = damped
                if not new:
                    continue
            for nr in new:
                times = self.told[nr][2] + 1 if self.given.get(nr) == aim and nr in self.told else 0
                self.told[nr] = [self.pictures, None, times]
                self._def_role_state[nr] = (reason, now_tick)
            self.given.update(dict.fromkeys(new, aim))
            self.stood.update({nr: s["positions"][nr] for nr in new if nr in s["positions"]})
            if order["verb"] == "attack":
                self.struck[order["target"]] = (s["tick"], 1)
            orders.append(dict(order, units=new))
        # Maintain authoritative explicit-target ownership set across observations (persisting
        # through deduplication so Stage-2 focus-fire/garrison loops never steal Council targets).
        explicit_now = set(self._secondary_front_units) | set(self.marks)
        for units, order in planned_all:
            if order["verb"] in ("attack", "raze", "attack_ground"):
                explicit_now.update(units)
        for nr, aim in self.given.items():
            if aim[0] in ("attack", "raze", "attack_ground"):
                explicit_now.add(nr)
        self._explicit_target_units = {nr for nr in explicit_now if nr in mine_set}
        news = {nr for order in orders for nr in order["units"]}
        self._part("way home", lambda seen: self._lead_home(seen, news), everybody)
        return orders

    def _lord(self, s, plan):
        """What her own lord does: he goes himself at an enemy at her keep whom nobody of hers goes at (`plan`), and at a lord there in any
        case, as long as he surely wins alone against everybody who stands there or comes. Surely: even when it costs him as
        much more than reckoned as her storms did in the worst case (aims.LUCK), he has at least half of his health left - when he falls
        the match is lost. That is reckoned anew at every look: when it does not hold any more, or nobody is left, he goes
        back to his keep. Until 30.12.2026 he never left it: he stood above while a lord with hardly any health left
        tore down what was around him. Whether that is worth more than to stay is not reckoned."""
        lord, home = s.get("lord_unit"), s["home"]
        if not lord:
            return []
        nr, at = lord["nr"], (lord["x"], lord["y"])
        mind_hold_lord = s.get("lord_order") == "lord_hold_keep"
        there = {unit["nr"]: unit for unit in self._targets(s["threats"].get(s["me"], ()))}
        taken = {order["target"] for units, order in plan if units and order["verb"] == "attack"}
        table = self._fight(s)
        foes = [
            foe
            for foe, unit in there.items()
            if unit["type"] in table["health"] and (unit["type"] == LORD or foe not in taken)
        ]
        if not mind_hold_lord and foes and self._lord_wins(s, lord, at):
            before = self.given.get(nr, ("", None))[1]

            def first(foe):
                tile = there[foe]["x"], there[foe]["y"]
                return there[foe]["type"] != LORD, foe != before, distance(tile, at), foe

            foe = min(foes, key=first)
            self.lord_out = True
            self.lord_nr = nr
            order = self._order(s, "defend", "attack", foe, "lord_fights", there[foe]["owner"])
            return [([nr], dict(order, lord=True))]
        away = distance(at, home)
        if away > LORD_AT_HOME or (self.lord_out and away > KEEP_TILES):
            self.lord_nr = None
            order = self._order(s, "guard", "guard", home, "lord_returns", s["me"])
            return [
                ([nr], dict(order, first=True))
            ]  # like a click: only that takes him out of a fight
        self.lord_out = False
        self.lord_nr = None
        self.given.pop(nr, None)
        return []

    def _lord_wins(self, s, lord, at):
        """Whether her lord stays above the dynamic Lord-HP-scaled safety threshold (`fortress.lord_may_engage`)
        after fighting alone against all threats at her keep, even in the worst case (`aims.LUCK[-1]`)."""
        table = self._fight(s)
        his, tiles, health = self._at_her_keep(s), s.get("hostile", {}), lord["health"]
        far = min((distance(tiles[foe], at) for foe in his if foe in tiles), default=None)
        owners = {unit["nr"]: unit["owner"] for unit in s["threats"].get(s["me"], ())}
        known, full = s.get("lords_health", {}), table["health"][LORD]
        lords = [known.get(owners.get(foe), full) for foe, kind in his.items() if kind == LORD]
        left = battle.lord_left(health, collections.Counter(his.values()), table, far, lords)
        active_enemies = max(
            1,
            len({u["owner"] for u in s["threats"].get(s["me"], ())})
            or len([e for e in s.get("enemies", ()) if e in s.get("keeps", {})]),
        )
        under_ranged = any(kind in table["shots"] for kind in his.values())
        decision = fortress.lord_may_engage(
            current_hp=int(health),
            max_hp=int(full),
            expected_damage=max(0.0, float(health - left)),
            worst_case_mult=float(strike.aims.LUCK[-1]),
            active_enemies=active_enemies,
            under_ranged_fire=under_ranged,
        )
        self.lord_safety = decision
        min_hp_frac = s.get("lord_sortie_min_hp_frac")
        if min_hp_frac is not None:
            hp_frac = float(health) / float(max(1, full))
            if hp_frac < max(float(fortress.CRITICAL_LORD_HP_RATIO), float(min_hp_frac)):
                return False
        return left > 0 and decision.allowed

    @staticmethod
    def is_ffa(s):
        """True iff >= 2 distinct hostile teams exist (team 0 = solo FFA seat).

        A 1v3 allied coalition (`teams={1: 1, 2: 2, 3: 2, 4: 2}`) has only 1 distinct hostile
        team (team 2) and is NOT an FFA even when `allies` is empty. When `teams` is omitted,
        falls back to treating multi-enemy matches with no allies as FFA.
        """
        enemies = [e for e in s.get("enemies", ()) if e in (s.get("keeps") or {})]
        if len(enemies) < 2:
            return False
        teams = s.get("teams")
        if not teams:
            return not s.get("allies")
        hostile_teams = set()
        for e in enemies:
            t = int(teams.get(e, 0))
            hostile_teams.add(("solo", e) if t <= 0 else ("team", t))
        return len(hostile_teams) >= 2

    def evaluate_ffa(self, s):
        """Score multi-enemy / 4-corner FFA targets and sandwich pressure via `diplomacy` (strictly public state)."""
        home = s.get("home")
        keeps = s.get("keeps") or {}
        enemies = [e for e in s.get("enemies", ()) if e in keeps]
        if home is None or not enemies:
            self.ffa_ranking = []
            self.ffa_target = None
            self.sandwich = None
            return [], None

        table = self._fight(s)
        tick = int(s.get("tick", 0))
        full_lord = table["health"][LORD]
        lords_hp = s.get("lords_health") or {}
        defence = s.get("defence") or {}
        defence_kinds = s.get("defence_kinds") or {}
        field = s.get("field") or {}
        approaching = s.get("approaching") or {}
        houses = s.get("houses") or {}
        enemy_forts = s.get("enemy_fortifications") or {}
        enemy_eco = s.get("enemy_economy") or {}
        threats_me = (s.get("threats") or {}).get(s["me"], ())
        threats_count: dict[int, int] = {}
        for u in threats_me:
            owner = u["owner"]
            threats_count[owner] = threats_count.get(owner, 0) + 1
        bands = s.get("bands") or ()
        ffa_meta = s.get("ffa_meta") or {}

        opponents = []
        for slot in sorted(enemies):
            meta = ffa_meta.get(slot) or {}
            slot_bands = [b for b in bands if b.get("owner") == slot]
            if "visible_army" in meta:
                vis_army = float(meta["visible_army"])
            else:
                # Opus #1: discount an enemy's home-defense strength when its visible combat units
                # are far away from its own keep (e.g. fighting a neighbor!), making distracted
                # targets properly attractive instead of counting away armies at 100% home defense.
                own_keep = tuple(keeps[slot])
                home_def_cnt = float(defence.get(slot, 0))
                raw_field_cnt = float(field.get(slot, 0))
                if slot_bands:
                    band_field_units = 0.0
                    weighted_field = 0.0
                    for b in slot_bands:
                        b_cnt = float(len(b.get("units") or ()))
                        if b_cnt <= 0.0:
                            continue
                        b_dist_own = distance(tuple(b["centre"]), own_keep)
                        if b_dist_own <= HOME_RADIUS:
                            continue  # already counted in `defence[slot]`
                        band_field_units += b_cnt
                        if b_dist_own > 2 * HOME_RADIUS:
                            # Far away (e.g. fighting another neighbor): heavy home-defense discount
                            w = 0.25
                        else:
                            w = 0.60
                        weighted_field += b_cnt * w
                    unaccounted_field = max(0.0, raw_field_cnt - band_field_units)
                    vis_army = home_def_cnt + weighted_field + unaccounted_field * 0.45
                else:
                    # Field units without detailed band positions are already outside HOME_RADIUS
                    # of their own keep: discount them relative to standing keep defenders.
                    vis_army = home_def_cnt + raw_field_cnt * 0.45
            house_count = sum(1 for h in houses.values() if getattr(h, "owner", None) == slot)
            default_eco = enemy_eco.get(slot) if slot in enemy_eco else house_count
            vis_eco = float(meta.get("visible_economy", max(1.0, float(default_eco or 0.0))))
            if "fortification_score" in meta:
                fort_score = float(meta["fortification_score"])
            else:
                def_k = defence_kinds.get(slot) or {}
                ranged_def = sum(
                    cnt * (3.0 if k in (41, 61) else 0.75)
                    for k, cnt in def_k.items()
                    if k in table["shots"] or k in (41, 61)
                )
                fort_raw = _fortification_score(enemy_forts.get(slot, 0.0))
                fort_score_hint = float((s.get("enemy_fortification_scores") or {}).get(slot, 0.0))
                fort_score = max(fort_raw, fort_score_hint) + ranged_def
            lord_hp = int(meta.get("lord_hp", lords_hp.get(slot, full_lord)))
            lord_max = int(meta.get("lord_max_hp", full_lord))

            # Spatial field pressure telemetry: distinguish real approaching / pressuring armies
            # from 1-2 stray idle units standing in the field near an opponent's own castle.
            app_cnt = int(approaching.get(slot, 0))
            home_threat_cnt = threats_count.get(slot, 0)
            nearest_dist: float | None = None
            field_pressure = 0.0
            for b in slot_bands:
                b_cnt = len(b.get("units") or ())
                b_dist = math.dist(tuple(b["centre"]), tuple(home))
                if nearest_dist is None or b_dist < nearest_dist:
                    nearest_dist = b_dist
                if (
                    b.get("at_her_keep")
                    or b.get("heads_for") == s["me"]
                    or b.get("comes")
                    or b_dist <= 110.0
                ):
                    field_pressure += float(b_cnt)
            if home_threat_cnt > 0:
                field_pressure = max(field_pressure, float(home_threat_cnt))
                nearest_dist = (
                    min(nearest_dist, float(HOME_RADIUS))
                    if nearest_dist is not None
                    else float(HOME_RADIUS)
                )
            elif app_cnt > 0:
                field_pressure = max(field_pressure, float(app_cnt))

            if "approaching_us" in meta:
                coming = bool(meta["approaching_us"])
            else:
                coming = app_cnt >= 3 or home_threat_cnt >= 3

            if "ticks_since_combat" in meta:
                ticks_quiet = int(meta["ticks_since_combat"])
            else:
                prev_hp = self._enemy_last_lord_hp.get(slot, lord_hp)
                combat_now = (
                    coming or field_pressure >= 5.0 or home_threat_cnt >= 3 or lord_hp < prev_hp
                )
                if combat_now:
                    self._enemy_last_combat[slot] = tick
                self._enemy_last_lord_hp[slot] = lord_hp
                if slot in self._enemy_last_combat:
                    ticks_quiet = max(0, tick - self._enemy_last_combat[slot])
                else:
                    # Never seen in combat yet -> do NOT treat early ticks (< 1600) as active combat!
                    ticks_quiet = max(tick, 2000)

            has_spatial = "approaching_us" not in meta and "ticks_since_combat" not in meta
            opponents.append(
                diplomacy.FfaOpponentState(
                    slot=slot,
                    keep=tuple(keeps[slot]),
                    visible_army=vis_army,
                    fortification_score=fort_score,
                    visible_economy=vis_eco,
                    lord_hp=lord_hp,
                    lord_max_hp=lord_max,
                    ticks_since_combat=ticks_quiet,
                    approaching_us=coming,
                    alive=True,
                    field_threat=field_pressure,
                    pressure_dist=nearest_dist,
                    has_spatial_telemetry=has_spatial,
                )
            )

        our_power = float(len(s["army"]["melee"]) + len(s["army"]["ranged"]))
        ranking = diplomacy.score_ffa_targets(tuple(home), opponents, our_power)
        sandwich = diplomacy.evaluate_ffa_sandwich(tuple(home), opponents)
        self.ffa_ranking = ranking
        self.ffa_target = ranking[0].slot if ranking else None
        self.sandwich = sandwich
        return ranking, sandwich

    def strike_context(self, s):
        """Picture context handed to `Strikes` / `Aims` carrying FFA target priority weights and sandwich lock."""
        ctx = dict(s, unreachable=self.out_of_reach)
        ffa_active = self.is_ffa(s) or bool(s.get("ffa_meta"))
        multi_front_approaching = (
            sum(1 for e in s.get("enemies", ()) if (s.get("approaching") or {}).get(e, 0) > 0) >= 2
        )
        suppress_sandwich = bool(
            self.sandwich
            and self.sandwich.suppress_offense
            and (ffa_active or multi_front_approaching)
        )
        ctx["held_at_home"] = bool(getattr(self, "held", False) or suppress_sandwich)
        if ffa_active and len(self.ffa_ranking) >= 2:
            scores = [r.priority for r in self.ffa_ranking]
            lo, hi = min(scores), max(scores)
            span = hi - lo
            if span > 1.0:
                ctx["ffa_weights"] = {
                    r.slot: round(0.45 + 1.10 * ((r.priority - lo) / span), 4)
                    for r in self.ffa_ranking
                }
            ctx["ffa_priority_order"] = tuple(r.slot for r in self.ffa_ranking)
        return ctx

    def ally_relief_plans(self, s, taken=()):
        """Compute proactive ETA-based 2v2 ally relief plans via `diplomacy.plan_ally_relief`."""
        home = s.get("home")
        allies = s.get("allies") or ()
        bands = s.get("bands") or ()
        keeps = s.get("keeps") or {}
        if home is None or not allies or not bands or s.get("blind"):
            self.relief_plans = []
            return []

        positions = s.get("positions") or {}
        kinds = s.get("kinds") or {}
        taken_set = set(taken)
        active_helpers = set(self.helpers["units"]) if self.helpers else set()
        my_units = []
        for nr in (*s["army"]["melee"], *s["army"]["ranged"]):
            if nr in taken_set or nr not in positions:
                continue
            if nr not in active_helpers and distance(positions[nr], home) > HOME_RADIUS:
                continue
            pos = positions[nr]
            my_units.append(
                {
                    "nr": nr,
                    "type": kinds.get(nr, ARAB_SWORDSMAN),
                    "x": pos[0],
                    "y": pos[1],
                }
            )
        if not my_units:
            self.relief_plans = []
            return []

        guard_kinds = s.get("guard_kinds") or {}
        guards = s.get("guards") or {}
        ally_def = {}
        for slot in allies:
            if slot in guard_kinds:
                ally_def[slot] = float(
                    sum(
                        count * diplomacy._unit_power(int(k))
                        for k, count in guard_kinds[slot].items()
                        if k != LORD
                    )
                )
            else:
                ally_def[slot] = float(guards.get(slot, 0))

        full_lord = self._fight(s)["health"][LORD]
        lords_hp = s.get("lords_health") or {}
        ally_lord_ratio = {slot: lords_hp[slot] / full_lord for slot in allies if slot in lords_hp}

        plans = diplomacy.plan_ally_relief(
            me=s["me"],
            my_keep=tuple(home),
            teams=s.get("teams") or {},
            keeps=keeps,
            my_units=my_units,
            enemy_bands=bands,
            ally_defense_power=ally_def,
            ally_lord_hp_ratio=ally_lord_ratio,
            own_lord_in_danger=bool(getattr(self, "held", False)),
            my_team=s.get("team"),
            allies=allies,
        )
        self.relief_plans = plans
        return plans

    def _lead_home(self, s, news):
        """Whoever is sent home, or to where he waits at her farms, does not walk into a fire or straight along under arrows: her
        quick hand leads him on the way that costs him least, with a turn every other tile while they shoot at him
        (cover.Scene.home, weave.py), and takes him out of a fight that holds him there. This holds for every kind of hers alike.
        Who goes at somebody has his way from strike.py, raid.py or escort.py. Until 30.12.2026 only assassins on a strike had
        it: her slaves went straight back from every raid. And the game finds a way around the fires once, when it hears the
        order: of the men sent home from a fallen lord some walked into ground that had caught fire since, and two stood at blows
        in it for 250 ticks (belege/2026-12-30_partie-umkehren, im_feuer_wer.txt). `news`: who has got a new order at this look."""
        known, self.led, scene = self.led, {}, s.get("scene")
        if scene is None:
            return []
        busy = self.strikes.out | set(self.raids.goals) | set(self.escort.out) | self.riders.out
        stuck_siege = self._siege_stuck_now
        scene_obj = None
        pending_new = []
        active_candidates = set()
        reconsider = set(news) | set(self._pending_lead_home)
        for nr, (verb, goal) in self.given.items():
            here = s["positions"].get(nr)
            if verb not in ("guard", "move") or nr in busy or nr in stuck_siege or here is None:
                continue
            if distance(here, goal) <= ARRIVED:
                continue
            active_candidates.add(nr)
            way = known[nr] if nr in known and known[nr][0] == goal else None
            if scene_obj is None:
                scene_obj = scene()
            here_t = tuple(here)
            if way:
                if scene_obj is None:
                    self.led[nr] = way
                    self._pending_lead_home.pop(nr, None)
                    continue
                near = min(range(len(way[1])), key=lambda n: distance(way[1][n], here_t))
                if not any(map(scene_obj.burns, way[1][near:])):
                    self.led[nr] = way
                    self._pending_lead_home.pop(nr, None)
                    continue
            kind = s["kinds"].get(nr)
            if scene_obj is not None:
                danger = scene_obj if kind == ASSASSIN else scene_obj.seen_by_all()
                fire = scene_obj.fire_near(here_t, strike.THERE)
                in_harm = bool(fire or danger.harm(here_t))
            else:
                in_harm = False
            is_new = nr in reconsider
            if not (way or in_harm or is_new):
                continue
            defer_age = self._pending_lead_home.get(nr, 0)
            pending_new.append(
                (0 if in_harm else 1, -defer_age, nr, kind, here_t, goal, way, is_new, in_harm)
            )
        # Drop any pending unit that is no longer moving/guarding or has arrived
        for stale in list(self._pending_lead_home):
            if stale not in active_candidates:
                del self._pending_lead_home[stale]
        # Astra P0.4: Prioritize endangered units (highest value & closest to goal first, with strict
        # defer aging), and enforce hard per-look budgets on BOTH new distinct reverse-tree searches
        # (`_LEAD_HOME_MAX_HARM_NEW_GOALS`) AND expensive `weave.corners` calls
        # (`_LEAD_HOME_MAX_WEAVE_CALLS`). Remaining endangered units get immediate fast direct
        # safe-step retreat waypoints so ZERO units freeze while eliminating 7-10s planning stalls!
        pending_new.sort(
            key=lambda item: (
                item[0],
                item[1],
                -_DEFAULT_COMBAT_COST.get(item[3], 50.0),
                distance(item[4], item[5]),
                item[2],
            )
        )
        searched_goals = set()
        non_harm_new_goals = 0
        harm_new_goals = 0
        weave_calls = 0
        weave_cache = {}
        for _prio, _neg_age, nr, kind, here_t, goal, way, is_new, in_harm in pending_new:
            goal_t = tuple(goal)
            goal_key = (goal_t, kind == ASSASSIN)
            if not in_harm and goal_key not in searched_goals:
                if (
                    len(searched_goals) >= _LEAD_HOME_MAX_NEW_GOALS
                    and non_harm_new_goals >= _LEAD_HOME_MIN_NON_HARM_GOALS
                ):
                    self._pending_lead_home[nr] = self._pending_lead_home.get(nr, 0) + 1
                    if way:
                        self.led[nr] = way
                    continue
                non_harm_new_goals += 1
            elif in_harm and goal_key not in searched_goals:
                if harm_new_goals >= _LEAD_HOME_MAX_HARM_NEW_GOALS:
                    # Immediate fast direct safe-step retreat so this endangered unit never freezes,
                    # and keep it queued to upgrade to a full route on the next look.
                    self._pending_lead_home[nr] = self._pending_lead_home.get(nr, 0) + 1
                    fast_way = self._fast_safe_step_retreat(scene_obj, kind, here_t, goal)
                    if fast_way is not None:
                        self.led[nr] = fast_way
                    elif way:
                        self.led[nr] = way
                    continue
                harm_new_goals += 1
            searched_goals.add(goal_key)
            allow_weave = weave_calls < _LEAD_HOME_MAX_WEAVE_CALLS
            if self._way_home is Council._way_home:
                if scene_obj is None:
                    computed, did_weave = None, False
                else:
                    computed, did_weave = self._way_home(
                        scene_obj,
                        kind,
                        here_t,
                        goal,
                        nr,
                        way,
                        is_new,
                        allow_weave=allow_weave,
                        weave_cache=weave_cache,
                        _report_weave=True,
                    )
            else:
                computed = self._way_home(scene_obj, kind, here_t, goal, nr, way, is_new)
                did_weave = False
            if did_weave:
                weave_calls += 1
            self._pending_lead_home.pop(nr, None)
            if computed:
                self.led[nr] = computed
        return []

    @staticmethod
    def _fast_safe_retreat_stations(scene, danger, tiles):
        """O(len(tiles)) non-burning waypoint sampler when per-look `weave.corners` budget is full."""
        if len(tiles) < 2:
            return tuple(tiles)
        out = []
        stride = max(4, min(12, strike.cover.STAGE))
        last_idx = len(tiles) - 1
        # Pick the first non-burning step outside immediate harm if available, then coarse steps to goal
        first_safe = None
        for idx in range(1, min(last_idx + 1, stride + 1)):
            pt = tiles[idx]
            if not scene.burns(pt) and not danger.harm(pt):
                first_safe = idx
                break
        if first_safe is not None:
            out.append(tiles[first_safe])
            cursor = first_safe + stride
        else:
            cursor = min(last_idx, stride)
        while cursor < last_idx:
            pt = tiles[cursor]
            if not scene.burns(pt):
                out.append(pt)
            cursor += stride
        if not out or out[-1] != tiles[last_idx]:
            out.append(tiles[last_idx])
        return tuple(out)

    @staticmethod
    def _fast_safe_step_retreat(scene, kind, here, goal):
        """O(1) greedy safe-step retreat for overflow endangered units so zero units freeze."""
        danger = scene if kind == ASSASSIN else scene.seen_by_all()
        ways_mod = strike.cover.ways
        steps_tbl = strike.cover.STEPS
        road = getattr(scene, "map", None)
        link = getattr(road, "link", None) if road is not None else None
        heat = getattr(scene, "heat", None) or {}
        gx, gy = int(goal[0]), int(goal[1])
        cur = tuple(here)
        cur_cell = ways_mod.cell(cur)
        harm_at = scene._harm if kind == ASSASSIN else danger.at
        tiles = [cur]
        visited = {cur_cell}
        wide = ways_mod.WIDE
        for _ in range(8):
            cx, cy = cur
            if max(abs(cx - gx), abs(cy - gy)) <= ARRIVED:
                break
            best_cell = None
            best_pt = None
            best_score = None
            if link is not None and 0 <= cur_cell < len(link):
                offs = steps_tbl[link[cur_cell]]
            else:
                offs = ways_mod.OFF
            for off in offs:
                nc = cur_cell + off
                if nc in visited:
                    continue
                ny, nx = divmod(nc, wide)
                nx -= 2
                ny -= 2
                if link is None and not ways_mod.on_map((nx, ny)):
                    continue
                burn_pen = 1 if heat.get(nc, 0.0) > 0.0 else 0
                harm_pen = harm_at(nc)
                dx = nx - gx
                dy = ny - gy
                d_goal = dx if dx >= 0 else -dx
                ady = dy if dy >= 0 else -dy
                if ady > d_goal:
                    d_goal = ady
                sc = (burn_pen, harm_pen, d_goal, nc)
                if best_score is None or sc < best_score:
                    best_score = sc
                    best_cell = nc
                    best_pt = (nx, ny)
            if best_cell is None:
                break
            visited.add(best_cell)
            tiles.append(best_pt)
            cur = best_pt
            cur_cell = best_cell
            if best_score[0] == 0 and best_score[1] == 0.0 and len(tiles) >= 4:
                break
        if len(tiles) < 2:
            return None
        return goal, tiles, (tiles[-1],)

    @staticmethod
    def _way_home(
        scene,
        kind,
        here,
        goal,
        nr,
        way,
        new,
        *,
        allow_weave=True,
        weave_cache=None,
        _report_weave=False,
    ):
        """(`goal`, the tiles of his way there, those on which he turns) for this man, None when he needs nobody to lead him. `way`: the
        one he is led on already. He keeps it until it burns somewhere ahead of him."""

        def _ret(val, did_w=False):
            return (val, did_w) if _report_weave else val

        if way:
            near = min(range(len(way[1])), key=lambda n: distance(way[1][n], here))
            if not any(map(scene.burns, way[1][near:])):
                return _ret(way, False)
        danger = scene if kind == ASSASSIN else scene.seen_by_all()
        fire = scene.fire_near(here, strike.THERE)
        in_harm = bool(way or fire or danger.harm(here))
        if not (in_harm or new):
            return _ret(None, False)
        # Fast guard: check the game's straight way BEFORE running expensive scene.home() Dijkstra!
        game = None
        if not in_harm:
            game = scene.way(kind, here, tuple(goal))
            if game is not None and not any(map(danger.harm, game.tiles)):
                return _ret(None, False)
        tiles = scene.home(here, goal, strike.PRICE, None if kind == ASSASSIN else danger.at)
        if len(tiles) < 2:
            return _ret(None, False)
        has_harm = any(map(danger.harm, tiles))
        # When `game` was unavailable and the computed route itself has no harm, no guidance is needed;
        # when `game` WAS dangerous, NEVER discard a safe detour `tiles`!
        if not in_harm and game is None and not has_harm:
            return _ret(None, False)
        # Skip expensive heading-sensitive weave search on completely safe detour routes,
        # deduplicate per `(start, goal, is_assassin, side)` within one look, and fall back to
        # fast O(len(tiles)) safe-step waypoints once per-look weave budget is exhausted!
        if not has_harm:
            return _ret(
                (goal, tiles, tuple(scene.stations(tiles, strike.PRICE, strike.cover.STAGE))), False
            )
        side = 1 if nr % 2 else -1
        wkey = (tuple(here), tuple(goal), kind == ASSASSIN, side)
        if weave_cache is not None and wkey in weave_cache:
            turns = weave_cache[wkey]
            return _ret(
                (
                    goal,
                    tiles,
                    tuple(turns or Council._fast_safe_retreat_stations(scene, danger, tiles)),
                ),
                False,
            )
        if allow_weave:
            turns = weave.corners(danger, tiles, side)
            if weave_cache is not None:
                weave_cache[wkey] = turns
            return _ret(
                (
                    goal,
                    tiles,
                    tuple(turns or scene.stations(tiles, strike.PRICE, strike.cover.STAGE)),
                ),
                True,
            )
        return _ret((goal, tiles, Council._fast_safe_retreat_stations(scene, danger, tiles)), False)

    def afield(self):
        """Her men who are out at her own houses: who waits there (lookout.py), and who is at somebody there (_sortie, _hunt). They
        count as men at home."""
        out = {nr for outing in self.outings for nr in outing["units"]}
        return {*self.lookouts.at, *self.scouts.at, *out, *(self.hunt or {}).get("units", ())}

    def _ring(self, s, men):
        """{shooter: his tile} for her shooters at home who have nothing else to do: around her keep (ring). {}: they stay on it, for
        somebody is on his way there, or she does not know the ground yet (`s["ground"]`, her starter's: for each tile the one
        beside it where a man can stand and get to, or None). No tile that an enemy shooter reaches, nor the way to it."""
        ground = s.get("ground")
        if not men or ground is None or self._comes(s):
            if self.ring and self._comes(s):
                self._ring_pullback_tick = int(s.get("tick", 0))
            self.ring = {}
            return self.ring
        # Hysteresis: after a safety pull-back to keep, dwell before re-expanding into the ring
        # so flickering distant bands never ping-pong shooters guard_home <-> rings_home.
        now_tick = int(s.get("tick", 0))
        if (
            self._ring_pullback_tick is not None
            and 0 < now_tick - self._ring_pullback_tick < _DEFENSE_REASSIGN_DWELL
        ):
            self.ring = {}
            return self.ring
        now = len(men), self._ranged_reach(s, men)
        reuse_ring = (
            self.ringed is not None
            and self.ringed[1] == now[1]
            and 0 <= now_tick - self.ringed[2] < lookout.ANEW
            and len(self.ring_tiles) >= 2
            and len(men) >= 2
            and abs(now[0] - self.ringed[0]) <= 2
        )
        if not reuse_ring and (
            self.ringed is None
            or self.ringed[:2] != now
            or not 0 <= now_tick - self.ringed[2] < lookout.ANEW
        ):
            self.ringed = *now, now_tick
            self.ring_tiles = [tile for tile in ground(ring(s["home"], *now)) if tile is not None]
        shooters = self._live_shooters(s)
        safe = [t for t in self.ring_tiles if not watch.exposed(s["home"], t, shooters)[0]]
        self.ring = lookout.share(safe, men, s["positions"], self.ring)
        return self.ring

    def _stalked(self, s):
        """Whether those who wait do so out at her farms: they are there for whoever comes to them, of whatever kind, and see who is
        hidden - while no army is on its way to her keep. Until 29.12.2026 only where an enemy can have assassins."""
        return not self._comes(s)

    @staticmethod
    def _pairs(at):
        """[(the tile, who waits there)]."""
        return [
            (tile, sorted(nr for nr in at if at[nr] == tile)) for tile in sorted({*at.values()})
        ]

    def _sent_out(self, s, plan):
        """The plan with an order at a house of that enemy in the place of an order to walk, for whoever has to hear one first: a
        man who has not been sent at an enemy since he was raised - the game would lead him home again from the tile before
        the castle where he waits for the others (situation.py, RALLYING) -, and a slave who has come to a stop or strolls
        already: told to walk on he takes 16 ticks for a tile, sent at a house 12, and so he goes on when he is told to walk
        at the next picture (DD-Berichte/SAI/belege/2026-12-26_raubzug/heimweg_zustand.txt, schlendern.txt). In probe 18
        of 27.12.2026 five of the six slaves of a raid had two or three tiles to go when they were told to: they strolled
        all the way, and the sixth ran on alone and fell alone. A slave who stands where he stood after he was sent at a house
        walks as he is told: he gets to none of the tiles the game tries around that house, and then it leaves him where he is
        (READ, 0x00527C80 and 0x004A75B0).
        Not so her assassins on a strike. As long as they have not heard such an order they run, 12 ticks for a tile instead of 16,
        and after it never again: their orders to walk are marked as `runs`, and the bridge keeps them where they are to wait
        (hands.order). In probe 22 of 27.12.2026 they heard it at the place where they waited, walked from there, and struck
        the lord 880 and 1,026 ticks after the order to storm his castle."""
        slaves, unsent, out = s["army"]["raiders"], s.get("unsent", ()), self.strikes.out
        afield = out | {*self.lookouts.at, *self.scouts.at}
        found, first = [], {}

        def strolls(nr, to):
            here = s["positions"][nr]
            if nr not in slaves or distance(here, to) <= ARRIVED or self._in_vain(s, nr):
                return False
            left = distance(here, s.get("goes", {}).get(nr, to))
            return nr in s["idle"] or nr in s.get("strolls", ()) or left <= SOON

        for units, order in plan:
            enemy, his = order["because"]["place"], {}
            if order["verb"] == "move":
                his = {
                    nr: house
                    for nr, house in (s.get("houses") or {}).items()
                    if house.owner == enemy and house.kind != raid.CAMP
                }
            goes = [
                nr
                for nr in units
                if his and nr not in out and (nr in unsent or strolls(nr, order["to"]))
            ]
            if goes:
                house = min(his, key=lambda nr, to=order["to"]: (distance(his[nr].corner, to), nr))
                verb = "burn" if goes[0] in slaves else "raze"
                # one order for all of them, whatever tile each of them goes to
                key = order["mode"], verb, enemy
                if key not in first:
                    first[key] = [], self._order(s, order["mode"], verb, house, "sets_out", enemy)
                    found.append(first[key])
                first[key][0].extend(goes)
            runs = [nr for nr in units if order["verb"] == "move" and nr in afield and nr in unsent]
            if runs:
                found.append((runs, dict(order, runs=True)))
            rest = [nr for nr in units if nr not in goes and nr not in runs]
            # a shooter the game still counts as a recruit hears it as the game's own move command (hands.order, "first"): it
            # would lead him back to the post from wherever another order brings him. Two of them stood there from tick 2,400
            # to 13,277 of a match of 29.12.2026 (DD-Berichte/SAI/belege/2026-12-29_partie-1725/wer_tut_was.txt)
            new = [
                nr
                for nr in rest
                if order["verb"] in ("guard", "move") and nr in s.get("recruits", ())
            ]
            if new:
                found.append((new, dict(order, first=True)))
                rest = [nr for nr in rest if nr not in new]
            if rest:
                found.append((rest, order))
        return found

    def _in_vain(self, s, nr):
        """Whether he has been sent at a house already and stands where he stood."""
        aim = self.given.get(nr, ("",))
        stays = s["positions"][nr] == self.stood.get(nr)
        return aim[0] == "burn" and stays and self._lost(s, nr, *aim)

    def goals(self):
        """{man: (verb, whom or which house, whether he goes past whoever stands in his way, the tile he runs to or None)} for
        everybody whose last order sends him at an enemy or at a house. Her assassins on a strike and her slaves have their goal
        behind the enemy's men; who defends her keep fights whom he meets, and goes on when that one has fallen. Who runs to a
        lord has only been told where that one stands: her quick hand tells him in time that he is to strike."""
        found = {
            nr: _Goal(
                verb,
                aim,
                verb != "attack" or nr in self.strikes.out,
                None,
                own_lord=(self.lord_out and nr == self.lord_nr and verb == "attack"),
            )
            for nr, (verb, aim) in self.given.items()
            if AIM[verb] in ("target", "building")
        }
        for nr, tile in self.strikes.charges.items():
            if self.given.get(nr) == ("move", tile):
                found[nr] = _Goal("attack", self.strikes.goal[nr][1], True, tile)
        return found

    def stays(self):
        """{unit: tile} of her men who fight hand to hand and have been told last to go to a tile, the one the game took for it: they walk
        there, or wait on it. Together they are worth more than one here and one there. Her shooters stand better apart, and
        who guards at home is in his place anywhere around her keep."""
        found = {}
        for nr in self.melee:
            verb, goal = self.given.get(nr, ("", None))
            # who runs at a lord hears from it that he is to strike (goals)
            if verb == "move" and nr not in self.strikes.charges and nr not in self.weaves():
                found[nr] = tuple(self.told.get(nr, (0, None))[1] or goal)
        return found

    def weaves(self):
        """{unit: the tiles on which he turns} of her men who leave under fire (strike.Strikes._weave), and of those who go home from
        anywhere else (_lead_home)."""
        both = [*self.led.items(), *self.strikes.weaves.items()]
        return {nr: way[-1] for nr, way in both if way[-1]}

    def taken(self, units, tile):
        """Her starter tells at which tile the game lets these come to a stand: it is not always the one they were sent to."""
        for nr in units:
            if nr in self.told:
                self.told[nr][1] = tile

    def queued(self, target, place):
        """Her starter tells where the order to attack `target` stands in the bridge's queue: 1 - it goes out next."""
        if target in self.struck:
            self.struck[target] = (self.struck[target][0], max(1, place))

    def _weed(self, s):
        """Take an enemy out of her reckoning when the men she sent at him still stand where they got that order, with
        nothing to do, after the game has had the order: they cannot get at him. He comes back into it as soon as he
        stands at another tile, or has been away."""
        hostile = s["hostile"]
        self.out_of_reach = {
            nr: tile for nr, tile in self.out_of_reach.items() if hostile.get(nr) == tile
        }
        for target, (since, place) in list(self.struck.items()):
            sent = [nr for nr, aim in self.given.items() if aim == ("attack", target)]
            if not sent:
                del self.struck[target]
                continue
            unmoved = all(
                nr in s["idle"] and s["positions"][nr] == self.stood.get(nr) for nr in sent
            )
            if unmoved and target in hostile and s["tick"] - since >= QUEUE_STEP * place:
                self.out_of_reach[target] = hostile[target]

    def _stalled(self, s, nr, aim):
        """True for a unit that is to hear its order once more: it did not hear it (_lost), or it stands with nothing to do,
        short of what it was sent for, at another tile than the one at which it last got its order. A unit that guards at
        home is in its place anywhere around her keep."""
        if nr in self._siege_stuck_now:
            return (
                True  # mobile siege watchdog invalidated a stuck route — never exempt via self.led!
            )
        if nr in self.led and self.led[nr][0] == aim[1]:
            return False  # her quick hand leads him, and tells him again wherever he stands (hands.Press.lead_out)
        if self._lost(s, nr, *aim):
            return True
        here = s["positions"][nr]
        if nr not in s["idle"] or here == self.stood.get(nr):
            return False
        verb, goal = aim
        if verb == "guard" and goal == s["home"]:
            # her shooters stand on the keep, not somewhere near it: two of her eight archers stood at the mercenary
            # post to the end of team probe 19 (25.12.2026) - their order had come while they were still walking
            # there as recruits, and was lost
            return distance(here, goal) > KEEP_TILES
        if verb == "guard":
            slave = nr in s["army"]["raiders"]
            return distance(here, s["home"]) > (raid.WAITING if slave else HOME_RADIUS)
        if verb == "move" and nr in self.strikes.out:
            # those on a strike stand together on one tile, not beside it: from there all of them have the same way
            return here != (self.told.get(nr, (0, None))[1] or goal)
        return verb in ("attack", "burn", "raze", "attack_ground") or distance(here, goal) > ARRIVED

    def _lost(self, s, nr, verb, goal):
        """Whether the game has not carried out the last order of this unit, as 8 of 100 orders to walk and 4 of 100 at a house
        in the matches of 26.12.2026 (DD-Berichte/SAI/belege/2026-12-26_raubzug/befehle_verloren.txt): it walks to another
        tile, or it stands with nothing to do though it was sent at something. When it was the same order before, it
        gets twice as long to begin."""
        since, tile, times = self.told.get(nr, (self.pictures, None, 0))
        if self.pictures - since < UNHEARD * 2**times:
            return False
        if verb in ("guard", "move") and nr in s.get("recruits", ()):
            return True  # he was no recruit yet when he heard it, and is one now
        if verb == "guard":
            return False
        if verb in ("dig", "fill"):
            return nr in s["at_ease"]
        if verb == "move":
            goes = s.get("goes", {}).get(nr)
            return goes is not None and distance(goes, tile or goal) > TAKEN
        if nr in s["army"]["ranged"]:
            if verb == "attack" and nr in s["idle"]:
                target_pos = (s.get("hostile") or {}).get(goal)
                if target_pos is None:
                    return True
                pos = (s.get("positions") or {}).get(nr)
                if pos is not None:
                    eff_reach = self._unit_effective_reach(
                        s, (s.get("kinds") or {}).get(nr), self._fight(s)
                    )
                    if math.hypot(pos[0] - target_pos[0], pos[1] - target_pos[1]) > eff_reach:
                        return True
            return False  # who shoots in range stands
        if nr in (s.get("own_mobile_siege") or ()):
            return False  # who shoots stands
        return nr in s["idle"] or nr in s.get("unsent", ())

    def forget(self, units):
        """These units did not get the order decide() named for them: the next picture names it again."""
        for nr in units:
            for his in (self.given, self.stood):
                his.pop(nr, None)

    def _tasks(self, s):
        """[(units, order)] for everything that takes the melee units at home, the most urgent first: the defence of her
        keep, enemies at her buildings, help for an ally. Each takes what it needs; what one has taken the next does not
        get. Against fighters at her keep who threaten her lord (_lord_in_danger) everybody at home goes, and the nearest of
        those who are on their way to an ally come back; against others only as many as it takes (_answer: one slave
        within 40 tiles of her keep had taken 16 to 22 of her 24 men in team probes 21 and 22, the third checker's P7, 25.12.2026).
        Whoever has nothing else to do is there for all of it, her slaves too (_men)."""
        melee, positions, home = s["army"]["melee"], s["positions"], s["home"]
        threats = {place: self._targets(found) for place, found in s["threats"].items()}
        # who rides off from every man of hers keeps nobody from his work (battle.gets_at): her shooters shoot at him from where they are
        threats[s["me"]] = [
            foe
            for foe in threats.get(s["me"], ())
            if any(self._gets_at(s, nr, foe["type"]) for nr in self._men(s) or [None])
        ]
        threats = {place: found for place, found in threats.items() if found}
        self.prey = {place: nr for place, nr in self.prey.items() if place in threats}
        plan, taken, busy = [], set(), False
        self.defending = set()
        if s["me"] not in threats:
            self.marks = {}
        if s["me"] in threats:
            found = threats[s["me"]]
            self._prey(s["me"], found)  # whom _spread begins with
            at_home = [nr for nr in self._men(s) if distance(positions[nr], home) <= HOME_RADIUS]
            # while her lord holds without them, only the men go who cost her least (_answer); the others keep to what they do
            few = [] if self.held else self._answer(s, at_home, found)
            if few:
                taken.update(nr for men, _ in few for nr in men)
                plan += few
            else:
                others = sorted(
                    (nr for nr in melee if nr not in at_home and self._can_turn(s, nr)),
                    key=lambda nr: (distance(positions[nr], home), nr),
                )
                guard = at_home + others[: max(0, len(found) - len(at_home))]
                busy = True
                if guard:
                    taken.update(guard)
                    plan += self._spread(s, guard, found)
        # who stands beside her lord goes only at who comes at her keep
        self._beside_lord(s)
        taken |= self.by_lord
        plan += self._sortie(s, taken, busy)
        plan += self._hunt(s, taken, busy)
        self._drop(taken)
        self.defending = taken & set(s["army"]["raiders"])
        allies = {place: found for place, found in threats.items() if place != s["me"]}
        return plan + self._help(s, allies, taken)

    def _men(self, s):
        """Everybody of hers who goes at an enemy hand to hand and is at nothing that holds him: her melee units, and her slaves who
        neither dig nor are out on a raid. What each of them is worth in a fight her table says, not his kind."""
        held = self.diggers | self.strikes.slaves | set(self.raids.out)
        return s["army"]["melee"] + [
            nr for nr in s["army"]["raiders"] if nr not in held and nr in s["positions"]
        ]

    def _beside_lord(self, s):
        """Who stays beside her lord: as many of her swordsmen at home as he needs (guard.py), those who stand there already first,
        then the nearest. From before the keep they would take 200 ticks to him, and in less than that he falls."""
        wanted, lord = s.get("lord_guard"), s.get("own_lord")
        if not wanted or lord is None:
            self.by_lord, self.post = set(), None
            return
        if self.post is None or distance(self.post, lord[0]) > TAKEN:
            self.post = lord[0]
        at_home = sorted(swordsmen_at_home(s), key=lambda nr: nr not in self.by_lord)
        self.by_lord = set(at_home[: wanted[2]])

    def _hunt(self, s, taken, busy):
        """Her men to where somebody nobody sees tears her houses down: [(units, order)] - the nearest of those at home, until they
        beat so many assassins. They come out of hiding before them (situation.ASSASSIN_SEEN), and then they are a band at
        her buildings like any other (_sortie). Her men stay there until she needs them elsewhere, for whoever came once comes
        again; nobody goes while an army is on its way to her keep, or when too few are free to win."""
        melee, positions = s["army"]["melee"], s["positions"]
        out = [nr for nr in (self.hunt or {}).get("units", ()) if nr in melee and nr not in taken]
        found, before = hunted(s), self.hunt
        self.hunt = None
        if busy or self._comes(s) or not (found or out):
            return []
        tile, enemy, number = found or (before["tile"], before["enemy"], 0)
        free = [nr for nr in melee if nr not in taken and nr not in out and here(s, nr)]
        free.sort(key=lambda nr: (distance(positions[nr], tile), nr))
        squad = self._enough(s, out, free, {ASSASSIN: number}, fight=self._fight(s))
        if not squad:
            return []
        self.hunt = {"units": squad, "tile": tile, "enemy": enemy}
        taken.update(squad)
        return [(squad, self._order(s, "defend", "move", tile, "unseen_at_home", enemy))]

    def _sortie(self, s, taken, busy):
        """Her men against enemies at her buildings away from her keep: [(units, order)]. Whoever does harm there is met, of every
        kind, by whoever of hers is free, of every kind (_men): Daniel's to have her whole economy safe from any unit (29.12.2026).
        Until then slaves with torches had a rule of their own, and siege engines were nobody's business.
        Daniel wants her to defend where she is attacked (19.10.2026), and on 25.12.2026, watching her castle, he
        missed her archers in it: they had been recruited and stood there. Until then only what stood within 40 tiles of
        her keep was answered, and slaves at her buildings; fighters at a farm or a mine farther out were nobody's
        business, and her archers never left her keep.
        A band (her picture's "bands") is hers to answer when one of them stands within CLASH tiles of a building of hers or
        shoots as far as to one (at_hers), or when a shooter among them reaches her keep from where he stands - and none of them
        stands at her keep: those are her keep's own business. A band on its way to her keep is not gone to meet:
        there everybody and her shooters wait for it, and in the open 6 of her 21 men would be left of a fight that
        leaves 18 at her keep (the seventh checker's U1; team probe 34 lost a host so). Enemies her men could not
        get at before (out_of_reach) are nobody's target. Of several such bands the one nearest to her keep.
        She sends as many as win against everybody who would join in - the band and every enemy
        within CLASH tiles of it - by the reckoning of a fight, and a man for each of the band when so many are free: while one goes
        from slave to slave the others burn her farms. The men at home who stand nearest to it, all
        at one of its fighters, and they stay at it while the band stands there. Nobody goes when too few are free
        to win, or when who stays behind would not hold her keep against the others who come at her
        (battle.outmatched_at_home): one man after the other is lost for nothing, and her keep stays manned. Nor while
        those others are at least as strong as the band and her lord and her shooters do not hold without her men: the stronger ones get all of her men first - a farm costs
        her 5 wood, a swordsman 80 gold, and with fewer men at her keep more of them fall there.
        Each band gets men, the one nearest to her keep first: until 27.12.2026 only that one did, and in a match against another
        SamurAI single assassins stood at farms on all sides of her keep at once. And whoever goes from farm to farm toward her keep
        is met there as well when so many are free that none of hers falls: what the seventh checker's U1 says of an even fight does
        not hold for two against one.
        Her shooters go out whether her men do or not (_sally).
        Nothing of this while everybody is needed at her keep (`busy`: her lord is threatened, or no squad of hers wins there).
        Not seen in the game yet - how her shooters fare off her keep least of all."""
        estate, home = s.get("estate") or (), s["home"]
        men, positions = self._men(s), s["positions"]
        siege_camp_keys = {
            (int(b.get("owner", 0)), tuple(b.get("units") or ())) for b in siege_camp_bands(s)
        }
        found = []
        for band in s.get("bands", ()):
            tiles = {nr: at for nr, at in band["tiles"].items() if nr not in self.out_of_reach}
            if not tiles or band["at_her_keep"]:
                continue
            b_key = (int(band.get("owner", 0)), tuple(band.get("units") or ()))
            is_siege_camp = b_key in siege_camp_keys
            if (
                at_hers(dict(band, tiles=tiles), estate)
                or (band["reaches_her"] and band["heads_for"] != s["me"])
                or is_siege_camp
            ):
                found.append(dict(band, tiles=tiles, _siege_camp=is_siege_camp))
        before, self.outings = self.outings, []
        if busy:
            self.sally = None
            return []
        found.sort(key=lambda b: (math.dist(b["centre"], home), b["owner"], b["units"][0]))
        out = {nr for outing in before for nr in outing["units"]}
        out |= set((self.hunt or {}).get("units", ()))
        free = [nr for nr in men if nr not in taken and (nr in out or here(s, nr))]
        table = self._fight(s)
        hostile_index = self._hostile_spatial_index(s) if len(found) > 1 else None
        others_totals = self._others_totals(s) if len(found) > 1 else None
        plan, gone = [], []
        for band in found:
            joined = self._joined(s, band, _hostile_index=hostile_index)
            others, marching = self._others(s, band, _totals=others_totals)
            # those on their way whom her lord and her shooters beat without any of these men keep nobody at home
            marching = {
                place: his
                for place, his in marching.items()
                if battle.outmatched_at_home(dict(s, approaching_kinds={place: his}), men, table)
            }
            theirs = [outing for outing in before if {*outing["band"]} & {*band["units"]}]
            at_it = {nr for outing in theirs for nr in outing["units"]}
            stay = [nr for nr in free if nr in at_it and nr not in gone]
            near = [nr for nr in free if nr not in at_it and nr not in gone]
            near.sort(key=lambda nr, to=band["centre"]: (math.dist(positions[nr], to), nr))
            first = (stay or near)[:1]
            far = min(
                (distance(positions[nr], at) for nr in first for at in band["tiles"].values()),
                default=None,
            )
            squad = self._enough(
                s, stay, near, joined, band["heads_for"] == s["me"], far, fight=table
            )
            if not squad or any(not harder(joined, his, fight=table) for his in marching.values()):
                continue
            more = [nr for nr in [*stay, *near] if nr not in squad]
            each = sorted([*squad, *more[: max(0, len(band["tiles"]) - len(squad))]])
            still = dict(s, approaching_kinds=others)
            squad = next(
                (
                    one
                    for one in (each, squad)
                    if not battle.outmatched_at_home(still, [*gone, *one], table)
                ),
                None,
            )
            if squad is None:
                continue
            foes = [outing["foe"] for outing in theirs if outing["foe"] in band["tiles"]]
            foes = foes or [
                min(band["tiles"], key=lambda nr: (distance(band["tiles"][nr], home), nr))
            ]
            self.outings.append({"units": squad, "foe": foes[0], "band": band["units"]})
            gone += squad
            order = self._order(s, "defend", "attack", foes[0], "raid_at_home", band["owner"])
            order["because"]["threats"] = len(band["units"])
            plan.append((squad, order))
        taken.update(gone)
        away = [band for band in found if band["heads_for"] != s["me"]]
        if not away or self._comes(s):
            # nobody to go out for, or somebody is on his way to her keep: her shooters stay on it
            self.sally = None
            return plan
        return plan + self._sally(s, away[0])

    @staticmethod
    def _hostile_spatial_index(s):
        """Build a per-cell Chebyshev spatial index (cell size = CLASH) over `s["hostile"]`."""
        kinds_of = s.get("hostile_kinds", {})
        cell = max(1, CLASH)
        grid = {}
        for nr, at in s["hostile"].items():
            kind = kinds_of.get(nr)
            if kind is None:
                continue
            hx, hy = at
            key = (hx // cell, hy // cell)
            bucket = grid.get(key)
            if bucket is None:
                grid[key] = [(nr, hx, hy, kind)]
            else:
                bucket.append((nr, hx, hy, kind))
        return grid

    @staticmethod
    def _joined(s, band, *, _hostile_index=None):
        """{kind: how many} of everybody who fights when her men go at this band: the band, and every other enemy near enough to
        join in."""
        joined = dict(band["kinds"])
        band_tiles_vals = band["tiles"].values()
        if not band_tiles_vals:
            return joined
        band_units = set(band["units"])
        unique_tiles = set(band_tiles_vals)
        cell = max(1, CLASH)

        if _hostile_index is not None:
            # Query prebuilt hostile spatial grid around unique band tiles in O(|band_cells| + |nearby|).
            visited_cells = set()
            tile_by_cell = {}
            for tx, ty in unique_tiles:
                cx, cy = tx // cell, ty // cell
                bucket = tile_by_cell.get((cx, cy))
                if bucket is None:
                    tile_by_cell[(cx, cy)] = [(tx, ty)]
                else:
                    bucket.append((tx, ty))
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        visited_cells.add((cx + dx, cy + dy))
            for hkey in visited_cells:
                h_entries = _hostile_index.get(hkey)
                if not h_entries:
                    continue
                hcx, hcy = hkey
                same_cell_band = hkey in tile_by_cell
                if same_cell_band:
                    for nr, _hx, _hy, kind in h_entries:
                        if nr not in band_units:
                            joined[kind] = joined.get(kind, 0) + 1
                    continue
                adj_tiles = []
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        pts = tile_by_cell.get((hcx + dx, hcy + dy))
                        if pts:
                            adj_tiles.extend(pts)
                for nr, hx, hy, kind in h_entries:
                    if nr in band_units:
                        continue
                    for tx, ty in adj_tiles:
                        if abs(hx - tx) <= CLASH and abs(hy - ty) <= CLASH:
                            joined[kind] = joined.get(kind, 0) + 1
                            break
            return joined

        # Standalone call: bounding-box rejection + band-tile spatial grid (O(|band| + |hostile|)).
        kinds_of = s.get("hostile_kinds", {})
        b_xs = [t[0] for t in unique_tiles]
        b_ys = [t[1] for t in unique_tiles]
        min_x, max_x = min(b_xs) - CLASH, max(b_xs) + CLASH
        min_y, max_y = min(b_ys) - CLASH, max(b_ys) + CLASH

        b_cells = {}
        for tx, ty in unique_tiles:
            key = (tx // cell, ty // cell)
            bucket = b_cells.get(key)
            if bucket is None:
                b_cells[key] = [(tx, ty)]
            else:
                bucket.append((tx, ty))

        for nr, at in s["hostile"].items():
            hx, hy = at
            if hx < min_x or hx > max_x or hy < min_y or hy > max_y:
                continue
            if nr in band_units:
                continue
            kind = kinds_of.get(nr)
            if kind is None:
                continue
            cx, cy = hx // cell, hy // cell
            if (cx, cy) in b_cells:
                joined[kind] = joined.get(kind, 0) + 1
                continue
            hit = False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    pts = b_cells.get((cx + dx, cy + dy))
                    if pts:
                        for tx, ty in pts:
                            if abs(hx - tx) <= CLASH and abs(hy - ty) <= CLASH:
                                hit = True
                                break
                    if hit:
                        break
                if hit:
                    break
            if hit:
                joined[kind] = joined.get(kind, 0) + 1
        return joined

    @staticmethod
    def _others_totals(s):
        """Precompute aggregate coming/marching enemy counters across `s["bands"]` once per look."""
        all_others = {}
        all_marching = {}
        by_units = {}
        me = s["me"]
        for other in s["bands"]:
            if not other["comes"]:
                continue
            on_his_way = other["at_her_keep"] or other["heads_for"] == me
            owner = other["owner"]
            u_key = tuple(other["units"])
            by_units.setdefault(u_key, []).append((owner, other["kinds"], on_his_way))
            for told in (all_others, all_marching) if on_his_way else (all_others,):
                his = told.setdefault(owner, {})
                for kind, number in other["kinds"].items():
                    his[kind] = his.get(kind, 0) + number
        return all_others, all_marching, by_units

    @staticmethod
    def _others(s, band, *, _totals=None):
        """({enemy: kinds} who could come at her keep while her men are at this band, the same of those who are on their way there
        now)."""
        if _totals is None:
            others, marching = {}, {}
            target_units = band["units"]
            me = s["me"]
            for other in s["bands"]:
                if not other["comes"] or other["units"] == target_units:
                    continue
                on_his_way = other["at_her_keep"] or other["heads_for"] == me
                for told in (others, marching) if on_his_way else (others,):
                    his = told.setdefault(other["owner"], {})
                    for kind, number in other["kinds"].items():
                        his[kind] = his.get(kind, 0) + number
            return others, marching

        all_others, all_marching, by_units = _totals
        others = {owner: dict(kinds) for owner, kinds in all_others.items()}
        marching = {owner: dict(kinds) for owner, kinds in all_marching.items()}
        for owner, kinds, on_his_way in by_units.get(tuple(band["units"]), ()):
            for told in (others, marching) if on_his_way else (others,):
                his = told.get(owner)
                if not his:
                    continue
                for kind, number in kinds.items():
                    rem = his.get(kind, 0) - number
                    if rem > 0:
                        his[kind] = rem
                    else:
                        his.pop(kind, None)
                if not his:
                    told.pop(owner, None)
        return others, marching

    def _comes(self, s):
        """Whether enemies stand at her keep or are on their way to it whom her men have not gone to meet (_sortie)."""
        met = {nr for outing in self.outings for nr in outing["band"]}
        return any(
            (band["at_her_keep"] or band["heads_for"] == s["me"]) and band["units"][0] not in met
            for band in s.get("bands", ())
        )

    @staticmethod
    def _enough(s, men, free, his, unhurt=False, far=None, fight=None):
        """`men` and as many of `free`, in that order, as win against these fighters of his by the reckoning of a fight - with
        `unhurt`: as win and lose nobody hand to hand. What his shooters take from them on their way does not count there: they shoot
        at those who wait at home as well, and a few crossbowmen kept 53 of her men at home (replay of a match of 29.12.2026). None
        when not even all of them do."""
        table = _resolve_fight(s, fight)
        if not battle.fight({}, his, table)[1]:
            return sorted(men)  # nobody who fights

        def do(number):
            squad = [*men, *free[:number]]
            mine = collections.Counter(s["kinds"].get(nr) for nr in squad)
            if not battle.wins(mine, his, table, far):
                return False
            return not unhurt or sum(battle.fight(mine, his, table, 0)[0].values()) >= len(squad)

        number = bisect.bisect_left(range(len(free) + 1), True, key=do)
        return sorted([*men, *free[:number]]) if number <= len(free) else None

    def _sally(self, s, band):
        """Her shooters against a band at her buildings that they do not reach from her keep: [(units, order)] - to a
        tile on the straight line from the band to her keep from which they reach it with SALLY_MARGIN tiles to
        spare, no nearer. They go whether her melee units go out or not: they are paid for, and on her keep they
        would watch her farms burn, as Daniel saw on 25.12.2026. His melee units go for an enemy within CLASH tiles by
        themselves; her shooters stand farther from them than that.
        Only while no enemy shooter reaches that tile or the straight way from her keep to it (watch.exposed, with
        its margin: where units walk they may be shot at, as Daniel put it on 25.12.2026) - a slinger shoots less than
        half as far as her archers, so a band of slingers they may stand off, a band with archers not. It is looked at anew at every picture: a shooter who comes near sends them back - without an order to
        go out they get their guard order again (decide). A band that walks at them does the same: the tile lies
        SALLY_MARGIN inside their reach from the band, so it moves back as the band comes on, and a band they
        reach from her keep finds them on it. And no farther out than HOME_RADIUS: beyond it they would stand where
        nobody of hers stands (the seventh checker's U2: by the first form of this rule they were sent up to 95
        tiles from her keep, with a new order at nearly every view).
        The tile they stand at holds while it still serves - while the band's centre is no nearer to it than
        their reach less twice SALLY_MARGIN, and no farther than their reach less half of it: an archer who gets a
        new tile at every picture walks and never shoots. They go out for a band beyond their reach from her keep,
        and once out they stay out until it is SALLY_MARGIN inside that reach.
        Not seen in the game."""
        garrisoned = set(s.get("garrisoned_units") or ())
        ranged = [nr for nr in s["army"]["ranged"] if nr not in garrisoned]
        reach, home = self._ranged_reach(s, ranged), s["home"]
        centre = band["centre"]
        far = math.dist(centre, home)
        stays_out = SALLY_MARGIN if self.sally is not None else 0
        if not ranged or reach <= 2 * SALLY_MARGIN or far <= reach - stays_out:
            self.sally = None
            return []
        tile = self.sally
        serves = tile is not None and (
            reach - 2 * SALLY_MARGIN <= math.dist(tile, centre) <= reach - SALLY_MARGIN / 2
        )
        if not serves:
            share = (reach - SALLY_MARGIN) / far
            tile = tuple(round(centre[a] + (home[a] - centre[a]) * share) for a in (0, 1))
        too_far = distance(tile, home) > HOME_RADIUS
        if too_far or watch.exposed(home, tile, self._live_shooters(s))[0]:
            self.sally = None
            return []
        self.sally = tile
        order = self._order(s, "defend", "move", tile, "raid_at_home", band["owner"])
        order["because"]["threats"] = len(band["units"])
        return [(list(ranged), order)]

    def _bury(self, melee, ranged=()):
        """Her helpers without the men who have fallen (the third checker's P1, 25.12.2026: one dead man among those out
        and an ally in trouble - and every picture ended in a KeyError, with no order for anybody)."""
        if self.helpers:
            alive = set(melee) | set(ranged)
            self._stay(nr for nr in self.helpers["units"] if nr in alive)

    def _stay(self, units):
        """These of her helpers are left; without one nobody helps."""
        self.helpers["units"] = list(units)
        if not self.helpers["units"]:
            self.helpers = None

    def _can_turn(self, s, nr):
        """Whether a unit in the field is called home: one on its way to an ally only while it stands nearer to her keep than
        to his - past half the way it would come too late."""
        here, keeps, out = s["positions"][nr], s["keeps"], self.helpers
        if out and nr in out["units"] and out["goal"][1] in keeps:
            return distance(here, s["home"]) < distance(here, keeps[out["goal"][1]])
        return True

    def _drop(self, taken):
        """Units another task has taken leave her helpers."""
        if self.helpers:
            self._stay(nr for nr in self.helpers["units"] if nr not in taken)

    def _gets_at(self, s, nr, foe):
        """Whether this man of hers gets at an enemy of this kind (battle.gets_at). True while the picture does not tell her men's kinds."""
        return battle.gets_at((s.get("kinds") or {}).get(nr, ASSASSIN), foe, self._fight(s))

    def _spread(self, s, guard, found):
        """Her men at home against the fighters at her keep: [(units, order)], an order for each enemy who gets men.
        Each of them gets so many of her men as win against one of his kind by the reckoning of a fight - the nearest
        of hers, and the enemy nearest to her keep first: that is where her lord stands. With fewer men than that
        takes the enemies farthest from her keep get nobody - one man who does not win against his enemy is lost for
        nothing: they go to the enemies who have theirs. Men who are left over are dealt out evenly over those. A
        man keeps his enemy while that one stands at her keep: else every picture would send him elsewhere - but
        the men an enemy has beyond what he takes are taken off him when another enemy has too few and nobody is
        free (the sixth checker's T1, 25.12.2026: the first attacker within 40 tiles got all her men, and the ones
        who came after him got nobody until he had fallen - at 18 of 22 attackers nobody went, by her record of
        team probe 38). And a man whose fellows have fallen, so that those who are left do not win against his
        enemy, is free again: he goes where he makes up the number an enemy takes, that enemy first (the seventh
        checker's U17 - at 55 of 129 views of the same record an enemy had some of her men, but too few).
        Until 25.12.2026 all of them went at one enemy, and at the next one a picture later. Her record of the
        assault of team probe 38: up to 23 attackers at her keep, and in 3700 ticks her 17 orders named 5 of them -
        34 swordsmen and 8 archers fell to 24 swordsmen who went at her lord; in team probe 39 two assaults left her
        lord with 6300 of 150000 health."""
        positions, home = s["positions"], s["home"]
        there = {unit["nr"]: (unit["x"], unit["y"]) for unit in found}
        kind = {unit["nr"]: unit["type"] for unit in found}
        # nobody runs after those who ride off from him: each man is dealt among those he gets at
        can = {foe: {nr for nr in guard if self._gets_at(s, nr, kind[foe])} for foe in there}
        order = sorted(
            (foe for foe in there if can[foe]), key=lambda nr: (distance(there[nr], home), nr)
        )
        guard = [nr for nr in guard if any(nr in can[foe] for foe in order)]
        if not guard:
            return []
        choice = {nr: sum(nr in can[foe] for foe in order) for nr in guard}
        before = {nr: foe for nr, foe in self.marks.items() if foe in order and nr in can[foe]}
        table = self._fight(s)
        takes = {foe: max(1, swordsmen_against({kind[foe]: 1}, fight=table)) for foe in order}
        at = {foe: [nr for nr, his in before.items() if his == foe] for foe in order}
        # whoever has as many of her men as he takes keeps them; everybody else deals anew
        at = {foe: men if len(men) >= takes[foe] else [] for foe, men in at.items()}
        kept = {nr for men in at.values() for nr in men}
        free = [nr for nr in guard if nr not in kept]

        def able(foe, men):
            return [nr for nr in men if nr in can[foe]]

        def give(foe, number):
            # who gets at fewer of them first: the others are needed for those only they get at
            free.sort(
                key=lambda nr: (
                    before.get(nr) != foe,
                    choice[nr],
                    distance(positions[nr], there[foe]),
                    nr,
                )
            )
            for nr in able(foe, free)[:number]:
                at[foe].append(nr)
                free.remove(nr)

        def spare(foe):
            return {
                rich: min(len(at[rich]) - takes[rich], len(able(foe, at[rich])))
                for rich in order
                if len(at[rich]) > takes[rich]
            }

        for foe in order:
            if at[foe] or len(able(foe, free)) + sum(spare(foe).values()) < takes[foe]:
                continue  # he has his men, or too few are left to win against him: nobody goes there alone
            while len(able(foe, free)) < takes[foe]:
                # the man farthest from his enemy first, of the enemy who has most to spare
                left = spare(foe)
                rich = max(left, key=lambda nr: (left[nr], -order.index(nr)))
                gone = max(
                    able(foe, at[rich]), key=lambda nr: (distance(positions[nr], there[rich]), nr)
                )
                at[rich].remove(gone)
                free.append(gone)
            give(foe, takes[foe])
        # the rest evenly over the enemies who have as many as they take; when none has, all at the nearest to her keep
        served = [foe for foe in order if at[foe]] or order[:1]
        turn = 0
        while any(able(foe, free) for foe in served):
            give(served[turn % len(served)], 1)
            turn += 1
        for nr in free:  # he gets at none of those: at the nearest he does get at
            at[next(foe for foe in order if nr in can[foe])].append(nr)
        self.marks = {nr: foe for foe, men in at.items() for nr in men}
        # an enemy nobody goes at gets an order without men: decide() passes it over
        return [
            (sorted(at[foe]), self._order(s, "defend", "attack", foe, "threat_at_home", s["me"]))
            for foe in order
        ]

    def _lord_in_danger(self, s):
        """Whether her lord is threatened: the enemy fighters at her keep, with everybody of the bands they belong to and of the
        bands that come at her (situation: "at_her_keep", "comes"), win by the reckoning of a fight against him, her shooters
        at her keep and the swordsmen who stand beside him there (guard.py). Then everybody at home goes at them and no loss
        counts (Daniel 24.11.2026). While they do not, an enemy at her keep is one more thing her men can be used for, no
        more: on 29.12.2026 one Arabian archer who walked past, 30 tiles from her lord, took 29 of her 30 men from what
        they were at, one of them would have won, and 5 did not come back
        (DD-Berichte/SAI/belege/2026-12-29_partie-woelfe/probestueck_alarm.txt).
        Enemies her men cannot get at count here all the same: they can get at him. A band that only marches in her
        direction from far away does not: on that day 8 pikemen 113 tiles off made two mounted archers a threat to him.
        True while the picture does not tell her men's kinds: then she cannot reckon it.
        What this does not know: how much health her lord has left (the reckoning takes him whole). How narrowly he may win
        before it counts as a threat is not decided."""
        kinds, positions, home = s.get("kinds"), s["positions"], s["home"]
        if not kinds:
            return True
        his = self._at_her_keep(s)
        beside = {*s["army"]["ranged"], *self.by_lord}
        near = [
            nr for nr in beside if nr in positions and distance(positions[nr], home) <= HOME_RADIUS
        ]
        staying = collections.Counter(kinds[nr] for nr in near if nr in kinds)
        staying[LORD] += 1
        theirs = collections.Counter(his.values())
        at = s.get("hostile", {})
        far = min((distance(at[nr], home) for nr in his if nr in at), default=None)
        lord_hp = None
        if s.get("lord_unit") and "health" in s["lord_unit"]:
            lord_hp = s["lord_unit"]["health"]
        elif s.get("own_lord") and len(s["own_lord"]) >= 2:
            lord_hp = s["own_lord"][1]
        table = self._fight(s)
        full = table["health"][LORD]
        if lord_hp is not None and 0 < lord_hp < full and theirs:
            active_enemies = max(1, len({u["owner"] for u in s["threats"].get(s["me"], ())}))
            under_ranged = any(kind in table["shots"] for kind in theirs)
            if lord_hp / full < fortress.CRITICAL_LORD_HP_RATIO:
                return True
            if not near:
                left = battle.lord_left(lord_hp, theirs, table, far)
                if (
                    left <= 0
                    or not fortress.lord_may_engage(
                        current_hp=int(lord_hp),
                        max_hp=int(full),
                        expected_damage=max(0.0, float(lord_hp - left)),
                        worst_case_mult=1.0,
                        active_enemies=active_enemies,
                        under_ranged_fire=under_ranged,
                    ).allowed
                ):
                    return True
        return battle.falls(staying, theirs, table, far)

    @staticmethod
    def _at_her_keep(s):
        """{enemy fighter: his kind} of all who stand at her keep, with everybody of the bands they belong to and of those that come at her."""
        hostile = s.get("hostile_kinds") or {}
        his = {unit["nr"]: unit["type"] for unit in s["threats"].get(s["me"], ())}
        for band in s.get("bands", ()):
            if band.get("at_her_keep") or band.get("comes"):
                his.update({nr: hostile[nr] for nr in band["units"] if nr in hostile})
        return his

    def _answer(self, s, at_home, found):
        """Her men against enemies at her keep who do not threaten her lord: [(units, order)], or [] when not every one of them
        has men who win - then everybody goes as before (_spread). Each enemy, the nearest to her keep first, gets the men
        who lose least against him, and of those the fewest (fewest): the nearest to him of those at home, who was at him
        at the last look first, and the swordsmen beside her lord only when the others are not enough. Everybody else is
        left to what he does: to gather for the next strike and to set off with it (strike.py, "held_at_home").
        Not in it: what the enemy would do to her if nobody went, what her men could tear down where he stands, and what
        each of them would bring elsewhere. None of these is measured; so she always answers, with as few as it takes."""
        positions, home = s["positions"], s["home"]
        there = {unit["nr"]: (unit["x"], unit["y"]) for unit in found}
        kind = {unit["nr"]: unit["type"] for unit in found}
        free = [nr for nr in at_home if nr not in self.by_lord]
        guards = [nr for nr in at_home if nr in self.by_lord]
        before = {nr: foe for nr, foe in self.marks.items() if nr in at_home and foe in there}
        plan, marks = [], {}
        for foe in sorted(there, key=lambda nr: (distance(there[nr], home), nr)):

            def first(nr, foe=foe):
                return before.get(nr) != foe, distance(positions[nr], there[foe]), nr

            men = sorted(free, key=first) + sorted(guards, key=first)
            # nobody runs after one who rides off from him: her shooters shoot at him from where they stand
            men = [nr for nr in men if self._gets_at(s, nr, kind[foe])]
            if not men and not all(self._gets_at(s, nr, kind[foe]) for nr in at_home):
                continue
            far = distance(positions[men[0]], there[foe]) if men else None
            squad = fewest(s, men, {kind[foe]: 1}, far, fight=self._fight(s))
            if squad is None:
                return []
            free = [nr for nr in free if nr not in squad]
            guards = [nr for nr in guards if nr not in squad]
            marks.update(dict.fromkeys(squad, foe))
            order = self._order(s, "defend", "attack", foe, "threat_at_home", s["me"])
            plan.append((sorted(squad), order))
        self.marks = marks
        return plan

    def _targets(self, threats):
        """Whom of them she may attack: everybody but those her men could not get at."""
        return [unit for unit in threats if unit["nr"] not in self.out_of_reach]

    def _help(self, s, threats, taken):
        """Help for an ally: as many melee units as he is short of against the enemy fighters at his keep, of those who
        stand at home the nearest to him. Nobody when he holds his own.
        What he is short of is reckoned as a fight: the fewest of her swordsmen that win against the enemies at his
        keep beside his own fighters there, his lord among them (battle.needed). Until 25.12.2026 heads were
        counted against heads - in Daniel's match of that noon ten enemies stood at his keep beside nine of his own,
        and each of her places sent one of 45. Without the kinds of the units: heads, as before."""
        table = self._fight(s)
        melee, positions, home = s["army"]["melee"], s["positions"], s["home"]
        beside_him = s.get("guard_kinds", {})

        def lacking(place, found):
            if place not in beside_him:
                return len(found) - s.get("guards", {}).get(place, 0)
            his = {}
            for foe in found:
                his[foe["type"]] = his.get(foe["type"], 0) + 1
            keep = s["keeps"][place]
            far = min(distance((foe["x"], foe["y"]), keep) for foe in found)
            his = battle.caught(
                his, ARAB_SWORDSMAN, table
            )  # her swordsmen are no help to him against the others
            return battle.needed(his, ARAB_SWORDSMAN, table, beside=beside_him[place], far=far)

        short = {place: lacking(place, found) for place, found in threats.items()}
        short = {place: number for place, number in short.items() if number > 0}
        team_action = s.get("team_action")
        ally_def_prio = float(s.get("ally_defense_priority", 1.0))
        mind_defend_ally = team_action == "defend_ally"
        relief_plans = self.ally_relief_plans(s, taken=taken)
        if not short:
            # Proactive ETA-based 2v2 relief: intercept enemy bands marching on or threatening an
            # ally when we have spare mobile defenders beyond keep defense. Mind `defend_ally`
            # (or high `ally_defense_priority`) dispatches proactive support even before an ally's
            # Lord is wounded; very low `ally_defense_priority` skips speculative proactive relief.
            if ally_def_prio <= 0.35 and not mind_defend_ally:
                self.helpers = None
                return []
            full_lord = table["health"][LORD]
            lords_hp = s.get("lords_health") or {}
            bands = s.get("bands") or ()
            for plan in relief_plans:
                ally = plan.ally_slot
                ally_wounded = lords_hp.get(ally, full_lord) < full_lord * 0.70
                outside_approaching = any(
                    b.get("heads_for") == ally
                    and distance(b["centre"], s["keeps"][ally]) > HOME_RADIUS
                    for b in bands
                )
                if (
                    ally in threats
                    and not ally_wounded
                    and not outside_approaching
                    and not mind_defend_ally
                    and ally_def_prio < 1.25
                ):
                    continue
                going = [nr for nr in plan.unit_ids if nr not in taken]
                if not going:
                    continue
                if battle.outmatched_at_home(s, going, table):
                    continue
                helped = self.helpers["goal"][1] if self.helpers else None
                if helped != ally:
                    self.helpers = {
                        "goal": ("help", ally),
                        "units": going,
                        "arrived": False,
                    }
                else:
                    self.helpers["units"] = going
                taken.update(going)
                if threats.get(ally) and self._arrived(s, self.helpers, plan.intercept_tile):
                    foe = self._prey(ally, threats[ally])
                    foe_pos = (s.get("hostile") or {}).get(foe)
                    if foe_pos is None:
                        for u in threats[ally]:
                            if u["nr"] == foe and "x" in u and "y" in u:
                                foe_pos = (u["x"], u["y"])
                                break
                    return self._split_ranged_attack(
                        s, going, foe, foe_pos, "help", "threat_at_ally", ally, table
                    )
                return [
                    (
                        going,
                        self._order(
                            s,
                            "help",
                            "move",
                            plan.intercept_tile,
                            "ally_threatened",
                            ally,
                        ),
                    )
                ]
            self.helpers = None
            return []
        helped = self.helpers["goal"][1] if self.helpers else None
        ally = min(short, key=lambda p: (p != helped, distance(home, s["keeps"][p]), p))
        tile = beside(s["keeps"][ally])
        going = []
        if helped == ally:
            going = [nr for nr in self.helpers["units"] if nr in melee and nr not in taken]
        at_home = [
            nr
            for nr in melee
            if nr not in taken and nr not in going and distance(positions[nr], home) <= HOME_RADIUS
        ]
        fresh = sorted(at_home, key=lambda nr: (distance(positions[nr], tile), nr))
        going += fresh[: max(0, short[ally] - len(going))]
        if not going:
            self.helpers = None
            return []
        if helped != ally:
            self.helpers = {"goal": ("help", ally), "units": going, "arrived": False}
        self.helpers["units"] = going
        taken.update(going)
        if not self._arrived(s, self.helpers, tile):
            return [(going, self._order(s, "help", "move", tile, "ally_threatened", ally))]
        foe = self._prey(ally, threats[ally])
        return [(going, self._order(s, "help", "attack", foe, "threat_at_ally", ally))]

    def spades(self, s):
        """Her slaves at home who have no raid and do not dig: they can open a castle for her assassins (strike.py)."""
        if s["blind"] or s["home"] is None:
            return []
        slaves = [nr for nr in s["army"]["raiders"] if nr not in self.diggers]
        return self.raids.at_home(dict(s, army=dict(s["army"], raiders=slaves)))

    def _defense_lock_active(self, s, include_held=True):
        """Return True when any home-defense, sandwich, or Mind offense-suppression lock is active."""
        if (
            (include_held and self.held)
            or s.get("mind_emergency_defense")
            or s.get("emergency_defense")
            or s.get("home_crisis")
            or s.get("hold_offense")
            or s.get("suppress_offense")
            or s.get("held_at_home")
        ):
            return True
        for lock_obj in (self.sandwich, s.get("sandwich"), s.get("defense_lock")):
            if lock_obj is None:
                continue
            if isinstance(lock_obj, dict):
                if (
                    lock_obj.get("suppress_offense")
                    or lock_obj.get("castle_first_lock")
                    or lock_obj.get("emergency_defense")
                    or lock_obj.get("home_crisis")
                    or lock_obj.get("hold_offense")
                    or lock_obj.get("locked")
                ):
                    return True
            elif (
                getattr(lock_obj, "suppress_offense", False)
                or getattr(lock_obj, "castle_first_lock", False)
                or getattr(lock_obj, "emergency_defense", False)
                or getattr(lock_obj, "home_crisis", False)
                or getattr(lock_obj, "hold_offense", False)
                or getattr(lock_obj, "locked", False)
            ):
                return True
        return False

    @staticmethod
    def _campaign_thresholds(s):
        """Return `(min_start_total, min_continue_total, min_start_melee, min_continue_melee)`."""
        min_army = s.get("campaign_min_army")
        if min_army is None:
            return 18, 12, 8, 5
        min_start_total = max(1, int(min_army))
        min_continue_total = max(1, int(round(min_start_total * 2 / 3)))
        min_start_melee = min(8, max(1, min_start_total // 2)) if min_start_total < 18 else 8
        min_continue_melee = (
            min(5, max(1, min_continue_total // 2)) if min_continue_total < 12 else 5
        )
        return min_start_total, min_continue_total, min_start_melee, min_continue_melee

    def _abort_campaign(self, reason: str):
        """Abort the active campaign and record `last_recall_reason` for telemetry/tests."""
        st = self._campaign_state
        st.target = None
        st.unit_ids.clear()
        st.phase = "assemble"
        st.best_dist = math.inf
        st.rally_point = None
        st.last_recall_reason = reason
        st.known_gatehouses.clear()
        st.lord_finish_lock = None
        st.siege_target_nr = None
        st.siege_waypoint = None
        st.stage_start_tick = None
        st.stage_released = False
        st.stage_wait_cap = None
        st.stage_best_lag = math.inf
        st.stage_last_progress_tick = None
        st.staging_units.clear()
        st.stage_class_best_lag.clear()
        st.stage_class_last_progress_tick.clear()
        st.needs_siege_breach = False
        st.breach_reason = None
        st.last_partial_recall_units = ()
        st.recalled_home_units.clear()
        st.siege_breach_start_tick = None
        self._campaign_aborted_pic = self.pictures
        self._campaign_last_count = 0
        self._harass_kiting_units.clear()
        self.campaign_out = set()
        self._campaign_target = None

    def siege_breach_request(self, s=None):
        """Return structured breach/siege demand for Stage 2 (`ai/run.py`) siege production."""
        st = self._campaign_state
        target = st.target
        wall_cnt = 0
        fort_cnt = 0
        if s is not None and target is not None:
            wall_cnt, _ = _target_walls(s, target)
            _, _, forts = _target_fortifications(s, target)
            fort_cnt = len(forts)
        return {
            "needed": bool(st.needs_siege_breach and target is not None),
            "target": target,
            "reason": st.breach_reason,
            "wall_only": bool(st.needs_siege_breach and fort_cnt == 0),
            "wall_count": wall_cnt,
            "fort_count": fort_cnt,
        }

    def _enemy_lord_hp_ratio(self, s, target, enemy_lord=None):
        """Resolve live enemy Lord HP ratio in `[0.0, 1.0]`, or `None` when unknown."""
        direct = s.get("enemy_lord_hp_ratio")
        if isinstance(direct, (int, float)) and not isinstance(direct, bool):
            return float(direct)
        lords_hp = s.get("lords_health") or {}
        lord_hp = lords_hp.get(target)
        if lord_hp is None:
            lord_hp = (s.get("enemy_lord_hp") or {}).get(target)
        if lord_hp is None and enemy_lord is not None:
            lord_hp = (s.get("hostile_health") or {}).get(enemy_lord)
        if lord_hp is None:
            return None
        full_lord = (
            (s.get("lords_full") or {}).get(target)
            or (s.get("enemy_lord_max_hp") or {}).get(target)
            or float(self._fight(s)["health"][LORD])
        )
        return float(lord_hp) / max(1.0, float(full_lord))

    def _is_lord_finish_locked(self, s):
        """True ONLY when active assault has a live, reachable, critically wounded enemy Lord
        (`enemy_lord_hp_ratio <= LORD_FINISH_ENEMY_HP_FRAC = 0.35`, Opus B3)."""
        st = self._campaign_state
        if st.mode != "assault" or len(st.unit_ids) < 2 or st.target is None:
            return False
        keeps = s.get("keeps") or {}
        if st.target not in keeps:
            return False
        enemy_lord = (s.get("enemy_lords") or {}).get(st.target)
        if enemy_lord is None or enemy_lord in self.out_of_reach:
            return False
        ratio = self._enemy_lord_hp_ratio(s, st.target, enemy_lord)
        if ratio is None or ratio <= 0.0 or ratio > LORD_FINISH_ENEMY_HP_FRAC:
            return False
        if st.lord_finish_lock is not None and st.lord_finish_lock == enemy_lord:
            return True
        if st.phase == "finish":
            return True
        positions = s.get("positions") or {}
        enemy_keep = keeps[st.target]
        engaged = sum(
            1
            for nr in st.unit_ids
            if nr in positions and distance(positions[nr], enemy_keep) <= HOME_RADIUS
        )
        return engaged >= 2

    def _home_genuinely_collapsing(self, s, exclude_ids):
        """Return `(collapsing, lord_critical, actual_threats, effective_def)` for acute keep danger.

        Distinguishes a genuine home collapse (critical own Lord HP, undefended keep under
        serious assault, or enemy force significantly exceeding home defenders at keep) from
        small raids (e.g. 3 swordsmen vs 12 defenders or 1 raider vs 4 defenders).
        """
        _severe, lord_critical, actual_threats, effective_def = self._home_defense_shortfall(
            s, exclude_ids
        )
        if lord_critical:
            return True, True, actual_threats, effective_def
        if actual_threats <= 0:
            return False, False, 0, effective_def
        if effective_def <= 0.0:
            return True, False, actual_threats, effective_def
        # Also evaluate balance-aware combat power when unit kinds are known
        home = s.get("home")
        positions = s.get("positions") or {}
        kinds = s.get("kinds") or {}
        hostile_kinds = s.get("hostile_kinds") or {}
        threats_me = (s.get("threats") or {}).get(s["me"], ())
        threat_ids = {u["nr"] for u in threats_me}
        for band in s.get("bands") or ():
            if band.get("at_her_keep"):
                threat_ids.update(band.get("units") or ())
        threat_kind_list = [hostile_kinds[nr] for nr in threat_ids if nr in hostile_kinds]
        home_def_kinds = [
            kinds[nr]
            for nr in (*s["army"]["melee"], *s["army"]["ranged"])
            if nr not in exclude_ids
            and nr in kinds
            and (
                positions.get(nr) is None
                or home is None
                or distance(positions[nr], home) <= HOME_RADIUS
            )
        ]
        power_collapse = False
        if threat_kind_list and home_def_kinds:
            table = self._fight(s)
            t_pow = self.force_combat_power(threat_kind_list, s=s, fight=table)
            d_pow = self.force_combat_power(home_def_kinds, s=s, fight=table)
            avg_d = d_pow / float(len(home_def_kinds))
            eff_d_pow = d_pow + max(0.0, effective_def - len(home_def_kinds)) * avg_d
            power_collapse = t_pow > 1.50 * eff_d_pow
        count_collapse = actual_threats > 1.50 * effective_def
        return (count_collapse or power_collapse), False, actual_threats, effective_def

    def _detach_partial_home_recall(self, s, deficit: int, *, attrition_floor: int) -> list[int]:
        """Proportionally recall ONLY `deficit` committed units (closest to home, not hitting Lord).

        Opus #1: supports smaller early 0k/2k armies down to `>= 6` committed units while always
        preserving a viable remaining strike squad (`>= max(attrition_floor, 4)` for 6..15 units,
        `>= max(attrition_floor, 10)` for >= 16 units).
        """
        st = self._campaign_state
        n_units = len(st.unit_ids)
        if deficit <= 0 or n_units < _PARTIAL_RECALL_MIN_ARMY:
            return []
        max_frac = 0.40 if n_units >= 16 else 0.45
        max_detach = max(1, int(n_units * max_frac))
        if deficit > max_detach:
            return []
        min_remaining = max(attrition_floor, 10 if n_units >= 16 else 4)
        if n_units - deficit < min_remaining:
            return []
        home = s.get("home")
        positions = s.get("positions") or {}
        fights = s.get("fights") or {}
        enemy_lord = (s.get("enemy_lords") or {}).get(st.target)
        candidates = sorted(
            st.unit_ids,
            key=lambda nr: (
                1 if (enemy_lord is not None and fights.get(nr) == enemy_lord) else 0,
                distance(positions[nr], home) if (home is not None and nr in positions) else 0,
                nr,
            ),
        )
        recalled = candidates[:deficit]
        recalled_set = set(recalled)
        st.unit_ids.difference_update(recalled_set)
        st.staging_units.difference_update(recalled_set)
        st.recalled_home_units.update(recalled_set)
        self.campaign_out.difference_update(recalled_set)
        st.last_recall_reason = "partial_home_recall"
        st.last_partial_recall_units = tuple(recalled)
        return recalled

    def _home_defense_shortfall(self, s, exclude_ids):
        """Return `(severe_shortfall, lord_critical, actual_threats, effective_home_defenders)`."""
        home = s.get("home")
        if home is None:
            return False, False, 0, 0
        positions = s.get("positions") or {}
        threats_me = (s.get("threats") or {}).get(s["me"], ())
        threat_ids = {u["nr"] for u in threats_me}
        for band in s.get("bands") or ():
            if band.get("at_her_keep"):
                threat_ids.update(band.get("units") or ())
        actual_threats = len(threat_ids)

        # Count non-campaign defenders currently near home (melee + ranged + garrisoned)
        home_def = 0
        for nr in (*s["army"]["melee"], *s["army"]["ranged"]):
            if nr in exclude_ids:
                continue
            pos = positions.get(nr)
            if pos is None or distance(pos, home) <= HOME_RADIUS:
                home_def += 1

        table = self._fight(s)
        full_lord = table["health"][LORD]
        lord_unit = s.get("lord_unit")
        lord_hp = lord_unit.get("health") if isinstance(lord_unit, dict) else None
        if lord_hp is None and s.get("own_lord") and len(s["own_lord"]) >= 2:
            lord_hp = s["own_lord"][1]
        if lord_hp is None and s.get("lord_health") is not None:
            lord_hp = float(s["lord_health"])
        if lord_hp is None:
            lords_hp_map = s.get("lords_health") or {}
            if s["me"] in lords_hp_map and lords_hp_map[s["me"]] is not None:
                lord_hp = float(lords_hp_map[s["me"]])
        if lord_hp is None:
            ratio_me = s.get("own_lord_hp_ratio")
            if ratio_me is None:
                ratio_me = s.get("my_lord_hp")
            if isinstance(ratio_me, (int, float)) and not isinstance(ratio_me, bool):
                lord_hp = float(ratio_me) * float(full_lord)

        lord_critical = (
            lord_hp is not None
            and 0 < lord_hp < full_lord * fortress.CRITICAL_LORD_HP_RATIO
            and actual_threats > 0
        )
        # Healthy own lord adds modest keep defense credit so 1-2 stray raiders never recall a wave
        effective_def = float(home_def)
        if lord_hp is not None and lord_hp >= full_lord * 0.5:
            effective_def += 2.0

        severe_shortfall = actual_threats > 0 and actual_threats > 1.25 * effective_def
        return severe_shortfall, lord_critical, actual_threats, effective_def

    def _reconcile_campaign(self, s, melee, ranged):
        """Prune dead/missing units and apply the 5 strict recall conditions to an active campaign.

        Opus P0 #1:
        - While `lord_finish` lock is active and home keep is NOT genuinely collapsing, routine
          `campaign_disabled` / `assault_disabled` / non-collapse holds MUST NOT abort the finish!
        - Moderate home threats support proportional partial recall (`_detach_partial_home_recall`)
          instead of aborting a 48-man strike force attacking the enemy Lord.
        """
        st = self._campaign_state
        if not st.unit_ids and st.target is None:
            return

        # Prune units that are genuinely dead/gone (absent from alive army lists),
        # while keeping units whose positions may be transiently absent if still alive.
        alive_combat = set(melee) | set(ranged)
        garrisoned = set(s.get("garrisoned_units") or ())
        st.unit_ids = {nr for nr in st.unit_ids if nr in alive_combat and nr not in garrisoned}
        st.recalled_home_units = {
            nr for nr in st.recalled_home_units if nr in alive_combat and nr not in garrisoned
        }
        st.last_partial_recall_units = ()

        # Clear recalled_home_units only once the home threat has ended (`recall_mode == "none"`
        # and no active threats/bands at our keep).
        threats_me_now = (s.get("threats") or {}).get(s["me"], ())
        bands_at_keep_now = any(b.get("at_her_keep") for b in (s.get("bands") or ()))
        recall_mode_now = str(s.get("recall_mode") or "none")
        if recall_mode_now == "none" and not threats_me_now and not bands_at_keep_now:
            st.recalled_home_units.clear()

        keeps = s.get("keeps") or {}
        eligible = [e for e in (s.get("enemies") or ()) if e in keeps]
        # 1. Target eliminated (always releases even if lord_finish_lock was set)
        if st.target not in eligible:
            self._abort_campaign("target_eliminated")
            return

        lord_finish_locked = self._is_lord_finish_locked(s)
        if not lord_finish_locked:
            # Opus B3: clear stale abort-override lock if enemy Lord HP is observed > 0.35
            el_chk = (s.get("enemy_lords") or {}).get(st.target)
            el_ratio = self._enemy_lord_hp_ratio(s, st.target, el_chk)
            if el_ratio is not None and el_ratio > LORD_FINISH_ENEMY_HP_FRAC:
                if s.get("commit_attack") is False or not s.get("campaign_enabled", True):
                    st.lord_finish_lock = None
        collapsing, lord_critical, act_t, eff_d = self._home_genuinely_collapsing(s, st.unit_ids)
        lord_finish_protected = (
            lord_finish_locked and not collapsing and not s.get("force_abort_lord_finish")
        )

        assault_enabled = bool(s.get("campaign_assault_enabled", True))
        harass_enabled = bool(s.get("campaign_harass_enabled", True))
        if not lord_finish_protected:
            if not s.get("campaign_enabled") or (not assault_enabled and not harass_enabled):
                self._abort_campaign("campaign_disabled")
                return
            if st.mode == "assault" and not assault_enabled:
                self._abort_campaign("assault_disabled")
                return
        if st.mode == "harass" and not harass_enabled:
            self._abort_campaign("harass_disabled")
            return

        min_start_total, min_continue_total, _, _ = self._campaign_thresholds(s)
        attrition_floor = (
            min(min_start_total, max(2 if lord_finish_locked else 4, min_continue_total // 2))
            if st.mode == "assault"
            else 3
        )

        # 2. Explicit emergency defense lock (NOT ordinary _comes(s) or a minor 1-3 unit raid!).
        # When `lord_finish` lock is active, only genuine home collapse (or explicit force abort)
        # can break the finish lock.
        if self._defense_lock_active(s, include_held=False):
            if not lord_finish_protected:
                self._abort_campaign("emergency_defense_lock")
                return

        # 3. Severe home defense shortfall (with stateful proportional partial recall so recalled
        # units walking home are NEVER re-detached on every look — Opus B2!).
        severe_shortfall, lord_crit_sf, _act_t2, _eff_d2 = self._home_defense_shortfall(
            s, st.unit_ids
        )
        if lord_critical or lord_crit_sf:
            self._abort_campaign("lord_critical")
            return
        positions = s.get("positions") or {}
        home = s.get("home")
        in_transit_recalled = {
            nr
            for nr in st.recalled_home_units
            if home is not None and nr in positions and distance(positions[nr], home) > HOME_RADIUS
        }
        if severe_shortfall:
            raw_deficit = max(1, math.ceil(act_t * 1.25 - eff_d))
            remaining_deficit = max(0, raw_deficit - len(in_transit_recalled))
            if remaining_deficit == 0 and not collapsing:
                pass  # Already detached enough units walking home — do NOT repeat or abort!
            elif not collapsing and self._detach_partial_home_recall(
                s, remaining_deficit, attrition_floor=attrition_floor
            ):
                pass
            else:
                self._abort_campaign("severe_home_shortfall")
                return
        elif recall_mode_now == "partial" and int(s.get("recall_units_needed", 0) or 0) > 0:
            req_def = int(s["recall_units_needed"])
            remaining_req = max(0, req_def - len(st.recalled_home_units))
            if remaining_req > 0:
                self._detach_partial_home_recall(s, remaining_req, attrition_floor=attrition_floor)

        # 4. Committed force attrited below continuation floor
        if len(st.unit_ids) < attrition_floor:
            self._abort_campaign("force_attrited")
            return

        # 5. Extended stall: zero progress toward target and zero combat for > 2500 ticks.
        # Opus B4: While `needs_siege_breach` is active AND friendly siege engines are alive/
        # breaching (or siege production is actively underway), refresh `last_progress_tick`
        # instead of prematurely aborting at +2520 ticks!
        tick = int(s.get("tick", 0))
        if st.needs_siege_breach:
            if st.siege_breach_start_tick is None:
                st.siege_breach_start_tick = tick
            active_siege_engines = bool(self._mobile_siege_units(s))
            siege_in_production = (
                bool(s.get("siege_tents"))
                or bool(s.get("own_engineers"))
                or bool(s.get("idle_engineers"))
                or bool((s.get("buildings") or {}).get(fortress.facts.ENGINEERS_GUILD_TYPE))
                or bool(s.get("siege_production_active"))
                or (bool(s.get("can_build_siege", True)) and int(s.get("gold", 300) or 0) >= 150)
            )
            if active_siege_engines:
                st.last_progress_tick = tick
            elif (
                siege_in_production
                and (tick - st.siege_breach_start_tick) <= MAX_SIEGE_BREACH_WAIT_TICKS
            ):
                st.last_progress_tick = tick
        else:
            st.siege_breach_start_tick = None

        located = [nr for nr in st.unit_ids if nr in positions]
        if located:
            cur_center = centre(located, positions)
            cur_dist = distance(cur_center, keeps[st.target])
            fights = s.get("fights") or {}
            in_combat = any(fights.get(nr) is not None for nr in st.unit_ids)
            attrition_happened = (
                self._campaign_last_count > 0 and len(st.unit_ids) < self._campaign_last_count
            )
            if st.best_dist == math.inf:
                st.best_dist = cur_dist
                st.last_progress_tick = tick
            elif cur_dist <= st.best_dist - 1.5 or in_combat or attrition_happened:
                st.best_dist = min(st.best_dist, cur_dist)
                st.last_progress_tick = tick
            elif tick - st.last_progress_tick > 2500:
                self._abort_campaign("campaign_stalled")
                return
            self._campaign_last_count = len(st.unit_ids)

        self.campaign_out = set(st.unit_ids)
        self._campaign_target = st.target

    @staticmethod
    def _siege_fire_range(s, kind):
        """Per-engine live firing range (tiles) from `rules.unit_range[kind]`.

        OpenSHC `UpdateCatapult.cpp:476` (75 Vanilla / 57 Ascension) and
        `UpdateTrebuchet.cpp:365` (85 Vanilla / 68 Ascension).
        - Stationary Trebuchets (`moves=False`) use their full live range minus a 1-tile rounding
          margin so a Trebuchet 60 tiles from a target under Ascension (`range=68`) FIRES!
        - Mobile Catapults use a conservative approach envelope safely inside their live cap.
        """
        raw_rng = None
        rules_obj = s.get("rules")
        if rules_obj is not None:
            unit_rng = getattr(rules_obj, "unit_range", None) or getattr(
                rules_obj, "unit_nominal_range", None
            )
            if isinstance(unit_rng, collections.abc.Mapping) and kind in unit_rng:
                cand = unit_rng[kind]
                if cand is not None and float(cand) > 0:
                    raw_rng = float(cand)
        if raw_rng is None:
            if kind == 40 and s.get("trebuchet_range") is not None:
                raw_rng = float(s["trebuchet_range"])
            elif kind == 39 and s.get("catapult_range") is not None:
                raw_rng = float(s["catapult_range"])
            else:
                raw_rng = float(_DEFAULT_SIEGE_RANGE.get(kind, 75))
        if kind in _STATIONARY_SIEGE_ARTILLERY:
            return max(20.0, raw_rng - 1.0)
        margin = min(8.0, max(4.0, raw_rng * 0.10))
        return max(25.0, min(65.0, raw_rng - margin))

    @staticmethod
    def _unit_combat_power(kind, table, prices):
        """Balance-aware combat power weight for one unit of `kind` from live `fight` + `prices`.

        Combines HP, melee/ranged damage effectiveness, and economic cost weight so 1 Slave
        NEVER equals 1 Knight, and scales automatically across Vanilla 1.41 & Ascension 1.2.0.
        """
        hp = float((table.get("health") or {}).get(kind, 12000) or 12000)
        hp_term = (max(1000.0, hp) / 12000.0) ** 0.75

        m_row = (table.get("melee") or {}).get(kind) or {}
        m_vals = [float(m_row[v]) for v in (22, 27, 70, 75) if v in m_row]
        melee_term = (sum(m_vals) / len(m_vals) / 30.0) if m_vals else 0.50

        ranged_term = 0.0
        shots_tbl = table.get("shots") or {}
        if kind in shots_tbl:
            s_row = shots_tbl[kind] or {}
            s_vals = [float(s_row[v]) for v in (22, 27, 70, 75) if v in s_row]
            shot_eff = (sum(s_vals) / len(s_vals)) if s_vals else 0.10
            rng = float((table.get("reach") or {}).get(kind, 40) or 40)
            ranged_term = shot_eff * 1.15 * (0.65 + 0.35 * min(1.5, rng / 50.0))

        atk_term = max(melee_term, ranged_term) + 0.20 * min(melee_term, ranged_term)

        base_kit = _DEFAULT_COMBAT_COST.get(kind, 50.0)
        raw_cost = prices.get(kind) if isinstance(prices, collections.abc.Mapping) else None
        if raw_cost is not None and float(raw_cost) > 0.0:
            if kind in _EURO_BARRACKS_KINDS:
                cost = max(float(raw_cost), base_kit)
            else:
                cost = float(raw_cost)
        else:
            cost = base_kit
        cost_term = math.sqrt(max(5.0, cost) / 50.0)

        power = 0.40 * hp_term + 0.40 * atk_term + 0.20 * cost_term
        if kind in (28, HORSE_ARCHER):
            power *= 1.08
        return max(0.15, power)

    def force_combat_power(self, units_or_counts, *, s=None, fight=None, rules=None):
        """Compute balance-aware total combat power for a `{kind: count}` mapping or list of kinds."""
        if fight is not None:
            table = fight
        elif rules is not None:
            table = fight_for_rules(rules)
        else:
            table = self._fight(s)
        prices = _resolve_prices(s, table, rules=rules)
        total = 0.0
        if isinstance(units_or_counts, collections.abc.Mapping):
            for kind, cnt in units_or_counts.items():
                if cnt and cnt > 0:
                    total += float(cnt) * self._unit_combat_power(int(kind), table, prices)
        else:
            for kind in units_or_counts or ():
                if kind is not None:
                    total += self._unit_combat_power(int(kind), table, prices)
        return total

    @staticmethod
    def _risk_appetite(s):
        """Extract offensive risk appetite in `[0.0, 1.0]` (`0.2` conservative .. `0.8` aggressive).

        Matches `strike.py:_min_storm_odds` (`s["risk_quantile"]`), and also accepts a raw
        `mind_decision` object (converting Mind downside conservatism `q` -> `1.0 - q`).
        """
        raw = s.get("risk_quantile")
        if raw is not None:
            try:
                val = float(raw)
                if math.isfinite(val):
                    return max(0.0, min(1.0, val))
            except (TypeError, ValueError):
                pass
        md = s.get("mind_decision")
        if md is not None:
            for gate in getattr(md, "audit_trace", ()) or ():
                if getattr(gate, "gate_name", None) == "military.risk_quantile":
                    g_in = getattr(gate, "inputs", None) or {}
                    if "risk_quantile" in g_in:
                        try:
                            downside_q = float(g_in["risk_quantile"])
                            if math.isfinite(downside_q):
                                return max(0.0, min(1.0, 1.0 - downside_q))
                        except (TypeError, ValueError):
                            pass
        return 0.5

    def required_assault_strength(
        self,
        s,
        target,
        *,
        defence_count=None,
        defence_kinds=None,
        fortifications=None,
        siege_supported=False,
        fallback_unit_weight=1.0,
        fight=None,
        rules=None,
    ):
        """Balance-aware required combat power to launch an assault against `target`.

        Uses live `fight`/`rules` HP + damage + cost weights, tower/gatehouse/wall fortification
        bonuses (discounted when siege is in support range), and monotonic `risk_quantile` scaling
        (higher risk appetite lowers threshold slightly; conservative risk raises it). Falls back
        cleanly when `fight`, `rules`, or `defence_kinds` are omitted.
        """
        if fight is not None:
            table = fight
        elif rules is not None:
            table = fight_for_rules(rules)
        else:
            table = self._fight(s)

        min_start_total, _, _, _ = self._campaign_thresholds(s)
        keeps = s.get("keeps") or {}
        eligible = [e for e in (s.get("enemies") or ()) if e in keeps]
        defence_map = s.get("defence") or {}
        teams_map = s.get("teams") or {}
        field_map = s.get("field") or {}

        own_def_cnt = (
            int(defence_count)
            if defence_count is not None
            else int(defence_map.get(target, 0) or 0)
        )

        # Resolve known defender unit kinds from explicit arg, `s["defence_kinds"]`, or visible
        # hostiles near `keeps[target]` (excluding enemy lord).
        raw_kinds = (
            defence_kinds
            if defence_kinds is not None
            else ((s.get("defence_kinds") or {}).get(target) or {})
        )
        explicit_kinds = bool(raw_kinds)
        kind_counts = {int(k): int(c) for k, c in raw_kinds.items() if c and int(c) > 0}
        if not kind_counts and target in keeps:
            hostile = s.get("hostile") or {}
            hostile_kinds = s.get("hostile_kinds") or {}
            e_lord = (s.get("enemy_lords") or {}).get(target)
            t_keep = keeps[target]
            for hnr, hpt in hostile.items():
                if hnr == e_lord:
                    continue
                if distance(hpt, t_keep) <= situation.THREAT_RADIUS:
                    hk = hostile_kinds.get(hnr)
                    if hk is not None and hk != LORD:
                        kind_counts[int(hk)] = kind_counts.get(int(hk), 0) + 1

        # Fortification bonus from towers, gatehouses, and walls around `target`.
        raw_forts = (
            fortifications
            if fortifications is not None
            else (s.get("enemy_fortifications") or {}).get(target)
        )
        wall_cnt = float(_target_walls(s, target)[0])
        fort_score = _fortification_score(raw_forts) + min(10.0, 0.25 * wall_cnt)
        if fort_score > 0.0:
            if siege_supported:
                fort_mult = 1.0 + min(0.15, fort_score / 180.0)
                fort_flat = min(2.5, fort_score * 0.04)
            else:
                fort_mult = 1.0 + min(0.45, fort_score / 80.0)
                fort_flat = min(6.0, fort_score * 0.12)
        else:
            fort_mult = 1.0
            fort_flat = 0.0

        # Same-team nearby allied reinforcement credit (matches `_coalition_defense`).
        def _coalition_extra_power(unit_wt):
            cand_team = teams_map.get(target)
            if not cand_team or int(cand_team) <= 0 or target not in keeps:
                return 0.0
            cand_keep = keeps[target]
            dk_map = s.get("defence_kinds") or {}
            fk_map = s.get("field_kinds") or {}
            extra_p = 0.0
            for ally_e in eligible:
                if ally_e == target or teams_map.get(ally_e) != cand_team:
                    continue
                if ally_e in keeps:
                    d_keep = distance(keeps[ally_e], cand_keep)
                    w_frac = 0.50 if d_keep <= 60 else (0.25 if d_keep <= 110 else 0.0)
                    if w_frac > 0.0:
                        ak = dk_map.get(ally_e)
                        if ak:
                            extra_p += w_frac * self.force_combat_power(
                                ak, s=s, fight=table, rules=rules
                            )
                        else:
                            extra_p += w_frac * float(defence_map.get(ally_e, 0) or 0) * unit_wt
                ally_field = int(field_map.get(ally_e, 0) or 0)
                if ally_field >= 4:
                    afk = fk_map.get(ally_e)
                    if afk:
                        extra_p += 0.50 * self.force_combat_power(
                            afk, s=s, fight=table, rules=rules
                        )
                    else:
                        extra_p += 0.50 * float(ally_field) * unit_wt
            return extra_p

        unit_wt = max(0.25, float(fallback_unit_weight))
        if kind_counts:
            known_heads = sum(kind_counts.values())
            raw_def_power = self.force_combat_power(kind_counts, s=s, fight=table, rules=rules)
            avg_def_wt = raw_def_power / float(max(1, known_heads))
            if own_def_cnt > known_heads:
                unseen_wt = avg_def_wt if explicit_kinds else unit_wt
                raw_def_power += float(own_def_cnt - known_heads) * unseen_wt
            extra_power = _coalition_extra_power(avg_def_wt if explicit_kinds else unit_wt)
            total_def_power = (raw_def_power + extra_power) * fort_mult + fort_flat
            min_power_floor = float(min_start_total) * 0.50
        else:
            # Unknown defender kinds: benchmark unknown heads at attacker average weight so
            # headcount comparisons remain honest and backward-compatible.
            extra_power = _coalition_extra_power(unit_wt)
            total_def_power = (float(own_def_cnt) * unit_wt + extra_power) * fort_mult + fort_flat
            min_power_floor = float(min_start_total) * unit_wt

        base_mult = 0.95 if siege_supported else 1.15
        risk_appetite = self._risk_appetite(s)
        risk_mult = 1.15 - 0.30 * risk_appetite  # 0.0 -> 1.15 (cautious), 0.5 -> 1.0, 1.0 -> 0.85
        return max(min_power_floor, total_def_power * base_mult) * risk_mult

    def _abort_secondary_front(self):
        """Clear secondary multi-front unit ownership cleanly."""
        self._secondary_front_units.clear()
        self._secondary_front_target = None

    @staticmethod
    def _requested_squad_fronts(s):
        raw = s.get("squad_fronts")
        if raw is not None:
            try:
                return max(1, int(raw))
            except (TypeError, ValueError):
                return 1
        md = s.get("mind_decision")
        if md is not None and getattr(md, "military_intent", None) is not None:
            mil = md.military_intent
            sf = int((getattr(mil, "params", None) or {}).get("squad_fronts", 1) or 1)
            if str(getattr(mil, "action", "") or "").startswith("multi_front_strike:"):
                sf = max(2, sf)
            return max(1, sf)
        return 1

    def _secondary_front_authorized(self, s):
        """Treat `squad_fronts >= 2` strictly as capacity gated by offensive authorization.

        Requires:
        - `squad_fronts >= 2`
        - campaigns enabled & at least one offensive mode (assault or harass) enabled
        - NOT in home crisis / emergency defense / defense lock / `self.held` / home shortfall
        - NOT in a hold/defense military action without `commit_attack=True`
        - actual offensive authorization (`commit_attack=True` OR active harassment)
        - `>= 2` eligible enemies in `keeps`
        """
        if self._requested_squad_fronts(s) < 2:
            return False
        assault_enabled = bool(s.get("campaign_assault_enabled", True))
        harass_enabled = bool(s.get("campaign_harass_enabled", True))
        if not s.get("campaign_enabled") or (not assault_enabled and not harass_enabled):
            return False
        if (
            self.held
            or self._defense_lock_active(s, include_held=True)
            or bool(
                s.get("home_crisis")
                or s.get("mind_home_crisis")
                or s.get("mind_emergency_defense")
                or s.get("emergency_defense")
            )
        ):
            return False
        keeps = s.get("keeps") or {}
        eligible = [e for e in (s.get("enemies") or ()) if e in keeps]
        if len(eligible) < 2:
            return False

        # Resolve `commit_attack` and hold/defense military action cleanly from `s` or `mind_decision`.
        md = s.get("mind_decision")
        mil = getattr(md, "military_intent", None) if md is not None else None
        mil_params = (getattr(mil, "params", None) or {}) if mil is not None else {}
        if mil_params.get("home_crisis_active"):
            return False
        mil_action = str(
            s.get("military_action")
            or (getattr(mil, "action", "") if mil is not None else "")
            or ""
        )
        hold_mode = mil_action in (
            "emergency_home_defense",
            "defend_home",
            "build_defence_chest",
        ) or mil_action.startswith(("hold_and_prepare:", "recruit_and_mass:", "fallback_"))
        if hold_mode:
            return False

        # Explicit `commit_attack=False` unconditionally vetoes ALL secondary-front attacks across
        # every strike variant (zero exceptions, even if an earlier harass campaign was active).
        if s.get("commit_attack") is False or (
            mil is not None and mil_params.get("commit_attack") is False
        ):
            return False

        if "commit_attack" in s and s["commit_attack"] is not None:
            commit_ok = bool(s["commit_attack"])
        elif mil is not None and "commit_attack" in mil_params:
            commit_ok = bool(mil_params["commit_attack"])
        else:
            commit_ok = False

        active_harass = harass_enabled and (
            bool(s.get("active_harassment"))
            or (
                bool(self._campaign_state.unit_ids)
                and self._campaign_state.mode == "harass"
                and self._campaign_state.target in eligible
            )
        )
        if not (commit_ok or active_harass):
            return False

        severe_shortfall, lord_critical, _, _ = self._home_defense_shortfall(
            s, self._campaign_state.unit_ids | self._secondary_front_units
        )
        if severe_shortfall or lord_critical:
            return False
        return True

    def _reconcile_secondary_front(self, s, melee, ranged):
        """Prune dead/garrisoned/reclaimed units and abort secondary front if unauthorized."""
        if not self._secondary_front_units and self._secondary_front_target is None:
            return
        alive_combat = set(melee) | set(ranged)
        garrisoned = set(s.get("garrisoned_units") or ())
        busy = (
            set(self._campaign_state.unit_ids)
            | set(self.strikes.out)
            | set(self.escort.out)
            | set(self.by_lord)
            | garrisoned
        )
        self._secondary_front_units = {
            nr for nr in self._secondary_front_units if nr in alive_combat and nr not in busy
        }
        keeps = s.get("keeps") or {}
        eligible = [e for e in (s.get("enemies") or ()) if e in keeps]
        if (
            not self._secondary_front_authorized(s)
            or self._secondary_front_target not in eligible
            or self._secondary_front_target == self._campaign_target
            or len(self._secondary_front_units) < 2
        ):
            self._abort_secondary_front()

    def _secondary_front(self, s, rest_melee, rest_ranged, camp_plan, garrisoned):
        """Council-owned deterministic secondary multi-front harassment allocation.

        Runs inside `Council.decide()` BEFORE `guard_home`/`rings_home` and BEFORE order
        deduplication so secondary-front ownership persists cleanly across observations, stays
        strictly disjoint from primary assault & garrison orders, and emits canonical `because`
        metadata with `"place": secondary_target`, `"front": "secondary"`, `"role": ...`.
        """
        if not self._secondary_front_authorized(s):
            self._abort_secondary_front()
            return []

        keeps = s.get("keeps") or {}
        home = s["home"]
        positions = s.get("positions") or {}
        kinds = s.get("kinds") or {}
        hostile = s.get("hostile") or {}
        hostile_kinds = s.get("hostile_kinds") or {}
        defence_map = s.get("defence") or {}
        enemy_workers = s.get("enemy_workers") or {}
        eligible = [e for e in (s.get("enemies") or ()) if e in keeps]
        if len(eligible) < 2:
            self._abort_secondary_front()
            return []

        primary_target = self._campaign_target
        if primary_target not in eligible:
            jt = s.get("joint_target")
            if jt in eligible:
                primary_target = jt
            elif self.ffa_target in eligible:
                primary_target = self.ffa_target
            else:
                primary_target = eligible[0]

        secondary_candidates = [e for e in eligible if e != primary_target]
        if not secondary_candidates:
            self._abort_secondary_front()
            return []

        # Astra P1 #6: Build ONE Chebyshev spatial grid (radius=10) over guard tiles and
        # pre-bucket enemy workers by target slot in a single O(N_guards + N_workers) pass,
        # eliminating the O(N^2) worker x guard scan and the duplicate call after target selection.
        # Exact bit-for-bit parity with brute-force `any(distance(w_pos, gp) <= 10)`.
        lord_tiles = s.get("lord_tiles") or {}
        sec_cand_set = frozenset(secondary_candidates)
        workers_by_owner: dict[int, list[tuple[int, tuple[int, int]]]] = {}
        if enemy_workers:
            for w_nr, w_info in enemy_workers.items():
                if not isinstance(w_info, collections.abc.Mapping):
                    continue
                w_owner = w_info.get("owner")
                if w_owner not in sec_cand_set:
                    continue
                raw_pos = w_info.get("pos")
                if raw_pos is None or len(raw_pos) < 2:
                    continue
                workers_by_owner.setdefault(w_owner, []).append(
                    (int(w_nr), (int(raw_pos[0]), int(raw_pos[1])))
                )

        guard_grid = None
        if workers_by_owner:
            # Reuse cached grid within the same observation snapshot when `hostile` is unchanged.
            snap_key = (self.pictures, id(hostile), len(hostile), id(hostile_kinds))
            cached_gg = getattr(self, "_sec_guard_grid", None)
            if self.pictures > 0 and cached_gg is not None and cached_gg[0] == snap_key:
                guard_grid = cached_gg[1]
            else:
                guard_tiles = [
                    (int(pt[0]), int(pt[1]))
                    for hnr, pt in hostile.items()
                    if hostile_kinds.get(hnr) not in _WORKER_KINDS
                ]
                guard_grid = situation.soldier_grid(guard_tiles, radius=10)
                if self.pictures > 0:
                    self._sec_guard_grid = (snap_key, guard_grid)

        unprotected_cache: dict[int, list[tuple[int, int, tuple[int, int]]]] = {}

        def _unprotected_workers(target_slot):
            cached = unprotected_cache.get(target_slot)
            if cached is not None:
                return cached
            e_keep = keeps.get(target_slot)
            slot_workers = workers_by_owner.get(target_slot)
            if e_keep is None or not slot_workers:
                unprotected_cache[target_slot] = []
                return []
            e_lord_tile = lord_tiles.get(target_slot) or e_keep
            lx, ly = int(e_lord_tile[0]), int(e_lord_tile[1])
            hx, hy = int(home[0]), int(home[1])
            sees = guard_grid.sees
            cands = []
            for w_nr, w_pos in slot_workers:
                wx, wy = w_pos
                dx_l = wx - lx
                if dx_l < 0:
                    dx_l = -dx_l
                dy_l = wy - ly
                if dy_l < 0:
                    dy_l = -dy_l
                if (dx_l if dx_l >= dy_l else dy_l) <= 10:
                    continue
                if sees(wx, wy):
                    continue
                dx_h = wx - hx
                if dx_h < 0:
                    dx_h = -dx_h
                dy_h = wy - hy
                if dy_h < 0:
                    dy_h = -dy_h
                cands.append((dx_h if dx_h >= dy_h else dy_h, w_nr, w_pos))
            cands.sort()
            unprotected_cache[target_slot] = cands
            return cands

        def _exposed_hostiles(target_slot):
            e_keep = keeps.get(target_slot)
            if e_keep is None:
                return []
            e_lord = (s.get("enemy_lords") or {}).get(target_slot)
            return [
                hnr
                for hnr, pt in hostile.items()
                if hnr != e_lord
                and hnr not in self.out_of_reach
                and 14 <= distance(pt, e_keep) <= 55
            ]

        # Pick best valid secondary target: exposed workers first, then weakest/nearest keep.
        if self._secondary_front_target in secondary_candidates and self._secondary_front_units:
            sec_target = self._secondary_front_target
        else:
            sec_target = min(
                secondary_candidates,
                key=lambda e: (
                    0 if _unprotected_workers(e) else 1,
                    int(defence_map.get(e, 0) or 0),
                    distance(home, keeps[e]),
                    e,
                ),
            )

        sec_workers = _unprotected_workers(sec_target)
        sec_exposed = _exposed_hostiles(sec_target)
        sec_def = int(defence_map.get(sec_target, 0) or 0)
        # Validate target viability: must have exposed workers, exposed field units, or a vulnerable keep.
        if not sec_workers and not sec_exposed and sec_def > 24:
            self._abort_secondary_front()
            return []

        # Allocate or retain secondary-front units (strictly disjoint from primary campaign,
        # recalled home defenders, & garrison).
        recalled_home = self._campaign_state.recalled_home_units
        sec_units = sorted(
            nr
            for nr in self._secondary_front_units
            if nr in positions
            and nr not in garrisoned
            and nr not in self.campaign_out
            and nr not in recalled_home
        )
        if not sec_units:
            # 1. Prefer surplus non-garrisoned mobile units left free after primary campaign.
            free_mobile = [
                nr
                for nr in (*rest_ranged, *rest_melee)
                if nr in positions
                and nr not in garrisoned
                and nr not in self.campaign_out
                and nr not in recalled_home
                and kinds.get(nr) in _SECONDARY_MOBILE_KINDS
            ]
            # Keep a minimum home guard slice before peeling from free home units.
            home_keep_floor = 4
            if len(free_mobile) >= home_keep_floor + 4:
                free_mobile.sort(
                    key=lambda nr: (
                        0 if kinds.get(nr) == HORSE_ARCHER else (1 if kinds.get(nr) == 28 else 2),
                        -distance(positions[nr], home),
                        nr,
                    )
                )
                take_n = min(8, max(4, (len(free_mobile) - home_keep_floor) // 2))
                sec_units = sorted(free_mobile[:take_n])
            elif len(self.campaign_out) >= 16 and camp_plan:
                # 2. Carve an auxiliary mobile wing from a large primary campaign while keeping
                #    primary lethal (`>= max(12, min_start_total)`).
                min_start_total, _, min_start_melee, _ = self._campaign_thresholds(s)
                prim_floor = max(12, min_start_total)
                prim_melee_cnt = sum(
                    1 for nr in self.campaign_out if kinds.get(nr) in _CAMPAIGN_MELEE
                )
                mobile_prim = [
                    nr
                    for nr in self.campaign_out
                    if nr in positions
                    and nr not in garrisoned
                    and kinds.get(nr) in _SECONDARY_MOBILE_KINDS
                ]
                mobile_prim.sort(
                    key=lambda nr: (
                        0 if kinds.get(nr) == HORSE_ARCHER else (1 if kinds.get(nr) == 28 else 2),
                        nr,
                    )
                )
                max_peel = min(len(mobile_prim), len(self.campaign_out) - prim_floor)
                split_n = min(max_peel, max(4, len(self.campaign_out) // 4))
                if split_n >= 4:
                    picked = []
                    melee_left = prim_melee_cnt
                    for nr in mobile_prim:
                        if len(picked) >= split_n:
                            break
                        if kinds.get(nr) in _CAMPAIGN_MELEE and melee_left <= min_start_melee:
                            continue
                        if kinds.get(nr) in _CAMPAIGN_MELEE:
                            melee_left -= 1
                        picked.append(nr)
                    if len(picked) >= 4:
                        peel_set = set(picked)
                        self._campaign_state.unit_ids.difference_update(peel_set)
                        self._campaign_state.staging_units.difference_update(peel_set)
                        self.campaign_out.difference_update(peel_set)
                        # Remove peeled units in-place from `camp_plan` so no unit receives two orders.
                        rebuilt_camp = []
                        for u_list, ord_d in camp_plan:
                            rem_u = [nr for nr in u_list if nr not in peel_set]
                            if rem_u:
                                rebuilt_camp.append((rem_u, ord_d))
                        camp_plan[:] = rebuilt_camp
                        sec_units = sorted(peel_set)

        if len(sec_units) < 2:
            self._abort_secondary_front()
            return []

        self._secondary_front_units = set(sec_units)
        self._secondary_front_target = sec_target

        table = self._fight(s)

        def _snap_sec(tile, toward, ref_pos, max_dist, *, origin=None, kind=None):
            return self._snap_walkable_tile(
                s, tile, toward, ref_pos, max_dist, origin=origin, kind=kind
            )

        if sec_workers:
            _d, w_nr, w_pos = sec_workers[0]
            return self._split_ranged_attack(
                s,
                sec_units,
                w_nr,
                w_pos,
                "strike",
                "campaign_harass",
                sec_target,
                table,
                snap_fn=_snap_sec,
                front="secondary",
                role="worker_hunt",
            )
        if sec_exposed:
            h_target = min(
                sec_exposed,
                key=lambda nr: (
                    0 if hostile_kinds.get(nr) in _CAMPAIGN_PRIORITY_TARGETS else 1,
                    distance(hostile[nr], home),
                    nr,
                ),
            )
            return self._split_ranged_attack(
                s,
                sec_units,
                h_target,
                hostile.get(h_target),
                "strike",
                "campaign_harass",
                sec_target,
                table,
                snap_fn=_snap_sec,
                front="secondary",
                role="secondary_harass",
            )

        # Patrol at active balance standoff outside secondary enemy keep (NEVER 12 tiles!).
        sec_keep = keeps[sec_target]
        sec_reaches = []
        rules_obj = s.get("rules")
        u_rng = (
            getattr(rules_obj, "unit_range", None) or getattr(rules_obj, "unit_nominal_range", None)
            if rules_obj is not None
            else None
        )
        for nr in sec_units:
            k = kinds.get(nr)
            if isinstance(u_rng, collections.abc.Mapping) and k in u_rng and u_rng[k]:
                sec_reaches.append(float(u_rng[k]))
            elif k in (table.get("reach") or {}):
                sec_reaches.append(float(table["reach"][k]))
        standoff_d = max(16, int(round(statistics.median(sec_reaches))) - 6) if sec_reaches else 24
        dx, dy = home[0] - sec_keep[0], home[1] - sec_keep[1]
        dist = math.hypot(dx, dy) or 1.0
        scale = min(1.0, standoff_d / dist)
        patrol = (
            max(6, min(393, round(sec_keep[0] + dx * scale))),
            max(6, min(393, round(sec_keep[1] + dy * scale))),
        )
        return [
            (
                sec_units,
                self._order(
                    s,
                    "strike",
                    "move",
                    patrol,
                    "campaign_harass",
                    sec_target,
                    front="secondary",
                    role="secondary_harass",
                ),
            )
        ]

    @staticmethod
    def _mobile_siege_units(s):
        """Return sorted own campaign siege unit IDs (`39` Catapult, `40` Trebuchet, `59` Battering Ram)."""
        kinds = s.get("kinds") or {}
        ms_kinds = s.get("mobile_siege_kinds") or {}
        combat_ids = (
            set((s.get("army") or {}).get("melee", ()))
            | set((s.get("army") or {}).get("ranged", ()))
            | set((s.get("army") or {}).get("raiders", ()))
        )
        found = set()
        for nr in s.get("own_mobile_siege") or ():
            utype = ms_kinds.get(nr, kinds.get(nr))
            if utype is None or utype in _CAMPAIGN_ACTIVE_SIEGE:
                found.add(int(nr))
        for nr in s.get("own_stationary_siege") or ():
            utype = ms_kinds.get(nr, kinds.get(nr))
            if utype is None or utype in _STATIONARY_SIEGE_ARTILLERY:
                found.add(int(nr))
        for eng in s.get("siege_engines") or ():
            if isinstance(eng, collections.abc.Mapping):
                enr = eng.get("nr")
                etype = eng.get("type")
                if enr is not None and etype in _CAMPAIGN_ACTIVE_SIEGE:
                    found.add(int(enr))
        for nr, utype in ms_kinds.items():
            if utype in _CAMPAIGN_ACTIVE_SIEGE:
                found.add(int(nr))
        for nr, utype in kinds.items():
            if utype in _CAMPAIGN_ACTIVE_SIEGE and nr not in combat_ids:
                found.add(int(nr))
        return sorted(found)

    def _campaign(self, s, rest_melee, rest_ranged):
        """Combined-arms frontline offensive push, rolling siege bombardment, and Horse-Archer harassment.

        Maintains durable campaign ownership via `self._campaign_state` across observations:
        - Committed units stay owned by the active campaign and are NOT recalled for minor
          raids or distant `self._comes(s)` bands; recalls happen ONLY on the 5 strict rules.
        - Batches reinforcements (`>= max(4, min_start_total // 4)`) so newly recruited
          soldiers never trickle out 1-by-1 during an active march.
        - Integrates own mobile siege (`UT_S_CATAPULT=39`, `UT_S_TREBUCHET=40`, `UT_S_BATTERINGRAM=59`)
          to bombard enemy Towers/Gatehouses (`verb="raze"`, NEVER shooting the Lord!).
        - Breaches closed enemy Gatehouses/Towers with melee whenever `enemy_lord` is unreachable
          or behind intact gatehouses, then transitions immediately to storm/finish onto `enemy_lord`.
        - Scales decisively in 1v3 coalitions by capping home reserves for large armies (>=35 melee).
        """
        if self._campaign_reconciled_pic != self.pictures or self.pictures == 0:
            all_m = list(dict.fromkeys([*(s.get("army") or {}).get("melee", ()), *rest_melee]))
            all_r = list(dict.fromkeys([*(s.get("army") or {}).get("ranged", ()), *rest_ranged]))
            self._reconcile_campaign(s, all_m, all_r)

        if self._campaign_aborted_pic == self.pictures and self.pictures > 0:
            self.campaign_out = set()
            self._campaign_target = None
            return []

        st = self._campaign_state
        mil_action_c = str(s.get("military_action") or "")
        explicit_harass_c = mil_action_c.startswith(("harass", "raid", "skirmish")) or bool(
            s.get("active_harassment")
        )
        allow_raid_c = bool(s.get("allow_raid", False))
        is_emergency_c = bool(
            s.get("mind_emergency_defense")
            or s.get("home_crisis")
            or s.get("siege_camp_detected")
            or mil_action_c in ("defend_home", "emergency_home_defense", "anti_siege_sortie")
        )
        defensive_hold_c = mil_action_c.startswith(
            (
                "hold_and_",
                "build_defence_chest",
                "recruit_and_mass",
                "defend_home",
                "emergency_home_defense",
                "anti_siege_sortie",
                "fallback_",
            )
        ) or (s.get("commit_attack") is False and not explicit_harass_c)
        lord_finish_protected = (
            st.mode == "assault"
            and bool(st.unit_ids)
            and self._is_lord_finish_locked(s)
            and not self._home_genuinely_collapsing(s, st.unit_ids)[0]
            and not s.get("force_abort_lord_finish")
        )
        assault_enabled = (
            bool(s.get("campaign_assault_enabled", True)) and not defensive_hold_c
        ) or lord_finish_protected
        # Opus Wave 14 #2: Explicit `allow_raid=True` decouples fast worker raiding from
        # full-assault veto while preserving strict home-crisis / emergency / siege-camp vetoes
        # and exact backward compatibility whenever `allow_raid` is False or omitted!
        harass_enabled = bool(s.get("campaign_harass_enabled", True)) and (
            (not defensive_hold_c) or (allow_raid_c and not is_emergency_c)
        )
        if (not s.get("campaign_enabled") and not lord_finish_protected) or (
            not assault_enabled and not harass_enabled
        ):
            if defensive_hold_c and (st.unit_ids or st.target is not None):
                self._abort_campaign("defensive_hold")
            self._harass_kiting_units.clear()
            self.campaign_out = set()
            self._campaign_target = None
            return []

        keeps = s.get("keeps") or {}
        eligible = [e for e in (s.get("enemies") or ()) if e in keeps]
        if not eligible:
            if st.unit_ids or st.target is not None:
                self._abort_campaign("target_eliminated")
            return []

        home = s["home"]
        tick = int(s.get("tick", 0))
        defence_map = s.get("defence") or {}
        positions = s.get("positions") or {}
        kinds = s.get("kinds") or {}
        ms_kinds = s.get("mobile_siege_kinds") or {}
        hostile = s.get("hostile") or {}
        hostile_kinds = s.get("hostile_kinds") or {}
        siege_and_ranged = _CAMPAIGN_PRIORITY_TARGETS
        garrisoned = set(s.get("garrisoned_units") or ())
        table = self._fight(s)
        mobile_siege = [nr for nr in self._mobile_siege_units(s) if nr not in garrisoned]

        def _siege_kind(nr):
            if nr in ms_kinds:
                return ms_kinds[nr]
            if nr in kinds:
                return kinds[nr]
            for eng in s.get("siege_engines") or ():
                if (
                    isinstance(eng, collections.abc.Mapping)
                    and eng.get("nr") == nr
                    and eng.get("type")
                ):
                    return int(eng["type"])
            return 39

        # Per-engine-type firing envelopes strictly from live `rules.unit_range[kind]`:
        # Catapult (39, mobile): 75 Vanilla / 57 Ascension;
        # Trebuchet (40, stationary `moves=False`): 85 Vanilla / 68 Ascension!
        fire_range = self._siege_fire_range(s, 39)
        treb_fire_range = self._siege_fire_range(s, 40)
        siege_standoff = max(24, int(round(fire_range - 10)))

        def _standoff(origin, dest, tiles_back):
            dx, dy = origin[0] - dest[0], origin[1] - dest[1]
            dist = math.hypot(dx, dy) or 1.0
            scale = min(1.0, tiles_back / dist)
            x = max(6, min(393, round(dest[0] + dx * scale)))
            y = max(6, min(393, round(dest[1] + dy * scale)))
            return (x, y)

        def _snap_walkable(tile, toward, ref_pos, max_dist, *, origin=None, kind=None):
            return self._snap_walkable_tile(
                s, tile, toward, ref_pos, max_dist, origin=origin, kind=kind
            )

        def _siege_in_support_range(cand):
            if not mobile_siege or cand not in keeps:
                return False
            c_keep = keeps[cand]
            _, _, c_forts = _target_fortifications(s, cand)
            cand_pts = [c_keep, *((f["x"], f["y"]) for f in c_forts)]
            cat_support_cap = fire_range + 20.0
            for nr in mobile_siege:
                pos = positions.get(nr)
                if pos is None:
                    continue
                eng_dist = min(math.hypot(pos[0] - tx, pos[1] - ty) for tx, ty in cand_pts)
                kind = _siege_kind(nr)
                if kind in _STATIONARY_SIEGE_ARTILLERY and eng_dist <= treb_fire_range:
                    # Stationary Trebuchet cannot roll closer: only supports if ALREADY in fire range!
                    return True
                if kind in _MOBILE_SIEGE_ARTILLERY and eng_dist <= cat_support_cap:
                    return True
                if kind in _MOBILE_SIEGE_RAM and eng_dist <= 55:
                    return True
            return False

        min_start_total, min_continue_total, min_start_melee, _ = self._campaign_thresholds(s)

        # Separate already-committed campaign units from unassigned free home units.
        # Opus B2: Exclude `st.recalled_home_units` from campaign reinforcement/assault pools
        # while the home threat persists so recalled defenders actually walk home and defend!
        recalled_home = st.recalled_home_units
        army_melee = (s.get("army") or {}).get("melee", ())
        army_ranged = (s.get("army") or {}).get("ranged", ())
        committed_melee = [
            nr
            for nr in dict.fromkeys([*army_melee, *rest_melee])
            if nr in st.unit_ids and nr not in garrisoned and kinds.get(nr) in _CAMPAIGN_MELEE
        ]
        committed_ranged = [
            nr
            for nr in dict.fromkeys([*army_ranged, *rest_ranged])
            if nr in st.unit_ids and nr not in garrisoned and kinds.get(nr) in _CAMPAIGN_RANGED
        ]
        free_melee_pool = [
            nr for nr in rest_melee if nr not in st.unit_ids and nr not in recalled_home
        ]
        free_ranged_pool = [
            nr for nr in rest_ranged if nr not in st.unit_ids and nr not in recalled_home
        ]

        garrisoned_melee = sum(1 for nr in free_melee_pool if nr in garrisoned)
        garrisoned_ranged = sum(1 for nr in free_ranged_pool if nr in garrisoned)
        total_melee_count = len(free_melee_pool) + len(committed_melee)
        total_ranged_count = len(free_ranged_pool) + len(committed_ranged)

        # Always preserve a home defense garrison at Keep/Towers and NEVER pull garrisoned units.
        # Cap home reserves for large armies (>=35) so 1v3 pushes commit decisive 50-65+ waves!
        if total_melee_count >= 35 or total_ranged_count >= 35:
            home_melee_keep = min(14, max(4, total_melee_count // 5))
            home_ranged_keep = min(16, max(8, total_ranged_count // 4))
        else:
            home_melee_keep = max(4, total_melee_count // 4)
            home_ranged_keep = max(8, total_ranged_count // 3)
        extra_melee_keep = max(0, home_melee_keep - garrisoned_melee)
        extra_ranged_keep = max(0, home_ranged_keep - garrisoned_ranged)

        avail_melee = [
            nr
            for nr in free_melee_pool
            if nr not in garrisoned and nr in positions and kinds.get(nr) in _CAMPAIGN_MELEE
        ]
        avail_melee.sort(key=lambda nr: (-distance(positions[nr], home), nr))
        spare_melee = (
            avail_melee[: max(0, len(avail_melee) - extra_melee_keep)]
            if len(avail_melee) > extra_melee_keep
            else []
        )

        # Horse Archers (74) prefer mobile offensive roles; static ranged guard home first.
        avail_ranged = [
            nr
            for nr in free_ranged_pool
            if nr not in garrisoned and nr in positions and kinds.get(nr) in _CAMPAIGN_RANGED
        ]
        avail_ranged.sort(
            key=lambda nr: (
                0 if kinds.get(nr) == HORSE_ARCHER else 1,
                -distance(positions[nr], home),
                nr,
            )
        )
        spare_ranged = (
            avail_ranged[: max(0, len(avail_ranged) - extra_ranged_keep)]
            if len(avail_ranged) > extra_ranged_keep
            else []
        )

        teams_map = s.get("teams") or {}
        field_map = s.get("field") or {}

        def _coalition_defense(cand):
            """Effective defending strength for `cand` including same-team allied enemy
            reinforcements (nearby allied keeps <= 110 tiles & active same-team field forces).
            Distant (>110 tiles) passive allied keeps are NOT naively summed, preserving 1v3
            decisive local-superiority pushes against isolated coalition members."""
            own_def = int(defence_map.get(cand, 0))
            cand_team = teams_map.get(cand)
            if not cand_team or int(cand_team) <= 0 or cand not in keeps:
                return own_def
            cand_keep = keeps[cand]
            extra = 0.0
            for ally_e in eligible:
                if ally_e == cand:
                    continue
                if teams_map.get(ally_e) != cand_team:
                    continue
                if ally_e in keeps:
                    d_keep = distance(keeps[ally_e], cand_keep)
                    if d_keep <= 60:
                        extra += 0.50 * int(defence_map.get(ally_e, 0))
                    elif d_keep <= 110:
                        extra += 0.25 * int(defence_map.get(ally_e, 0))
                ally_field = int(field_map.get(ally_e, 0))
                if ally_field >= 4:
                    extra += 0.50 * ally_field
            return own_def + int(round(extra))

        def _force_power(unit_ids):
            if not unit_ids:
                return 0.0
            return self.force_combat_power(
                [kinds.get(nr) for nr in unit_ids if kinds.get(nr) is not None],
                s=s,
                fight=table,
            )

        def _required_strength(cand, his_def_count, *, force_ids=()):
            own_power = _force_power(force_ids) if force_ids else 0.0
            avg_wt = (own_power / float(len(force_ids))) if force_ids and own_power > 0.0 else 1.0
            return self.required_assault_strength(
                s,
                cand,
                defence_count=int(defence_map.get(cand, 0) or 0),
                siege_supported=_siege_in_support_range(cand),
                fallback_unit_weight=avg_wt,
                fight=table,
            )

        joint_target = s.get("joint_target")
        mind_target = s.get("target_slot")
        active = bool(st.unit_ids) and st.target in eligible

        if active:
            target = st.target
            # 2v2 joint target coordination: pivot to ally's joint target if NOT already near another keep
            located = [nr for nr in st.unit_ids if nr in positions]
            cur_center = centre(located, positions) if located else home
            cur_dist_target = distance(cur_center, keeps[target])
            cur_dist_home = distance(cur_center, home)
            if joint_target in eligible and joint_target != target and cur_dist_target > 55:
                target = joint_target
                st.target = target
                st.best_dist = distance(cur_center, keeps[target])
                st.last_progress_tick = tick
                st.known_gatehouses.clear()
                st.lord_finish_lock = None
                st.siege_target_nr = None
                st.siege_waypoint = None
                st.stage_start_tick = None
                st.stage_released = False
                st.stage_wait_cap = None
                st.stage_best_lag = math.inf
                st.stage_last_progress_tick = None
                st.staging_units.clear()
                st.stage_class_best_lag.clear()
                st.stage_class_last_progress_tick.clear()
                cur_dist_target = st.best_dist

            # Batch reinforcements: NEVER trickle 1-by-1 once campaign has left assembly!
            new_spare = spare_melee + spare_ranged
            reinf_batch = max(4, min_start_total // 4)
            if st.mode == "harass" and assault_enabled:
                # Upgrade active harass to full assault once combined force meets combat-power gate
                his_def_chk = _coalition_defense(target)
                comb_ids = [*committed_melee, *spare_melee, *committed_ranged, *spare_ranged]
                comb_power = _force_power(comb_ids)
                req_power = _required_strength(target, his_def_chk, force_ids=comb_ids)
                comb_m = len(committed_melee) + len(spare_melee)
                comb_r = len(committed_ranged) + len(spare_ranged)
                comb_tot = comb_m + comb_r
                if (
                    comb_power >= req_power
                    and comb_tot >= min_start_total
                    and (
                        comb_m >= min_start_melee
                        or comb_r >= max(10, min_start_total)
                        or comb_m >= 2
                    )
                ):
                    st.mode = "assault"
                    st.stage_start_tick = None
                    st.stage_released = False
                    st.stage_wait_cap = None
                    st.stage_best_lag = math.inf
                    st.stage_last_progress_tick = None
                    st.staging_units.clear()
                    st.stage_class_best_lag.clear()
                    st.stage_class_last_progress_tick.clear()
                    st.unit_ids.update(new_spare)
                    committed_melee = [*committed_melee, *spare_melee]
                    committed_ranged = [*committed_ranged, *spare_ranged]
            elif (
                new_spare
                and not defensive_hold_c
                and (
                    (st.phase == "assemble" and cur_dist_home <= 25)
                    or len(new_spare) >= reinf_batch
                )
            ):
                st.unit_ids.update(new_spare)
                committed_melee = [*committed_melee, *spare_melee]
                committed_ranged = [*committed_ranged, *spare_ranged]
        else:
            # Starting a NEW campaign: respect defense/emergency locks and severe home threat
            severe_shortfall, lord_critical, _, _ = self._home_defense_shortfall(s, set())
            if self._defense_lock_active(s, include_held=True) or severe_shortfall or lord_critical:
                self.campaign_out = set()
                self._campaign_target = None
                return []

            # Build deterministic candidate target order: joint_target -> Mind target_slot -> FFA ranking -> weakest/nearest
            ordered_targets = []
            if joint_target in eligible:
                ordered_targets.append(joint_target)
            if mind_target in eligible and mind_target not in ordered_targets:
                ordered_targets.append(mind_target)
            for ranked in self.ffa_ranking:
                if ranked.slot in eligible and ranked.slot not in ordered_targets:
                    ordered_targets.append(ranked.slot)
            if self.ffa_target in eligible and self.ffa_target not in ordered_targets:
                ordered_targets.append(self.ffa_target)
            for e in sorted(
                eligible,
                key=lambda e: (_coalition_defense(e), distance(home, keeps[e]), e),
            ):
                if e not in ordered_targets:
                    ordered_targets.append(e)

            push_ids = [*spare_melee, *spare_ranged]
            push_total = len(push_ids)
            push_power = _force_power(push_ids)
            assault_target = None
            if assault_enabled and push_total >= min_start_total:
                for cand in ordered_targets:
                    # Balance-aware combat-power launch gate (HP/dmg/cost + fortifications + risk_quantile)
                    cand_def = _coalition_defense(cand)
                    req_power = _required_strength(cand, cand_def, force_ids=push_ids)
                    power_ready = push_power >= req_power
                    melee_ready = len(spare_melee) >= min_start_melee and power_ready
                    ranged_heavy_ready = (
                        len(spare_ranged) >= max(10, min_start_total) and power_ready
                    )
                    mixed_ready = len(spare_melee) >= 2 and power_ready
                    if melee_ready or ranged_heavy_ready or mixed_ready:
                        assault_target = cand
                        break

            if assault_target is not None:
                target = assault_target
                st.target = target
                st.unit_ids = set(spare_melee) | set(spare_ranged)
                st.launch_tick = tick
                st.last_progress_tick = tick
                st.mode = "assault"
                st.stage_start_tick = None
                st.stage_released = False
                st.stage_wait_cap = None
                st.stage_best_lag = math.inf
                st.stage_last_progress_tick = None
                st.staging_units.clear()
                st.stage_class_best_lag.clear()
                st.stage_class_last_progress_tick.clear()
                committed_melee = list(spare_melee)
                committed_ranged = list(spare_ranged)
                located = [nr for nr in st.unit_ids if nr in positions]
                st.best_dist = (
                    distance(centre(located, positions), keeps[target]) if located else math.inf
                )
                self._campaign_last_count = len(st.unit_ids)
                active = True
            elif harass_enabled:
                target = ordered_targets[0]
                # Mode 2: Mobile Horse-Archer economy & siege harassment (>=6 HA with home cover,
                # or decoupled Mind `allow_raid=True` keeping a defensive wing at home).
                harchers = [nr for nr in avail_ranged if kinds.get(nr) == HORSE_ARCHER]
                other_ranged = (len(avail_ranged) - len(harchers)) + garrisoned_ranged
                spare_ha = harchers[: max(0, len(avail_ranged) - max(6, extra_ranged_keep))]
                if len(spare_ha) < 6 and other_ranged >= 6 and len(harchers) >= 6:
                    spare_ha = harchers
                elif (
                    len(spare_ha) < 6
                    and allow_raid_c
                    and not is_emergency_c
                    and len(harchers) >= 6
                    and not any((s.get("approaching") or {}).values())
                ):
                    keep_home = 4 if len(harchers) >= 10 else 0
                    spare_ha = harchers[: max(6, len(harchers) - keep_home)]
                if len(spare_ha) >= 6:
                    st.target = target
                    st.unit_ids = set(spare_ha)
                    st.launch_tick = tick
                    st.last_progress_tick = tick
                    st.mode = "harass"
                    committed_melee = []
                    committed_ranged = list(spare_ha)
                    located = [nr for nr in st.unit_ids if nr in positions]
                    st.best_dist = (
                        distance(centre(located, positions), keeps[target]) if located else math.inf
                    )
                    self._campaign_last_count = len(st.unit_ids)
                    active = True

        if not active:
            self.campaign_out = set()
            self._campaign_target = None
            # Stationary Trebuchets (40) still fire at any enemy fortification/structure already
            # inside their live firing range without waiting for an infantry assault (NEVER move!).
            stationary_idle = [
                nr for nr in mobile_siege if _siege_kind(nr) in _STATIONARY_SIEGE_ARTILLERY
            ]
            if stationary_idle and not self._defense_lock_active(s, include_held=True):
                treb_orders = []
                by_pair: dict[tuple[int, int], list[int]] = {}
                for nr in stationary_idle:
                    pos = positions.get(nr)
                    if pos is None:
                        continue
                    best_choice = None
                    for e_slot in eligible:
                        _, _, e_forts = _target_fortifications(s, e_slot)
                        for f in e_forts:
                            d_f = math.hypot(pos[0] - f["x"], pos[1] - f["y"])
                            if d_f <= treb_fire_range:
                                cand_k = (
                                    0,
                                    d_f
                                    - (
                                        6.0
                                        if f["type"] in _FORT_GATEHOUSES
                                        else (4.0 if f["type"] in (77, 78) else 0.0)
                                    ),
                                    f["nr"],
                                )
                                if best_choice is None or cand_k < best_choice[0]:
                                    best_choice = (cand_k, f["nr"], e_slot)
                        for b_nr, house in (s.get("houses") or {}).items():
                            if (
                                getattr(house, "owner", None) == e_slot
                                and getattr(house, "kind", None) != raid.CAMP
                            ):
                                h_pt = tuple(house.corner)
                                d_h = math.hypot(pos[0] - h_pt[0], pos[1] - h_pt[1])
                                if d_h <= treb_fire_range:
                                    cand_k = (1, d_h, b_nr)
                                    if best_choice is None or cand_k < best_choice[0]:
                                        best_choice = (cand_k, b_nr, e_slot)
                    if best_choice is not None:
                        _, b_nr, b_owner = best_choice
                        by_pair.setdefault((b_nr, b_owner), []).append(nr)
                for (b_nr, b_owner), engs in sorted(by_pair.items()):
                    treb_orders.append(
                        (engs, self._order(s, "strike", "raze", b_nr, "campaign_assault", b_owner))
                    )
                return treb_orders
            return []

        enemy_keep = keeps[target]
        his_def = int(defence_map.get(target, 0))
        enemy_lord = (s.get("enemy_lords") or {}).get(target)
        lords_hp = s.get("lords_health") or {}
        full_lord = float(table["health"][LORD])
        lord_hp = lords_hp.get(target)
        lord_hp_ratio = float(lord_hp) / max(1.0, full_lord) if lord_hp is not None else 1.0
        enemy_lord_alive = enemy_lord is not None and (lord_hp is None or float(lord_hp) > 0.0)
        lord_pos = hostile.get(enemy_lord) or (s.get("lord_tiles") or {}).get(target) or enemy_keep
        self.campaign_out = set(st.unit_ids)
        self._campaign_target = target

        active_melee = [nr for nr in committed_melee if nr in positions]
        active_ranged = [nr for nr in committed_ranged if nr in positions]
        all_located = active_melee + active_ranged
        force_center = centre(all_located, positions) if all_located else home
        dist_home = distance(force_center, home)
        dist_target = distance(force_center, enemy_keep)

        gatehouses, towers, all_forts = _target_fortifications(s, target)
        gate_ids = {g["nr"] for g in gatehouses}
        if st.known_gatehouses - gate_ids:
            # A blocking gatehouse just fell -> count as progress & clear stale out_of_reach!
            st.last_progress_tick = tick
            if enemy_lord is not None:
                self.out_of_reach.pop(enemy_lord, None)
        st.known_gatehouses = gate_ids
        lord_unreachable = (not enemy_lord_alive) or (enemy_lord in self.out_of_reach)
        if lord_unreachable or st.lord_finish_lock != enemy_lord:
            st.lord_finish_lock = None

        min_melee_dist = (
            min(distance(positions[nr], enemy_keep) for nr in active_melee)
            if active_melee
            else math.inf
        )
        min_melee_lord_dist = (
            min(distance(positions[nr], lord_pos) for nr in active_melee)
            if active_melee
            else math.inf
        )
        fights = s.get("fights") or {}
        lord_under_melee = enemy_lord_alive and any(
            fights.get(nr) == enemy_lord for nr in active_melee
        )
        lord_wounded = (
            enemy_lord_alive
            and lord_hp is not None
            and (lord_hp_ratio < 0.90 or float(lord_hp) < 140_000.0)
        )
        melee_stalled = min_melee_dist <= 45 and (tick - st.last_progress_tick) > 250
        melee_on_lord = not lord_unreachable and (
            lord_under_melee or min_melee_lord_dist <= 14 or st.lord_finish_lock == enemy_lord
        )
        # Opus P1 #4: Detect plain closed walls (`enemy_walls` / impassable wall ring around
        # enemy keep) EVEN WHEN NO GATEHOUSE OR TOWER IS PRESENT, so heavy melee never stalls
        # 2,500 ticks issuing useless "move to keep" orders against a wall-only enclosure!
        wall_count, wall_entries = _target_walls(s, target)
        road_obj_b = s.get("road")
        road_blocks_keep = False
        road_wall_ring = False
        if (
            road_obj_b is not None
            and active_melee
            and not melee_on_lord
            and (min_melee_dist <= 45 or lord_unreachable)
        ):
            m_probe = min(active_melee, key=lambda nr: (distance(positions[nr], enemy_keep), nr))
            m_pt = positions[m_probe]
            way_fn = getattr(road_obj_b, "way", None)
            if callable(way_fn):
                try:
                    path_to_lord = way_fn(kinds.get(m_probe, ARAB_SWORDSMAN), m_pt, lord_pos)
                    if path_to_lord is None:
                        road_blocks_keep = True
                except Exception:
                    road_blocks_keep = False
            if road_blocks_keep and (wall_count == 0 or not wall_entries):
                logic_arr = getattr(road_obj_b, "logic", None)
                if logic_arr is not None:
                    wall_bit = getattr(fortress.facts, "WALL_LOGIC_BIT", 0x100)
                    kx, ky = int(enemy_keep[0]), int(enemy_keep[1])
                    wide = 404
                    found_road_walls = []
                    for wy in range(max(0, ky - 30), min(399, ky + 31)):
                        base_c = (wy + 2) * wide + 2
                        for wx in range(max(0, kx - 30), min(399, kx + 31)):
                            if logic_arr[base_c + wx] & wall_bit:
                                found_road_walls.append(
                                    {"nr": None, "type": 73, "x": wx, "y": wy, "hp": 1}
                                )
                    if len(found_road_walls) >= 6:
                        road_wall_ring = True
                        if not wall_entries:
                            wall_entries = found_road_walls
                            wall_count = max(wall_count, len(wall_entries))
        has_wall_enclosure = wall_count > 0 or bool(wall_entries) or road_wall_ring
        has_enclosure = bool(all_forts) or has_wall_enclosure
        needs_breach = (
            has_enclosure
            and not melee_on_lord
            and (
                lord_unreachable
                or (
                    min_melee_dist <= 45
                    and (
                        bool(gatehouses)
                        or melee_stalled
                        or (has_wall_enclosure and road_blocks_keep)
                    )
                )
            )
        )
        st.needs_siege_breach = bool(needs_breach)
        st.breach_reason = (
            ("closed_wall_ring" if not all_forts else "fortified_keep") if needs_breach else None
        )
        if st.needs_siege_breach and st.siege_breach_start_tick is None:
            st.siege_breach_start_tick = tick
        elif not st.needs_siege_breach:
            st.siege_breach_start_tick = None

        near_defenders = [
            nr
            for nr, pt in hostile.items()
            if nr != enemy_lord
            and nr not in self.out_of_reach
            and (distance(pt, enemy_keep) <= 28 or distance(pt, lord_pos) <= 22)
        ]

        # Update CampaignState phase & rally_point
        blocking_near = [nr for nr in near_defenders if distance(hostile[nr], force_center) <= 14]
        if needs_breach and (min_melee_dist <= 45 or dist_target <= 45 or lord_unreachable):
            st.phase = "breach"
            st.rally_point = enemy_keep
        elif (
            dist_target <= 20
            and not lord_unreachable
            and (lord_hp_ratio < 0.75 or his_def <= 6 or not near_defenders)
        ):
            st.phase = "finish"
            st.rally_point = lord_pos
        elif dist_target <= 35 and not lord_unreachable and (his_def <= 12 or not blocking_near):
            st.phase = "storm"
            st.rally_point = enemy_keep
        elif dist_target <= 35:
            st.phase = "breach"
            st.rally_point = enemy_keep
        elif dist_target <= 55:
            st.phase = "stage"
            st.rally_point = _standoff(home, enemy_keep, 32)
        elif dist_home <= 25:
            st.phase = "assemble"
            st.rally_point = _standoff(home, enemy_keep, 32)
        else:
            st.phase = "march"
            st.rally_point = _standoff(home, enemy_keep, 32)

        # Persistent Melee Lord-Finish Lock: once the campaign is finishing a live, reachable
        # enemy Lord (phase=="finish", wounded Lord in assault range, Lord actively struck by
        # melee, or melee within <=14 tiles), lock ALL committed melee onto enemy_lord so nearby
        # crossbowmen/archers/screen defenders can NEVER peel them off!
        if (
            st.mode == "assault"
            and active_melee
            and not lord_unreachable
            and not needs_breach
            and (
                st.lord_finish_lock == enemy_lord
                or st.phase == "finish"
                or lord_under_melee
                or min_melee_lord_dist <= 14
                or (lord_wounded and min_melee_lord_dist <= 35)
            )
        ):
            st.lord_finish_lock = enemy_lord
            st.phase = "finish"
            st.rally_point = lord_pos
        lord_finish_lock = (
            st.lord_finish_lock is not None
            and st.lord_finish_lock == enemy_lord
            and not lord_unreachable
        )

        if st.mode == "harass":
            if not harass_enabled:
                self._abort_campaign("harass_disabled")
                self.campaign_out = set()
                self._campaign_target = None
                return []
            if not active_ranged:
                return []
            # Balance-agnostic melee-threat kiting/retreat (Opus #2): harass-mode Horse Archer
            # squads (6-12+) MUST kite away from approaching melee threats on both Vanilla 1.41
            # and Ascension 1.2.0 instead of standing still until swordsmen hit 0 tiles.
            rules_obj = s.get("rules")
            u_rng = (
                getattr(rules_obj, "unit_range", None)
                or getattr(rules_obj, "unit_nominal_range", None)
                if rules_obj is not None
                else None
            )
            reach_tbl = table.get("reach") or {}
            pace_tbl = table.get("pace") or {}
            raw_ha_range = float(
                (u_rng.get(HORSE_ARCHER) if isinstance(u_rng, collections.abc.Mapping) else None)
                or reach_tbl.get(HORSE_ARCHER)
                or 54.0
            )
            ha_reach = max(12.0, raw_ha_range - 6.0)
            ha_pace = max(1.0, float(pace_tbl.get(HORSE_ARCHER, 10.7) or 10.7))
            melee_threats = []
            for h_nr, h_pos in hostile.items():
                h_kind = hostile_kinds.get(h_nr)
                if h_kind not in _HARASS_MELEE_THREATS:
                    continue
                enemy_pace = max(1.0, float(pace_tbl.get(h_kind, 24.0) or 24.0))
                danger = 8.0 + 14.0 * (ha_pace / enemy_pace)
                if h_kind == fortress.facts.FIRE_THROWER:
                    ft_reach = float(
                        (u_rng.get(h_kind) if isinstance(u_rng, collections.abc.Mapping) else None)
                        or reach_tbl.get(h_kind)
                        or 11.0
                    )
                    danger = max(danger, ft_reach + 5.0)
                elif h_kind == LORD:
                    danger = max(danger, 14.0)
                danger_radius = min(ha_reach * 0.75, max(8.0, danger))
                melee_threats.append(((int(h_pos[0]), int(h_pos[1])), danger_radius))

            harass_orders = []
            safe_harassers = []
            if melee_threats:
                raw_blocked = s.get("blocked") or ()
                blocked_set = frozenset((int(t[0]), int(t[1])) for t in raw_blocked)
                min_keep_dist = max(18.0, min(22.0, ha_reach * 0.6))
                retreat_groups: dict[tuple[int, int], list[int]] = {}
                for nr in active_ranged:
                    rpos = (int(positions[nr][0]), int(positions[nr][1]))
                    kite_hysteresis = 6.0 if nr in self._harass_kiting_units else 0.0
                    in_danger = any(
                        math.hypot(rpos[0] - mpos[0], rpos[1] - mpos[1]) <= (mrad + kite_hysteresis)
                        for mpos, mrad in melee_threats
                    )
                    if not in_danger:
                        self._harass_kiting_units.discard(nr)
                        safe_harassers.append(nr)
                        continue
                    self._harass_kiting_units.add(nr)
                    rx, ry = 0.0, 0.0
                    for mpos, mrad in melee_threats:
                        d_m = math.hypot(rpos[0] - mpos[0], rpos[1] - mpos[1])
                        if d_m <= mrad + 8.0:
                            w_m = 3.0 / max(1.0, d_m * d_m)
                            dx_m = rpos[0] - mpos[0]
                            dy_m = rpos[1] - mpos[1]
                            nm = max(1e-6, math.hypot(dx_m, dy_m))
                            rx += (dx_m / nm) * w_m
                            ry += (dy_m / nm) * w_m
                    hx, hy = home[0] - rpos[0], home[1] - rpos[1]
                    hnorm = math.hypot(hx, hy)
                    if hnorm > 1e-6:
                        rx += (hx / hnorm) * 0.25
                        ry += (hy / hnorm) * 0.25
                    norm = math.hypot(rx, ry)
                    if norm < 1e-6:
                        rx = float(rpos[0] - enemy_keep[0])
                        ry = float(rpos[1] - enemy_keep[1])
                        norm = max(1e-6, math.hypot(rx, ry))
                    ux, uy = rx / norm, ry / norm
                    cands = []
                    for ang_deg in (0, 30, -30, 60, -60, 90, -90, 135, -135):
                        rad = math.radians(ang_deg)
                        vx = ux * math.cos(rad) - uy * math.sin(rad)
                        vy = ux * math.sin(rad) + uy * math.cos(rad)
                        for step_t in (10, 6, 3):
                            cand = (round(rpos[0] + vx * step_t), round(rpos[1] + vy * step_t))
                            if (
                                cand != rpos
                                and 6 <= cand[0] <= 393
                                and 6 <= cand[1] <= 393
                                and cand not in blocked_set
                            ):
                                cands.append(cand)
                    chosen_retreat = None
                    for cand in cands:
                        if (
                            math.hypot(cand[0] - enemy_keep[0], cand[1] - enemy_keep[1])
                            >= min_keep_dist
                        ):
                            chosen_retreat = cand
                            break
                    if chosen_retreat is None:
                        chosen_retreat = cands[0] if cands else home
                    chosen_retreat = _snap_walkable(
                        chosen_retreat,
                        home,
                        rpos,
                        14,
                        origin=rpos,
                        kind=kinds.get(nr),
                    )
                    retreat_groups.setdefault(chosen_retreat, []).append(nr)
                for dest, u_ids in sorted(retreat_groups.items()):
                    harass_orders.append(
                        (
                            sorted(u_ids),
                            self._order(
                                s,
                                "strike",
                                "move",
                                dest,
                                "campaign_harass",
                                target,
                                role="riders_kite",
                            ),
                        )
                    )
            else:
                for nr in active_ranged:
                    self._harass_kiting_units.discard(nr)
                safe_harassers = list(active_ranged)

            if not safe_harassers:
                return harass_orders

            exposed = [
                nr
                for nr, pt in hostile.items()
                if nr != enemy_lord
                and hostile_kinds.get(nr) != LORD
                and nr not in self.out_of_reach
                and 16 <= distance(pt, enemy_keep) <= 55
            ]
            if exposed:
                h_target = min(
                    exposed,
                    key=lambda nr: (
                        0 if hostile_kinds.get(nr) in siege_and_ranged else 1,
                        distance(hostile[nr], home),
                        nr,
                    ),
                )
                harass_orders.extend(
                    self._split_ranged_attack(
                        s,
                        safe_harassers,
                        h_target,
                        hostile.get(h_target),
                        "strike",
                        "campaign_harass",
                        target,
                        table,
                        snap_fn=_snap_walkable,
                    )
                )
                return harass_orders
            patrol = _standoff(home, enemy_keep, max(22, int(round(ha_reach))))
            # Never patrol straight through a nearby chasing melee pack: if `patrol` moves
            # directly toward a melee threat within `mrad + 10` tiles, hold/flank safely instead.
            if melee_threats:
                safe_patrol = []
                for nr in safe_harassers:
                    rpos = (int(positions[nr][0]), int(positions[nr][1]))
                    patrol_blocked_by_melee = any(
                        math.hypot(rpos[0] - mpos[0], rpos[1] - mpos[1]) <= (mrad + 10.0)
                        and math.hypot(patrol[0] - mpos[0], patrol[1] - mpos[1])
                        < math.hypot(patrol[0] - rpos[0], patrol[1] - rpos[1])
                        for mpos, mrad in melee_threats
                    )
                    if not patrol_blocked_by_melee:
                        safe_patrol.append(nr)
                    else:
                        self._harass_kiting_units.add(nr)
                if not safe_patrol:
                    return harass_orders
                safe_harassers = safe_patrol
            harass_orders.append(
                (
                    safe_harassers,
                    self._order(s, "strike", "move", patrol, "campaign_harass", target),
                )
            )
            return harass_orders

        orders = []

        # --- Siege Engine Orders: Mobile Catapult (39), Stationary Trebuchet (40), Ram (59) ---
        # OpenSHC ground truth:
        # 1. Siege projectiles deal only 50 damage to UT_LORD (150,000 HP), so siege engines
        #    ALWAYS target enemy Towers/Gatehouses/Buildings and NEVER the Lord!
        # 2. UpdateCatapult.cpp:476 (75 Vanilla / 57 Ascension) & UpdateTrebuchet.cpp:365
        #    (85 Vanilla / 68 Ascension) silently reject UIT_ATTACK_BUILDING (`raze`) beyond
        #    their own live firing range.
        # 3. UpdateTrebuchet.cpp:582-605: UT_S_TREBUCHET is STATIONARY (`moves=False`)! NEVER
        #    issue `move` orders to a Trebuchet — fire at an in-range structure/wall or hold cleanly!
        # 4. Mobile Catapults roll toward firing range with an escort slice; Rams keep direct `raze`.
        escort_assigned: set[int] = set()
        if mobile_siege:
            stationary_artillery = [
                nr for nr in mobile_siege if _siege_kind(nr) in _STATIONARY_SIEGE_ARTILLERY
            ]
            artillery = [nr for nr in mobile_siege if _siege_kind(nr) in _MOBILE_SIEGE_ARTILLERY]
            rams = [nr for nr in mobile_siege if _siege_kind(nr) in _MOBILE_SIEGE_RAM]
            target_houses = [
                (b_nr, house)
                for b_nr, house in (s.get("houses") or {}).items()
                if getattr(house, "owner", None) == target
                and getattr(house, "kind", None) != raid.CAMP
            ]
            in_range_by_target: dict[tuple[int, int], list[int]] = {}
            in_range_wall_tiles: dict[tuple[tuple[int, int], int], list[int]] = {}
            wall_breach_active = bool(wall_entries) and (needs_breach or not all_forts)
            siege_breaching_now = False

            def _fort_priority(f, origin_pt):
                return (
                    distance((f["x"], f["y"]), origin_pt)
                    - (6 if f["type"] in _FORT_GATEHOUSES else (4 if f["type"] in (77, 78) else 0)),
                    f["nr"],
                )

            if stationary_artillery:
                # Stationary Trebuchets (`moves=False`): use live `treb_fire_range` (85 Vanilla /
                # 68 Ascension). Fire at best in-range fortification OR blocking wall tile of
                # `target` FIRST (Opus B4: NEVER waste shots on houses or sit idle while a closed
                # wall ring blocks the assault!), falling back to houses/other enemies cleanly!
                for nr in stationary_artillery:
                    pos = positions.get(nr)
                    if pos is None:
                        continue
                    in_rng_forts = [
                        f
                        for f in all_forts
                        if math.hypot(pos[0] - f["x"], pos[1] - f["y"]) <= treb_fire_range
                    ]
                    if in_rng_forts:
                        best_f = min(in_rng_forts, key=lambda f: _fort_priority(f, pos))
                        in_range_by_target.setdefault((best_f["nr"], target), []).append(nr)
                        siege_breaching_now = True
                        continue
                    if wall_breach_active:
                        w_nr, w_pt = _select_breach_wall_tile(
                            wall_entries, pos, enemy_keep, max_range=treb_fire_range
                        )
                        if w_pt is not None:
                            if w_nr is not None:
                                in_range_by_target.setdefault((w_nr, target), []).append(nr)
                            else:
                                in_range_wall_tiles.setdefault((w_pt, target), []).append(nr)
                            siege_breaching_now = True
                            continue
                    in_rng_houses = [
                        (b_nr, bh)
                        for b_nr, bh in target_houses
                        if math.hypot(pos[0] - bh.corner[0], pos[1] - bh.corner[1])
                        <= treb_fire_range
                    ]
                    if in_rng_houses:
                        b_nr, _ = min(
                            in_rng_houses,
                            key=lambda item: (distance(item[1].corner, pos), item[0]),
                        )
                        in_range_by_target.setdefault((b_nr, target), []).append(nr)
                        continue
                    # Fallback: any other enemy's visible fortification or structure within range
                    alt_choice = None
                    for other_e in eligible:
                        if other_e == target:
                            continue
                        _, _, o_forts = _target_fortifications(s, other_e)
                        for f in o_forts:
                            d_f = math.hypot(pos[0] - f["x"], pos[1] - f["y"])
                            if d_f <= treb_fire_range:
                                cand_k = (0, d_f, f["nr"])
                                if alt_choice is None or cand_k < alt_choice[0]:
                                    alt_choice = (cand_k, f["nr"], other_e)
                        for b_nr, bh in (s.get("houses") or {}).items():
                            if (
                                getattr(bh, "owner", None) == other_e
                                and getattr(bh, "kind", None) != raid.CAMP
                            ):
                                d_h = math.hypot(pos[0] - bh.corner[0], pos[1] - bh.corner[1])
                                if d_h <= treb_fire_range:
                                    cand_k = (1, d_h, b_nr)
                                    if alt_choice is None or cand_k < alt_choice[0]:
                                        alt_choice = (cand_k, b_nr, other_e)
                    if alt_choice is not None:
                        _, b_nr, b_owner = alt_choice
                        in_range_by_target.setdefault((b_nr, b_owner), []).append(nr)
                    # Else: out of range of all enemy structures -> hold cleanly (ZERO move order!)

            if artillery:
                unit_uids = self._current_unit_uids(s)
                wp_cap = max(15.0, float(fire_range - 2))
                road_obj = s.get("road")
                road_way_fn = getattr(road_obj, "way", None) if road_obj is not None else None

                def _pick_art_target(origin_pt, escalated_set):
                    avail_forts = [f for f in all_forts if f["nr"] not in escalated_set]
                    if avail_forts:
                        ft = min(avail_forts, key=lambda f: _fort_priority(f, origin_pt))
                        return ft["nr"], (ft["x"], ft["y"]), False
                    if wall_breach_active:
                        esc_tiles = {
                            item[1]
                            for item in escalated_set
                            if isinstance(item, tuple) and len(item) == 2 and item[0] == "wall"
                        }
                        w_nr, w_pt = _select_breach_wall_tile(
                            wall_entries,
                            origin_pt,
                            enemy_keep,
                            escalated_tiles=esc_tiles,
                        )
                        if w_pt is not None:
                            if w_nr is not None and w_nr not in escalated_set:
                                return w_nr, w_pt, True
                            if ("wall", w_pt) not in escalated_set:
                                return ("wall", w_pt), w_pt, True
                    avail_houses = [
                        (b_nr, bh) for b_nr, bh in target_houses if b_nr not in escalated_set
                    ]
                    if avail_houses:
                        b_nr, b_house = min(
                            avail_houses,
                            key=lambda item: (distance(item[1].corner, enemy_keep), item[0]),
                        )
                        return b_nr, tuple(b_house.corner), False
                    return None, None, False

                def _pick_rotated_wp(
                    origin_pt, target_pt, failed_wps, cached_wp=None, *, eng_kind=39
                ):
                    bx, by = target_pt
                    if (
                        cached_wp is not None
                        and 15.0 <= math.hypot(cached_wp[0] - bx, cached_wp[1] - by) <= wp_cap
                        and all(
                            math.hypot(cached_wp[0] - fw[0], cached_wp[1] - fw[1]) > 4.0
                            for fw in failed_wps
                        )
                        and math.hypot(cached_wp[0] - origin_pt[0], cached_wp[1] - origin_pt[1])
                        > 2.0
                    ):
                        cached_ok = True
                        if callable(road_way_fn):
                            try:
                                cached_ok = (
                                    road_way_fn(
                                        eng_kind,
                                        (round(origin_pt[0]), round(origin_pt[1])),
                                        (round(cached_wp[0]), round(cached_wp[1])),
                                    )
                                    is not None
                                )
                            except Exception:
                                cached_ok = True
                        if cached_ok:
                            return cached_wp
                    base_angle = math.atan2(origin_pt[1] - by, origin_pt[0] - bx)
                    for deg in _SIEGE_ROTATION_DEGREES:
                        if deg == 0 and not failed_wps:
                            raw_cand = _standoff(origin_pt, target_pt, siege_standoff)
                        else:
                            ang = base_angle + math.radians(deg)
                            raw_cand = (
                                max(6, min(393, round(bx + siege_standoff * math.cos(ang)))),
                                max(6, min(393, round(by + siege_standoff * math.sin(ang)))),
                            )
                        cand = _snap_walkable(
                            raw_cand,
                            origin_pt,
                            target_pt,
                            wp_cap,
                            origin=origin_pt,
                            kind=eng_kind,
                        )
                        if cand is None:
                            continue
                        dist_t = math.hypot(cand[0] - bx, cand[1] - by)
                        if not (15.0 <= dist_t <= wp_cap):
                            continue
                        if any(
                            math.hypot(cand[0] - fw[0], cand[1] - fw[1]) <= 4.0 for fw in failed_wps
                        ):
                            continue
                        if math.hypot(cand[0] - origin_pt[0], cand[1] - origin_pt[1]) <= 2.0:
                            continue
                        return cand
                    return None

                oor_by_wp: dict[tuple[int, int], list[int]] = {}
                out_of_range: list[int] = []
                standoff_fallback: list[int] = []

                for nr in artillery:
                    kind = _siege_kind(nr)
                    pos = positions.get(nr)
                    eng_uid = unit_uids.get(nr)
                    wd = self._siege_watchdog.get(nr)
                    if (
                        wd is None
                        or wd["kind"] != kind
                        or (wd["uid"] is not None and eng_uid is not None and wd["uid"] != eng_uid)
                    ):
                        wd = {
                            "kind": kind,
                            "uid": eng_uid,
                            "target_nr": None,
                            "waypoint": None,
                            "origin": pos if pos is not None else home,
                            "first_tick": tick,
                            "attempts": 0,
                            "failed_wps": [],
                            "escalated_targets": set(),
                            "escalated_pos": None,
                        }
                        self._siege_watchdog[nr] = wd

                    # Clear stale escalations & failed waypoints once the engine has moved >= 8 tiles
                    # away from the position where escalation occurred!
                    esc_pos = wd.get("escalated_pos")
                    if (
                        pos is not None
                        and esc_pos is not None
                        and (wd["escalated_targets"] or wd["failed_wps"])
                        and math.hypot(pos[0] - esc_pos[0], pos[1] - esc_pos[1]) >= 8.0
                    ):
                        wd["escalated_targets"].clear()
                        wd["failed_wps"] = []
                        wd["escalated_pos"] = None

                    # BEFORE filtering escalated_targets, check if the engine is ALREADY within
                    # `fire_range` of ANY standing enemy fortification or blocking wall tile!
                    if pos is not None and all_forts:
                        in_range_forts = [
                            f
                            for f in all_forts
                            if math.hypot(pos[0] - f["x"], pos[1] - f["y"]) <= fire_range
                        ]
                        if in_range_forts:
                            best_fort = min(in_range_forts, key=lambda f: _fort_priority(f, pos))
                            t_nr = best_fort["nr"]
                            wd["escalated_targets"].discard(t_nr)
                            if not wd["escalated_targets"]:
                                wd["escalated_pos"] = None
                            wd["target_nr"] = t_nr
                            wd["waypoint"] = None
                            wd["origin"] = pos
                            wd["first_tick"] = tick
                            wd["attempts"] = 0
                            in_range_by_target.setdefault((t_nr, target), []).append(nr)
                            siege_breaching_now = True
                            continue
                    if pos is not None and wall_breach_active:
                        w_nr_in, w_pt_in = _select_breach_wall_tile(
                            wall_entries, pos, enemy_keep, max_range=fire_range
                        )
                        if w_pt_in is not None:
                            t_key = w_nr_in if w_nr_in is not None else ("wall", w_pt_in)
                            wd["escalated_targets"].discard(t_key)
                            if not wd["escalated_targets"]:
                                wd["escalated_pos"] = None
                            wd["target_nr"] = t_key
                            wd["waypoint"] = None
                            wd["origin"] = pos
                            wd["first_tick"] = tick
                            wd["attempts"] = 0
                            if w_nr_in is not None:
                                in_range_by_target.setdefault((w_nr_in, target), []).append(nr)
                            else:
                                in_range_wall_tiles.setdefault((w_pt_in, target), []).append(nr)
                            siege_breaching_now = True
                            continue

                    origin_pt = pos if pos is not None else home
                    t_nr, t_pos, is_wall_t = _pick_art_target(origin_pt, wd["escalated_targets"])
                    if t_nr is None or t_pos is None:
                        wd["target_nr"] = None
                        wd["waypoint"] = None
                        wd["attempts"] = 0
                        standoff_fallback.append(nr)
                        continue

                    bx, by = t_pos
                    if pos is not None and math.hypot(pos[0] - bx, pos[1] - by) <= fire_range:
                        wd["target_nr"] = t_nr
                        wd["waypoint"] = None
                        wd["origin"] = pos
                        wd["first_tick"] = tick
                        wd["attempts"] = 0
                        if isinstance(t_nr, tuple) and t_nr[0] == "wall":
                            in_range_wall_tiles.setdefault((t_nr[1], target), []).append(nr)
                        else:
                            in_range_by_target.setdefault((t_nr, target), []).append(nr)
                        if is_wall_t or all_forts:
                            siege_breaching_now = True
                        continue

                    # Out-of-range mobile artillery: evaluate per-engine progress watchdog!
                    if wd["target_nr"] != t_nr:
                        wd["target_nr"] = t_nr
                        wd["waypoint"] = None
                        wd["origin"] = origin_pt
                        wd["first_tick"] = tick
                        wd["attempts"] = 0
                        wd["failed_wps"] = []

                    if wd["waypoint"] is not None and pos is not None:
                        if distance(pos, wd["origin"]) <= 2:
                            wd["attempts"] += 1
                            if (
                                wd["attempts"] >= _SIEGE_STALL_LOOKS
                                or (tick - wd["first_tick"]) >= _SIEGE_STALL_TICKS
                            ):
                                bad_wp = wd["waypoint"]
                                self._siege_stuck_now.add(nr)
                                if bad_wp not in wd["failed_wps"]:
                                    wd["failed_wps"].append(bad_wp)
                                self.led.pop(nr, None)
                                self.given.pop(nr, None)
                                self.stood.pop(nr, None)
                                self.told.pop(nr, None)
                                if st.siege_waypoint == bad_wp:
                                    st.siege_waypoint = None
                                wd["waypoint"] = None
                                wd["attempts"] = 0
                                wd["first_tick"] = tick
                                wd["origin"] = pos
                                if len(wd["failed_wps"]) >= _SIEGE_MAX_FAILED_WPS:
                                    wd["escalated_targets"].add(t_nr)
                                    wd["escalated_pos"] = pos
                                    wd["failed_wps"] = []
                                    esc = {
                                        "unit": nr,
                                        "kind": kind,
                                        "target_nr": t_nr,
                                        "pos": pos,
                                        "tick": tick,
                                        "reason": "standoff_waypoints_exhausted",
                                    }
                                    st.last_siege_escalation = esc
                                    self.last_siege_escalation = esc
                                    t_nr, t_pos, is_wall_t = _pick_art_target(
                                        pos, wd["escalated_targets"]
                                    )
                                    if t_nr is None or t_pos is None:
                                        wd["target_nr"] = None
                                        standoff_fallback.append(nr)
                                        continue
                                    wd["target_nr"] = t_nr
                                    bx, by = t_pos
                        else:
                            wd["origin"] = pos
                            wd["first_tick"] = tick
                            wd["attempts"] = 0

                    while wd["waypoint"] is None:
                        cached_wp = (
                            st.siege_waypoint
                            if (
                                st.siege_target_nr == t_nr
                                and st.siege_waypoint is not None
                                and not wd["failed_wps"]
                            )
                            else None
                        )
                        chosen_wp = _pick_rotated_wp(
                            origin_pt, t_pos, wd["failed_wps"], cached_wp=cached_wp, eng_kind=kind
                        )
                        if chosen_wp is not None:
                            wd["waypoint"] = chosen_wp
                            wd["origin"] = origin_pt
                            wd["first_tick"] = tick
                            wd["attempts"] = 0
                            st.siege_target_nr = t_nr
                            st.siege_waypoint = chosen_wp
                            break
                        wd["escalated_targets"].add(t_nr)
                        wd["escalated_pos"] = origin_pt
                        wd["failed_wps"] = []
                        esc = {
                            "unit": nr,
                            "kind": kind,
                            "target_nr": t_nr,
                            "pos": origin_pt,
                            "tick": tick,
                            "reason": "no_alternate_standoff_waypoint",
                        }
                        st.last_siege_escalation = esc
                        self.last_siege_escalation = esc
                        t_nr, t_pos, is_wall_t = _pick_art_target(
                            origin_pt, wd["escalated_targets"]
                        )
                        if t_nr is None or t_pos is None:
                            wd["target_nr"] = None
                            standoff_fallback.append(nr)
                            break
                        wd["target_nr"] = t_nr

                    if wd["waypoint"] is not None:
                        out_of_range.append(nr)
                        oor_by_wp.setdefault(wd["waypoint"], []).append(nr)
                        if is_wall_t or all_forts:
                            siege_breaching_now = True

                for wp, engs in sorted(oor_by_wp.items()):
                    orders.append(
                        (
                            engs,
                            self._order(s, "strike", "move", wp, "campaign_assault", target),
                        )
                    )
                if out_of_range:
                    oor_loc = [nr for nr in out_of_range if nr in positions]
                    oor_center = centre(oor_loc, positions) if oor_loc else home
                    primary_wp = (
                        self._siege_watchdog[out_of_range[0]]["waypoint"]
                        or st.siege_waypoint
                        or _standoff(oor_center, enemy_keep, siege_standoff)
                    )
                    # Route a 4-8 fighter escort slice beside rolling artillery without
                    # starving home defense reserves or breaking a Lord-finish lock.
                    escort_need = min(8, max(4, 2 * len(out_of_range)))
                    extra_spare_r = [
                        nr
                        for nr in spare_ranged
                        if nr not in st.unit_ids
                        and nr in positions
                        and distance(positions[nr], oor_center) <= 75
                    ]
                    extra_spare_m = [
                        nr
                        for nr in spare_melee
                        if nr not in st.unit_ids
                        and nr in positions
                        and distance(positions[nr], oor_center) <= 75
                    ]
                    escort_ranged_cand = sorted(
                        (
                            nr
                            for nr in active_ranged
                            if distance(positions[nr], enemy_keep) > 45
                            and distance(positions[nr], oor_center) <= 75
                        ),
                        key=lambda nr: (distance(positions[nr], oor_center), nr),
                    )
                    escort_melee_cand = (
                        []
                        if lord_finish_lock
                        else sorted(
                            (
                                nr
                                for nr in active_melee
                                if distance(positions[nr], enemy_keep) > 45
                                and distance(positions[nr], oor_center) <= 75
                            ),
                            key=lambda nr: (distance(positions[nr], oor_center), nr),
                        )
                    )
                    picked = []
                    for pool in (extra_spare_r, extra_spare_m):
                        for nr in pool:
                            if len(picked) >= escort_need:
                                break
                            picked.append(nr)
                    rem = escort_need - len(picked)
                    if rem > 0:
                        wave_avail = len(active_ranged) + len(active_melee)
                        take_wave = min(rem, max(0, wave_avail - 4))
                        r_quota = (take_wave + 1) // 2
                        chosen_r = escort_ranged_cand[:r_quota]
                        chosen_m = escort_melee_cand[: max(0, take_wave - len(chosen_r))]
                        leftover = take_wave - len(chosen_r) - len(chosen_m)
                        if leftover > 0:
                            chosen_r += escort_ranged_cand[len(chosen_r) : len(chosen_r) + leftover]
                            leftover = take_wave - len(chosen_r) - len(chosen_m)
                        if leftover > 0:
                            chosen_m += escort_melee_cand[len(chosen_m) : len(chosen_m) + leftover]
                        picked.extend(chosen_r)
                        picked.extend(chosen_m)
                    if picked:
                        escort_ids = sorted(dict.fromkeys(picked))
                        escort_assigned.update(escort_ids)
                        st.unit_ids.update(escort_ids)
                        self.campaign_out.update(escort_ids)
                        eng_threats = [
                            nr
                            for nr, pt in hostile.items()
                            if nr != enemy_lord
                            and nr not in self.out_of_reach
                            and distance(pt, oor_center) <= 28
                        ]
                        if eng_threats:
                            e_target = min(
                                eng_threats,
                                key=lambda nr: (distance(hostile[nr], oor_center), nr),
                            )
                            orders.extend(
                                self._split_ranged_attack(
                                    s,
                                    escort_ids,
                                    e_target,
                                    hostile.get(e_target),
                                    "strike",
                                    "campaign_assault",
                                    target,
                                    table,
                                    snap_fn=_snap_walkable,
                                )
                            )
                        else:
                            dist_to_wp = math.hypot(
                                primary_wp[0] - oor_center[0],
                                primary_wp[1] - oor_center[1],
                            )
                            if dist_to_wp <= 12.0:
                                escort_wp = primary_wp
                            else:
                                escort_wp = _standoff(primary_wp, oor_center, 8.0)
                            snapped_escort = _snap_walkable(
                                escort_wp,
                                oor_center,
                                primary_wp,
                                max(dist_to_wp, 12.0),
                                origin=oor_center,
                            )
                            if snapped_escort is not None:
                                escort_wp = snapped_escort
                            orders.append(
                                (
                                    escort_ids,
                                    self._order(
                                        s,
                                        "strike",
                                        "move",
                                        escort_wp,
                                        "campaign_assault",
                                        target,
                                    ),
                                )
                            )
                else:
                    st.siege_target_nr = None
                    st.siege_waypoint = None
                if standoff_fallback:
                    standoff = _standoff(home, enemy_keep, siege_standoff)
                    orders.append(
                        (
                            standoff_fallback,
                            self._order(s, "strike", "move", standoff, "campaign_assault", target),
                        )
                    )

            for (t_nr, t_owner), engs in sorted(in_range_by_target.items()):
                orders.append(
                    (
                        sorted(engs),
                        self._order(s, "strike", "raze", t_nr, "campaign_assault", t_owner),
                    )
                )
            for (wall_pt, t_owner), engs in sorted(in_range_wall_tiles.items()):
                orders.append(
                    (
                        sorted(engs),
                        self._order(
                            s,
                            "strike",
                            "attack_ground",
                            wall_pt,
                            "campaign_assault",
                            t_owner,
                            role="siege_breach_wall",
                        ),
                    )
                )
            if rams:
                ram_loc = [nr for nr in rams if nr in positions]
                ram_center = centre(ram_loc, positions) if ram_loc else home
                ram_pool = gatehouses or towers
                if ram_pool:
                    ram_target = min(
                        ram_pool,
                        key=lambda f: (distance((f["x"], f["y"]), ram_center), f["nr"]),
                    )
                    orders.append(
                        (
                            rams,
                            self._order(
                                s, "strike", "raze", ram_target["nr"], "campaign_assault", target
                            ),
                        )
                    )
                    siege_breaching_now = True
                elif wall_breach_active:
                    w_nr_r, w_pt_r = _select_breach_wall_tile(wall_entries, ram_center, enemy_keep)
                    if w_pt_r is not None:
                        if w_nr_r is not None:
                            orders.append(
                                (
                                    rams,
                                    self._order(
                                        s, "strike", "raze", w_nr_r, "campaign_assault", target
                                    ),
                                )
                            )
                        else:
                            orders.append(
                                (
                                    rams,
                                    self._order(
                                        s,
                                        "strike",
                                        "attack_ground",
                                        w_pt_r,
                                        "campaign_assault",
                                        target,
                                        role="siege_breach_wall",
                                    ),
                                )
                            )
                        siege_breaching_now = True
                elif target_houses:
                    b_nr, _ = min(
                        target_houses,
                        key=lambda item: (distance(item[1].corner, enemy_keep), item[0]),
                    )
                    orders.append(
                        (
                            rams,
                            self._order(s, "strike", "raze", b_nr, "campaign_assault", target),
                        )
                    )
                else:
                    standoff = _standoff(home, enemy_keep, 20)
                    orders.append(
                        (
                            rams,
                            self._order(s, "strike", "move", standoff, "campaign_assault", target),
                        )
                    )
            if siege_breaching_now and needs_breach:
                st.last_progress_tick = tick

        if escort_assigned:
            active_ranged = [nr for nr in active_ranged if nr not in escort_assigned]
            active_melee = [nr for nr in active_melee if nr not in escort_assigned]

        # --- Cohesive Wave Staging Gate (Arrival Synchronization at `st.rally_point`) ---
        # Wave 10 Opus #2 fixes:
        #   A) Freeze `st.staging_units` when staging starts so late reinforcements (>25%) never
        #      shift the staging cohort's readiness denominator; reset cleanly if cohort vanishes.
        #   B) Require rally readiness PER SPEED CLASS (every distinct speed class present in the
        #      frozen cohort must reach rally readiness — never release 16 fast ahead of 4 slow!).
        #   C) Drop the arbitrary 4500-tick hard cap; rely on per-speed-class 240-tick no-progress
        #      watchdog so 240-300 tile Euro/Arab Swordsman marches release tightly (<18 tiles gap).
        # Active balance standoff for assault ranged (`max(16, active_range - 6)`:
        # ~48 Vanilla / ~34 Ascension), shared with staging so fast shooters reaching
        # standoff trigger cohesive wave synchronization instead of parking behind rally_pt!
        rules_obj_r = s.get("rules")
        u_rng_r = (
            getattr(rules_obj_r, "unit_range", None)
            or getattr(rules_obj_r, "unit_nominal_range", None)
            if rules_obj_r is not None
            else None
        )
        raw_r_reaches = []
        for nr in active_ranged:
            rk = kinds.get(nr)
            if isinstance(u_rng_r, collections.abc.Mapping) and rk in u_rng_r and u_rng_r[rk]:
                raw_r_reaches.append(float(u_rng_r[rk]))
            else:
                raw_r_reaches.append(float((table.get("reach") or {}).get(rk, 40) or 40))
        active_ranged_range = int(round(statistics.median(raw_r_reaches))) if raw_r_reaches else 40
        ranged_standoff = max(16, active_ranged_range - 6)

        staging_hold = False
        rally_pt = _standoff(home, enemy_keep, 32)
        if st.mode == "assault" and not st.stage_released:
            wave_units = active_melee + active_ranged

            def _reset_staging():
                st.stage_start_tick = None
                st.stage_wait_cap = None
                st.stage_best_lag = math.inf
                st.stage_last_progress_tick = None
                st.staging_units.clear()
                st.stage_class_best_lag.clear()
                st.stage_class_last_progress_tick.clear()

            if st.stage_start_tick is not None and tick < st.stage_start_tick:
                _reset_staging()

            if st.staging_units:
                cohort_units = [nr for nr in wave_units if nr in st.staging_units]
                if not cohort_units:
                    _reset_staging()
                    cohort_units = list(wave_units)
            else:
                cohort_units = list(wave_units)
                if st.phase == "stage" and cohort_units:
                    st.staging_units = set(cohort_units)

            under_fire = any(fights.get(nr) is not None for nr in cohort_units)
            if not under_fire and cohort_units and hostile:
                w_xs = [positions[nr][0] for nr in cohort_units]
                w_ys = [positions[nr][1] for nr in cohort_units]
                min_wx, max_wx = min(w_xs) - 16, max(w_xs) + 16
                min_wy, max_wy = min(w_ys) - 16, max(w_ys) + 16
                near_hostiles = [
                    h_pt
                    for h_pt in hostile.values()
                    if min_wx <= h_pt[0] <= max_wx and min_wy <= h_pt[1] <= max_wy
                ]
                if near_hostiles:
                    h_cells: dict[tuple[int, int], list[tuple[int, int]]] = {}
                    for hx, hy in near_hostiles:
                        h_cells.setdefault((hx // 16, hy // 16), []).append((hx, hy))
                    for nr in cohort_units:
                        ux, uy = positions[nr]
                        cx, cy = ux // 16, uy // 16
                        hit = False
                        for dx in (-1, 0, 1):
                            for dy in (-1, 0, 1):
                                pts = h_cells.get((cx + dx, cy + dy))
                                if pts and any(
                                    abs(hx - ux) <= 16 and abs(hy - uy) <= 16 for hx, hy in pts
                                ):
                                    hit = True
                                    break
                            if hit:
                                break
                        if hit:
                            under_fire = True
                            break
            lord_exposed = (
                enemy_lord_alive
                and not lord_unreachable
                and (lord_wounded or (his_def == 0 and dist_target <= 30))
            )
            already_assaulting = lord_finish_lock or dist_target <= 20 or min_melee_dist <= 18
            if already_assaulting or under_fire or lord_exposed or not cohort_units:
                st.stage_released = True
            else:
                cohort_set = set(cohort_units)
                cohort_melee = [nr for nr in active_melee if nr in cohort_set]
                cohort_ranged = [nr for nr in active_ranged if nr in cohort_set]
                rally_dists = {nr: distance(positions[nr], rally_pt) for nr in cohort_units}
                keep_dists = [distance(positions[nr], enemy_keep) for nr in cohort_units]
                unit_spread = (max(keep_dists) - min(keep_dists)) if len(keep_dists) > 1 else 0
                class_spread = (
                    distance(centre(cohort_melee, positions), centre(cohort_ranged, positions))
                    if (cohort_melee and cohort_ranged)
                    else 0
                )
                eff_spread = max(unit_spread, class_spread)
                at_rally = sum(1 for d_r in rally_dists.values() if d_r <= _CAMPAIGN_STAGE_RADIUS)
                rally_to_keep = distance(rally_pt, enemy_keep)
                ahead_dist_cap = max(rally_to_keep + 8, ranged_standoff + ARRIVED + 2)
                any_ahead = any(d_k <= ahead_dist_cap for d_k in keep_dists)

                # Group cohort units by live speed class (`table["pace"]` ticks/tile).
                pace_tbl = table.get("pace") or {}
                speed_classes: dict[int, list[int]] = {}
                class_pace: dict[int, float] = {}
                for nr in cohort_units:
                    u_pace = float(pace_tbl.get(kinds.get(nr), 24.0) or 24.0)
                    cls_key = max(1, int(round(u_pace / 4.0)))
                    speed_classes.setdefault(cls_key, []).append(nr)
                    class_pace[cls_key] = max(class_pace.get(cls_key, 0.0), u_pace)

                unready_classes: dict[int, float] = {}
                for cls_key, cls_units in speed_classes.items():
                    cls_dists = sorted(rally_dists[nr] for nr in cls_units)
                    cls_need = max(1, math.ceil(len(cls_units) * _CAMPAIGN_STAGE_READY_FRAC))
                    cls_at = sum(1 for d_r in cls_dists if d_r <= _CAMPAIGN_STAGE_RADIUS)
                    if cls_at < cls_need:
                        unready_classes[cls_key] = float(cls_dists[cls_need - 1])

                if not unready_classes or (
                    eff_spread <= _CAMPAIGN_STAGE_RADIUS
                    and (at_rally >= 1 or any_ahead or st.phase == "storm")
                ):
                    st.stage_released = True
                elif (at_rally >= 1 or any_ahead) and eff_spread > _CAMPAIGN_STAGE_RADIUS:
                    worst_lag = max(unready_classes.values())
                    if st.stage_start_tick is None:
                        st.staging_units = set(cohort_units)
                        st.stage_start_tick = tick
                        st.stage_best_lag = worst_lag
                        st.stage_last_progress_tick = tick
                        st.stage_class_best_lag = dict(unready_classes)
                        st.stage_class_last_progress_tick = {
                            cls_key: tick for cls_key in unready_classes
                        }
                        # Generous dynamic bound derived from live pace and remaining distance
                        # (NO fixed 4500-tick cap that clips 240-300 tile marches).
                        need_rem_ticks = max(
                            (
                                max(0.0, lag - _CAMPAIGN_STAGE_RADIUS) * class_pace[cls_key]
                                for cls_key, lag in unready_classes.items()
                            ),
                            default=0.0,
                        )
                        st.stage_wait_cap = max(
                            _CAMPAIGN_STAGE_MAX_WAIT,
                            int(math.ceil(need_rem_ticks * 1.6)) + _CAMPAIGN_STAGE_MAX_WAIT,
                        )
                    else:
                        any_progressed = False
                        for cls_key, cls_lag in unready_classes.items():
                            prev_best = st.stage_class_best_lag.get(cls_key)
                            if prev_best is None:
                                st.stage_class_best_lag[cls_key] = cls_lag
                                st.stage_class_last_progress_tick[cls_key] = tick
                            elif cls_lag <= prev_best - 1.0:
                                st.stage_class_best_lag[cls_key] = cls_lag
                                st.stage_class_last_progress_tick[cls_key] = tick
                                any_progressed = True
                        if worst_lag <= st.stage_best_lag - 1.0 or any_progressed:
                            st.stage_best_lag = min(st.stage_best_lag, worst_lag)
                            st.stage_last_progress_tick = tick
                            # Refresh campaign stall watchdog while lagging slow classes actively close!
                            st.last_progress_tick = tick

                    wait_cap = (
                        st.stage_wait_cap
                        if st.stage_wait_cap is not None
                        else _CAMPAIGN_STAGE_MAX_WAIT
                    )
                    # Per-class 240-tick no-progress watchdog: an unready class only continues to
                    # hold fast units while it is actively making forward progress.
                    blocking_unready = [
                        cls_key
                        for cls_key in unready_classes
                        if (
                            tick
                            - st.stage_class_last_progress_tick.get(cls_key, st.stage_start_tick)
                        )
                        < _CAMPAIGN_STAGE_MAX_WAIT
                    ]
                    if not blocking_unready or (tick - st.stage_start_tick) >= wait_cap:
                        st.stage_released = True
                    else:
                        staging_hold = True
                        st.phase = "stage"
                        st.rally_point = rally_pt

        if staging_hold:
            stage_spot = (
                _snap_walkable(
                    rally_pt,
                    force_center,
                    enemy_keep,
                    max(40.0, distance(rally_pt, enemy_keep) + 12.0),
                    origin=force_center,
                )
                or rally_pt
            )
            if active_ranged:
                orders.append(
                    (
                        active_ranged,
                        self._order(s, "strike", "move", stage_spot, "campaign_assault", target),
                    )
                )
            if active_melee:
                orders.append(
                    (
                        active_melee,
                        self._order(s, "strike", "move", stage_spot, "campaign_assault", target),
                    )
                )
            return orders

        if active_ranged:
            r_center = centre(active_ranged, positions)
            r_dist = distance(r_center, enemy_keep)
            r_reach = max(
                (self._unit_effective_reach(s, kinds.get(nr), table) for nr in active_ranged),
                default=37.0,
            )
            ranged_engage_radius = max(35, ranged_standoff + 4)

            priority_in_range = [
                nr
                for nr in near_defenders
                if hostile_kinds.get(nr) in siege_and_ranged
                and math.hypot(hostile[nr][0] - r_center[0], hostile[nr][1] - r_center[1])
                <= r_reach
            ]
            any_in_range = [
                nr
                for nr in near_defenders
                if math.hypot(hostile[nr][0] - r_center[0], hostile[nr][1] - r_center[1]) <= r_reach
            ]

            def _ranged_engage(t_nr, t_pos):
                orders.extend(
                    self._split_ranged_attack(
                        s,
                        active_ranged,
                        t_nr,
                        t_pos,
                        "strike",
                        "campaign_assault",
                        target,
                        table,
                        snap_fn=_snap_walkable,
                    )
                )

            if lord_finish_lock:
                # While melee stay locked on enemy_lord, ranged clears nearby threatening defenders
                # (crossbowmen/archers/siege first); once defenders are cleared, focus-fire Lord!
                if priority_in_range:
                    r_target = min(
                        priority_in_range,
                        key=lambda nr: (distance(hostile[nr], r_center), nr),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                elif any_in_range:
                    r_target = min(
                        any_in_range,
                        key=lambda nr: (
                            0 if hostile_kinds.get(nr) in siege_and_ranged else 1,
                            distance(hostile[nr], r_center),
                            nr,
                        ),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                elif near_defenders:
                    r_target = min(
                        near_defenders,
                        key=lambda nr: (
                            0 if hostile_kinds.get(nr) in siege_and_ranged else 1,
                            distance(hostile[nr], r_center),
                            nr,
                        ),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                else:
                    _ranged_engage(enemy_lord, lord_pos)
            elif needs_breach:
                # Cover breaching melee by suppressing wall/tower crossbowmen & archers first!
                if priority_in_range:
                    r_target = min(
                        priority_in_range,
                        key=lambda nr: (distance(hostile[nr], r_center), nr),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                elif any_in_range:
                    r_target = min(
                        any_in_range,
                        key=lambda nr: (
                            0 if hostile_kinds.get(nr) in siege_and_ranged else 1,
                            distance(hostile[nr], r_center),
                            nr,
                        ),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                elif near_defenders:
                    r_target = min(
                        near_defenders,
                        key=lambda nr: (
                            0 if hostile_kinds.get(nr) in siege_and_ranged else 1,
                            distance(hostile[nr], r_center),
                            nr,
                        ),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                elif not lord_unreachable:
                    _ranged_engage(enemy_lord, lord_pos)
                else:
                    arc = _standoff(home, enemy_keep, ranged_standoff)
                    orders.append(
                        (
                            active_ranged,
                            self._order(s, "strike", "move", arc, "campaign_assault", target),
                        )
                    )
            elif r_dist <= ranged_engage_radius:
                if not lord_unreachable and (not near_defenders or his_def <= 12):
                    # Decisive Lord focus-fire when defenders are cleared or thin (<= 12)
                    _ranged_engage(enemy_lord, lord_pos)
                elif priority_in_range:
                    r_target = min(
                        priority_in_range,
                        key=lambda nr: (distance(hostile[nr], r_center), nr),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                elif any_in_range:
                    r_target = min(
                        any_in_range,
                        key=lambda nr: (
                            0 if hostile_kinds.get(nr) in siege_and_ranged else 1,
                            distance(hostile[nr], enemy_keep),
                            nr,
                        ),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                elif not lord_unreachable:
                    _ranged_engage(enemy_lord, lord_pos)
                else:
                    arc = _standoff(home, enemy_keep, ranged_standoff)
                    orders.append(
                        (
                            active_ranged,
                            self._order(s, "strike", "move", arc, "campaign_assault", target),
                        )
                    )
            else:
                if priority_in_range:
                    r_target = min(
                        priority_in_range,
                        key=lambda nr: (distance(hostile[nr], r_center), nr),
                    )
                    _ranged_engage(r_target, hostile.get(r_target))
                else:
                    arc = _standoff(home, enemy_keep, ranged_standoff)
                    orders.append(
                        (
                            active_ranged,
                            self._order(s, "strike", "move", arc, "campaign_assault", target),
                        )
                    )

        if active_melee:
            m_center = centre(active_melee, positions)
            m_dist = distance(m_center, enemy_keep)
            close_def = [nr for nr in near_defenders if distance(hostile[nr], m_center) <= 14]
            if lord_finish_lock:
                # Persistent Melee Lord-Finish Lock: committed melee stay 100% locked onto
                # enemy_lord — NEVER peel onto nearby crossbowmen, archers, or screen defenders!
                orders.append(
                    (
                        active_melee,
                        self._order(s, "strike", "attack", enemy_lord, "campaign_assault", target),
                    )
                )
            elif needs_breach:
                # Breach nearest enemy Gatehouse first (falling back to nearest Tower or wall
                # segment) instead of stalling outside closed stone walls trying to attack an
                # unreachable Lord! For plain closed walls with no fort/wall building IDs, engage
                # reachable defenders/outer houses or pivot to an accessible secondary enemy.
                breach_pool = gatehouses or towers or all_forts
                razeable_walls = [w for w in wall_entries if w.get("nr") is not None]
                if breach_pool:
                    breach_target = min(
                        breach_pool,
                        key=lambda f: (distance((f["x"], f["y"]), m_center), f["nr"]),
                    )
                    orders.append(
                        (
                            active_melee,
                            self._order(
                                s, "strike", "raze", breach_target["nr"], "campaign_assault", target
                            ),
                        )
                    )
                elif razeable_walls:
                    wall_target = min(
                        razeable_walls,
                        key=lambda w: (distance((w["x"], w["y"]), m_center), w["nr"]),
                    )
                    orders.append(
                        (
                            active_melee,
                            self._order(
                                s, "strike", "raze", wall_target["nr"], "campaign_assault", target
                            ),
                        )
                    )
                elif close_def:
                    m_target = min(close_def, key=lambda nr: (distance(hostile[nr], m_center), nr))
                    orders.append(
                        (
                            active_melee,
                            self._order(
                                s, "strike", "attack", m_target, "campaign_assault", target
                            ),
                        )
                    )
                else:
                    outer_houses = [
                        (b_nr, tuple(bh.corner))
                        for b_nr, bh in (s.get("houses") or {}).items()
                        if getattr(bh, "owner", None) == target
                        and getattr(bh, "kind", None) != raid.CAMP
                        and _house_is_outside_wall_ring(
                            bh.corner, getattr(bh, "side", 4), enemy_keep, wall_entries
                        )
                    ]
                    if not outer_houses:
                        for eh in (s.get("enemy_houses") or {}).get(target) or ():
                            if not isinstance(eh, dict):
                                continue
                            eh_nr = eh.get("nr", eh.get("number"))
                            if eh_nr is None or "x" not in eh or "y" not in eh:
                                continue
                            if int(eh.get("type", 0) or 0) == raid.CAMP:
                                continue
                            eh_corner = (int(eh["x"]), int(eh["y"]))
                            if _house_is_outside_wall_ring(
                                eh_corner, int(eh.get("side", 4) or 4), enemy_keep, wall_entries
                            ):
                                outer_houses.append((int(eh_nr), eh_corner))
                    if outer_houses:
                        b_nr, _ = min(
                            outer_houses,
                            key=lambda item: (distance(item[1], m_center), item[0]),
                        )
                        orders.append(
                            (
                                active_melee,
                                self._order(s, "strike", "raze", b_nr, "campaign_assault", target),
                            )
                        )
                    else:
                        # No fort/wall building ID & no outer houses: pivot to an accessible
                        # secondary enemy if no siege is on station, else hold at standoff waiting
                        # for requested siege engines (NEVER spam useless "move to keep"!).
                        alt_targets = [
                            e
                            for e in eligible
                            if e != target
                            and not _target_fortifications(s, e)[2]
                            and _target_walls(s, e)[0] == 0
                            and (s.get("enemy_lords") or {}).get(e) not in self.out_of_reach
                        ]
                        if alt_targets and not _siege_in_support_range(target):
                            alt_e = min(
                                alt_targets,
                                key=lambda e: (
                                    _coalition_defense(e),
                                    distance(m_center, keeps[e]),
                                    e,
                                ),
                            )
                            st.target = alt_e
                            self._campaign_target = alt_e
                            st.best_dist = distance(m_center, keeps[alt_e])
                            st.last_progress_tick = tick
                            st.known_gatehouses.clear()
                            st.lord_finish_lock = None
                            st.needs_siege_breach = False
                            st.breach_reason = None
                            orders.append(
                                (
                                    active_melee,
                                    self._order(
                                        s, "strike", "move", keeps[alt_e], "campaign_assault", alt_e
                                    ),
                                )
                            )
                        else:
                            breach_hold = _standoff(
                                home, enemy_keep, max(24, int(round(siege_standoff * 0.6)))
                            )
                            orders.append(
                                (
                                    active_melee,
                                    self._order(
                                        s, "strike", "move", breach_hold, "campaign_assault", target
                                    ),
                                )
                            )
            elif m_dist <= 35 and not lord_unreachable:
                if close_def:
                    m_target = min(close_def, key=lambda nr: (distance(hostile[nr], m_center), nr))
                    orders.append(
                        (
                            active_melee,
                            self._order(
                                s, "strike", "attack", m_target, "campaign_assault", target
                            ),
                        )
                    )
                else:
                    # Immediate blockers cleared -> focus-attack enemy Lord directly!
                    orders.append(
                        (
                            active_melee,
                            self._order(
                                s, "strike", "attack", enemy_lord, "campaign_assault", target
                            ),
                        )
                    )
            elif close_def:
                m_target = min(close_def, key=lambda nr: (distance(hostile[nr], m_center), nr))
                orders.append(
                    (
                        active_melee,
                        self._order(s, "strike", "attack", m_target, "campaign_assault", target),
                    )
                )
            elif m_dist <= 35 and near_defenders:
                m_target = min(near_defenders, key=lambda nr: (distance(hostile[nr], m_center), nr))
                orders.append(
                    (
                        active_melee,
                        self._order(s, "strike", "attack", m_target, "campaign_assault", target),
                    )
                )
            else:
                orders.append(
                    (
                        active_melee,
                        self._order(s, "strike", "move", enemy_keep, "campaign_assault", target),
                    )
                )
        return orders

    def _strike(self, s):
        """Her assassins who are out, and the slaves who open a castle for them: [(they, their order)] (strike.py says who does
        what). Those of the slaves who are done with it stand in the middle of his castle: they go on as a raid does."""
        told = self.strikes.decide(self.strike_context(s))
        self.raids.out.update(self.strikes.freed)
        return [
            (units, self._order(s, "strike", verb, aim, reason, enemy))
            for units, verb, aim, reason, enemy in told
        ]

    def wants_shooters(self, s):
        """(enemy, how many archers she wants to have so that enough can go along with her assassins, whether they come before the
        assassins who are missing), None while those she has are enough (escort.py)."""
        if not self.escort.size:
            return None
        enemy, size, rate = self.escort.size
        if enemy not in s["enemies"]:
            return None
        plan = self.strikes.plan(self.strike_context(s))
        missing = plan.men - len(self.strikes.waits(s)) if plan and plan.men else 0
        live_prices = _resolve_prices(s, self._fight(s))
        assassin_price = max(1.0, float(live_prices.get(ASSASSIN, PRICE[ASSASSIN])))
        return enemy, size, missing <= 0 or rate > plan.gain / (missing * assassin_price)

    def _cover(self, s, men):
        """Her shooters who go along with her assassins: [(they, their order)] (escort.py). Nobody goes while somebody is on his way to
        her keep or stands there."""
        strikes, scene = self.strikes, s.get("scene")
        found = {}

        def prey(enemy):
            if enemy not in found:
                found[enemy] = strikes._prey(s, scene(), enemy)
            return found[enemy]

        table = self._fight(s)
        busy = scene is None or self._needed(s)
        s_escort = s if s.get("fight") is table else dict(s, fight=table)
        told = self.escort.decide(
            s_escort,
            [] if busy else strikes.squads,
            prey,
            men,
            lambda units: self._holds(s, units, table),
        )
        strikes.covered, strikes.shot_at = self.escort.covers, self.escort.shoots_at
        out_orders = []
        hostile = s.get("hostile") or {}
        for units, verb, aim, reason, enemy in told:
            if verb == "attack":
                out_orders.extend(
                    self._split_ranged_attack(
                        s, units, aim, hostile.get(aim), "strike", reason, enemy, table
                    )
                )
            else:
                out_orders.append((units, self._order(s, "strike", verb, aim, reason, enemy)))
        return out_orders

    def _needed(self, s):
        """Whether her shooters are needed at home: somebody is on his way to her keep or stands there."""
        return self._defense_lock_active(s) or self._comes(s) or s["me"] in s["threats"]

    @staticmethod
    def _holds(s, units, table=None):
        """Whether her keep holds without these."""
        active = FIGHT if table is None else table
        home_kinds = collections.Counter(s.get("home_kinds"))
        home_kinds -= collections.Counter(
            s["kinds"].get(nr)
            for nr in units
            if distance(s["positions"][nr], s["home"]) <= HOME_RADIUS
        )
        return not battle.outmatched_at_home(dict(s, home_kinds=home_kinds), (), active)

    def _ride(self, s, men):
        """Her mounted archers at an enemy's workers: [(they, their order)] (riders.py)."""
        men = [nr for nr in men if s["kinds"].get(nr) == riders.RIDER]
        table = self._fight(s)
        s_ride = s if s.get("fight") is table else dict(s, fight=table)
        told = self.riders.decide(
            s_ride, men, lambda units: self._holds(s, units, table), self._needed(s)
        )
        return [
            (units, self._order(s, "strike", verb, aim, reason, enemy))
            for units, verb, aim, reason, enemy in told
        ]

    def wants_riders(self, s, have):
        """(enemy, how many mounted archers she wants to have, whether they come before the assassins who are missing: a piece of gold
        brings more in them), None when none is missing. `have`: with those who are on their way to her."""
        live_prices = _resolve_prices(s, self._fight(s))
        price = live_prices.get(riders.RIDER, PRICE[riders.RIDER])
        assn_price = live_prices.get(ASSASSIN, PRICE[ASSASSIN])
        strikes = self.strikes
        wants = self.riders.wants(have, strikes._works(s, price))
        if not wants or wants[0] not in s["enemies"]:
            return None
        enemy, number, each = wants
        plan = strikes.plan(s)
        fights = strikes._fights(s, plan) if plan and plan.men else 0.0
        return enemy, number, each / price > fights / assn_price

    def without_diggers(self, s):
        """The picture without her slaves at a moat, hers or an enemy's, and those who go at an enemy at home: they are not there
        for a raid."""
        busy = self.diggers | self.strikes.slaves | self.defending
        slaves = [nr for nr in s["army"]["raiders"] if nr not in busy]
        return dict(s, army=dict(s["army"], raiders=slaves))

    def _dig(self, s):
        """Her slaves at the moat of her ring: [(they, the tile)]. As many as the moat is worth (`s["moat"]`, a Moat) of those who
        have no raid; a raid that waits for more of them comes first. Whoever has dug his tile hears the next one. Who has an
        enemy near leaves it and goes home, and while one stands at her keep nobody new sets out. Whoever finds no work stays
        where he is until the next look at the ground names more of it - to go home and come back takes longer than to dig a
        tile."""
        moat, slaves, positions = s.get("moat"), s["army"]["raiders"], s["positions"]
        hostile = s["hostile"].values()
        safe = {
            nr
            for nr in slaves
            if moat and not any(distance(positions[nr], at) <= CLASH for at in hostile)
        }
        self.diggers &= safe
        if not moat:
            return []
        rest = self.without_diggers(s)
        most = max(0, min(moat.men, self.raids.waits(rest) + len(self.diggers) - moat.kept))
        if not s["threats"].get(s["me"]):
            home = [nr for nr in self.raids.at_home(rest) if nr in safe]
            self.diggers.update(home[: max(0, most - len(self.diggers))])
        self.diggers = set(sorted(self.diggers)[:most])
        idle = {nr: positions[nr] for nr in sorted(self.diggers) if nr in s["at_ease"]}
        busy = [s["goes"][nr] for nr in sorted(self.diggers) if nr not in idle]
        return [
            (sorted(who), self._order(s, "dig", "dig", tile, "digs_moat", s["me"]))
            for tile, who in sorted(moat.spades(idle, busy).items())
        ]

    def _raid(self, s):
        """Her slaves: [(they, their order)] - to a station of their way or at the house they are to light (raid.py says which);
        the others wait where nobody of hers sees her farms (lookout.py), or beside her keep, until they are a squad. Without the
        list of buildings every slave keeps the order he has."""
        if s.get("houses") is None:
            return []
        slaves, gathers = s["army"]["raiders"], beside(s["home"])
        self.raids.known -= (
            self.diggers | self.strikes.slaves
        )  # who has gone to a moat has not fallen on a raid
        # nor at a house her own assassins are tearing down (strike.py, claims)
        taken = {**(s.get("claimed") or {}), **self.strikes.claims()}
        told = {}
        for nr, order in self.raids.orders(dict(s, gathers=gathers, claimed=taken)).items():
            told.setdefault(order, []).append(nr)
        plan = [
            (sorted(squad), self._order(s, "raid", verb, aim, reason, enemy))
            for (verb, aim, reason, enemy), squad in sorted(
                told.items(), key=lambda one: min(one[1])
            )
        ]
        rest = [nr for nr in slaves if not any(nr in squad for squad in told.values())]
        pairs = {*self.lookouts.at.values()}
        for tile, men in self._pairs(self.scouts.told(s, rest, not self._stalked(s), pairs)):
            plan.append((men, self._order(s, "guard", "move", tile, "watches_farms", s["me"])))
        rest = [nr for nr in rest if nr not in self.scouts.at]
        plan.append((rest, self._order(s, "guard", "guard", gathers, "guard_home", s["me"])))
        return plan

    def _arrived(self, s, group, tile):
        """Whether these have been at the tile. It stays true: fighting leads them away from there again."""
        here = centre(group["units"], s["positions"])
        group["arrived"] = group["arrived"] or distance(here, tile) <= ARRIVED
        return group["arrived"]

    def _prey(self, place, threats):
        """The threat attacked at this keep already, while it is one; else the nearest to the keep."""
        if self.prey.get(place) not in [u["nr"] for u in threats]:
            self.prey[place] = threats[0]["nr"]
        return self.prey[place]

    def _order(self, s, mode, verb, aim, reason, place, *, front=None, role=None):
        """An order without its units; `because` ALWAYS includes canonical `"place": place`."""
        because = {
            "reason": reason,
            "tick": s["tick"],
            "place": place,
            "melee": len(s["army"]["melee"]),
            "ranged": len(s["army"]["ranged"]),
            "threats": len(s["threats"].get(place, ())),
            "allies": s.get("allies_at", {}).get(place, 0),
            "defence": s.get("defence", {}).get(place, 0),
        }
        if front is not None:
            because["front"] = front
        if role is not None:
            because["role"] = role
        return {"mode": mode, "verb": verb, AIM[verb]: aim, "because": because}
