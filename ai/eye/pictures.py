"""What the page of the eye needs to draw a match in the game's own pictures (pictures.js draws it): the numbers of the pictures as the
eye reads them out of the game's memory, and the game's files of pictures.

The pictures themselves belong to the game. They are read from the game on this computer when the page asks for them and are written
nowhere: not into a page that is kept, not into the repository.

The eye reads the numbers only while somebody looks (eye.lua, eye.wish): `wish` says up to which view they are wanted, and every question
of the page carries it on. So a match that nobody watches pays nothing for it."""

import contextlib
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from ai.eye import saved  # noqa: E402 - the folder of the repo has to be on the path first
from ai.eye import scene as scenes  # noqa: E402

AHEAD = 256  # source: made up - so many views further the eye goes on reading the pictures after the page has asked last
HEADER = 88  # source: VillageStudio/lib/gm1.js, the header of a file of pictures; the origin of its figures stands at 72 and 76


# tables of the game about its pictures: address, how each number is stored, how many. source: OpenSHC, DAT_MapRenderDefinedData 0x00B4421C
# and DAT_OrganismDefinedData 0x00B47E14
TABLES = {
    "flat": (0x00B4421C + 0x4, "i", 110),  # how a building looks in the flat view, by its kind
    "waves": (0x00B4421C + 0x4DC, "i", 12),
    "shore": (0x00B4421C + 0x6A4, "i", 32),
    "marsh_a": (0x00B4421C + 0x724, "b", 512),
    "marsh_b": (0x00B4421C + 0x924, "b", 512),
    "marsh_c": (0x00B4421C + 0xB24, "b", 256),
    "stones": (0x00B47E14 + 0x7D4, "i", 16),  # the small stones of the flat view
}


class Files:
    """The game's files of pictures in the game's own order, and its tables about them."""

    def __init__(self, folder):
        self.folder = os.path.join(folder, "gm")
        self.index = []  # [name, kind of pictures, how many, x and y of the origin]; place 1 of the game is the first
        exe = saved.Exe(os.path.join(folder, saved.EXE))
        self.tables = {
            name: struct.unpack("<%d%s" % (many, form), exe.read(at, many * struct.calcsize(form)))
            for name, (at, form, many) in TABLES.items()
        }
        for name in saved.picture_files(exe):
            try:
                with open(os.path.join(self.folder, name + ".gm1"), "rb") as file:
                    head = file.read(HEADER)
                self.index.append(
                    [name, *(struct.unpack_from("<i", head, at)[0] for at in (20, 12, 72, 76))]
                )
            except (OSError, struct.error):
                self.index.append([name, 0, 0, 0, 0])

    def read(self, name):
        """A file as it is, or None for anything that is not one of them."""
        if name not in {its[0] for its in self.index}:
            return None
        try:
            with open(os.path.join(self.folder, name + ".gm1"), "rb") as file:
                return file.read()
        except OSError:
            return None


SHIFTED, BY = (
    55,
    2,
)  # the file of the ground. source: measured 01.01.2027, in 25 of 25 maps every picture of it is numbered 2 lower than the same map has in a match


def of_map(path, folder):
    """The file of a map in the form of `answer`, as it looks when a match on it begins."""
    whole, land, drawn = saved.views(saved.Memory(path, folder))
    drawn = bytearray(drawn)
    sizes = struct.unpack_from("<4i", drawn, 64)
    begin = 64 + 4 * scenes.HEAD.unpack_from(drawn)[3]
    firsts = struct.unpack_from("<%di" % (sizes[0] // 4), drawn, begin)
    low, high = firsts[SHIFTED], min(one for one in firsts if one > firsts[SHIFTED])
    at = begin + sum(sizes[:3])
    gfx = scenes.array("H", bytes(drawn[at : at + sizes[3]]))
    for n, one in enumerate(gfx):
        if low <= one < high - BY:
            gfx[n] = one + BY
    drawn[at : at + sizes[3]] = gfx.tobytes()
    return b"".join(struct.pack("<I", len(part)) + part for part in (whole, land, bytes(drawn)))


def wish(folder, scene):
    """Asks the eye for the pictures of the next views."""
    with (
        contextlib.suppress(OSError),
        open(os.path.join(folder, "eye.wish"), "w", encoding="ascii", newline="") as file,
    ):
        file.write("%d %d" % (scene.born, scene.number + AHEAD))


def of(scene, pictures):
    """Whether this eye.pics is the one the scene was seen with."""
    if not pictures:
        return False
    _, number, _, _, born, *_ = scenes.HEAD.unpack_from(pictures)
    return (number, born) == (scene.pictures_number, scene.born)


def read(folder, scene, before=None):
    """eye.pics as it belongs to this scene, or None: nobody had asked yet, or the eye has written the next one meanwhile. `before`: the
    one read last, which still counts while no tile has another picture."""
    if not scene.pictures_number:
        return None
    if of(scene, before):
        return before
    file = scenes._open(os.path.join(folder, "eye.pics"))
    raw = scenes._whole(file, b"PIC1")
    if file is not None:
        file.close()
    return raw if of(scene, raw) else None


def answer(scene, pictures, have):
    """What the page gets for one view: the eye's three files one behind the other, each with its length before it, and a length of 0 for
    one the page has already. `have`: "born land pictures", the numbers of what it has."""
    land = scene.land.raw if scene.land else b""
    try:
        born, land_number, number = (int(one) for one in have.split())
    except ValueError:
        born = land_number = number = -1
    if born == scene.born:
        if land and land_number == scene.land.number:
            land = b""
        if pictures and number == scene.pictures_number:
            pictures = b""
    return b"".join(
        struct.pack("<I", len(part)) + part for part in (scene.raw, land, pictures or b"")
    )
