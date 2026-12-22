"""Start SamurAI in the vanilla game and let her play.

Daniel 22.12.2026: "ein kleiner test im spiel ob ich selbstaendig ohne deine hilfe die samurai starten kann und sie kann
schon selbstaendig spiele und ich kann gegen sie spielen".

    py -3.11 ai/run.py             starts the game if it is not running, then plays every skirmish she is chosen in
    py -3.11 ai/run.py --attach    never starts the game
    py -3.11 ai/run.py --slot 2    she already holds place 2 of the running match (for probes)

How she plays: the eye in the game (ai/eye) writes a view every game tick. For each view the brain (ai/brain/growth.py)
names the next building or nothing, and the hands (ai/hands/hands.py) send the command through the bridge. A build counts
only when the eye shows it; until then no second order goes out.

She sleeps until Windows reports a change in the game's folder or the game ends. There is no clock in here.

An order the eye does not confirm in time counts as failed, and she takes the next place. How long that is, is a time
limit and so Daniel's decision: src/selfaware/limits.py, BUILD_ORDER_TICKS. Without that entry an order stays open.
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
KEEP = "BT_STONEKEEP"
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
        first = self.last is None
        if first or view["tick"] < self.last["tick"] or view.get("map") != self.last.get("map"):
            self.new_match()
            self.say("Gefecht auf der Karte „%s“ (Takt %d)." % (view.get("map"), view["tick"]))
            if self.fixed_slot is not None:
                self.slot = self.fixed_slot
                self.hands = hands.Hands(self.send, self.slot)
                self.say("SamurAI spielt Platz %d (vorgegeben, schon übernommen)." % self.slot)
        self.last = view
        if self.slot is None:
            return self.find_place(view)
        if not self.ready(view):
            return None
        return self.play(view)

    def find_place(self, view):
        players = {p["slot"]: p for p in view["players"]}
        if self.taking is not None:
            if players[self.taking]["ai_type"] == 0:
                self.slot = self.taking
                self.say("Platz %d übernommen (im Spiel bestätigt)." % self.slot)
            return None
        mine = [slot for slot, p in players.items() if p["ai_type"] == SAMURAI]
        if not mine:
            self.once("In diesem Gefecht ist SamurAI nicht als Gegner gewählt. Sie schaut nur zu.")
            return None
        self.taking = mine[0]
        self.hands = hands.Hands(self.send, self.taking)
        self.say("SamurAI sitzt auf Platz %d und übernimmt ihn." % self.taking)
        self.hands.take_over()
        return "take over"

    def ready(self, view):
        """Her keep, the trees and the building costs, asked once per match."""
        if self.home is None:
            keeps = self.hands.where(self.table[KEEP]["laufzeit"])
            if not keeps:
                self.once("SamurAI hat noch keinen Bergfried und baut noch nicht.")
                return False
            self.home = keeps[0][1:]
            self.say("Ihr Bergfried steht bei (%d,%d)." % self.home)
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
        code = growth.next_build(s, self.cost)
        if code is None or code in self.no_place:
            return None
        around = self.home
        if code == growth.HUT:
            around = hands.nearest(self.trees, self.home) or self.home
        place = self.hands.place(self.table[code], around, self.bad)
        if place is None:
            self.no_place.add(code)
            self.say(
                "Takt %d: Das Spiel bietet keinen freien Platz für %s." % (tick, self.name(code))
            )
            return None
        self.hands.build(self.table[code], place)
        self.order = {"code": code, "place": place, "tick": tick, "before": view}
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
        return 1
    say("SamurAI startet (Spielordner %s)." % base)
    pid, proc = check.game_process(base)
    if not proc and "--attach" not in argv:
        say("Das Spiel läuft noch nicht. Ich starte es.")
        # A fresh game runs whatever command it finds in the bridge's file. On 23.12.2026 that was the "beenden" of the
        # session before: the game closed itself right after its start. tools/windows/spiel_starten.ps1 empties the file too.
        with io.open(os.path.join(bridge, "befehl.json"), "w", encoding="ascii") as f:
            f.write("{}")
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
        os.makedirs(os.path.join(bridge, "abzug"), exist_ok=True)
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
    while True:
        if not proc:
            pid, proc = check.game_process(base)
            if proc:
                say("Das Spiel läuft (Prozess %d)." % pid)
        handles = [change] + ([proc] if proc else [])
        arr = (check.H * len(handles))(*handles)
        woke = u32.MsgWaitForMultipleObjects(len(handles), arr, False, check.INFINITE, NO_MESSAGES)
        if woke == len(handles) - 1 and proc:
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
        except Exception as error:  # one bad view must not end her; the line says what happened
            say(
                "Takt %s: Fehler (%s: %s). SamurAI macht mit der nächsten Ansicht weiter."
                % (view.get("tick"), type(error).__name__, error)
            )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
