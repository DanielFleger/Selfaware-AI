# -*- coding: utf-8 -*-
"""Dry check of lordschutz.py: made-up situations, no game. Returns 0 when all is as expected. The counter-check 'sabotage'
takes our lord out of the list of our own lords: D, E, G and H have to turn red.
Until 26.12.2026 it also checked that no enemy lord was attacked before tick 9600; Daniel had that rule taken out."""
import sys
import selfaware.execution.lordschutz as S

L = {5: {"typ": 55, "besitzer": 1}, 9: {"typ": 55, "besitzer": 2}, 30: {"typ": 73, "besitzer": 1}, 31: {"typ": 70, "besitzer": 1},
     40: {"typ": 70, "besitzer": 2}}
fehler = 0
def pruefe(name, ok):
    global fehler
    fehler += not ok
    print("%s  %s" % ("OK  " if ok else "ROT ", name))

def look(tick):
    """What the one who leads the units tells it every round."""
    S.aktualisieren(tick, L)
    if "sabotage" in sys.argv:
        S.STAND["eigen"] = set()


look(5000)
c, m = S.pruefe({"angriff": {"einheiten": [30, 31], "ziel": 9}})
pruefe("A her soldiers may go at an enemy lord from the first tick on", c is not None and not m)
c, m = S.pruefe({"angriff": {"einheiten": [30, 31], "ziel": 40}})
pruefe("B an attack on a soldier stays", c is not None and not m)
c, m = S.pruefe({"angriff": {"einheiten": [30, 5], "gebaeude": 77}})
pruefe("C an attack on a building stays", c is not None and not m)
c, m = S.pruefe({"angriff": {"einheiten": [30, 31, 5], "ziel": 9}})
pruefe("D our lord is taken out of an attack on a lord", c is not None and c["angriff"]["einheiten"] == [30, 31] and m)
c, m = S.pruefe({"angriff": {"einheiten": [5], "ziel": 9}})
pruefe("E our lord alone against a lord is dropped", c is None and m)
c, m = S.pruefe({"angriff": {"einheiten": [5, 30], "ziel": 40}})
pruefe("F our lord may defend himself against a soldier", c is not None and c["angriff"]["einheiten"] == [5, 30] and not m)
p, ms = S.filtern({"befehle": [{"angriff": {"einheiten": [5], "ziel": 9}}, {"lagebild": True}]})
pruefe("G a list: the order of our lord goes, the others stay", p is not None and p["befehle"] == [{"lagebild": True}] and ms)
p, ms = S.filtern({"befehle": [{"angriff": {"einheiten": [5], "ziel": 9}}]})
pruefe("H a list with nothing else in it is not sent", p is None and ms)
p, ms = S.filtern({"eigenesGefecht": True})
pruefe("I other messages stay as they are", p == {"eigenesGefecht": True} and not ms)
print("ERGEBNIS: %d Fehler" % fehler)
raise SystemExit(1 if fehler else 0)
