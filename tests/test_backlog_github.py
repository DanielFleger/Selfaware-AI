"""Backlog = GitHub-Issues (Daniel 15.11.2026 19:49/19:53). Kein Test spricht mit GitHub: GH wird durch eine Attrappe ersetzt."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from selfaware import workspace
from selfaware.tools.planning import backlog as BL


class Attrappe:
    def __init__(self, issues=None, suche=None):
        self.aufrufe, self.issues, self.suche = [], issues or {}, suche or []

    def __call__(self, methode, pfad, daten=None):
        self.aufrufe.append((methode, pfad, daten))
        if methode == "GET" and pfad.startswith("search/issues"):
            return {"items": self.suche}
        if methode == "GET" and "/issues/" in pfad:
            return self.issues[int(pfad.rsplit("/", 1)[1])]
        if methode == "POST" and pfad.endswith("/issues"):
            return {"number": 500, "title": daten["title"]}
        if methode == "PATCH":
            return {
                "number": int(pfad.rsplit("/", 1)[1]),
                "state": daten["state"],
                "labels": daten["labels"],
            }
        return {}


@pytest.fixture
def gh(monkeypatch):
    a = Attrappe(
        issues={
            7: {
                "number": 7,
                "title": "B-184 Assassinen",
                "labels": [{"name": "Kampf"}, {"name": "zurückgestellt"}],
            }
        },
        suche=[
            {"number": 7, "title": "B-184 Assassinen"},
            {"number": 8, "title": "B-1840 anderes"},
        ],
    )
    monkeypatch.setattr(BL, "GH", a)
    monkeypatch.setattr(BL, "repo", lambda: "eigner/repo")
    return a


def test_neu_verlangt_eine_bekannte_kategorie_und_setzt_beide_etiketten(gh):
    with pytest.raises(SystemExit, match="ategorie"):
        BL.neu("Probe", "Kampf", "Gibt es nicht", "Test")
    with pytest.raises(SystemExit, match="ategorie"):
        BL.neu("Probe", "Allgemein", "Ordnung", "Test")
    assert gh.aufrufe == [], "bei unbekannter Kategorie geht nichts an GitHub"
    BL.neu("Probe", "Kampf", "Lord", "Daniel 15.11.", wo=["src/x.py"])
    methode, pfad, daten = gh.aufrufe[-1]
    assert (methode, pfad) == ("POST", "repos/eigner/repo/issues")
    assert daten["labels"] == ["Kampf", "Kampf: Lord"] and "`src/x.py`" in daten["body"]


@pytest.fixture
def abnahme(monkeypatch, tmp_path):
    soll = Path(workspace.ROOT, "docs/backlog/abnahme/420.json").read_text(encoding="utf-8")
    blob = "a" * 40  # source: künstlicher Git-Blob für diese Tests
    commit = "b" * 40  # source: künstlicher Commit für diese Tests

    def git(*args):
        if args == ("rev-parse", "--verify", "refs/heads/main:docs/backlog/abnahme/7.json"):
            return blob
        if args == ("cat-file", "blob", blob):
            return soll
        if args == ("rev-parse", "--verify", "--end-of-options", commit[:7] + "^{commit}"):
            return commit
        raise subprocess.CalledProcessError(1, ["git", *args])

    monkeypatch.setattr(BL, "git", git)
    ergebnis = {
        etappe: {
            punkt: {
                "status": "bestanden",
                "befund": "Soll wurde beobachtet.",
                "beleg": f"Probe/{etappe}/{punkt}",
                **({"messwert": regel["minimum"]} if "minimum" in regel else {}),
            }
            for punkt, regel in punkte.items()
        }
        for etappe, punkte in json.loads(soll)["etappen"].items()
    }
    datei = tmp_path / "nachweise.json"
    daten = {"issue": 7, "soll_blob": blob, "commit": commit, "etappen": ergebnis}
    datei.write_text(json.dumps(daten), encoding="utf-8")
    return commit[:7], datei, daten


def test_gebaut_schliesst_als_erledigt_und_nimmt_den_arbeitsstand_weg(gh, abnahme):
    commit, datei, _ = abnahme
    i = BL.stand("B-184", "gebaut", notiz="fertig", commit=commit, acceptance_path=datei)
    kommentar = [d for m, p, d in gh.aufrufe if p.endswith("/comments")][0]["body"]
    assert commit in kommentar and "Abnahme zum Soll" in kommentar and "gebaut" in kommentar
    assert i["state"] == "closed" and gh.aufrufe[-1][2]["state_reason"] == "completed"
    assert i["labels"] == ["Kampf"], "in Arbeit / zurückgestellt fallen beim Schliessen weg"


@pytest.mark.parametrize(
    ("fall", "grund"),
    [
        ("sieg", "verteidigung_und_ausmarsch: verfehlt"),
        ("schenke", "bier_beliebtheit: Messwert muss mindestens 8 sein"),
        ("verluste", "vermiedene_verluste: Messwert muss mindestens 90 sein"),
        ("keine_etappe", "grundlage/einheitenstatus: Urteil fehlt"),
        ("kein_beleg", "vollstaendige_ketten: Befund oder Beleg fehlt"),
        ("anderes_soll", "Soll-Blob"),
        ("anderer_commit", "geprüfter Commit"),
        ("keine_datei", "--abnahme"),
    ],
)
def test_gebaut_blockiert_vor_jeder_github_schreiboperation(gh, abnahme, fall, grund):
    commit, datei, daten = abnahme
    etappen = daten["etappen"]
    if fall == "sieg":
        etappen["dynamischer_einsatz"]["verteidigung_und_ausmarsch"]["status"] = "verfehlt"
    elif fall == "schenke":
        etappen["wirtschaft"]["bier_beliebtheit"]["messwert"] = 1
    elif fall == "verluste":
        etappen["dynamischer_einsatz"]["vermiedene_verluste"]["messwert"] = 89
    elif fall == "keine_etappe":
        etappen.pop("grundlage")
    elif fall == "kein_beleg":
        etappen["wirtschaft"]["vollstaendige_ketten"].pop("beleg")
    elif fall == "anderes_soll":
        daten["soll_blob"] = "veraltete Fassung"
    elif fall == "anderer_commit":
        daten["commit"] = "anderer Commit"
    datei.write_text(json.dumps(daten), encoding="utf-8")
    with pytest.raises(SystemExit, match=grund):
        BL.stand(
            "#7",
            "gebaut",
            notiz="Die Partie wurde gewonnen.",
            commit=commit,
            acceptance_path=None if fall == "keine_datei" else datei,
        )
    assert [methode for methode, _, _ in gh.aufrufe] == ["GET"]


def test_gebaut_ohne_registriertes_soll_bleibt_offen(gh, monkeypatch):
    def fehlt(*args):
        raise subprocess.CalledProcessError(1, ["git", *args])

    monkeypatch.setattr(BL, "git", fehlt)
    with pytest.raises(SystemExit, match="kein Soll in main"):
        BL.stand("#7", "gebaut")
    assert [methode for methode, _, _ in gh.aufrufe] == ["GET"]


def test_in_arbeit_oeffnet_und_tauscht_das_etikett(gh):
    i = BL.stand("#7", "in_arbeit")
    assert i["state"] == "open" and i["labels"] == ["Kampf", "in Arbeit"]
    assert (
        BL.stand("7", "verworfen")["state"] == "closed"
        and gh.aufrufe[-1][2]["state_reason"] == "not_planned"
    )
    with pytest.raises(SystemExit, match="unbekannt"):
        BL.stand("#7", "fertig")


def test_b_nummer_findet_nur_den_exakten_titel(gh):
    assert BL.finde("B-184")["number"] == 7, "B-1840 darf nicht passen"
    gh.suche = []
    with pytest.raises(SystemExit, match="0 passende"):
        BL.finde("B-184")
    with pytest.raises(SystemExit, match="erwartet"):
        BL.finde("184a")


def test_pruefen_meldet_commits_ohne_punkt(monkeypatch):
    monkeypatch.setattr(
        BL,
        "git",
        lambda *a: "aaa1111 #12 Lord laeuft\nbbb2222 B-184 Assassinen\nccc3333 nur so geaendert\n",
    )
    assert BL.pruefen() == ["ccc3333 nur so geaendert"]


def test_repo_kommt_aus_dem_remote(monkeypatch):
    for url in (
        "https://github.com/eigner/repo.git",
        "git@github.com:eigner/repo.git",
        "https://github.com/eigner/repo",
    ):
        monkeypatch.setattr(BL, "git", lambda *a, u=url: u)
        assert BL.repo() == "eigner/repo"
    monkeypatch.setattr(BL, "git", lambda *a: "https://gitlab.com/eigner/repo.git")
    with pytest.raises(SystemExit, match="GitHub"):
        BL.repo()


def test_keine_zweite_liste_im_repo():
    """Daniel 19:49 'nicht doppelt': die Liste lebt nur auf GitHub."""
    backlog_ordner = os.path.join(workspace.ROOT, "docs", "backlog")
    assert not os.path.exists(os.path.join(backlog_ordner, "backlog.json"))
    assert not os.path.exists(os.path.join(backlog_ordner, "Backlog.html"))
    assert os.path.isfile(BL.KATEGORIEN)
