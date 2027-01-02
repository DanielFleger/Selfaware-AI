# -*- coding: utf-8 -*-
"""The lord lock, for every way an order takes to the game: our own lord never goes at another lord (Daniel 11.10.2026, 16:11).
It sits in befehl.sende, through which every order passes: our lord is taken out of an attack on an enemy lord, and an attack
of his alone is dropped. Since 30.12.2026 he may when the order says so (LORD_MAY): SamurAI gives it only when she has
reckoned that he keeps at least half of his health even in a bad case (ai/brain/army.py _lord). Whoever leads the units tells it the lords of every round (aktualisieren).

Until 26.12.2026 a second rule sat here, that of 11.10.2026, 16:41: no attack on an enemy lord before tick 9600, the first year of
the game. Daniel had it taken out with everything that hung on it: SamurAI chooses her aims herself (ai/brain/aims.py).

What no lock on orders catches: units who get into a fight by themselves - only distance helps there."""

import collections
import threading

LORD_TYP = 55
MELDUNGEN_MAX = 256
_LOCK = threading.Lock()
STAND = {"t": None, "feind": set(), "eigen": set(), "lords": {}, "sp": None}
MELDUNGEN = collections.deque(maxlen=MELDUNGEN_MAX)
LORD_MAY = "eigenerLord"


def aktualisieren(t, L, sp=1):
    lords = {
        n: e.get("besitzer")
        for n, e in L.items()
        if e.get("typ") == LORD_TYP and e.get("besitzer") not in (0, None)
    }
    enemies = {n for n, o in lords.items() if o != sp}
    own = {n for n, o in lords.items() if o == sp}
    with _LOCK:
        STAND["t"] = t
        STAND["sp"] = sp
        STAND["lords"] = lords
        STAND["feind"] = enemies
        STAND["eigen"] = own


def pruefe(cmd):
    """Gibt (Befehl oder None, Meldung oder None)."""
    a = cmd.get("angriff") if isinstance(cmd, dict) else None
    if isinstance(a, dict) and LORD_MAY in a:  # the word is for this lock, not for the game
        allowed = a[LORD_MAY] is True
        a = {k: v for k, v in a.items() if k != LORD_MAY}
        cmd = dict(cmd, angriff=a)
        if allowed:
            return cmd, None
    if not isinstance(a, dict):
        return cmd, None
    sp = cmd.get("player")
    with _LOCK:
        t = STAND.get("t")
        lords = STAND.get("lords")
        if sp is not None and lords:
            own = {n for n, o in lords.items() if o == sp}
            enemies = {n for n, o in lords.items() if o != sp}
        else:
            own = set(STAND.get("eigen", ()))
            enemies = set(STAND.get("feind", ()))
    if a.get("ziel") not in enemies:
        return cmd, None
    einheiten = list(a.get("einheiten", []))
    ohne = [n for n in einheiten if n not in own]
    if len(ohne) == len(einheiten):
        return cmd, None
    if not ohne:
        return (
            None,
            "LORDSPERRE: Angriff auf den gegnerischen Lord %s allein mit unserem Lord verworfen (Tick %s)"
            % (a["ziel"], t),
        )
    c = dict(cmd)
    c["angriff"] = dict(a, einheiten=ohne)
    return (
        c,
        "LORDSPERRE: unser Lord aus dem Angriff auf den gegnerischen Lord genommen (Tick %s)" % t,
    )


def filtern(paket):
    """Fuer befehl.sende: {"befehle": [...]} durch pruefe() schicken. Gibt (Paket oder None, Meldungen)."""
    if not isinstance(paket, dict) or "befehle" not in paket:
        return paket, []
    neu, meld = [], []
    for c in paket["befehle"]:
        c2, m = pruefe(c)
        if m:
            meld.append(m)
        if c2 is not None:
            neu.append(c2)
    if meld:
        with _LOCK:
            MELDUNGEN.extend(meld)
    return (dict(paket, befehle=neu) if neu else None), meld
