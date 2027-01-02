"""Why somebody does what he does, where it leads, what comes next, and which function made him do it.

    causes = Causes(scene)
    causes.unit(nr)       {"does", "why", "aim", "waits", "then", "by"} of one unit
    causes.aim(nr)        what he goes to or works at: "t12" a tree, "b7" a building, "u5" a unit, (x, y) a tile, None nothing

Four sources, asked in this order:
    1. an order of SamurAI's brain, which carries its reason (ai/brain/army.py REASONS); the function is the rule in ai/brain
    2. what a computer lord recruited the soldier for (aiUnitBehaviourType of his record)
    3. the state the game holds him in (states.json); the function is the one of the game that moves his kind on
    4. nothing of it: a soldier of a person. The game does not keep why somebody has sent him, and this says so.

The sentences stand in ai/catalog (states.json why, status.json reasons and bands), the functions of the game in transitions.json,
and those of the brain are looked up in its source, so that the line is right after every change of it.
"""

import ast
import glob
import os
from functools import cached_property, lru_cache

try:
    from ai.eye import scene as scenes
except ImportError:  # loaded by its path, with this folder on the search path (eye_page.py)
    import scene as scenes

BRAIN = os.path.join(os.path.dirname(scenes.HERE), "brain")
MIND = os.path.join(os.path.dirname(scenes.HERE), "mind")
REASONS, BANDS = scenes.WORDS["reasons"], scenes.WORDS["bands"]
MOVES = scenes._load("transitions.json")
# states in which the game only picks the next one: what comes after them is told instead of them
PICKS = {name for name, told in scenes.STATES["names"].items() if told["body"] == "decides"}
MOST_NEXT = (
    4  # so many of the next steps are shown; a choice of this file, there is no rule behind it
)
STRIKES = (
    "attack",
)  # the verbs of an order that name a unit; the next ones name a building. source: ai/brain/army.py AIM
TEARS = ("burn", "raze")
UNTOLD = "Sein Besitzer hat ihn geschickt; warum, speichert das Spiel nicht."
NO_ORDER = "Kein Auftrag: In SamurAIs Plan kommt er gerade nicht vor."
NO_SENTENCE = "Auftrag von SamurAI, Grund „%s“; dafür gibt es noch keinen Satz."
SHOT_AT = "Er wird beschossen; dann wechselt der Lord am Bergfried den Platz."
# above this the lord looks for another place; a hit adds 200, every tick takes 1. source: the game, UpdateLord 0x0056C560 and
# processEntityDamageToUnit 0x00531920, read on 01.01.2027
UNDER_FIRE = 10
FREE = "free"  # stands where a reason would, for a fighter of SamurAI's who has no order


@lru_cache(maxsize=1)
def rules():
    """{reason of an order: [(file, function, line)]} - where in ai/brain, ai/mind, or ai/run.py it is given."""
    found = {}
    here = os.path.dirname(BRAIN)
    for path in (
        *sorted(glob.glob(os.path.join(BRAIN, "*.py"))),
        *sorted(glob.glob(os.path.join(MIND, "*.py"))),
        os.path.join(here, "run.py"),
    ):
        with open(path, encoding="utf-8") as file:
            tree = ast.parse(file.read())
        name = os.path.relpath(path, os.path.dirname(here)).replace(os.sep, "/")

        def walk(node, inside, name=name):
            for child in ast.iter_child_nodes(node):
                within = inside
                if isinstance(child, (ast.FunctionDef, ast.ClassDef)):
                    within = (*inside, child.name)
                # a string that only explains something is no order
                text = isinstance(child, ast.Constant) and child.value
                if inside and isinstance(text, str) and text in REASONS:
                    place = name, ".".join(inside), child.lineno
                    if place[:2] not in [one[:2] for one in found.get(text, ())]:
                        found.setdefault(text, []).append(place)
                walk(child, within)

        walk(tree, ())
    return found


@lru_cache(maxsize=None)
def follows(kind, state, deep=1):
    """The names of the states that can come after this one, by the function of the game that moves this kind of unit on."""
    kind_name = scenes.STATES["of_type"].get(str(kind))
    table = MOVES["next"].get(kind_name, {})
    found = []
    for name in table.get(state, ()):
        # "picks the next step" tells nobody anything: what it picks from
        for one in follows(kind, name, deep - 1) if name in PICKS and deep else (name,):
            if one != state and one not in PICKS and one not in found:
                found.append(one)
    return tuple(found)


def mover(kind, before=None, after=None):
    """[(function of the game, its address)] that can have put a unit of this kind from one state into another; without states the
    one that moves it on at every tick."""
    kind_name = scenes.STATES["of_type"].get(str(kind))
    own = MOVES["update"].get(kind_name)
    if after is None:
        return [tuple(own)] if own else []
    table = MOVES["next"].get(kind_name, {})
    if own and (after in table.get(before, ()) or after in table.get("*", ())):
        return [tuple(own)]
    others = list(MOVES["outside"].get(after, {}).items())
    return others or ([tuple(own)] if own else [])


class Causes:
    def __init__(self, scene):
        self.scene = scene

    @cached_property
    def _entries(self):
        """{tile of an entrance: building}"""
        rows = self.scene.buildings.rows(("buildingEntryX", "buildingEntryY"))
        return {(x, y): nr for nr, x, y in rows if (x, y) != (0, 0)}

    def at(self, tile):
        """What stands on a tile or has its entrance there: "b7", or the tile itself."""
        x, y = tile
        nr = self._entries.get((x, y)) or (
            self.scene.land.on("building", x, y) if self.scene.land else 0
        )
        return "b%d" % nr if nr else (x, y)

    def aim(self, nr):
        """What he goes to or works at."""
        get, owner = self.scene.units.get, self.scene.units.get(nr, "owner")
        order = self.scene.tasks.get(owner, {}).get(nr)
        if order and len(order) > 2:
            _, verb, aim = order
            if verb in STRIKES:
                return "u%d" % aim
            return "b%d" % aim if verb in TEARS else self.at(aim)
        kind, state = get(nr, "unitType"), get(nr, "state")
        if get(nr, "attackedUnitID") > 0:
            return "u%d" % get(nr, "attackedUnitID")
        if kind == scenes.WOODCUTTER and state in scenes.AT_THE_TREE:
            tree = get(nr, "workplaceBuildingTilePosition")
            if nr in self.scene.cutters.get(tree, ()):
                return "t%d" % tree
        if get(nr, "movementStatus") in scenes.WALKING:
            return self.at(self.scene.goal(nr))
        work = get(nr, "workplaceBuildingID_1")
        if scenes.GROUP.get(kind) == "worker" and work > 0:
            return "b%d" % work
        return None

    def reason(self, nr, kind, owner):
        """The reason of his order in SamurAI's brain, FREE for a fighter of hers without one, None for everybody else."""
        if owner not in self.scene.tasks or scenes.GROUP.get(kind) not in scenes.SENT:
            return None
        order = self.scene.tasks[owner].get(nr)
        return order[0] if order else FREE

    def unit(self, nr):
        """Everything about the why of one unit; the sentences are German, for the page."""
        get = self.scene.units.get
        kind, owner, state = get(nr, "unitType"), get(nr, "owner"), get(nr, "state")
        name, told = scenes.state_of(kind, state)
        his = why(kind, name, self.reason(nr, kind, owner), get(nr, "aiUnitBehaviourType"), owner)
        if name == "RETREATING_TO_KEEP" and get(nr, "underFireCounter") > UNDER_FIRE:
            his = dict(his, why=SHOT_AT)
        out = dict(his, does=told["de"], aim=self.aim(nr), waits=told.get("waits"))
        mind_info = self.scene.mind.get(owner)
        if mind_info:
            out["mind"] = mind_info
        hand_info = self.scene.hand.get(owner, {}).get(nr)
        if hand_info:
            out["hand"] = hand_info
        return out


@lru_cache(maxsize=None)
def why(kind, state, reason=None, band=0, owner=0):
    """{"why", "then", "by"} for a unit of this kind in this state, with this reason of an order, wanted for this by a computer lord."""
    told = scenes.STATES["names"].get(state, scenes.UNKNOWN)
    own = told.get("why_of", {}).get(scenes.STATES["of_type"].get(str(kind))) or told.get("why")
    game = [{"who": "game", "name": n, "at": at} for n, at in mover(kind)]
    after = [scenes.STATES["names"][n]["de"] for n in follows(kind, state)][:MOST_NEXT]
    if reason and reason != FREE:
        rule = REASONS.get(reason) or {"why": NO_SENTENCE % reason, "then": None}
        by = [
            {"who": "brain", "name": name, "file": file, "line": line, "rule": reason}
            for file, name, line in rules().get(reason, ())
        ]
        return {
            "why": rule["why"],
            "then": [rule["then"]] if rule["then"] else [],
            "by": by or game,
        }
    fighter = scenes.GROUP.get(kind) in scenes.SENT
    if fighter and str(band) in BANDS:
        rule = BANDS[str(band)]
        by = [{"who": "lord", "name": rule["by"], "at": rule["at"]}]
        # what he does this moment, where the state itself explains it, and what he is there for
        return {"why": " ".join(filter(None, (own, rule["why"]))), "then": after, "by": by + game}
    if reason == FREE:
        own = " ".join(filter(None, (own, NO_ORDER)))
    elif own is None and owner:
        own = UNTOLD
    return {"why": own, "then": after, "by": game}
