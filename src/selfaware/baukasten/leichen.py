# -*- coding: utf-8 -*-
"""Leichen-Pruefung: welches Modul der Karte laeuft in einer Aufstellung nicht, und warum (Daniel 24.11.2026 20:11 "wichtig ist das
solche leichen nicht mehr unerkannt im code bleiben"; 20:14 "Ja, so bauen").

Anlass: Die Lord-Wache (micro/tasks/lordwache.py) stand seit dem 19.10. im Lenker unter `if streitkolben:` - dem Kaufziel fuer
Streitkolbenkaempfer aus dem Oktober. Seit wir ohne Streitkolben spielen (streitkolben=0), rechnete sie nie; die Modulkarte nannte nur den
Schalter lord_feuer. Versuch 4 am 24.11. verlor den Lord.

Vorgehen, ohne Spiel:
1. Stellen: wo im Lenker (runtime/live/erstes_spiel.py) ein Modul benutzt wird - sein Dateiname, seine Klasse oder seine Funktion als
   Name, Attribut oder Import innerhalb einer Funktion. Steht die Stelle in einer Hilfsfunktion des Lenkers, gelten auch die Bedingungen
   an deren Aufrufen (bis TIEFE Stufen).
2. Bedingungen: jedes umschliessende `if` (im else-Teil verneint).
3. Werte: die Schalter der Aufstellung, durch dieselben Ausdruecke gerechnet wie in main() und im Aufruf von phase2(); was erst im Spiel
   entsteht (feldzug, runde ...), bleibt offen.
Ein Modul ist "aus", wenn an JEDER Stelle mindestens eine Bedingung mit diesen Werten falsch ist; "an", wenn eine Stelle ganz wahr ist;
sonst "im Spiel". "nicht im Lenker": der Lenker ruft es nicht selbst auf (ein anderes Modul kann es rufen - das prueft diese Stufe nicht).
Module des Rust-Kerns laufen im Kern und stehen hier als "Kern".
Aufruf: python -m selfaware.baukasten.leichen [aufstellung=lobby_wie_partie34]
"""

import ast
import functools
import sys

from selfaware.baukasten import karte as K

TIEFE = 3
EINGEBAUT = {
    "int": int,
    "float": float,
    "str": str,
    "bool": bool,
    "len": len,
    "sorted": sorted,
    "set": set,
    "list": list,
    "dict": dict,
    "max": max,
    "min": min,
    "tuple": tuple,
    "abs": abs,
    "any": any,
    "all": all,
    "None": None,
    "True": True,
    "False": False,
}


@functools.lru_cache(maxsize=None)
def _baum():
    baum = ast.parse(K._text(K.LENKER))
    for knoten in ast.walk(baum):
        for kind in ast.iter_child_nodes(knoten):
            kind._eltern = knoten
    return baum


def _quelle(knoten):
    return ast.unparse(knoten)


def _namen(modul):
    """Woran man ein Modul im Lenker erkennt: Dateiname (ohne .py) und Klasse/Funktion jeder Stelle ausserhalb des Kerns."""
    namen = set()
    for stelle in modul.stellen:
        datei, name = K._teile(stelle)
        if datei.startswith("kern/"):
            continue
        if datei != K.LENKER:
            namen.add(datei.rsplit("/", 1)[-1][:-3])
        if name:
            namen |= {
                name,
                name.lower(),
            }  # steckbare Klassen holt der Lenker mit STECK.klasse("name")
    return namen


def _funktion(knoten):
    while knoten is not None and not isinstance(knoten, ast.FunctionDef | ast.AsyncFunctionDef):
        knoten = getattr(knoten, "_eltern", None)
    return knoten


def _bedingungen(knoten):
    """Die umschliessenden if-Bedingungen bis zur eigenen Funktion, aussen zuerst; im else-Teil als not (...)."""
    aus = []
    kind, eltern = knoten, getattr(knoten, "_eltern", None)
    while eltern is not None and not isinstance(eltern, ast.FunctionDef | ast.AsyncFunctionDef):
        if isinstance(eltern, ast.If):
            if any(kind is k for k in eltern.body):
                aus.append(eltern.test)
            elif any(kind is k for k in eltern.orelse):
                aus.append(ast.UnaryOp(op=ast.Not(), operand=eltern.test))
        kind, eltern = eltern, getattr(eltern, "_eltern", None)
    return list(reversed(aus))


@functools.lru_cache(maxsize=None)
def _verzeichnis():
    """{Name: [Knoten]} aller Namen, Attribute und Importe im Lenker - einmal gebaut statt je Modul durch den ganzen Baum."""
    aus = {}
    for knoten in ast.walk(_baum()):
        if isinstance(knoten, ast.Name):
            schluessel = [knoten.id]
        elif isinstance(knoten, ast.Attribute):
            schluessel = [knoten.attr]
        elif (
            isinstance(knoten, ast.Constant)
            and isinstance(knoten.value, str)
            and knoten.value.isidentifier()
        ):
            schluessel = [knoten.value]
        elif isinstance(knoten, ast.Import | ast.ImportFrom):
            schluessel = [a.name.rsplit(".", 1)[-1] for a in knoten.names] + (
                [knoten.module.rsplit(".", 1)[-1]] if getattr(knoten, "module", None) else []
            )
        else:
            continue
        for s in set(schluessel):
            aus.setdefault(s, []).append(knoten)
    return aus


def _treffer(knoten, namen):
    if isinstance(knoten, ast.Name):
        return knoten.id in namen
    if isinstance(knoten, ast.Attribute):
        return knoten.attr in namen
    if isinstance(knoten, ast.Constant):
        p = getattr(knoten, "_eltern", None)
        return (
            knoten.value in namen
            and isinstance(p, ast.Call)
            and getattr(p.func, "attr", "") == "klasse"
        )
    if isinstance(knoten, ast.Import | ast.ImportFrom):
        teile = [a.name.rsplit(".", 1)[-1] for a in knoten.names] + (
            [knoten.module.rsplit(".", 1)[-1]] if getattr(knoten, "module", None) else []
        )
        return any(t in namen for t in teile)
    return False


@functools.lru_cache(maxsize=None)
def _stellen_von(namen, tiefe=TIEFE):
    """[Liste von Bedingungen] je Benutzung, durch Hilfsfunktionen hindurch. Benutzungen in der eigenen Definition zaehlen nicht."""
    pfade = []
    gesehen = set()
    for knoten in (k for n in sorted(namen) for k in _verzeichnis().get(n, ())):
        if id(knoten) in gesehen or not _treffer(knoten, namen):
            continue
        gesehen.add(id(knoten))
        f = _funktion(knoten)
        if f is None or f.name in namen:
            continue  # Kopf-Import oder die eigene Definition
        bed = _bedingungen(knoten)
        if f.name in ("main", "phase2") or tiefe <= 0:
            pfade.append(bed)
            continue
        oben = _stellen_von(frozenset({f.name}), tiefe - 1)
        pfade += (
            [o + bed for o in oben] if oben else [bed + [ast.Name(id="NIE_AUFGERUFEN_" + f.name)]]
        )
    return pfade


def _werte_in_main(arg):
    """Globale Werte, die main() aus den Schaltern rechnet, und die Parameter von phase2 - mit denselben Ausdruecken wie im Lenker."""
    ns = dict(EINGEBAUT)
    for k in _baum().body:  # Kopf: feste Werte (LORD_FEUER = False ...)
        if isinstance(k, ast.Assign) and len(k.targets) == 1 and isinstance(k.targets[0], ast.Name):
            try:
                ns[k.targets[0].id] = ast.literal_eval(k.value)
            except (ValueError, SyntaxError, TypeError):
                pass
    ns["arg"] = dict(arg)
    main = next(k for k in _baum().body if isinstance(k, ast.FunctionDef) and k.name == "main")
    for k in ast.walk(main):
        if (
            isinstance(k, ast.Assign)
            and len(k.targets) == 1
            and isinstance(k.targets[0], ast.Name)
            and "arg" in _quelle(k.value)
        ):
            try:
                ns[k.targets[0].id] = eval(
                    compile(ast.Expression(k.value), "<lenker>", "eval"), {"__builtins__": {}, **ns}
                )  # noqa: S307
            except Exception:  # Ausdruck braucht, was erst im Spiel entsteht - bleibt offen
                pass
    p2 = next(k for k in _baum().body if isinstance(k, ast.FunctionDef) and k.name == "phase2")
    aufruf = next(
        k
        for k in ast.walk(main)
        if isinstance(k, ast.Call) and getattr(k.func, "id", "") == "phase2"
    )
    params = [a.arg for a in p2.args.args]
    for name, ausdruck in [
        *zip(params, aufruf.args, strict=False),
        *((kw.arg, kw.value) for kw in aufruf.keywords),
    ]:
        try:
            ns[name] = eval(
                compile(ast.Expression(ausdruck), "<lenker>", "eval"), {"__builtins__": {}, **ns}
            )  # noqa: S307
        except Exception:
            pass
    return ns


def _wahr(bedingung, ns):
    """True, False oder None (haengt an Werten, die erst im Spiel entstehen)."""
    try:
        return bool(
            eval(compile(ast.Expression(bedingung), "<lenker>", "eval"), {"__builtins__": {}, **ns})
        )  # noqa: S307
    except Exception:
        return None


def pruefen(modul, arg, ns=None):
    """{"stand": an | aus | im Spiel | Kern | nicht im Lenker, "gruende": [Bedingung, die falsch ist], "haengt_an": [Bedingungen je Stelle]}."""
    if all(K._teile(s)[0].startswith("kern/") for s in modul.stellen):
        return {"stand": "Kern", "gruende": [], "haengt_an": []}
    pfade = _stellen_von(frozenset(_namen(modul)))
    if not pfade:
        return {"stand": "nicht im Lenker", "gruende": [], "haengt_an": []}
    ns = ns if ns is not None else _werte_in_main(arg)
    ergebnisse, gruende = [], []
    for bed in pfade:
        w = [(_wahr(b, ns), _quelle(b)) for b in bed]
        falsch = [q for v, q in w if v is False]
        ergebnisse.append("aus" if falsch else ("an" if all(v for v, _ in w) else "im Spiel"))
        gruende += [q for q in falsch if q not in gruende]
    stand = "an" if "an" in ergebnisse else ("im Spiel" if "im Spiel" in ergebnisse else "aus")
    haengt = sorted({" und ".join(_quelle(b) for b in bed) or "immer" for bed in pfade})
    return {"stand": stand, "gruende": gruende if stand == "aus" else [], "haengt_an": haengt}


def leichen(arg):
    """[(Modul, Ergebnis)] aller Module der Karte, die mit diesen Schaltern nicht laufen."""
    ns = _werte_in_main(arg)
    return [(m, e) for m in K.alle_module() if (e := pruefen(m, arg, ns))["stand"] == "aus"]


def dauerziele_aus(arg):
    """Fang (Daniel 20:11): Module mit Ziel dauerziel, die mit diesen Schaltern nicht laufen - das darf es nicht geben."""
    return [(m, e) for m, e in leichen(arg) if K.ziel(m).get("ziel") == "dauerziel"]


def text(arg, name=""):
    aus = leichen(arg)
    zeilen = [
        "LEICHEN-PRUEFUNG %s: %d Module laufen in dieser Aufstellung nicht" % (name, len(aus))
    ]
    for m, e in aus:
        zeilen.append(
            "  AUS %s (%s): %s"
            % (m.name, K.ziel(m).get("ziel", "Ziel fehlt"), "; ".join(e["gruende"])[:240])
        )
    return "\n".join(zeilen)


def main():
    from selfaware.baukasten import aufstellung

    roh = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
    roh.setdefault("aufstellung", "lobby_wie_partie34")
    arg, _ = aufstellung.anwenden(roh)
    print(text(arg, roh["aufstellung"]))


if __name__ == "__main__":
    main()
