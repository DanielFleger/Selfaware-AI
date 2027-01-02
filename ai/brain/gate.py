"""Her gate stays open while her men are on their way out through it.

Why: a gate shuts for a single enemy within 25 tiles of its corner and stays shut until nobody has been there for 1,200 ticks. In a match
against a Saladin of 01.01.2027 four of his mounted archers rode up just as 112 assassins set off for his lord. Half of them
were through, 81 turned back or climbed over their own wall for 1,900 ticks, and the storm was called off: it had grown too dear
(DD-Berichte/SAI/belege/2026-12-31_augen/tor_partie17.txt).

What the game does, READ in its code: the gate looks for enemies every 50 ticks (updateGateDrawBridgeOpenCloseLogic 0x004224F0); who opens it
with a click gets it open, and for 600 ticks it does not look for anybody (ActionGateOpenOrClose 0x004654F0). The bridge over the moat
goes down with it (applyGateOrDrawbridgeOpenCloseChange)."""

GATES = {45, 46}  # source: ai/brain/ways.py GATES
STAYS = 600  # source: the game's code, ActionGateOpenOrClose 0x004654F0 - so many ticks it stays open after the click
HEARS = 25  # source: the game's code, BuildingsStateConstants.hpp GAO_ENEMY_NEAR_DISTANCE, 200 steps of 8 a tile
RIDES = (
    2 * HEARS
)  # source: own choice SAI 01.01.2027, not measured - his men within so many tiles can be at the gate before it shuts


def _apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def to_open(listed, slot, home, leave, foes):
    """[(number, uid)] of her gates that have to be open now. `listed`: the bridge's list of every building, `leave`: [(where he
    stands, where he goes)] of her men who are out for something, `foes`: the tiles of all enemy fighters. A gate is held open when more
    of hers go out through it than enemies are near: who stands inside, no farther from her keep than the gate, and goes to
    a tile farther off than where the gate hears anybody."""
    columns = listed["columns"]
    number, kind, x, y, owner = (
        columns.index(name) for name in ("number", "type", "x", "y", "owner")
    )
    if "uid" not in columns:
        return []
    uid, found = columns.index("uid"), []
    for row in listed["rows"]:
        if row[owner] != slot or row[kind] not in GATES:
            continue
        gate = row[x], row[y]
        out = sum(
            _apart(at, home) <= _apart(gate, home)
            and _apart(to, gate) > HEARS
            and _apart(to, home) > _apart(gate, home)
            for at, to in leave
        )
        if out > sum(_apart(tile, gate) <= RIDES for tile in foes):
            found.append((row[number], row[uid]))
    return found
