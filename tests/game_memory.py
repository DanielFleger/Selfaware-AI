"""A stand-in for the game's memory, read the ways the bridge's Lua reads it (ai/eye/eye.lua)."""

UNITS, UNIT_SIZE, MOST_UNITS = (
    0x0138854C,
    0x490,
    2500,
)  # source: ai/eye/eye.lua UNITS, UNIT_SIZE, snapshot
BUILDINGS, BUILDING_SIZE, MOST_BUILDINGS = (
    0x00F98534,
    0x32C,
    2000,
)  # source: ai/eye/eye.lua BUILDINGS, BUILDING_SIZE, snapshot
PLAYERS, PLAYER_SIZE = 0x0115BDF8, 0x39F4  # source: ai/eye/eye.lua PLAYERS, PLAYER_SIZE
UNIT_COUNT, BUILDING_COUNT = (
    0x01387F38,
    0x00F98528,
)  # source: ai/eye/eye.lua UNITS_STATE, BUILDING_COUNT
FULL_ID, CURRENT_AI, TEAMS = (
    0x0191DE10,
    0x0191DE7C,
    0x0117D548,
)  # source: ai/eye/eye.lua FULL_ID, CURRENT_AI, TEAMS
PLAYER_ALIVE, PLAYER_POSITIONS = (
    0x0117EF40,
    0x01A275D0,
)  # source: ai/eye/eye.lua PLAYER_ALIVE (short[9]), PLAYER_POSITIONS (byte[8])
MAP_NAME, LETTERS = 0x01A22F9C, 64  # source: ai/eye/eye.lua MAP_NAME, map_name


def width(address):
    """How many bytes the number at this address has: a letter or spawn position one, a unit/building/alive field two, others four."""
    if 0 <= address - MAP_NAME < LETTERS or 0 <= address - PLAYER_POSITIONS < 8:
        return 1
    if 0 <= address - PLAYER_ALIVE < 18:
        return 2
    of_a_unit = 0 <= address - UNITS < (MOST_UNITS + 1) * UNIT_SIZE
    of_a_building = 0 <= address - BUILDINGS < (MOST_BUILDINGS + 1) * BUILDING_SIZE
    return 2 if of_a_unit or of_a_building else 4


def core(lua, memory, write=None):
    """What UCP gives the bridge as `core`. `memory` holds a number at each address; where none stands, 0 is read."""

    def text(address, length):
        piece = bytearray(length)
        for place, number in memory.items():
            if address <= place < address + length:
                size = width(place)
                number %= 1 << 8 * size
                piece[place - address : place - address + size] = number.to_bytes(size, "little")
        return bytes(piece)

    table = lua.eval("{}")
    table.readInteger = lambda address: memory.get(address, 0)
    table.readString = text
    table.writeInteger = write or memory.__setitem__
    return table
