"""Her own lord: how many assassins bring him down, and how many swordsmen beside him make that too many.

With him she loses everything she has. So a storm at him is reckoned like one at an enemy's lord (storm.py), turned around.
Counted that way at her castles of the 16 matches of 26.12.2026 (belege/2026-12-26_raubzug, sturm_auf_ihren_lord_neu.txt, tick
5,000): with her eight archers on the keep he falls to 8.1 assassins on average - 490 gold. With somebody more there it takes

    eight swordsmen beside him, 640 gold       17.3
    eight archers more, 600 gold                9.8
    eight slaves on watch, 30 tiles around him  8.9 - her archers get more time, but they are too few to use it
    16 slaves beside him, 80 gold               8.9

So who stands beside him and fights hand to hand is what counts: each swordsman makes it take 1.15 men more. In storms played man by
man at 64 castles it was 1.1 to 1.4 (sturm_mit_wache.txt). Swordsmen, for her assassins do not stay at home; and of two who meet
the swordsman lives.

How many assassins an enemy has nobody sees until they are 20 tiles away, and that is 320 ticks. She goes by those her soldiers have
seen, less those she saw fall (run.py, his_assassins), whoever plays him: a player at the screen knows no more. Enemies of one
team can come together.

This is no number of ours that says "so many guards": it follows from what can come, and against who sends no assassins it is
none at all. army.py recruits them and tells them where to stand."""

import functools
import importlib.util
import math
import os
import sys


def _beside(name):
    """A module that lies beside this file, loaded once and shared via sys.modules."""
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
aims = _beside("aims")
cover = _beside("cover")
storm, ASSASSIN, LORD, FIGHT = aims.storm, aims.ASSASSIN, aims.LORD, aims.FIGHT
SWORDSMAN = (
    _FACTS.ARAB_SWORDSMAN
)  # source: ai/facts.py - the fighter her post has who beats an assassin
COSTS = 80  # source: shc-lexicon recruit_tables.json, gold at the mercenary post in the base game
SEEN = (
    _FACTS.ASSASSIN_SEEN
)  # source: ai/facts.py - so many tiles before her soldiers they come out of hiding


@functools.lru_cache(maxsize=512)
def takes(swordsmen, shooters, health):
    """The fewest assassins who bring her lord down with so many swordsmen beside him, when things go well for them - as well as they
    ever do (aims.LUCK), for who stands there she sees at her own lord. `shooters`: the kinds of those who
    stand around him, one for each; `health`: what her lord has left."""
    way = [(step, 0) for step in range(SEEN, 0, -1)]
    beside = {man: ((0, 0), SWORDSMAN) for man in range(swordsmen)}
    comes = storm.comes_at(way, (0, 0), beside)
    sees = [dict(enumerate((kind, far) for kind in shooters)) for far, _ in way]
    at_him = storm.Storm(sees, [True] * len(way), comes, FIGHT, ASSASSIN, LORD, goal=health)
    return at_him.needed(min(aims.LUCK))


def can_come(s):
    """(the enemy of whom she knows most assassins, how many can come at once) - those of one team together -, or (None, 0).
    `s["his_assassins"]`: enemy -> how many she knows of (aims.Unseen); `s["teams"]`: place -> team."""
    number, most = {}, (None, 0)
    unseen = s.get("his_assassins") or {}
    his = {enemy: he.all for enemy, he in unseen.items() if enemy in s["keeps"] and he.all > 0}
    for enemy, men in his.items():
        team = s["teams"][enemy]
        number[team] = number.get(team, 0) + men
    for enemy in sorted(his, key=lambda e: (-his[e], e)):
        together = number[s["teams"][enemy]]
        if together > most[1]:
            most = enemy, together
    return most


def who_can_come(s, enemy):
    """The enemies of his team of whose assassins she knows, he among them."""
    unseen, teams = s.get("his_assassins") or {}, s["teams"]
    return sorted(e for e, he in unseen.items() if he.all > 0 and teams[e] == teams[enemy])


def shooters_at_home(s):
    """The kinds of her shooters at home, one for each."""
    shoot = [kind for kind in s["home_kinds"] if kind in cover.REACH]
    return tuple(sorted(kind for kind in shoot for _ in range(s["home_kinds"][kind])))


def at_risk(s):
    """The gold assassins put at risk at her lord as he stands there now: all she has (`s["stake"]`), as often as so many come that he
    falls. Any number from one to all who can come is as likely as the other, as in wanted()."""
    lord, (_enemy, number) = s.get("own_lord"), can_come(s)
    if lord is None or not number:
        return 0.0
    needed = takes(s["home_kinds"].get(SWORDSMAN, 0), shooters_at_home(s), max(1, lord[1]))
    if needed is None:
        return 0.0
    return s.get("stake", 0) * max(0, number + 1 - needed) / number


def wanted(s):
    """(the enemy they are for, how many assassins can come, how many swordsmen beside her lord make that too few) - or None when
    he needs none. `s["own_lord"]`: the tile her lord stands on and his health; `s["home_kinds"]`: her shooters. `s["stake"]`: the
    gold all she has is worth. Somewhere between none and `number` will come, and each guard makes one of these cases a harmless
    one: he is worth what she has divided by that number, and costs COSTS."""
    lord, (enemy, number) = s.get("own_lord"), can_come(s)
    if lord is None or not number or s.get("stake", math.inf) < number * COSTS:
        return None
    shooters, health = shooters_at_home(s), max(1, lord[1])

    def enough(men):
        needed = takes(men, shooters, health)
        return needed is None or needed > number

    if enough(0):
        return None
    low, high = 0, 1
    while not enough(high):
        low, high = high, 2 * high
    while high - low > 1:
        middle = math.floor((low + high) / 2)
        low, high = (low, middle) if enough(middle) else (middle, high)
    return enemy, number, high
