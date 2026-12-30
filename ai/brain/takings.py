"""What her men at an enemy's castle really bring: a book for each enemy, and by that the next man is paid.

Until 30.12.2026 a man more for his houses was raised for what the reckoning promised, however the men before him had done. In 29 matches
1,653 assassins set off, 961 fell, and the houses they took were worth 28,455 gold (DD-Berichte/SAI/belege/2026-12-30_sieben-wege,
versprochen.py). So now the reckoning is what she begins with, and the longer her men are at him the more counts what they took there:

  took    the houses they felled, at what raid.py says he loses with them, and whoever of his fell beside one of them: a soldier at his
          price, a worker at what he is missed for until another one has come (FALLS)
  lost    the price of those of hers who fell there, outside of a storm: a storm has its own reckoning (aims.Aims.learn)
  ticks   for how long how many of hers were there or on their way

What was long ago says little about today - his best houses fall first, and he gets more guards -: all of it fades (PAYS_BACK).

strike.py writes it and asks it. Nothing here talks to the game."""

import importlib.util
import math
import os


def _beside(name):
    """A module that lies beside this file, loaded by its path as her starter loads this one."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py")
    spec = importlib.util.spec_from_file_location("samurai_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


units = _beside("units")

WORKERS = frozenset(
    {1, 3, 4, *range(6, 9), *range(10, 22), *range(31, 37)}
)  # source: shc-lexicon enum_einheiten.txt, UnitType
BRINGS = (
    12.8 / 800
)  # source: ai/catalog/worths.json - gold a tick, an apple farmer's 12.8 gold a game month
# For so many ticks one worker is missing for each who fell, until as many are there as before: another peasant comes to the fire, half of
# the time within 154 ticks at a computer player. Until 30.12.2026 one counted as all he would have brought in fifteen months, 192 gold
FALLS = (
    945 * BRINGS
)  # source: belege/2026-12-30_sieben-wege/arbeiter_wert.txt, 862 of them in 101 records
BLOW = 2  # source: own choice SAI 30.12.2026, tiles - who fights hand to hand and stands that near can have struck
# Until a man has been there for so long the reckoning counts more than what he brought
PAYS_BACK = 9600  # source: ai/brain/aims.py PAYS_BACK, the same


def worth(kind):
    """What an enemy loses with one of his people of this kind, in gold."""
    return FALLS if kind in WORKERS else units.price(kind) if kind in units.UNITS else 0.0


class Book:
    """What came of it at one enemy, all of it faded (Takings.look)."""

    def __init__(self):
        self.took = self.lost = self.ticks = 0.0
        self.hoped = 0.0  # what was reckoned that those who were there would bring in these ticks


class Takings:
    def __init__(self):
        self.books = {}  # enemy -> Book
        self.people = {}  # the people of her enemies at the look before: unit -> (owner, kind, tile)
        self.tick = None
        self.killed = {"workers": 0, "soldiers": 0}  # beside her men, since the start of the match

    def book(self, enemy):
        return self.books.setdefault(enemy, Book())

    def look(self, tick, out, positions, people, keeps, aimed=None, hopes=None):
        """`out`: {a man of hers who is at an enemy: that enemy}; `people`: those of all enemies who live now; `keeps`: the places whose lord
        stands - with him all of his go, and nobody has struck them. `aimed`: at whom hers shoot; without it whoever stood beside them has
        been struck. `hopes`: {a man of hers: the gold for a tick reckoned for him}."""
        gone = max(0, tick - self.tick) if self.tick is not None else 0
        left = math.exp(-gone / PAYS_BACK)
        for book in self.books.values():
            book.took, book.lost, book.ticks = book.took * left, book.lost * left, book.ticks * left
            book.hoped *= left
        for nr, enemy in out.items():
            self.book(enemy).ticks += gone
            self.book(enemy).hoped += gone * (hopes or {}).get(nr, 0.0)
        for nr, (owner, kind, at) in self.people.items():
            if (nr in people and people[nr][0] == owner) or owner not in keeps or not worth(kind):
                continue
            struck = (
                nr in aimed
                if aimed is not None
                else any(
                    self._beside(positions.get(mine), at)
                    for mine, enemy in out.items()
                    if enemy == owner
                )
            )
            if struck:
                self.killed["workers" if kind in WORKERS else "soldiers"] += 1
                self.took(owner, worth(kind))
        self.people, self.tick = people, tick

    @staticmethod
    def _beside(mine, at):
        return mine is not None and max(abs(mine[0] - at[0]), abs(mine[1] - at[1])) <= BLOW

    def took(self, enemy, gold):
        self.book(enemy).took += gold

    def lost(self, enemy, gold):
        self.book(enemy).lost += gold

    def paid(self, enemy, rate):
        """The gold one man more brings there in a tick: what is reckoned for him (`rate`), and by how much more or less those before him
        brought than was reckoned for them - the longer they were there the more that counts. Not what they brought on the average: ten
        who shoot all there is to shoot at say nothing about an eleventh."""
        book = self.books.get(enemy)
        if book is None:
            return rate
        return rate + (book.took - book.lost - book.hoped) / (PAYS_BACK + book.ticks)
