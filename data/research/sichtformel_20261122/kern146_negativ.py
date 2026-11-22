# -*- coding: utf-8 -*-
"""Kern 146: Negativlaeufe. Je Fall eine Aenderung zuruecknehmen, den passenden Test laufen lassen, Datei wiederherstellen.

Aufruf (im Repo):  python data/research/sichtformel_20261122/kern146_negativ.py crates/samurai-kern/src/gruppe.rs crates/samurai-kern
                   data/research/sichtformel_20261122/negativlauf_kern134.txt [N5]
Ein Fall zaehlt nur, wenn die geaenderte Datei gebaut hat ("gebaut: ja") und der Test rot ist. Bleibt er gruen, deckt der Test die
Aenderung nicht ab."""
import os
import re
import subprocess
import sys

pfad, crate, ziel = sys.argv[1], sys.argv[2], sys.argv[3]
original = open(pfad, encoding="utf-8", newline="").read()
NL = "\r\n"
T_GROSS = "sammelpunkt_in_gefahr_verlegt_ohne_neuen_plan_messlauf136_kern146"
T_KEIN = "sammelpunkt_in_gefahr_ohne_sicheren_punkt_meldet_einmal_kern146"
T_MAUER = "sicherer_punkt_nur_auf_erreichbaren_feldern_kern146"
T_RAND = "wer_am_sammelpunkt_in_gefahr_steht_laeuft_auf_den_punkt_kern146"
T_MENGE = "sammelpunkt_rand_waechst_mit_der_gruppe_kern146"
T_STREIFEN = "im_randstreifen_bleibt_die_gruppe_stehen_kern146"


def tausche(text, alt, neu):
    alt, neu = alt.replace("\n", NL), neu.replace("\n", NL)
    assert text.count(alt) == 1, (text.count(alt), alt[:80])
    return text.replace(alt, neu)


ALT_PRUEFUNG = """            if let Some(sf) = self.sammel_fest {
                if r.sammel_gefahr(&[], sf) {
                    if plan.sammel != sf && !r.sammel_gefahr(&[], plan.sammel) {
                        log.push(format!("gruppe tick {}: Sammelpunkt {:?} liegt jetzt in Gefahr - neu {:?}", tick, sf, plan.sammel));
                        self.sammel_fest = Some(plan.sammel);
                        self.gegeben.clear();
                    } else if plan.sammel == sf && !self.signatur.is_empty() {
                        log.push(format!("gruppe tick {}: Sammelpunkt {:?} liegt jetzt in Gefahr - plane neu", tick, sf));
                        self.signatur.clear();
                        self.erzwungen = "Sammelpunkt in Gefahr";
                    }
                }
            }
"""


def n1(t):
    a = t.index("            if let Some(sf) = self.sammel_fest {" + NL + "                if !r.sammel_gefahr(&[], sf) {")
    e = t.index("            let sammel = *self.sammel_fest.get_or_insert(plan.sammel);")
    return t[:a] + ALT_PRUEFUNG.replace("\n", NL) + t[e:]


PLAN_RAND = "let rand = self.w.sammel_r.max(Self::dicht_r(self.w, self.koepfe as usize)) as f64;"
VERLEGEN_RAND = "let rand = self.werte.sammel_r.max(Rechner::<K>::dicht_r(&self.werte, self.kandidaten.len().max(1))) as f64;"

FAELLE = [
    ("N1 Pruefung im Sammeln wie bis Kern 145 (Plan erzwingen)", n1, T_GROSS),
    ("N2 Verlegen ohne Rand (rand 0)", lambda t: tausche(t, VERLEGEN_RAND, "let rand = 0.0;"), T_GROSS),
    ("N3 Plan-Sammelpunkt ohne Rand (letzte sichere Zelle)", lambda t: tausche(t, PLAN_RAND, "let rand = 0.0;"), T_GROSS),
    ("N4 'kein sicherer Punkt' nicht merken",
     lambda t: tausche(t, "                            }\n                            self.gefahr_gemeldet = Some(sf);\n", "                            }\n"), T_KEIN),
    ("N5 wer am Punkt in Gefahr steht, bekommt keinen Lauf",
     lambda t: tausche(t, "if !ist_da(m) || in_gefahr.contains(&m.0) {", "if !ist_da(m) {"), T_RAND),
    ("N6 Erreichbarkeit nicht pruefen",
     lambda t: tausche(t, "if von.is_some_and(|v| !self.karte.erreichbar(self.spieler, v, q)) {", "if von.is_some_and(|_v| false) {"), T_MAUER),
    ("N7 neu in Gefahr: alter Befehl bleibt stehen (kein sofortiger Lauf)",
     lambda t: tausche(t, "                    self.gegeben.remove(nr);\n", "                    let _ = nr;\n"), T_RAND),
    ("N8a Plan: Rand nur sammel_r, nicht nach Gruppengroesse", lambda t: tausche(t, PLAN_RAND, "let rand = self.w.sammel_r as f64;"), T_MENGE),
    ("N8b Verlegen: Rand nur sammel_r, nicht nach Gruppengroesse",
     lambda t: tausche(t, VERLEGEN_RAND, "let rand = self.werte.sammel_r as f64;"), T_MENGE),
    ("N10 im Randstreifen: Plan legt den Punkt nach vorn auf die letzte sichere Zelle",
     lambda t: tausche(t, "rand)).unwrap_or(0);", "rand)).unwrap_or(sicher_bis);"), T_STREIFEN),
    ("N9 wer am Punkt in Gefahr steht, gilt nicht als angekommen (erste Fassung)",
     lambda t: tausche(t, "!im_brand.contains(&m.0) && am_punkt(m);", "!im_brand.contains(&m.0) && am_punkt(m) && !in_gefahr.contains(&m.0);"), T_RAND),
]
if len(sys.argv) > 4:
    FAELLE = [f for f in FAELLE if f[0].split()[0] in sys.argv[4:]]

env = dict(os.environ)
CARGO = os.path.join(os.path.expanduser("~"), ".cargo", "bin", "cargo.exe")
env["PATH"] = os.path.dirname(CARGO) + os.pathsep + env["PATH"]
zeilen = []
try:
    for name, f, test in FAELLE:
        open(pfad, "w", encoding="utf-8", newline="").write(f(original))
        aus = subprocess.run([CARGO, "test", "--release", test], cwd=crate, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        text = aus.stdout + aus.stderr
        gebaut = "error[" not in text and "could not compile" not in text
        erg = re.search(r"test result: (\w+)\. (\d+) passed; (\d+) failed", text)
        grund = re.search(r"panicked at [^\n]*\n([^\n]*)", text)
        zeilen.append("%s | Test %s | gebaut: %s | %s | %s" % (
            name, test, "ja" if gebaut else "NEIN", erg.group(0) if erg else "kein Ergebnis", (grund.group(1)[:230] if grund else "-")))
        print(zeilen[-1])
finally:
    open(pfad, "w", encoding="utf-8", newline="").write(original)
aus = subprocess.run([CARGO, "test", "--release"], cwd=crate, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
erg = re.search(r"test result: [^\n]*", aus.stdout + aus.stderr)
zeilen.append("wiederhergestellt, alle Tests: %s" % (erg.group(0) if erg else "kein Ergebnis"))
print(zeilen[-1])
zeit = subprocess.check_output(["date", "+%d.%m.%Y %H:%M"]).decode().strip()
with open(ziel, "a", encoding="utf-8", newline="\n") as d:
    d.write("\n=== Kern 146 (%s): Negativlaeufe am endgueltigen Stand, je eine Aenderung zurueckgenommen (kern146_negativ.py) ===\n" % zeit)
    d.write("\n".join(zeilen) + "\n")
