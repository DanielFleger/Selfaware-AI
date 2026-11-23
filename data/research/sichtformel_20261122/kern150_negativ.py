# -*- coding: utf-8 -*-
"""Kern 150: Negativlaeufe. Je Fall eine Aenderung zuruecknehmen, den passenden Test laufen lassen, Datei wiederherstellen.

Aufruf (im Repo):  python data/research/sichtformel_20261122/kern150_negativ.py crates/samurai-kern <ergebnisdatei>
Ein Fall zaehlt nur, wenn die geaenderte Datei gebaut hat ("gebaut: ja") und der Test rot ist."""
import os
import re
import subprocess
import sys

crate, ziel = sys.argv[1], sys.argv[2]
GRUPPE = os.path.join(crate, "src", "gruppe.rs")
SPUR = os.path.join(crate, "src", "spur.rs")
T_FIGUR = "sammelpunkt_rueckt_von_stehender_figur_weg_messlauf140_kern150"
T_HALT = "halt_kein_fortschritt_nennt_den_kampfgegner_kern150"

FAELLE = [
    ("N1 Figur zaehlt nicht fuer den Sammelpunkt", GRUPPE, "self.brand_an(p) > 0.0 || arbeiter || figur", "self.brand_an(p) > 0.0 || arbeiter || (figur && false)", T_FIGUR),
    ("N2 jede Figur gilt sofort als stehend", GRUPPE, "o == ort && tick - t >= lang", "o == ort && tick - t >= lang * 0", T_FIGUR),
    ("N3 wandernde Figur zaehlt wie stehende", GRUPPE, "if self.figur_seit.get(nr).map(|v| v.0) != Some(*ort) {", "if !self.figur_seit.contains_key(nr) {", T_FIGUR),
    ("N4 Halt ohne Kampfgegner", GRUPPE, ".find(|e| e.nr == m.0 && e.nahziel > 0)", ".find(|e| e.nr == m.0 && e.nahziel > 0 && false)", T_HALT),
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
    d.write("\n=== Kern 150 (%s): Negativlaeufe, je eine Aenderung zurueckgenommen (kern150_negativ.py) ===\n" % zeit)
    d.write("\n".join(zeilen) + "\n")
