"""Who took health from somebody, and with which function of the game.

    harm(scene, nr, loss, players)   -> Harm: how he was hurt (ai/catalog/status.json harm, with the function of the game), by whom,
                                        at whom that one aimed, and whether the amount bears it out
    house(scene, nr, loss, besieged) -> the same of a building, besieged(scene) -> who strikes and shoots at which building

The game tells half of it: a shot (0x00531920) and a blow (0x00531220) write who did it into the record of whoever is hit, fire
(0x00532460) writes the place it belongs to and no unit. It does not tell when, so an old name still stands there when something else
hurts him later. That is why every answer is held against what such a hit takes off him, by the tables of the game.
Where nobody is named (a recording of before, or a hit out of her own side) it is looked for who can have done it: an enemy whose weapon
takes as much, and who aims at him or at somebody beside him."""

from collections import namedtuple

try:
    from ai.eye import scene as scenes
except ImportError:  # loaded by its path, with this folder on the search path (eye_page.py)
    import scene as scenes

Harm = namedtuple("Harm", "how uid owner kind aimed many sure", defaults=(0, 0, 0, 0, 0, False))
Harm.__doc__ = """`how`: a word of status.json harm; `uid`, `owner`, `kind`: who did it, 0 where that is not known; `aimed`: the uid of whom he
aimed at where that was somebody else; `many`: how many can have been the one; `sure`: the amount fits, and nothing else does."""

# source: UnitType.hpp; what flies from whom: processEntityDamageToUnit 0x00531920
WEAPON = {22: "arrow", 70: "arrow", 74: "arrow", 23: "bolt", 72: "stone"}
TABLE = {"arrow": scenes.ARROW, "stone": scenes.STONE, "bolt": scenes.BOLT}
ENGINES = (
    39,
    40,
    41,
    61,
    77,
)  # source: UnitType.hpp - they throw and shoot; what they take depends on the shot, not on a table
WHOLE = (
    *ENGINES,
    58,
    59,
    60,
)  # source: 0x00531920 _unitIsSiegeEngine - arrows, stones and bolts take half from them
LORD, FIREFIGHTER, FIRE_THROWER = 55, 53, 76  # source: UnitType.hpp
PIT, PIT_TAKES = 67, 18000  # source: BuildingType.hpp; processDamageFromKillingPit 0x00419800
FALLS = (
    50,
    25,
)  # source: processDamageToBuilding 0x00516B80 - so many hundredths of their health when a building under them falls
WALL = "MELEE_ATTACK_WALL"
GROUNDS = (
    53,
    55,
    56,
    57,
    58,
    59,
)  # source: BuildingType.hpp, updateBuildings 0x00422E20 - camp and parade grounds
AT_A_UNIT = 4  # source: UnitInstructionType.hpp
FEAR = range(-5, 6)  # source: recomputeAllFearFactors - the levels there are
MOST = 20  # so many hits of one kind in one view are looked for; own choice, there is no rule behind it
BESIDE = 3  # who stands so near to the one aimed at can have got the shot; own choice, the game flies it tile by tile
BUSY = ("fights", "shoots", "loads")


def takes(land, how, kind, victim, fear=0):
    """What one hit of this kind takes off somebody, as the game reckons it: [full, from below]."""
    full = land.melee(kind, victim) if how == "blow" else land.kinds[TABLE[how] + victim]
    if kind != LORD:
        full = (fear + 20) * full * 5 // 100  # source: computeDamageFearFactorBonus 0x005311F0
    if how == "blow":
        return [full]
    full = full // 2 if victim in WHOLE else full
    return [full, full // 3]  # source: 0x00531920 - a third for who shoots from at least 30 lower


def burns(victim):
    """What one lick of fire takes off somebody."""
    full = {LORD: 25, FIREFIGHTER: 1, FIRE_THROWER: 10}.get(victim, 100)
    return [full, full // 2]


def fits(loss, sizes, dead=False):
    """Whether a few hits of one size make this loss. Of whoever is dead only what he had left is gone."""
    sizes = [size for size in sizes if size > 0]
    if dead:
        return any(size * MOST >= loss for size in sizes)
    return any(loss % size == 0 and loss // size <= MOST for size in sizes)


def _ways(kind):
    """With what somebody of this kind can have hurt another."""
    return (
        (WEAPON[kind], "blow") if kind in WEAPON else ("engine",) if kind in ENGINES else ("blow",)
    )


def _aim(get, by):
    """The number of the unit he aims at, 0 for none."""
    if get(by, "targetingType") == AT_A_UNIT:
        return get(by, "targetedUnitID__OR__engineerMannedSiegeEngineRef")
    return max(0, get(by, "attackedUnitID"))


def harm(scene, nr, loss, players=()):
    """Who took `loss` of health from him just now. `players`: those of the view, for how much their people are feared and who is on
    whose side; without them every level of fear may be, and everybody of another place is an enemy."""
    get, land, many = scene.units.get, scene.land, scene.units.many
    victim, dead = get(nr, "unitType"), get(nr, "health") <= 0
    his = get(nr, "owner")
    fears = {p["slot"]: p["fear_level"] for p in players if p.get("fear_level") is not None}
    teams = {p["slot"]: p["team"] for p in players if p.get("team") is not None}

    def enemy(place):
        return place != his and (place not in teams or teams[place] != teams.get(his))

    def way(by):
        """With what this one takes as much from him, None when with nothing."""
        kind, owner = get(by, "unitType"), get(by, "owner")
        for how in _ways(kind) if land else ():
            if how == "engine":
                return how
            levels = (fears[owner],) if owner in fears else FEAR
            if any(fits(loss, takes(land, how, kind, victim, level), dead) for level in levels):
                return how
        return None

    def busy(by):
        return scenes.state_of(get(by, "unitType"), get(by, "state"))[1]["body"] in BUSY

    def told(how, by, sure, others=()):
        aims = {_aim(get, one) for one in (by, *others)}
        aim = (
            aims.pop() if len(aims) == 1 else 0
        )  # those who can have been the one do not all aim at the same
        aimed = get(aim, "uid") if 1 <= aim <= many and aim != nr else 0
        uid = 0 if others else get(by, "uid")
        return Harm(how, uid, get(by, "owner"), get(by, "unitType"), aimed, 1 + len(others), sure)

    by, place = get(nr, "lastAttackerUnitID"), get(nr, "lastEncounteredEnemyPlayerID")
    named = 1 <= by <= many and by != nr and get(by, "uid") and get(by, "owner") == place
    fire = fits(loss, burns(victim), dead)
    if named and (how := way(by)):
        return told(how, by, busy(by) or not fire)
    if fire and by == 0 and place > 0:
        return Harm("fire", 0, place, 0, 0, 1, not dead)
    under = land.on("building", get(nr, "x"), get(nr, "y")) if land else 0
    if under and scene.buildings.get(under, "buildingType") == PIT and (dead or loss == PIT_TAKES):
        return Harm("pit", 0, scene.buildings.get(under, "owner"), 0, 0, 1, loss == PIT_TAKES)
    if loss in [get(nr, "maxHealth") * part // 100 for part in FALLS]:
        return Harm("collapse")
    if not named and (found := _suspects(scene, nr, enemy, busy, way)):
        kinds = {(get(one, "owner"), get(one, "unitType"), way(one)) for one in found}
        if len(kinds) == 1:
            return told(kinds.pop()[2], found[0], False, found[1:])
    if fire:
        return Harm("fire", sure=False)
    if named:  # he was the last one, but by the tables it was not him alone
        return told(_ways(get(by, "unitType"))[0], by, False)
    at_him = [
        one
        for one, owner in scene.units.rows(("owner",))
        if owner and enemy(owner) and _aim(get, one) == nr and busy(one)
    ]
    if len(at_him) == 1:
        return told(_ways(get(at_him[0], "unitType"))[0], at_him[0], False)
    if at_him:
        return Harm("several", 0, *_common(get, at_him), 0, len(at_him), False)
    return Harm("unknown")


def _common(get, units):
    """(owner, kind) of them, 0 where they are not all the same."""
    return [
        found.pop() if len(found := {get(one, name) for one in units}) == 1 else 0
        for name in ("owner", "unitType")
    ]


def _suspects(scene, nr, enemy, busy, way):
    """The enemies who aim at him or at somebody beside him and whose weapon takes as much as he has lost."""
    get, found = scene.units.get, []
    x, y = get(nr, "x"), get(nr, "y")
    for by, owner in scene.units.rows(("owner",)):
        if not owner or not enemy(owner) or not (aim := _aim(get, by)):
            continue
        near = (
            1 <= aim <= scene.units.many
            and max(abs(get(aim, "x") - x), abs(get(aim, "y") - y)) <= BESIDE
        )
        if near and busy(by) and way(by):
            found.append(by)
    return found


def besieged(scene):
    """{number of a building: ([who strikes at it], [whose engine shoots at it])} at this moment."""
    found = {}
    if not scene.land:
        return found
    for by, state, kind, x, y in scene.units.rows(
        ("state", "unitType", "attackAtTileX", "attackAtTileY")
    ):
        name, told = scenes.state_of(kind, state)
        engine = kind in ENGINES and told["body"] in BUSY
        if (engine or name == WALL) and (nr := scene.land.on("building", x, y)):
            found.setdefault(nr, ([], []))[engine].append(by)
    return found


def house(scene, nr, loss, by):
    """Who took `loss` of health from a building just now; below 0 it was repaired. `by`: besieged(scene). Its record names the
    place a fire belongs to and nobody else. None where the game only sets the health of a ground back after a fire."""
    get, home = scene.units.get, scene.buildings.get
    if loss < 0 and home(nr, "buildingType") in GROUNDS:
        return None
    if loss < 0:
        return Harm("repair", 0, home(nr, "owner"), sure=True)
    fire = home(nr, "fireDuration") > 0
    for how, found in zip(("hewn", "thrown"), by.get(nr, ((), ())), strict=True):
        if found:
            uid = get(found[0], "uid") if len(found) == 1 else 0
            return Harm(how, uid, *_common(get, found), 0, len(found), not fire)
    if fire:
        return Harm("flames", 0, max(0, home(nr, "ifFireThenResponsiblePlayer")), sure=True)
    return Harm("unknown")
