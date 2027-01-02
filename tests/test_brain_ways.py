"""SamurAI's map of ways (ai/brain/ways.py): over which tiles a unit walks, how long that takes, how narrow it gets,
where the unit will be and where it came from. Small maps drawn by hand, and pieces cut out of real saved games."""

import importlib.util
from pathlib import Path

import pytest

PATH = Path(__file__).resolve().parent.parent / "ai" / "brain" / "ways.py"
spec = importlib.util.spec_from_file_location("samurai_ways", PATH)
ways = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ways)

# source: ai/brain/ways.py, the numbers of the game's unit types and building types
PEASANT, WOODCUTTER, FARMER, BAKER = 1, 3, 13, 16
ARCHER, SPEARMAN, SWORDSMAN, KNIGHT, CATAPULT = 22, 24, 27, 28, 39
ARAB_ARCHER, SLAVE, ASSASSIN, HORSE_ARCHER, FIRE_THROWER = 70, 71, 73, 74, 76
IDLE, MARCH, RECRUIT, SHIFT, DIGGING, FILLING = 1, 101, 105, 123, 124, 125
HUT, STOCKPILE, ARMOURY, BAKERY, GRANARY, GUILD, ORCHARD = 3, 10, 11, 17, 19, 51, 32
KEEP, GATE, BRIDGE, CAMP, PARADE, PIT, DOOR, TOWER = 41, 46, 49, 55, 56, 67, 73, 74
WHEAT, HOPS, DAIRY, PILE, SIEGE_TOWER = 30, 31, 33, 21, 69
KEEPS, GATES, TOWERS = (40, 41, 42), (45, 46), (74, 75, 76, 77, 78)
SIZES = {  # type of a building -> tiles a side of its site, as counted in 22 saved games (p32)
    int(kind): side
    for side, kinds in {
        1: "71 72 73",
        2: "4 10 21 48 52 62 93 100 101",
        3: "3 7 27 30 31 32 33 34 47 50 54 63 65 66 69 74 80 81 82 83 84 85 86 92 95 97 99",
        4: "1 5 6 11 12 13 14 15 16 17 18 19 28 51 70 75 87",
        5: "8 9 22 24 25 26 46 49 53 56 57 58 59 76 88 91 94 98 103 104 106 107",
        6: "20 23 35 36 77 78 79 89",
        7: "40 41 45 55",
        9: "37",
        11: "42",
        13: "38",
    }.items()
    for kind in kinds.split()
}
UNITS = range(1, 78)  # all types of units

LEFT, TOP = 190, 190  # where the drawings lie: in the middle of the map
GROUND = {  # a letter of a drawing -> what lies there in the bits of the game, whether one can walk on it, building
    ".": (0x8000, True, "0", "0"),  # grass
    "#": (0x80, False, "0", "0"),  # a rock
    "~": (0x1, False, "0", "0"),  # the sea
    "t": (0x1000, False, "0", "0"),  # a tree
    "f": (0x200000, True, "0", "0"),  # a ford
    "s": (0x20000000, True, "0", "0"),  # a marsh
    "m": (0x40000000, False, "0", "0"),  # a moat
    "l": (0x800000, True, "0", "0"),  # a ladder stands there
    "w": (0x100, True, "0", "0"),  # the top of a wall; in the drawings one steps up to it
    "u": (0x900, True, "0", "0"),  # stairs
    "c": (0x400300, False, "0", "0"),  # a merlon
    "g": (0x100, True, "9", "46"),  # an open gate, building 9: as high as the wall, yet one gets in
    "b": (0x0, True, "5", "49"),  # a drawbridge that is down, building 5
}
MEADOW = "\n".join(["." * 20] * 20)


def rows(drawing):
    return [line.strip() for line in drawing.split()]


def page(words, at=(LEFT, TOP), tick=1):
    """The map of ways as the bridge writes it, from rows of words "steps:building:area:what:height:type"."""
    right, bottom = at[0] + len(words[0]) - 1, at[1] + len(words) - 1
    head = f"tick {tick} x0={at[0]} y0={at[1]} x1={right} y1={bottom}"
    return "\n".join([head, *map(" ".join, words)]) + "\n"


def drawn(drawing, high=None, less=None):
    """The words of a drawing: a step leads to every neighbour one can walk on that does not lie more than 16 higher or
    lower. `high`: {place in the drawing: height}, 8 for all others. `less`: {place: the directions, 0 for north and on
    clockwise, in which there is no step}. Capital letters are marks on the grass."""
    lines = rows(drawing)
    high, less = high or {}, less or {}
    places = {
        (x, y): GROUND.get(c, GROUND["."])
        for y, line in enumerate(lines)
        for x, c in enumerate(line)
    }

    def word(x, y):
        what, walkable, number, kind = places[x, y]
        steps = 0
        for d, (dx, dy) in enumerate(ways.STEPS):
            rise = abs(high.get((x, y), 8) - high.get((x + dx, y + dy), 8))
            if walkable and places.get((x + dx, y + dy), GROUND["#"])[1] and rise <= 16:
                steps |= d not in less.get((x, y), ()) and 1 << d
        return f"{steps:x}:{number}:1:{what:x}:{98 if kind == '46' else high.get((x, y), 8)}:{kind}"

    return [[word(x, y) for x in range(len(line))] for y, line in enumerate(lines)]


def text(drawing, high=None, less=None, at=(LEFT, TOP), tick=100):
    return page(drawn(drawing, high, less), at, tick)


def cut(words, x0, y0, x1, y1):
    """The rectangle from (x0, y0) to (x1, y1) of rows of words, with its corner on the map."""
    return page([line[x0 : x1 + 1] for line in words[y0 : y1 + 1]], spot(x0, y0))


def written(m, x0, y0, x1, y1):
    """That rectangle of the map of ways as the bridge would write it by now."""

    def word(x, y):
        p = ways.cell(spot(x, y))
        return f"{m.link[p]:x}:{m.number[p]}:1:{m.logic[p]:x}:{m.height[p]}:{m.kind[p]}"

    lines = [[word(x, y) for x in range(x0, x1 + 1)] for y in range(y0, y1 + 1)]
    return page(lines, spot(x0, y0))


def board(drawing, **more):
    """The map with a drawing on it, and {mark: its tile}."""
    m = ways.Ways()
    m.read(text(drawing, **more))
    marks = {}
    for y, line in enumerate(rows(drawing)):
        marks |= {c: spot(x, y) for x, c in enumerate(line) if c.isupper()}
    return m, marks


def spot(x, y):
    return LEFT + x, TOP + y


def walked(way, drawing):
    """The drawing with a star on each tile of the way."""
    drawn = [list(line) for line in rows(drawing)]
    for x, y in way.tiles:
        drawn[y - TOP][x - LEFT] = "*"
    return ["".join(line) for line in drawn]


def paces(what, high=(), kind=SPEARMAN, **more):
    """The ticks each tile takes of a walk from west to east over a strip one tile wide, given as letters and heights."""
    m, _ = board(what, high={(x, 0): h for x, h in enumerate(high)})
    tiles = [spot(x, 0) for x in range(len(what))]
    found = m.ways(kind, tiles[0], tiles, **more)
    there = [found[tile].ticks for tile in tiles]
    return [after - before for before, after in zip(there, there[1:], strict=False)]


def buildings(*lines, fire=0):
    """The bridge's list of buildings, each one given as (number, owner, type, tile) and maybe the tile of its door."""
    names = ["number", "owner", "type", "x", "y", "entry_x", "entry_y", "fire"]
    found = []
    for number, owner, kind, at, *door in lines:
        found.append([number, owner, kind, *at, *(door[0] if door else (0, 0)), fire])
    return {"columns": names, "rows": found}


def crowd(*lines):
    return {"columns": ["type", "x", "y"], "rows": [[kind, *at] for kind, at in lines]}


def open_tiles(m, corner, side):
    """Which tiles of a square one can step onto from outside, as (x, y) from its corner."""
    inside = [(x, y) for y in range(side) for x in range(side)]
    outside = corner[0] - 2, corner[1] - 2
    found = m.ways(PEASANT, outside, [(corner[0] + x, corner[1] + y) for x, y in inside])
    return {(x - corner[0], y - corner[1]) for (x, y), way in found.items() if way}


# ---- which tiles


def test_the_straight_course_comes_first_diagonal_until_in_line_and_then_straight_on():
    drawing = """A.......
                 ........
                 .......B"""
    m, at = board(drawing)
    way = m.way(ARCHER, at["A"], at["B"])
    assert walked(way, drawing) == rows("*....... .*...... ..******")
    assert way.tiles[0] == at["A"] and way.tiles[-1] == at["B"]


def test_who_stands_on_his_goal_has_arrived():
    m, at = board("A..")
    way = m.way(ARCHER, at["A"], at["A"])
    assert (way.tiles, way.ticks) == ([at["A"]], 0)


def test_around_a_rock_it_goes_where_the_game_goes_and_not_just_any_way_of_that_length():
    drawing = """.....
                 A.#.B
                 ....."""
    m, at = board(drawing)
    # reckoned by hand after the two steps of the game (0x00497740, 0x004A97D0): both sides are equally long
    assert walked(m.way(ARCHER, at["A"], at["B"]), drawing) == rows("..... **#.* ..**.")


# Pieces cut out of saved games (p29_ausschneiden.py; the castles notice most when the rule for the steps is broken,
# p30_ausschnitte_je_regel.py): what lies on each tile, a letter for "building:what:height:type"; the steps that lead off
# it as the game has them; the tiles from which steps lead through an open gate, which the rule does not know; and where
# the buildings begin of which only a part lies on the piece.
PIECES = {
    "an apple farm and huts": (
        """a=394:400:8:3 b=513:400:8:3 .=0:0:8:0 c=0:1000:8:0 d=355:400:8:3 e=270:400:8:3 f=118:400:8:32
        g=357:400:8:3 h=276:400:8:3 i=92:400:8:32""",
        """aabbb.......... ......c.......c c...c...ddd.... .....eeeddd.... .....eeeddd.... .....eee.......
        c...c......fff. ........gggfff. .....hhhgggfff. .....hhhggg.... c...chhh....... .iii........c..
        ciii..c...c.... .iii...........""",
        """000000000037efdffffffffffff7ef 6c5c7c746e5b00b7e7c7cfdffffb00 00bffffb00a5c6430000009ffffdfe
        fe7ffffdf20000000000001fffffff fffffffff10000000000003fffffff efdffff7e90000003c7c7667c7cfdf
        00bffffb00bc7c7667c7c30000009f fe7ffffdf667c7c30000000000001f fffffffff30000000000000000003f
        efdffff7e10000000000003c7c7e7f 00a7c7cb000000003c7c7e77efdfff e20000009c746c5e7ff7efdb00bfff
        000000001ffb00bffffb00bdfe7fff f80000003ffdfe7ffffdfe7fffffff""",
        set(),
        "394:-1,-2 513:2,-2",
    ),
    "a gate in a wall and the keep behind it": (
        """.=0:0:8:0 a=0:100:98:0 b=0:102:18:0 c=35:502:18:10 d=28:10000000:8:41 e=248:100:98:46""",
        """........aa..b .......aa...c ......aa....c ......aa..ddd ....eeeee.ddd ....eeeee.ddd ....eeeee.ddd
        ....eeeee.ddd ....eeeee.ddd ......aa..ddd ......aa..... .......aa.... ........aaaa.""",
        """fffffffffffff7e336633e75e4 fffffffffff7e336633e7ff3e3 fffffffffff31e731e77e7c1c0
        fffffff7e7c13ff90fd31c7c7c fffffff31c7e7ffdf0911fffff fffffff11ffffffff1111fffff
        fffffff55ffffffff5511fffff fffffff11ffffffff1111fffff fffffff907cfdff7e1311fffff
        fffffffdfc709ff31e7907c7c7 fffffffffff90fd90fddfc7c7c fffffffffffdf88dd887c7cfdf
        fffffffffffffdf88ddc7c788f""",
        {(9, 6), (4, 6), (8, 6), (3, 6)},
        "28:10,3 35:12,1",
    ),
    "a stockpile and a keep behind a high wall": (
        """.=0:0:8:0 a=0:400300:106:0 b=0:100:98:0 c=0:300:106:0 d=0:400300:40:0 e=66:400:8:27 f=15:502:18:10
        g=0:102:18:0 h=16:502:18:10 i=27:502:18:10 j=17:502:18:10 k=18:502:18:10 l=29:502:18:10 m=0:1000:8:0
        n=10:10000000:8:41 o=13:400:8:72 p=12:0:8:73""",
        """.............. abb.a......... .ab.baacacacac ..a.bbbbbbbbbb ...dbeee...... ...abeeeffghhi ...cbeeeffghhi
        ...ab...gggggg ...cb...jjgkkl ..mab...jjgkkl ...cbmnnnnnnn. ...ab.nnnnnnn. ...cb.nnnnnnno ...ab.nnnnnnnp""",
        """c5c44e57efdfffffffffffffffff 000c50930087c7c7c7c7c7c7c7c7 7800811118000038003800380038
        fdf8000115e44645c645c645c645 fffdf00013000000044c54644444 fffff10031000000038f93e38383
        fffff10e51000000383e39f83838 fffff100b11c7c74644e55e44444 fff7e10e511ffff3e38f93e38383
        fffb0000b107c7c1c00601c00818 fffdf00e51001c7c7c7c7c7c701c fffff100b1101ffffffffffff10f
        fffff10e51111ffffffffffff100 fffff100b1111ffffffffffff54e""",
        set(),
        "10:6,10 27:13,5 29:13,8",
    ),
    "a gatehouse, a tower and two walls that meet": (
        """a=76:0:8:56 b=75:0:8:58 c=175:100:98:45 d=76:400:8:56 e=75:400:8:58 f=74:0:8:57 g=73:400:8:8 .=0:0:8:0
        h=0:400300:106:0 i=0:100:98:0 j=0:300:106:0 k=74:400:8:57 l=244:400:8:78 m=244:10000000:8:78
        n=336:400:8:101 o=328:400:8:103""",
        """aaabbbbbcccccc daabbebbcccccc aaabbbbbcccccc aaabbbbbcccccc fffggggg..hii. fffggggg..jii. kffggggg..hii.
        fffggggg..hiii fffggggg..hiii ..lmmmml.hiihh ..mmmmmmhiih.. ..mmmmmmiih.nn ..mmmmmmih..nn ..mmmmmmhooooo""",
        """efdffffff7efdff55fffffffffff 00bffffffb00bff11fffffffffff fe7ffffffdfe7ff11fffffffffff
        fffff7e7c7c7c7c107c7cfdff7e7 fffff300000000001c7000bff31c efdff100000000001ff10e5ff11f
        00bff100000000001ff1009ff907 fe7ff100000000001ff1001ffdfc fff7e1000000000017e10037e7c7
        fff3003c7c7c7800030036630000 fff11e7ffffffdf8003663002440 fff11ffffffffffdf66300320000
        fff11ffffffffff7e30006410000 fff10fdffffff7e3000000000000""",
        set(),
        "74:-2,4 75:3,-1 76:-2,-1 175:8,-3 244:2,9 328:9,13",
    ),
    "stairs up to a wall, a tower and a moat": (
        """a=0:100:98:0 .=0:0:8:0 b=119:0:8:56 c=118:0:8:58 d=126:10000000:8:75 e=126:400:8:75 f=117:0:8:57
        g=116:400:8:9 h=0:900:24:0 i=117:400:8:57 j=0:900:40:0 k=0:900:56:0 l=0:900:72:0 m=0:40000000:0:0
        n=0:900:88:0 o=224:400:8:1""",
        """a...bbbbbccccc dde.fffffggggg ddd.fffffggggg dddhffiffggggg ddejfffffggggg aa.kfffffggggg aa.l..........
        maan...oooo... mmaaa..oooo... mmmaaa.oooo... mmmmmaaoooo... mmmmmma....... mmmmmmmmmm.... mmmmmmmmmmmmmm""",
        """d907cfdffffffffff7e7c7c7c7cf bdf8009ffffffffff30000000000 7ffdf01ffff7efdff10000000000
        dff7e11fdffb00bff10000000000 9ff300119ffdfe7ff10000000000 1ff110111ffffffff90000000000
        0fd901111ffff7e7c5c44c5c7c7e 008ddc790fdff3000000009fffff 00008fddf88fd1000000001fffff
        00000087cdd881000000001ffff7 00000000008dd0000000003ffff3 0000000000008104444c5e7ffff1
        0000000000000000000087c7c7c1 0000000000000000000000000000""",
        set(),
        "118:9,-4 119:4,-4 126:-1,1",
    ),
    "bakeries behind a wall with an open gate": (
        """a=240:400:8:22 .=0:0:8:0 b=108:400:8:17 c=248:400:9:17 d=245:400:14:17 e=0:0:9:0 f=233:400:8:34
        g=190:400:8:17 h=187:400:8:17 i=56:400:8:17 j=98:100:98:46 k=0:400300:106:0 l=0:300:106:0 m=0:100:98:0
        n=235:400:8:11 o=236:400:8:70 p=32:502:18:10 q=0:102:18:0 r=33:502:18:10""",
        """aa.bbbb.ccccdd ............ee .fff.gggghhhhi .fff.gggghhhhi .fff.gggghhhhi .....gggghhhhi jjjjjklklklklk
        jjjjjmmmmmmmmm jjjjjmmmmmmmmm jjjjj......nnn jjjjj.oooo.nnn ......oooo.nnn ppqrr.oooo.nnn ppqrr.oooo....""",
        """0000390000000039000000000000 546645cc54644645c44444444444 9300000093000000000000000000
        1100000011000000000000000000 1900000031000000000000000000 05c4544641000000000000000000
        3c7c7d7c78003800380038003800 7ffffffffdfe7dfe7dfe7dfe7dfe dffffffff7e7c7c7c7c7c7c7c7c7
        9ffffffff3146444444c50000000 07c7d7c7c1330000000091000000 244c55644e510000000011000000
        638f93e38f910000000019000000 f83e39f83e39000000003dfc7464""",
        {(2, 10), (2, 5), (2, 6), (2, 11)},
        "56:13,2 108:3,-3 235:11,9 240:-3,-4 245:12,-3 248:8,-3",
    ),
    "two hop farms of one owner": (
        """.=0:0:8:0 a=71:400:8:31 b=71:2000000:8:31 c=70:400:8:31 d=70:2000000:8:31""",
        """..................... ...........aaa....... ...........aaa.b.b.b. .ccc.......aaa.b.b.b.
        .ccc...........b.b.b. .cccdddddd.....b.b.b. ...............b.b.b. ....dddddd.....b.b.b.
        ...............b.b.b. ....dddddd.....b.b.b. ..................... ....dddddd........... .....................""",
        """fffffffffffffffffffff7e7c7cfdfffffffffffff fffffffffffffffffffff300000097efd7efd7efdf
        f7e7c7cfdffffffffffff10000001300930093009f f30000009ffffffffffff90000003100110011001f
        f100000007c7c7c7c7cfddfc7c7e7100110011001f f9000000000000000000bffffffff100110011001f
        fdfc7c7464444444444e5ffffffff100110011001f dffffffb000000000000bffffffff100110011001f
        bffffff5e4444444444e5ffffffff100110011001f 7ffffffb000000000000bffffffff900390039003f
        fffffff5e4444444444e5ffffffffdfe7dfe7dfe7f fffffffb000000000000bfffffffffffffffffffff
        fffffffdfc7c7c7c7c7e7fffffffffffffffffffff""",
        set(),
        "",
    ),
    "a hop farm and a dairy farm": (
        """.=0:0:8:0 a=0:0:9:0 b=69:400:8:31 c=69:2000000:8:31 d=20:400:10:33 e=20:8000000:8:33 f=0:0:10:0
        g=20:8000000:9:33 h=0:0:11:0 i=0:0:12:0 j=20:8000000:11:33 k=0:1000:14:0 l=20:8000000:12:33 m=0:0:15:0
        n=20:8000000:10:33 o=0:0:16:0 p=0:0:13:0""",
        """...........a .bbb.......a .bbb.......a .bbbcccccc.. ............ ....cccccc.. ............ ....cccccc..
        ............ ....cccccc.. ............ ............ .ddde..eeee. .ddd......e. .ddd......ef .e........gh
        .........afi .........fhh .e.......fjk .e.......alm .e........no .eeee..eeegp ....a......i""",
        """f7e7c7cfdffffffffffffffd f30000009fffffffffffffff f100000007c7c7c7c7cfdfff f9000000000000000000bfff
        fdfc7c7464444444444e5fff fffffffb000000000000bfff fffffff5e4444444444e5fff fffffffb000000000000bfff
        fffffff5e4444444444e5fff fffffffb000000000000bfff fffffffdfc7c7c7c7c7e7fff f7e7c7c7cfdff7e7c7c7cfdf
        f300000000bffb0000000097 f10000001e7ffdfc7c700013 f10000003ffffffffff10011 f9003c7e7ffffffffff90039
        fdfe7ffffffffffffffdfe7d f7efdffffffffffffff7e7cf f3009ffffffffffffff30000 f1001ffffffffffffff1001e
        f10007c7cfdff7e7c7c1001f f900000000bffb000000003f fdfc7c7c7e7ffdfc7c7c7e7f""",
        set(),
        "",
    ),
    "a drawbridge before a gate": (
        """.=0:0:8:0 a=0:40000000:0:0 b=0:100:68:0 c=31:400:8:76 d=31:10000000:8:76 e=196:400:8:49 f=196:0:0:49
        g=28:100:98:46 h=196:0:8:49 i=30:400:8:76 j=30:10000000:8:76""",
        """....aaaaaa.b ....aaaaacdd ....aaaaaddd .....aaaaddd .....aaaaddd .....aaaacdd ....efffeggg ....hfffhggg
        ....hfffhggg ....hfffhggg ....efffeggg ......aaaijj .....aaaajjj .....aaaajjj""",
        """fffffff10000000000000139 fffffff10000000000003e7d fffffff900000000001e7fff fffffffdf0000000001fffff
        fffffffff1000000000fdfff fffffff7e90000000000bfff fffffffb00bc7c78001e7fff fffffffdfe7ffffdf01fffff
        fffffffffffffffff55fffff fffffff7efdffff7e11fffff fffffffb00b7e7c3000fdfff fffffffdf66300000000bfff
        fffffffff3000000001e7fff fffffff7e1000000001fffff""",
        {(8, 8), (9, 8)},
        "28:9,6 30:9,11 31:9,1",
    ),
}


CLIMBED = {  # and two over which an assassin of a saved game climbs, by the plan of steps he carries there
    "a wall and a gate that is shut": (
        """a=0:100:98:0 b=0:300:106:0 .=0:0:8:0 c=166:0:8:58 d=166:400:8:58 e=0:400300:106:0 f=12:10000000:8:78
        g=12:400:8:78 h=10:100:98:45""",
        """ab.....ccdcc ae.....ccccc ae.....ccccc ffg......... fff......... fff......... fff......... fff.........
        ffg......... hhhh........ hhhh........ hhhh........ hhhh........ hhhh........ hhhh........ hhhh........""",
        """15e01ffffffffffffb00bfff 13001ffffffffffffdfe7fff 39000fdfffffffffffffffff 7df8009fffffffffffffffff
        fffdf01fffffffffffffffff fffff11fffffffffffffffff fffff11fffffffffffffffff fff7e11fffffffffffffffff
        fffb000fdfffffffffffffff fffdfc709fffffffffffffff fffffff11fffffffffffffff fffffff11ffffffffffffff7
        fffffff11ffffffffffffff3 fffffff11ffffffffffffff1 fffffff11ffffffffffffff1 d7e7c7c13ffffffffffffff9""",
    ),
    "a wall that begins at a gatehouse": (
        """.=0:0:8:0 a=317:400:8:78 b=317:10000000:8:78 c=0:400300:106:0 d=0:100:98:0 e=0:300:106:0 f=262:100:98:46""",
        """...abb ...cdd ...edd ...cdd ...edd ...cdd ...edd ...cdd ...cdd ...fff ...fff ...fff""",
        """fffff1009ff7 fffff1003ff3 fffff10e5ff1 fffff100bff1 fffff10e5ff1 fffff100bff1 fffff10e5ff1 fffff1009ff1
        fffff1003ff9 fffff11e7ffd fffff11fffff fffff55fffff""",
    ),
}


def piece(name):
    """The words of such a piece."""
    legend, land, steps, *_ = {**PIECES, **CLIMBED}[name]
    legend = dict(entry.split("=") for entry in legend.split())
    found = []
    for letters, links in zip(rows(land), rows(steps), strict=True):
        lies = [legend[c].split(":", 1) for c in letters]
        found.append(
            [f"{links[2 * i : 2 * i + 2]}:{n}:1:{rest}" for i, (n, rest) in enumerate(lies)]
        )
    return found


def real(name):
    m = ways.Ways()
    m.read(page(piece(name)))
    return m


def inner(m, name):
    """{tile: the steps that lead off it} for all tiles of a piece but those at its rim."""
    words = piece(name)
    tiles = [(x, y) for y in range(1, len(words) - 1) for x in range(1, len(words[0]) - 1)]
    return {tile: m.link[ways.cell(spot(*tile))] for tile in tiles}


def standing(name):
    """The list of the buildings on a piece, and the list of those of which only a part lies on it."""
    corners = dict(entry.split(":") for entry in PIECES[name][4].split())
    found = {}
    for y, line in enumerate(piece(name)):
        for x, word in enumerate(line):
            _, number, _, _, _, kind = word.split(":")
            if number != "0" and number not in found:
                at = map(int, corners[number].split(",")) if number in corners else (x, y)
                found[number] = int(number), 2, int(kind), spot(*at)
    every = sorted(found.values())
    return buildings(*every), buildings(*(one for one in every if str(one[0]) in corners))


def test_a_real_farmer_walks_tile_by_tile_as_reckoned():
    # from the stockpile to his farm, in a match of 25.12.2026 (heer2.sav); the steps are those the game had put down
    tiles = real("an apple farm and huts").way(FARMER, spot(12, 9), spot(2, 2)).tiles
    steps = [
        ways.STEPS.index((b[0] - a[0], b[1] - a[1])) for a, b in zip(tiles, tiles[1:], strict=False)
    ]
    assert "".join(map(str, steps)) == "65665666700000007"


@pytest.mark.parametrize(
    "goal",
    [spot(3, 0), spot(6, 0), (0, 0), (-1, 200), (200, 400)],
    ids=["on a rock", "behind water", "outside the diamond", "west of the map", "south of the map"],
)
def test_where_nobody_gets_there_is_no_way(goal):
    m, at = board("A..#.~..")
    assert m.way(ARCHER, at["A"], goal) is None


def test_who_stands_outside_the_map_has_no_way():
    m, at = board("A..")
    x, y = spot(1, 0)
    for outside in ((0, 0), (x + 404, y - 1), (x - 404, y + 1)):
        assert m.way(ARCHER, outside, at["A"]) is None
        assert m.way(ARCHER, at["A"], outside) is None
    assert m.way(ARCHER, at["A"], (1000, 1000), team={2}) is None


# On a slanting step the list of units names a unit at times on the tile at the corner. A tree may stand there.
BY_THE_TREE = """.........
                 .........
                 ...t..#.B
                 .........
                 ........."""


@pytest.mark.parametrize(
    ("goal", "first"),
    [((3, 0), (3, 1)), ((8, 2), (4, 2)), ((3, 4), (3, 3)), ((0, 2), (2, 2))],
    ids=["north", "east", "south", "west"],
)
def test_who_is_named_on_a_tree_sets_out_beside_it_on_the_side_of_his_goal(goal, first):
    m, _ = board(BY_THE_TREE)
    way = m.way(ARCHER, spot(3, 2), spot(*goal))
    assert (way.tiles[0], way.tiles[-1]) == (spot(*first), spot(*goal))


@pytest.mark.parametrize(
    "more",
    [{}, {"closed": [spot(5, 1), spot(5, 3)]}, {"alone": True}, {"state": RECRUIT}],
    ids=["in a group", "tiles taken for blocked", "alone", "a recruit"],
)
def test_from_there_on_he_walks_like_anybody_else(more):
    m, at = board(BY_THE_TREE)
    m.crowd(crowd((ARCHER, spot(6, 1)), (ARCHER, spot(6, 3))))
    way = m.way(ARCHER, spot(3, 2), at["B"], **more)
    other = m.way(ARCHER, spot(4, 2), at["B"], **more)
    assert (way.tiles, way.when) == (other.tiles, other.when)


def test_from_a_tree_each_of_several_goals_gets_the_way_on_its_side():
    m, at = board(BY_THE_TREE)
    goals = [spot(3, 0), at["B"], spot(3, 4), spot(0, 2), spot(6, 2)]
    found = m.ways(ARCHER, spot(3, 2), goals)
    assert list(found) == goals
    assert found.pop(spot(6, 2)) is None  # a rock
    for goal, way in found.items():
        assert way.tiles == m.way(ARCHER, spot(3, 2), goal).tiles


def test_tiles_may_come_from_a_generator_that_runs_only_once():
    m, at = board(BY_THE_TREE)
    goals, shut = [spot(3, 0), at["B"]], [spot(2, 1), spot(5, 1)]
    for start in (spot(3, 2), spot(4, 2)):  # from the tree there are two ways to look for
        once = m.ways(ARCHER, start, iter(goals), closed=iter(shut))
        assert [way.tiles for way in once.values()] == [
            way.tiles for way in m.ways(ARCHER, start, goals, closed=shut).values()
        ]
    trail, places = seen(spot(3, 1), spot(6, 1)), [spot(0, 1), spot(2, 1), spot(8, 1)]
    for starts, ends in ((None, places), (places, None), (places, places)):
        once = m.fits(ARCHER, trail, starts and iter(starts), ends and iter(ends))
        both = m.fits(ARCHER, trail, starts, ends)
        assert (
            [(walk["from"], walk["to"]) for walk in once]
            == [(walk["from"], walk["to"]) for walk in both]
            != []
        )


def test_who_is_named_on_a_tree_does_not_get_through_a_foreign_gate_either():
    m, at = behind_the_gate(4, GATEWAY.replace("A..", "t.."))
    assert m.way(ARCHER, spot(0, 0), at["B"], team={2, 3}) is None
    assert m.way(ARCHER, spot(0, 0), at["B"], team={3, 4}) is not None


def test_only_beside_a_tile_where_nobody_can_stand_one_looks_for_the_unit():
    pit = board("... .A. ..B", high={(1, 1): 60})  # open ground too deep to climb out
    rock = board("##### ##A## #####".replace("A", "#") + " ....B")
    assert pit[0].way(ARCHER, pit[1]["A"], pit[1]["B"]) is None
    assert rock[0].way(ARCHER, spot(2, 1), rock[1]["B"]) is None  # in the middle of a rock
    assert rock[0].way(ARCHER, spot(2, 2), rock[1]["B"]).tiles[0] == spot(2, 3)
    assert rock[0].footing(spot(2, 1), rock[1]["B"]) == spot(2, 1)
    assert rock[0].footing(rock[1]["B"], spot(0, 3)) == rock[1]["B"]


def test_a_step_that_leads_only_one_way_is_taken_only_that_way():
    m, at = board("A...B", less={(2, 0): [2]})  # no step to the east there
    assert m.way(ARCHER, at["A"], at["B"]) is None
    assert m.way(ARCHER, at["B"], at["A"]).tiles == [spot(x, 0) for x in (4, 3, 2, 1, 0)]


@pytest.mark.parametrize("slant", [0, 1], ids=["straight", "diagonal"])
@pytest.mark.parametrize("kind", [ARCHER, KNIGHT])
def test_a_tile_taken_for_blocked_closes_the_only_way(kind, slant):
    m = board("\n".join("#" * n + "." + "#" * (4 - n) for n in range(5)) if slant else ".....")[0]
    line = [spot(n, slant * n) for n in range(5)]
    assert m.way(kind, line[0], line[4]).tiles == line
    assert m.way(kind, line[0], line[4], closed=[line[0]]).tiles == line  # he stands there himself
    for tile in line[1:]:
        assert m.way(kind, line[0], line[4], closed=[tile]) is None


def test_the_search_goes_around_tiles_taken_for_blocked():
    drawing = """A...B
                 ....."""
    m, at = board(drawing)
    assert spot(2, 0) not in m.way(ARCHER, at["A"], at["B"], closed=[spot(2, 0)]).tiles


def corridor(steps, wall=None):
    """A map with a way of so many steps, one tile wide and all of them straight, and where it begins and ends. `wall`:
    the number of the tile where a wall stands across it."""
    x, y, east = 0, 0, 1
    tiles = [(x, y)]
    while len(tiles) <= steps:
        if y % 2 or not 0 <= x + east < 80:
            y += 1
            east = -east if y % 2 else east
        else:
            x += east
        tiles.append((x, y))
    drawing = [["#"] * 80 for _ in range(y + 1)]
    for x, y in tiles:
        drawing[y][x] = "."
    across = [tiles[wall]] if wall else []
    for x, y in across:
        drawing[y][x] = "w"
    high, less = dict.fromkeys(across, 98), dict.fromkeys(tiles, (1, 3, 5, 7))
    m, _ = board("\n".join(map("".join, drawing)), high=high, less=less)
    return m, spot(*tiles[0]), spot(*tiles[-1])


@pytest.mark.parametrize(
    ("steps", "alone", "found"),
    [(798, False, True), (799, False, False), (800, True, True), (801, True, False)],
)
def test_how_long_a_way_may_be(steps, alone, found):
    # source: 0x00497740 spreads no further than the number 799, a plan of steps (0x004A97D0) has room for 800
    m, start, goal = corridor(steps)
    way = m.way(ARCHER, start, goal, alone=alone)
    assert (way is not None and len(way.tiles) - 1 == steps) is found


def test_a_group_counts_a_diagonal_step_twice_and_a_soldier_on_his_own_goes_on():
    # three rows of tiles that touch only at their corners: 451 steps, but the game counts a diagonal one twice
    zig, zag, turn, back = ".#" * 75, "#." * 75, "#" * 149 + ".", "." + "#" * 149
    m, _ = board("\n".join([zig, zag, turn, zag, zig, back, zig, zag]))
    start, goal = spot(0, 0), spot(149, 7)
    assert m.way(ARCHER, start, goal) is None
    assert len(m.way(ARCHER, start, goal, alone=True).tiles) == 452


@pytest.mark.parametrize(
    ("kind", "drawing"),
    [
        (ARCHER, "....#... ..#.#.#. .##...#. ....#..."),
        (KNIGHT, "........ #....... wwwwww.. ........"),  # he goes around the wall
        (ARCHER, "mmm..#.. mmm.##.. mmm..... mmm..#.."),  # he wades out of the moat
    ],
    ids=["on open ground", "around a wall", "out of a moat"],
)
def test_ways_to_several_goals_are_those_to_each_of_them(kind, drawing):
    m, _ = board(drawing)
    start, goals = spot(0, 0), [spot(x, y) for y in range(4) for x in range(8)]
    several = m.ways(kind, start, goals)
    singly = {goal: m.way(kind, start, goal) for goal in goals}
    assert {g: w and w.tiles for g, w in several.items()} == {
        g: w and w.tiles for g, w in singly.items()
    }


def test_the_nearest_goal_is_the_one_reached_first():
    drawing = """B#A....C
                 .#......
                 ........"""
    m, at = board(drawing)
    assert m.nearest(ARCHER, at["A"], [at["B"], at["C"]]).tiles[-1] == at["B"]
    assert m.nearest(ARCHER, at["A"], [spot(1, 0)]) is None


def test_the_nearest_goal_is_looked_for_as_any_other_way_is():
    drawing = """B#A....C
                 .#......
                 ........"""
    m, at = board(drawing)
    goals = [at["B"], at["C"]]
    assert m.nearest(ARCHER, at["A"], goals, closed=[spot(1, 2)]).tiles[-1] == at["C"]
    slow = m.way(ARCHER, at["A"], at["B"], alone=True, state=IDLE).ticks
    assert m.nearest(ARCHER, at["A"], goals, alone=True, state=IDLE).ticks == slow
    assert m.nearest(ARCHER, at["A"], goals).ticks < slow


def test_onto_a_tile_with_a_step_in_and_none_out_only_the_straight_course_leads():
    # else the game walks back from the goal, over the steps that lead off the tiles (0x004A97D0)
    m, at = board("A#.B\n....", less={(3, 0): [4, 5, 6]})
    assert m.way(ARCHER, at["A"], at["B"]) is None
    assert m.way(ARCHER, spot(2, 0), at["B"]).tiles == [spot(2, 0), at["B"]]


def test_a_knight_has_no_way_where_only_the_wall_leads_back():
    m, at = board("A#wB\n....", less={(3, 0): [4, 5]})
    assert spot(2, 0) in m.way(ARCHER, at["A"], at["B"]).tiles
    assert m.way(KNIGHT, at["A"], at["B"]) is None


def test_from_the_middle_of_a_stockpile_only_the_straight_course_leads_off():
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, STOCKPILE, spot(5, 5)), (6, 2, HUT, spot(12, 4))))
    assert m.way(PEASANT, spot(6, 5), spot(10, 5)) is not None
    assert m.way(PEASANT, spot(6, 5), spot(17, 5)) is None  # the hut lies in the way


# ---- walls and gates

WALL = """A.......
          #.......
          wwwwwww.
          ........
          B......."""


def test_a_foot_soldier_walks_over_a_wall_and_a_knight_around_it():
    m, at = board(WALL)
    assert walked(m.way(SWORDSMAN, at["A"], at["B"]), WALL)[2] == "w*wwwww."
    assert walked(m.way(KNIGHT, at["A"], at["B"]), WALL)[2] == "wwwwwww*"


def test_on_his_way_around_the_wall_a_knight_heeds_rocks_and_tiles_taken_for_blocked():
    drawing = """A.......
                 #.......
                 wwwwww..
                 ...#....
                 .#.#.#..
                 B#...#.."""
    m, at = board(drawing)
    way = m.way(KNIGHT, at["A"], at["B"]).tiles
    assert spot(6, 2) in way
    for one, two in zip(way, way[1:], strict=False):
        assert m.way(ARCHER, one, two).tiles == [one, two]
    way = m.way(KNIGHT, at["A"], at["B"], closed=[spot(6, 2)]).tiles
    assert spot(6, 2) not in way and spot(7, 2) in way


def test_a_knight_goes_over_the_wall_when_there_is_no_way_around():
    drawing = """A..
                 #..
                 www
                 B.."""
    m, at = board(drawing)
    assert walked(m.way(KNIGHT, at["A"], at["B"]), drawing) == rows("*.. #*. w*w *..")


def test_a_knight_who_must_go_over_the_wall_goes_through_the_crowd_there():
    drawing = """A..
                 #..
                 www
                 B.."""
    m, at = board(drawing)
    m.crowd(crowd((ARCHER, spot(1, 2))))
    assert walked(m.way(KNIGHT, at["A"], at["B"], alone=True), drawing) == rows("*.. #*. w*w *..")


def test_a_knight_takes_the_straight_course_even_over_a_wall():
    drawing = """A...
                 www.
                 B..."""
    m, at = board(drawing)
    assert spot(0, 1) in m.way(KNIGHT, at["A"], at["B"]).tiles


def test_the_kinds_of_units_that_are_not_sent_onto_a_wall():
    m, _ = board(WALL)
    not_sent = {kind for kind in UNITS if m.way(kind, spot(2, 1), spot(2, 2)) is None}
    assert not_sent == {28, 29, 39, 40, 41, 58, 59, 74, 77}  # source: ABLE_TO_CLIMB_TOWERS


def test_a_knight_goes_through_the_gate_where_the_short_way_leads_over_the_wall():
    drawing = """A...........
                 #...........
                 wwwwww#ggggg
                 ......#ggggg
                 ......#ggggg
                 ......#ggggg
                 ......#ggggg
                 B..........."""
    m, at = board(drawing)
    assert "w*wwww#ggggg" in walked(m.way(ARCHER, at["A"], at["B"]), drawing)
    assert "wwwwww#*gggg" in walked(m.way(KNIGHT, at["A"], at["B"]), drawing)


GATEWAY = """A.........
             ##ggggg###
             ##ggggg###
             ##ggggg###
             ##ggggg###
             ##ggggg###
             B........."""
AND_ANOTHER_WAY = """A............
                     ##ggggg#####.
                     ##ggggg#####.
                     ##ggggg#####.
                     ##ggggg#####.
                     ##ggggg#####.
                     B............"""


def behind_the_gate(owner, drawing=GATEWAY):
    m, at = board(drawing)
    assert m.build(buildings((9, owner, GATE, spot(2, 1)))) == ([], [])
    return m, at


def test_the_gates_of_all_but_ones_own_team_are_closed():
    m, at = behind_the_gate(owner=4)
    assert m.way(ARCHER, at["A"], at["B"], team={2, 3}) is None
    assert m.way(ARCHER, at["A"], at["B"], team={3, 4}) is not None
    assert m.way(ARCHER, at["A"], at["B"]) is not None


def test_the_gates_and_bridges_of_everybody_else():
    m, _ = behind_the_gate(owner=4)
    gate = {ways.cell(spot(x, y)) for x in range(2, 7) for y in range(1, 6)}
    assert m.gates({2, 3}) == gate and m.gates({2, 4}) == set()
    m.build(
        buildings((9, 4, GATE, spot(2, 1)), (8, 4, BRIDGE, spot(3, 7)), (7, 4, KEEP, spot(20, 20)))
    )
    bridge = {ways.cell(spot(x, y)) for x in range(3, 8) for y in range(7, 12)}
    assert m.gates({2, 3}) == gate | bridge


def test_a_gate_whose_owner_no_list_has_told_yet_counts_as_open():
    m, at = board(GATEWAY)
    assert m.way(ARCHER, at["A"], at["B"], team={2, 3}) is not None


def test_onto_a_foreign_gate_one_gets_from_the_wall_only():
    drawing = """.##ggggg##.
                 .##ggggg##.
                 .wwgggggww.
                 .##ggggg##.
                 .##ggggg##.
                 ..........."""
    m, _ = board(
        drawing, less={(x, y): (0, 1, 2, 3, 4, 5, 6, 7) for x in (0, 10) for y in range(5)}
    )
    m.build(buildings((9, 4, GATE, spot(3, 0))))
    ground, gate, west, east = spot(5, 5), spot(5, 3), spot(1, 2), spot(9, 2)
    assert m.way(ARCHER, ground, gate, team={2}) is None
    assert m.way(ARCHER, ground, gate, team={4}) is not None
    assert m.way(ARCHER, west, east, team={2}) is not None  # over the top of it, from wall to wall
    assert m.way(ARCHER, west, spot(2, 1), team={2}) is None  # a rock: no way whoever asks


def test_the_passage_of_a_foreign_gate_does_not_bar_the_way_along_its_top():
    drawing = """.##ggggg##.
                 .##ggggg##.
                 .##ggggg##.
                 .##ggggg##.
                 .wwgggggww.
                 ..........."""
    m, _ = board(drawing, less={(x, y): range(8) for x in (0, 10) for y in range(5)})
    m.build(buildings((9, 4, GATE, spot(3, 0))))
    top = {spot(x, y) for x in range(3, 8) for y in range(5)}
    front = {spot(x, 4) for x in range(3, 8)}  # below it lies the passage
    assert m.way(ARCHER, spot(1, 4), spot(9, 4), team={2}, closed=top - front) is not None
    assert m.way(ARCHER, spot(5, 4), spot(5, 3), team={2}, closed=top - {spot(5, 4), spot(5, 3)})


def test_through_a_foreign_open_gate_one_walks_when_there_is_another_way_in():
    m, at = behind_the_gate(4, AND_ANOTHER_WAY)
    assert spot(2, 3) in m.way(ARCHER, at["A"], at["B"], team={2, 3}).tiles


def test_a_foreign_gate_stays_shut_though_a_moat_leads_around_it():
    m, at = behind_the_gate(4, GATEWAY.replace("##ggggg", "m#ggggg"))
    assert m.way(ARCHER, at["A"], at["B"], team={4}) is not None
    assert m.way(ARCHER, at["A"], at["B"], team={2}) is None


def test_a_knight_goes_through_a_gate_and_not_the_long_way_around():
    m, at = behind_the_gate(2, AND_ANOTHER_WAY)
    assert spot(2, 3) in m.way(KNIGHT, at["A"], at["B"], team={2}).tiles


# ---- over the walls: assassins who climb. source: 0x004A9B20 with 0x00498400 (which way), UpdateAssassin 0x005744D0 (how
# long)

COURT = """.........
           ..wwwww..
           ..w...w..
           A.w.B.w..
           ..w...w..
           ..wwwww..
           ........."""


def walled(drawing, rise=90, letters="wc", **more):
    """A drawing whose walls stand so high above the ground, as in the game: no step leads up to them. With a "g" among the
    `letters` the gates are shut."""
    places = [
        (x, y) for y, line in enumerate(rows(drawing)) for x, c in enumerate(line) if c in letters
    ]
    return board(drawing, high=dict.fromkeys(places, 8 + rise), **more)


def test_an_assassin_climbs_into_a_walled_court_and_nobody_else_gets_in():
    m, at = walled(COURT)
    way = m.way(ASSASSIN, at["A"], at["B"], climbs=True)
    # reckoned by hand after the two steps of the game (0x00498400, 0x004A97D0): several ways take four steps
    assert walked(way, COURT)[3:5] == ["*.w.*.w..", ".***..w.."]
    assert m.way(SLAVE, at["A"], at["B"], climbs=True) is None


def test_he_climbs_only_when_he_is_sent_to():
    m, at = walled(COURT)  # hands.py sends him to walk
    assert m.way(ASSASSIN, at["A"], at["B"]) is None
    assert m.way(ASSASSIN, at["A"], at["B"], alone=True) is None
    assert m.ways(ASSASSIN, at["A"], [at["B"]]) == {at["B"]: None}


@pytest.mark.parametrize(
    ("others", "climbs"), [([ASSASSIN, ASSASSIN], True), ([ASSASSIN, ARCHER], False)]
)
def test_with_others_among_them_assassins_do_not_climb(others, climbs):
    m, at = walled(COURT)
    way = m.way(ASSASSIN, at["A"], at["B"], group=others, climbs=True)
    assert (way is not None) is climbs


# reckoned tick by tick after UpdateAssassin (k9_dauer.py): hook and climb, then the slide; 60 is a low wall, 90 a high one, 98
# a crenel on it. source: 0x005744D0
@pytest.mark.parametrize(
    ("rise", "up", "down"),
    [
        (17, 95, 1),
        (35, 95, 2),
        (36, 95, 2),
        (44, 119, 4),
        (45, 143, 4),
        (48, 152, 5),
        (55, 173, 7),
        (60, 209, 8),
    ]
    + [
        (69, 236, 10),
        (70, 271, 10),
        (90, 373, 15),
        (98, 418, 17),
        (159, 685, 33),
        (160, 720, 33),
        (247, 1128, 55),
    ],
)
def test_how_long_he_climbs(rise, up, down):
    m, at = walled("A.w.B", rise)
    assert m.way(ASSASSIN, at["A"], at["B"], climbs=True).climbs == {1: (up, 0), 2: (36, down)}


def test_while_he_climbs_he_stands_at_the_foot_of_the_wall():
    m, at = walled("A.w.B")
    way = m.way(ASSASSIN, at["A"], at["B"], climbs=True)
    foot, top, below = (spot(x, 0) for x in (1, 2, 3))
    # a tile takes 16 ticks, and he comes onto the next one to the east after 8; 2 more before he does something new
    up = 16 + 2 + 373
    down = up + 2 + 36
    assert way.when == [0, 8, up, down, down + 15 + 8]
    assert way.ticks == down + 15 + 16
    seen = [way.at(ticks) for ticks in (8, up - 1, up, down - 1, down, down + 22)]
    assert seen == [foot, foot, top, top, below, below]


def test_many_climb_at_one_place_one_soon_after_the_other():
    m, at = walled(COURT)
    way = m.way(ASSASSIN, at["A"], at["B"], climbs=True)
    marched = m.march({n: way for n in range(1, 4)})
    first, *others = (marched[n].ticks for n in range(1, 4))
    assert first == way.ticks < min(others) < max(others) < way.ticks + 3 * 16


def test_up_a_wall_he_climbs_straight_and_never_slantwise():
    drawing = """A#..
                 #w..
                 ...B"""
    m, at = walled(drawing)
    assert m.way(ASSASSIN, at["A"], at["B"], climbs=True) is None
    m, at = walled(drawing.replace("A#", "A."))
    assert m.way(ASSASSIN, at["A"], at["B"], climbs=True) is not None


def test_where_a_merlon_stands_nobody_climbs():
    drawing = """A........
                 ccccccwcc
                 B........"""
    m, at = walled(drawing)
    assert walked(m.way(ASSASSIN, at["A"], at["B"], climbs=True), drawing)[1] == "cccccc*cc"
    m, at = walled(drawing.replace("w", "c"))
    assert m.way(ASSASSIN, at["A"], at["B"], climbs=True) is None


@pytest.mark.parametrize(("beside", "gets_in"), [("##", False), ("w#", False), ("ww", True)])
def test_onto_a_gatehouse_he_gets_only_from_the_wall_beside_it(beside, gets_in):
    drawing = """A.........
                 #1ggggg###
                 ##ggggg###
                 ##ggggg###
                 ##ggggg###
                 ##ggggg2##
                 B........."""
    m, at = walled(drawing.replace("1", beside[0]).replace("2", beside[1]), letters="wg")
    way = m.way(ASSASSIN, at["A"], at["B"], climbs=True)
    assert (way is not None) is gets_in


def test_beside_a_house_nobody_climbs():
    # source: 0x00498400 asks for the number of a building on either tile
    drawing = """A.bbbbb
                 ..bbbbb
                 ##bbbbb
                 ##bbbbb
                 ##bbbbb
                 wwwwwww
                 ......B"""
    m, at = walled(drawing)
    assert m.way(ASSASSIN, at["A"], at["B"], climbs=True) is None
    m, at = walled(drawing.replace("##bbbbb", "..bbbbb"))
    assert m.way(ASSASSIN, at["A"], at["B"], climbs=True) is not None


def test_from_a_moat_nobody_climbs():
    m, at = walled("mwB .w.")
    assert m.way(ASSASSIN, spot(0, 0), at["B"], climbs=True) is None
    assert m.way(ASSASSIN, spot(0, 1), at["B"], climbs=True) is not None


def test_into_a_moat_behind_the_wall_nobody_climbs_down():
    m, at = walled("A.wmB")
    assert m.way(ASSASSIN, at["A"], at["B"], climbs=True) is None


def test_he_goes_on_foot_where_the_game_finds_such_a_way_and_else_over_the_wall():
    # source: 0x004A9B20 - for a goal two tiles off it looks at (2 + 4) * (2 + 4) * 10 = 360 tiles
    far = 179
    drawing = "\n".join(["." * (far + 1), "w" * far + ".", "." * (far + 1)])
    straight = {(x, y): (1, 3, 5, 7) for x in range(far + 1) for y in range(3)}
    m, _ = walled(drawing, less=straight)
    found = m.ways(ASSASSIN, spot(0, 0), [spot(1, 2), spot(0, 2)], climbs=True)
    assert len(found[spot(1, 2)].tiles) == 360 and not found[spot(1, 2)].climbs
    assert found[spot(0, 2)].tiles == [spot(0, 0), spot(0, 1), spot(0, 2)]


@pytest.mark.parametrize(
    ("steps", "wall", "found"),
    [(798, None, True), (799, None, False), (400, 9, True), (401, 9, False)],
)
def test_how_far_he_looks_for_a_way(steps, wall, found):
    # source: 0x00497740 spreads no further than the number 799, over walls 0x00498400 no further than 400
    m, start, goal = corridor(steps, wall)
    way = m.way(ASSASSIN, start, goal, climbs=True)
    assert (way is not None and len(way.tiles) - 1 == steps) is found


def test_over_walls_a_slanting_step_counts_no_more_than_a_straight_one():
    # rows of tiles that touch only at their corners, and a wall between the second and the third: 300 steps
    zig, zag, turn = ".#" * 75, "#." * 75, "#" * 149 + "w"
    m, _ = walled("\n".join([zig, zag, turn, zag, zig]))
    assert len(m.way(ASSASSIN, spot(0, 0), spot(0, 4), climbs=True).tiles) == 301


def test_a_real_assassin_goes_over_the_wall_as_the_game_planned_it():
    # unit 768 of "Tiberias 4 LUL": there is no way on foot into the castle
    m = real("a wall and a gate that is shut")
    goal = spot(1, 11)
    way = m.way(ASSASSIN, spot(5, 15), goal, climbs=True)
    there = [
        (5, 15),
        (6, 14),
        (7, 13),
        (8, 12),
        (9, 11),
        (10, 10),
        (11, 9),
        (10, 8),
        (9, 7),
        (8, 6),
        (7, 5),
        (6, 4),
        (5, 3),
    ]
    there += [
        (4, 2),
        (3, 1),
        (2, 0),
        (1, 0),
        (0, 1),
        (0, 2),
        (1, 3),
        *((1, y) for y in range(4, 12)),
    ]
    assert way.tiles == [spot(*tile) for tile in there]
    assert way.climbs == {15: (418, 0)}  # onto a crenel
    assert m.way(ASSASSIN, spot(5, 15), goal) is None


def test_a_real_assassin_climbs_down_where_the_game_planned_it_though_there_is_a_way_on_foot():
    # unit 745 of "zigeuner laurin": the search on foot met the goal, but on his way back the game takes climbs as well
    m = real("a wall that begins at a gatehouse")
    way = m.way(ASSASSIN, spot(5, 11), spot(0, 0), climbs=True)
    assert way.tiles == [
        spot(*tile)
        for tile in [*((5, y) for y in range(11, 3, -1)), (4, 3), (3, 2), (2, 2), (1, 1), (0, 0)]
    ]
    assert way.climbs == {9: (36, 17)}
    assert not m.way(ASSASSIN, spot(5, 11), spot(0, 0)).climbs


def test_a_foreign_gate_shuts_before_him_and_he_climbs_over_it():
    m, at = behind_the_gate(owner=4)
    open_to_him = m.way(ASSASSIN, at["A"], at["B"], team={4}, climbs=True)
    assert not m.way(
        ASSASSIN, at["A"], at["B"], climbs=True
    ).climbs  # as long as nobody says whose gate it is
    way = m.way(ASSASSIN, at["A"], at["B"], team={2, 3}, climbs=True)
    assert way.tiles == open_to_him.tiles and not open_to_him.climbs
    onto, off = (way.tiles.index(tile) for tile in (spot(2, 1), spot(2, 5)))
    assert way.climbs == {onto - 1: (373, 0), off: (36, 15)}


def test_before_a_foreign_drawbridge_that_goes_up_he_gets_no_further():
    drawing = """A.........
                 ##bbbbb###
                 ##bbbbb###
                 ##bbbbb###
                 ##bbbbb###
                 ##bbbbb###
                 ##ggggg###
                 ##ggggg###
                 ##ggggg###
                 ##ggggg###
                 ##ggggg###
                 B........."""
    m, at = board(drawing)
    m.build(buildings((9, 4, GATE, spot(2, 6)), (5, 4, BRIDGE, spot(2, 1))))
    assert m.way(ASSASSIN, at["A"], at["B"], team={4}, climbs=True) is not None
    assert m.way(ASSASSIN, at["A"], at["B"], team={2}, climbs=True) is None
    assert m.way(ASSASSIN, at["A"], spot(4, 1), team={2}, climbs=True) is None  # not even onto it


def test_with_a_gate_shut_from_the_first_he_climbs_the_wall_beside_it():
    drawing = GATEWAY.replace("##ggggg###", "#wggggg###")
    m, at = walled(drawing, letters="w")
    m.build(buildings((9, 4, GATE, spot(2, 1))))
    gate = [spot(x, y) for x in range(2, 7) for y in range(1, 6)]
    way = m.way(ASSASSIN, at["A"], at["B"], team={2}, closed=gate, climbs=True)
    assert walked(way, drawing)[3] == "#*ggggg###"
    assert len(way.climbs) == 2


TOPS = """A....
          wwwww
          wwccw
          ....."""


def left_over(m, *steps):
    """Steps onto a merlon that the game has left when it was built (it takes them away from the merlon's side only)."""
    for one, two in steps:
        d = ways.OFF.index(ways.cell(spot(*two)) - ways.cell(spot(*one)))
        m.link[ways.cell(spot(*one))] |= 1 << d


def test_a_step_left_over_onto_a_merlon_costs_the_game_one_order_and_no_way():
    """On the way back from below the merlon the game comes onto it and no further: that order is lost, but the step is
    taken away, and the next one gets there. source: 0x004A97D0, 0x00499DC0"""
    m, at = walled(TOPS)
    clean = m.way(ASSASSIN, at["A"], spot(2, 3), climbs=True).tiles
    left_over(m, ((1, 1), (2, 2)), ((2, 1), (2, 2)), ((1, 2), (2, 2)), ((3, 1), (2, 2)))
    before = m.link[:]
    assert m.way(ASSASSIN, at["A"], spot(2, 3), climbs=True).tiles == clean
    # by hand after the game's own search, the merlon left out
    assert clean == [spot(*place) for place in ((0, 0), (0, 1), (1, 2), (1, 3), (2, 3))]
    assert m.link == before


def test_only_a_step_that_leads_one_way_is_taken_away():
    m, at = walled("""..m.
                      Awwm
                      .wm.""")
    top, goal, beside = (spot(*place) for place in ((1, 1), (2, 1), (1, 2)))
    m.link[ways.cell(goal)] &= ~(1 << 6)  # no step leads back west any more
    # so he comes onto it by the other top, from which one leads there and back
    assert m.way(ASSASSIN, at["A"], goal, climbs=True).tiles == [at["A"], top, beside, goal]


def test_where_the_game_cannot_take_the_step_away_every_order_is_lost():
    m, at = walled(TOPS)
    left_over(
        m, ((1, 2), (2, 2)), ((2, 2), (3, 2))
    )  # from one merlon onto the next: it only looks at open tiles
    assert m.way(ASSASSIN, at["A"], spot(3, 3), climbs=True) is None
    # ... until somebody is sent below the first of them
    both = m.ways(ASSASSIN, at["A"], [spot(2, 3), spot(3, 3)], climbs=True)
    assert [len(way.tiles) for way in both.values()] == [5, 6]


def test_of_several_goals_the_one_over_the_low_wall_is_the_nearest():
    drawing = """..w..A..w..
                 ..w.....w.."""
    m, at = board(drawing, high={(2, 0): 98, (2, 1): 98, (8, 0): 68, (8, 1): 68})
    west, east = spot(1, 0), spot(9, 1)
    found = m.ways(ASSASSIN, at["A"], [west, east], climbs=True)
    assert {goal: way.tiles for goal, way in found.items()} == {
        goal: m.way(ASSASSIN, at["A"], goal, climbs=True).tiles for goal in (west, east)
    }
    assert m.nearest(ASSASSIN, at["A"], [west, east], climbs=True).tiles[-1] == east


def test_the_steps_and_the_ticks_of_a_climb_for_a_search_of_her_own():
    drawing = """.c.
                 .w.
                 .m."""
    m, _ = walled(drawing)
    steep, top = m.steep(), ways.cell(spot(1, 1))
    climbs = {d: steep[top + off] >> (d + 4) % 8 & 1 for d, off in enumerate(ways.OFF)}
    assert [d for d, up in climbs.items() if up] == [
        2,
        6,
    ]  # from the east and the west, not from the moat in the south
    assert [d for d in range(8) if steep[top] >> d & 1] == [2, 6]
    corner, merlon, ground, below, moat = (
        ways.cell(spot(*place)) for place in ((0, 0), (1, 0), (0, 1), (0, 2), (1, 2))
    )
    assert m.hangs(ground, top) == (373, 0) and m.hangs(top, ground) == (36, 15)
    for one, two in ((moat, top), (top, moat), (corner, merlon), (ground, below)):
        assert m.hangs(one, two) is None


LOW_WALL = """A.w.B
              ..w.."""


def test_the_steps_over_walls_are_reckoned_once_as_long_as_the_map_stays_as_it_is(monkeypatch):
    m, _ = walled(LOW_WALL)
    up, back, top = m.steep(), m.steep(back=True), ways.cell(spot(2, 0))
    assert up[top] != m.link[top] and back[top] != m.link[top]
    m.steep()[top] = 0  # what somebody does with his copy
    # from now on nothing looks like a wall to whoever reckons anew
    monkeypatch.setattr(ways, "WALL", 0)
    assert m.steep() == up and m.steep(back=True) == back


@pytest.mark.parametrize(
    ("table", "tile", "what"), [("link", "A", 0), ("logic", "B", ways.WALL), ("number", "B", 7)]
)
def test_on_another_map_the_steps_over_walls_are_reckoned_anew(monkeypatch, table, tile, what):
    m, at = walled(LOW_WALL)
    up = m.steep()
    monkeypatch.setattr(ways, "WALL", 0)
    getattr(m, table)[ways.cell(at[tile])] = what
    assert m.steep() == m.link != up


def test_the_steps_over_walls_of_somebody_else_are_his_own(monkeypatch):
    m, at = walled(LOW_WALL)
    up, his = m.steep(), m.link[:]
    his[ways.cell(at["A"])] = 0
    monkeypatch.setattr(ways, "WALL", 0)
    assert m.steep(link=his) == his != up


def test_a_wall_is_narrow_for_nobody_who_climbs():
    drawing = """.....w.....
                 .....w.....
                 A.#..w....B
                 ..#..w.....
                 ..#..w....."""
    m, at = walled(drawing)
    way = m.way(ASSASSIN, at["A"], at["B"], climbs=True)
    assert m.narrowest(way, climbs=True) == (spot(2, 1), [spot(2, 0), spot(2, 1)])


# ---- who stands in the way

ROCK = """.....
          A.#.B
          ....."""


@pytest.mark.parametrize(
    ("who", "around"),
    [
        ({"kind": ARCHER, "alone": True}, True),
        ({"kind": ARCHER}, False),
        ({"kind": ARCHER, "state": RECRUIT}, True),
        ({"kind": SLAVE, "state": DIGGING}, True),
        ({"kind": SLAVE, "state": FILLING}, True),
        ({"kind": PEASANT, "alone": True}, False),
        ({"kind": CATAPULT, "alone": True}, False),
    ],
    ids=[
        "a soldier sent alone",
        "a group",
        "a recruit",
        "digging",
        "filling",
        "a worker",
        "an engine",
    ],
)
def test_who_goes_around_those_who_stand_in_the_way(who, around):
    m, at = board(ROCK)
    m.crowd(crowd((ARCHER, spot(2, 2))))
    expected = "..**. **#.* ....." if around else "..... **#.* ..**."
    kind = who.pop("kind")
    assert walked(m.way(kind, at["A"], at["B"], **who), ROCK) == rows(expected)


def test_the_kinds_of_units_that_go_around_a_crowd():
    # source: isSelectable in Update<unit>
    m, at = board(ROCK)
    m.crowd(crowd((ARCHER, spot(2, 2))))
    around = {
        kind for kind in UNITS if spot(2, 0) in m.way(kind, at["A"], at["B"], alone=True).tiles
    }
    assert around == {5, *range(22, 31), 37, 55, *range(70, 78)}


def test_several_goals_are_asked_for_as_a_group_too():
    m, at = board(ROCK)
    m.crowd(crowd((ARCHER, spot(2, 2))))
    found = m.ways(ARCHER, at["A"], [at["B"]])[at["B"]]
    assert walked(found, ROCK) == rows("..... **#.* ..**.")


def test_a_new_list_of_units_replaces_the_old_one():
    m, at = board(ROCK)
    m.crowd(crowd((ARCHER, spot(2, 2))))
    m.crowd(crowd())
    assert spot(2, 2) in m.way(ARCHER, at["A"], at["B"], alone=True).tiles


def test_nobody_goes_around_a_man_on_the_straight_course():
    m, at = board("A...B\n.....")
    m.crowd(crowd((ARCHER, spot(2, 0))))
    assert spot(2, 0) in m.way(ARCHER, at["A"], at["B"], alone=True).tiles


def test_a_soldier_walks_through_the_crowd_when_there_is_no_way_around():
    m, at = board(ROCK)
    m.crowd(crowd((ARCHER, spot(2, 2)), (ARCHER, spot(2, 0))))
    assert walked(m.way(ARCHER, at["A"], at["B"], alone=True), ROCK) == rows("..... **#.* ..**.")


def test_the_kinds_of_units_that_stand_in_the_way_with_nine_tiles():
    drawing = """.......
                 .......
                 A..#..B
                 ......."""
    m, at = board(drawing)
    large = set()
    for kind in UNITS:
        m.crowd(crowd((kind, spot(3, 0))))
        way = m.way(ARCHER, at["A"], at["B"], alone=True).tiles
        assert (spot(3, 1) in way) is not (spot(3, 3) in way)
        large |= {kind} if spot(3, 3) in way else set()
    assert large == {9, 39, 40, 41, 50, 51, 58, 59, 60, 61}  # source: field_0x7634 of the units


@pytest.mark.parametrize(
    ("high", "niche", "around"), [(83, 0, True), (83, 1, False), (84, 0, False)]
)
def test_the_game_looks_only_so_far_for_a_way_around_the_crowd(high, niche, around):
    # a ring one tile wide, 100 tiles by `high`, and a man between start and goal, which lie two tiles apart: the game
    # looks at (2 + 4) * (2 + 4) * 10 = 360 tiles for a way where nobody stands; the goal is the 360th, with a niche in
    # the ring the 361st, or the 362nd
    inside = ["." + "#" * 98 + "."] * (high - 2)
    inside[40] = inside[40].replace("#", ".", niche)
    m, _ = board("\n".join(["." * 100, *inside, "." * 100]))
    m.crowd(crowd((ARCHER, spot(0, 1))))
    near, far = spot(1, 0), spot(99, high - 1)
    way = m.way(ARCHER, spot(0, 2), near, alone=True)
    assert (way.tiles[1] == spot(0, 3)) is around
    several = m.ways(ARCHER, spot(0, 2), [near, far], alone=True)
    assert (
        several[near].tiles == way.tiles
    )  # to the other it looks further, to this one it does not
    assert several[far].tiles == m.way(ARCHER, spot(0, 2), far, alone=True).tiles


def test_while_something_burns_nobody_takes_the_straight_course():
    drawing = """A....
                 .....
                 ....B"""
    m, at = board(drawing)
    assert walked(m.way(PEASANT, at["A"], at["B"]), drawing) == rows("*.... .*... ..***")
    m.build(buildings((5, 2, HUT, spot(0, 30)), fire=1))
    # reckoned by hand after 0x00497740 and 0x004A97D0
    assert walked(m.way(PEASANT, at["A"], at["B"]), drawing) == rows("***.. ...*. ....*")
    m.build(buildings((5, 2, HUT, spot(0, 30))))
    assert walked(m.way(PEASANT, at["A"], at["B"]), drawing) == rows("*.... .*... ..***")


def test_while_something_burns_a_group_goes_around_the_crowd_too():
    m, at = board(ROCK)
    m.crowd(crowd((ARCHER, spot(2, 2))))
    m.build(buildings((5, 2, HUT, spot(0, 30)), fire=1))
    assert walked(m.way(ARCHER, at["A"], at["B"]), ROCK) == rows("..**. **#.* .....")


def test_around_a_burning_tile_every_soldier_goes_and_no_worker():
    m, at = board(ROCK)
    away, plain = rows("..**. **#.* ....."), rows("..... **#.* ..**.")
    m.fires("x y\n%d %d\n" % spot(2, 2))
    m.crowd(crowd())  # who stands somewhere is another list
    assert walked(m.way(ARCHER, at["A"], at["B"]), ROCK) == away
    assert walked(m.way(PEASANT, at["A"], at["B"]), ROCK) == plain
    m.fires("x y\n")
    assert walked(m.way(ARCHER, at["A"], at["B"]), ROCK) == plain


def test_while_the_ground_burns_somewhere_nobody_takes_the_straight_course():
    drawing = """A....
                 .....
                 ....B"""
    m, at = board(drawing)
    m.fires("x y\n%d %d\n%d %d\n" % (*spot(0, 30), *spot(1, 30)))
    for kind in (ARCHER, PEASANT):
        assert walked(m.way(kind, at["A"], at["B"]), drawing) == rows("***.. ...*. ....*")


# ---- through a moat. A soldier who stands in one, and one who goes to dig, takes steps the map of ways does not have.
# source: 0x00498020 spreads out, a diagonal step no more than a straight one, clockwise from north; 0x004A97D0 follows
# the numbers back - the ways here are reckoned by hand after these two


def test_a_soldier_in_a_moat_wades_out_of_it_and_nobody_else_does():
    drawing = """....mmm...
                 ....mmm..B
                 ....mmm..."""
    m, at = board(drawing)
    way = m.way(ARCHER, spot(5, 1), at["B"])
    assert walked(way, drawing) == rows("....mmm... ....m*m..* ....mm***.")
    assert m.way(PEASANT, spot(5, 1), at["B"]) is None


def test_into_a_moat_goes_only_who_is_sent_to_dig():
    m, at = board("A..mmm")
    goal = spot(4, 0)
    assert m.way(ARCHER, at["A"], goal) is None
    assert (
        m.way(ARCHER, at["A"], goal, state=DIGGING, alone=True) is None
    )  # hands.py sends him to walk
    assert m.way(PEASANT, at["A"], goal, state=DIGGING) is None
    assert m.way(ARCHER, at["A"], goal, state=DIGGING).tiles == [spot(x, 0) for x in range(5)]


def test_to_an_island_he_sets_out_only_from_its_own_water():
    """source: setDestinationForUnit 0x0053D3D0 looks along the water he stands in or beside
    (0x004A6DF0); in the trial of 26.12.2026 slaves elsewhere stood idle before an island"""
    m, _ = board(".m..mmmmm .m..m...m .m..mmmmm")
    far, near, across, island = spot(2, 1), spot(3, 1), spot(0, 1), spot(5, 1)
    assert m.way(ARCHER, near, island, state=DIGGING) is not None
    assert m.way(ARCHER, spot(4, 2), island) is not None  # he stands in that water
    assert m.way(ARCHER, far, island, state=DIGGING) is None
    assert m.way(ARCHER, across, island, state=DIGGING) is None  # beside another water ...
    assert m.way(ARCHER, across, near, state=DIGGING) is not None  # ... and through that


def test_who_goes_to_dig_walks_on_land_where_he_can():
    drawing = """Am..
                 ....
                 ...B"""
    m, at = board(drawing)
    way = m.way(ARCHER, at["A"], at["B"], state=DIGGING)
    assert walked(way, drawing) == rows("*m.. .**. ...*")  # as in a group, not the straight course


def test_between_cliffs_he_wades_along_the_moat_to_where_the_bank_is_low():
    m, _ = board("...... mmmmmm", high={(x, 0): 40 for x in range(5)})
    way = m.way(ARCHER, spot(0, 1), spot(5, 0))
    assert way.tiles == [*(spot(x, 1) for x in range(5)), spot(5, 0)]
    assert m.way(ARCHER, spot(0, 1), spot(0, 0)) is None


@pytest.mark.parametrize(
    ("moat", "bank", "steps"), [(8, 24, 2), (8, 25, 0), (40, 24, 2), (40, 23, 0)]
)
def test_how_high_the_bank_of_a_moat_may_be(moat, bank, steps):
    m, _ = board("m.", high={(0, 0): moat, (1, 0): bank})
    inside, outside = spot(0, 0), spot(1, 0)
    there = m.way(ARCHER, inside, outside), m.way(ARCHER, outside, inside, state=DIGGING)
    assert sum(way is not None for way in there) == steps


def test_out_of_a_moat_stairs_lead_up_and_no_wall():
    m, _ = board("wu mm")
    left, right = spot(0, 1), spot(1, 1)
    assert m.way(ARCHER, left, spot(1, 0)).tiles == [left, spot(1, 0)]
    assert m.way(ARCHER, left, spot(0, 0)) is not None
    m, _ = board("ww mm")
    assert m.way(ARCHER, left, spot(0, 0)) is None  # up to a wall ...
    assert m.way(ARCHER, spot(1, 0), right, state=DIGGING) is None  # ... and down from it


def test_out_of_a_moat_nobody_climbs_a_tower():
    m, _ = board("\n".join(["....m...."] * 9), high={(4, y): 8 for y in range(9)})
    m.build(buildings((5, 2, TOWER, spot(5, 3))))
    assert m.way(ARCHER, spot(4, 4), spot(5, 4)) is None
    assert m.way(ARCHER, spot(4, 4), spot(3, 4)) is not None


@pytest.mark.parametrize(("steps", "found"), [(120, True), (121, False)])
def test_how_far_he_wades(steps, found):
    m, _ = board("m" * 130)
    assert (m.way(ARCHER, spot(0, 0), spot(steps, 0)) is not None) == found


def test_following_the_way_back_the_game_forgets_the_cliff_and_the_wall():
    m, _ = board("#.. mmm", high={(1, 0): 16, (2, 0): 26})
    way = m.way(ARCHER, spot(0, 1), spot(2, 0))  # over (1, 0) he got there
    assert way.tiles == [spot(0, 1), spot(1, 1), spot(2, 0)]
    m, _ = board("wu. #m#")
    way = m.way(ARCHER, spot(0, 0), spot(1, 1), state=DIGGING)  # over (1, 0) and (2, 0)
    assert way.tiles == [spot(0, 0), spot(1, 1)]


def test_following_the_way_back_the_game_climbs_no_cliff_out_of_the_moat():
    drawing = """#..##
                 m##m.
                 m#m##
                 #m###"""
    m, _ = board(drawing, high={(1, 0): 18, (2, 0): 28})  # (2, 0) lies 20 above the moat beside it
    way = m.way(ARCHER, spot(0, 1), spot(4, 1))
    assert way.tiles == [spot(*at) for at in ((0, 1), (0, 2), (1, 3), (2, 2), (3, 1), (4, 1))]


def test_out_of_a_moat_nobody_wades_into_the_sea():
    m, _ = board("m~.")
    assert m.way(ARCHER, spot(0, 0), spot(2, 0)) is None


def test_a_tile_taken_for_blocked_bars_the_moat_too():
    m, _ = board("mmm")
    assert m.way(ARCHER, spot(0, 0), spot(2, 0)) is not None
    assert m.way(ARCHER, spot(0, 0), spot(2, 0), closed={spot(1, 0)}) is None


@pytest.mark.parametrize(("drawing", "found"), [(GATEWAY, False), (AND_ANOTHER_WAY, True)])
def test_from_a_moat_nobody_gets_through_a_foreign_gate_when_there_is_no_other_way(drawing, found):
    m, at = behind_the_gate(4, drawing.replace("A", "m"))
    way = m.way(ARCHER, spot(0, 0), at["B"], team={4})
    assert spot(2, 3) in way.tiles
    assert (m.way(ARCHER, spot(0, 0), at["B"], team={2}) is not None) == found


def test_who_was_seen_wading_fits_a_walk_out_of_the_moat():
    m, _ = board("mmmmmm.... mmmmmm....")
    trail = seen(spot(0, 0), spot(3, 0))
    (walk,) = m.fits(ARCHER, trail, None, [spot(9, 0)])
    assert (walk["from"], walk["off"]) == (spot(0, 0), 1)
    assert m.fits(PEASANT, trail, None, [spot(9, 0)]) == []


# ---- reading the map


def test_before_the_first_reading_nobody_gets_anywhere():
    m = ways.Ways()
    assert m.tick is None
    assert m.way(ARCHER, spot(0, 0), spot(1, 0)) is None


def test_reading_tells_the_tick_and_only_the_whole_map_is_as_old_as_that():
    m = ways.Ways()
    line = ["ff:0:0:0:8:0"] * 400
    assert m.read(page([line] * 400, (0, 0), tick=4711)) == 4711
    assert m.tick == 4711
    parts = [
        page([line] * 399, (0, 0), tick=5000),
        page([line] * 399, (0, 1), tick=5000),
        page([line[1:]] * 400, (0, 0), tick=5000),
        page([line[1:]] * 400, (1, 0), tick=5000),
    ]
    assert [m.read(part) for part in parts] == [5000] * 4
    assert m.tick == 4711


def test_the_map_is_a_diamond():
    m = ways.Ways()
    inside = [
        (199, 0),
        (200, 0),
        (0, 199),
        (0, 200),
        (399, 199),
        (399, 200),
        (199, 399),
        (200, 399),
    ]
    outside = [
        (198, 0),
        (201, 0),
        (0, 198),
        (0, 201),
        (399, 198),
        (399, 201),
        (198, 399),
        (201, 399),
    ]
    outside += [(199, -1), (-1, 199), (400, 200), (200, 400)]
    assert [m.way(ARCHER, tile, tile) is not None for tile in inside + outside] == [True] * 8 + [
        False
    ] * 12


@pytest.mark.parametrize(
    "at",
    [(190, 0), (206, 0), (0, 190), (394, 190), (190, 394), (380, 210), (15, 170)]
    + [(190, -3), (-9, 190), (190, 396), (390, 199)],  # it cuts no rectangle off at the edge
)
def test_what_the_bridge_writes_outside_the_diamond_is_skipped(at):
    m = ways.Ways()
    m.read(page([["ff:5:1:0:8:3"] * 20] * 6, at))
    box = [(at[0] + x, at[1] + y) for x in range(20) for y in range(6)]
    inside = {(x, y) for x, y in box if abs(x - 199.5) + abs(y - 199.5) <= 200}
    assert {tile for tile in box if m.link[ways.cell(tile)]} == inside
    assert m.build(buildings()) == ([], [5] if inside else [])


@pytest.mark.parametrize("tip", [(190, 0), (380, 190), (190, 380), (0, 190)], ids="NESW")
def test_nothing_that_stands_at_the_edge_opens_a_way_out_of_the_map(tip):
    m = ways.Ways()
    m.read(page([["ff:0:1:0:8:0"] * 20] * 20, tip))
    box = [(x, y) for x in range(tip[0] - 2, tip[0] + 22) for y in range(tip[1] - 2, tip[1] + 22)]
    outside = [tile for tile in box if abs(tile[0] - 199.5) + abs(tile[1] - 199.5) > 200]
    inside = [tile for tile in box if tile not in outside and m.link[ways.cell(tile)]]
    before = m.link[:]
    for kind in (HUT, CAMP, ORCHARD, GUILD, KEEP):
        for corner in inside[::7]:
            m.build(buildings((5, 2, kind, corner)))
            assert not any(m.link[ways.cell(tile)] for tile in outside)
    m.build(buildings())
    assert not any(m.link[ways.cell(tile)] for tile in outside)
    assert [tile for tile in inside if m.way(PEASANT, tile, tile) is None] == []
    assert sum(before[ways.cell(tile)] != 0 for tile in inside) == len(inside) > 200


def test_reading_a_rectangle_changes_only_what_lies_in_it():
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, HUT, spot(1, 1)), (6, 2, HUT, spot(12, 12))))
    m.read(text(".#.", at=spot(5, 10), tick=200))
    assert m.way(ARCHER, spot(6, 9), spot(6, 10)) is None
    assert m.way(ARCHER, spot(6, 9), spot(6, 11)) is not None
    assert m.way(ARCHER, spot(0, 0), spot(13, 13)) is None
    assert m.build(buildings((5, 2, HUT, spot(1, 1)), (6, 2, HUT, spot(12, 12)))) == ([], [])


def test_the_tiles_beside_a_rectangle_read_anew_know_what_changed_in_it():
    rocks = [list(line) for line in rows(MEADOW)]
    for x, y in [(x, y) for x in (5, 6, 7) for y in (5, 6)]:
        rocks[y][x] = "#"
    rocks = "\n".join(map("".join, rocks))
    m, _ = board(MEADOW)
    for drawing in (rocks, MEADOW):
        m.read(cut(drawn(drawing), 5, 5, 7, 6))
        assert m.link == board(drawing)[0].link


def test_beside_a_rectangle_where_nothing_changed_no_step_changes():
    # from a damaged wall the game takes away steps that the rule would give
    damaged = {(4, 5): range(8), (6, 7): (0, 3)}
    m, _ = board(MEADOW, less=damaged)
    before = m.link[:]
    m.read(cut(drawn(MEADOW), 5, 5, 7, 6))
    assert m.link == before


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("ff:0:1:8000:8:0", "ff:0:1:8000:40:0"),  # a hill
        (f"0:5:1:400:8:{HUT}", f"0:5:1:400:8:{ARMOURY}"),  # one slips through between its corners
        ("ff:0:1:8000:8:0", "0:0:1:80:8:0"),
    ],
    ids=["height", "kind", "ground"],
)
def test_beside_a_rectangle_the_steps_heed_all_that_changed_in_it(before, after):
    meadow = [["ff:0:1:8000:8:0"] * 6 for _ in range(6)]
    meadow[3][1] = f"0:6:1:400:8:{ARMOURY}"
    for x, y in ((2, 2), (3, 3)):  # two opposite corners of the rectangle
        meadow[y][x] = before
    m = ways.Ways()
    m.read(page(meadow))
    around = [spot(x, y) for x in range(1, 5) for y in range(1, 5) if not {x, y} <= {2, 3}]

    def by_the_rule():
        return [m._link(ways.cell(tile)) for tile in around]

    for tile, steps in zip(around, by_the_rule(), strict=True):
        m.link[ways.cell(tile)] = steps
    m.read(page([[after, meadow[2][3]], [meadow[3][2], after]], spot(2, 2)))
    assert [m.link[ways.cell(tile)] for tile in around] == by_the_rule()


def test_beside_a_rectangle_the_steps_heed_a_change_at_each_place_of_its_edge():
    edge = [(x, y) for x in range(5, 9) for y in range(5, 9) if {x, y} & {5, 8}]
    for x, y in edge:
        lines = [list(line) for line in rows(MEADOW)]
        lines[y][x] = "#"
        rock = "\n".join(map("".join, lines))
        m, _ = board(MEADOW)
        m.read(cut(drawn(rock), 5, 5, 8, 8))
        assert (x, y, m.link == board(rock)[0].link) == (x, y, True)


def test_a_gate_read_in_part_keeps_the_passage_through_its_other_part():
    m, _ = behind_the_gate(owner=2)
    m.read(cut(drawn(GATEWAY.replace("A.........", "A...#.....")), 4, 0, 9, 6))  # a rock before it
    assert m.way(ARCHER, spot(3, 0), spot(3, 1)).tiles == [spot(3, 0), spot(3, 1)]


def test_a_gate_that_the_reading_no_longer_shows_leaves_no_passage():
    m, at = behind_the_gate(owner=2)
    m.read(text(GATEWAY.replace("g", ".")))
    m.build(buildings((4, 2, GATE, spot(2, 1))))  # and a new one is closed until the next reading
    assert m.way(ARCHER, at["A"], at["B"]) is None


def test_a_building_that_the_reading_no_longer_shows_is_gone():
    m, _ = board(MEADOW)
    hut = buildings((5, 2, HUT, spot(5, 5)))
    m.build(hut)
    m.read(text(MEADOW))
    assert m.build(hut) == ([5], [])  # not known any more, so it is laid anew


def test_a_building_read_in_two_parts_is_one_building():
    whole, _ = board(MEADOW)
    hut = buildings((1, 2, HUT, spot(5, 5)))
    whole.build(hut)
    m = ways.Ways()
    m.read(written(whole, 0, 0, 5, 19))
    m.read(written(whole, 6, 0, 19, 19))
    assert m.build(hut) == ([], [])
    assert m.build(buildings()) == ([], [1])
    assert m.link == board(MEADOW)[0].link


def test_what_a_reading_has_left_of_a_building_goes_with_it():
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, GATE, spot(5, 5))))
    m.read(cut(drawn(MEADOW), 5, 5, 7, 9))  # its western part is meadow again
    assert m.build(buildings()) == ([], [5])
    assert m.way(ARCHER, spot(3, 7), spot(12, 7)).tiles == [spot(x, 7) for x in range(3, 13)]


@pytest.mark.parametrize("kind", [WHEAT, HOPS, ORCHARD, DAIRY])
def test_a_farm_whose_field_a_reading_cut_is_laid_whole(kind):
    whole, _ = board(MEADOW)
    farm = buildings((5, 2, kind, spot(3, 3)))
    whole.build(farm)
    m = ways.Ways()
    m.read(written(whole, 0, 0, 19, 19))
    assert m.build(farm) == ([], [])
    m, _ = board(MEADOW)
    m.read(
        written(whole, 0, 0, 10, 19)
    )  # the last column of the hops, the last two of the fence are missing
    assert m.build(farm) == (([5], [5]) if kind in (HOPS, DAIRY) else ([], []))
    if kind in (HOPS, DAIRY):
        assert m.link == whole.link


@pytest.mark.parametrize(
    ("kind", "side"), [(66, 2), (66, 3), (66, 4), (101, 1), (101, 2), (104, 5), (104, 6)]
)
def test_a_garden_a_shrine_and_a_pond_stay_as_large_as_they_were_read(kind, side):
    words = drawn(MEADOW)
    for x, y in [(3 + x, 3 + y) for x in range(side) for y in range(side)]:
        words[y][x] = f"0:5:1:400:8:{kind}"
    m = ways.Ways()
    m.read(page(words))
    assert m.build(buildings((5, 2, kind, spot(3, 3)))) == ([], [])


def test_a_step_the_game_forgot_to_close_is_closed_when_something_is_built_beside_it():
    # that happens: the game reckons its steps anew only where something changes
    hut, words = (5, 2, HUT, spot(5, 5)), drawn(MEADOW)
    for x, y in [(5 + x, 5 + y) for x in range(3) for y in range(3)]:
        words[y][x] = "0:5:1:400:8:3"
    m = ways.Ways()
    m.read(page(words))
    beside, wall = spot(7, 4), spot(7, 5)
    assert m.way(PEASANT, beside, wall) is not None
    m.build(buildings(hut, (6, 2, HUT, spot(8, 5))))
    assert m.way(PEASANT, beside, wall) is None


@pytest.mark.parametrize("kind", KEEPS)
@pytest.mark.parametrize("side", [0, 2, 4, 6])
def test_into_a_keep_one_gets_through_its_door_only(kind, side):
    wide, (dx, dy) = SIZES[kind], ways.STEPS[side]
    middle = spot(3 + wide // 2, 3 + wide // 2)
    door = middle[0] + dx * (wide // 2 + 1), middle[1] + dy * (wide // 2 + 1)
    around = (-dx, -dy), (dx, dy), (dy, dx), (-dy, -dx)
    inside, *beside = ((door[0] + x, door[1] + y) for x, y in around)
    lines = [(5, 2, kind, spot(3, 3)), (6, 2, DOOR, door)]
    laid, _ = board(MEADOW)
    laid.build(buildings(*lines))
    read = ways.Ways()
    read.read(written(laid, 0, 0, 19, 19))
    lines += [(7 + n, 2, 250, tile) for n, tile in enumerate(beside)]
    for m in (laid, read):
        for _ in range(2):
            assert m.way(ARCHER, spot(0, 0), middle).tiles[-(wide // 2 + 2) :][:2] == [door, inside]
            assert door in m.way(ARCHER, middle, spot(0, 0)).tiles
            assert m.way(ARCHER, spot(0, 0), middle, closed=[inside]) is None
            assert m.way(ARCHER, spot(0, 0), middle, closed=[door]) is None
            assert m.way(KNIGHT, spot(0, 0), middle) is None
            # and so it stays when something is built on three sides of the door: nobody gets onto that
            assert m.build(buildings(*lines))[1] == []
            assert [m.way(ARCHER, door, tile) for tile in beside] == [None] * 3


def test_a_keep_that_a_reading_cut_is_laid_whole_behind_its_door():
    whole, _ = board(MEADOW)
    castle = buildings((5, 2, KEEP, spot(3, 3)), (6, 2, DOOR, spot(6, 10)))
    whole.build(castle)
    m, _ = board(MEADOW)
    m.read(written(whole, 0, 5, 19, 19))
    assert m.build(castle) == ([5], [5])
    assert m.link == whole.link


def test_a_gate_read_closed_stays_closed_whatever_is_built_beside_it():
    m, _ = behind_the_gate(owner=2)
    shut, _ = board(GATEWAY.replace("g", "#"))
    gate = 9, 2, GATE, spot(2, 1)
    shut.build(buildings(gate))
    assert m.way(ARCHER, spot(3, 0), spot(3, 1)) is not None
    m.read(written(shut, 0, 0, 9, 6))
    m.build(buildings(gate, (5, 2, 250, spot(4, 0))))
    assert m.way(ARCHER, spot(3, 0), spot(3, 1)) is None


@pytest.mark.parametrize("kind", [67, 68])
def test_hidden_pits_are_not_on_the_map(kind):
    m = ways.Ways()
    pit, pitch = f"ff:7:1:80000000:8:{kind}", "ff:0:1:8:8:0"
    m.read(f"tick 1 x0={LEFT} y0={TOP} x1={LEFT + 1} y1={TOP}\n{pit} {pitch}\n")
    assert (m.number[ways.cell(spot(0, 0))], m.kind[ways.cell(spot(0, 0))]) == (0, 0)
    assert [m.logic[ways.cell(spot(x, 0))] for x in (0, 1)] == [0, 0]
    assert m.build(buildings((7, 4, kind, spot(0, 0)))) == ([], [])


# ---- buildings that come and go


def test_a_new_building_lies_in_the_way_until_it_is_torn_down():
    m, _ = board(MEADOW)
    start, goal = spot(3, 6), spot(10, 6)
    straight = m.way(ARCHER, start, goal).tiles
    assert m.build(buildings((5, 2, HUT, spot(5, 5)))) == ([5], [])
    hut = {spot(5 + x, 5 + y) for x in range(3) for y in range(3)}
    assert not hut & set(m.way(ARCHER, start, goal).tiles)
    assert m.build(buildings()) == ([], [5])
    assert m.way(ARCHER, start, goal).tiles == straight


@pytest.mark.parametrize("again", [(HUT, spot(12, 12)), (ARMOURY, spot(5, 5)), (HUT, spot(6, 5))])
def test_a_number_given_out_again_is_another_building(again):
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, HUT, spot(5, 5))))
    kind, corner = again
    assert m.build(buildings((5, 4, kind, corner))) == ([5], [5])
    side = SIZES[kind]
    closed = {(corner[0] + x, corner[1] + y) for x in range(side) for y in range(side)}
    everywhere = [spot(x, y) for x in range(20) for y in range(20)]
    found = m.ways(PEASANT, spot(0, 0), everywhere)
    assert {tile for tile in everywhere if found[tile] is None} == closed


@pytest.mark.parametrize(("kind", "steps"), [(ARMOURY, 15), (HUT, 1)], ids=["armouries", "huts"])
def test_nobody_squeezes_through_between_the_corners_of_two_armouries(kind, steps):
    m, _ = board(MEADOW)
    side = SIZES[kind]
    m.build(buildings((5, 2, kind, spot(5, 5)), (6, 2, kind, spot(5 + side, 5 + side))))
    way = m.way(ARCHER, spot(5 + side, 4 + side), spot(4 + side, 5 + side))
    assert len(way.tiles) - 1 == steps


def test_from_the_stockpile_a_straight_step_leads_off_but_nobody_walks_onto_it():
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, STOCKPILE, spot(5, 5))))
    assert m.way(PEASANT, spot(5, 5), spot(2, 2)) is not None
    assert m.way(PEASANT, spot(2, 2), spot(5, 5)) is None
    part = {(1, 1), (2, 1), (1, 2), (2, 2)}
    assert open_tiles(m, spot(4, 4), 4) == {(x, y) for x in range(4) for y in range(4)} - part


@pytest.mark.parametrize("kind", [KEEP, TOWER, GATE])
def test_from_the_ground_nobody_gets_onto_a_keep_a_tower_or_a_new_gate(kind):
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, kind, spot(5, 5))))
    assert open_tiles(m, spot(5, 5), SIZES[kind]) == set()


def test_who_stands_on_a_tower_walks_over_its_top_but_not_over_its_corners():
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, TOWER, spot(5, 5))))
    found = m.ways(ARCHER, spot(6, 6), [spot(5 + x, 5 + y) for x in range(3) for y in range(3)])
    corners = {spot(5, 5), spot(7, 5), spot(5, 7), spot(7, 7)}
    assert {tile for tile, way in found.items() if way is None} == corners


def test_the_door_may_stand_before_its_keep_in_the_list():
    m, _ = board(MEADOW)
    m.build(buildings((6, 2, DOOR, spot(8, 12)), (5, 2, KEEP, spot(5, 5))))
    assert spot(8, 12) in m.way(ARCHER, spot(0, 0), spot(8, 8)).tiles


FIELDS = {  # what a farm looks like: H its house, x what else is closed, the dots are open
    "wheat": "HHH...... HHH...... HHH...... " + "......... " * 6,
    "hops in rows": """HHH...... HHH...... HHHxxxxxx ......... ...xxxxxx
        ......... ...xxxxxx ......... ...xxxxxx""",
    "hops in columns": "HHH...... HHH.x.x.x HHH.x.x.x " + "....x.x.x " * 6,
    "apples": """HHH....... HHH..x...x HHH....... .......... ..........
        .x...x...x .......... .......... .......... .x...x...x""",
    "a dairy farm": """HHHx..xxxx HHH......x HHH......x x........x ..........
        .......... x........x x........x x........x xxxx..xxxx""",
}


def closed_on(m, corner, side):
    """The tiles of a square nobody gets onto, drawn as in FIELDS, the house not told from the rest."""
    free = open_tiles(m, corner, side)
    return ["".join("." if (x, y) in free else "x" for x in range(side)) for y in range(side)]


@pytest.mark.parametrize(
    ("farms", "form"),
    [
        ([(5, 2, WHEAT)], "wheat"),
        ([(5, 2, HOPS)], "hops in rows"),
        ([(5, 2, HOPS), (6, 2, HOPS)], "hops in columns"),  # by turns
        ([(5, 2, HOPS), (6, 2, HOPS), (7, 2, HOPS)], "hops in rows"),
        ([(5, 4, HOPS), (6, 2, WHEAT), (7, 2, HOPS)], "hops in rows"),  # each owner counts his own
        ([(5, 2, ORCHARD)], "apples"),
        ([(5, 2, DAIRY)], "a dairy farm"),
    ],
)
def test_a_farm_clears_its_land_and_closes_its_field(farms, form):
    drawing = rows(FIELDS[form].replace("H", "x"))
    side = len(drawing)
    rocks = "\n".join(["." * 14, "." * 14, *[".." + "#" * 12] * 12])
    m, _ = board(rocks)
    *others, last = farms
    places = [spot(30 * n, 40) for n in range(1, 4)]
    m.build(
        buildings(
            *((*farm, at) for farm, at in zip(others, places, strict=False)), (*last, spot(2, 2))
        )
    )
    assert closed_on(m, spot(2, 2), side) == drawing
    assert not open_tiles(m, spot(2, 2), side + 1) - open_tiles(
        m, spot(2, 2), side
    )  # the rocks beside it stay


@pytest.mark.parametrize("farms", [[WHEAT], [HOPS], [HOPS, HOPS], [ORCHARD], [DAIRY]])
def test_a_farm_torn_down_leaves_no_trace(farms):
    m, _ = board(MEADOW)
    before = m.link[:], m.logic[:], m.height[:]
    m.build(buildings(*((5 + n, 2, kind, spot(1, 10 * n)) for n, kind in enumerate(farms))))
    assert m.link != before[0]
    m.build(buildings())
    assert (m.link, m.logic, m.height) == before


@pytest.mark.parametrize(
    ("side", "farms"),
    [(9, [WHEAT]), (9, [HOPS]), (9, [HOPS, HOPS]), (10, [ORCHARD]), (10, [DAIRY])],
)
def test_a_farm_changes_nothing_beyond_the_land_it_clears(side, farms):
    m, _ = board(MEADOW)
    before = m.logic[:]
    m.build(buildings(*((5 + n, 2, kind, spot(1, 10 * n)) for n, kind in enumerate(farms))))
    land = {
        spot(1 + x, 10 * n + y) for n in range(len(farms)) for x in range(side) for y in range(side)
    }
    changed = {ways.tile_of(at) for at, what in enumerate(m.logic) if what != before[at]}
    assert changed
    assert changed <= land


SITES = {  # the tiles one can stand on, of the buildings that do not close their whole site
    **{DOOR: "x", SIEGE_TOWER: "xxx " * 3, GUILD: "xxxx " * 4},
    **dict.fromkeys((53, 59, 46), "xxxxx " * 5),
    **dict.fromkeys((40, 41, 45), "xxxxxxx " * 7),
    42: "xxxxxxxxxxx " * 11,
    **{74: ".x. xxx .x.", 75: ".xx. xxxx xxxx .xx.", 76: ".xxx. xxxxx xxxxx xxxxx .xxx."},
    **dict.fromkeys((77, 78), ".xxxx. xxxxxx xxxxxx xxxxxx xxxxxx .xxxx."),
    BRIDGE: ".xxx. xxxxx xxxxx xxxxx .xxx.",
    CAMP: "xxxxxxx xxxxxxx xxx.xxx xx...xx xxx.xxx xxxxxxx xxxxxxx",
    **dict.fromkeys((PARADE, 57, 58), "xxxxx xxxxx xx.xx xxxxx xxxxx"),
}


@pytest.mark.parametrize(
    "kind", [kind for kind in SIZES if kind not in (WHEAT, HOPS, ORCHARD, DAIRY)]
)
def test_a_building_closes_its_site_and_no_more_and_leaves_no_trace(kind):
    side = SIZES[kind]
    m, _ = board(MEADOW)
    before = m.link[:], m.logic[:], m.height[:]
    m.build(buildings((5, 2, kind, spot(3, 3))))
    shut = ["x" * side] * side
    if kind in SITES and kind not in (
        *KEEPS,
        *GATES,
        *TOWERS,
    ):  # onto those nobody gets from the ground
        shut = [line.translate({ord("x"): ".", ord("."): "x"}) for line in rows(SITES[kind])]
    rim = "." * (side + 2)
    assert closed_on(m, spot(2, 2), side + 2) == [rim, *(f".{line}." for line in shut), rim]
    assert m.build(buildings()) == ([], [5])
    assert (m.link, m.logic, m.height) == before


@pytest.mark.parametrize("kind", SITES)
def test_on_which_tiles_of_a_building_one_can_stand(kind):
    m, _ = board("\n".join(["#" * 14] * 14))
    m.build(buildings((5, 2, kind, spot(1, 1))))
    stand = {
        spot(1 + x, 1 + y)
        for y, line in enumerate(rows(SITES[kind]))
        for x, c in enumerate(line)
        if c == "x"
    }
    everywhere = [spot(x, y) for x in range(14) for y in range(14)]
    found = m.ways(ARCHER, min(stand), everywhere)
    if kind == SIEGE_TOWER:  # its steps lead off it whatever lies there. source: 0x0049A2E0
        stand |= {spot(2, 0), spot(0, 2), spot(4, 2), spot(2, 4)}
    assert {tile for tile in everywhere if found[tile]} == stand


def test_a_building_of_an_unknown_kind_closes_one_tile():
    unknown = [kind for kind in range(1, 111) if kind not in SIZES and kind not in (PIT, 68)]
    places = {
        spot(2 + 3 * (n % 6), 2 + 3 * (n // 6)): kind for n, kind in enumerate([*unknown, 250])
    }
    m, _ = board(MEADOW)
    every = buildings(*((5 + n, 2, kind, at) for n, (at, kind) in enumerate(places.items())))
    m.build(every)
    everywhere = [spot(x, y) for x in range(20) for y in range(20)]
    found = m.ways(PEASANT, spot(0, 0), everywhere)
    assert {tile for tile in everywhere if not found[tile]} == set(places)
    assert m.build(every) == ([], [])


@pytest.mark.parametrize(
    "what", "t # w u c m".split(), ids="tree rock wall stairs merlon moat".split()
)
def test_what_lay_there_goes_when_one_builds_on_it(what):
    m, _ = board("\n".join(["." * 9] * 3 + ["..." + what * 3 + "..."] * 3 + ["." * 9] * 3))
    m.build(buildings((5, 2, HUT, spot(3, 3))))
    assert closed_on(m, spot(2, 2), 5) == rows("..... .xxx. .xxx. .xxx. .....")
    m.build(buildings())
    assert closed_on(m, spot(2, 2), 5) == ["....."] * 5


@pytest.mark.parametrize("what", "~fs", ids=["sea", "ford", "marsh"])
def test_water_and_marsh_are_there_again_when_a_building_on_them_is_gone(what):
    m, _ = board("\n".join([what * 5] * 5))
    before = m.logic[:], m.link[:]
    m.build(buildings((5, 2, HUT, spot(1, 1))))
    assert closed_on(m, spot(1, 1), 3) == ["xxx"] * 3
    m.build(buildings())
    assert (m.logic, m.link) == before


def test_on_a_site_that_is_wall_all_over_a_building_lies_at_the_bottom():
    # how high the ground below a wall lies the map of ways does not tell
    m, _ = board("\n".join(["www"] * 3), high={(x, y): 98 for x in range(3) for y in range(3)})
    m.build(buildings((5, 2, HUT, spot(0, 0))))
    assert m.height[ways.cell(spot(1, 1))] == 0


def test_a_wall_on_its_site_does_not_lift_a_building():
    drawing = """........
                 ........
                 wwwwwwww
                 ........"""
    m, _ = board(drawing, high={(x, 2): 98 for x in range(8)})
    m.build(buildings((5, 2, GUILD, spot(2, 0))))
    assert m.way(PEASANT, spot(0, 0), spot(3, 2)) is not None


@pytest.mark.parametrize("wild", [(5, 9), (3, 7)], ids=["elsewhere", "where an apple tree was"])
def test_an_orchard_torn_down_takes_its_own_trees_along_and_no_other(wild):
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, ORCHARD, spot(2, 2))))
    m.read(text("t", at=spot(*wild)))  # a wild one grew on its land
    m.build(buildings())
    everywhere = [spot(x, y) for x in range(20) for y in range(20)]
    found = m.ways(PEASANT, spot(0, 0), everywhere)
    assert [tile for tile in everywhere if found[tile] is None] == [spot(*wild)]


def test_a_drawbridge_leads_over_the_moat_until_it_falls():
    drawing = """..A..
                 mmmmm
                 mmmmm
                 mmmmm
                 ..B.."""
    m, at = board(drawing, high={(x, y): 0 for x in range(5) for y in (1, 2, 3)})
    assert m.way(ARCHER, at["A"], at["B"]) is None
    m.build(buildings((5, 2, BRIDGE, spot(0, 0))))
    assert m.way(ARCHER, at["A"], at["B"]).tiles == [spot(2, y) for y in range(5)]
    m.build(buildings())
    assert m.way(ARCHER, at["A"], at["B"]) is None


@pytest.mark.parametrize(("tower", "ruin"), [(74, 86), (75, 87), (76, 88), (77, 89), (78, 79)])
def test_the_ruin_of_a_tower_keeps_the_hole_in_the_wall_shut(tower, ruin):
    side = SIZES[tower]
    m, _ = board("\n".join(["." * side, *["." * side] * side, "." * side]))
    start, goal = spot(0, 0), spot(0, side + 1)
    m.build(buildings((5, 2, tower, spot(0, 1))))
    assert m.way(ARCHER, start, goal) is None
    m.build(buildings((6, 2, ruin, spot(0, 1))))
    assert m.way(ARCHER, start, goal) is None
    m.build(buildings())
    assert m.way(ARCHER, start, goal) is not None


def test_over_a_siege_tower_foot_soldiers_climb_onto_the_wall():
    drawing = """.....
                 .....
                 .....
                 .....
                 #www#"""
    m, _ = board(drawing, high={(x, 4): 98 for x in range(5)})
    ground, wall = spot(0, 0), spot(2, 4)
    assert m.way(SWORDSMAN, ground, wall) is None
    m.build(buildings((5, 4, SIEGE_TOWER, spot(1, 1))))
    assert m.way(SWORDSMAN, ground, wall).tiles[-3] == spot(1, 2)
    assert m.way(SWORDSMAN, wall, ground) is not None
    middle = [spot(2, 0), spot(0, 2), spot(4, 2)]  # only there one gets up
    assert m.way(SWORDSMAN, ground, wall, closed=middle) is None
    assert None not in [m.way(SWORDSMAN, tile, wall) for tile in middle]
    assert m.way(KNIGHT, ground, wall) is None
    read = ways.Ways()
    read.read(written(m, 0, 0, 4, 4))  # and so it stays when something is built beside it
    read.build(buildings((5, 4, SIEGE_TOWER, spot(1, 1)), (6, 4, 250, spot(4, 1))))
    assert read.way(SWORDSMAN, middle[2], wall, closed=middle[:2]) is not None
    m.build(buildings())
    assert m.way(SWORDSMAN, ground, wall) is None


def test_building_levels_the_ground():
    # a step of 22 in the ground is none; a camp built across it lies half way up, 11 above the one and 11 below the other
    drawing = "\n".join(["." * 11] * 7)
    m, _ = board(drawing, high={(x, y): 30 for x in range(5, 11) for y in range(7)})
    assert m.way(ARCHER, spot(0, 3), spot(10, 3)) is None
    m.build(buildings((5, 2, CAMP, spot(2, 0))))
    assert m.way(ARCHER, spot(0, 3), spot(10, 3)) is not None


@pytest.mark.parametrize("ground", [8, 200])
@pytest.mark.parametrize(("kind", "up"), [(GATE, 90), (45, 90), (STOCKPILE, 10), (KEEP, 0)])
def test_how_high_a_building_lies_and_that_the_ground_is_left_as_it_was(kind, up, ground):
    # source: placeGatehouseSmall 0x00507420, placeStockpile 0x00508540
    m, _ = board(MEADOW, high={(x, y): ground for x in range(20) for y in range(20)})
    m.build(buildings((5, 2, kind, spot(5, 5))))
    site = [ways.cell(spot(5 + x, 5 + y)) for x in range(SIZES[kind]) for y in range(SIZES[kind])]
    assert {m.height[place] for place in site} == {
        (ground + up) % 256
    }  # the game keeps one byte a tile
    m.build(buildings())
    assert m.way(ARCHER, spot(3, 7), spot(13, 7)).tiles == [spot(x, 7) for x in range(3, 14)]
    assert {m.height[place] for place in site} == {ground}


def test_where_a_building_was_torn_down_the_pace_is_that_of_open_ground():
    # on a slope and in water a unit looks at the ground twice as often where something is built
    m, _ = board("\n".join(["." * 9] * 7), high={(x, y): 24 for x in range(2, 9) for y in range(7)})
    paces = [m.way(SPEARMAN, spot(0, 3), spot(8, 3)).when]
    for list_of_buildings in (buildings((5, 2, 53, spot(2, 1))), buildings()):
        m.build(list_of_buildings)
        paces.append(m.way(SPEARMAN, spot(0, 3), spot(8, 3)).when)
    assert paces[0] == paces[2] != paces[1]


def test_a_list_of_buildings_that_tells_of_no_fire_will_do():
    m, _ = board(MEADOW)
    hut = buildings((5, 2, HUT, spot(5, 5)))
    without = {"columns": hut["columns"][:-1], "rows": [line[:-1] for line in hut["rows"]]}
    m.burns = True
    assert m.build(without) == ([5], [])
    assert not m.burns


def test_when_a_gate_falls_its_passage_is_gone_too():
    m, at = behind_the_gate(owner=2)
    assert m.way(ARCHER, at["A"], at["B"]) is not None
    m.build(buildings((9, 2, PARADE, spot(2, 1))))  # with the number of the gate, on the same tiles
    assert m.way(ARCHER, at["A"], at["B"]) is not None
    m.build(buildings((9, 2, GATE, spot(2, 1))))
    site = [spot(2 + x, 1 + y) for x in range(5) for y in range(5)]
    for start in (at["A"], at["B"]):
        assert not any(m.ways(ARCHER, start, site).values())


@pytest.mark.parametrize(("falls", "stays"), [(9, 10), (10, 9)])
def test_when_a_gate_falls_the_passage_of_the_gate_beside_it_stays(falls, stays):
    words = drawn("\n".join(["ggggg"] * 5 + ["....."] + ["ggggg"] * 5))
    words[6:] = [[word.replace(":9:1:", ":10:1:") for word in line] for line in words[6:]]
    m = ways.Ways()
    m.read(page(words))
    gates = {9: (9, 2, GATE, spot(0, 0)), 10: (10, 2, GATE, spot(0, 6))}
    assert m.build(buildings(*gates.values())) == ([], [])
    top = 2 if falls == 9 else 6
    m.build(buildings(gates[stays], (5, 2, HUT, spot(1, top))))
    between, into = spot(2, 5), {9: spot(2, 4), 10: spot(2, 6)}
    hut = [spot(1 + x, top + y) for x in range(3) for y in range(3)]
    assert not any(m.ways(ARCHER, between, hut).values())
    assert m.way(ARCHER, between, into[stays]) is not None


@pytest.mark.parametrize("name", PIECES)
def test_in_a_real_piece_the_rule_gives_the_steps_of_the_game(name):
    m = real(name)
    missed = {
        (x, y)
        for (x, y), steps in inner(m, name).items()
        if m._link(ways.cell(spot(x, y))) != steps
    }
    assert missed == PIECES[name][3]


@pytest.mark.parametrize("name", PIECES)
def test_real_buildings_torn_down_and_built_again_give_the_steps_of_the_game(name):
    m = real(name)
    before = inner(m, name)
    every, cut_off = standing(name)
    numbers = sorted(line[0] for line in cut_off["rows"])
    assert [sorted(found) for found in m.build(every)] == [
        numbers,
        numbers,
    ]  # known in part only, now laid whole
    assert m.build(cut_off)[1]
    assert inner(m, name) != before
    m.build(every)
    changed = {tile for tile, steps in inner(m, name).items() if steps != before[tile]}
    assert (
        changed == PIECES[name][3]
    )  # a gate built anew, or the drawbridge before it, is closed until the next reading


@pytest.mark.parametrize("name", PIECES)
def test_real_buildings_built_anew_bear_their_numbers_where_the_game_has_them(name):
    m = real(name)
    tiles = [spot(x, y) for y, line in enumerate(piece(name)) for x in range(len(line))]

    def stands():
        return {tile: (m.number[ways.cell(tile)], m.kind[ways.cell(tile)]) for tile in tiles}

    before = stands()
    m.build(buildings())
    assert {number for number, _ in stands().values()} == {0}
    m.build(standing(name)[0])
    assert stands() == before


@pytest.mark.parametrize("name", PIECES)
@pytest.mark.parametrize("box", [(2, 2, 11, 11), (4, 2, 6, 9), (7, 7, 7, 7), (3, 6, 10, 8)])
def test_a_part_of_a_real_piece_read_again_changes_nothing(name, box):
    m = real(name)
    before = inner(m, name)
    m.read(cut(piece(name), *box))
    assert inner(m, name) == before
    every, cut_off = standing(name)
    assert sorted(m.build(every)[1]) == sorted(line[0] for line in cut_off["rows"])


# ---- the rule for the steps, from tile to tile. source: the game's code, 0x004999C0; what of it occurs in 22 saved games
# and 113 maps of the game (10.8 million tiles) agrees with the steps the game had written there (p27_schrittregel_breit.py)

STANDS = {  # what a tile is -> (its bits, its height, the type of its building) so that one stands 200 high on it
    "ground": (0x8000, 200, 0),
    "marsh": (0x20000000, 200, 0),
    "where an apple tree was felled": (0x4000000, 200, 0),
    "ford": (0x200000, 200, 0),
    "ford with a tree": (0x209000, 200, 0),  # there are such: 12 in 113 maps of the game
    "ladder": (0x800000, 200, 0),
    "stock": (0x102, 200, 0),
    "stock built": (0x502, 200, STOCKPILE),
    "stairs": (0x900, 200, 0),
    "wall": (0x100, 200, 0),
    "gate": (0x100, 200, GATE),
    "keep": (0x10000000, 108, KEEP),  # its roof is 92 up
    "tower": (0x10000000, 52, 75),  # and this one's 148
    "rock": (0x80, 200, 0),
    "border": (0x10, 200, 0),
    "merlon": (0x400300, 200, 0),
    "hut": (0x400, 200, HUT),
    "armoury": (0x400, 200, ARMOURY),
    "sea": (0x1, 200, 0),
    "river": (0x100000, 200, 0),
    "tree": (0x1000, 200, 0),
    "hops": (0x2000000, 200, HOPS),
    "fence": (0x8000000, 200, DAIRY),
    "moat": (0x40000000, 200, 0),
}
GROUNDS = {
    "ground",
    "marsh",
    "where an apple tree was felled",
    "ford",
    "ford with a tree",
    "ladder",
}
EVEN = GROUNDS | {"stock", "stairs", "wall", "gate"}
LEADS = {  # from there -> (where a step leads that goes no more than 16 up or down, where one leads at any height)
    **dict.fromkeys((*GROUNDS, "stock", "stock built"), (EVEN, set())),
    "stairs": (EVEN, {"gate"}),
    "wall": (EVEN, {"gate", "keep", "tower"}),
    "gate": (EVEN, {"wall", "gate", "keep", "tower", "stairs", "stock"}),
    "keep": (GROUNDS | {"wall", "gate"}, {"wall", "gate", "keep", "tower"}),
    "tower": (GROUNDS | {"wall", "gate"}, {"wall", "gate", "keep", "tower"}),
}  # and off all others none


def rule(m, here, around, high=None):
    """The directions in which steps lead off a tile by the rule. `here`: what it is, `around`: {direction: what lies
    there}, rock elsewhere; `high`: {direction: how much higher that is}."""
    words = [["0:0:1:80:200:0"] * 3 for _ in range(3)]
    for d, what in [(None, here), *around.items()]:
        dx, dy = ways.STEPS[d] if d is not None else (0, 0)
        bits, height, kind = STANDS[what]
        words[1 + dy][1 + dx] = (
            f"0:{kind and 7}:1:{bits:x}:{height + (high or {}).get(d, 0)}:{kind}"
        )
    m.read(page(words))
    steps = m._link(ways.cell(spot(1, 1)))
    return {d for d in range(8) if steps >> d & 1}


@pytest.mark.parametrize("here", STANDS)
def test_where_a_straight_step_leads(here):
    m = ways.Ways()
    even, always = LEADS.get(here, (set(), set()))
    for there in STANDS:
        for rise in (0, 16, -16, 17, -17):
            leads = there in always or (there in even and abs(rise) <= 16)
            found = rule(
                m, here, dict.fromkeys((0, 2, 4, 6), there), dict.fromkeys((0, 2, 4, 6), rise)
            )
            assert (there, rise, found) == (there, rise, {0, 2, 4, 6} if leads else set())


@pytest.mark.parametrize(
    ("here", "one", "two", "there", "passes"),
    [
        *(
            ("ground", one, "armoury", "ground", False)
            for one in ("armoury", "keep", "tower", "merlon", "border")
        ),
        *(
            ("ground", one, "armoury", "ground", True)
            for one in ("rock", "sea", "hut", "stock built", "ground", "stock")
        ),
        *(("ground", one, "armoury", "ground", True) for one in ("wall", "gate", "stairs", "ford")),
        *(
            ("stock", "keep", "merlon", "ground", False),
            ("ford", "keep", "merlon", "ground", False),
        ),
        *(
            ("wall", one, "wall", "ground", False)
            for one in ("wall", "gate", "keep", "tower", "merlon")
        ),
        *(("wall", one, "wall", "ground", True) for one in ("stairs", "armoury", "hut", "ground")),
        *(
            ("wall", "wall", "wall", there, True)
            for there in ("wall", "gate", "keep", "tower", "stock", "stairs")
        ),
        *(
            (here, "wall", "wall", "ground", False)
            for here in ("stairs", "gate", "keep", "tower", "ladder")
        ),
    ],
)
def test_between_which_two_neighbours_one_slips_through_to_the_corner(
    here, one, two, there, passes
):
    m = ways.Ways()
    for slant, side, other in ((1, 0, 2), (3, 2, 4), (5, 4, 6), (7, 6, 0)):
        assert (slant in rule(m, here, {side: one, other: two, slant: there})) is passes
        assert (slant in rule(m, here, {side: two, other: one, slant: there})) is passes


def test_between_two_walls_too_high_to_step_on_nobody_slips_through_on_the_ground():
    m = ways.Ways()
    around = {0: "wall", 1: "ground", 2: "gate"}
    assert rule(m, "ground", around, {0: 17, 2: 17}) == set()
    assert rule(m, "ground", around, {0: 17, 2: 16}) == {1, 2}


def test_whose_corners_are_so_close_that_nobody_slips_through():
    # source: DAT_BuildingDefinedData BuildingBlocksDiagonalPathing, by the type of the building
    close = {8, 9, 11, 34, 36, *range(40, 49), *range(70, 80), 106}
    m, found = ways.Ways(), set()
    for kind in {*range(1, 111)} - {PIT, 68}:
        built = f"0:7:1:400:8:{kind}"
        m.read(page([[built, "0:0:1:0:8:0"], ["0:0:1:0:8:0", built]]))
        if m._link(ways.cell(spot(0, 1))) == 0:
            found.add(kind)
    assert found == close


@pytest.mark.parametrize(
    ("kind", "roof"),
    [(40, 64), (41, 92), (42, 190), (75, 148), (76, 180), (77, 192), (78, 192), (SIEGE_TOWER, 118)],
)
def test_from_a_roof_one_steps_to_a_hill_as_high_as_the_roof(kind, roof):
    m = ways.Ways()
    for high, steps in ((roof - 17, 0), (roof - 16, 4), (roof + 16, 4), (roof + 17, 0)):
        m.read(page([[f"0:7:1:10000000:8:{kind}", f"0:0:1:0:{8 + high}:0"]]))
        assert (high, m._link(ways.cell(spot(0, 0)))) == (high, steps)


def test_the_lookout_tower_is_higher_than_any_hill():
    m = ways.Ways()
    for high in range(0, 256, 5):
        m.read(page([[f"0:7:1:10000000:0:{TOWER}", f"0:0:1:0:{high}:0"]]))
        assert m._link(ways.cell(spot(0, 0))) == 0


# ---- the time


def test_where_a_unit_is_after_so_many_ticks():
    m, _ = board(MEADOW)
    way = m.way(SPEARMAN, spot(0, 0), spot(3, 0))
    assert (way.when, way.ticks) == ([0, 8, 24, 40], 48)
    assert [way.at(ticks) for ticks in (-5, 0, 7, 8, 23, 24, 48, 999)] == [
        spot(x, 0) for x in (0, 0, 0, 1, 1, 2, 3, 3)
    ]


@pytest.mark.parametrize(("direction", "ticks"), [*enumerate((10, 10, 8, 8, 8, 10, 10, 10))])
def test_when_a_unit_comes_onto_the_next_tile(direction, ticks):
    # with the fourth part of a step to the east, south-east or south, with the fifth of any other. source: 0x00578C40,
    # and so it is with 3200 walking units in 22 saved games (p42_feldwechsel.py)
    m, _ = board(MEADOW)
    dx, dy = ways.STEPS[direction]
    way = m.way(SPEARMAN, spot(10, 10), spot(10 + 2 * dx, 10 + 2 * dy))
    assert (way.when, way.ticks) == ([0, ticks, ticks + 16], 32)


@pytest.mark.parametrize(
    ("ticks", "kinds"),
    [
        (12, (5, 15, 22, 26, 29, 53, 60, 70, 71, 72)),
        (16, (1, 6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 24, 30, 31, 32, 34, 73)),
        (20, (58,)),
        (24, (3, 4, 16, 18, 19, 20, 21, 23, 25, 33, 37, 76)),
        (32, (36, 39, 59, 75)),
        (40, (27,)),
        (48, (77,)),
    ],
)
def test_the_pace_of_each_kind_on_level_ground(ticks, kinds):
    m, _ = board(MEADOW)
    for kind in kinds:
        assert (kind, m.way(kind, spot(0, 0), spot(12, 0)).ticks) == (kind, 12 * ticks)


@pytest.mark.parametrize("kind", [KNIGHT, HORSE_ARCHER])
def test_a_horse_makes_three_parts_of_a_step_in_four_ticks(kind):
    m, _ = board(MEADOW)
    assert m.way(kind, spot(0, 0), spot(12, 0)).ticks == 12 * 8 / 3 * 4


@pytest.mark.parametrize(("state", "ticks"), [(MARCH, 12), (SHIFT, 12), (IDLE, 16), (DIGGING, 16)])
def test_a_soldier_runs_only_on_the_march(state, ticks):
    assert paces("....", kind=ARCHER, state=state) == [ticks] * 3


@pytest.mark.parametrize(
    ("state", "ticks"), [(MARCH, 12), (DIGGING, 12), (FILLING, 12), (IDLE, 16)]
)
def test_a_slave_runs_at_the_moat_too(state, ticks):
    assert paces("....", kind=SLAVE, state=state) == [ticks] * 3


def test_a_worker_runs_whatever_his_state():
    for state in (IDLE, 4, 8):
        assert paces("....", kind=53, state=state) == [12] * 3


@pytest.mark.parametrize(("state", "ticks"), [(2, 12), (3, 12), (4, 16), (8, 16)])
def test_a_miller_runs_until_he_has_a_sack_to_carry(state, ticks):
    assert paces("....", kind=15, state=state) == [ticks] * 3


@pytest.mark.parametrize(
    ("ticks", "kinds"),
    [
        (32, (HORSE_ARCHER,)),
        (36, (ARAB_ARCHER, SLAVE, 72, 73)),
        (48, (ARCHER, SPEARMAN, 26, KNIGHT, FIRE_THROWER)),
        (72, (23, 25, 37)),
        (96, (75,)),
        (120, (SWORDSMAN,)),
    ],
)
def test_a_recruit_has_a_pace_of_his_own_and_no_slope_slows_him(ticks, kinds):
    for kind in kinds:
        for heights in ([8, 8, 8, 8], [8, 24, 24, 24]):
            assert (kind, sum(paces("....", heights, kind=kind, state=RECRUIT))) == (kind, ticks)


def test_a_recruit_goes_by_himself_and_keeps_no_pace_with_others():
    assert paces("....", kind=ARAB_ARCHER, state=RECRUIT, group=(SWORDSMAN,)) == [12] * 3


# reckoned by hand after calculateUnitMovementSpeed 0x0052F7E0: a spearman makes one part of a step at each move, eight
# to a tile, and looks at the ground after every eighth; on level ground he lets 1 tick pass between two moves
@pytest.mark.parametrize(
    ("heights", "ticks"),
    [
        ([8, 24, 24, 24, 24, 24, 24], [16, 56, 56, 48, 40, 16]),
        ([40, 24, 40, 40, 40], [16, 16, 40, 16]),
        ([40, 32, 40, 40], [16, 16, 24]),
        ([40, 36, 40, 40], [16, 16, 24]),
        ([40, 38, 40, 40], [16, 16, 16]),
        ([8, 18, 18, 18, 18], [16, 48, 40, 24]),
        ([8, 13, 13, 13], [16, 40, 24]),
    ],
)
def test_uphill_costs_time_and_downhill_is_repaid_later(heights, ticks):
    assert paces("." * len(heights), heights) == ticks


# reckoned a second time in another manner: tick by tick, with the variables of the game (p43_tempo_wie_im_spiel.py)
@pytest.mark.parametrize(
    ("heights", "ticks"),
    [
        ([40, 40, 42, 42, 54, 38, 41, 45, 45], [12, 12, 16, 16, 56, 14, 14, 16]),
        ([40, 44, 56, 40, 40, 43], [12, 12, 56, 14, 12]),
        ([40, 40, 39, 39, 27, 23, 39, 37], [12, 12, 12, 12, 12, 12, 24]),
    ],
)
def test_the_pace_of_an_archer_up_and_down(heights, ticks):
    assert paces("." * len(heights), heights, kind=ARCHER) == ticks


@pytest.mark.parametrize(
    ("kinds", "ticks"),
    [
        ((5, ARCHER, 26, 29, ARAB_ARCHER, 72), [12, 12, 56, 56, 48, 24, 24, 12]),
        ((15, 53, 60, SLAVE), [12, 12, 32, 32, 32, 32, 28, 28]),
        ((KNIGHT,), [12, 12, 8, 56, 56, 48, 21, 21]),
        ((HORSE_ARCHER,), [12, 12, 8, 27, 27, 18, 27, 27]),
        ((CATAPULT,), [32, 32, 52, 52, 52, 52, 48, 48]),
        ((58,), [20, 20, 40, 40, 40, 40, 36, 36]),
    ],
    ids=["who tires", "who does not", "knight", "horse archer", "catapult", "siege tower"],
)
def test_who_is_tired_after_a_steep_climb_and_runs_again_later(kinds, ticks):
    for kind in kinds:
        found = paces("." * 9, [8, 8, 24, 24, 24, 24, 24, 24, 24], kind)
        assert (kind, found) == (kind, ticks)


def test_a_cliff_crossed_by_a_passage_slows_nobody_down():
    m, _ = board("g..g")
    assert m.way(SPEARMAN, spot(0, 0), spot(3, 0)).ticks == 48


def test_where_a_ladder_stands_no_slope_slows_down():
    assert paces("lllll", [8, 24, 24, 24, 24]) == [16] * 4


def test_a_ford_slows_down_in_the_water_and_a_little_after():
    assert paces("..ff...") == [16, 16, 32, 32, 40, 16]


def test_a_marsh_slows_down_more_the_longer_it_lasts():
    assert paces(".ssss....") == [16, 40, 48, 64, 64, 40, 40, 16]


def test_who_leaves_a_marsh_and_steps_into_a_ford_feels_it_two_tiles_more():
    # 24 deep in the marsh, 8 less on each dry tile, a ford adds nothing beyond 16: 16, 16, 8, 0
    assert paces(".ssssss.f....") == [16, 40, 48, 64, 64, 64, 64, 40, 32, 40, 40, 16]


@pytest.mark.parametrize(("water", "after"), [("s" * 12, 3), ("f" * 12, 2)], ids=["marsh", "ford"])
def test_how_long_the_water_is_felt_afterwards(water, after):
    assert paces("." + water + "......")[-6:] == [paces("." + water + ".")[-1]] + [40] * after + [
        16
    ] * (5 - after)


def test_on_a_wall_a_unit_looks_at_the_ground_twice_as_often():
    assert paces("wwww", [8, 12, 12, 12]) == [28, 16, 16]
    assert paces("....", [8, 12, 12, 12]) == [16, 40, 16]


def test_a_mixed_group_keeps_the_pace_of_its_slowest_on_level_ground_only():
    assert paces("....", kind=ARCHER, group=(ARCHER, SWORDSMAN)) == [40, 40, 40]
    assert paces("....", kind=ARCHER, group=(ARCHER, ARCHER)) == [12, 12, 12]
    assert paces("....", kind=SWORDSMAN, group=(ARCHER, SWORDSMAN)) == [40, 40, 40]
    assert paces(".....", [8, 8, 24, 24, 24], kind=ARCHER, group=(SWORDSMAN,)) == [40, 40, 56, 56]
    assert paces("llll", kind=ARCHER, group=(SWORDSMAN,)) == [40, 12, 12]


# reckoned by hand after setMoveDelayForUnitsOnSameTiles 0x0052F260
def test_two_on_one_tile_hold_each_other_up():
    m, _ = board(MEADOW)
    way = m.way(SLAVE, spot(0, 0), spot(2, 0))
    marched = m.march({1: way, 2: way})
    assert [marched[number].ticks for number in (1, 2)] == [24, 30]
    assert marched[1].when == way.when
    assert marched[2].when == [0, 8, 23]


def test_the_slower_ones_lose_time_to_the_fastest():
    m, _ = board(MEADOW)
    archer, swordsman = (m.way(kind, spot(0, 0), spot(1, 0)) for kind in (ARCHER, SWORDSMAN))
    marched = m.march({1: archer, 2: swordsman, 3: swordsman})
    assert [marched[number].ticks for number in (1, 2, 3)] == [12, 41, 51]


# reckoned a second time in another manner: tick by tick, with the variables of the game (p43_tempo_wie_im_spiel.py)
@pytest.mark.parametrize(
    ("men", "arrive"),
    [
        ({n: SLAVE for n in range(1, 6)}, {1: 36, 2: 43, 3: 49, 4: 54, 5: 59}),
        (
            {1: SWORDSMAN, 2: ARCHER, 3: ARCHER, 4: SWORDSMAN, 5: ARCHER, 6: SWORDSMAN},
            {1: 123, 2: 36, 3: 44, 4: 140, 5: 51, 6: 154},
        ),
    ],
    ids=["five slaves", "archers and swordsmen"],
)
def test_a_host_is_strung_out(men, arrive):
    m, _ = board(MEADOW)
    marched = m.march({n: m.way(kind, spot(0, 0), spot(3, 0)) for n, kind in men.items()})
    assert {n: way.ticks for n, way in marched.items()} == arrive


@pytest.mark.parametrize("idler", [SLAVE, SWORDSMAN])
def test_who_stays_where_he_stands_holds_nobody_up(idler):
    m, _ = board(MEADOW)
    walk = m.way(SLAVE, spot(0, 0), spot(2, 0))
    marched = m.march({1: m.way(idler, spot(0, 0), spot(0, 0)), 2: walk, 3: walk})
    assert {n: way.ticks for n, way in marched.items()} == {1: 0, 2: 24, 3: 30}


@pytest.mark.parametrize("direction", range(8))
def test_a_march_leads_over_the_same_tiles_at_the_same_ticks(direction):
    m, _ = board(MEADOW)
    dx, dy = ways.STEPS[direction]
    way = m.way(SPEARMAN, spot(10, 10), spot(10 + 2 * dx, 10 + 2 * dy))
    marched = m.march({1: way})[1]
    assert (marched.tiles, marched.when, marched.ticks) == (way.tiles, way.when, way.ticks)


@pytest.mark.parametrize("kind", [SLAVE, KNIGHT])  # a horse makes its last move shorter
def test_who_marches_on_a_tile_of_his_own_loses_no_time(kind):
    m, _ = board(MEADOW)
    lanes = {n: m.way(kind, spot(0, n), spot(10, n)) for n in range(3)}
    marched = m.march({**lanes, 7: None})
    assert {n: marched[n].when for n in lanes} == {n: way.when for n, way in lanes.items()}
    assert marched[7] is None


def test_who_has_arrived_already_is_there_at_once():
    m, _ = board(MEADOW)
    marched = m.march({1: m.way(SLAVE, spot(0, 0), spot(0, 0))})
    assert (marched[1].tiles, marched[1].ticks) == ([spot(0, 0)], 0)


# ---- how narrow


def test_the_narrowest_place_is_the_hole_with_its_two_tiles():
    drawing = """....#....
                 A.......B
                 .........
                 ....#...."""
    m, at = board(drawing)
    place, across = m.narrowest(m.way(ARCHER, at["A"], at["B"]))
    assert place == spot(4, 1)
    assert sorted(across) == [spot(4, 1), spot(4, 2)]


def test_a_hole_in_a_slanting_wall_is_found_too():
    drawing = """....##
                 ...##.
                 A....B
                 .##...
                 ##...."""
    m, at = board(drawing)
    place, across = m.narrowest(m.way(ARCHER, at["A"], at["B"]))
    assert (place, len(across)) == (spot(2, 2), 2)


def turnings(drawing):
    """A drawing in its eight positions: turned by a quarter each time, and all that seen in the mirror."""
    found = []
    for lines in (rows(drawing), [line[::-1] for line in rows(drawing)]):
        for _ in range(4):
            found.append("\n".join(lines))
            lines = ["".join(line) for line in zip(*lines[::-1], strict=True)]
    return found


@pytest.mark.parametrize(
    "drawing",
    turnings(
        """.....#......
           A....##.....
           ......#.....
           ...##...##..
           ....#....#.B
           #...##...#..
           ###..#......"""
    ),
)
def test_whoever_holds_the_narrowest_place_holds_the_way(drawing):
    # the walls slant and turn; between two tiles that touch only at a corner one slips through
    m, at = board(drawing)
    way = m.way(ARCHER, at["A"], at["B"])
    _, across = m.narrowest(way)
    assert len(across) == 2
    assert m.way(ARCHER, at["A"], at["B"], closed=across) is None
    for tile in across:
        assert m.way(ARCHER, at["A"], at["B"], closed=set(across) - {tile}) is not None


NARROW = """
    ########  ########  ########    ....####  ....####  ....####
    ...AB...  ...AB...  ...AB...    ....####  ....####  ....####
    ...x....  ...xx...  ..xx....    ....####  ....####  ....####
    ...x....  ....#...  ..#.....    ...A####  ...A####  #xxA####
    ...#....  ........  ........    ..xxB###  ...xB###  ....B###
    ........  ........  ........    ..#.....  ...x....  ........
    ........  ........  ........    ........  ...#....  ........
    ........  ........  ........    ........  ........  ........"""
# a step from A to B, straight on or from corner to corner, with rock on its left; on its right it is narrowest over the
# tiles x: straight across, slanting forward and slanting back
NARROW = ["\n".join(column) for column in zip(*map(str.split, NARROW.split("\n")[1:]), strict=True)]


@pytest.mark.parametrize("drawing", [one for drawing in NARROW for one in turnings(drawing)])
def test_which_tiles_lie_side_by_side_where_a_way_steps_on(drawing):
    m, at = board(drawing)
    marked = {
        spot(x, y) for y, line in enumerate(rows(drawing)) for x, c in enumerate(line) if c in "Ax"
    }
    (x, y), (to_x, to_y) = at["A"], at["B"]
    found = m.across((2 * x - to_x, 2 * y - to_y), at["A"], at["B"])
    assert (set(found), len(found)) == (marked, 3)


CAVES = [  # all rock in them hangs together with the edge of the land: what reaches from rock to rock parts it
    """.#.#
       A..B""",
    """#....
       B..#A""",
    """....B
       ....#
       A....""",
    """....
       ##.B
       A...""",
    """A....####....
       ....#####....
       .............
       ####...####..
       ####...####.B
       ####...####..""",
]
CAVES = [one for drawing in CAVES for one in turnings(drawing)]


def threes(way):
    return zip(way.tiles, way.tiles[1:], way.tiles[2:], strict=False)


@pytest.mark.parametrize("drawing", CAVES)
def test_whoever_holds_the_tiles_across_a_way_holds_it_there(drawing):
    m, at = board(drawing)
    for before, here, behind in threes(m.way(ARCHER, at["A"], at["B"])):
        held = m.across(before, here, behind)
        assert here in held
        assert not {before, behind} & {*held}
        assert m.way(ARCHER, before, behind, closed=held) is None


@pytest.mark.parametrize("drawing", CAVES)
def test_asked_to_count_less_far_it_finds_as_many_up_to_there(drawing):
    m, at = board(drawing)
    for before, here, behind in threes(m.way(ARCHER, at["A"], at["B"])):
        held = m.across(before, here, behind)
        left = held.index(here)
        right = len(held) - left - 1
        for most in (1, 2, 3):
            fewer = m.across(before, here, behind, most)
            assert (fewer.index(here), len(fewer)) == (
                min(left, most),
                min(left, most) + 1 + min(right, most),
            )


def test_a_way_two_tiles_wide_is_no_narrower_where_it_ends():
    m, at = board("....B A....")
    _, across = m.narrowest(m.way(ARCHER, at["A"], at["B"]))
    assert len(across) == 2


def test_beside_a_moat_the_way_is_as_narrow_as_the_land():
    m, at = board("mmmmm A...B mmmmm")
    assert m.narrowest(m.way(ARCHER, at["A"], at["B"])) == (spot(1, 1), [spot(1, 1)])


def test_how_wide_it_is_somewhere_counted_no_further_than_asked_for():
    m, _ = board(MEADOW)
    line = [spot(10, y) for y in range(20)]
    west, here, east = (spot(x, 10) for x in (9, 10, 11))
    assert m.across(west, here, east) == line
    assert m.across(east, here, west) == line[::-1]  # from its left to its right
    assert m.across(west, here, east, most=3) == line[7:14]


def test_who_turns_away_from_the_edge_of_the_land_is_held_by_a_line_to_the_other_edge():
    m, _ = board(MEADOW)
    line = [spot(10, y) for y in range(20)]
    assert m.across(spot(9, 0), spot(10, 0), spot(11, 1)) == line
    assert m.across(spot(11, 1), spot(10, 0), spot(9, 0)) == line[::-1]


def test_in_a_bend_the_line_lies_across_the_bend():
    m, _ = board(MEADOW)
    line = [spot(*place) for place in ((11, 9), (10, 9), (10, 10), (10, 11), (10, 12))]
    assert m.across(spot(9, 10), spot(10, 10), spot(11, 11), most=2) == line


def test_at_a_corner_that_one_can_cut_nobody_is_held_up():
    m, _ = board(MEADOW)
    assert m.across(spot(9, 10), spot(10, 10), spot(10, 11)) == []


@pytest.mark.parametrize(
    ("drawing", "high", "held"),
    [
        ("... .BA", {(1, 1): 32, (2, 0): 20}, [(2, 0)]),
        (".B A.", {(1, 0): 32, (0, 0): 20, (1, 1): 20}, [(0, 0), (1, 1)]),
    ],
)
def test_up_to_a_hilltop_it_is_as_wide_as_there_are_tiles_halfway_up(drawing, high, held):
    # it turns by a right angle there and more, for straight up from A to B it is too steep
    m, at = board(drawing, high=high)
    _, across = m.narrowest(m.way(ARCHER, at["A"], at["B"]))
    assert sorted(across) == [spot(*place) for place in held]


def test_a_line_that_lets_him_by_on_the_far_side_of_a_rock_does_not_hold_him():
    drawing = """.......
                 A..##..
                 ....B.."""
    m, at = board(drawing)
    held = m.across(at["A"], spot(1, 2), spot(2, 2))
    assert held == [
        spot(1, y) for y in range(3)
    ]  # slantwise it would be three tiles and one behind the rock
    assert m.way(ARCHER, at["A"], at["B"], closed=held) is None


def test_a_tile_counts_from_which_one_gets_on_slantwise():
    m, _ = board("""A....
                    ...#.""")
    here = spot(2, 0)
    assert m.across(spot(1, 0), here, spot(3, 0)) == [here, spot(2, 1)]


@pytest.mark.parametrize(
    ("turn", "start", "held"), [(1, 6, (6, 7, 8, 9, 14)), (-1, 13, (5, 10, 11, 12, 13))]
)
def test_along_the_front_of_a_house_no_tile_counts_but_behind_its_corner_they_do(turn, start, held):
    land = rows(MEADOW)
    land[5] = ("." * 5 + "#" + "." * 14)[::turn]
    land[6] = ("." * 5 + "#" + "..." + "#" * 6 + "." * 5)[::turn]
    m, _ = board("\n".join(land))
    found = m.across(spot(start, 4), spot(start, 5), spot(start, 6), most=4)
    assert sorted(found) == [spot(x, 5) for x in held]


GATE_IN_A_WALL = """A..........
                    ...........
                    ###ggggg###
                    ###ggggg###
                    ###ggggg###
                    ###ggggg###
                    ###ggggg###
                    ...........
                    B.........."""
MOUTHS = {  # in and out one gets over the middle tile of the north side and of the south side only, and straight on
    (x, y): [d for d in towards if d % 4 or x != 5]
    for y, towards in ((1, (3, 4, 5)), (2, (7, 0, 1)), (6, (3, 4, 5)), (7, (7, 0, 1)))
    for x in range(2, 9)
}


@pytest.mark.parametrize(("start", "goal", "turn"), [("A", "B", 1), ("B", "A", -1)])
def test_a_gate_is_as_narrow_as_the_one_tile_that_leads_in_and_out(start, goal, turn):
    m, at = board(GATE_IN_A_WALL, less=MOUTHS)
    column = [spot(5, y) for y in range(9)][::turn]
    wide = [len(m.across(*column[i : i + 3])) for i in range(7)]
    assert (wide[0], wide[3], wide[5]) == (1, 5, 1)  # before it, in it and at its end
    assert m.narrowest(m.way(ARCHER, at[start], at[goal])) == (column[1], [column[1]])


def test_a_gate_in_a_saved_game_is_as_narrow_as_that_too():
    m = real("a gate in a wall and the keep behind it")
    row = [spot(x, 6) for x in range(2, 11)]
    for line in (row, row[::-1]):
        wide = [len(m.across(*line[i : i + 3])) for i in range(6)]
        assert (wide[0], wide[5]) == (1, 1)


def test_for_a_soldier_who_wades_a_moat_is_as_wide_as_it_is():
    drawing = """.mmm.....#..
                 .mmm........
                 .mmm........
                 .mmm.....#.."""
    m, _ = board(drawing)
    _, across = m.narrowest(m.way(ARCHER, spot(1, 1), spot(11, 1)))
    assert sorted(across) == [spot(9, 1), spot(9, 2)]


def test_a_place_wider_than_asked_for_is_none():
    drawing = """....#....
                 A.......B
                 .........
                 ....#...."""
    m, at = board(drawing)
    way = m.way(ARCHER, at["A"], at["B"])
    assert m.narrowest(way, most=1) is None
    assert m.narrowest(way, most=2)[0] == spot(4, 1)


# ---- which of them can be barred


@pytest.mark.parametrize("gap", [3, 9])
def test_a_gap_between_two_trees_is_walked_around_a_hole_in_a_wall_is_not(gap):
    land = rows("""............#....
                   ............#....
                   A...............B
                   .................
                   ............#....
                   ............#....""")
    for y in (1, 3):
        land[y] = land[y][:gap] + "#" + land[y][gap + 1 :]
    m, at = board("\n".join(land))
    way = m.way(ARCHER, at["A"], at["B"])
    assert m.narrowest(way) == (spot(gap, 2), [spot(gap, 2)])
    assert m.narrowest(way, detour=0) == (spot(12, 2), [spot(12, 2), spot(12, 3)])


@pytest.mark.parametrize(
    ("drawing", "longer"),
    [
        # 12 tiles through the hole on the way, 7 and 7 through the one 7 tiles further down
        ("\n".join(["A...........B", *["......#......"] * 6, "............."]), 2),
        ("A...B .#... .....", 1),
    ],
)
def test_a_way_around_as_long_as_asked_for_counts_one_tile_longer_does_not(drawing, longer):
    m, at = board(drawing)
    way, gap = m.way(ARCHER, at["A"], at["B"]), spot(rows(drawing)[1].index("#"), 0)
    assert m.narrowest(way, most=1, detour=longer) is None
    assert m.narrowest(way, most=1, detour=longer - 1) == (gap, [gap])


@pytest.mark.parametrize(("before", "behind", "longer"), [(12, 12, 2), (14, 4, 9), (4, 14, 9)])
def test_a_long_way_around_is_found_too(before, behind, longer):
    wall = "." * before + "#" + "." * behind
    first = "A" + "." * (before + behind - 1) + "B"
    m, at = board("\n".join([first, *[wall] * 12, "." * len(wall)]))
    way = m.way(ARCHER, at["A"], at["B"])
    hole = spot(before, 0)
    # 13 steps lead down to the end of the wall, 14 when it is 14 tiles away, and 13 up again
    assert m.narrowest(way, most=1, detour=longer) is None
    assert m.narrowest(way, most=1, detour=longer - 1) == (hole, [hole])


def test_a_way_around_counts_though_the_game_would_take_a_longer_one():
    drawing = """......
                 .#..#.
                 A....B"""
    m, at = board(drawing)
    way, gap = m.way(ARCHER, at["A"], at["B"]), spot(1, 2)
    # the game leads him around over two tiles more, over the slanting steps it takes one more
    assert len(m.way(ARCHER, at["A"], at["B"], closed=[gap]).tiles) == len(way.tiles) + 2
    assert m.narrowest(way, most=1, detour=1) is None


def test_right_behind_the_start_a_way_can_be_barred_too():
    m, at = board("A.....B")
    way = m.way(ARCHER, at["A"], at["B"])
    assert m.narrowest(way, detour=5) == (spot(1, 0), [spot(1, 0)])


def test_where_no_way_leads_around_it_can_be_barred_however_long_a_detour_may_be():
    m, at = board("A.......B ....#.... ....#....")
    way = m.way(ARCHER, at["A"], at["B"])
    assert m.narrowest(way, most=1, detour=1000) == (spot(4, 0), [spot(4, 0)])


def test_a_foreign_gate_is_no_way_around():
    drawing = """...........A..
                 ..............
                 ###ggggg###.##
                 ###ggggg###.##
                 ###ggggg###.##
                 ###ggggg###.##
                 ###ggggg###.##
                 ..............
                 ...........B.."""
    m, at = board(drawing)
    m.build(buildings((9, 4, GATE, spot(3, 2))))
    way = m.way(ARCHER, at["A"], at["B"])
    assert m.narrowest(way, most=1, detour=20, team={4}) is None
    place, _ = m.narrowest(way, most=1, detour=20, team={2})
    assert place in {spot(11, y) for y in range(1, 8)}


def test_over_the_wall_a_knight_does_not_go_around_when_a_long_way_leads_around_it():
    drawing = ["A...........B", "......#......", "......w......", *["......#......"] * 7, "." * 13]
    m, at = board("\n".join(drawing))
    for kind, place in ((ARCHER, None), (KNIGHT, (spot(6, 0), [spot(6, 0)]))):
        assert m.narrowest(m.way(kind, at["A"], at["B"]), most=1, detour=3) == place


def test_what_was_closed_for_the_way_is_no_way_around_either():
    m, at = board("A...........B ......#...... ............. ......#......")
    way = m.way(ARCHER, at["A"], at["B"])
    assert m.narrowest(way, most=1, detour=5) is None
    assert m.narrowest(way, most=1, detour=5, closed=[spot(6, 2)])[0] == spot(6, 0)


def test_nobody_is_held_up_where_he_wants_to_go_to():
    drawing = """..A
                 ...
                 .B.
                 ..."""
    # up this slope the game leads him past his goal and back to it
    high = {(0, 0): 32, (1, 0): 20, (0, 1): 20, (0, 2): 20, (1, 2): 32, (2, 2): 20, (2, 3): 32}
    m, at = board(drawing, high=high)
    way = m.way(ARCHER, at["A"], at["B"])
    assert walked(way, drawing) == rows("..* ..* .** ..*")
    assert m.across(*way.tiles[1:4]) == [spot(2, 2), at["B"]]
    assert m.across(*way.tiles[2:]) == []  # a corner that he could cut
    assert m.narrowest(way, most=2, detour=1000) is None


def test_of_two_equally_narrow_places_the_first_counts():
    drawing = """..#..#..
                 A......B
                 ..#..#.."""
    m, at = board(drawing)
    assert m.narrowest(m.way(ARCHER, at["A"], at["B"]))[0] == spot(2, 1)
    assert m.narrowest(m.way(ARCHER, at["B"], at["A"]))[0] == spot(5, 1)


def test_the_tiles_where_a_way_starts_and_ends_are_no_narrow_place():
    drawing = """#.#
                 #A#
                 ...
                 ...
                 #B#"""
    m, at = board(drawing)
    place, across = m.narrowest(m.way(ARCHER, at["A"], at["B"]))
    assert (place, len(across)) == (spot(1, 2), 3)
    assert m.narrowest(m.way(ARCHER, at["A"], spot(1, 2))) is None


# ---- where a unit is going, and where it came from


def seen(*places, pace=16):
    """A trail: the tiles where a unit was seen, one view each `pace` ticks for every tile between."""
    trail, tick = [], 1000
    for before, place in zip((places[0], *places), places, strict=False):
        tick += pace * ways.apart(before, place)
        trail.append((tick, place))
    return trail


def test_the_goal_that_fits_best_comes_first_with_where_the_unit_is_by_now():
    m, _ = board(MEADOW)
    east, south, north = spot(12, 10), spot(4, 19), spot(0, 0)
    trail = seen(spot(0, 10), spot(2, 10), spot(4, 10))
    found = m.fits(SPEARMAN, trail, None, [south, north, east])
    assert [(walk["to"], walk["off"]) for walk in found] == [(east, 0), (south, 2)]
    best = found[0]
    assert best["from"] == spot(0, 10)
    assert best["at"] == 56  # it came onto the fourth tile then
    assert best["pace"] == 64 / 56
    assert m.ahead(best, 32) == spot(6, 10)


def test_of_two_goals_that_fit_alike_the_nearer_one_comes_first():
    m, _ = board(MEADOW)
    near, far = spot(8, 10), spot(16, 10)
    found = m.fits(SPEARMAN, seen(spot(0, 10), spot(4, 10)), None, [far, near])
    assert [walk["to"] for walk in found] == [near, far]


@pytest.mark.parametrize(("beside", "fitting"), [(2, 0), (3, 1)])
def test_a_walk_counts_only_when_no_view_lies_too_far_off(beside, fitting):
    m, _ = board(MEADOW)
    start, goal = spot(0, 10), spot(16, 10)
    trail = seen(start, spot(4, 13), spot(8, 10))
    assert len(m.fits(SPEARMAN, trail, [start], [goal], beside=beside)) == fitting


def test_two_tiles_beside_the_way_are_as_much_as_a_view_may_lie_off():
    m, _ = board(MEADOW)
    start, goal = spot(0, 10), spot(16, 10)
    for off, fitting in ((2, 1), (3, 0)):
        trail = seen(start, spot(4, 10 + off), spot(8, 10))
        assert len(m.fits(SPEARMAN, trail, [start], [goal])) == fitting


def test_who_turned_back_is_on_no_walk_that_goes_on():
    m, _ = board(MEADOW)
    for back, fitting in ((6, 1), (5, 0)):  # by two tiles: he may have made way for somebody
        trail = seen(spot(2, 10), spot(8, 10), spot(back, 10))
        assert len(m.fits(SPEARMAN, trail, None, [spot(16, 10)])) == fitting


def test_the_end_of_the_walk_before_does_not_count():
    m, _ = board(MEADOW)
    trail = seen(spot(4, 0), spot(4, 10), spot(8, 10), spot(12, 10))
    (walk,) = m.fits(SPEARMAN, trail, None, [spot(19, 10)])
    assert (walk["from"], walk["since"]) == (spot(4, 10), trail[1][0])
    assert m.fits(SPEARMAN, trail, [spot(4, 0)], [spot(19, 10)]) == []  # for who asks where from


def test_while_it_stood_its_walk_had_not_begun():
    m, _ = board(MEADOW)
    walking = seen(spot(4, 10), spot(8, 10))
    for since in (None, [spot(0, 10)]):
        (walk,) = m.fits(SPEARMAN, [(900, spot(4, 10)), *walking], since, [spot(19, 10)])
        assert walk["since"] == walking[0][0]


def test_where_nothing_is_named_it_is_the_walk_from_the_first_view_to_the_last():
    m, _ = board(MEADOW)
    trail = seen(spot(0, 10), spot(4, 10))
    (walk,) = m.fits(SPEARMAN, trail, None, None)
    assert (walk["from"], walk["to"]) == (spot(0, 10), spot(4, 10))
    assert m.fits(SPEARMAN, trail, None, []) == m.fits(SPEARMAN, trail, [], None) == []


@pytest.mark.parametrize(
    ("trail", "starts", "goals"),
    [
        ([(5, 5), (3, 3)], None, [(15, 15)]),
        ([(12, 8), (6, 10)], [(0, 0)], [(19, 19)]),  # both beside the way, the last one behind
    ],
)
def test_no_walk_is_overlooked_that_passes_two_tiles_beside_every_view(trail, starts, goals):
    m, _ = board(MEADOW)
    starts = starts and [spot(*place) for place in starts]
    found = m.fits(SPEARMAN, seen(*(spot(*at) for at in trail)), starts, [spot(*goals[0])])
    assert [walk["off"] for walk in found] == [2]


def test_who_is_seen_to_walk_and_not_to_run_fits_a_slower_way():
    m, _ = board(MEADOW)
    trail, goal = seen(spot(0, 10), spot(8, 10)), spot(16, 10)
    for state, ticks in ((MARCH, 12), (IDLE, 16)):
        (walk,) = m.fits(ARCHER, trail, None, [goal], state=state)
        assert walk["way"].ticks == 16 * ticks


def test_the_pace_counts_from_where_it_was_first_seen():
    m, _ = board(MEADOW)
    start, goal = spot(0, 10), spot(16, 10)
    for pace, times in ((16, 1), (24, 1.5)):
        (walk,) = m.fits(SPEARMAN, seen(spot(4, 10), spot(8, 10), pace=pace), [start], [goal])
        assert (walk["from"], walk["to"], walk["pace"]) == (start, goal, times)


def test_when_it_had_to_go_around_somebody_only_that_way_counts():
    m, at = board(ROCK)
    m.crowd(crowd((ARCHER, spot(2, 2))))
    (walk,) = m.fits(ARCHER, seen(at["A"], at["B"]), None, None, state=RECRUIT)
    assert walked(walk["way"], ROCK) == rows("..**. **#.* .....")


def test_those_who_stand_in_the_way_now_change_no_walk_that_was_seen():
    m, at = board(ROCK)
    m.crowd(crowd((ARCHER, spot(2, 2))))
    (walk,) = m.fits(ARCHER, seen(at["A"], spot(1, 1)), None, [at["B"]])
    assert walked(walk["way"], ROCK) == rows("..... **#.* ..**.")


@pytest.mark.parametrize(("beside", "more"), [(2, {}), (3, {"beside": 3})])
def test_where_it_came_from_when_it_was_first_seen_beside_its_way(beside, more):
    m, _ = board(MEADOW)
    start = spot(4, 10)
    trail = [(1000, spot(4 - beside, 10 + beside)), (1160, spot(14, 10))]
    assert [walk["from"] for walk in m.fits(SPEARMAN, trail, [start], None, **more)] == [start]


def test_where_it_came_from_is_the_place_behind_it():
    m, _ = board(MEADOW)
    west, east = spot(0, 10), spot(19, 10)
    found = m.fits(SPEARMAN, seen(spot(6, 10), spot(10, 10)), [east, west, (0, 0)], None)
    assert [(walk["from"], walk["to"], walk["off"]) for walk in found] == [(west, spot(10, 10), 0)]


@pytest.mark.parametrize("start", [".", "t"], ids=["open ground", "a tree by now"])
def test_where_it_came_from_when_it_is_not_there_yet(start):
    # to its goal behind the last tile seen the game may have led it along the edge first, not diagonally at once
    m, _ = board(start + MEADOW[1:])
    found = m.fits(SPEARMAN, seen(spot(10, 0), spot(14, 4)), [spot(0, 0)], None)
    assert [(walk["from"], walk["off"]) for walk in found] == [(spot(0, 0), 0)]
    assert spot(10, 0) in found[0]["way"].tiles


def test_asking_many_places_at_once_gives_what_each_gives_alone():
    drawing = """..........
                 ...#......
                 ...#...#..
                 .......#..
                 ..###..#..
                 .........."""
    m, _ = board(drawing)
    trail = seen(spot(4, 2), spot(5, 3), spot(6, 5))
    places = [spot(x, y) for y in range(6) for x in range(10)]

    def key(walk):
        return walk["from"], walk["off"], walk["way"].tiles, walk["at"]

    together = sorted(map(key, m.fits(SPEARMAN, trail, places, None)))
    singly = sorted(
        key(walk) for place in places for walk in m.fits(SPEARMAN, trail, [place], None)
    )
    assert together and together == singly


@pytest.mark.parametrize("named", [(6, 5), (5, 6)])
def test_a_trail_that_begins_or_ends_on_a_tree_fits_all_the_same(named):
    drawing = [["."] * 20 for _ in range(20)]
    drawing[named[1]][named[0]] = "t"  # beside the step from (5, 5) to (6, 6)
    m, _ = board(" ".join(map("".join, drawing)))
    start, tree, middle, goal = spot(1, 1), spot(*named), spot(9, 9), spot(15, 15)
    (walk,) = m.fits(SPEARMAN, seen(tree, middle), None, [goal, spot(0, 19)])
    assert (walk["to"], walk["off"]) == (goal, 1)
    (walk,) = m.fits(SPEARMAN, seen(tree, middle), [start, goal], None)
    assert walk["from"] == start
    (walk,) = m.fits(SPEARMAN, seen(start, tree), [start, goal], None)
    assert (walk["from"], walk["off"]) == (start, 1)
    assert m.onward(SPEARMAN, seen(start, tree), 5 * 16)[0] > 9


def test_through_a_foreign_gate_no_walk_fits():
    m, at = behind_the_gate(owner=4)
    trail = seen(at["A"])
    assert m.fits(ARCHER, trail, None, [at["B"]], team={2}) == []
    assert len(m.fits(ARCHER, trail, None, [at["B"]], team={4})) == 1


def test_without_a_goal_it_goes_on_as_before():
    m, _ = board(MEADOW)
    trail = seen(spot(2, 10), spot(4, 11), spot(6, 12))
    assert m.onward(SPEARMAN, trail, 64) == spot(10, 14)
    assert m.onward(SPEARMAN, trail, 0) == spot(6, 12)


def test_without_a_goal_it_goes_around_what_stands_in_its_way():
    m, _ = board(MEADOW)
    m.build(buildings((5, 2, HUT, spot(7, 9))))
    trail = seen(spot(2, 10), spot(6, 10))
    assert m.onward(SPEARMAN, trail, 6 * 16) == m.way(SPEARMAN, spot(6, 10), spot(12, 10)).tiles[6]


def test_without_a_goal_who_wades_wades_on():
    m, _ = board("m" * 12)
    assert m.onward(ARCHER, seen(spot(0, 0), spot(2, 0)), 64) == spot(6, 0)


def test_without_a_goal_it_stops_at_the_water():
    m, _ = board(".........~~~~~~~~~~~")
    assert m.onward(SPEARMAN, seen(spot(2, 0), spot(6, 0)), 128) == spot(8, 0)


def test_without_a_goal_nobody_is_taken_to_leave_the_map():
    m = ways.Ways()
    m.read(text("\n".join(["."] * 10), at=(199, 390)))  # its southern corner
    assert m.onward(SPEARMAN, [(1000, (199, 390)), (1032, (199, 392))], 1600) == (199, 392)


def test_without_a_goal_it_goes_as_far_as_it_can():
    m, _ = board("...~~~~~~~~~~~")
    assert m.onward(SPEARMAN, seen(spot(0, 0), spot(1, 0)), 128) == spot(
        2, 0
    )  # eight tiles on is the sea


def test_who_stands_still_is_taken_to_stay():
    m, _ = board(MEADOW)
    trail = [(1000, spot(5, 5)), (1050, spot(5, 5))]
    assert m.onward(SPEARMAN, trail, 100) == spot(5, 5)
    assert m.onward(SPEARMAN, trail[:1], 100) == spot(5, 5)


# ---- workers


def village():
    """Owner 2 has a bakery, two parts of a stockpile and two granaries (one without a door yet), owner 4 a stockpile."""
    return buildings(
        *((1, 2, BAKERY, spot(0, 0), spot(1, 4)), (2, 2, STOCKPILE, spot(8, 0), spot(8, 2))),
        *((3, 4, STOCKPILE, spot(12, 0), spot(12, 2)), (4, 2, STOCKPILE, spot(10, 0), spot(10, 2))),
        *((5, 2, GRANARY, spot(0, 9), spot(2, 13)), (6, 2, GRANARY, spot(9, 9))),
        (7, 2, HUT, spot(15, 15), spot(16, 18)),
    )


def test_a_worker_walks_between_his_workplace_and_the_stores_of_his_owner():
    m, _ = board(MEADOW)
    assert m.errands(BAKER, 1, village()) == {
        "work": spot(1, 4),
        "fetch": [spot(8, 2), spot(10, 2)],
        "bring": [spot(2, 13)],
    }


@pytest.mark.parametrize(
    ("kinds", "fetch", "bring"),
    [
        ((4, 18, 19, 20), [STOCKPILE], [ARMOURY]),  # those who make weapons, tanner aside
        ((21,), [DAIRY], [ARMOURY]),
        ((6, 13, 14), [], [GRANARY]),  # hunter, apple farmer, dairy farmer
        ((BAKER,), [STOCKPILE], [GRANARY]),
        ((8,), [PILE], [STOCKPILE]),  # quarry worker
        ((3, 9, 10, 11, 12, 32), [], [STOCKPILE]),
        ((15, 17), [STOCKPILE], [STOCKPILE]),  # miller, brewer
        ((36,), [STOCKPILE], []),  # innkeeper
        ((7, 31), [], []),  # mason, miner
    ],
)
def test_where_each_worker_fetches_and_where_he_brings_it(kinds, fetch, bring):
    m, _ = board(MEADOW)
    every = {kind: spot(kind % 20, kind // 20) for kind in range(1, 111)}
    village = buildings(*((100 + kind, 2, kind, at, at) for kind, at in every.items()))
    for kind in kinds:
        errands = m.errands(kind, 100 + HUT, village)
        assert (kind, errands["fetch"]) == (kind, [every[one] for one in fetch])
        assert (kind, errands["bring"]) == (kind, [every[one] for one in bring])


def test_soldiers_and_idle_people_have_no_errands():
    m, _ = board(MEADOW)
    workers = {3, 4, *range(6, 22), 31, 32, 36}
    assert {kind for kind in UNITS if m.errands(kind, 1, village())} == workers


def test_who_has_no_workplace_has_no_errands():
    m, _ = board(MEADOW)
    assert m.errands(BAKER, 99, village()) is None


def test_a_woodcutter_walks_to_the_nearest_tree_he_can_reach():
    drawing = """..................~...
                 ..................~.t.
                 ..................~~~~
                 ......................
                 ......................
                 ..........t...........
                 ......................
                 ......................
                 ......................
                 ......................
                 ......................
                 ......................
                 ......................
                 ......................
                 ......................
                 ......................
                 ......................
                 ......................
                 ................D....."""
    m, at = board(drawing)
    far, island = spot(10, 5), spot(20, 1)
    fetch = m.errands(WOODCUTTER, 7, village(), [island, far])["fetch"]
    assert at["D"] == spot(16, 18)
    assert fetch == [spot(11, 6)]  # the tile beside the tree that lies nearest to his door
    assert m.errands(WOODCUTTER, 7, village(), [island])["fetch"] == []
    assert m.errands(WOODCUTTER, 7, village())["fetch"] == []


def test_a_woodcutter_fells_no_tree_on_a_cliff():
    drawing = """t....
                 .....
                 .....
                 ....."""
    high = {(0, 0): 40}
    m, _ = board(drawing, high=high)
    hut = buildings((7, 2, HUT, spot(9, 9), spot(4, 3)))
    assert m.errands(WOODCUTTER, 7, hut, [spot(0, 0)])["fetch"] == []
    m, _ = board(drawing, high={(0, 0): 24})
    assert m.errands(WOODCUTTER, 7, hut, [spot(0, 0)])["fetch"] == [spot(1, 0)]


def test_of_two_trees_equally_near_the_first_of_the_list_counts():
    m, _ = board("\n".join(["t.........t", *["." * 11] * 5]))
    hut = buildings((7, 2, HUT, spot(9, 9), spot(5, 5)))
    trees = [spot(10, 0), spot(0, 0)]
    assert m.errands(WOODCUTTER, 7, hut, trees)["fetch"] == [spot(9, 1)]
    assert m.errands(WOODCUTTER, 7, hut, trees[::-1])["fetch"] == [spot(1, 1)]


# ---- a moat that is filled in


def test_a_moat_filled_in_is_land_on_the_copy_and_water_on_the_map_itself():
    m, at = board("A.m.B")
    dry = m.filled([ways.cell(spot(2, 0))])
    assert walked(dry.way(SLAVE, at["A"], at["B"]), "A.m.B") == ["*****"]
    assert m.way(SLAVE, at["A"], at["B"]) is None


def test_what_was_not_filled_stays_water():
    m, at = board("A.mm.B")
    assert m.filled([ways.cell(spot(2, 0))]).way(SLAVE, at["A"], at["B"]) is None


def test_a_filled_moat_lies_low_so_nobody_steps_from_it_onto_a_wall():
    m, at = board("A.m.B", high={(2, 0): 0, (3, 0): 98, (4, 0): 98})
    dry = m.filled([ways.cell(spot(2, 0))])
    assert dry.height[ways.cell(spot(2, 0))] == 8
    assert dry.way(SLAVE, at["A"], spot(2, 0))
    assert dry.way(SLAVE, at["A"], at["B"]) is None


def test_a_moat_at_the_edge_of_the_map_leads_nobody_out_of_it():
    first, _ = ways.row(TOP)
    m = ways.Ways()
    m.read(text("m.", at=(first, TOP)))
    dry = m.filled([ways.cell((first, TOP))])
    beyond = [ways.cell((first - 1, y)) for y in (TOP - 1, TOP, TOP + 1)]
    assert [dry.link[place] for place in beyond] == [0, 0, 0]
    assert dry.link[ways.cell((first + 1, TOP))] >> 6 & 1  # from the grass beside it one steps west


def test_gate_drawbridge_and_moat_passage_cache_invalidation():
    """Wave 14B Astra P2 / OpenSHC removeMoat fidelity:
    1. Partial `read()` closing a gate or raising a drawbridge/digging moat MUST invalidate stale
       `passage` bits on both read cells AND adjoining rim cells outside the read rectangle.
    2. `_shut()` must remove zeroed keys from `passage` (no stale `0` residue).
    3. Laying a closed building/gate via `build()` must not resurrect stale passage bits via `_relink`.
    4. `filled()` (OpenSHC `removeMoat 0x005113F0`) must deep-copy `passage`, set `height=8`,
       clear `MOAT`, relink all 8 directions, and clear climbing/wet caches."""
    # --- 1 & 2. Drawbridge before a gate: partial read closing gate / turning drawbridge to moat ---
    m = real("a drawbridge before a gate")
    gate_tile = spot(9, 8)
    bridge_tile = spot(8, 8)
    gate_c = ways.cell(gate_tile)
    bridge_c = ways.cell(bridge_tile)
    assert bridge_c in m.passage and gate_c in m.passage
    assert m.link[bridge_c] & (1 << 2)  # east onto gate

    # Populate climbing & wet caches first to verify invalidation on read()/build()/filled()
    _ = m.steep(back=False)
    _ = m._wet(back=False)
    assert m.climbing and m._wet_cache

    # Partial read covering ONLY the gate tile (9, 8) closing it (link=00, same logic/height/kind!)
    closed_gate_word = f"00:28:1:{m.logic[gate_c]:x}:{m.height[gate_c]}:{m.kind[gate_c]}"
    gx, gy = gate_tile
    m.read(f"tick 200 x0={gx} y0={gy} x1={gx} y1={gy}\n{closed_gate_word}\n")
    assert not (m.link[bridge_c] & (1 << 2)), "outside bridge tile must lose step into closed gate"
    assert not (m.passage.get(bridge_c, 0) & (1 << 2)), "outside passage bit must be cleared"
    assert all(v != 0 for v in m.passage.values()), "passage must not keep 0-valued entries"
    assert not m.climbing and not m._wet_cache

    # --- 2b. Removing a drawbridge via build() restores MOAT and clears passage without 0 residue ---
    m2 = real("a drawbridge before a gate")
    b_all, _ = standing("a drawbridge before a gate")
    # Drop drawbridge building #196 from building table
    cols = b_all["columns"]
    nr_col = cols.index("number")
    without_bridge = {
        "columns": cols,
        "rows": [row for row in b_all["rows"] if row[nr_col] != 196],
    }
    _new, gone = m2.build(without_bridge)
    assert 196 in gone
    assert bridge_c not in m2.passage
    assert all(v != 0 for v in m2.passage.values())
    assert not (m2.link[gate_c] & (1 << 6)), "gate tile must lose west step onto removed drawbridge"

    # --- 3. Laying a closed building onto a tile bordering an open gate clears stale passage ---
    m3 = real("a drawbridge before a gate")
    # Place a granary/hovel (kind 1 = 2x2 BUILT) overlapping (8, 8)
    cols3 = b_all["columns"]
    with_blocker = {
        "columns": cols3,
        "rows": [*b_all["rows"], [999, 2, 1, bridge_tile[0], bridge_tile[1], 0, 0, 0]],
    }
    m3.build(with_blocker)
    assert not (m3.link[gate_c] & (1 << 6)), "new closed building must clear incoming passage bit"
    assert not (m3.passage.get(gate_c, 0) & (1 << 6))

    # --- 4. filled() isolates `passage` copy, sets height=8, clears MOAT, relinks 8 neighbors ---
    m4, at4 = board("A.m.B", high={(2, 0): 0})
    moat_c = ways.cell(spot(2, 0))
    m4.passage[ways.cell(at4["A"])] = 1 << 2
    rev_before = m4._rev
    dry = m4.filled([moat_c])
    assert dry.passage is not m4.passage
    dry.passage[moat_c] = 1
    assert moat_c not in m4.passage, "mutating filled() passage must not mutate original map"
    assert dry.height[moat_c] == ways.LEVEL == 8
    assert not (dry.logic[moat_c] & ways.MOAT)
    assert dry._rev > rev_before
    assert dry.way(SLAVE, at4["A"], at4["B"]) is not None
    assert m4.way(SLAVE, at4["A"], at4["B"]) is None
