# -*- coding: utf-8 -*-
"""Kern 149: Negativlaeufe - je eine Aenderung zurueck, Test muss rot werden. Aufruf im Repo: python <diese Datei> <ergebnisdatei>"""
import os, re, subprocess, sys
P = "crates/samurai-kern/src/gruppe.rs"
T = "arbeiter_auf_dem_weg_zaehlt_im_plan_messlauf138_kern149"
FAELLE = [
    ("N1 Plan ohne Wegplan des Arbeiters", "let plan_e = self.lage.wege.get(&e.nr).filter(|f| !f.is_empty());", "let plan_e = self.lage.wege.get(&e.nr).filter(|f| f.len() > 100000);"),
    ("N2 Ausloeser 'Arbeiter auf dem Weg' aus", "kommt.is_some() || weg_neu.is_some() {", "kommt.is_some() || (weg_neu.is_some() && false) {"),
]
env = dict(os.environ); CARGO = os.path.join(os.path.expanduser("~"), ".cargo", "bin", "cargo.exe")
orig = open(P, encoding="utf-8", newline="").read(); z = []
for name, alt, neu in FAELLE:
    assert orig.count(alt) == 1, name
    try:
        open(P, "w", encoding="utf-8", newline="").write(orig.replace(alt, neu))
        t = subprocess.run([CARGO, "test", "--release", T], cwd="crates/samurai-kern", env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        t = t.stdout + t.stderr
        e = re.search(r"test result: (\w+)\. \d+ passed; \d+ failed", t)
        z.append("%s | gebaut: %s | %s" % (name, "ja" if "could not compile" not in t else "NEIN", e.group(0) if e else "kein Ergebnis")); print(z[-1])
    finally:
        open(P, "w", encoding="utf-8", newline="").write(orig)
with open(sys.argv[1], "a", encoding="utf-8", newline="\n") as d:
    d.write("\n=== Kern 149 (%s): Negativlaeufe (kern149_negativ.py), Test %s ===\n%s\n" % (subprocess.check_output(["date", "+%d.%m.%Y %H:%M"]).decode().strip(), T, "\n".join(z)))
