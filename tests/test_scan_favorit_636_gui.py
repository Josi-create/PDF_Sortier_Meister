"""Issue #636: der festgelegte Scan-Ordner erscheint von selbst als Favorit."""
from pathlib import Path

import pytest

from src.core import pfad_umzug
from src.gui import favoriten_leiste as fl
from src.gui.favoriten_leiste import FavoritenLeiste
from src.utils.config import Config
from tests.test_main_window_gui import fresh_singletons  # noqa: F401 - Fixture


@pytest.fixture
def cfg(tmp_path):
    return Config(config_path=tmp_path / "config.json")


@pytest.fixture
def ordner(tmp_path):
    pfade = {}
    for n in ("Scan Eingang", "Scans neu", "Steuer", "Müller Bäume"):
        p = tmp_path / "ord" / n
        p.mkdir(parents=True)
        pfade[n] = p
    return pfade


@pytest.fixture
def leiste(qtbot, cfg):
    w = FavoritenLeiste(cfg)
    qtbot.addWidget(w)
    return w


def _pfade(leiste):
    return [Path(e["pfad"]) for e in leiste.favoriten()]


def test_neu_gesetzt_kommt_nach_vorne(leiste, ordner):
    leiste.hinzufuegen(ordner["Steuer"])
    assert leiste.scan_ordner_abgleichen(ordner["Scan Eingang"])
    assert _pfade(leiste) == [ordner["Scan Eingang"], ordner["Steuer"]]
    assert leiste.favoriten()[0]["auto"] == fl.AUTO_SCAN
    assert [k.text() for k in leiste.knoepfe] == ["Scan Eingang", "Steuer"]
    # Gleicher Ordner noch einmal: nichts passiert
    assert not leiste.scan_ordner_abgleichen(ordner["Scan Eingang"])
    assert len(leiste.favoriten()) == 2


def test_aendern_ersetzt_nur_den_automatischen(leiste, ordner):
    leiste.hinzufuegen(ordner["Steuer"])
    leiste.scan_ordner_abgleichen(ordner["Scan Eingang"])
    leiste.scan_ordner_abgleichen(ordner["Scans neu"])
    assert _pfade(leiste) == [ordner["Scans neu"], ordner["Steuer"]]
    # Scan-Ordner geleert: der automatische Eintrag verschwindet, der eigene bleibt
    leiste.scan_ordner_abgleichen("")
    assert _pfade(leiste) == [ordner["Steuer"]]


def test_umbenannter_auto_favorit_bleibt(leiste, ordner):
    leiste.scan_ordner_abgleichen(ordner["Scan Eingang"])
    leiste.umbenennen(ordner["Scan Eingang"], "Eingang")
    assert "auto" not in leiste.favoriten()[0]
    leiste.scan_ordner_abgleichen(ordner["Scans neu"])
    assert _pfade(leiste) == [ordner["Scans neu"], ordner["Scan Eingang"]]


def test_schon_favorit_kein_duplikat(leiste, ordner):
    leiste.hinzufuegen(ordner["Steuer"])
    leiste.hinzufuegen(ordner["Scan Eingang"], "Mein Eingang")
    andere_schreibweise = str(ordner["Scan Eingang"]).replace("\\", "/") + "/"
    assert not leiste.scan_ordner_abgleichen(andere_schreibweise)
    assert leiste.favoriten() == [
        {"pfad": str(ordner["Steuer"]), "name": ""},
        {"pfad": str(ordner["Scan Eingang"]), "name": "Mein Eingang"},
    ]
    # Der eigene Favorit bleibt auch, wenn der Scan-Ordner danach wechselt
    leiste.scan_ordner_abgleichen(ordner["Scans neu"])
    assert _pfade(leiste) == [ordner["Scans neu"], ordner["Steuer"], ordner["Scan Eingang"]]


@pytest.mark.skipif(__import__("os").name != "nt", reason="Gross-/Kleinschreibung nur unter Windows egal")
def test_schon_favorit_andere_gross_klein_schreibung(leiste, ordner):
    leiste.hinzufuegen(ordner["Scan Eingang"])
    assert not leiste.scan_ordner_abgleichen(str(ordner["Scan Eingang"]).upper())
    assert len(leiste.favoriten()) == 1


def test_entfernt_kommt_erst_nach_aenderung_wieder(cfg, leiste, ordner, qtbot):
    leiste.scan_ordner_abgleichen(ordner["Scan Eingang"])
    leiste.entfernen(ordner["Scan Eingang"])
    assert not leiste.scan_ordner_abgleichen(ordner["Scan Eingang"])
    assert leiste.favoriten() == []
    # Neustart: gespeicherte Konfiguration neu laden
    cfg2 = Config(config_path=cfg.config_path)
    cfg2.load()
    w2 = FavoritenLeiste(cfg2)
    qtbot.addWidget(w2)
    assert not w2.scan_ordner_abgleichen(ordner["Scan Eingang"])
    assert w2.favoriten() == []
    # Erst ein anderer Scan-Ordner wird wieder eingetragen
    assert w2.scan_ordner_abgleichen(ordner["Müller Bäume"])
    assert _pfade(w2) == [ordner["Müller Bäume"]]


def test_fehlender_ordner_wird_spaeter_eingetragen(leiste, ordner, tmp_path):
    nas = tmp_path / "nas" / "Scans"
    assert not leiste.scan_ordner_abgleichen(nas)  # Laufwerk getrennt
    assert leiste.favoriten() == []
    nas.mkdir(parents=True)
    assert leiste.scan_ordner_abgleichen(nas)
    assert _pfade(leiste) == [nas]


def test_vorhandener_auto_favorit_wird_nicht_geloescht_wenn_er_fehlt(leiste, ordner, tmp_path):
    scan = tmp_path / "weg" / "Scans"
    scan.mkdir(parents=True)
    leiste.scan_ordner_abgleichen(scan)
    scan.rmdir()
    leiste.aktualisieren()
    assert _pfade(leiste) == [scan]
    assert leiste.knoepfe[0].property("fehlt") == "true"


def test_pfad_umzug_nimmt_auto_favorit_mit(cfg, leiste, ordner, tmp_path):
    leiste.scan_ordner_abgleichen(ordner["Scan Eingang"])
    neu = tmp_path / "Archiv" / "Scan Eingang"
    pfad_umzug.umziehen(ordner["Scan Eingang"], neu, cfg, paare=[])
    assert cfg.get("favoriten") == [{"pfad": str(neu), "name": "", "auto": fl.AUTO_SCAN}]


def test_bestandsnutzer_bekommt_scan_ordner_beim_start(fresh_singletons, qtbot, monkeypatch):  # noqa: F811
    from src.gui import main_window as mw_mod
    from src.gui import scan_eingang

    cfg = fresh_singletons["config"]
    tmp = fresh_singletons["tmp_path"]
    scan, eigener = tmp / "Scan", tmp / "Eigener"
    scan.mkdir()
    eigener.mkdir()
    cfg.set("favoriten_vorbelegt", True)
    cfg.set("favoriten", [{"pfad": str(eigener), "name": ""}])
    cfg.set(scan_eingang.KONFIG_ORDNER, str(scan))
    monkeypatch.setattr(mw_mod.QMainWindow, "showMaximized", lambda self: None)
    monkeypatch.setattr(mw_mod.QMainWindow, "show", lambda self: None)
    win = mw_mod.MainWindow()
    qtbot.addWidget(win)
    assert [Path(e["pfad"]) for e in cfg.get("favoriten")] == [scan, eigener]
    # Bewusst entfernt: kommt beim naechsten Start nicht wieder
    win.favoriten_leiste.entfernen(scan)
    win2 = mw_mod.MainWindow()
    qtbot.addWidget(win2)
    assert [Path(e["pfad"]) for e in cfg.get("favoriten")] == [eigener]
