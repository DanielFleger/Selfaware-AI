# -*- coding: utf-8 -*-
"""Wodurch lag ein Sammelpunkt "jetzt in Gefahr"? Je Beginn einer Meldung die Quelle aus der Spur der Einheiten bestimmen.

Aufruf:  python gefahr_ursache.py <kernlog-Ausschnitt.txt> <spur-Ausschnitt.txt> <gruppe_werte_<art>.txt> [spieler=2]

Gemessen wird nur der ABSTAND (Spur: Ort jeder Einheit je Takt, Werte: gefahr je Schuetzenart, sammel_abstand fuer bewaffnete Feinde und
Wild, Reichweite zurueckschlagender Arbeiter). Die Sichtlinie braucht die Karte und wird hier NICHT gerechnet - "Schuetze in der Weite,
ohne sie zu kreuzen" heisst nur: der Abstand hat sich nicht ueber die Grenze bewegt; die Gefahr kam dann durch etwas anderes (freie Sicht
nach einem Schritt des Schuetzen, ein neu gesetzter Punkt).

Klassen (die erste zutreffende zaehlt):
  A  ein Schuetze kam in den letzten 2 Takten in seine Gefahrenweite (Abstand kreuzt die Grenze)
  D  ein bewaffneter Feind oder Wild kam in den letzten 2 Takten in sammel_abstand
  F  ein zurueckschlagender Arbeiter kam in den letzten 2 Takten in seine Reichweite
  B  ein Schuetze steht in der Weite und hat sich in den letzten 2 Takten bewegt (Abstand kreuzt nicht)
  C  ein Schuetze steht in der Weite und hat sich nicht bewegt
  E  ein bewaffneter Feind, Wild oder Arbeiter ist in Reichweite und war es schon vorher
  G  keine Quelle im Abstand gefunden
"""
import bisect
import collections
import re
import sys


def abstand_fein(a, b):
    dx, dy = abs(a[0] - b[0]) * 8, abs(a[1] - b[1]) * 8
    if dx < dy:
        return ((dx * 2) // 5) * dx // dy + dy
    if dx == 0:
        return 0
    return ((dy * 2) // 5) * dy // dx + dx


def werte_lesen(pfad):
    gefahr, bewaffnet, nah_r, abstand, wild = {}, set(), {}, 0.0, {45, 47}
    for z in open(pfad, encoding="utf-8", errors="replace"):
        t = z.split()
        if not t:
            continue
        if t[0] == "gefahr":
            gefahr[int(t[1])] = float(t[2])
        elif t[0] == "bewaffnet":
            bewaffnet.add(int(t[1]))
        elif t[0] == "sammel_abstand":
            abstand = float(t[1])
        elif t[0] == "nahkampf" and len(t) >= 4:
            nah_r[int(t[1])] = float(t[3])
        elif t[0] == "wild":
            wild = {int(x) for x in t[1:]}
    return gefahr, bewaffnet, nah_r, abstand, wild


def spur_lesen(pfad):
    """nr -> ([takte], [(x, y, besitzer, typ, zustand, leben)])"""
    je = collections.defaultdict(lambda: ([], []))
    for z in open(pfad, encoding="utf-8", errors="replace"):
        t = z.split()
        if len(t) < 15 or not t[0].isdigit():
            continue
        try:
            takt, nr, bes, typ, x, y, zustand, leben = int(t[0]), int(t[1]), int(t[2]), int(t[3]), int(t[4]), int(t[5]), int(t[6]), int(t[14])
        except ValueError:
            continue
        je[nr][0].append(takt)
        je[nr][1].append((x, y, bes, typ, zustand, leben))
    return je


def stand(je, nr, takt):
    takte, werte = je[nr]
    i = bisect.bisect_right(takte, takt) - 1
    return werte[i] if i >= 0 else None


def auswerten(kernlog, spur, werte, spieler=2):
    gefahr, bewaffnet, nah_r, abstand, wild = werte_lesen(werte)
    je = spur_lesen(spur)
    muster = re.compile(r"gruppe tick (\d+): Sammelpunkt \((\d+), (\d+)\) liegt jetzt in Gefahr - (.*?)(?: (\[Art.*\]))?$")
    zeilen = []
    for z in open(kernlog, encoding="utf-8", errors="replace"):
        m = muster.match(z.rstrip("\r\n"))
        if m and int(m[1]) < 5_000_000:
            zeilen.append((int(m[1]), (int(m[2]), int(m[3])), m[5] or ""))
    gesehen = set(zeilen)
    beginn = [e for e in sorted(zeilen) if (e[0] - 1, e[1], e[2]) not in gesehen]

    def quellen(takt, p):
        s_in, f_in, a_in = {}, set(), set()
        for nr in je:
            st = stand(je, nr, takt)
            if st is None:
                continue
            x, y, bes, typ, zustand, leben = st
            if leben <= 0 or zustand == 0:
                continue
            feind = bes > 0 and bes != spieler
            if feind and typ in gefahr and (x - p[0]) ** 2 + (y - p[1]) ** 2 <= gefahr[typ] ** 2:
                s_in[nr] = (x, y)
            if abstand > 0 and ((feind and (not bewaffnet or typ in bewaffnet)) or typ in wild) and abstand_fein((x, y), p) <= abstand * 8:
                f_in.add(nr)
            if feind and typ in nah_r and abstand_fein((x, y), p) <= nah_r[typ] * 8:
                a_in.add(nr)
        return s_in, f_in, a_in

    klassen = collections.Counter()
    beispiele = collections.defaultdict(list)
    for takt, p, gruppe in beginn:
        s1, f1, a1 = quellen(takt, p)
        s0, f0, a0 = quellen(takt - 2, p)
        if any(nr not in s0 for nr in s1):
            k = "A Schuetze kommt in seine Gefahrenweite"
        elif any(nr not in f0 for nr in f1):
            k = "D bewaffneter Feind oder Wild kommt in sammel_abstand"
        elif any(nr not in a0 for nr in a1):
            k = "F Arbeiter kommt in Reichweite"
        elif any(s0[nr] != s1[nr] for nr in s1):
            k = "B Schuetze in der Weite hat sich bewegt (Abstand kreuzt nicht)"
        elif s1:
            k = "C Schuetze in der Weite, steht"
        elif f1 or a1:
            k = "E Feind, Wild oder Arbeiter schon vorher in Reichweite"
        else:
            k = "G keine Quelle im Abstand gefunden"
        klassen[k] += 1
        if len(beispiele[k]) < 3:
            beispiele[k].append("Takt %d %s %s" % (takt, p, gruppe))
    aus = ["Meldungen 'liegt jetzt in Gefahr': %d Zeilen, davon %d Beginne (dieselbe Gruppe und derselbe Punkt nicht schon im Takt davor)" % (
        len(zeilen), len(beginn))]
    for k, n in sorted(klassen.items()):
        aus.append("  %3d  %s   z. B. %s" % (n, k, "; ".join(beispiele[k])))
    return "\n".join(aus)


if __name__ == "__main__":
    print(auswerten(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 2))
