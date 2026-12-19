"""Issue #635: Ordner-Symbol im Ordner-Eingabefeld oeffnet den Ordnerdialog des Systems.

Der echte Dialog wird nie geoeffnet: ``QFileDialog.getExistingDirectory`` ist
durch eine Attrappe ersetzt, die Aufrufe mitschreibt.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QLineEdit

from src.gui import farben
from src.gui import ordner_suchfeld as feld_mod
from src.gui.lupe import ordner_pixmap
from src.gui.ordner_suchfeld import OrdnerSuchfeld
from tests.test_farben_238_gui import schema_zurueck  # noqa: F401 - Fixture
from tests.test_lupe_295_gui import _deckende_farben
from tests.test_main_window_gui import fresh_singletons, main_window, _scan_tree  # noqa: F401 - Fixtures


class _DialogAttrappe:
    """Ersatz fuer ``QFileDialog.getExistingDirectory``: liefert ``antwort`` ("" = Abbrechen)."""

    def __init__(self, antwort: str):
        self.antwort = antwort
        self.aufrufe: list[tuple] = []

    def __call__(self, parent, titel, start="", *args, **kwargs):
        self.aufrufe.append((parent, titel, start))
        return self.antwort


@pytest.fixture
def dialog(monkeypatch):
    def setzen(antwort: str) -> _DialogAttrappe:
        attrappe = _DialogAttrappe(antwort)
        monkeypatch.setattr(feld_mod.QFileDialog, "getExistingDirectory", attrappe)
        return attrappe
    return setzen


def _feld(qtbot, start=lambda: "", **kwargs):
    f = OrdnerSuchfeld(lambda: [], ordnerdialog_start=start, **kwargs)
    qtbot.addWidget(f)
    f.show()
    return f


def test_ohne_startangabe_kein_ordner_symbol(qtbot):
    f = OrdnerSuchfeld(lambda: [])
    qtbot.addWidget(f)
    assert f.dialog_aktion is None
    assert f.eingabe.actions() == []


def test_symbol_steht_rechts_mit_tooltip(qtbot):
    f = _feld(qtbot)
    assert f.dialog_aktion is not None
    assert f.dialog_aktion in f.eingabe.actions()
    assert f.dialog_aktion.toolTip() == "Ordner auswählen …"
    assert not f.dialog_aktion.icon().isNull()
    assert f.eingabe.isClearButtonEnabled()  # das × bleibt


def test_gewaehlter_ordner_wird_gemeldet(qtbot, tmp_path, dialog):
    ordner = tmp_path / "Ablage Ä"
    ordner.mkdir()
    attrappe = dialog(str(ordner))
    f = _feld(qtbot, start=lambda: str(tmp_path))
    f.eingabe.setText("Zeug")
    gemeldet, beendet = [], []
    f.treffer_gewaehlt.connect(gemeldet.append)
    f.beendet.connect(lambda: beendet.append(True))

    f.dialog_aktion.trigger()

    assert attrappe.aufrufe[0][2] == str(tmp_path)  # Start im angezeigten Ordner
    assert gemeldet == [ordner]
    assert beendet == [True]
    assert f.eingabe.text() == ""


def test_laufwerk_wird_als_ordner_gemeldet(qtbot, dialog):
    dialog("F:/")
    f = _feld(qtbot)
    gemeldet = []
    f.treffer_gewaehlt.connect(gemeldet.append)
    f.dialog_aktion.trigger()
    assert gemeldet == [Path("F:/")]


def test_abbrechen_aendert_nichts(qtbot, dialog):
    dialog("")
    f = _feld(qtbot)
    f.eingabe.setText("f:\\")
    gemeldet, beendet = [], []
    f.treffer_gewaehlt.connect(gemeldet.append)
    f.beendet.connect(lambda: beendet.append(True))

    f.dialog_aktion.trigger()

    assert gemeldet == [] and beendet == []
    assert f.eingabe.text() == "f:\\"


def test_ohne_angezeigten_ordner_startet_im_zuletzt_gewaehlten(qtbot, tmp_path, dialog):
    attrappe = dialog(str(tmp_path))
    f = _feld(qtbot, start=lambda: "")
    f.dialog_aktion.trigger()
    assert attrappe.aufrufe[0][2] == ""
    f.dialog_aktion.trigger()
    assert attrappe.aufrufe[1][2] == str(tmp_path)


def test_ordner_symbol_hat_eine_farbe_und_folgt_dem_schema(qtbot, qapp, schema_zurueck):  # noqa: F811
    assert _deckende_farben(ordner_pixmap(QColor("#123456"), 16)) == {(0x12, 0x34, 0x56)}
    f = _feld(qtbot)

    def farben_jetzt():
        return _deckende_farben(f.dialog_aktion.icon().pixmap(14, 14))

    hell = farben.qfarbe("schwarz")
    assert farben_jetzt() == {(hell.red(), hell.green(), hell.blue())}
    farben.anwenden(farben.DUNKEL, qapp)
    dunkel = farben.qfarbe("schwarz")
    assert farben_jetzt() == {(dunkel.red(), dunkel.green(), dunkel.blue())}
    farben.anwenden(farben.HELL, qapp)


def test_hauptfenster_oeffnet_den_gewaehlten_ordner(main_window, tmp_path, dialog, monkeypatch):  # noqa: F811
    alt = tmp_path / "Scan"
    neu = tmp_path / "Rechnungen Müller"
    alt.mkdir()
    neu.mkdir()
    main_window.config.set_scan_folder(alt)
    geoeffnet = []
    monkeypatch.setattr(main_window, "_navigate_to_folder", geoeffnet.append)
    attrappe = dialog(str(neu))
    suchfeld = main_window.ordner_suche_links
    assert suchfeld.dialog_aktion is not None
    assert isinstance(suchfeld.eingabe, QLineEdit)

    main_window._ordnersuche_links_oeffnen()
    suchfeld.dialog_aktion.trigger()

    assert attrappe.aufrufe[0][2] == str(alt)  # Start: angezeigter Ordner
    assert geoeffnet == [neu]
    assert not suchfeld.isVisibleTo(main_window)
    assert main_window.breadcrumb_zeile.isVisibleTo(main_window)


def test_hauptfenster_abbrechen_laesst_ansicht_stehen(main_window, tmp_path, dialog, monkeypatch):  # noqa: F811
    main_window.config.set_scan_folder(tmp_path)
    geoeffnet = []
    monkeypatch.setattr(main_window, "_navigate_to_folder", geoeffnet.append)
    dialog("")
    suchfeld = main_window.ordner_suche_links

    main_window._ordnersuche_links_oeffnen()
    suchfeld.eingabe.setText("abc")
    suchfeld.dialog_aktion.trigger()

    assert geoeffnet == []
    assert suchfeld.isVisibleTo(main_window)
    assert suchfeld.eingabe.text() == "abc"
