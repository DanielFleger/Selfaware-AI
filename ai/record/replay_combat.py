"""Ranged and melee pressure from the recorded garrison in an offline foot replay."""

import math
from collections import Counter
from dataclasses import dataclass

import stage

cover, ways = stage.roads.cover, stage.ways
battle = stage._load("brain", "battle")
volley = cover.volley
ASSASSIN = cover.ASSASSIN  # source: ai/brain/cover.py
ARROW, STONE, BOLT = 1500, 500, 8000  # source: shc-lexicon units.json, damage to type 73
PROJECTILES = {
    22: ARROW,
    23: BOLT,
    70: ARROW,
    72: STONE,
    74: ARROW,
}  # source: shc-lexicon unit_ranges.json, projectile types of the recorded shooters
KEEP_TARGET_HEIGHT = 32  # source: shc-lexicon melee_rules.json, processMeleeInitiation
MODES = ("fire", "arrows", "melee", "all")  # source: offline damage isolation scenarios


@dataclass
class Defender:
    kind: int
    tile: tuple
    health: int


def garrison(track, tick, team):
    """Positions and health from the save. Include lords, exclude workers and siege engines."""
    troops = battle.numbers()["melee"]
    return {
        nr: Defender(kind, tile, health)
        for nr, (_, owner, kind, tile, health, _) in track.at(tick).units.items()
        if owner and owner not in team and health > 0 and troops.get(kind, {}).get(ASSASSIN, 0)
    }


class ApproachCombat:
    """Fixed posts, immediate melee response, and hits paced by the measured ranged rates.

    The route continues during combat. Defenders can die and then stop attacking and spotting.
    Projectile travel and the game's reaction, movement and facing states are outside this model.
    """

    def __init__(self, scene, defenders, mode, arrow_phase):
        self.scene = scene
        self.guards = {
            nr: Defender(man.kind, man.tile, man.health) for nr, man in sorted(defenders.items())
        }
        self.mode = mode
        self.table = battle.numbers()["melee"]
        self.arrow_phase = arrow_phase
        self.charge = {}
        self.candidates = {}
        self.targets = {}
        self.losses = Counter()

    def _around(self, tile):
        if tile not in self.candidates:
            cell = ways.cell(tile)
            eyes, shooters, fighters = [], {}, {}
            for nr, guard in self.guards.items():
                spot = ways.cell(guard.tile)
                if self._spots(guard.tile, tile):
                    eyes.append(nr)
                kind = guard.kind
                if (
                    kind in PROJECTILES
                    and self.scene._reaches(spot, cell, kind)
                    and self.scene.lines.open(spot, cell)
                ):
                    shooters[nr] = math.ceil(math.dist(tile, guard.tile))
                if ways.apart(tile, guard.tile) <= cover.ARM:
                    height = abs(self.scene.lines.feet[cell] - self.scene.lines.feet[spot])
                    if height < cover.ABOVE and self._touch(tile, guard.tile):
                        fighters[nr] = height
            self.candidates[tile] = eyes, shooters, fighters
        return self.candidates[tile]

    @staticmethod
    def _spots(guard, tile):
        x, y = abs(guard[0] - tile[0]), abs(guard[1] - tile[1])
        return cover.distance(x, y) <= battle.HIDDEN[ASSASSIN]

    def _touch(self, start, end):
        if ways.apart(start, end) < cover.ARM:
            return True
        # A first strike over two tiles requires an intermediate tile of compatible height.
        height = self.scene.lines.feet[ways.cell(start)]
        return any(
            ways.on_map(tile)
            and ways.apart(tile, end) == 1
            and abs(self.scene.lines.feet[ways.cell(tile)] - height) < cover.ABOVE
            for tile in ((start[0] + dx, start[1] + dy) for dx, dy in ways.STEPS)
        )

    def _melee(self, active, contacts, hits):
        attackers = {}
        against = {}
        for nr, (_, _, fighters) in contacts.items():
            for guard, height in fighters.items():
                if self.guards[guard].health > 0:
                    attackers.setdefault(guard, {})[nr] = height
                    against.setdefault(nr, {})[guard] = height
        engaged = set()
        retaliation, next_targets = Counter(), {}
        for guard, choices in attackers.items():
            last = self.targets.get(guard)
            target = (
                last
                if choices.get(last, cover.ABOVE) < KEEP_TARGET_HEIGHT
                else min(
                    choices,
                    key=lambda nr: (ways.apart(self.guards[guard].tile, active[nr].tile), nr),
                )
            )
            next_targets[guard] = target
            engaged.add(target)
            hits.setdefault(target, []).append(
                ("melee", guard, self.table[self.guards[guard].kind][ASSASSIN])
            )
        for nr, choices in against.items():
            guard = min(
                choices, key=lambda who: (ways.apart(active[nr].tile, self.guards[who].tile), who)
            )
            retaliation[guard] += self.table[ASSASSIN][self.guards[guard].kind]
            engaged.add(nr)
        self.targets = next_targets
        return attackers, engaged, retaliation

    def _arrows(self, contacts, fighting, engaged, hits):
        targets = {}
        for nr, (eyes, shooters, _) in contacts.items():
            if any(self.guards[who].health > 0 for who in eyes):
                for guard, distance in shooters.items():
                    if guard not in fighting and self.guards[guard].health > 0:
                        targets.setdefault(guard, []).append((nr, distance))
        aimed = Counter()
        orders = {}
        for guard, choices in sorted(targets.items()):

            def score(choice):
                nr, distance = choice
                base = volley.EACH * distance + volley.MATE * aimed[nr]
                return (volley.HAND * base + volley.MORE if nr in engaged else base), nr

            best = min(choices, key=score)
            free = min((pair for pair in choices if not aimed[pair[0]]), key=score, default=best)
            nr, distance = free if score(free)[0] < volley.FREE * score(best)[0] else best
            aimed[nr] += 1
            orders[guard] = nr, distance
        for guard, (nr, distance) in orders.items():
            kind = self.guards[guard].kind
            threshold = PROJECTILES[kind]
            progress = self.charge.get(guard, self.arrow_phase * threshold)
            progress += volley.rate(kind, distance) * aimed[nr] ** -volley.FEWER
            if progress >= threshold:
                hits.setdefault(nr, []).append(("projectile", guard, threshold))
                progress -= threshold
            self.charge[guard] = progress

    def damage(self, active):
        contacts = {nr: self._around(walker.tile) for nr, walker in active.items()}
        hits = {}
        fighting, engaged, retaliation = {}, set(), {}
        if self.mode in ("melee", "all"):
            fighting, engaged, retaliation = self._melee(active, contacts, hits)
        if self.mode in ("arrows", "all"):
            self._arrows(contacts, fighting, engaged, hits)
        for guard, loss in retaliation.items():
            man = self.guards[guard]
            self.losses[guard] += min(man.health, loss)
            man.health = max(0, man.health - loss)
        return hits
