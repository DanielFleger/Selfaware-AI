# -*- coding: utf-8 -*-
"""Schlafwerbung (W1, Blatt SAI_2026-11-24_plan-wirtschaft.html): Gebaeude schlafen legen, die frei gewordenen Bauern anwerben, wieder wecken.

Daniel 24.11.2026 23:05: "Wir koennten gleichzeitig natuerlich auch 500 berittene ausbilden aber dafuer haben wir noch nicht das gebaeude
in schlaf setzten um zu rekrutieren eingefuehrt was gerade bei notrekrutierungen oder zuviel geld sinnvoll sein koennte. Wir schlaefern
einfach z.B. Eisenminen oder andere gebaeude ein rekrutieren und lassen dann die bauern diese gebaeude wieder besetzen indem wir das
schlafen aufheben"; 23:20 "Ja, so starten" (W0 messen, dann W1 bauen).

Gemessen (W0, Wissensregister L188, 24.11. 23:22-23:25, 2 Laeufe): Spielbefehl 43 je Laufzeit-Art schaltet den Schlaf um (Schlaf-Byte
0x0115DF8C + Spieler x 0x39F4 + Art); 55 Eisenminen + 17 Steinbrueche schlafend -> Bauern am Feuer 0-4 auf 139-144; noch einmal Befehl 43 ->
sofort wieder an der Arbeit. Berittener Bogenschuetze (74) am Soeldnerposten 75 Gold.

Je Runde (zwei Runden fuer einen Zug):
1. Wecken-Waechter: schlaeft eine unserer Arten, die dieses Modul nicht schlafen gelegt hat, oder laenger als SCHLAF_MAX Takte -> wecken, laut.
2. Hat das Modul in der Runde davor schlafen gelegt: so viele Reiter anwerben, wie Bauern am Feuer sitzen und das freie Gold bezahlt,
   dann alle schlafenden Arten wecken - im selben Schritt.
3. Sonst: kauft das freie Gold mindestens MIN_KOEPFE Koepfe mehr, als Bauern am Feuer sitzen, und steht ein Soeldnerposten -> die
   gemessenen Arten schlafen legen (nur die, die wach sind).
Befehl 43 ist ein Umschalter: das Modul schaltet nur, nachdem es den Schlaf-Zustand gelesen hat. Die Klasse rechnet nur; Lesen und Senden
macht der Lenker (zustand, befehl).
"""

from selfaware.baukasten import einheiten as EH

SCHLAF_ADR = 0x0115DF8C  # + Spieler x SPIELER_SCHRITT + Laufzeit-Art (ProcessBuildingSleepUpdate; Lauf F 02.11., W0 24.11.)
SPIELER_SCHRITT = 0x39F4
BEFEHL_SCHLAF = 43
ARTEN = {
    5: "Eisenmine",
    20: "Steinbruch",
}  # gemessen W0 (L188); weitere Arten erst nach eigener Messung
REITER = 74  # berittener Bogenschuetze (W1: braucht keine Waffen), 75 Gold gemessen
MIN_KOEPFE = 1  # Daniel 24.11.2026 23:35 "ja nur gold": schon ab einem bezahlbaren Kopf (vorher eigener Startwert 20)
SCHLAF_MAX = 1000  # eigener Startwert: laenger schlaeft keine Art (W0: Bauern nach <50 Takten am Feuer, eine Runde ~380 Takte)


def schlaf_adresse(sp, art):
    return SCHLAF_ADR + sp * SPIELER_SCHRITT + art


class Schlafwerbung:
    def __init__(self, sp, typ=REITER):
        self.sp = sp
        self.typ = typ
        self.preis = EH.ARTEN[typ].gold
        self.seit = None  # Takt, an dem dieses Modul schlafen gelegt hat
        self.geschlafen = set()  # Arten, die dieses Modul schlafen gelegt hat
        self.geworben = 0

    def schritt(self, t, gold_frei, feuer, schlaf, posten):
        """Eine Runde. schlaf = {Art: 0/1} (gelesen), posten = Nummer des Soeldnerpostens oder None.
        Gibt (befehle, texte); befehle = [("schlaf", art)] (Umschalten) und [("werbe", typ, posten)]."""
        befehle, texte = [], []
        wach = lambda a: befehle.append(("schlaf", a))  # noqa: E731 - Umschalten einer schlafenden Art = wecken
        fremd = [a for a, s in schlaf.items() if s and a not in self.geschlafen]
        zu_lang = self.seit is not None and t - self.seit > SCHLAF_MAX
        if fremd or zu_lang:
            for a in sorted(a for a, s in schlaf.items() if s):
                wach(a)
            texte.append(
                "SCHLAF-WAECHTER: %s geweckt (%s)"
                % (
                    ", ".join(
                        ARTEN.get(a, str(a)) for a in sorted(a for a, s in schlaf.items() if s)
                    ),
                    "nicht von der Schlafwerbung"
                    if fremd
                    else "schlief %d Takte" % (t - self.seit),
                )
            )
            self.seit, self.geschlafen = None, set()
            return befehle, texte
        if self.seit is not None:
            n = max(0, min(feuer, gold_frei // self.preis)) if posten is not None else 0
            befehle += [("werbe", self.typ, posten)] * n
            self.geworben += n
            for a in sorted(a for a, s in schlaf.items() if s):
                wach(a)
            texte.append(
                "SCHLAFWERBUNG: %d %s angeworben (Bauern am Feuer %d, freies Gold %d), %s geweckt"
                % (
                    n,
                    EH.name(self.typ),
                    feuer,
                    gold_frei,
                    ", ".join(ARTEN[a] for a in sorted(self.geschlafen)),
                )
            )
            self.seit, self.geschlafen = None, set()
            return befehle, texte
        fehlen = gold_frei // self.preis - feuer
        if posten is None or fehlen < MIN_KOEPFE:
            return befehle, texte
        schlafen = [a for a in ARTEN if not schlaf.get(a)]
        if not schlafen:
            return befehle, texte
        befehle += [("schlaf", a) for a in schlafen]
        self.seit, self.geschlafen = t, set(schlafen)
        texte.append(
            "SCHLAFWERBUNG: %s schlafen gelegt - freies Gold %d kauft %d Koepfe, am Feuer nur %d"
            % (", ".join(ARTEN[a] for a in schlafen), gold_frei, gold_frei // self.preis, feuer)
        )
        return befehle, texte
