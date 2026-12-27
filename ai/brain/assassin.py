"""An assassin in numbers: what he costs, how fast he walks, how fast he tears a house down and what he can take.

strike.py leads them, aims.py reckons what they could go at next, wave.py and storm.py play it forward: all of them ask here."""

import importlib.util
import math
import os
from heapq import heapify, heapreplace


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


battle = _beside("battle")
wave = _beside("wave")
FIGHT = battle.numbers()

ASSASSIN, LORD = 73, 55  # source: ai/brain/situation.py, the unit table
# archers, crossbowmen, slingers and fire throwers, of both peoples and on horses. source: ai/brain/situation.py RANGE
SHOOTERS = (22, 23, 70, 74, 72, 76)

COSTS = 60  # source: shc-lexicon recruit_tables.json, gold at the mercenary post in the base game
FULL = FIGHT["health"][ASSASSIN]
GOLD = COSTS / FULL  # what a unit of their health is worth, in gold: what a new man costs

BLOW = 70  # source: shc-lexicon siege_values.json - what a blow of an assassin takes off a house
# Ticks between two blows. source: the hand test of 26.12.2026 (probe5_meuchelmoerder_handversuch.txt): a quarry of 300 stood at
# 230, 160, 90 and 20
ROUND = 93
PACE = 16  # source: the same test - ticks for a tile on the march: 43 tiles in 700
# The same for one who has never been sent at an enemy or a house since he was raised: he runs, wherever he is told to walk
# (situation.py, RALLYING). source: belege/2026-12-26_raubzug/tempo_je_feld.txt - 12.3 and 12.4 over 16,305 tiles, 16.1 on the march
RUN = 12.4
WINDING = 1.2  # source: the same test - 140 tiles off as the crow flies, they were on their way for 2,700 ticks
# Ticks for a tile as the crow flies, in his castle, too (laufzeit_in_der_burg.txt: 17 to 21)
WALK = PACE * WINDING
HITPOINTS = {
    **dict.fromkeys((1, 3, 4, 5, 6, 7, 30, 31, 32, 33), 100),
    **dict.fromkeys((8, 12, 13, 14, 15, 16, 17, 18, 19, 20, 22, 23, 26, 28, 34, 35), 300),
    **{9: 500, 11: 500, 24: 500, 25: 500, 36: 400, 37: 800, 38: 1200},
}  # source: shc-lexicon data/research/shc_wiki/buildings/*.json, "health" in the base game (DAT_BUILDING_HP)


def blows_for(house):
    """How many blows of an assassin a house still takes."""
    health = house.health or HITPOINTS.get(house.kind, 300)
    return math.ceil(health / BLOW)


def felled(arrivals, blows):
    """(in how many ticks a house falls that takes so many blows, how many of them each of these men brings) when they stand
    beside it after `arrivals` ticks."""
    line = [(at + ROUND, man) for man, at in enumerate(arrivals)]
    heapify(line)
    brought, tick = [0] * len(line), 0
    for _ in range(blows):
        tick, man = line[0]
        brought[man] += 1
        heapreplace(line, (tick + ROUND, man))
    return tick, brought


def steps_of(ticks):
    """How many steps played forward (wave.py) so many ticks are."""
    return math.ceil(ticks / wave.STEP)


def steps(blows):
    """How many of them so many blows of one man take."""
    return steps_of(blows * ROUND)
