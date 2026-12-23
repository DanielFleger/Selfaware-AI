"""Start SamurAI in the vanilla game and let her play.

Daniel 22.12.2026: "ein kleiner test im spiel ob ich selbstaendig ohne deine hilfe die samurai starten kann und sie kann
schon selbstaendig spiele und ich kann gegen sie spielen".

    py -3.11 ai/run.py             starts the game if it is not running, then plays every skirmish she is chosen in
    py -3.11 ai/run.py --attach    never starts the game
    py -3.11 ai/run.py --slot 2    she already holds place 2 of the running match (for probes)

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

What she does not do yet: military, market, defence, learning. A starter that is started in the middle of a match she
already took over only watches - the game no longer shows which place was hers.
"""

import ctypes
import datetime
import importlib.util
import io
import json
import os
import sys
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

SAMURAI = 17  # source: measured 22.12.2026, probe 1 - the eye shows aiType 17 on the abbot's place, which is SamurAI's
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
    """SamurAI in the running game. step() takes one view of the eye; everything she does goes through `send`."""

    def __init__(self, send, table, read_file, say, names=None, order_ticks=None, slot=None):
        self.send, self.table, self.read_file, self.say = send, table, read_file, say
        self.names = names or {}
        self.order_ticks = order_ticks
        self.types = {name: table[name]["laufzeit"] for name in PLAN}
        self.fixed_slot = slot
        self.last = None
        self.new_match()

    def new_match(self):
        self.slot = self.taking = self.hands = self.home = self.trees = self.order = None
        self.reach = hands.MAP_TILES
        self.stopped = False
        self.cost, self.no_place, self.bad, self.told = {}, set(), set(), set()

    def name(self, code):
        """The game's German name; where the lexicon has none (it then hands back the code name), the building table's."""
        name = self.names.get(self.types[code], code)
        return self.table[code].get("name", code) if name.startswith("BT_") else name

    def once(self, text):
        if text not in self.told:
            self.told.add(text)
            self.say(text)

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
            return None
        first = self.last is None
        if first or view["tick"] < self.last["tick"] or view.get("map") != self.last.get("map"):
            self.new_match()
            self.say("Gefecht auf der Karte „%s“ (Takt %d)." % (view.get("map"), view["tick"]))
            if self.fixed_slot is not None:
                self.slot = self.fixed_slot
                self.hands = hands.Hands(self.send, self.slot)
                self.say("SamurAI spielt Platz %d (vorgegeben, schon übernommen)." % self.slot)
        self.last = view
        if self.stopped:
            return None
        if self.slot is None:
            return self.find_place(view)
        if not self.ready(view):
            return None
        return self.play(view)

    def find_place(self, view):
        """Take over the place that shows SamurAI. The writes are repeated at every view until the eye shows the place
        without a computer player; writing the same three values again changes nothing."""
        players = {p["slot"]: p for p in view["players"]}
        if self.taking is not None and players.get(self.taking, {}).get("ai_type") == 0:
            self.slot = self.taking
            self.say("Platz %d übernommen (im Spiel bestätigt)." % self.slot)
            return None
        mine = sorted(slot for slot, p in players.items() if p["ai_type"] == SAMURAI)
        if not mine:
            self.once(
                "In diesem Gefecht ist SamurAI nicht als Gegner gewählt. Sie schaut nur zu. (Wurde dieses Fenster "
                "mitten in einer Partie neu gestartet, spielt sie erst im nächsten Gefecht wieder.)"
            )
            return None
        if len(mine) > 1:
            self.once(
                "In diesem Gefecht sitzen %d SamurAIs. Sie spielt nur Platz %d."
                % (len(mine), mine[0])
            )
        if self.taking is None:
            self.say("SamurAI sitzt auf Platz %d und übernimmt ihn." % mine[0])
        self.taking = mine[0]
        self.hands = hands.Hands(self.send, self.taking)
        self.hands.take_over()
        return "take over"

    def keep_types(self, view, slot=None):
        """The keep types the eye shows: for one place, or for anyone."""
        owners = {}
        for key, number in view["buildings"].items():
            owner, kind = (int(part) for part in key.split(":"))
            if kind in KEEPS and number > 0:
                owners.setdefault(kind, set()).add(owner)
        return sorted(kind for kind, who in owners.items() if slot is None or slot in who)

    def ready(self, view):
        """Her keep, how far she may look for a place, the trees and the building costs - asked once per match."""
        if self.home is None:
            mine = self.keep_types(view, self.slot)
            if not mine:
                self.once("SamurAI hat keinen Bergfried und baut nicht.")
                return False
            keeps = self.hands.where(mine[0])
            if not keeps:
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
        if self.trees is None:
            self.trees = self.hands.tree_list(self.read_file)
            self.say("%d Bäume auf der Karte gelesen." % len(self.trees))
        for code in PLAN:
            if code not in self.cost:
                cost = self.hands.cost(self.types[code])
                if cost is None:
                    self.once("Das Spiel nennt keine Baukosten für %s." % self.name(code))
                    return False
                self.cost[code] = cost
        return True

    def play(self, view):
        tick = view["tick"]
        if not self.keep_types(view, self.slot):
            self.once("SamurAIs Bergfried steht nicht mehr. Sie baut nicht weiter.")
            return None
        if self.order:
            o = self.order
            if hands.confirmed(o["before"], view, self.slot, self.types[o["code"]]):
                self.say(
                    "Takt %d: %s steht (bestätigt, Befehl war bei Takt %d)."
                    % (tick, self.name(o["code"]), o["tick"])
                )
                self.order = None
            elif self.order_ticks is not None and tick - o["tick"] > self.order_ticks:
                self.say(
                    "Takt %d: %s bei (%d,%d) ist nicht entstanden. Nächster Platz."
                    % ((tick, self.name(o["code"])) + o["place"])
                )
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
            return None
        if place is None:
            self.no_place.add(code)
            self.say(
                "Takt %d: Das Spiel bietet im Umkreis von %d Feldern keinen freien Platz für %s."
                % (tick, self.reach, self.name(code))
            )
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
            return None
        if not taken:
            self.say(
                "Takt %d: Das Spiel hat den Bauauftrag für %s bei (%d,%d) nicht angenommen. Nächster Platz."
                % ((tick, self.name(code)) + place)
            )
            self.bad.add(place)
            self.order = None
            return None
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


def read_eye(path):
    """The eye's view, or None while the eye is just swapping the file in."""
    try:
        return json.load(io.open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def empty_commands(bridge):
    """A fresh game runs whatever command it finds in the bridge's file (the bridge's init.lua reads it once at load). On
    23.12.2026 that was the "beenden" of the session before: the game closed itself right after its start. So the file is
    emptied before she starts the game and when the game has ended; tools/windows/spiel_starten.ps1 empties it too."""
    with io.open(os.path.join(bridge, "befehl.json"), "w", encoding="ascii") as f:
        f.write("{}")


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


def main(argv):
    from selfaware import limits
    from selfaware.game.ucp import shc

    check = load("start_check", "tools", "windows", "start_check.py")
    k32, u32 = check.k32, check.u32
    base = check.folder()
    bridge = os.path.join(base, "ucp", "villagestudio")
    eye_file = os.path.join(bridge, "eye.json")
    slot = int(argv[argv.index("--slot") + 1]) if "--slot" in argv else None
    lock = only_one("SamurAI-" + os.environ["SHC_INSTANZ"])
    if lock is None:
        say("SamurAI läuft für dieses Spiel schon. Dieses Fenster kann zu.")
        try:  # keep the window open so that the line can be read; without a keyboard there is nothing to keep open
            if sys.stdin and sys.stdin.isatty():
                input("Eingabetaste schließt dieses Fenster. ")
        except EOFError:
            pass
        return 1
    say("SamurAI startet (Spielordner %s)." % base)
    pid, proc = check.game_process(base)
    if not proc and "--attach" not in argv:
        say("Das Spiel läuft noch nicht. Ich starte es.")
        empty_commands(bridge)
        if refresh_eye(bridge):
            say("Das Auge im Spielordner war älter als dieser Stand. Ich habe es erneuert.")
        os.startfile(os.path.join(base, check.EXE), arguments="--ucp-no-security", cwd=base)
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
    )
    stale = read_eye(eye_file)
    seen = (stale["tick"], stale.get("map")) if stale and slot is None else None
    change = k32.FindFirstChangeNotificationW(base, True, check.FILE_NOTIFY)
    if change in (None, check.BAD_HANDLE):
        say("Ich kann den Spielordner nicht beobachten (Fehler %d)." % ctypes.get_last_error())
        return 1
    say(
        "SamurAI wartet auf ein Gefecht, in dem sie als Gegner gewählt ist (letzter Kopf in der Auswahl)."
    )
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
            empty_commands(bridge)
            say("Das Spiel ist beendet. SamurAI hört auf.")
            return 0
        if not k32.FindNextChangeNotification(change):
            say(
                "Ich kann den Spielordner nicht mehr beobachten (Fehler %d)."
                % ctypes.get_last_error()
            )
            return 1
        view = read_eye(eye_file)
        if view is None or (view["tick"], view.get("map")) == seen:
            continue
        seen = (view["tick"], view.get("map"))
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
