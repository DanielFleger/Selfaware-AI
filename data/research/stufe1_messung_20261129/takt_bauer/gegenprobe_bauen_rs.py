"""Negative runs for bauen.rs: break one rule at a time, run the tests, expect the named test red, restore."""
import io
import subprocess

P = "src/bauen.rs"
orig = io.open(P, encoding="utf-8").read()
CASES = [
    ("nachklicken aus", "self.stand[i] = Stand::Offen;\n                        log.push(format!(\"abgelehnt",
     "self.stand[i] = Stand::Steht;\n                        log.push(format!(\"abgelehnt", "klickt_abgelehnten_bau_nach"),
    ("reserve aus", "if m > 0 && l.aepfel - m >= r {", "if m > 0 {", "gegenprobe_kein_verkauf_unter_reserve"),
    ("waechter aus", "if !ERLAUBT.contains(&(e.mapper, e.typ)) {", "if false {", "plan_datei_lesen_und_waechter"),
    ("markt-pruefung aus", "if !l.markt {\n                    warte", "if false {\n                    warte", "gegenprobe_kein_kauf_ohne_gold_oder_markt"),
    ("takt ab aus", "if l.tick < e.ab {", "if false {", "wartet_bis_takt_ab"),
]
try:
    for name, a, b, test in CASES:
        assert orig.count(a) == 1, name
        io.open(P, "w", encoding="utf-8", newline="").write(orig.replace(a, b))
        r = subprocess.run(["cargo", "test", "--lib", "bauen"], capture_output=True, text=True)
        red = [ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("test ") and ln.endswith("FAILED")]
        print("%-20s expected red: %-45s red: %s -> %s" % (name, test, red, "OK" if any(test in x for x in red) else "FEHLT"))
finally:
    io.open(P, "w", encoding="utf-8", newline="").write(orig)
r = subprocess.run(["cargo", "test", "--lib", "bauen"], capture_output=True, text=True)
print("restored:", [ln for ln in r.stdout.splitlines() if ln.startswith("test result")])
