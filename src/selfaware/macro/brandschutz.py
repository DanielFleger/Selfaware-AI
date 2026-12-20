# -*- coding: utf-8 -*-
"""B1 Brandschutz: brennt ein eigenes Gebaeude, wird es sofort abgerissen (Daniel 24.11.2026 19:56 "zerstöre unsere eigenen gebäude wenn diese
zu lange brennen bzw. wenn es gerade möglich ist zerstöre sie sofort damit das feuer sich nicht ausbreitet", 21:47 "Ja, so bauen";
Blatt SAI_2026-11-24_plan-lord-brandschutz.html).

Gemessen im Sandkasten 24.11. (tools/experiments/brand_messen.py, je 2 Laeufe): ein brennendes Gebaeude faellt (L177: die Brandzeit geht erst auf 0,
wenn es weg ist); ein brennender Soeldnerposten stand nach 1.500 Takten noch und hielt das Feuer am Leben. Der Abriss im ersten Brandtakt
wurde angenommen (4 von 4), nahm die Quelle weg und senkte das Bodenfeuer (hoechstens 178-228 statt 269-301 Felder); er gibt die halben
Kosten zurueck (Wissensregister A1). Nachbarn 1 Feld weg fingen trotzdem nach 20-30 Takten Feuer - gegen sie hilft der Abstand beim Bauen
(B3, services/gefahrenzone.py), nicht der Abriss.

Ausnahmen (nie automatisch abgerissen, Meldung je Brand): NIE_ABREISSEN - ihr Abriss vernichtet den Inhalt (Spielwissen 04.10.: "Abreissen
vernichtet alles im Lager") oder geht nicht. Ob sich der Abriss dort lohnt, rechnet spaeter die Wertrechnung (offen).
Pruefung ohne Spiel: tests/test_brandschutz.py.
"""

NIE_ABREISSEN = {
    41: "Bergfried",
    10: "Lagerplatz (Inhalt ginge verloren)",
    19: "Kornspeicher (Inhalt ginge verloren)",
}
WIEDERHOLEN = 100  # eigener Startwert: so viele Takte nach einem Abriss-Befehl, der nicht wirkte, wird er wiederholt


class Brandschutz:
    def __init__(self, sp):
        self.sp = sp
        self.gesendet = {}  # uid -> Takt des letzten Abriss-Befehls
        self.gemeldet = set()  # uid der Ausnahmen, die schon gemeldet sind
        self.braende = set()  # uid jedes eigenen Gebaeudes, das in dieser Partie gebrannt hat (Fehlergroesse eigene_braende)

    def schritt(self, G, t, abreissen):
        """G: Gebaeudeliste ({nr: {besitzer, typ, x, y, uid, feuer}}), abreissen(nr) -> Antwortzeilen. Gibt [Ereignis-Texte]."""
        aus = []
        for nr, g in sorted((G or {}).items()):
            if g.get("besitzer") != self.sp or (g.get("feuer") or 0) <= 0:
                continue
            uid = g.get("uid") or nr
            if uid not in self.braende:
                self.braende.add(uid)
            if g["typ"] in NIE_ABREISSEN:
                if uid not in self.gemeldet:
                    self.gemeldet.add(uid)
                    aus.append(
                        "BRAND: %s Nr %d bei (%d,%d) brennt - nicht abgerissen (%s)"
                        % (
                            NIE_ABREISSEN[g["typ"]].split(" (")[0],
                            nr,
                            g["x"],
                            g["y"],
                            NIE_ABREISSEN[g["typ"]],
                        )
                    )
                continue
            if t - self.gesendet.get(uid, -(10**9)) < WIEDERHOLEN:
                continue
            wieder = uid in self.gesendet
            self.gesendet[uid] = t
            antwort = " ".join(str(z) for z in (abreissen(nr) or []) if "ABREISS" in str(z).upper())
            aus.append(
                "BRAND: Gebaeude Nr %d (Art %d) bei (%d,%d) brennt (Brandzeit %d) - %sabgerissen: %s"
                % (
                    nr,
                    g["typ"],
                    g["x"],
                    g["y"],
                    g["feuer"],
                    "erneut " if wieder else "",
                    antwort[-120:] or "keine Antwort",
                )
            )
        return aus
