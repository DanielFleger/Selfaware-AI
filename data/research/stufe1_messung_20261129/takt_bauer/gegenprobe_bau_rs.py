"""Negative runs for bau.rs (#368): break one rule at a time, expect the named test red, restore. Run in crates/samurai-kern."""
import io
import subprocess

P = "src/bau.rs"
orig = io.open(P, encoding="utf-8").read()
CASES = [
    ("huhn-ausnahme aus", "f.einheit_typ != UT_CHICKEN", "true", "jede_einheit_sperrt_den_menschen_ausser_huhn"),
    ("ki-regel aus", "f.einheit_typ == UT_LORD || (f.einheit_waehlbar && f.einheit_besitzer as i32 != sp)", "true",
     "ki_sperren_nur_lord_und_fremde_waehlbare"),
    ("fels-eigenschaft aus", "if l & L_ROCK != 0 && r.prop4 == 0 {", "if l & L_ROCK != 0 {", "eigenschaften_erlauben_fels_graben_sumpf"),
    ("baum ohne organismus", "if l & L_TREE != 0 && f.organismus != 0 && f.organismus < 2000 {", "if l & L_TREE != 0 {", "gelaende_zweige"),
    ("ki-erkennung aus", "voll_id == -1 && ki_feld != 0", "voll_id == 0", "ki_erkennung_wie_isaiplayer"),
    ("tor-ausnahme aus", "if !TOR_TURM.contains(&bau) {", "if true {", "tor_und_turm_auf_eigener_mauer"),
    ("pechgraben aus", "if f.logik & L_PITCH != 0 && bau == M_PITCH_DITCH {", "if false {", "pechgraben_nur_fuer_den_graben"),
    ("vorschau-filter aus", "if m.art == 1 && m.zusammenhang != 1 {", "if false {", "zeile_nur_fuer_echte_bauversuche"),
]
try:
    for name, a, b, test in CASES:
        assert orig.count(a) == 1, name
        io.open(P, "w", encoding="utf-8", newline="").write(orig.replace(a, b))
        r = subprocess.run(["cargo", "test", "--lib", "bau::"], capture_output=True, text=True)
        red = [ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("test ") and ln.endswith("FAILED")]
        print("%-24s expected red: %-46s red: %s -> %s" % (name, test, red, "OK" if any(test in x for x in red) else "FEHLT"))
finally:
    io.open(P, "w", encoding="utf-8", newline="").write(orig)
r = subprocess.run(["cargo", "test", "--lib", "bau::"], capture_output=True, text=True)
print("restored:", [ln for ln in r.stdout.splitlines() if ln.startswith("test result")])
