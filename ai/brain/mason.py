"""When SamurAI's castle gets its ring of wall, moat and gate, and what of it she orders next.

ring.py knows where it runs and what is missing of it. Here is reckoned whether it is worth it - in gold, at every look anew: no
tick, no number of houses and no word in a file decides it.

  what it saves her   An army that comes finds her men, or it finds her castle. So gold for swordsmen lies ready all the time
                      (`walkers`, army.watch_need) - unless something holds the army up until her income pays for them: a low
                      wall held ten swordsmen for 2,800 ticks, a moat of three rows holds who can fill it for some 180 (HOLDS).
                      Assassins nobody sees, and they climb every wall: against them (`climbers`) gold stands beside her lord,
                      and what they tear down is worth what they cost at least, or nobody would send them. They cannot dig: a
                      moat all around stops them for good.
  how long            Gold that need not lie ready brings itself back once in PAYS_BACK ticks, as everywhere in her reckonings.
                      But only from the tick on which the ring is closed - a man digs 670 ticks at a tile of moat -, and only
                      until the last enemy has fallen, as her own strikes reckon it (lasts). So a ring pays against an enemy
                      who will stand for long, and against one who is about to fall it does not.
  what it costs       Stone and wood: what she has at the price it sells for, what she lacks at the price the market asks; and
                      the slaves who dig. Those who wait at home for a raid dig for nothing.

  the small ring      With her lord all she has is at stake, whoever comes for him: that counts in full as long as an enemy
                      stands, whether she has seen his men or not. And the ring around everything closes too late: 169 and 362 tiles of moat, against 100 and 101 around her keep alone (Green Haven, tick 1,000,
                      DD-Berichte/SAI/belege/2026-12-30_kleiner-ring/klein_dicht.txt). So the first ring goes around her keep and the
                      houses that stand in its way, no more. It saves her the guard of her lord, the gold that lies ready
                      against an army, and what is at stake with him, not the houses outside. Whoever sits at her fire is inside:
                      in the match she lost to a human player on 29.12.2026 assassins killed 204 of her workers, none of them more
                      than 11 tiles from her lord (DD-Berichte/SAI/belege/2026-12-30_sieben-wege/wo_gefallen.txt). It has to be begun
                      before anybody comes: with an enemy within 15 tiles the game takes no mark, and a hidden assassin is seen
                      at 20. So it is weighed against what she will have by then (at_stake), and its moat needs no low wall.

The low wall stands the moment it is ordered, and stops only who walks. The moat takes long, and stops everybody. Each is due by
itself, as long as it saves more than it costs. The gate and its drawbridge belong to both: without a gate they shut her own
people in. So do the eight tiles of moat beside the bridge: before they are dug one walks in past it, wall or no wall.

The gate lies where her enemies are nearest, not where their way is longest: her own men go out by it to every storm. At place 3 of
Green Haven they walk 62 tiles to the nearer enemy without a ring, 98 with the gate on his side and 321 with it on the far one
(DD-Berichte/SAI/belege/2026-12-27_ring-einbau/ring_trocken.txt, the houses and the ground of a probe match). Her woodcutters and
miners walk no tile more for it: the ring takes in the trees and the ore they go to (ring_arbeiter_*.txt, there).

Nothing here talks to the game: her starter (run.py) reads the map and hands the orders on. The game never says that it refused
one, so what stands is asked of the next map each time."""

import atexit
import importlib.util
import math
import os
import pickle
import statistics
import subprocess
import sys
import threading
from collections import namedtuple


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


ring = _beside("ring")
ways, cell = ring.ways, ring.cell

STONE, WOOD = "stone", "wood"
# So many tiles longer may the wall get for each field of stone or iron it takes in: 15 pieces of stone. All four around each keep of
# Green Haven came in for 32 to 40 tiles together (ring_trocken.txt); a mine outside stands still whenever the gate is shut.
WISH = 60  # source: own choice SAI 27.12.2026, not measured - Daniel's to decide
DIG = 670  # source: session WEG, 26.12.2026, trial 4 in the game - the ticks one man digs at a tile of moat, his ways between them in
# it: 56 people had 1,139 tiles after 13,563 ticks
# At a moat as short as the one around her keep it goes faster: the middle one of 25 moats around her granary, and who was raised for
# it came to his first tile so many ticks later. Not seen at a ring yet.
DIG_SMALL = 366  # source: DD-Berichte/SAI/belege/2026-12-30_sieben-wege/graben_tempo.txt
COMES = 424  # source: the same file
# Hard bound on obstacle-expansion iterations in `planned_close()`.
MAX_CLOSE_ITERS = 32
# For how many ticks each of them holds an army up. The wall: ten swordsmen had a hole in a low one after 2,800 and 3,000 ticks
# (source: session WEG, 26.12.2026, trials 3 and 4 in the game). The moat: four strokes of 48 ticks make a tile land again, and with
# four men at each its three rows hold them for 150 to 200 ticks, their steps in it (source: session WEG, 27.12.2026, read in the
# game's code, 0x005113F0 and 0x0055DA50 - not tried in the game).
HOLDS = {"wall": 2800, "moat": 180}
# So long after her ring has closed an assassin may still be inside who came in before: nobody sees him, and he walks 50 tiles in it.
INSIDE = 800  # source: own choice SAI 27.12.2026, not measured - Daniel's to decide
PAYS_BACK = 9600  # source: ai/brain/aims.py - so many ticks may gold take to come back
# So many looks in a row is a part ordered and missing still, with no enemy near, before she takes the game to refuse it: a dead body
# holds a drag up for 250 to 490 ticks (WEG's trials, notizen_bauregeln_des_spiels.md).
REFUSED = 4  # source: own choice SAI 27.12.2026
NEAR = 15  # source: the same notes - the game takes no wall with an enemy so near
# Ticks between two looks at the ground while something of the ring is due: a man needs 670 for a tile, and each look costs her a
# third of a second.
EVERY = 400  # source: own choice SAI 27.12.2026, not measured - Daniel's to decide
MONTH = 800  # source: shc-lexicon popularity_rules.json, calendar - as often she looks at a ring that is closed, or not worth it yet
ON_FOOT = 24  # source: ai/brain/ways.py - a spearman: somebody who walks and climbs nothing
# The ticks at which the lords fell in her recorded matches of 28. to 30.12.2026, one in each, and those who never did in one of 19,000
# ticks and more. source: belege/2026-12-30_partie-probe/wann_faellt_er.txt, "won" and "end"
FELL = (
    3969,
    4093,
    4116,
    5482,
    7843,
    8235,
    8727,
    9447,
    10432,
    12196,
    12499,
    13578,
    14089,
    15721,
    15846,
    16327,
    17341,
    20287,
    21755,
)  # source: the same file
FELL += (
    (math.inf,) * 4
)  # source: the same file - 20261228T213548Z, 20261229T124730Z, 20261229T124934Z, 20261229T234126Z
# What the ring around her keep takes before it is planned.
SMALL_STONE = 13  # source: belege/2026-12-30_sieben-wege/ring_anfang_vorher.txt - the gate and the walls no moat replaces, Green Haven
# What she had in houses and fighters at these ticks of her recorded matches, in gold, the middle one: what an enemy who comes later
# finds. Her workers are not in it, as they are not in what she has today (Player.stake). Until 30.12.2026 a ring was weighed against
# what she has today, so at the start of a match it never paid. The first row rests on 7 matches, the last on 5, the others on 8 to 33.
GREW = (
    (0, 525),
    (2000, 3940),
    (4000, 4920),
    (6000, 5192),
    (8000, 7058),
    (10000, 8500),
    (12000, 9360),
    (14000, 10895),
    (16000, 12575),
    (18000, 13915),
    (20000, 16010),
)  # source: belege/2026-12-30_sieben-wege/besitz_ohne_arbeiter.txt, 36 matches of 24. to 30.12.2026
# So many tiles lie between her keep and the small ring at least. 3 and 5 give the same line on Green Haven (klein_trocken.txt).
CLOSE = 3  # source: own choice SAI 30.12.2026

Threat = namedtuple(
    "Threat", "walkers climbers lasts income burnt torn lord tick", defaults=(0.0, 0.0, 0.0, None)
)
Threat.__doc__ = """What her castle has to fear, in gold. `walkers`: the price of the swordsmen she lacks against the army that takes
most of hers; `climbers`: that of those her lord lacks, and of the assassins who can come; `lasts`: the ticks until she reckons that
the last enemy has fallen (lasts); `income`: the gold that comes in for a tick; `burnt` and `torn`: the gold in houses a ring goes
around that raids cost her for a tick, by fire and by hand; `lord`: what is at stake with her lord, as far as a ring keeps
those off who can bring him down; `tick`: the tick it is now, None when what is at stake is not to grow (at_stake)."""

Work = namedtuple("Work", "lay keep lack men gain")
Work.__doc__ = """What is worth doing now. `lay`: the parts in the order she lays them; `keep`: what she does not sell for them, and `lack`: what
it is worth to buy for them, both {"stone": pieces, "wood": pieces}; `men`: how many slaves it is worth to have at the moat;
`gain`: the gold all of it brings beyond what it costs."""


def stood(tick):
    """How many ticks the lords who still stood at this tick of a recorded match stood after it, the middle one (FELL). None when
    none of them stood that long."""
    left = [fell - tick for fell in FELL if fell > tick]
    return statistics.median_low(left) if left else None


def stands(tick):
    """The same for those of them who fell in the end; 0 when none of them stood that long."""
    left = [fell - tick for fell in FELL if tick < fell < math.inf]
    return statistics.median_low(left) if left else 0.0


def lasts(looked_at, enemies, tick):
    """The ticks until the last of these enemies has fallen, as her own strikes reckon it: one lord after the other, and as many
    storms at each as his chance to live through one asks for. Endless when she knows no way to one of them. `looked_at`: the best
    she can do against each of them, and what those who are out already do (aims.Aims, looked_at and under_way): where these
    bring him down for sure nobody else adds anything, and that is not the same as no way. And no less than the lords of her
    recorded matches stood from this `tick` on (stood): before tick 3,000 her storms said 2,000 ticks and it took them 10,800, and
    with an enemy about to fall no ring was ever worth its slaves."""
    if not enemies:
        return 0.0
    total = 0.0
    for enemy in enemies:
        storms = [a for a in looked_at if a.enemy == enemy and a.what == "lord" and a.chance > 0]
        total += min(((a.waits + a.work) / a.chance for a in storms), default=math.inf)
    return max(total, stood(tick) or 0.0)


def rent(gold, ticks):
    """What it is worth to have so much gold at hand for so long: itself once more in PAYS_BACK ticks, and never more than that."""
    return gold * min(max(0.0, ticks), PAYS_BACK) / PAYS_BACK


def had(tick):
    """What she had at this tick of a recorded match (GREW), between two of its rows on the straight line."""
    for (low, less), (high, more) in zip(GREW, GREW[1:], strict=False):
        if tick <= high:
            return less + (more - less) * (max(tick, low) - low) / (high - low)
    return GREW[-1][1]


def at_stake(threat, start, end):
    """What is at stake with her lord on the average between these two ticks from now on: what is there today, and what comes to it
    until then. That her lord falls once without a ring is taken as certain here: she is to have one from the start of every match (the
    order of 30.12.2026), not as often as her records would say - in 36 matches he fell once, and there he had his men around him. And
    what the diggers would have brought at work is counted as it is today, not as it would have grown (aims.work_lost)."""
    if threat.tick is None or not threat.lord:
        return threat.lord
    looks = max(1, math.ceil((end - start) / MONTH))
    each = (end - start) / looks
    then = (had(threat.tick + start + each * (n + 1 / 2)) for n in range(looks))
    return threat.lord + sum(then) / looks - had(threat.tick)


def saves(threat, walkers=True, climbers=True, after=0):
    """The gold a ring saves her that holds up who comes on foot, who climbs, or both, from so many ticks on: the men she need not
    have at home, what raids cost her in houses, and what is at stake with her lord while closed. Slaves come on foot; who tears
    a house down by hand may have come over a wall."""
    whole = min(threat.lasts, PAYS_BACK)
    left = whole - after
    men = (threat.walkers if walkers else 0) + (threat.climbers if climbers else 0)
    houses = (threat.burnt if walkers or climbers else 0) + (threat.torn if climbers else 0)
    # they come at any time until the last enemy has fallen: whoever closes her ring in the middle of it is spared half of that
    lord = (
        at_stake(threat, after, whole) * left / whole
        if climbers and whole > 0 and left > 0
        else 0.0
    )
    return rent(men, left) + houses * max(0.0, left) + lord


def takes(parts):
    """The stone and the wood these parts take."""
    return {STONE: sum(part.stone for part in parts), WOOD: sum(part.wood for part in parts)}


def affordable(parts, has):
    """Those of these parts that what she has pays for. The price of each is kept back for it, so that a later one does not eat up
    the stone of the gate."""
    left, found = dict(has), []
    for part in parts:
        left[STONE] -= part.stone
        left[WOOD] -= part.wood
        if (left[STONE] >= 0 or not part.stone) and (left[WOOD] >= 0 or not part.wood):
            found.append(part)
    return found


def shuts_off(m, found, mates, foes):
    """Whether a mate of hers gets no more to an enemy he walks to now: across a pass a ring with one gate shuts him in, too."""

    def gets(land, mate, foe):
        return land.way(ON_FOOT, land.footing(mate, foe), land.footing(foe, mate)) is not None

    before, after = ring.opened(m), ring.opened(found.built, found.gate)
    walks = [(mate, foe) for mate in mates for foe in foes]
    return any(gets(before, *walk) and not gets(after, *walk) for walk in walks)


def crossed(found, rects):
    """Those of these houses, [(x, y, tiles a side)], on whose ground the ring would stand: the game takes no wall there."""
    return [r for r in rects if not ring.square(r[:2], r[2]).isdisjoint(found.taken)]


def planned_close(
    m,
    door,
    rects,
    me,
    team,
    foes,
    trees,
    gate,
    mates,
    *,
    max_iters=MAX_CLOSE_ITERS,
    rules=None,
):
    """The early small ring around her keep and only the houses that stand in its way.

    Compares a 1-row moat against `ring.WIDTH` and picks whichever closes sooner (`len(found.first)`).
    Uses bounded obstacle-expansion iterations (`max_iters`) and returns None if no valid ring fits
    or if it would shut a teammate off."""
    norm_rects = [tuple(r) for r in rects]
    best = None
    limit = max(1, int(max_iters))
    rules_kw = {"rules": rules} if rules is not None else {}
    for width in (1, ring.WIDTH):
        inside = []
        inside_set = set()
        found = None
        cut = []
        for _ in range(limit):
            found = ring.plan(
                m,
                door,
                inside,
                me,
                team,
                foes,
                trees,
                gate or "near",
                room=CLOSE,
                width=width,
                **rules_kw,
            )
            cut = crossed(found, norm_rects) if found and found.gate else []
            more = [r for r in cut if r not in inside_set]
            if not more:
                break
            inside.extend(more)
            inside_set.update(more)
        if not found or not found.gate or cut or shuts_off(m, found, mates, foes):
            continue
        if best is None or len(found.first) < len(best.first):
            best = found
    return best


def planned(m, door, rects, me, team, foes, trees, gate, mates, small=False, rules=None):
    """The ring for this ground, None when there is no room for one or when it would shut a mate of hers in. What the arguments are:
    ring.plan; `mates`: a tile at the keep of everybody on her side; `small`: plan the early small ring around her keep."""
    if small:
        return planned_close(m, door, rects, me, team, foes, trees, gate, mates, rules=rules)
    wishes = [tiles for _name, tiles in ring.deposits(m, door, me)]
    rules_kw = {"rules": rules} if rules is not None else {}
    found = ring.plan(
        m, door, rects, me, team, foes, trees, gate or "near", wishes, WISH, **rules_kw
    )
    return None if found and found.gate and shuts_off(m, found, mates, foes) else found


_PROCS_LOCK = threading.Lock()
_PROCS = set()
_THREAD_PROCS = {}
_BG_SUSPEND_LOCK = threading.Lock()
_BG_SUSPEND_COUNT = 0


def suspend_bg_planning():
    """Pause in-process background `ring` threads while `Player.step()` runs (no-op for `aside`)."""
    global _BG_SUSPEND_COUNT
    with _BG_SUSPEND_LOCK:
        _BG_SUSPEND_COUNT += 1
        if _BG_SUSPEND_COUNT == 1:
            ring._BG_GATE.clear()


def resume_bg_planning():
    """Resume any paused in-process background `ring` threads once `Player.step()` completes."""
    global _BG_SUSPEND_COUNT
    with _BG_SUSPEND_LOCK:
        if _BG_SUSPEND_COUNT > 0:
            _BG_SUSPEND_COUNT -= 1
            if _BG_SUSPEND_COUNT == 0:
                ring._BG_GATE.set()


def _terminate_proc(proc):
    if proc is not None and proc.poll() is None:
        try:
            proc.terminate()
        except OSError:
            pass


def _cleanup_procs():
    with _PROCS_LOCK:
        procs = list(_PROCS)
    for proc in procs:
        _terminate_proc(proc)


atexit.register(_cleanup_procs)


def _known():
    """Pickle looks a class up by the name of its module: ours were loaded by their path."""
    sys.modules.setdefault(ring.__name__, ring)
    sys.modules.setdefault(ring.ways.__name__, ring.ways)


def aside(*told):
    """planned(), worked out by a Python of its own (this file as a program). Only one thread of a Python reckons at a time: planned
    in a thread, four seconds of it made one look of hers last eighty and every file of her quick hand 135 ms instead of 3
    (belege/2026-12-25_eroeffnung/probe/probe29_starter.txt, belege/2026-12-27_klicken/gil_wartezeit.txt)."""
    _known()
    # Sanitize unpicklable `LiveRuleset` (`MappingProxyType` fields) to plain cost dict if passed!
    if len(told) >= 11 and told[10] is not None:
        told = (*told[:10], ring.picklable_rules_costs(told[10]), *told[11:])
    tid = threading.get_ident()
    proc = subprocess.Popen(
        [sys.executable, "-X", "utf8", os.path.abspath(__file__)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    with _PROCS_LOCK:
        _PROCS.add(proc)
        _THREAD_PROCS[tid] = proc
    try:
        stdout, stderr = proc.communicate(pickle.dumps(told))
    except BaseException:
        _terminate_proc(proc)
        raise
    finally:
        with _PROCS_LOCK:
            _PROCS.discard(proc)
            if _THREAD_PROCS.get(tid) is proc:
                del _THREAD_PROCS[tid]
    if proc.returncode:
        lines = stderr.decode("utf-8", "replace").strip().splitlines()
        raise RuntimeError(lines[-1] if lines else f"mason.aside exited with {proc.returncode}")
    return pickle.loads(stdout)


class Mason:
    """The ring of one place. `gate`: that of a ring she had begun before her starter was closed, for the same ring once more;
    `reckon`: what works a plan out, planned() here or aside() beside her; `small`: early small ring around her keep."""

    def __init__(self, gate=None, reckon=planned, small=False, rules=None):
        self.reckon = reckon
        self.small = bool(small)
        self.rules = rules
        # its gate, and whether anything of it was ordered: then it stays where it is
        self.gate, self.begun = gate, gate is not None
        self.ring = None  # ring.Ring once it is planned (ready)
        # whether she has begun to plan, and whether there can be no ring here
        self.asked = self.none = False
        self.trouble = None  # what went wrong while it was planned
        self.holds = 0  # for how many ticks it holds an army up, 0 while somebody walks in
        self.shut = False  # whether nobody gets in any more, neither on foot nor over the walls, as she last looked
        self.since = None  # the tick at which she first found it so
        self.looked = None  # the tick of that look
        self.ordered = {}  # (kind, start, end) of a part -> how many looks in a row it was ordered and is missing still
        # the cells of her last strokes; cell -> how many of them left no mark on it
        self.stroked, self.bare = set(), {}
        self._thread = self._found = None
        self._gen = 0

    def cancel(self):
        """Cancel any in-flight planning subprocess cleanly (e.g. on match switch or shutdown)."""
        self._gen += 1
        thread = self._thread
        self._thread = self._found = None
        if thread is not None and thread.ident is not None:
            with _PROCS_LOCK:
                proc = _THREAD_PROCS.get(thread.ident)
            _terminate_proc(proc)

    # ---- the plan

    def plan(self, m, door, rects, me, team, foes, trees, mates=(), small=None, rules=None):
        """Begin to plan on this map; ready() tells when it is done. It takes three to seven seconds on Green Haven
        (ring_trocken.txt), so it goes on beside her looks: her fighters are led meanwhile. What the arguments are: planned()."""
        self.cancel()
        if small is not None:
            self.small = bool(small)
        if rules is not None:
            self.rules = rules
        self.asked, self.ring = True, None
        gen = self._gen
        base_told = (ring.laid(m), door, rects, me, team, foes, trees, self.gate, mates)
        if self.rules is not None:
            wire_rules = (
                ring.picklable_rules_costs(self.rules) if self.reckon is aside else self.rules
            )
            told = (*base_told, self.small, wire_rules)
        elif self.small:
            told = (*base_told, True)
        else:
            told = base_told

        in_process = self.reckon is not aside

        def work():
            if in_process:
                ring._BG_LOCAL.cancel_check = lambda: self._gen != gen
            try:
                if in_process:
                    ring._bg_yield()
                found = self.reckon(*told)
                if self._gen == gen:
                    self._found = found
            except ring._PlanCancelled:
                return
            except Exception as error:
                # whatever it is: she plays on without a ring, and her starter says why
                if self._gen == gen:
                    self.trouble = "%s: %s" % (type(error).__name__, error)
            finally:
                if in_process:
                    ring._BG_LOCAL.cancel_check = None

        self._thread = threading.Thread(target=work, name="ring", daemon=True)
        self._thread.start()

    def sides(self):
        """(the least, the most) of the tiles of her ring in either direction, and two more all around."""
        tiles = [ring.tile_of(c) for c in self.ring.taken]
        return [(min(at) - 2, max(at) + 2) for at in zip(*tiles, strict=True)]

    def planned(self):
        """Whether a plan has just been finished that nobody has looked at yet."""
        return self._thread is not None and not self._thread.is_alive()

    def planning(self):
        """Whether the plan is still being made."""
        return self._thread is not None and self._thread.is_alive()

    def ready(self):
        """Whether her ring is planned. Without room for a gate there is none: it would shut her own people in."""
        if self._thread is not None and not self._thread.is_alive():
            self._thread = None
            self.ring, self._found = self._found, None
            if self.ring is not None and self.ring.gate is None:
                self.ring = None
            self.none = self.ring is None
        return self.ring is not None

    def outgrown(self, rects):
        """Whether something of hers has come to stand outside of a ring of which nothing is ordered yet: then it is planned anew
        before she begins."""
        if self.begun or not self.ring:
            return False
        if self.small:
            return bool(crossed(self.ring, map(tuple, rects)))
        left_out = set(self.ring.left_out)
        return any(
            rect not in left_out and ring.square(rect[:2], rect[2]).isdisjoint(self.ring.within)
            for rect in map(tuple, rects)
        )

    def takes(self, corner, side):
        """Whether a house with so many tiles a side would stand on the ground of a ring she has begun, or of the one around her keep:
        that is kept free as soon as it is planned."""
        if not ((self.begun or self.small) and self.ring):
            return False
        return not ring.square(corner, side).isdisjoint(self.ring.taken)

    # ---- what is due

    def missing(self, m, *, rules=None):
        """The parts that do not stand yet, by what they are for: "gate"; "bridge"; "low" - the wall alone -; "back" - what stands
        right before the second wall -; and "second", that wall itself, where no moat can be dug. Each in the order of Ring.parts.
        The moat has no part here: undug()."""
        active_rules = self.rules if rules is None else rules
        found = {name: [] for name in ("gate", "bridge", "low", "back", "second")}
        behind = ring.around(self.ring.second, 1)
        for part in self.ring.parts(m, rules=active_rules):
            if part.kind == "wall":
                course = map(cell, ring.course(part.start, part.end))
                found["low" if behind.isdisjoint(course) else "back"].append(part)
            elif part.kind != "moat":
                found[part.kind].append(part)
        return found

    def undug(self, m):
        """The cells that are not dug yet: (those beside the bridge, those of the row that closes the moat, all of them)."""
        beside = self.ring.gate.beside() & self.ring.strip
        parts = beside, beside | self.ring.first, self.ring.strip
        return tuple({c for c in part if ring.digs(m, c)} for part in parts)

    def dug(self, tiles, men, new=0):
        """After how many ticks so many men have dug so many tiles, when so many of them are raised for it and have to come first."""
        if not tiles:
            return 0.0
        if not self.small:
            return DIG * tiles / max(1, men)
        return (DIG_SMALL * tiles + COMES * max(0, new)) / max(1, men)

    def at_first(self, m, *, rules=None):
        """The parts without which no moat closes the ring: the gate, its bridge and the walls where nobody can dig."""
        parts = self.missing(m, rules=rules)
        return parts["gate"] + parts["bridge"] + parts["back"] + parts["second"]

    def choose(self, m, threat, has, sells, buys, crew=0, more=0, slave=0, costs=None):
        """The Work that is worth it now. `threat`: Threat; `has`: her stone and her wood; `sells` and `buys`: what the market pays for
        a piece and what it asks, None for a ware it does not sell; `crew`: how many dig already or have nothing better to do,
        `more`: how many could come to them, `slave`: per-digger gold cost or callable `n -> gold`, and optional `costs`: callable `n -> gold`
        cost of raising `n` extra diggers (overrides `slave` when provided)."""
        parts, (beside, row, water) = self.missing(m), self.undug(m)
        gate = parts["gate"] + parts["bridge"]
        works = {
            "wall": (gate + parts["low"] + parts["back"], len(beside)),
            "moat": (gate + parts["back"] + parts["second"], len(row)),
        }  # what there is to lay, and how many tiles to dig before it is closed
        there = {name for name, (due, dig) in works.items() if not due and not dig}
        lay, keep, lack = [], {STONE: 0, WOOD: 0}, {STONE: 0, WOOD: 0}
        men, gold = 0, 0.0
        cost_fn = (
            costs if costs is not None else (slave if callable(slave) else (lambda n: slave * n))
        )

        def spared(names, after):
            """What these save her from so many ticks on (saves): against an army as far as they hold it up."""
            holds = min(threat.walkers, threat.income * sum(HOLDS[name] for name in names))
            return saves(threat._replace(walkers=holds), bool(names), "moat" in names, after)

        def weigh(name):
            """(the gold it brings beyond its cost, how many dig, what of it she has to buy) of this work beside what is there."""
            parts_of_it, dig = works[name]
            due = [part for part in parts_of_it if part not in lay]

            def brings(n):
                """What it saves her when so many dig, less what those who come to them cost."""
                after = self.dug(dig, n, n - crew)
                more_of_it = spared({*there, name}, after) - spared(there, after)
                return more_of_it - cost_fn(max(0, n - crew))

            diggers = 0
            if dig:
                most = max(crew, min(crew + more, ring.CROWD * dig))
                diggers = max(range(crew, most + 1), key=brings)
            worth = brings(diggers) if diggers or not dig else 0.0
            needs = takes(due)
            total = {ware: keep[ware] + needs[ware] for ware in needs}
            short = {ware: min(needs[ware], max(0, total[ware] - has[ware])) for ware in needs}
            price = sum(needs[ware] * sells.get(ware, 0) for ware in needs)
            asks = sum(
                n * ((buys.get(ware) or 0) - sells.get(ware, 0)) for ware, n in short.items()
            )
            can_buy = all(buys.get(ware) for ware, n in short.items() if n)
            buy = short if can_buy and worth > price + asks else {}
            return worth - price, diggers, buy, due, needs

        while len(there) < len(works):
            left = {name: weigh(name) for name in works if name not in there}
            name = max(left, key=lambda name: (left[name][0], name))
            gain, diggers, buy, due, needs = left[name]
            if gain <= 0:
                break
            there.add(name)
            gold += gain
            lay += due
            keep = {ware: keep[ware] + needs[ware] for ware in keep}
            lack = {ware: lack[ware] + buy.get(ware, 0) for ware in lack}
            men = max(men, diggers)
        if "moat" in there and water:
            men = max(
                men, crew
            )  # the rows behind the first: for those who have nothing better to do
        return Work(lay, keep, lack, min(men, ring.CROWD * len(water)), gold)

    def orders(self, work, has, near=lambda _tile: False):
        """The parts she orders at this look: those of `work.lay` that what she has pays for. One the game has not taken REFUSED times in
        a row goes tile by tile, and a tile it does not take then either is left out: some hold what no map shows.
        `near(tile)`: whether an enemy is so near to a tile (NEAR) that the game takes nothing there now."""
        wanted, found = {}, []
        paid = affordable(work.lay, has)
        for part in paid:
            key = part.kind, part.start, part.end
            if near(part.start) or near(part.end):
                continue
            if part.kind == "bridge" and any(p.kind == "gate" for p in work.lay):
                continue  # wait until the gate is actually standing before ordering its bridge
            times = self.ordered.get(key, 0)
            wanted[key] = times + 1
            if times < REFUSED or part.kind in ("gate", "bridge"):
                found.append(part)
            elif part.tiles > 1:
                each = part.stone / part.tiles
                found += [
                    part._replace(start=tile, end=tile, tiles=1, stone=each)
                    for tile in ring.course(part.start, part.end)
                ]
            else:
                for walls in (self.ring.line, self.ring.second):
                    walls.pop(cell(part.start), None)
        self.ordered = wanted
        self.begun = self.begun or bool(found)
        return found

    # ---- the moat

    def strokes(self, m, men, near=None):
        """The strokes of the moat brush that are due now, [(tile, 0 to mark or 1 to take back)], for so many who dig. They are put
        onto the map as if the game had taken them, so that somebody can be sent there at once; its next reading tells. A tile
        that bears no mark then, REFUSED times, is left out: the game takes no moat there. While an enemy is `near(tile)` it
        takes none either, and that says nothing about the ground."""
        for c in self.stroked:
            missed = ring.digs(m, c) and not m.logic[c] & ring.PLANNED
            self.bare[c] = self.bare.get(c, 0) + 1 if missed else 0
        for c in [c for c, times in self.bare.items() if times >= REFUSED]:
            self.ring.strip.discard(c)
            self.ring.first.discard(c)
            del self.bare[c]
        found = self.ring.dig(m, men) if men else []
        marked = {cell(tile) + off for tile, back in found if not back for off in ring.AROUND}
        marked -= {cell(tile) + off for tile, back in found if back for off in ring.AROUND}
        self.stroked = {c for c in self.ring.strip & marked if ring.digs(m, c)}
        for c in self.stroked:
            m.logic[c] |= ring.PLANNED
        if near is not None:
            self.stroked = {c for c in self.stroked if not near(ring.tile_of(c))}
        self.begun = self.begun or bool(found)
        return found

    def spades(self, m, idle, busy):
        """{a marked tile: [who goes to dig there]} for those who stand about (Ring.orders)."""
        return self.ring.orders(m, idle, busy) if idle else {}

    # ---- is it closed

    def look(self, tick, m):
        """Whether anybody still gets in, and for how long it holds an army up, on the map as it is now."""
        self.looked = tick
        parts, (beside, row, _water) = self.missing(m), self.undug(m)
        gate = parts["gate"] or parts["bridge"] or beside
        walled = not (gate or parts["low"] or parts["back"])
        moated = not (gate or parts["back"] or parts["second"] or row)
        closed = not self.ring.leaks(m)
        least = min(HOLDS.values())  # partly the one, partly the other
        self.holds = (
            max(
                least,
                sum(HOLDS[n] for n, is_there in (("wall", walled), ("moat", moated)) if is_there),
            )
            if closed
            else 0
        )
        self.shut = closed and moated and not self.ring.climbs(m)
        self.since = (tick if self.since is None else self.since) if self.shut else None
        return self.shut

    def safe(self, tick):
        """Whether no assassin can be on his way to her lord any more: nobody gets in, and who was inside already has come."""
        return self.since is not None and tick - self.since >= INSIDE


if __name__ == "__main__":  # aside()
    _known()
    sys.stdout.buffer.write(pickle.dumps(planned(*pickle.load(sys.stdin.buffer))))
