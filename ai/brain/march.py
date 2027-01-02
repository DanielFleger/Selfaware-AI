"""Men who go together: from station to station to the tile where they wait for each other, out of sight or out of fire. Her
assassins (strike.py) and her slaves (raid.py) go so.

Nothing here talks to the game, and nothing here decides where to."""

TOGETHER = 0.8  # source: own choice SAI 26.12.2026 - when this share of them is there they begin


def apart(one, other):
    return max(abs(one[0] - other[0]), abs(one[1] - other[1]))


def beside(here, house):
    """The tile beside a house where somebody stands who has come to it from this tile."""
    return tuple(
        min(max(at, corner - 1), corner + house.side)
        for at, corner in zip(here, house.corner, strict=True)
    )


def comes_to(here, way, house, idle, ahead):
    """Whether a man will work at the house from the tile that was chosen for him, the last one of his `way`, when he is told to
    now: the game takes the tile beside it that is nearest to him."""
    if len(way) > 1:
        return False
    far, near = apart(here, way[0]), beside(here, house)
    if far <= 1 and tuple(here) == tuple(way[0]) or idle and far <= 2:
        return True
    # not from a corner, and only on the side that was chosen: around the corner his shooters may see him. On 29.12.2026 a man
    # three tiles short of the side that hid him was told to begin, the game led him to the other one, and there he lost 12,000
    # of his 15,000 health to six archers on the keep (DD-Berichte/SAI/belege/2026-12-29_partie-1718/waffenkammer_weg.txt)
    across, down = (
        corner <= at < corner + house.side for at, corner in zip(near, house.corner, strict=True)
    )
    same = (down and near[0] == way[0][0]) or (across and near[1] == way[0][1])
    return same and far < ahead and apart(near, way[0]) <= 1


class March:
    """Units on their way: `route` the stations, at the last of them they gather; `far` the tiles of the whole way."""

    def __init__(self, units, route, tick, far=0):
        self.units, self.sent, self.far = list(units), tick, far
        self.route = [tuple(tile) for tile in route]
        self.at = {}  # unit -> which of the stations he goes to
        self.there = None  # the tick at which the first of them stood at the last station

    @property
    def gather(self):
        return self.route[-1]

    def stations(self, positions, men, near, leads=None, soon=0):
        """{tile: who goes there now}: each of them goes from station to station. `near`: so near to one he goes on to the next.
        `leads`: which station, this one or one after it, whoever stands on this tile is told at once. It is asked for everybody who
        gets a new one and for those who will be at theirs `soon`: so many tiles from it."""
        found, last = {}, len(self.route) - 1
        for nr in men:
            told, here = self.at.get(nr), positions[nr]
            at = told or 0
            while at < last and apart(here, self.route[at]) <= near:
                at += 1
            if leads and at < last and (at != told or apart(here, self.route[at]) <= soon):
                at = leads(tuple(here), at)
            self.at[nr] = at
            found.setdefault(self.route[at], []).append(nr)
        return found

    def gathered(self, positions, tick, men, near, waits, pace):
        """Whether they begin: most of them stand within `near` tiles of the tile where they gather, or they have waited for
        `waits` ticks for the others - or for a way there, at `pace` ticks a tile."""
        there = [nr for nr in men if apart(positions[nr], self.gather) <= near]
        if there and self.there is None:
            self.there = tick
        if len(there) >= TOGETHER * len(self.units):
            return True
        return self.late(tick, waits, pace) or (
            self.there is not None and tick - self.there >= waits
        )

    def late(self, tick, waits, pace):
        """Whether they should have come long ago: twice the time of the way, and then `waits` ticks more."""
        return tick - self.sent >= 2 * self.far * pace + waits

    def on_one_tile(self, positions, men, idle):
        """Whether all who live stand on the tile where they gather or right beside it. Who stands still elsewhere while others are
        there does not get there and is not waited for; whoever walks is, however long he takes: nobody hits them there. On
        29.12.2026 five of six slaves went in from up to seven tiles off, the sixth 60 tiles behind them, and all six fell
        one after the other (DD-Berichte/SAI/belege/2026-12-29_partie-rueckweg/sklaven_weg.txt)."""
        there = {nr for nr in men if apart(positions[nr], self.gather) <= 1}
        return bool(there) and all(nr in idle for nr in men if nr not in there)
