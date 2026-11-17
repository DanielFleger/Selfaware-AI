"""Kern 42 Bereitschaft (Plan_Taktstart.md, Daniel 17.11.2026 20:31/20:32): der Lenker setzt den stehenden Startbefehl im Kern."""

from selfaware.baukasten import raid as RB


class FalscheLeitung:
    def __init__(self):
        self.auftraege = []

    def auftrag(self, art, nr, a=0, b=0, vorrang=0, frist=0, auftraggeber=0):
        self.auftraege.append((art, nr, a, b, auftraggeber))


def test_setzt_startbefehl_auf_naechsten_feindlichen_kornspeicher():
    G = {
        7: {"typ": 19, "besitzer": 2, "x": 200, "y": 200},  # feindlich, weit
        8: {"typ": 19, "besitzer": 3, "x": 150, "y": 160},  # feindlich, nah
        9: {"typ": 19, "besitzer": 1, "x": 101, "y": 101},  # eigener
        10: {"typ": 20, "besitzer": 2, "x": 100, "y": 100},  # kein Kornspeicher
    }
    k = FalscheLeitung()
    assert RB.bereitschaft(k, G, 1, (100, 100)) == 8
    assert k.auftraege == [(26, 24, 8, 0, 1)]


def test_ohne_feindlichen_kornspeicher_kein_befehl():
    k = FalscheLeitung()
    assert RB.bereitschaft(k, {9: {"typ": 19, "besitzer": 1, "x": 1, "y": 1}}, 1, (0, 0)) is None
    assert k.auftraege == []


def test_lenker_ruft_bereitschaft_nach_raid_kern():
    import pathlib

    from selfaware import workspace

    text = pathlib.Path(workspace.ROOT, "src/selfaware/runtime/live/erstes_spiel.py").read_text(
        encoding="utf-8"
    )
    i = text.index("def erster_angriff(wann)")
    teil = text[i : text.index("\ndef ", i + 10)]
    assert "raid_kern(wf, 1, [])" in teil
    assert teil.index("RB.bereitschaft(wf.kern.leitung") > teil.index("raid_kern(wf, 1, [])")
