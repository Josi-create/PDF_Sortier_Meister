"""Issue #650: getippter Pfad im Ordner-Eingabefeld der Ordneransicht oeffnet den Ordner direkt."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from src.core import ordnersuche
from src.core.ordnersuche import PfadEingabe
from src.gui import ordner_suchfeld as feld_mod
from src.gui.ordner_suchfeld import OrdnerSuchfeld
from src.utils import netzpfad
from tests.netz_attrappe import TOTE_FREIGABE, NetzAttrappe
from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: F401 - Fixtures
from tests.test_netzpfad_suchfeld_532_gui import _langsames_nas


@pytest.fixture(autouse=True)
def _netz_frisch(monkeypatch):
    monkeypatch.setattr(netzpfad, "_melder", [])
    netzpfad.vergessen()
    yield
    netzpfad.vergessen()


def _feld(qtbot, wurzeln=()):
    f = OrdnerSuchfeld(lambda: list(wurzeln), pfad_oeffnen=True)
    f._timer.setInterval(10)
    f._netz_timer.setInterval(10)
    qtbot.addWidget(f)
    f.show()
    f.gemeldet = []
    f.treffer_gewaehlt.connect(f.gemeldet.append)
    f.hinzufuegen_gewuenscht.connect(lambda p: pytest.fail("bietet einen Zielordner an"))
    return f


def _texte(f):
    return [f.liste.item(i).text() for i in range(f.liste.count())]


def _enter(f):
    QTest.keyClick(f.eingabe, Qt.Key.Key_Return)


def _ablage(tmp_path):
    ablage = tmp_path / "Ablage Ä"
    for p in ("Banken", "Steuer"):
        (ablage / p).mkdir(parents=True)
    return ablage


# -------------------------------------------------------------- Suchfeld
def test_liste_zeigt_oeffnen_zuerst_und_unterordner(qtbot, tmp_path):
    ablage = _ablage(tmp_path)
    # unter einer Wurzel oder nicht: hier wird immer geoeffnet
    for wurzeln in ([], [tmp_path]):
        f = _feld(qtbot, wurzeln)
        f.eingabe.setText(str(ablage))
        qtbot.waitUntil(lambda: len(_texte(f)) == 3, timeout=5000)
        assert _texte(f) == ["Ordner öffnen: Ablage Ä", "    ↳ Banken", "    ↳ Steuer"]
        assert f.liste.item(0).toolTip() == str(ablage)
        f.liste.itemClicked.emit(f.liste.item(0))
        assert f.gemeldet == [ablage]


def test_enter_vor_der_tipp_pause_und_unterordner(qtbot, tmp_path):
    ablage = _ablage(tmp_path)
    f = _feld(qtbot)
    f.eingabe.setText(f'"{ablage}{os.sep}"')  # "Als Pfad kopieren" setzt Anfuehrungszeichen
    _enter(f)
    assert f.gemeldet == [ablage]

    f.eingabe.setText(str(ablage / "Ban"))  # angefangener Name: Enter ergaenzt, oeffnet noch nichts
    _enter(f)
    assert f.eingabe.text() == str(ablage / "Banken") + os.sep and len(f.gemeldet) == 1
    _enter(f)
    assert f.gemeldet == [ablage, ablage / "Banken"]


def test_punkt_punkt_wird_aufgeloest(qtbot, tmp_path):
    ablage = _ablage(tmp_path)
    f = _feld(qtbot)
    f.eingabe.setText(os.path.join(str(ablage), "Banken", ".."))
    _enter(f)
    assert [str(p) for p in f.gemeldet] == [str(ablage)]


@pytest.mark.skipif(os.name != "nt", reason="Laufwerksbuchstaben gibt es nur unter Windows")
@pytest.mark.parametrize("text", ["F:\\", "F:", "f:"])
def test_laufwerk(qtbot, monkeypatch, text):
    monkeypatch.setattr(netzpfad, "_ist_netzlaufwerk", lambda buchstabe: False)
    monkeypatch.setattr(netzpfad, "ist_ordner", lambda p: str(p) == "F:\\")
    monkeypatch.setattr(ordnersuche, "_unterordner", lambda *a: [])
    f = _feld(qtbot)
    f.eingabe.setText(text)
    qtbot.waitUntil(lambda: _texte(f) == ["Ordner öffnen: F:\\"], timeout=5000)
    _enter(f)
    assert [str(p) for p in f.gemeldet] == ["F:\\"]


def test_tilde_und_absoluter_pfad(qtbot, monkeypatch, tmp_path):
    (tmp_path / "Dokumente").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    f = _feld(qtbot)
    for text in ("~/Dokumente", str(tmp_path / "Dokumente")):
        f.eingabe.setText(text)
        _enter(f)
    assert f.gemeldet == [tmp_path / "Dokumente"] * 2


def test_unc_pfad_oeffnet_nach_pruefung_im_hintergrund(qtbot, monkeypatch):
    unc = r"\\NAS\Dokumente"
    monkeypatch.setattr(netzpfad, "erreichbar", lambda p, warten_s=None: True)
    monkeypatch.setattr(feld_mod, "pfad_eingabe", lambda text: PfadEingabe(Path(text), []))
    f = _feld(qtbot)
    f.eingabe.setText(unc)
    assert _texte(f) == ["Prüfe Netzwerkpfad …"]
    _enter(f)
    qtbot.waitUntil(lambda: len(f.gemeldet) == 1, timeout=5000)
    assert str(f.gemeldet[0]).rstrip("\\") == unc


def test_langsames_nas_enter_waehrend_der_pruefung(qtbot, monkeypatch, tmp_path):
    ablage = _ablage(tmp_path)
    _langsames_nas(monkeypatch, tmp_path, antwort_s=0.5)
    f = _feld(qtbot)
    f.eingabe.setText(str(ablage))
    _enter(f)
    assert f.gemeldet == []
    qtbot.waitUntil(lambda: f.gemeldet == [ablage], timeout=5000)


def test_tote_freigabe_meldet_nicht_erreichbar(qtbot, monkeypatch):
    attrappe = NetzAttrappe(monkeypatch, wartezeit_s=0.3)
    f = _feld(qtbot)
    f.eingabe.setText(TOTE_FREIGABE + r"\Rechnungen")
    _enter(f)
    qtbot.waitUntil(lambda: _texte(f) == ["Netzlaufwerk nicht erreichbar"], timeout=5000)
    assert f.gemeldet == [] and attrappe.zugriffe == []


# ------------------------------------------------------------ Hauptfenster
def test_hauptfenster_oeffnet_getippten_pfad(main_window, tmp_path):  # noqa: F811
    ablage = _ablage(tmp_path)
    scan = tmp_path / "scan"
    scan.mkdir()
    main_window._navigate_to_folder(scan)
    feld = main_window.ordner_suche_links
    main_window._ordnersuche_links_oeffnen()
    feld.eingabe.setText(str(ablage))  # liegt unter keiner Wurzel
    _enter(feld)
    assert main_window.config.get_scan_folder() == ablage
    assert main_window._folder_history[-1] == scan
    assert main_window.config.get_target_folders() == []
    assert not feld.isVisibleTo(main_window) and main_window.breadcrumb_zeile.isVisibleTo(main_window)


def test_hauptfenster_unbekannter_pfad_laesst_ansicht_stehen(main_window, tmp_path):  # noqa: F811
    main_window._navigate_to_folder(tmp_path)
    feld = main_window.ordner_suche_links
    main_window._ordnersuche_links_oeffnen()
    feld.eingabe.setText(str(tmp_path / "gibtesnicht" / "x"))
    _enter(feld)
    assert _texte(feld) == ["Pfad nicht gefunden"]
    assert feld.eingabe.text() and feld.isVisibleTo(main_window)
    assert main_window.config.get_scan_folder() == tmp_path


def test_hauptfenster_laufwerk_ohne_bisherigen_ordner(main_window, tmp_path, monkeypatch):  # noqa: F811
    """Ohne angezeigten Ordner kein Absturz; ein Laufwerk hat in der Statusleiste einen Namen."""
    main_window.config.set("scan_folder", "")
    geoeffnet = []
    monkeypatch.setattr(main_window, "_navigate_to_folder", geoeffnet.append)
    laufwerk = Path(tmp_path.anchor)
    main_window._on_favorit_geoeffnet(laufwerk)
    assert geoeffnet == [laufwerk]
    assert main_window.statusbar.currentMessage() == f"Ordner geöffnet: {laufwerk}"
