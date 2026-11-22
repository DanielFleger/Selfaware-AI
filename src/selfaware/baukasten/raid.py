"""Der Raid als eigenes Modul (B-176, B-179, docs/plans/Plan_Baukasten.md, Schritt 4).

RaidEinsatz steuert Vorstoss, Deckung, Brandtrupp und Reiterjagd. RaidBestellung entscheidet, welche Raid-Einheiten eine Runde gekauft werden.
Beide sind Steckplaetze (raideinsatz, raidbestellung), eine Aufstellung kann also andere Versionen einsetzen.

RaidBestellung kauft wie vor B-179: erst die Assassine, dann die Soeldner, beide mit dem Gold vom Rundenanfang. In der Partie raid_frueh vom 09.11. kamen so
von 13 bestellten Berittenen Bogenschuetzen nur 3 an (data/research/raid_frueh_20261109/Ergebnis_Raid_frueh.md).
RaidBestellungMitKasse gibt das Gold einer Runde nur einmal aus und kauft in einer festen Reihenfolge: Was fehlt, geht vor, auch wenn das Gold erst spaeter reicht.
RaidBestellungNachWirkung hat keine feste Reihenfolge: Gekauft wird, was gegen die sichtbaren Ziele am meisten Wirkung je Gold hat (B-181).
"""

import dataclasses

from selfaware.baukasten import einheiten as EH
from selfaware.baukasten import wirkung as WK
from selfaware.micro.tasks import raids as RA

ASSASSINE, ASSASSINE_GOLD = 73, 70  # SOELDNER_GOLD in erstes_spiel.py
# Daniel 09.11.: erst Sklaven, dann Berittene, dann Assassinen. Die Schleuderer stehen wie in raids.werbung vor den Reitern, mit deckung_soll 0 sind sie aus.
REIHENFOLGE = ("sklaven", "schleuderer", "reiter", "assassinen")
# B-182 (Plan_Wegfuehrung.md): Zwecke, die am Ziel auch in Gefahr angreifen duerfen - nur auf Daniels Freigabe.
# Daniel 11.11. 21:48 auf die Frage "Sollen die Waechter ueber die Wegfuehrung laufen und unter Beschuss angreifen duerfen?": "Ja, freigeben" - dazu "waechter".
# Daniel 11.11. 19:40 auf die Frage "Darf der Nahkampf-Raid Ziele unter Beschuss angreifen?": "Gerne freigeben" - nur der
# Nahkampf-Raid (Grundgesetz P1.37). Sein Standplatz ist das Ziel selbst (793 von 803 seiner Ziele vom 10.11. lagen in Gefahr,
# S115), seine Zielwahl nach Wirkung zieht den Beschuss am Ziel ab; den Weg dorthin fuehrt die Wegfuehrung weiter um Gefahr herum.
# Daniel 16.11.2026 21:41 ("beritten sollte nach vorne und patroullieren/pfeilen ausweichen nicht immer nur so risikoarm laufen"), 21:42 "das
# auch fixen" - dazu "reiterjagd": der Reiter reitet auch, wenn sein Standplatz in Gefahr liegt (vorher Status "gefahr", Ziel abgegeben).
TROTZ_GEFAHR = ("nahkampfraid", "waechter", "reiterjagd")
# B-182 (Partie 11.11. 22:37, Daniel 22:41: "warum kam erst so spät ein sklave? ich hätte als effektive ki
# so schnell wie möglich raid sklaven rausgespuckt und schonmal nach vorne geschickt und dann geraided"): von Takt 2922 bis 3774 lagen 53 Gold da, alles zurueckgelegt fuer
# 4 offene B-Plantagen (4 x 15), der erste Sklave kam bei Takt 3902. Lebt kein Raid-Sklave, darf der erste die Ruecklage angreifen.
# Startwert, nicht gemessen: so viele Runden nach diesem Kauf nicht noch einmal (der Sklave braucht bis zum Erscheinen ~120 Takte)
ERSTER_PAUSE = 6
VORSTOSS_SCHUETZE = (
    70  # Arabischer Bogenschuetze: kaufbar nur fuer den Vorstoss (vorstoss.SCHUETZEN)
)
# B-182: Was das Modul einer Art angreift - g Gebaeude, e Einheiten. In Reihe 1 (10.11.) traute die Rechnung Sklaven Arbeiter zu, die der
# Brandtrupp nie jagt, und kaufte darum nur Sklaven. Nahkaempfer des Nahkampf-Raids und Assassinen greifen beides an.
ZIELARTEN = {RA.SKLAVE: "g", RA.PFERDEBOGEN: "e", RA.SCHLEUDER: "e", 70: "e", ASSASSINE: "ge"}
EINHEITEN = {
    "sklaven": (RA.SKLAVE, RA.SKLAVE_GOLD),
    "schleuderer": (RA.SCHLEUDER, RA.SCHLEUDER_GOLD),
    "reiter": (RA.PFERDEBOGEN, RA.PFERD_GOLD),
    "assassinen": (ASSASSINE, ASSASSINE_GOLD),
}


def reihenfolge_lesen(text):
    """Die Reihenfolge aus dem Schalter raid_reihenfolge. Jede Art genau einmal, sonst faellt es vor dem Start auf."""
    r = tuple(t.strip() for t in text.split(","))
    if sorted(r) != sorted(EINHEITEN):
        raise ValueError(
            f"raid_reihenfolge={text!r}: jede Art genau einmal aus {sorted(EINHEITEN)}"
        )
    return r


@dataclasses.dataclass(frozen=True)
class Lage:
    """Was die Bestellung einer Runde wissen muss. Die Bedingungen anderer Teile (Planer, Loewen am Posten, Ziele der Assassinen) rechnet der Lenker."""

    runde: int
    gold: int
    ruecklage: int
    ruecklage_soeldner: int
    feuer: int
    endspurt: bool
    soeldner_erlaubt: bool
    assassine_erlaubt: bool
    sklaven: int
    reiter: int
    schleuderer: int
    L: dict | None = None  # Lagebild und Gebaeude: nur die Bestellung nach Wirkung braucht sie
    G: dict | None = None
    sp: int = 1
    start: tuple | None = None  # Soeldnerposten, dort entstehen die Einheiten
    steuerbar: frozenset = frozenset()  # Arten, die ein Einsatz-Modul gerade fuehren kann
    belegt: frozenset = frozenset()  # Ziele, die schon eine eigene Einheit hat
    greift_an: object = None  # B-182: (Art, Ziel, L, G) -> bool vom Raid-Einsatz; ohne ihn entscheidet die Rechnung allein
    vorhanden: tuple = ()  # B-182: (Art, Ort) der eigenen Einheiten, die ein Raid-Modul schon fuehrt
    # B-182 (Daniel 11.11. 22:31 auf die Frage, ob der Kauf hoechstens so viele Sklaven bestellen soll, wie es freie Ziele gibt:
    # "erstmal ein ziel dann skalieren"): (L, G) -> freie Ziele fuer neue Sklaven
    sklaven_platz: object = None
    # Plan_Kornbrand.md (Daniel 17.11.2026 19:51 "frame 1 soeldnerposten sofort sklaven ausbilden"): True, solange ein Pennerhof-Ziel
    # da ist und ein Nahkaempfer lebt (RaidEinsatz.frueh) - dann kauft RaidBestellungAlles Sklaven zuerst, jede Runde, ohne Bau-Ruecklage
    frueh: bool = False


class RaidBestellung:
    """Kauft wie vor B-179: Assassine und Soeldner rechnen getrennt mit dem Gold vom Rundenanfang, die Soeldner nur in ungeraden Runden und nicht im Endspurt."""

    def __init__(self, reihenfolge=REIHENFOLGE):
        self.reihenfolge = tuple(reihenfolge)

    def schritt(self, b):
        """[(Typ, Anzahl)] dieser Runde, in der Reihenfolge des Kaufs."""
        kaeufe = []
        if b.assassine_erlaubt and b.gold >= ASSASSINE_GOLD + b.ruecklage and b.feuer >= 1:
            kaeufe.append((ASSASSINE, 1))
        if b.soeldner_erlaubt and not b.endspurt and b.runde % 2 == 1:
            kaeufe += RA.werbung(
                b.gold - b.ruecklage_soeldner, b.feuer, b.sklaven, b.reiter, b.schleuderer
            )
        return kaeufe


PREIS = {typ: preis for typ, preis in EINHEITEN.values()}


class RaidBestellungAlles(RaidBestellung):
    """Daniel 16.11.2026 23:49 ("du kannst so viel von was auch immer machen wie du willst") und 23:56 ("unter 500 gold ist der massstab"):
    Probe 24 kaufte mit RaidBestellung hoechstens eine Assassine je Runde - eine Runde dauerte bei Tempo 100 165-350 Takte, und ab Takt 16.000
    lagen in 30 von 38 Runden mindestens 140 Gold bei freien Leuten am Feuer. Hier kaufen erst die Soeldner wie bei RaidBestellung (ungerade
    Runden, nicht im Endspurt, eigene Ruecklage), dann so viele Assassinen, wie das Gold ueber der Ruecklage nach den Soeldnern und die Leute am
    Feuer hergeben. Die Soeldner zuerst: sie sind durch ihr Soll begrenzt und billig, Daniel 23:13 wollte Sklaven in der Mischung."""

    def schritt(self, b):
        kaeufe = []
        frueh_n = 0
        if b.frueh and b.soeldner_erlaubt and not b.endspurt:
            # Plan_Kornbrand.md: Sklaven vor allem anderen - in jeder Runde, mit dem ganzen Gold, bis SKLAVEN_SOLL, FEUER_MIN Bauern bleiben
            frueh_n = max(
                0,
                min(RA.SKLAVEN_SOLL - b.sklaven, b.gold // RA.SKLAVE_GOLD, b.feuer - RA.FEUER_MIN),
            )
            if frueh_n:
                kaeufe.append((RA.SKLAVE, frueh_n))
        if b.soeldner_erlaubt and not b.endspurt and b.runde % 2 == 1:
            kaeufe += RA.werbung(
                b.gold - b.ruecklage_soeldner - frueh_n * RA.SKLAVE_GOLD,
                b.feuer - frueh_n,
                b.sklaven + frueh_n,
                b.reiter,
                b.schleuderer,
            )
        if b.assassine_erlaubt:
            frei = b.gold - b.ruecklage - sum(PREIS[t] * n for t, n in kaeufe)
            leute = b.feuer - sum(n for _t, n in kaeufe)
            n = max(0, min(frei // ASSASSINE_GOLD, leute))
            if n:
                kaeufe.append((ASSASSINE, n))
        return kaeufe


class RaidBestellungMitKasse(RaidBestellung):
    """Eine Kasse fuer alle Raid-Einheiten: Was gekauft wird, fehlt dem naechsten. Fehlt eine Art weiter vorn, wartet alles dahinter, damit das Gold fuer sie zusammenkommt."""

    def _offen(self, art, b):
        """(wie viele fehlen, ob sie in dieser Runde gekauft werden duerfen). Soeldner, die gerade gar nicht geworben werden, halten niemanden auf."""
        if art == "assassinen":
            return (1, True) if b.assassine_erlaubt else (0, False)
        if not b.soeldner_erlaubt or b.endspurt:
            return 0, False
        soll, ist = {
            "sklaven": (RA.SKLAVEN_SOLL, b.sklaven),
            "schleuderer": (RA.DECKUNG_SOLL, b.schleuderer),
            "reiter": (RA.REITER_SOLL, b.reiter),
        }[art]
        return max(0, soll - ist), b.runde % 2 == 1

    def schritt(self, b):
        frei, feuer, kaeufe = b.gold - b.ruecklage, b.feuer, []
        for art in self.reihenfolge:
            fehlt, jetzt = self._offen(art, b)
            if not fehlt:
                continue
            if not jetzt:
                break
            typ, preis = EINHEITEN[art]
            bleibt_am_feuer = 0 if art == "assassinen" else RA.FEUER_MIN
            n = max(0, min(fehlt, frei // preis, feuer - bleibt_am_feuer))
            if n:
                kaeufe.append((typ, n))
                frei -= n * preis
                feuer -= n
            if n < fehlt:
                break
        return kaeufe


class RaidBestellungNachWirkung(RaidBestellung):
    """Kauf nach Wirkung (B-181, Daniel 10.11.: keine feste Reihenfolge). In jeder ungeraden Runde die Art mit dem meisten Wert je Gold gegen
    die sichtbaren Ziele (baukasten/wirkung.py), bis Kasse, Leute am Feuer oder offene Ziele ausgehen. In Frage kommen nur Arten, die ein Modul
    auch fuehren kann, die am Soeldnerposten nur Gold kosten und die raiden duerfen; der Lord nie. Ziele, die schon jemand hat, zaehlen nicht."""

    def __init__(self, reihenfolge=REIHENFOLGE):
        super().__init__(reihenfolge)
        self.begruendung = []
        self._wissen = None
        self._erster = -(10**6)  # Runde des letzten Kaufs "erster Raid-Sklave vor der Ruecklage"

    @property
    def wissen(self):
        if self._wissen is None:
            self._wissen = WK.Wissen()
        return self._wissen

    def schritt(self, b):
        self.begruendung = []
        if b.L is None or b.G is None or b.start is None or b.endspurt or b.runde % 2 == 0:
            return []
        self.wissen.lernen(b.L, b.sp)
        preise = {}
        for typ in sorted(b.steuerbar):
            if not (EH.kaufbar_am_posten(typ) and EH.darf(typ, "raid")):
                continue
            if (typ == ASSASSINE and b.assassine_erlaubt) or (
                typ != ASSASSINE and b.soeldner_erlaubt
            ):
                preise[typ] = EH.ARTEN[typ].gold
        ziele = [z for z in WK.ziele(b.L, b.G, b.sp) if z.schluessel not in b.belegt]
        bleibt = {t: 0 if t == ASSASSINE else RA.FEUER_MIN for t in preise}
        erlaubt = None if b.greift_an is None else (lambda t, z: b.greift_an(t, z, b.L, b.G))
        kaeufe, self.begruendung = WK.kaufen(
            self.wissen,
            b.gold - b.ruecklage,
            b.feuer,
            preise,
            b.start,
            ziele,
            bleibt,
            {ASSASSINE: 1},
            ZIELARTEN,
            erlaubt=erlaubt,
            vorhanden=b.vorhanden,
        )
        if (
            b.sklaven == 0
            and RA.SKLAVE in preise
            and not any(t == RA.SKLAVE for t, _n in kaeufe)
            and b.runde - self._erster >= ERSTER_PAUSE
        ):
            # dieselbe Rechnung (Wirkung, Ziele, Bauern am Feuer), nur ohne Ruecklage und hoechstens ein Sklave
            ausgegeben = sum(preise[t] * n for t, n in kaeufe)
            leute = sum(n for _t, n in kaeufe)
            erster, _grund = WK.kaufen(
                self.wissen,
                b.gold - ausgegeben,
                b.feuer - leute,
                {RA.SKLAVE: preise[RA.SKLAVE]},
                b.start,
                ziele,
                {RA.SKLAVE: RA.FEUER_MIN},
                {RA.SKLAVE: 1},
                ZIELARTEN,
                erlaubt=erlaubt,
                vorhanden=b.vorhanden,
            )
            if erster:
                kaeufe = kaeufe + erster
                self._erster = b.runde
                self.begruendung.append(
                    "erster Raid-Sklave vor der Ruecklage (Gold %d, Ruecklage %d)"
                    % (b.gold, b.ruecklage)
                )
        if b.sklaven_platz is not None:
            # B-182 (Partie 11.11. 22:14, Fehlerwache F3): drei Sklaven bestellt, der dritte bekam nie ein Gebaeude
            platz = b.sklaven_platz(b.L, b.G)
            neu = []
            for typ, n in kaeufe:
                if typ == RA.SKLAVE and n > platz:
                    self.begruendung.append(
                        "Sklaven %d statt %d: nur %d freie Ziele (erst ein Ziel, dann skalieren)"
                        % (platz, n, platz)
                    )
                    n = platz
                if n > 0:
                    neu.append((typ, n))
            kaeufe = neu
        return kaeufe


class RaidEinsatz:
    """Eine Runde Steuerung, Reihenfolge wie bisher: Vorstoss, Deckung, Brandtrupp, Reiterjagd, dazu der Nahkampf-Raid (B-181). Der Brandtrupp
    meidet, was Deckung und Vorstoss abdecken. Der Nahkampf-Raid fuehrt nur Einheiten, die fuer den Raid bestellt wurden."""

    def __init__(self, sp, bergfried, feuer, steck, vorstoss_bis=None, gelaende=None):
        self.brand = steck.klasse("brandtrupp")(sp, feuer)
        self.reiter = steck.klasse("reiterjagd")(sp)
        self.deckung = steck.klasse("deckung")(sp, bergfried)
        self.nahkampf = steck.klasse("nahkampfraid")(sp, gelaende)
        # B-182 (Daniel 11.11. 00:04): eine gemeinsame Wegfuehrung je Partie - jede Einheit hat genau einen Fuehrer
        from selfaware.micro.wegfuehrung import Wegfuehrung

        self.weg = Wegfuehrung(sp, gelaende, trotz_gefahr=TROTZ_GEFAHR)
        self.weg_selbst = True  # False: der Lenker rechnet die gemeinsame Wegfuehrung einmal je Runde (auch fuer den Waechter)
        self.brand.weg = self.weg
        # 17.11.2026 20:13 (Daniel "mehr von dem was funktioniert"): fuehrt der Nahkampf-Raid Sklaven, laesst der Brandtrupp sie los
        from selfaware.micro.tasks import nahkampf as _NK_kann

        self.brand.ohne_sklaven = RA.SKLAVE in _NK_kann.KANN
        self.reiter.weg = self.weg
        self.nahkampf.weg = self.weg
        self.vorstoss = (
            None
            if vorstoss_bis is None
            else steck.klasse("vorstoss")(sp, bergfried, bis=vorstoss_bis)
        )

    def begleitung(self, L, G):
        """Plan_Kornbrand.md (Daniel 17.11.2026 19:51): die Nahkaempfer, deren Ziel das Pennerhof-Ziel des Brandtrupps ist -
        {"ziel", "punkt" (ihre Mitte), "am_ziel" (einer bis AM_ZIEL + 2 Felder am Gebaeude), "leute"}; None ohne Ziel oder ohne sie."""
        from selfaware.micro.tasks import nahkampf as _NK

        brandziel = getattr(
            self.brand, "_lord_brandziel", None
        )  # Steckversionen ohne Pennerhof-Ziel: keine Begleitung
        korn = brandziel(G) if brandziel is not None else None
        if korn is None or korn not in G:
            return None
        ziel_nk = getattr(self.nahkampf, "ziel", {})
        leute = [
            n
            for n in sorted(getattr(self.nahkampf, "mitglieder", ()))
            if n in L and L[n].get("leben", 1) > 0 and ziel_nk.get(n) == ("g", korn)
        ]
        if not leute:
            return None
        ort = (G[korn]["x"], G[korn]["y"])
        punkt = (
            sum(L[n]["x"] for n in leute) // len(leute),
            sum(L[n]["y"] for n in leute) // len(leute),
        )
        am = any(RA.schach((L[n]["x"], L[n]["y"]), ort) <= _NK.AM_ZIEL + 2 for n in leute)
        return {"ziel": korn, "punkt": punkt, "am_ziel": am, "leute": len(leute)}

    def frueh(self, L, G):
        """Plan_Kornbrand.md: True, solange der Brandtrupp ein Pennerhof-Ziel hat und mindestens ein Nahkaempfer des Raids lebt."""
        brandziel = getattr(self.brand, "_lord_brandziel", None)
        return (
            brandziel is not None
            and brandziel(G) is not None
            and any(
                n in L and L[n].get("leben", 1) > 0
                for n in getattr(self.nahkampf, "mitglieder", ())
            )
        )

    def sklaven_platz(self, L, G):
        """B-182 (Daniel 11.11. 22:31 auf die Frage, ob der Kauf hoechstens so viele Sklaven bestellen soll, wie es freie Ziele gibt: "erstmal ein ziel dann skalieren"): Gebaeude, die der Brandtrupp jetzt
        angreifen wuerde und die noch kein Sklave hat, minus eigene Sklaven ohne Ziel."""
        belegt = set(self.brand.ziel.values())
        frei = sum(1 for n in G if n not in belegt and self.brand.moeglich(n, L, G))
        # 17.11.2026 20:13: Sklaven fuehrt ggf. der Nahkampf-Raid - "ohne Ziel" heisst dann: bei keinem der beiden Module ein Ziel
        nk_ziel = getattr(self.nahkampf, "ziel", {})
        eigene = {
            n
            for n, e in L.items()
            if e.get("besitzer") == self.brand.sp
            and e.get("typ") == RA.SKLAVE
            and e.get("leben", 1) > 0
        }
        ohne = sum(1 for s in eigene if s not in self.brand.ziel and s not in nk_ziel)
        return max(0, frei - ohne)

    def greift_an(self, typ, z, L, G):
        """B-182: Wuerde das Modul dieser Art das Ziel angreifen? Brandtrupp und Reiterjagd meiden, was raids.gefaehrlich meldet; der Kauf
        nach Wirkung fragt hier, statt es selbst zu raten. Der Nahkampf-Raid waehlt mit derselben Rechnung wie der Kauf, darum True."""
        art, nr = z.schluessel
        if typ == VORSTOSS_SCHUETZE and self.vorstoss is not None:
            # B-182 (Partie 11.11. 23:53): die Arabischen Bogenschuetzen fuehrt der Vorstoss ueber die Wegfuehrung - sie schiessen nur,
            # wo sie einen sicheren Standplatz in Reichweite findet
            e = L.get(nr)
            return (
                art == "e"
                and e is not None
                and self.weg.schuss_moeglich(
                    typ, self.vorstoss.heim, (e["x"], e["y"]), L, G, "vorstoss"
                )
            )
        modul = {RA.SKLAVE: (self.brand, "g", G), RA.PFERDEBOGEN: (self.reiter, "e", L)}.get(typ)
        if modul is None or not hasattr(modul[0], "moeglich"):
            return True
        return art == modul[1] and nr in modul[2] and modul[0].moeglich(nr, L, G)

    def vorhanden(self, L):
        """B-182: (Art, Ort) jeder lebenden eigenen Einheit, die ein Raid-Modul gerade fuehrt. Der Kauf rechnet erst ihre Arbeit, dann den Rest."""
        nummern = (
            set(self.brand.einheiten(L))
            | set(self.reiter.einheiten(L))
            | set(self.deckung.einheiten(L))
            | set(getattr(self.nahkampf, "mitglieder", ()))
            | (set(self.vorstoss.mitglieder) if self.vorstoss is not None else set())
        )
        return tuple(
            (L[n]["typ"], (L[n]["x"], L[n]["y"]))
            for n in sorted(nummern)
            if n in L and L[n].get("leben", 1) > 0
        )

    def absichten(self):
        """B-182 Logbuch je Einheit: {Modul: {Einheit: (Aktion, Ziel, Grund, Werte)}} der letzten Runde, in der Reihenfolge der Module.
        Ein Modul ohne Logbuch (alte Steckversion) fehlt - seine Einheiten zeigt das Logbuch dann ohne Meldung."""
        aus = {}
        for name, modul in (
            ("vorstoss", self.vorstoss),
            ("deckung", self.deckung),
            ("brandtrupp", self.brand),
            ("reiterjagd", self.reiter),
            ("nahkampfraid", self.nahkampf),
        ):
            ab = getattr(modul, "absicht", None) if modul is not None else None
            if ab is not None:
                aus[name] = ab
        return aus

    def schritt(self, t, L, G, befehl):
        aus = []
        if self.vorstoss is not None:
            self.vorstoss.weg = self.weg
            self.vorstoss.plaetze_setzen(self.brand.im_ausweichen)
            aus += self.vorstoss.schritt(t, L, G, befehl)
        self.brand.schutz = self.deckung.orte(L) + (
            self.vorstoss.orte(L) if self.vorstoss is not None else []
        )
        aus += self.deckung.schritt(L, G, befehl, self.brand)
        alt_b = getattr(self.brand, "begleit", None)
        self.brand.begleit = self.begleitung(L, G)
        neu_b = self.brand.begleit
        if (alt_b or {}).get("ziel") != (neu_b or {}).get("ziel") or bool(
            (alt_b or {}).get("am_ziel")
        ) != bool((neu_b or {}).get("am_ziel")):
            aus.append(
                "BRANDTRUPP: Begleitung %s"
                % (
                    "keine"
                    if neu_b is None
                    else "%d Nahkaempfer auf Gebaeude %d, Mitte %s, am Ziel %s"
                    % (
                        neu_b["leute"],
                        neu_b["ziel"],
                        neu_b["punkt"],
                        "ja" if neu_b["am_ziel"] else "nein",
                    )
                )
            )
        aus += self.brand.schritt(L, G, befehl)
        aus += self.reiter.schritt(L, G, befehl)
        aus += self.nahkampf.schritt(L, G, befehl)
        if self.weg_selbst:
            self.weg.schritt(
                L, G, befehl
            )  # einmal je Runde, nachdem die Module ihre Ziele gesetzt haben
        return aus


GRUPPE_RING = 28  # Kern 43 (crates/samurai-kern/src/gruppe.rs): nr = Hauptziel (Gebaeude), a = Einheitentyp, b = Spieler; 0 = aufloesen
GRUPPE_AB = 93  # Kern 93: Werte-Zeile halt (Halt im selben Takt bei Tod/unerwartetem Schaden); 83: Werte-Zeilen nahkampf, nah_reichweite, dichte, aufgeben_nach; 79: Werte-Zeile mit (Sklaven in der Welle der Speertraeger); 74: Werte-Zeile bewaffnet; 72: Werte-Zeilen kein_schuetzenziel, sammel_abstand, gefahr, wild; 68: Werte-Zeile folgt_auf (Sklaven nach den Speertraegern); 67: Sammeln ohne Frist, Welle; 65: Werte-Zeile brand (Brand als Feuer je Feld); 64: Sammeln und Rueckzug um das Feuer herum (laufkette, 52 Sklaven tot im Lauf Kriegsfuerst); 63: eine Gruppe je Einheitenart, Datei gruppe_werte_<art>.txt; 62: gegenwehr (Lauf Rotkaeppchen); 61: Lord als Ziel, Folge lohnt bei Beute > Verlust (Warten zaehlt nicht); 60: Folge nach dem Hauptziel mit Gebaeudewerten, Rueckzug statt Stehen im Feuer; 59: Tausch-Rechnung (gold, eigen); 58: Pennerhof/Ausbildungsplaetze flach, neue Eichung (Probe 57); 57: Angriffsseite frei waehlbar, letzter Wegpunkt auf ihr (Probe 56); 56: Eichung fuers Stehen (eichung_steht), Jagd auf Schuetzen nach dem Hauptziel; 55: Gruppe spammt durch, jeder Laufbefehl durchgesetzt (Probe 54); 54: Wegpunkte auf begehbaren Feldern, Ketten nur vom Besitzer (Probe 53: Einheit 212); 53: ein Befehl beim Losgehen
KORNSPEICHER = 19
SPEERTRAEGER = 24


def kornspeicher_ziel(G, sp, bergfried):
    """Der feindliche Kornspeicher, der dem eigenen Bergfried am naechsten liegt, oder None."""
    korn = [
        n for n, g in G.items() if g.get("typ") == KORNSPEICHER and g.get("besitzer") not in (0, sp)
    ]
    if not korn:
        return None
    return min(
        korn, key=lambda n: ((G[n]["x"] - bergfried[0]) ** 2 + (G[n]["y"] - bergfried[1]) ** 2, n)
    )


# Kern 63 (Daniel 18.11.2026 19:19 "es sollte niemals nur fuer eine einheit stimmen ... ausser spezielle regeln", 19:21 "Ja, so bauen"): die
# Arten, die der Kern-Planer als Gruppe fuehrt - Speertraeger und Sklaven (Takt-Spur 18.11.: 41/59 Sklaven tot im Pfeilfeuer, gefuehrt vom
# Nahkampf-Raid einzeln und trotz Gefahr). Weitere Arten folgen nach Toten: Assassinen (Sonderregel Unsichtbarkeit), Vorstoss, Feldzug
SKLAVE = 71
# Kern 65 (Daniel 18.11.2026 19:52 "yes" auf "die Assassinen kommen in den Kern-Planer, Unsichtbarkeit als einzige Sonderregel"):
# 48 Assassinen starben im Lauf Rotkaeppchen unter dem alten Modul (19 davon verbrannt)
ASSASSINE = 73
# Kern 79 (Daniel 21:43): die Sklaven laufen in der Welle der Speertraeger mit (gruppenplan.MIT) - keine eigene Gruppe mehr
# Kern 117 (Daniel 22.11.2026 16:18 "auch alle einheiten die noch nicht genutzt werden ... Wenn ich dann später sage wir nutzen auch mönche
# dann haben diese einheiten automatisch solche module"): jede Nah- und Fernkampfart aus ihrem Steckbrief (baukasten/arten.py), nicht mehr
# eine feste Liste - vorher (SPEERTRAEGER, ASSASSINE)
from selfaware.baukasten import arten as _arten  # noqa: E402

GRUPPE_ARTEN = _arten.gruppe_arten()
GRUPPE_MIT = {SPEERTRAEGER: (SKLAVE,)}


def gruppe_setzen(leitung, version, G, sp, bergfried, werte_pfad, auftraggeber, typ=None):
    """Plan_Gruppenangriff.md (Daniel 17.11.2026 20:45 "alle auf einen punkt und gebündelt vorgeschickt", 21:04 "je takt", 21:05 "Ja, in den
    Kern"): schreibt die Werte des Gruppenangriffs (gruppenplan.werte_text) und setzt im Kern die Gruppe der Speertraeger mit dem feindlichen
    Kornspeicher als Hauptziel - ab da plant und fuehrt der Kern sie jeden Takt. (Ziel, Ring-Nummer) - das Ergebnis des Rings prueft der
    Aufrufer (Probe 44: der Kern lehnte ab, der Lenker liess die Speertraeger trotzdem los); None, wenn der Kern zu alt ist oder kein
    Kornspeicher steht."""
    if (version or 0) < GRUPPE_AB:
        return None
    ziel = kornspeicher_ziel(G, sp, bergfried)
    if ziel is None:
        return None
    from selfaware.baukasten import gruppenplan as GP

    typ = (
        typ or SPEERTRAEGER
    )  # Kern 63: eine Gruppe je Art (GRUPPE_ARTEN), Werte je Art in eigener Datei
    with open(werte_pfad, "w", encoding="utf-8", newline="\n") as f:
        f.write(GP.werte_text(typ))
    ring = leitung.auftrag(GRUPPE_RING, ziel, typ, sp, 0, 0, auftraggeber)
    return ziel, ring
