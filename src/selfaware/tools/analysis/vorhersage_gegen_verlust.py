"""Vorhersage des Kern-Planers gegen den echten Verlust je Angriff (Kern 66, Daniel 18.11.2026 20:08 "Ja, erst messen", 20:12 "Ja, Kern 66":
nach jedem Lauf rechnen, damit eine falsche Eichung sofort auffaellt).

Je Angriffsstart im Kern-Protokoll ("gruppe tick T: a von b am Sammelpunkt ... - Angriff [...]"):
  - Plan = die erste Zeile "Plan neu (n Mitglieder ...) ... faellt nach F Takten, Rest-Leben R" bis Takt T+2 (derselben Art, wenn die Zeilen
    "[Art n]" tragen - seit Kern 65)
  - Mitglieder = die Einheiten aus "Einheit N -> Auftrag" in den Takten T..T+2
  - vorhergesagt: Verlust L0 - R bis T+F (L0 = Leben der Mitglieder bei T laut Takt-Spur); "faellt NIE": bis zum letzten Eintrag
  - gemessen: Verlust derselben Einheiten bis T+F; wer bis dahin "weg" ist, zaehlt mit 0 Leben (Untergrenze, wenn alle tot sind)
Nur die Mitglieder vom Start - wer spaeter dazukommt, zaehlt nicht. Die Art einer Einheit ist die beim Start (Nummern vergibt das Spiel neu).

Aufruf: python -m selfaware.tools.analysis.vorhersage_gegen_verlust <kern.log> <spur.log> [<kern_ab_byte> <spur_ab_byte>]"""

import collections
import re
import sys

RX_ANG = re.compile(r"^gruppe tick (\d+): (\d+) von (\d+) am Sammelpunkt .* - Angriff (\[[^\]]*\])")
RX_PLAN = re.compile(
    r"^gruppe tick (\d+): Plan neu \((\d+) Mitglieder.*?\): (\[[^\]]*\]) -> faellt (?:nach (\d+) Takten|NIE \(Gruppe tot\)), "
    r"Rest-Leben (-?\d+)"
)
RX_AUF = re.compile(r"^gruppe tick (\d+): Einheit (\d+) -> Auftrag")
RX_TICK = re.compile(r"^\w+ tick (\d+)")


def angriffe_lesen(zeilen):
    """Angriffsstarts mit Plan und Mitgliedern aus den Zeilen des Kern-Protokolls."""
    aus = []
    for i, z in enumerate(zeilen):
        m = RX_ANG.match(z)
        if not m:
            continue
        t = int(m.group(1))
        art = re.search(r"\[Art (\d+)\]\s*$", z)
        plan, mitglieder = None, set()
        for z2 in zeilen[i + 1 : i + 2000]:
            tk = RX_TICK.match(z2)
            if tk and int(tk.group(1)) > t + 2:
                break
            p = RX_PLAN.match(z2)
            if p and plan is None and (not art or z2.rstrip().endswith("[Art %s]" % art.group(1))):
                plan = (
                    int(p.group(2)),
                    p.group(3),
                    int(p.group(4)) if p.group(4) else None,
                    int(p.group(5)),
                )
            a = RX_AUF.match(z2)
            if a and t <= int(a.group(1)) <= t + 2:
                mitglieder.add(a.group(2))
        aus.append(
            {
                "t": t,
                "da": (int(m.group(2)), int(m.group(3))),
                "folge": m.group(4),
                "art": art.group(1) if art else None,
                "plan": plan,
                "mitglieder": mitglieder,
            }
        )
    return aus


def spur_lesen(spur_zeilen, nummern, spieler="2"):
    """{nr: [(takt, art, leben)]} und {nr: [weg_ab_takt]} fuer die genannten Nummern aus der Takt-Spur."""
    verlauf, weg = collections.defaultdict(list), collections.defaultdict(list)
    for z in spur_zeilen:
        t = z.split()
        if len(t) < 3 or t[1] not in nummern or not t[0].isdigit():
            continue
        if t[2] == "weg":
            weg[t[1]].append(
                int(t[0])
            )  # Takt der Meldung "weg" - "seit X" ist der letzte Takt, in dem sie noch da war (gleich ihrer letzten Zeile)
        elif len(t) >= 15 and t[2] == spieler:
            try:
                verlauf[t[1]].append((int(t[0]), t[3], int(t[14])))
            except ValueError:
                continue
    return verlauf, weg


def auswerten(kern_zeilen, spur_zeilen, spieler="2"):
    """Je Angriff ein dict (takt, art, mitglieder, verlust_vorhergesagt, verlust_gemessen, verhaeltnis, tot) und je Art die Summe."""
    angriffe = angriffe_lesen(kern_zeilen)
    alle = set().union(*(a["mitglieder"] for a in angriffe)) if angriffe else set()
    verlauf, weg = spur_lesen(spur_zeilen, alle, spieler)

    def leben_bei(nr, takt, art):
        v = [x for x in verlauf[nr] if x[0] <= takt and (art is None or x[1] == art)]
        if not v:
            return None
        if any(v[-1][0] < w <= takt for w in weg[nr]):
            return 0
        return v[-1][2]

    zeilen, summe = [], collections.defaultdict(lambda: [0, 0])
    for a in angriffe:
        if not a["plan"] or not a["mitglieder"]:
            zeilen.append({"takt": a["t"], "art": a["art"], "fehlt": "Plan oder Mitglieder"})
            continue
        _n, folge, F, R = a["plan"]
        typen = collections.Counter(
            x[1] for nr in a["mitglieder"] for x in [y for y in verlauf[nr] if y[0] <= a["t"]][-1:]
        )
        art = a["art"] or (typen.most_common(1)[0][0] if typen else None)
        ende = (
            a["t"] + F
            if F is not None
            else max([x[0] for nr in a["mitglieder"] for x in verlauf[nr]] + [a["t"]])
        )
        l0 = sum(leben_bei(nr, a["t"], art) or 0 for nr in a["mitglieder"])
        l1 = sum(leben_bei(nr, ende, art) or 0 for nr in a["mitglieder"])
        v_vor, v_mess = l0 - R, l0 - l1
        summe[art][0] += v_vor
        summe[art][1] += v_mess
        zeilen.append(
            {
                "takt": a["t"],
                "art": art,
                "da": "%d von %d" % a["da"],
                "mitglieder": len(a["mitglieder"]),
                "folge": folge,
                "faellt_nach": F,
                "leben_start": l0,
                "verlust_vorhergesagt": v_vor,
                "verlust_gemessen": v_mess,
                "verhaeltnis": round(v_mess / v_vor, 2) if v_vor > 0 else None,
                "tot": sum(1 for nr in a["mitglieder"] if leben_bei(nr, ende, art) == 0),
            }
        )
    je_art = {
        art: {"vorhergesagt": v, "gemessen": m, "verhaeltnis": round(m / v, 2) if v > 0 else None}
        for art, (v, m) in summe.items()
    }
    return zeilen, je_art


def _ab(pfad, byte):
    with open(pfad, "rb") as f:
        f.seek(byte)
        return f.read().decode("utf-8", errors="replace").splitlines()


def main(argv):
    kern, spur = argv[0], argv[1]
    k_ab, s_ab = (int(argv[2]), int(argv[3])) if len(argv) > 3 else (0, 0)
    zeilen, je_art = auswerten(_ab(kern, k_ab), _ab(spur, s_ab))
    for z in zeilen:
        print(z)
    for art, s in sorted(je_art.items(), key=lambda kv: str(kv[0])):
        print(
            "ZUSAMMEN Art %s: vorhergesagt %d, gemessen %d, Verhaeltnis %s"
            % (art, s["vorhergesagt"], s["gemessen"], s["verhaeltnis"])
        )


if __name__ == "__main__":
    main(sys.argv[1:])
