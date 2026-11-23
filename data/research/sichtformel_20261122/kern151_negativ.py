# -*- coding: utf-8 -*-
"""Kern 151: Negativlaeufe. Je Fall eine Aenderung zuruecknehmen, den passenden Test laufen lassen, Datei wiederherstellen.

Aufruf (im Repo):  python data/research/sichtformel_20261122/kern151_negativ.py crates/samurai-kern <ergebnisdatei>
Ein Fall zaehlt nur, wenn die geaenderte Datei gebaut hat ("gebaut: ja") und der Test rot ist."""
import os
import re
import subprocess
import sys

crate, ziel = sys.argv[1], sys.argv[2]
GRUPPE = os.path.join(crate, "src", "gruppe.rs")
SPUR = os.path.join(crate, "src", "spur.rs")
T_WEG = "arbeiter_auf_bekanntem_weg_loest_keinen_plan_aus_messlauf141_kern151"
T_FLATTERN = "plan_flattert_haelt_an_kern151"

FAELLE = [
    ("N1 Arbeiter mit Wegplan zaehlt wieder als Nahkaempfer in der Naehe", GRUPPE, ".filter(|e| !lage.wege.get(&e.nr).is_some_and(|f| !f.is_empty()))",
     ".filter(|e| !lage.wege.get(&e.nr).is_some_and(|f| f.is_empty()))", T_WEG),
    ("N6 Kern 152: errechnetes Wegende statt Laufziel", GRUPPE, "let weg_ende = |nr: i32| lage.wegziel.get(&nr).copied();",
     "let weg_ende = |nr: i32| lage.wege.get(&nr).and_then(|f| f.last().copied());", T_WEG),
    ("N2 anderes Ende des Wegs loest nicht aus", GRUPPE, "find(|nr| self.plan_wege.get(nr).copied() != weg_ende(*nr));",
     "find(|nr| !self.plan_wege.contains_key(nr));", T_WEG),
    ("N3 das Ende wird nicht gemerkt (jeder Takt loest aus)", GRUPPE, "self.plan_wege = lage.nah.iter().filter_map(|e| weg_ende(e.nr).map(|z| (e.nr, z))).collect();",
     "self.plan_wege = HashMap::new();", T_WEG),
    ("N4 PLAN FLATTERT haelt nicht an", GRUPPE, "if self.plan_zeiten.len() as i32 >= fl_n && self.werte.halt && self.halt_grund.is_none() {",
     "if self.plan_zeiten.len() as i32 >= fl_n && self.werte.halt && self.halt_grund.is_none() && false {", T_FLATTERN),
    ("N5 PLAN FLATTERT haelt schon beim ersten Plan an", GRUPPE, "if self.plan_zeiten.len() as i32 >= fl_n && self.werte.halt && self.halt_grund.is_none() {",
     "if self.plan_zeiten.len() as i32 >= 1 && self.werte.halt && self.halt_grund.is_none() {", T_FLATTERN),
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
    d.write("\n=== Kern 151/152 (%s): Negativlaeufe, je eine Aenderung zurueckgenommen (kern151_negativ.py) ===\n" % zeit)
    d.write("\n".join(zeilen) + "\n")
