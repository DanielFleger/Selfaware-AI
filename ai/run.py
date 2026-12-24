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

She writes down every match (Daniel 24.12.2026: "Sie sollte immer mitschreiben"): one record per match in
data/research/matches, English only - the game and its balance, the places, every decision with the numbers it rests
on, what the game answered and whether the eye confirmed it (ai/record/record.py). Her lines in this window stay
German; they are for Daniel to read.

What she does not do yet: military, market, defence, learning. A starter that is started in the middle of a match she
already took over only watches - the game no longer shows which place was hers.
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
    `journal` keeps the match's record (record.Journal); without one she plays the same and writes nothing down."""

    def __init__(
        self, send, table, read_file, say, names=None, order_ticks=None, slot=None, journal=None
    ):
        self.send, self.table, self.read_file, self.say = send, table, read_file, say
        self.names = names or {}
        self.order_ticks = order_ticks
        self.types = {name: table[name]["laufzeit"] for name in PLAN}
        self.fixed_slot = slot
        self.journal = journal
        self.last = None
        self.new_match()

    def new_match(self):
        self.slot = self.taking = self.hands = self.home = self.trees = self.order = None
        self.reach = hands.MAP_TILES
        self.stopped = self.costs_noted = False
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

    def closing(self):
        """The game has ended: the last line of the record of the match she was in."""
        if self.last is not None:
            self.note("event", self.last["tick"], name="game_closed")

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
            if self.journal is not None:
                self.journal.enter(view, self.places(view))
            if self.fixed_slot is not None:
                self.slot = self.fixed_slot
                self.hands = hands.Hands(self.send, self.slot)
                self.say("SamurAI spielt Platz %d (vorgegeben, schon übernommen)." % self.slot)
                self.note("event", view["tick"], name="place_given", place=self.slot)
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
            self.note("event", view["tick"], name="place_taken", place=self.slot)
            return None
        mine = sorted(slot for slot, p in players.items() if p["ai_type"] == SAMURAI)
        if not mine:
            if self.once(
                "In diesem Gefecht ist SamurAI nicht als Gegner gewählt. Sie schaut nur zu. (Wurde dieses Fenster "
                "mitten in einer Partie neu gestartet, spielt sie erst im nächsten Gefecht wieder.)"
            ):
                self.note("event", view["tick"], name="not_chosen")
            return None
        if len(mine) > 1:
            self.once(
                "In diesem Gefecht sitzen %d SamurAIs. Sie spielt nur Platz %d."
                % (len(mine), mine[0])
            )
        if self.taking is None:
            self.say("SamurAI sitzt auf Platz %d und übernimmt ihn." % mine[0])
            self.note("event", view["tick"], name="place_taking", place=mine[0])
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
                if self.once("SamurAI hat keinen Bergfried und baut nicht."):
                    self.note("event", view["tick"], name="no_keep", place=self.slot)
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
            self.note(
                "event",
                view["tick"],
                name="keep_found",
                place=self.slot,
                home=list(home),
                reach=self.reach,
            )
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
_kernel = []  # kernel32 with CreateFileW declared, made at the first read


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
    k32 = _kernel[0]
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


def game_description(base):
    """What tells this game and its balance from another one, for the header of a record."""
    from selfaware.game.ucp import instanzen

    entry = instanzen.eintrag()
    return record.describe_game(base, entry["name"], entry.get("mod"))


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
    )
    # as a partner: a look with shc beside her (pruefe, zustand) must not lock her out of the command channel
    atexit.register(shc.share_channel().freigeben)
    stale, written = read_eye(eye_file)
    # what lies in the file when she starts is not new: it can be the last view of an earlier game run. Everything the
    # eye writes from now on is new (mark) - also a view with the same tick, map and screen as this one
    seen = mark(stale, written) if stale and slot is None else None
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
            shc.empty_command_file()  # her last command must not run in the next game
            player.closing()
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
