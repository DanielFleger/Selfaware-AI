"""A saved game or a map as the eye would have shown it at that moment: eye.all, eye.land and eye.pics out of the file, without a
running game. The page of the eye (eye_page.py --save FILE) opens any saved game with it, and the tests have real ones to draw.

A file holds pieces of the game's memory, packed, each under a number; the game's own list of them in the exe says where each piece lies
when it is loaded. So nothing is translated here: the pieces are put where they belong, and what the eye reads is read from there."""

import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from ai.eye import scene as scenes  # noqa: E402 - the folder of the repo has to be on the path first

EXE = "Stronghold Crusader.exe"
PARTS = (
    0x00B92A58,
    123,
)  # source: the exe, DAT_MapSectionAddressArray: address, 0, length, whether packed and its number
GMS = (
    0x00B601C0,
    1000,
)  # source: the exe, the names of the picture files, one every 1000 bytes up to "null"
# The game counts 21 pictures fewer than the files hold from this place of the list on. source: VillageStudio/lib/gelaende.js, measured
# there over 143 maps; why is not known
FEWER_FROM, FEWER = 149, 21
# source of the addresses: ai/eye/eye.lua, the same names there
TICK, SEED = 0x0117CADC, 0x01A279C4
ROWS, TILE_MAP = 0x023372F8, 0x01A93208
UNITS, BUILDINGS, TREES, THINGS = 0x0138854C, 0x00F98534, 0x00F2CC54, 0x02350314
THING_SIZE, FIRSTS, COLOURS = 232, 0x00D7CE90, 0x00AB7E30
TILES = 80400
PIECES = (
    (ROWS, 400 * 12),
    (TILE_MAP + 0x165160, TILES * 4),
    (TILE_MAP + 0x1B3FE0, TILES),
    (TILE_MAP + 0x2029B0, TILES * 2),
    (TILE_MAP + 0x29FA30, TILES),
    (TILE_MAP + 0x2C6E50, TILES),
    (TILE_MAP + 0x3290A0, TILES),
    (TILE_MAP + 0x363ED0, TILES * 2),
    (TILE_MAP + 0x38B2F0, TILES),
    (0x00B4DF4C, 0x1226C),
    (0x00B47EB8, 0x690),
)
DRAWN = (
    (FIRSTS, 240 * 4),
    (TILE_MAP + 0x3840, 256 * 4),
    (TILE_MAP + 0x55489C, 0x40),
    (TILE_MAP + 0x52480, TILES * 2),
    (TILE_MAP + 0x798A0, TILES * 2),
    (TILE_MAP + 0xC80E0, TILES * 2),
    (TILE_MAP + 0xEF500, TILES * 2),
    (TILE_MAP + 0x13DD40, TILES * 2),
    (TILE_MAP + 0x1DB590, TILES * 2),
    (TILE_MAP + 0x2EE270, TILES),
    (TILE_MAP + 0x301C80, TILES * 2),
    (TREES - 0x1C + 0x4C2F8, 4000 * 32),
    (COLOURS, 9 * 4),
)
RAISED = TILE_MAP + 0x5548C4  # source: TileMapState.hpp isViewFullyRaised


# ---- unpacking: the "implode" of PKWARE's library. source: Mark Adler's blast.c (zlib/contrib/blast), by the way of blast.js in VillageStudio
def _codes(lengths):
    """(how many codes of each length, the values in the order of their codes); a byte says how many values in a row have which length."""
    each = [one & 15 for one in lengths for _ in range((one >> 4) + 1)]
    return [each.count(n) for n in range(14)], sorted(
        range(len(each)), key=lambda value: (each[value], value)
    )


LENGTH = _codes((2, 35, 36, 53, 38, 23))
DISTANCE = _codes((2, 20, 53, 230, 247, 151, 248))
BASE = (3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264)
MORE = (0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8)
LAST = 519  # the length that says it is over


def _table(code, bits=8):
    """{the next bits as they lie in the file: (value, how many of them it took)} for every pattern of so many bits."""
    many, values = code
    found = [None] * (1 << bits)
    for pattern in range(1 << bits):
        word = first = place = 0
        for length in range(1, bits + 1):
            word |= (pattern >> (length - 1) & 1) ^ 1
            if word - first < many[length]:
                found[pattern] = values[place + word - first], length
                break
            place, first, word = place + many[length], (first + many[length]) << 1, word << 1
    return found


_LENGTHS, _DISTANCES = _table(LENGTH), _table(DISTANCE)


def unpack(packed):
    """The bytes that were packed. Only the kind without coded single bytes, which is the one the game writes."""
    if packed[0] != 0 or packed[1] not in (4, 5, 6):
        raise ValueError("packed in another way")
    window, out = packed[1], bytearray()
    bits = int.from_bytes(packed[2:10], "little")
    at, have, end = 10, 64, len(packed)
    while True:
        if have < 40:  # more than one round takes: 1 + 7 + 8 + 8 + 6
            bits |= int.from_bytes(packed[at : at + 8], "little") << have
            at, have = at + 8, have + 64
            if at > end + 64:
                raise ValueError("it ends too early")
        if not bits & 1:
            out.append(bits >> 1 & 255)
            bits, have = bits >> 9, have - 9
            continue
        value, took = _LENGTHS[bits >> 1 & 255]
        bits, have = bits >> (1 + took), have - 1 - took
        length = BASE[value] + (bits & ((1 << MORE[value]) - 1))
        bits, have = bits >> MORE[value], have - MORE[value]
        if length == LAST:
            return bytes(out)
        value, took = _DISTANCES[bits & 255]
        low = 2 if length == 2 else window
        back = (value << low) + (bits >> took & ((1 << low) - 1)) + 1
        bits, have = bits >> (took + low), have - took - low
        start = len(out) - back
        if start < 0:
            raise ValueError("it reaches back too far")
        if back >= length:
            out += out[start : start + length]
        else:
            out += (out[start:] * (length // back + 1))[:length]


def sections(raw):
    """{number: its bytes} of a saved game or a map. Its directory has 150 places for each of: full size, size in the file, number, whether
    packed, where it begins; the first two pieces are always the pictures of the tiles and the edges of the walls."""
    at = raw.index(struct.pack("<2I", 1001, 1033))
    full, size, numbers, packed, begins = (
        struct.unpack_from("<150I", raw, at + 600 * n) for n in range(-2, 3)
    )
    body, found = at + 600 * 3 + 4, {}
    for place, number in enumerate(numbers):
        if number:
            its = raw[body + begins[place] : body + begins[place] + size[place]]
            found[number] = unpack(its[12:]) if packed[place] else its
            if len(found[number]) != full[place]:
                raise ValueError("section %d" % number)
    return found


class Exe:
    """The game's own tables in its exe, by the addresses they have when it runs."""

    def __init__(self, path):
        with open(path, "rb") as file:
            self.raw = file.read()
        pe = struct.unpack_from("<I", self.raw, 0x3C)[0]
        many, size = struct.unpack_from("<H12xH", self.raw, pe + 6)
        self.base = struct.unpack_from("<I", self.raw, pe + 24 + 28)[0]
        self.parts = [
            struct.unpack_from("<4I", self.raw, pe + 24 + size + 40 * n + 8) for n in range(many)
        ]

    def read(self, address, length):
        for _, start, size, where in self.parts:
            if start <= address - self.base <= start + size - length:
                at = address - self.base - start + where
                return self.raw[at : at + length]
        raise ValueError("%#x is not in the exe" % address)


def picture_files(exe):
    """The names of the game's files of pictures in its own order; place 1 is the first."""
    names = []
    while True:
        name = exe.read(GMS[0] + GMS[1] * len(names), 64).split(b"\0")[0].decode("latin-1")
        if not name or name == "null":
            return names
        names.append(name)


def first_pictures(exe, folder):
    """The number of the first picture of each file, as the game counts them when it starts: 240 numbers, place 0 is no file."""
    firsts, now = [0] * 240, 1
    for place, name in enumerate(picture_files(exe)):
        firsts[place + 1] = now - (FEWER if place >= FEWER_FROM else 0)
        try:
            with open(os.path.join(folder, "gm", name + ".gm1"), "rb") as file:
                now += struct.unpack_from("<I", file.read(16), 12)[0]
        except OSError:  # a file the game does without has no pictures
            continue
    return firsts


class Memory:
    """What the game has in its memory once the file is loaded, as far as the eye reads it."""

    def __init__(self, path, folder):
        exe = Exe(os.path.join(folder, EXE))
        with open(path, "rb") as file:
            found = sections(file.read())
        self.pieces = []
        for n in range(PARTS[1]):
            address, _, length, number = struct.unpack("<4I", exe.read(PARTS[0] + 16 * n, 16))
            its = found.get(number >> 16)
            if its is not None and len(its) == length:
                self.pieces.append((address, its))
        rows, place = [], 0
        for y in range(400):  # the diamond of the map: two tiles in the first row, two more in each
            first, many = (199 - y, 2 * y + 2) if y < 200 else (y - 200, 2 * (400 - y))
            rows += first, place, place - first
            place += many
        self.pieces += [
            (ROWS, struct.pack("<1200i", *rows)),
            (TILE_MAP + 0x3840, struct.pack("<256i", *range(256))),
            (RAISED, struct.pack("<i", 1)),
            (FIRSTS, struct.pack("<240i", *first_pictures(exe, folder))),
            *(
                (address, exe.read(address, length))
                for address, length in (*PIECES[-2:], DRAWN[-1])
            ),
        ]

    def read(self, address, length):
        """What lies there; zeros where the file says nothing."""
        out = bytearray(length)
        for start, its in self.pieces:
            low, high = max(address, start), min(address + length, start + len(its))
            if low < high:
                out[low - address : high - address] = its[low - start : high - start]
        return bytes(out)

    def records(self, address, size, most, state):
        """The records from place 1 to the last one that is in use. `state`: where the word about its being there stands."""
        raw = self.read(address, size * most)
        last = max(
            (n for n in range(1, most) if any(raw[size * n + state : size * n + state + 2])),
            default=0,
        )
        return raw[size : size * (last + 1)], last


def views(memory, number=1):
    """(eye.all, eye.land, eye.pics) of this moment, byte for byte as eye.lua writes them - but for who has died since the last place."""
    size = scenes.MEMORY
    units, unit_many = memory.records(
        UNITS, size["unit_size"], 2500, size["unit"]["logicalState"][0]
    )
    buildings, building_many = memory.records(
        BUILDINGS, size["building_size"], 2000, size["building"]["logicalState"][0]
    )
    trees, tree_many = memory.records(TREES, size["tree_size"], 2000, size["tree"]["state"][0])
    things, thing_many = memory.records(THINGS, THING_SIZE, 3000, 0x28)
    (tick,) = struct.unpack("<I", memory.read(TICK, 4))
    (seed,) = struct.unpack("<I", memory.read(SEED, 4))
    head = scenes.HEAD.pack(
        b"EYE1", number, tick, scenes.MATCH, seed, unit_many, size["unit_size"], building_many, size["building_size"], number, 0,
        tree_many, size["tree_size"], thing_many, THING_SIZE, number)  # fmt: skip
    files = [head + units + buildings + trees + things + scenes.END.pack(number)]
    for magic, pieces in ((b"LND1", PIECES), (b"PIC1", DRAWN)):
        files.append(
            scenes.HEAD.pack(magic, number, tick, len(pieces), 0, *(0,) * 11)
            + struct.pack("<%di" % len(pieces), *(length for _, length in pieces))
            + b"".join(memory.read(*piece) for piece in pieces)
            + scenes.END.pack(number)
        )
    return files
