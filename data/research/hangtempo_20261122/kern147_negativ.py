# -*- coding: utf-8 -*-
"""Kern 147: Negativlaeufe. Je Fall eine Aenderung zuruecknehmen, den passenden Test laufen lassen, Datei wiederherstellen.

Aufruf (im Repo):  python data/research/hangtempo_20261122/kern147_negativ.py crates/samurai-kern <ergebnisdatei>
Ein Fall zaehlt nur, wenn die geaenderte Datei gebaut hat ("gebaut: ja") und der Test rot ist."""
import os
import re
import subprocess
import sys

crate, ziel = sys.argv[1], sys.argv[2]
GRUPPE = os.path.join(crate, "src", "gruppe.rs")
SPUR = os.path.join(crate, "src", "spur.rs")
T_SAMMELN = "hang_ist_kein_stillstand_feinort_zaehlt_messlauf137_kern147"
T_ZEIT = "laufzeit_am_hang_nach_der_spielregel_messlauf137_kern147"
T_SUCHE = "wegsuche_nimmt_den_ebenen_umweg_statt_des_hangs_kern147"
T_WELLE = "welle_am_hang_haengt_nicht_fest_feinort_zaehlt_kern147"
T_SPUR = "kennung_in_zeile_angreifer_und_neu_vergebene_nummer_kern71"

FAELLE = [
    ("N1 Sammeln: Feinort zaehlt nicht", GRUPPE, "let fein = feinorte.get(&m.0).copied().unwrap_or((0, 0));",
     "let fein = (feinorte.len() as i16 * 0, 0i16);", T_SAMMELN),
    ("N8 Zittern um ein Achtelfeld zaehlt als Fortschritt", GRUPPE, "pub const FEIN_FORTSCHRITT: i32 = 2;", "pub const FEIN_FORTSCHRITT: i32 = 1;",
     "zittern_auf_der_stelle_haelt_an_kern147"),
    ("N2 Folge: Zusatztakte 0", GRUPPE, "aus[k] = SCHRITTE_JE_FELD * z as f64;", "aus[k] = 0.0 * z as f64;", T_ZEIT),
    ("N3 Wegsuche: Hang-Schritt 0", GRUPPE, "(tz + self.hang_schritt(c, nc))", "(tz + 0.0 * self.hang_schritt(c, nc))", T_SUCHE),
    ("N4 Welle: Feinort zaehlt nicht", GRUPPE, "} else if d_fein < self.naeher_fein {", "} else if false && d_fein < self.naeher_fein {", T_WELLE),
    ("N5 Stufe falsch (8-11: Zuschlag 3 statt 4)", GRUPPE, "8..=11 => (4, 4),", "8..=11 => (3, 4),", T_ZEIT),
    ("N6 ohne Werte-Zeile hang trotzdem an", GRUPPE, "self.w.hang && self.w.zelle == 1", "self.w.zelle == 1", T_ZEIT),
    ("N9 leichtes Bergab setzt den Zuschlag auf 0", GRUPPE, "let z = if (-3..=-1).contains(&r) { z_alt } else { z };", "let z = if (-3..=-1).contains(&r) { z_alt * 0 } else { z };", T_ZEIT),
    ("N10 Merker HANG_AUS wird uebergangen", GRUPPE, "if self.karte.logik(c.0, c.1) & HANG_AUS != 0 {",
     "if self.karte.logik(c.0, c.1) & HANG_AUS != 0 && false {", T_ZEIT),
    ("N7 Spur: Spalten ohne Werte", SPUR, "s.uid, hang[&nr].0, hang[&nr].1", "s.uid, hang[&nr].0 * 0, hang[&nr].1 * 0", T_SPUR),
]
if len(sys.argv) > 3:
    FAELLE = [f for f in FAELLE if f[0].split()[0] in sys.argv[3:]]

env = dict(os.environ)
CARGO = os.path.join(os.path.expanduser("~"), ".cargo", "bin", "cargo.exe")
env["PATH"] = os.path.dirname(CARGO) + os.pathsep + env["PATH"]
zeilen = []
for name, pfad, alt, neu, test in FAELLE:
    original = open(pfad, encoding="utf-8", newline="").read()
    assert original.count(alt) == 1, (name, original.count(alt))
    try:
        open(pfad, "w", encoding="utf-8", newline="").write(original.replace(alt, neu))
        aus = subprocess.run([CARGO, "test", "--release", test], cwd=crate, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        text = aus.stdout + aus.stderr
        gebaut = "error[" not in text and "could not compile" not in text
        erg = re.search(r"test result: (\w+)\. (\d+) passed; (\d+) failed", text)
        grund = re.search(r"panicked at [^\n]*\n([^\n]*)", text)
        zeilen.append("%s | Test %s | gebaut: %s | %s | %s" % (
            name, test, "ja" if gebaut else "NEIN", erg.group(0) if erg else "kein Ergebnis", (grund.group(1)[:200] if grund else "-")))
        print(zeilen[-1])
    finally:
        open(pfad, "w", encoding="utf-8", newline="").write(original)
aus = subprocess.run([CARGO, "test", "--release"], cwd=crate, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
erg = re.search(r"test result: [^\n]*", aus.stdout + aus.stderr)
zeilen.append("wiederhergestellt, alle Tests: %s" % (erg.group(0) if erg else "kein Ergebnis"))
print(zeilen[-1])
zeit = subprocess.check_output(["date", "+%d.%m.%Y %H:%M"]).decode().strip()
with open(ziel, "a", encoding="utf-8", newline="\n") as d:
    d.write("\n=== Kern 147 (%s): Negativlaeufe, je eine Aenderung zurueckgenommen (kern147_negativ.py) ===\n" % zeit)
    d.write("\n".join(zeilen) + "\n")
