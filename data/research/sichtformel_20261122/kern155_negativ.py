# -*- coding: utf-8 -*-
"""Kern 155: Negativlaeufe. Je Fall eine Aenderung zuruecknehmen, den passenden Test laufen lassen, Datei wiederherstellen.

Aufruf (im Repo):  python data/research/sichtformel_20261122/kern155_negativ.py crates/samurai-kern <ergebnisdatei>
Ein Fall zaehlt nur, wenn die geaenderte Datei gebaut hat ("gebaut: ja") und der Test rot ist."""
import os
import re
import subprocess
import sys

crate, ziel = sys.argv[1], sys.argv[2]
GRUPPE = os.path.join(crate, "src", "gruppe.rs")
SPUR = os.path.join(crate, "src", "spur.rs")
WELT = os.path.join(crate, "src", "welt.rs")
T_AUGE = "zustand_null_fuer_einen_takt_traegt_den_zustand_davor_kern155"

FAELLE = [
    ("N1 Zustand 0 wird nicht ueberbrueckt", WELT, "Some(v) if roh == 0 && v != 0 => v,", "Some(v) if roh == 0 && v != 0 && false => v,", T_AUGE),
    ("N2 die 0 wird beliebig lange ueberbrueckt", WELT, "Some(v) if roh == 0 && v != 0 => v,", "Some(v) if roh == 0 => v.max(1),", T_AUGE),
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
    d.write("\n=== Kern 155 (%s): Negativlaeufe, je eine Aenderung zurueckgenommen (kern155_negativ.py) ===\n" % zeit)
    d.write("\n".join(zeilen) + "\n")
