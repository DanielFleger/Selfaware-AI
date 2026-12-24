"""Start SamurAI and let her play.

Daniel 22.12.2026: "ein kleiner test im spiel ob ich selbstaendig ohne deine hilfe die samurai starten kann und sie kann
schon selbstaendig spiele und ich kann gegen sie spielen".

    py -3.11 ai/run.py                   starts the game if it is not running, then plays every skirmish she is chosen in
    py -3.11 ai/run.py --attach          never starts the game
    py -3.11 ai/run.py --slot 2          she plays place 2 of the match that runs or is loaded - also a place that
                                         another computer player or a human played before
    py -3.11 ai/run.py --instance NAME   another game than the base game (a name from VillageStudio/lib/instanzen.json)

Which game: --instance, else the instance in SHC_INSTANZ, else the base game "vanilla" (Daniel 20.12.2026: tests in the
base game). Before she starts or changes anything in a game she looks whether its bridge knows every command her hands
send and loads the eye; in a match she does not act when the eye and the game's own list disagree (#371).

Coming into a match (Daniel 24.12.2026: "es soll übernehmen können egal welches spiel geladne wird", #370): a fresh
match, a loaded one, one that ran before this window opened - always the same way. First the match's record: the game
marks a match with the second it was started and a saved game keeps that mark, so she finds the record of exactly this
match and goes on in it; without one she says so and starts from what stands. Then her place: the one named with
--slot, else the one that shows SamurAI, else the computer player's place the record names. Before she writes anything
she looks whether her keep stands in the game's own list. A computer place becomes hers by one write, its human entry.
A load takes that entry away; the eye in the game puts it back in the same tick, for the seat named in the bridge's
seats.txt - an order this program writes and holds open while it runs.

How she plays: the eye in the game (ai/eye) writes a view every game tick. For each view the brain (ai/brain/growth.py)
names the next building or nothing, and the hands (ai/hands/hands.py) send the command through the bridge. A build counts
only when the eye shows it; until then no second order goes out.

She sleeps until Windows reports a change in the game's folder or the game ends; this file sets no time of its own. Two
times from elsewhere act on her:
- the command channel (selfaware.game.ucp.shc, older code) gives up on an answer after its own cap. A command without an
  answer is not taken as an empty answer: she asks again at the next view. Only a wide place search that stays without
  an answer leaves that building out for the match, because asking again would run the same long search in the game.
- an order the eye does not confirm in time counts as failed, and she takes the next place. That limit is Daniel's
  decision: src/selfaware/limits.py, BUILD_ORDER_TICKS. Without that entry an order stays open.

She writes down every match (Daniel 24.12.2026: "Sie sollte immer mitschreiben"): one record per match in
data/research/matches, English only - the game and its balance, the places, every decision with the numbers it rests
on, what the game answered and whether the eye confirmed it (ai/record/record.py). As often as
src/selfaware/limits.py says (SNAPSHOT_TICKS, Daniel's to decide: at every tick she sees) she writes the list of every
unit and building of the map into a file next to the record - for the statistics, marked as all-knowing, and not looked
at for her play. Her lines in this window stay German; they are for Daniel to read.

What she does not do yet: military, market, defence, learning.
"""

import atexit
import ctypes
import datetime
import importlib.util
import io
import json
import os
import subprocess
import sys
import time
import uuid
from ctypes import wintypes

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
os.environ.setdefault("SHC_INSTANZ", "vanilla")
sys.path.insert(0, os.path.join(REPO, "src"))


def load(name, *parts):
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, *parts))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hands = load("samurai_hands", "ai", "hands", "hands.py")
growth = load("samurai_growth", "ai", "brain", "growth.py")
record = load("samurai_record", "ai", "record", "record.py")

MATCHES = os.path.join(REPO, "data", "research", "matches")  # one record per match (ai/record/record.py)
SAMURAI = 17  # source: measured 22.12.2026, probe 1 - the eye shows aiType 17 on the abbot's place, which is SamurAI's
HER_COMPUTER = SAMURAI - 1  # source: measured 24.12.2026 - the Rat read aiType 2 and computer player (currentAI) 1; hers by the same rule
SEATS = "seats.txt"  # next to the bridge; the same file ai/eye/eye.lua reads (SEATS there)
BACK_OFF = 2  # source: own choice SAI 24.12.2026, not measured - after each list of everything that could not be had she lets twice as many views pass before she asks again
GENERIC_WRITE = 0x40000000  # source: WinNT.h GENERIC_WRITE
SHARE_READ = 0x1  # source: WinNT.h FILE_SHARE_READ
CREATE_ALWAYS = 2  # source: fileapi.h CREATE_ALWAYS
MATCH_VIEW = 14  # source: selfaware.game.ucp.shc IN_PARTIE; the bridge's state showed view 14 in every probe match
KEEPS = (
    40,
    41,
    42,
)  # source: shc-lexicon building_types.json, the types of M_MAPPER_KEEP1, KEEP2 and KEEP3
PLAN = (growth.HUT, growth.GRANARY, growth.APPLE_FARM, growth.HOVEL)
NO_MESSAGES = (
    0  # source: WinUser.h, wake mask 0 - only the handles end the sleep, no window message
)
ALREADY_EXISTS = 183  # source: WinError.h ERROR_ALREADY_EXISTS
LOG = os.path.join(
    os.path.expanduser("~"), "Documents", "DD-Berichte", "SAI", "SAI_samurai_lauf.txt"
)


def building_table():
    """{code name: {"mapper", "b", "laufzeit", ...}} from VillageStudio's building table."""
    path = os.path.join(os.path.dirname(REPO), "VillageStudio", "lib", "gebaeude.json")
    table = json.load(io.open(path, encoding="utf-8"))["gebaeude"]
    return {v["laufzeitName"]: v for v in table.values() if v.get("laufzeitName")}


class Player:
    """SamurAI in the running game. step() takes one view of the eye; everything she does goes through `send`.

    Whenever she comes into a match - a fresh one, a loaded one, one that ran before her window opened - she goes the same
    way (Daniel 24.12.2026: "es soll übernehmen können egal welches spiel geladne wird"): find the match's record or begin
    one, which place is hers, whether her keep stands in the game's own list, make the place hers, take stock of what
    stands, play. Nothing is kept from the match before; what she knew of this match comes back from its record.

    `journal` keeps the match's record (record.Journal); without one she plays the same and writes nothing down.
    `since` is the second, by this computer's clock, from which she has been watching: a match that began later she has
    seen from its start (the game marks a match with the second it was started, the view's "seed").
    `snapshot_ticks` is how many ticks lie between two lists of every unit and building in the record; None: no list.
    `release` takes back the order her starter gave the eye in the game (which seat to keep hers); she calls it when
    she finds that she cannot play in this game."""

    def __init__(
        self,
        send,
        table,
        read_file,
        say,
        names=None,
        order_ticks=None,
        slot=None,
        journal=None,
        since=None,
        snapshot_ticks=None,
        release=None,
    ):
        self.send, self.table, self.read_file, self.say = send, table, read_file, say
        self.snapshot_ticks = snapshot_ticks
        self.release = release or (lambda: None)
        self.names = names or {}
        self.order_ticks = order_ticks
        self.types = {name: table[name]["laufzeit"] for name in PLAN}
        self.fixed_slot = slot
        self.journal = journal
        self.since = since
        self.met = {}  # the matches she came into while this program ran: mark -> the latest tick she saw there
        self.last = None
        self.outside = False
        self.new_match()

    def new_match(self):
        self.slot = self.how = self.hands = self.home = self.trees = self.order = None
        self.reach = hands.MAP_TILES
        self.stopped = self.watching = self.leaving = self.taking = self.sat = self.costs_noted = False
        self.came, self.memory, self.snapped = "fresh", [], None
        self.lists_failed = self.views_to_wait = 0
        self.cost, self.no_place, self.bad, self.told = {}, set(), set(), set()

    def name(self, code):
        """The game's German name; where the lexicon has none (it then hands back the code name), the building table's."""
        name = self.names.get(self.types[code], code)
        return self.table[code].get("name", code) if name.startswith("BT_") else name

    def once(self, text):
        """Say a line once per match. True when it was said now."""
        if text in self.told:
            return False
        self.told.add(text)
        self.say(text)
        return True

    def note(self, kind, tick, **fields):
        """One line into the match's record, if she keeps one."""
        if self.journal is not None:
            self.journal.note(kind, tick=tick, **fields)

    def places(self, view):
        """The places that hold a keep, as the record's header names them."""
        held = set()
        for key, number in view["buildings"].items():
            owner, kind = (int(part) for part in key.split(":"))
            if kind in KEEPS and number > 0:
                held.add(owner)
        return [
            {
                "place": p["slot"],
                "ai_type": p["ai_type"],
                "population": p["population"],
                "housing": p["housing"],
            }
            for p in view["players"]
            if p["slot"] in held
        ]

    def her(self, view):
        """Her place as this view shows it, or None."""
        return ([p for p in view["players"] if p["slot"] == self.slot] or [None])[0]

    def closing(self):
        """The game has ended: the last line of the record of the match she was in, and the end of its snapshots."""
        if self.last is not None:
            self.note("event", self.last["tick"], name="game_closed")
        if self.journal is not None:
            self.journal.close()

    def step(self, view):
        # Only a view from a running match counts. The eye also writes when the tick counter moves in the lobby or a menu
        # (measured 23.12.2026, probe 3: a view with tick 419798 while the lobby was open - she sent the take-over there).
        if "view" not in view:
            self.once(
                "Das Auge im Spiel nennt den Bildschirm nicht (älterer Stand von eye.lua). SamurAI spielt erst, wenn das "
                "Spiel mit dem neuen Auge neu gestartet ist."
            )
            return None
        if view["view"] != MATCH_VIEW:
            if self.last is not None and not self.outside:
                self.note("event", self.last["tick"], name="match_left")
            self.outside = True
            return None
        if self.came_in(view):
            self.enter(view, self.load_seen(view))
        self.outside = False
        self.last = view
        self.met[view.get("seed")] = view["tick"]
        if self.leaving:
            self.let_go(view)
        if self.stopped or self.watching:
            return None
        if self.slot is None and not self.find_place(view):
            return None
        # nothing is asked of a game and nothing written into it for a place that is nobody's, and nothing is written
        # before her keep is found in the game's own list
        if not (self.fits(view) and self.located(view)):
            return None
        sat = self.sat
        if not (self.seated(view) and sat and self.supplied(view)):
            return None  # the view that shows the place as hers ends with that: she takes stock and plays from the next
        built = self.play(view)
        self.snapshot(view)
        return built

    def snapshot(self, view):
        """Beside the record: every unit and every building of the map as the game holds them now - once when she has
        come into a match, then whenever the set number of ticks has passed (limits.SNAPSHOT_TICKS, Daniel's to set;
        without that entry she takes none). She does not look at these lists for her play: they hold what no player sees.
        A list that cannot be had (no answer, or a table she cannot read) is not asked for again at the next view: an
        unanswered command holds her up for as long as the command channel waits. She lets views pass first - twice as
        many after every further failure."""
        tick = view["tick"]
        if self.journal is None or self.snapshot_ticks is None:
            return
        if self.views_to_wait > 0:
            self.views_to_wait -= 1
            return
        if self.snapped is not None and tick - self.snapped < self.snapshot_ticks:
            return
        self.snapped = tick
        try:
            units, buildings = self.hands.everything(self.read_file, self.home)
            taken, units = record.tables.table(units, record.tables.UNIT_COLUMNS)
            buildings = record.tables.table(buildings, record.tables.BUILDING_COLUMNS)[1]
        except (hands.NoAnswer, ValueError):
            self.lists_failed += 1
            self.views_to_wait = BACK_OFF**self.lists_failed
            raise
        self.lists_failed = 0
        at = tick if taken is None else taken
        self.note("snapshot", at, all_knowing=True, units=units, buildings=buildings)

    def came_in(self, view):
        """True when this view is her first of a match - or of the match as a load left it."""
        last = self.last
        if last is None or self.outside:
            return True
        if view.get("seed") != last.get("seed") or view.get("map") != last.get("map"):
            return True  # another match
        return self.load_seen(view)

    def load_seen(self, view):
        """True when this view shows that the match she last saw was loaded since: it stands at an earlier tick, or -
        she sat - her seat was gone, which only a load does: either the eye has put it back in that very tick (its
        count went up), or the place reads as the computer player's again. False says nothing: on a human's place, or
        while the eye keeps no seat for her, a load to a later tick leaves no sign."""
        last = self.last
        if last is None or view.get("seed") != last.get("seed") or view.get("map") != last.get("map"):
            return False
        if view["tick"] < last["tick"]:
            return True
        if not self.sat:
            return False
        if view.get("seats_kept", 0) != last.get("seats_kept", 0):
            return True
        return hands.seat(self.her(view) or {}) == "computer"

    def enter(self, view, loaded=False):
        """She comes into a match. Whatever she knew of the one before is dropped, and the record is settled first: the
        one that tells of this very match, found by the mark the game gives a match, or a new one.
        self.came says how she came: "fresh" (she sees the match from its start), "unrecorded" (it was under way and she
        has no record of it), "resumed" (she has its record) or "loaded" (she has its record, and the match stood further
        once than it does now, or she has seen the load: `loaded`). Which part of the record the match goes on from she
        reckons here, once, and writes it down (record.coming_back)."""
        seed, tick = view.get("seed"), view["tick"]
        before = self.met.get(seed)
        self.new_match()
        self.say("Gefecht auf der Karte „%s“ (Takt %d)." % (view.get("map"), tick))
        found = self.journal.find(seed, view.get("map")) if self.journal is not None else None
        if found:
            path, lines = found
            try:  # everything is reckoned from the record before a line is added to it
                parent, memory, went_back = record.coming_back(lines, tick, loaded, before)
                halted = record.stopped(lines)
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                found = None
                self.say(
                    "Die Aufzeichnung dieser Partie kann ich nicht lesen (%s: %s). Ich beginne eine neue."
                    % (type(error).__name__, error)
                )
        if found:
            self.came, self.memory = ("loaded" if went_back or loaded else "resumed"), memory
            self.journal.resume(path, lines, tick, parent)
            if halted:
                self.stopped = True
                self.say(
                    "HALT aus der Aufzeichnung: In diesem Gefecht ging ein Bauauftrag ohne SamurAIs Absender ins Spiel. "
                    "Sie sendet hier weiter nichts."
                )
            return
        from_start = self.since is None or (seed is not None and seed >= self.since)
        self.came = "fresh" if before is None and from_start else "unrecorded"
        if self.journal is not None:
            self.journal.enter(view, self.places(view))

    def find_place(self, view):
        """Which place is hers: the one Daniel named when he started her, else the one that shows SamurAI, else the one
        the match's record names. True when she has one. A place she is not sure of is never guessed - she could build
        for the human's castle. For the same reason the record gives her back only a computer player's place: a human's
        place she plays only when Daniel names it, each time. The place that shows SamurAI goes before the record's: it
        is the one the eye in the game keeps hers (her starter's order "*:16"), so no other castle is silenced for her."""
        players = {p["slot"]: p for p in view["players"]}
        if any("human_entry" not in p for p in players.values()) or "seed" not in view:
            self.once(
                "Das Auge im Spiel nennt die Plätze nicht genau genug (älterer Stand von eye.lua). SamurAI spielt erst, "
                "wenn das Spiel mit dem neuen Auge neu gestartet ist."
            )
            return False
        mine = sorted(slot for slot, p in players.items() if p["ai_type"] == SAMURAI)
        noted = record.her_place(self.memory)
        if self.fixed_slot is not None:
            self.slot, self.how = self.fixed_slot, "told"
        elif mine:
            if len(mine) > 1:
                self.once(
                    "In diesem Gefecht sitzen %d SamurAIs. Sie spielt nur Platz %d."
                    % (len(mine), mine[0])
                )
            self.slot, self.how = mine[0], "shown"
        elif noted in players and hands.seat(players[noted]) in ("computer", "held"):
            self.slot, self.how = noted, "record"
        else:
            if self.once(
                "Ich finde meinen Platz in dieser Partie nicht. Sag mir den Platz, dann übernehme ich ihn. Bis dahin "
                "schaue ich nur zu."
            ):
                self.note("event", view["tick"], name="place_unknown")
            return False
        self.hands = hands.Hands(self.send, self.slot)
        return True

    def fits(self, view):
        """True when her place reads as a human's or a computer player's (hands.seat). A place that is neither is left
        alone: she says so once, writes nothing and only watches."""
        if hands.seat(self.her(view) or {}) is not None:
            return True
        if self.once(
            "Platz %d ist für das Spiel weder der Platz eines Menschen noch der eines Computerspielers. Ich schreibe "
            "nichts und schaue nur zu." % self.slot
        ):
            self.note("event", view["tick"], name="place_refused", place=self.slot, how=self.how)
        return False

    def seated(self, view):
        """Make her place hers; True once the eye shows it so.

        A computer place is hers when its human entry is 1: that one write silences the built-in computer player, and
        the place stays in the match (hands.seat). She sends the write at every view that shows the entry gone; after a
        load the eye in the game has usually put it back before she looks (ai/eye/eye.lua, keep_seats). A human's place
        needs no write."""
        tick = view["tick"]
        player = self.her(view) or {}
        reads = hands.seat(player)
        if reads == "computer":
            if not self.taking:
                self.taking = True
                self.say("SamurAI sitzt auf Platz %d und übernimmt ihn." % self.slot)
                self.note("event", tick, name="place_taking", place=self.slot, how=self.how)
            self.hands.take_over()
            return False
        if self.sat:
            return True
        self.sat = True
        goes_on = record.her_place(self.memory) == self.slot
        if self.came == "unrecorded":
            line = (
                "Zu dieser Partie habe ich keine Aufzeichnung. Ich übernehme Platz %d und fange mit dem an, was dasteht."
            )
        elif goes_on and self.came == "loaded" and reads == "held":
            line = "Diese Partie wurde geladen. Ich habe Platz %d wieder als besetzt eingetragen und spiele weiter."
        elif goes_on and self.came == "loaded":
            line = "Diese Partie wurde geladen. Ich spiele Platz %d weiter."
        elif goes_on:
            line = "Diese Partie kenne ich aus meiner Aufzeichnung. Ich spiele Platz %d weiter."
        elif reads == "human":
            line = "SamurAI spielt Platz %d. Dort sitzt kein Computerspieler; es war nichts umzustellen."
        else:
            line = "Platz %d übernommen (im Spiel bestätigt)."
        self.say(line % self.slot)
        self.note(
            "event",
            tick,
            name="place_taken",
            place=self.slot,
            how=self.how,
            human_entry=player["human_entry"],
            current_ai=player["current_ai"],
        )
        if self.came == "unrecorded":
            self.note("event", tick, name="no_record", place=self.slot)
        if goes_on:
            try:
                self.recall(self.memory)
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                self.order, self.bad, self.no_place = None, set(), set()
                self.say(
                    "Die Aufzeichnung dieser Partie kann ich nicht ganz lesen (%s: %s). Ich fange mit dem an, was "
                    "dasteht." % (type(error).__name__, error)
                )
        return True

    def recall(self, lines):
        """What the record tells her of the match as it stands now: the places that did not work, the buildings the map
        had no place for, and an order the eye had not confirmed yet - of the time she held THIS place. A record can tell
        of several places (she was started with one, later with another); what she decided for one says nothing about
        the other."""
        waiting, holding = None, None
        for line in lines:
            if line.get("name") == "place_taken":
                holding = line["place"]
            if line["kind"] not in ("decision", "outcome"):
                continue
            if holding != self.slot:
                continue
            spot = tuple(line["place"]) if line.get("place") else None
            if line["kind"] == "decision":
                if line["answer"] == "queued":
                    waiting = line
                elif line["answer"] == "refused":
                    self.bad.add(spot)
                elif line["answer"] in ("no_place", "no_answer") and line["wanted"] in self.types:
                    self.no_place.add(line["wanted"])
            elif line["kind"] == "outcome":
                if waiting and waiting["tick"] == line["order_tick"]:
                    waiting = None
                if line["result"] == "not_built":
                    self.bad.add(spot)
        if waiting and waiting["wanted"] in self.types:
            code = waiting["wanted"]
            count = waiting["because"]["have"].get(code, 0)
            before = {"buildings": {"%d:%d" % (self.slot, self.types[code]): count}}
            self.order = {
                "code": code,
                "place": tuple(waiting["place"]),
                "tick": waiting["tick"],
                "before": before,
            }

    def keep_types(self, view, slot=None):
        """The keep types the eye shows: for one place, or for anyone."""
        owners = {}
        for key, number in view["buildings"].items():
            owner, kind = (int(part) for part in key.split(":"))
            if kind in KEEPS and number > 0:
                owners.setdefault(kind, set()).add(owner)
        return sorted(kind for kind, who in owners.items() if slot is None or slot in who)

    def let_go(self, view):
        """She does not play in this game. The eye must keep no seat for her there any more, and a place it has already
        made hers goes back to its built-in computer player - else that castle would stand with nobody playing it. She
        comes here at every view until the eye shows the place as given back: the write can stay without an answer."""
        self.release()
        if hands.seat(self.her(view) or {}) != "held":
            self.leaving = False
            return
        self.hands.give_back()
        if self.once("Platz %d gebe ich dem eingebauten Computerspieler zurück." % self.slot):
            self.note("event", view["tick"], name="place_given_back", place=self.slot)

    def located(self, view):
        """Her keep and how far she may look for a place - asked once per match, and before she writes anything: the
        keep the eye shows has to stand in the game's own list. Where it does not, her addresses do not fit this game."""
        if self.home is None:
            mine = self.keep_types(view, self.slot)
            if not mine:
                if self.once("SamurAI hat keinen Bergfried und baut nicht."):
                    self.note("event", view["tick"], name="no_keep", place=self.slot)
                return False
            keeps = self.hands.where(mine[0])
            if not keeps:
                # the eye and the game's own list do not agree: her addresses do not fit this game (another program,
                # another balance). She must not act on a view she cannot trust.
                if self.once(
                    "Auge und Spiel widersprechen sich: Das Auge zeigt auf Platz %d einen Bergfried, die Liste des "
                    "Spiels nennt dort keinen. Ich spiele in diesem Spiel nicht." % self.slot
                ):
                    self.note("event", view["tick"], name="eye_mismatch", place=self.slot)
                self.watching = self.leaving = True
                self.let_go(view)
                return False
            home = keeps[0][2:]
            others = [
                b for kind in self.keep_types(view) for b in self.hands.where(kind, everyone=True)
            ]
            others = [b[2:] for b in others if b[1] != self.slot]
            if others:
                # no farther than the nearest other castle is away (own rule SAI 23.12.2026). Half that way was too
                # little: in probe 3 the castles stood 62 tiles apart and the next place for an apple farm lay 33 away.
                # Measured there: a search that checks 4374 places is answered within the channel's usual round trip.
                self.reach = max(hands.BRIDGE_RADIUS, min(hands.distance(home, o) for o in others))
            self.home = home
            self.say(
                "Ihr Bergfried steht bei (%d,%d). Sie sucht Bauplätze bis %d Felder weit."
                % (home + (self.reach,))
            )
            self.note(
                "event",
                view["tick"],
                name="keep_found",
                place=self.slot,
                home=list(home),
                reach=self.reach,
            )
        return True

    def supplied(self, view):
        """The trees of the map and what her buildings cost - asked once per match, when the place is hers."""
        if self.trees is None:
            self.trees = self.hands.tree_list(self.read_file)
            self.say("%d Bäume auf der Karte gelesen." % len(self.trees))
            self.note("event", view["tick"], name="trees_read", trees=len(self.trees))
        for code in PLAN:
            if code not in self.cost:
                cost = self.hands.cost(self.types[code])
                if cost is None:
                    self.once("Das Spiel nennt keine Baukosten für %s." % self.name(code))
                    return False
                self.cost[code] = cost
        if not self.costs_noted:
            self.costs_noted = True
            self.note("event", view["tick"], name="costs_read", costs=dict(self.cost))
        return True

    def decided(self, tick, code, numbers, around, place, answer):
        """Into the record: what her brain asked for, the numbers it looked at, where, and what the game answered."""
        self.note(
            "decision",
            tick,
            wanted=code,
            because=numbers,
            around=list(around),
            place=None if place is None else list(place),
            answer=answer,
        )

    def came_of(self, tick, order, result):
        """Into the record: whether the eye showed the building of an order."""
        self.note(
            "outcome",
            tick,
            order_tick=order["tick"],
            wanted=order["code"],
            place=list(order["place"]),
            result=result,
        )

    def play(self, view):
        tick = view["tick"]
        if not self.keep_types(view, self.slot):
            if self.once("SamurAIs Bergfried steht nicht mehr. Sie baut nicht weiter."):
                self.note("event", tick, name="keep_lost", place=self.slot)
            return None
        if self.order:
            o = self.order
            if hands.confirmed(o["before"], view, self.slot, self.types[o["code"]]):
                self.say(
                    "Takt %d: %s steht (bestätigt, Befehl war bei Takt %d)."
                    % (tick, self.name(o["code"]), o["tick"])
                )
                self.came_of(tick, o, "confirmed")
                self.order = None
            elif self.order_ticks is not None and tick - o["tick"] > self.order_ticks:
                self.say(
                    "Takt %d: %s bei (%d,%d) ist nicht entstanden. Nächster Platz."
                    % ((tick, self.name(o["code"])) + o["place"])
                )
                self.came_of(tick, o, "not_built")
                self.bad.add(o["place"])
                self.order = None
            else:
                return None
        s = growth.state(view, self.slot, self.types)
        code = growth.next_build(s, self.cost, self.no_place)
        if code is None:
            return None
        around = self.home
        if code == growth.HUT:
            around = hands.nearest(self.trees, self.home) or self.home
        try:
            place = self.hands.place(self.table[code], around, self.bad, self.reach)
        except hands.NoAnswer as error:
            if not error.wide:
                raise
            self.no_place.add(code)
            self.say(
                "Takt %d: Die weite Platzsuche für %s blieb ohne Antwort. Sie lässt %s in diesem Gefecht aus."
                % (tick, self.name(code), self.name(code))
            )
            self.decided(tick, code, s, around, None, "no_answer")
            return None
        if place is None:
            self.no_place.add(code)
            self.say(
                "Takt %d: Das Spiel bietet im Umkreis von %d Feldern keinen freien Platz für %s."
                % (tick, self.reach, self.name(code))
            )
            self.decided(tick, code, s, around, None, "no_place")
            return None
        # the order is noted before it is sent: if the channel fails after the game took the command, no second one goes out
        self.order = {"code": code, "place": place, "tick": tick, "before": view}
        try:
            taken = self.hands.build(self.table[code], place)
        except hands.NotStamped:
            self.stopped = True
            self.say(
                "Takt %d: HALT. Der Bauauftrag für %s ging ohne SamurAIs Absender ins Spiel und kann für einen anderen "
                "Spieler gelten. Sie sendet in diesem Gefecht nichts mehr."
                % (tick, self.name(code))
            )
            self.decided(tick, code, s, around, place, "not_stamped")
            self.note("event", tick, name="stopped", place=self.slot)
            return None
        if not taken:
            self.say(
                "Takt %d: Das Spiel hat den Bauauftrag für %s bei (%d,%d) nicht angenommen. Nächster Platz."
                % ((tick, self.name(code)) + place)
            )
            self.decided(tick, code, s, around, place, "refused")
            self.bad.add(place)
            self.order = None
            return None
        self.decided(tick, code, s, around, place, "queued")
        self.say(
            "Takt %d: baut %s bei (%d,%d). Holz %d, Bauern am Feuer %d, unbesetzte Arbeitsplätze %d, Bevölkerung %d von %d."
            % (
                tick,
                self.name(code),
                place[0],
                place[1],
                s["wood"],
                s["peasants"],
                s["open_jobs"],
                s["population"],
                s["housing"],
            )
        )
        return code


def only_one(name):
    """A named lock of Windows. None when another SamurAI already holds it - two of them would both build for her place."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    handle = k32.CreateMutexW(None, False, name)
    return None if ctypes.get_last_error() == ALREADY_EXISTS else handle


GENERIC_READ = 0x80000000  # source: WinNT.h GENERIC_READ
SHARE_ALL = 0x1 | 0x2 | 0x4  # source: WinNT.h FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE
OPEN_EXISTING = 3  # source: fileapi.h OPEN_EXISTING
_kernel = []  # kernel32 with CreateFileW declared, made at the first use


def kernel():
    if not _kernel:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        _kernel.append(k32)
    return _kernel[0]


def open_shared(path):
    """Open a file for reading without locking it against its writer.

    Python's own open() does not let another program remove or rename the file while it is open. The eye swaps its file
    in by exactly that (remove the old one, rename the side file), so a reader that held eye.json at that moment made the
    swap fail: the side file stayed, and in a menu - where the eye is not called again - that view was lost. Measured on
    the laptop on 23.12.2026: in the game at 19:29:36 with this starter attached, and outside the game with the real
    eye.lua (DD-Berichte/SAI/belege/2026-12-23_shc-befehle/auge_tausch_mit_leser.txt). Opened with FILE_SHARE_DELETE, the
    file can be swapped while this handle is open; the handle then still reads the view from before the swap."""
    if sys.platform != "win32":
        return io.open(path, "rb")
    import msvcrt

    k32 = kernel()
    handle = k32.CreateFileW(path, GENERIC_READ, SHARE_ALL, None, OPEN_EXISTING, 0, None)
    if handle in (None, ctypes.c_void_p(-1).value):  # WinBase.h INVALID_HANDLE_VALUE
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return io.open(msvcrt.open_osfhandle(handle, os.O_RDONLY), "rb")
    except Exception:
        k32.CloseHandle(handle)
        raise


def read_eye(path):
    """(view, written): the eye's view and the moment its file was written - the file's own time stamp in nanoseconds,
    taken from the very handle the view is read from. (None, None) while the eye is just swapping the file in."""
    try:
        with open_shared(path) as file:
            written = os.fstat(file.fileno()).st_mtime_ns
            return json.loads(file.read().decode("utf-8")), written
    except (OSError, ValueError):
        return None, None


def mark(view, written):
    """What tells one view of the eye from another: the moment its file was written, and its tick, map and screen.

    A view is new when the eye wrote its file again - also with the same tick, map and screen. That is a saved game
    loaded at the tick the last view stood at. Measured on the laptop on 23.12.2026 (pruefe_probelauf_laptop.txt, steps 8
    and 9): she had attached to a match held at tick 318, the save was loaded twice, the eye wrote tick 318 on the match
    screen again each time, and she took it for the view she already knew and said nothing. Tick, map and screen stay in
    the mark for a file system that keeps time too coarsely to tell two writes apart."""
    return (written, view["tick"], view.get("map"), view.get("view"))


def refresh_eye(bridge):
    """Put the repo's eye.lua next to the bridge if the one there differs. True when it was replaced. The game loads the
    file once, so this helps only before the game starts."""
    source = os.path.join(HERE, "eye", "eye.lua")
    target = os.path.join(bridge, "eye.lua")
    new = io.open(source, "rb").read()
    try:
        old = io.open(target, "rb").read()
    except OSError:
        old = None
    if old == new:
        return False
    with io.open(target, "wb") as f:
        f.write(new)
    return True


def say(text):
    line = "%s  %s" % (datetime.datetime.now().strftime("%d.%m.%Y %H:%M:%S"), text)
    print(line, flush=True)
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with io.open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def game_trouble(bridge):
    """What keeps her from playing in this game, as lines for Daniel; none when its bridge fits. Looked at before she
    starts or changes anything there (#371)."""
    try:
        with io.open(os.path.join(bridge, "logik.lua"), encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return [
            "In diesem Spielordner liegt keine Brücke (%s fehlt). Ich spiele hier nicht."
            % os.path.join(bridge, "logik.lua")
        ]
    lines = [
        "Dieses Spiel versteht den Befehl „%s“ nicht. Ich spiele hier nicht." % word
        for word in hands.unknown_commands(text)
    ]
    if not hands.loads_eye(text):
        lines.append(
            "Die Brücke dieses Spiels lädt das Auge nicht (ai/eye/install.py baut es ein). Ich spiele hier nicht."
        )
    return lines


def seat_order(slot):
    """Which seat the eye in the game keeps hers (ai/eye/eye.lua, keep_seats): the place Daniel named, whichever
    computer player sits there, else the first place of her own kind."""
    return "%d:*" % slot if slot is not None else "*:%d" % HER_COMPUTER


def hold_seats(bridge, slot):
    """Write the order for the eye and keep the file open for as long as this program runs; returns what to hand to
    release_seats (a list with the open file's number). Others may read the file, nobody else may write it: by that the
    eye tells an order of a starter that runs from one left over by a starter that was closed or died - Windows gives the
    file free when this program ends, however it ends. An order nobody holds is not followed, so no built-in computer
    player is silenced by an old file."""
    import msvcrt

    path = os.path.join(bridge, SEATS)
    k32 = kernel()
    access = GENERIC_READ | GENERIC_WRITE
    handle = k32.CreateFileW(path, access, SHARE_READ, None, CREATE_ALWAYS, 0, None)
    if handle in (None, ctypes.c_void_p(-1).value):  # WinBase.h INVALID_HANDLE_VALUE
        raise ctypes.WinError(ctypes.get_last_error())
    number = msvcrt.open_osfhandle(handle, 0)
    os.write(number, seat_order(slot).encode("ascii"))
    return [number]


def release_seats(held, bridge):
    """She is gone: the order ends. Safe to call twice - the file's number is taken out of `held` at the first call, so
    a second one cannot close whatever file got that number since."""
    if not held:
        return
    number = held.pop()
    for end in (lambda: os.close(number), lambda: os.remove(os.path.join(bridge, SEATS))):
        try:
            end()
        except OSError:
            pass


def game_description(base):
    """What tells this game and its balance from another one, for the header of a record."""
    from selfaware.game.ucp import instanzen

    return record.describe_game(base, instanzen.eintrag()["name"])


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc)


def new_id():
    return uuid.uuid4().hex


def commit():
    """The commit this starter runs from, or None when git does not say."""
    try:
        answer = subprocess.run(
            ["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True
        )
    except OSError:
        return None
    return answer.stdout.strip() or None


def main(argv):
    since = int(time.time())  # what the game marks a match with is this clock's second (Player, `since`)
    if "--instance" in argv:  # the tool reads the instance from here at every call
        os.environ["SHC_INSTANZ"] = argv[argv.index("--instance") + 1]
    from selfaware import limits
    from selfaware.game.ucp import shc

    check = load("start_check", "tools", "windows", "start_check.py")
    k32, u32 = check.k32, check.u32
    base = check.folder()
    bridge = os.path.join(base, "ucp", "villagestudio")
    eye_file = os.path.join(bridge, "eye.json")
    slot = int(argv[argv.index("--slot") + 1]) if "--slot" in argv else None
    lock = only_one(shc.starter_lock_name())
    if lock is None:
        say("SamurAI läuft für dieses Spiel schon. Dieses Fenster kann zu.")
        try:  # keep the window open so that the line can be read; without a keyboard there is nothing to keep open
            if sys.stdin and sys.stdin.isatty():
                input("Eingabetaste schließt dieses Fenster. ")
        except EOFError:
            pass
        return 1
    say("SamurAI startet (Spielordner %s)." % base)
    unfit = game_trouble(bridge)
    if unfit:
        for line in unfit:
            say(line)
        return 1
    # before the game is started: the eye keeps her seat from the first tick of the first match, also a loaded one
    try:
        held = hold_seats(bridge, slot)
    except OSError as error:
        held = []
        say(
            "Ich kann dem Auge im Spiel meinen Platz nicht nennen (%s). Nach einem Laden trage ich ihn selbst wieder "
            "ein; bis dahin spielt dort kurz der eingebaute Computerspieler." % error
        )
    atexit.register(release_seats, held, bridge)
    pid, proc = check.game_process(base)
    if not proc and "--attach" not in argv:
        say("Das Spiel läuft noch nicht. Ich starte es.")
        if refresh_eye(bridge):
            say("Das Auge im Spielordner war älter als dieser Stand. Ich habe es erneuert.")
        shc.start_process()  # the one start of the game: empties the bridge's command file, starts the exe
    try:
        names = load("eye_page", "ai", "eye", "eye_page.py").names()[1]
    except Exception as error:  # the lexicon is missing: she plays, the lines show code names
        say(
            "Die deutschen Gebäudenamen fehlen (%s). Es stehen die Namen aus dem Spielcode da."
            % error
        )
        names = {}

    def read_file(name):
        return io.open(os.path.join(bridge, "abzug", name), encoding="utf-8").read()

    os.makedirs(os.path.join(bridge, "abzug"), exist_ok=True)
    player = Player(
        shc.senden,
        building_table(),
        read_file,
        say,
        names,
        getattr(limits, "BUILD_ORDER_TICKS", None),
        slot,
        journal=record.Journal(MATCHES, game_description(base), utc_now, new_id, say, commit()),
        since=since,
        snapshot_ticks=getattr(limits, "SNAPSHOT_TICKS", None),
        release=lambda: release_seats(held, bridge),
    )
    # as a partner: a look with shc beside her (pruefe, zustand) must not lock her out of the command channel
    atexit.register(shc.share_channel().freigeben)
    stale, written = read_eye(eye_file)
    # what lies in the file when she starts is not new: it can be the last view of an earlier game run. Everything the
    # eye writes from now on is new (mark) - also a view with the same tick, map and screen as this one. That holds for
    # a place Daniel named too: on 24.12.2026 she took such a view for the running match when started with --slot, and
    # sent her take-over into a game that was just starting (SAI_2026-12-24_probe_uebernahme-neu.txt, step 11).
    seen = mark(stale, written) if stale else None
    change = k32.FindFirstChangeNotificationW(base, True, check.FILE_NOTIFY)
    if change in (None, check.BAD_HANDLE):
        say("Ich kann den Spielordner nicht beobachten (Fehler %d)." % ctypes.get_last_error())
        return 1
    if slot is None:
        say(
            "SamurAI wartet auf ein Gefecht, in dem sie als Gegner gewählt ist (letzter Kopf in der Auswahl)."
        )
    else:
        say("SamurAI wartet auf ein Gefecht und spielt dort Platz %d." % slot)
    trouble = None
    while True:
        if not proc:
            pid, proc = check.game_process(base)
            if proc:
                say("Das Spiel läuft (Prozess %d)." % pid)
        handles = [change] + ([proc] if proc else [])
        arr = (check.H * len(handles))(*handles)
        woke = u32.MsgWaitForMultipleObjects(len(handles), arr, False, check.INFINITE, NO_MESSAGES)
        if woke == len(handles) - 1 and proc:
            shc.empty_command_file()  # her last command must not run in the next game
            player.closing()
            release_seats(held, bridge)
            say("Das Spiel ist beendet. SamurAI hört auf.")
            return 0
        if not k32.FindNextChangeNotification(change):
            say(
                "Ich kann den Spielordner nicht mehr beobachten (Fehler %d)."
                % ctypes.get_last_error()
            )
            return 1
        view, written = read_eye(eye_file)
        if view is None or mark(view, written) == seen:
            continue
        seen = mark(view, written)
        try:
            player.step(view)
            trouble = None
        except Exception as error:  # one bad view must not end her; the same trouble is said once, not at every tick
            text = "%s: %s" % (type(error).__name__, error)
            if text != trouble:
                trouble = text
                say(
                    "Takt %s: Das ging nicht (%s). SamurAI versucht es mit den nächsten Ansichten wieder."
                    % (view.get("tick"), text)
                )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
