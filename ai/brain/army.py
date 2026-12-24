"""SamurAI's army: whom to recruit, and what her fighters do.

Nothing here happens without a purpose (Daniel 12.11.2026: "Ohne Auftrag ist für mich das Schlimmste - es sollte immer
eine Begründung geben, selbst 'warten um für Push zu sammeln'"; 24.12.2026, watching her recruit swordsman after
swordsman: "die einheiten haben ja eine intention sonst dürfen sie nicht gebaut werden das ist schon seit monaten
beschlossen. Genauso auch alle bfehle und alle ausgaben"). She recruits only for a need that is open (needs): the guard
of her keep, and the host against one enemy - as many melee units as he has fighters. Every order carries its reason
(REASONS), also the one to stand at home: her shooters guard the keep, her melee units gather there for the host.

Both decide from the picture of situation.read. The council's rules, the first that fits:
  1. defend         enemy fighters at her keep              -> all melee units attack one of them
  2. help           enemy fighters at an ally's keep        -> half of the melee units go there and fight them
  3. march, assault late enough and strong enough           -> to the nearest enemy keep, then at its lord
                    (strong enough: as many melee units as that enemy has fighters, host_size)
     clash          enemy fighters near the host on its way -> the whole host at one of them
  4. guard          otherwise                               -> everybody at home
Whoever has no part in 1 to 3 guards at home; the ranged units always do.

An order is given once. A walking unit that gets its order again starts anew and never arrives (altbestand 3, L152), so
the council remembers each unit's last order and names a unit only when its order changes. For the same reason a target
is kept while it is a threat, also when another enemy has come nearer, and the units sent out stay the same ones: who is
recruited later guards at home. An order that could not be handed to the game is taken back with forget(), and the next
picture brings it again.

A unit that fought on its way does not walk on by itself (measured 24.12.2026, team probe 4: three monks stood for
thousands of ticks where a fight on the march had ended, and the host never came to its tile). So a unit that stands
with nothing to do, short of what it was sent for, gets its order again - once for the tile it stands at: where an
order has not moved a unit, the same order will not move it either.

An enemy her men were sent at and did not get to - an archer on a wall, a unit behind water: the game takes such an
order and nothing happens (hands.py, head) - goes out of her reckoning while he stands there: her men take the next
one, and he alone does not keep her at home.

A host that walks to one tile walks in single file, and where two such hosts met, one man fought one man at the head
of two columns (team probe 9, 24.12.2026, Daniel's picture of 22:42). So on its way the host goes together for the
enemy fighter nearest to its middle - the catalog's mil.stack_vs_arrows_spread_vs_fire: all on one target for melee.

She plays in a team (Daniel 24.12.2026: "nicht nur blind was macht sondern auch dynmisch auf die anderen
spieler/umgebung eingehe.t Natürlich auch in einem team arbeiten kann"): when fighters of an ally stand at an enemy's
keep, her host is for THAT enemy, and they count for being strong enough - she goes with him. Left to themselves, two
players of her kind only faced each other: each recruited for a host as big as the other's fighters and neither ever
had it (team probe 13, 24.12.2026: 89 recruits for the host, no march in 14000 ticks).

Her slaves have no part in the host (situation.py, RAIDERS). Their purpose is fire: when her host stands before the
enemy's castle, they go and attack his granary - a slave lights a building (the catalog's mil.burn_granary, Daniel
17.11.2026: "noch besser ist übrigens den kornspeicher anzuzünden"). Alone they do not get there: three slaves sent at a
granary from the start were seen 40 tiles before her keep and killed, nothing burnt (team probe 11, 24.12.2026; the
PC's notes say the same of the League: of 170 lone slaves 141 died). The game takes the order from any distance, and
they walk by themselves (the same probe: 114 tiles).

Rule 1 is the catalog's mil.lord_first (Daniel 24.11.2026: "die nummer 1 prio immer noc hder lord"): her lord stands at
her keep, and every melee unit she has comes to it, also the ones she had sent out.

To guard is to walk to a tile and stand there. On a place that is hers the game leaves her units where she sent them
(measured 24.12.2026, team probe 3, step 6), so nothing has to hold them.

A council belongs to one match as it stands. After a load or in a new match a new one is needed.

"altbestand" in the comments is DD-Berichte/SAI/belege/2026-12-24_team-partie/altbestand_fuer_team-partie.md.
"""

import math
import statistics

POST_TYPE = 8  # source: VillageStudio/lib/gebaeude.json, "laufzeit" of BT_MERCENARYPOST
ARAB_ARCHER, ARAB_SWORDSMAN = 70, 75  # source: altbestand 2, the unit table
PRICE = {ARAB_ARCHER: 75, ARAB_SWORDSMAN: 80}  # source: altbestand 2, vanilla gold
LORD = 55  # source: src/selfaware/execution/lordschutz.py line 21, type 55

GOLD_RESERVE = 200  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
GUARD_SIZE = 8  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
PEASANTS_KEPT = 2  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
WAVE = 5  # source: altbestand 2, the older controller recruited in waves of at most 5

NO_LORD_ATTACK_BEFORE = (
    9600  # source: Daniel 11.10.2026, src/selfaware/execution/lordschutz.py line 14 (BIS)
)
ATTACK_SIZE = 24  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide. Her 12 monks and 12 swordsmen;
# the start gold of 2000 pays for the guard and 15 swordsmen. The measured wins began with 33 to 43 men (altbestand 5)
STAGING = (
    25  # source: altbestand 5 (L115), the final assault that won began 25 tiles before the lord
)
ARRIVED = 8  # source: own choice SAI 24.12.2026, not measured - Daniel's to decide
QUEUE_STEP = 20  # source: the bridge's logik.lua, angriffSchlangeTick ("if not fertig and t - w.tick < 20 then return
# end"): an order for units that has gone out holds the next one in the bridge's queue back for at most 20 ticks. So an
# order at place n of that queue has gone into the game after n times that
CLASH = 24  # source: the PC's notes (Wissensregister S11, game command 70): a unit in the aggressive stance goes for an
# enemy within 24 tiles by itself. Not measured in vanilla - Daniel's to decide
BESIDE_KEEP = (
    3,
    13,
)  # source: measured 24.12.2026 (team probe 3, the way test around two keeps): the camp fire lies at +3,+10 to
# +3,+12 from a keep's place and is no destination; this is the first tile below it. Her hands still ask the game for
# the nearest tile it takes - a building may stand there later

MODES = ("guard", "defend", "help", "march", "clash", "assault")
REASONS = (
    "guard_home",  # her shooters: they guard her keep and her lord
    "gather_for_strike",  # her melee units at home: they gather for the host against the nearest enemy
    "host_at_the_enemy",  # her slaves: the host stands before his castle, they go and light his granary
    "threat_at_home",  # an enemy fighter stands at her keep
    "ally_threatened",  # on the way to an ally with enemies at his keep
    "threat_at_ally",  # arrived there: at the enemy
    "strong_enough",  # on the way to the nearest enemy keep
    "with_the_ally",  # on the way to the enemy keep an ally of hers attacks: together they are strong enough
    "enemy_on_the_way",  # enemy fighters near the host on its way: all at one of them
    "lord_not_seen",  # arrived there, but the list of units does not name its lord: on to the keep
    "lord_in_reach",  # arrived there: at the lord
)
AIM = {
    "guard": "at",
    "move": "to",
    "attack": "target",
    "burn": "building",
}  # which field of an order says where it leads


PURPOSES = (
    "keep_guard",  # archers who guard her keep and her lord
    "host",  # melee units for the host against one enemy
)  # what she recruits for; without one of them open nobody is recruited


def target(s):
    """The enemy her host is for: the one an ally of hers attacks - where most of the ally's fighters stand at an
    enemy's keep -, else the one whose keep is nearest to hers. None without an enemy or a home."""
    if not s["enemies"] or s["home"] is None:
        return None
    struck = {place: there for place, there in s.get("allies_at", {}).items() if there}
    if struck:
        return max(struck, key=lambda p: (struck[p], -p))
    return min(s["enemies"], key=lambda p: (distance(s["home"], s["keeps"][p]), p))


def host_size(s, enemy):
    """How many melee units the host against `enemy` needs: as many as he has fighters - she counts them as anybody
    can -, and never fewer than it takes to set off."""
    return max(ATTACK_SIZE, s["enemy_fighters"].get(enemy, 0))


def needs(s):
    """What she needs fighters for, the most urgent first: [{"purpose", "unit_type", "missing", "size", "against"}].
    `s` is the picture with the recruits the game took already counted as there: her archers in "units", her
    swordsmen on their way in "coming"."""
    found = []
    archers = s["units"].get(ARAB_ARCHER, 0)
    if archers < GUARD_SIZE:
        need = {"purpose": "keep_guard", "unit_type": ARAB_ARCHER, "size": GUARD_SIZE}
        found.append(dict(need, missing=GUARD_SIZE - archers, against=None))
    enemy = target(s)
    if enemy is not None:
        size = host_size(s, enemy)
        melee = len(s["army"]["melee"]) + s.get("coming", {}).get(ARAB_SWORDSMAN, 0)
        if melee < size:
            need = {"purpose": "host", "unit_type": ARAB_SWORDSMAN, "size": size}
            found.append(dict(need, missing=size - melee, against=enemy))
    return found


def recruit(s):
    """(unit type, how many, the need they are for) or None. Only for her most urgent open need: gold and peasants are
    not spent on a later one while it waits, and with no need open nobody is recruited."""
    if not s["buildings"].get(POST_TYPE):
        return None
    for need in needs(s):
        kind = need["unit_type"]
        affordable = (s["gold"] - GOLD_RESERVE) // PRICE[kind]
        number = min(WAVE, need["missing"], affordable, s["idle_peasants"] - PEASANTS_KEPT)
        return (kind, number, need) if number > 0 else None
    return None


def distance(a, b):
    """Chessboard distance, as ai/hands/hands.py counts it."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def beside(keep):
    return keep[0] + BESIDE_KEEP[0], keep[1] + BESIDE_KEEP[1]


def staging_tile(home, keep):
    """The tile STAGING tiles before `keep` on the straight line from `home`; home itself when it is nearer than that."""
    way = distance(home, keep)
    share = max(0, way - STAGING) / way if way else 0
    return tuple(round(a + (b - a) * share) for a, b in zip(home, keep, strict=True))


def centre(units, positions):
    """The middle of a group. The median: a few who fell behind do not hold the others back (altbestand 5, L116)."""
    return tuple(statistics.median(positions[nr][axis] for nr in units) for axis in (0, 1))


class Council:
    """What her fighters do, and what each was last told."""

    def __init__(self):
        self.mode = "guard"
        self.given = {}  # unit -> (verb, where or whom) of its last order
        self.stood = {}  # unit -> the tile it stood at when it last got an order
        self.party = (
            None  # the units sent out: {"goal": (mode, place), "units": [...], "arrived": bool}
        )
        self.prey = None  # the enemy fighter that is attacked now
        # enemy unit -> (the tick of her last order to attack it, that order's place in the bridge's queue)
        self.struck = {}
        self.out_of_reach = {}  # enemy fighters her men were sent at and did not get to -> the tile they stand at
        self.foe = None  # the enemy fighter her host fights on its way

    def decide(self, s):
        """The new orders for this picture. Without the list of units she changes nothing and forgets nothing."""
        if s["blind"] or s["home"] is None:
            return []
        melee, ranged, raiders = (s["army"][part] for part in ("melee", "ranged", "raiders"))
        mine = melee + ranged + raiders
        self.given = {nr: aim for nr, aim in self.given.items() if nr in mine}
        self.stood = {nr: tile for nr, tile in self.stood.items() if nr in self.given}
        self.mode, sent, task = self._task(s)
        rest = [nr for nr in melee if nr not in sent]
        waiting = "gather_for_strike" if target(s) is not None else "guard_home"
        plan = [
            (sent, task),
            (rest, self._order(s, "guard", beside(s["home"]), waiting, s["me"])),
            (ranged, self._order(s, "guard", s["home"], "guard_home", s["me"])),
        ]
        raid = self._raid(s)
        if raid:
            plan.append(raid)
        orders = []
        for units, order in plan:
            if not units:
                continue
            aim = (order["verb"], order[AIM[order["verb"]]])
            new = [nr for nr in units if self.given.get(nr) != aim or self._stalled(s, nr, aim)]
            if not new:
                continue
            self.given.update(dict.fromkeys(new, aim))
            self.stood.update({nr: s["positions"][nr] for nr in new})
            if order["verb"] == "attack":
                self.struck[order["target"]] = (s["tick"], 1)
            orders.append(dict(order, units=new))
        return orders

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
        """True for a unit that stands with nothing to do, short of what it was sent for, at another tile than the one
        at which it last got its order."""
        here = s["positions"][nr]
        if nr not in s["idle"] or here == self.stood.get(nr):
            return False
        verb, goal = aim
        return verb in ("attack", "burn") or distance(here, goal) > ARRIVED

    def forget(self, units):
        """These units did not get the order decide() named for them: the next picture names it again."""
        for nr in units:
            self.given.pop(nr, None)
            self.stood.pop(nr, None)

    def _task(self, s):
        """(mode, the units with a task, their order) - the first rule that fits. No units: everybody guards."""
        melee = s["army"]["melee"]
        self._weed(s)
        threats = {place: self._targets(s, found) for place, found in s["threats"].items()}
        threats = {place: found for place, found in threats.items() if found}
        if s["me"] in threats:
            self.party = None  # whoever was sent out comes back too
            target = self._prey(threats[s["me"]])
            return "defend", melee, self._order(s, "attack", target, "threat_at_home", s["me"])
        if threats:
            return self._help(s, threats)
        return self._campaign(s)

    def _targets(self, s, threats):
        """Whom she may attack: before Daniel's tick no enemy lord, also not one who comes to her."""
        early = s["tick"] < NO_LORD_ATTACK_BEFORE
        within = [u for u in threats if u["nr"] not in self.out_of_reach]
        return [u for u in within if not (early and u["type"] == LORD)]

    def _help(self, s, threats):
        helped = self.party["goal"][1] if self.party else None
        ally = min(threats, key=lambda p: (p != helped, distance(s["home"], s["keeps"][p]), p))
        melee = s["army"]["melee"]
        party = self._send(("help", ally), melee, melee[: math.ceil(len(melee) / 2)])
        if party is None:
            return "guard", [], None
        tile = beside(s["keeps"][ally])
        if not self._arrived(s, tile):
            return "help", party, self._order(s, "move", tile, "ally_threatened", ally)
        target = self._prey(threats[ally])
        return "help", party, self._order(s, "attack", target, "threat_at_ally", ally)

    def _campaign(self, s):
        """March and assault. The size of the host (host_size) counts for setting off; losses on the way do not turn
        her around. With 24 against the Snake's 74 fighters she would have set off in team probe 12 (24.12.2026)."""
        party = enemy = None
        if s["enemies"] and s["tick"] >= NO_LORD_ATTACK_BEFORE:
            enemy = self._goal(s)
            melee = s["army"]["melee"]
            if self._spent(s, ("march", enemy), melee):
                self.party = None
            with_her = s.get("allies_at", {}).get(enemy, 0)
            enough = len(melee) + with_her >= host_size(s, enemy)
            party = self._send(("march", enemy), melee, melee if enough else [])
        if party is None:
            self.party = None
            return "guard", [], None
        foe = self._foe(s, party)
        if foe is not None:
            return "clash", party, self._order(s, "attack", foe, "enemy_on_the_way", enemy)
        keep = s["keeps"][enemy]
        tile = staging_tile(s["home"], keep)
        if not self._arrived(s, tile):
            why = "with_the_ally" if s.get("allies_at", {}).get(enemy) else "strong_enough"
            return "march", party, self._order(s, "move", tile, why, enemy)
        lord = s["enemy_lords"].get(enemy)
        if lord is None:
            return "march", party, self._order(s, "move", beside(keep), "lord_not_seen", enemy)
        return "assault", party, self._order(s, "attack", lord, "lord_in_reach", enemy)

    def _raid(self, s):
        """Her slaves: (they, their order) or None. Once her host has come to its tile before the enemy's castle they
        attack his granary - nearest to her own keep first where he has several. Without a host there, without a
        granary of his in the list of buildings, or without slaves: nothing, they stand where they are."""
        slaves, party = s["army"]["raiders"], self.party
        if not slaves or not party or party["goal"][0] != "march" or not party["arrived"]:
            return None
        enemy = party["goal"][1]
        stores = s["stores"].get(enemy)
        if not stores:
            return None
        return slaves, self._order(s, "burn", stores[0], "host_at_the_enemy", enemy)

    def _foe(self, s, party):
        """The enemy fighter her host goes for on its way: the one it fights already while he is near, else the
        nearest to the middle of the host within CLASH tiles. None when nobody is that near - then it walks on."""
        here = centre(party, s["positions"])
        close = {
            nr: tile
            for nr, tile in s["hostile"].items()
            if distance(tile, here) <= CLASH and nr not in self.out_of_reach
        }
        if self.foe not in close:
            self.foe = min(close, key=lambda nr: (distance(close[nr], here), nr), default=None)
        return self.foe

    def _goal(self, s):
        """The enemy her host goes against: the one it has set off against while his keep stands - an ally who has
        left that keep again, or another enemy who has become the nearer one, does not turn a host around that is on
        its way -, else her target."""
        party = self.party
        if party and party["goal"][0] == "march" and party["goal"][1] in s["enemies"]:
            return party["goal"][1]
        return target(s)

    def _spent(self, s, goal, melee):
        """True when the party with this goal will not do what it was sent for and a whole new host stands beside what
        is left of it: it has not come to its tile, or everybody left of it stands with nothing to do. Else one man
        stuck on the way, or the last one left of a lost assault, would keep all the others at home for good."""
        if not self.party or self.party["goal"] != goal:
            return False
        alive = [nr for nr in self.party["units"] if nr in melee]
        if len(melee) - len(alive) < host_size(s, goal[1]):
            return False
        return not self.party["arrived"] or all(nr in s["idle"] for nr in alive)

    def _send(self, goal, melee, fresh):
        """The living units of the party with this goal, or `fresh` ones as a new party. None when there is nobody."""
        if self.party and self.party["goal"] == goal:
            alive = [nr for nr in self.party["units"] if nr in melee]
            if alive:
                self.party["units"] = alive
                return alive
        self.party = {"goal": goal, "units": fresh, "arrived": False} if fresh else None
        return fresh or None

    def _arrived(self, s, tile):
        """Whether the party has been at the tile. It stays true: fighting leads the party away from there again."""
        here = centre(self.party["units"], s["positions"])
        self.party["arrived"] = self.party["arrived"] or distance(here, tile) <= ARRIVED
        return self.party["arrived"]

    def _prey(self, threats):
        """The threat attacked already, while it is one; else the nearest to the keep."""
        if self.prey not in [u["nr"] for u in threats]:
            self.prey = threats[0]["nr"]
        return self.prey

    def _order(self, s, verb, aim, reason, place):
        """An order without its units; `because` holds the numbers it rests on, for the record of the match."""
        because = {
            "reason": reason,
            "tick": s["tick"],
            "place": place,
            "melee": len(s["army"]["melee"]),
            "ranged": len(s["army"]["ranged"]),
            "threats": len(s["threats"].get(place, ())),
            "allies": s.get("allies_at", {}).get(place, 0),
        }
        return {"verb": verb, AIM[verb]: aim, "because": because}
