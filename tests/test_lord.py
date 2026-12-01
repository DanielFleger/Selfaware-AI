# -*- coding: utf-8 -*-
"""Lord-Steuerung (micro/tasks/lord.py; Daniel 24.11.2026 20:02 "der lord sollte moeglichst schlau von einer gefahr weglaufen", 20:14
"Ja, so bauen"). Versuch 4: Lord 18.000 Takte beschossen am selben Platz, Fluchtbefehl kam nicht an, Lord tot bei Takt 38.051."""

from selfaware.micro.tasks import lord as LM

SP = 3


def einheit(besitzer, typ, x, y, leben=10000, **k):
    return {
        "besitzer": besitzer,
        "typ": typ,
        "x": x,
        "y": y,
        "leben": leben,
        "laufx": k.get("laufx", 0),
        "laufy": k.get("laufy", 0),
        "nahziel": k.get("nahziel"),
        "zieleinheit": k.get("zieleinheit"),
    }


def gebaeude(besitzer, x, y, feuer=0):
    return {"besitzer": besitzer, "typ": 1, "x": x, "y": y, "feuer": feuer}


def lage(lord_leben=150000, schuetze_zielt=False, brand=False):
    L = {140: einheit(SP, LM.LORD, 230, 276, lord_leben)}
    L[900] = einheit(
        1, 22, 230, 250, zieleinheit=140 if schuetze_zielt else None
    )  # Bogenschuetze 26 Felder noerdlich
    G = {
        1: gebaeude(SP, 228, 296),
        2: gebaeude(SP, 250, 276),
        3: gebaeude(SP, 231, 278, feuer=40 if brand else 0),
    }
    return L, G


def test_beschossener_lord_flieht_sofort_nicht_erst_bei_35_prozent():
    lm, gesendet = LM.Lord(SP), []
    L, G = lage(schuetze_zielt=True)
    aus = lm.schritt(L, G, 1000, gesendet.append)
    assert gesendet and "LORD FLIEHT" in aus[0] and "Schuetzen zielen" in aus[0]
    ziel = (gesendet[0]["halten"]["x"], gesendet[0]["halten"]["y"])
    # Sandkasten 24.11.: ein Ziel AUF einem Gebaeude lehnt das Spiel ab - freies Feld unter Gebaeude 1 (228,296, 3x3), am weitesten vom Schuetzen
    assert ziel == (229, 300)
    assert lm.frei is False, "der Waechter darf ihn dann nicht in den Kampf schicken"


def test_ohne_gefahr_kein_befehl_und_frei_fuer_die_verteidigung():
    lm, gesendet = LM.Lord(SP), []
    L, G = lage()
    assert lm.schritt(L, G, 1000, gesendet.append) == [] and gesendet == [] and lm.frei


def test_brand_neben_dem_lord_ist_gefahr():
    lm, gesendet = LM.Lord(SP), []
    L, G = lage(brand=True)
    aus = lm.schritt(L, G, 1000, gesendet.append)
    assert gesendet and "Brand" in aus[0]


def test_befehl_ohne_wirkung_meldet_alarm_und_wechselt_den_weg():
    lm, gesendet = LM.Lord(SP), []
    L, G = lage(schuetze_zielt=True)
    lm.schritt(L, G, 1000, gesendet.append)
    # der Lord steht nach PRUEF_TAKTEN noch da, das Spiel laeuft auf ein anderes Ziel (wie Versuch 4: Laufziel (232,276))
    L[140]["laufx"], L[140]["laufy"] = 232, 276
    aus = lm.schritt(L, G, 1000 + LM.PRUEF_TAKTE, gesendet.append)
    assert any("LORD-BEFEHL WIRKT NICHT" in z for z in aus)
    assert "angriff" in gesendet[-1] and gesendet[-1]["angriff"]["lauf"] == [229, 300], (
        "zweiter Weg: laufen mit Vorrang"
    )


def test_gegenprobe_laufender_lord_kein_alarm():
    lm, gesendet = LM.Lord(SP), []
    L, G = lage(schuetze_zielt=True)
    lm.schritt(L, G, 1000, gesendet.append)
    L[140]["y"] = 285  # 9 Felder naeher am Ziel
    aus = lm.schritt(L, G, 1000 + LM.PRUEF_TAKTE, gesendet.append)
    assert not any("WIRKT NICHT" in z for z in aus)


def test_nach_ruhe_zurueck_an_den_heimplatz():
    lm, gesendet = LM.Lord(SP), []
    L, G = lage(schuetze_zielt=True)
    lm.schritt(L, G, 1000, gesendet.append)
    L, G = lage()
    L[140]["x"], L[140]["y"] = 229, 300  # angekommen, keine Gefahr mehr
    aus = []
    for r in range(LM.RUHE_RUNDEN):
        aus += lm.schritt(L, G, 2000 + 10 * r, gesendet.append)
    assert any("LORD ZURUECK" in z for z in aus) and gesendet[-1]["halten"]["x"] == 230


def test_abgelehntes_ziel_wird_gesperrt_und_das_naechste_genommen():
    # Versuch 4: "HALTEN Tick 32957: ... Befehl angenommen 0" - danach geschah nichts mehr
    lm, gesendet = LM.Lord(SP), []

    def befehl(c):
        gesendet.append(c)
        return [
            "HALTEN Tick 1: 1 Einheiten festgehalten, Befehl angenommen %d."
            % (0 if len(gesendet) == 1 else 1)
        ]

    L, G = lage(schuetze_zielt=True)
    aus = lm.schritt(L, G, 1000, befehl)
    assert any("LORD-ZIEL ABGELEHNT" in z for z in aus) and any("LORD FLIEHT" in z for z in aus)
    assert len(gesendet) == 2 and gesendet[0] != gesendet[1] and (229, 300) in lm.gesperrt


def test_kein_ziel_auf_einer_grundflaeche():
    lm = LM.Lord(SP)
    _, G = lage()
    for p in lm.kandidaten(G):
        assert not any(
            g["x"] <= p[0] < g["x"] + 3 and g["y"] <= p[1] < g["y"] + 3 for g in G.values()
        ), p


def test_ohne_gefahr_auf_den_bergfried():
    # Sandkasten 24.11.: oben auf dem Bergfried 0 Verlust gegen 5 Speertraeger, am Boden 31.200; Daniel 20:02 "auf dem keep bleiben"
    lm, gesendet = LM.Lord(SP, groesse=lambda typ: 7 if typ == LM.BERGFRIED else 3), []
    L, G = lage()
    G[9] = {
        "besitzer": SP,
        "typ": LM.BERGFRIED,
        "x": 224,
        "y": 282,
        "feuer": 0,
    }  # wie Versuch 4: Bergfried (224,282)
    aus = lm.schritt(L, G, 1000, gesendet.append)
    assert (
        gesendet
        and gesendet[0]["halten"]["x"] == 227
        and gesendet[0]["halten"]["y"] == 285
        and "Bergfried" in aus[0]
    )
    assert all(
        not (224 <= p[0] < 231 and 282 <= p[1] < 289) or p == (227, 285) for p in lm.kandidaten(G)
    ), "nur die Mitte als Bergfried-Ziel"


# Flucht zur eigenen Armee (Daniel 24.11.2026 22:58 "so nah wie moeglich an unsere armee", 23:10 "unser lord war orthogonal zu unseren
# einheiten", 23:11 "ja so bauen"). Versuch 6 Takt 128785: Lord floh nach Osten, 126 Assassinen standen bei etwa (150,210).
def armee(L, n=10, x=150, y=210):
    for i in range(n):
        L[2000 + i] = einheit(SP, 73, x + i % 5, y + i // 5)
    return L


def test_bedrohter_lord_flieht_zur_eigenen_armee():
    lm, gesendet = LM.Lord(SP), []
    L, G = lage(schuetze_zielt=True)
    armee(L)
    aus = lm.schritt(L, G, 1000, gesendet.append)
    ziel = (gesendet[0]["halten"]["x"], gesendet[0]["halten"]["y"])
    assert LM.schach(ziel, (152, 210)) <= 4, "Ziel an der Armee, nicht weg von ihr: %s" % (ziel,)
    assert "zur Armee: 10 eigene" in aus[0], aus


def test_gegenprobe_feinde_auf_dem_weg_zur_armee():
    lm, gesendet = LM.Lord(SP), []
    L, G = lage(schuetze_zielt=True)
    armee(L)
    for i in range(5):
        L[3000 + i] = einheit(1, 24, 190 + i, 243)  # Speertraeger mitten auf dem Weg zur Armee
    aus = lm.schritt(L, G, 1000, gesendet.append)
    ziel = (gesendet[0]["halten"]["x"], gesendet[0]["halten"]["y"])
    assert "zur Armee" not in aus[0] and LM.schach(ziel, (230, 276)) <= LM.FLUCHT_WEITE, (
        "nicht durch die Feinde: %s %s" % (ziel, aus)
    )
    assert LM.schach(ziel, (152, 210)) <= LM.schach((230, 276), (152, 210)), (
        "aber nie weiter weg von der Armee als der Lord: %s" % (ziel,)
    )


def test_zu_wenige_eigene_sind_keine_armee():
    L, _G = lage()
    armee(L, n=LM.ARMEE_MIN - 1)
    assert LM.Lord(SP).armee(L) is None
