"""GUI-Tests zu Issue #469: „Doppelte in der ganzen Ablage suchen …“ (Liste aus dem Suchindex).

Fixtures aus tests/test_doppelte_245_gui.py (tmp-Pfade ueber patch_singletons, nie die echte
Konfiguration; der Papierkorb ist ein Ordner unter tmp_path). Der Suchindex ist ein Stellvertreter,
der die Zeilen liefert, die ein Indexlauf geschrieben haette. Namen sind erfunden.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QMessageBox

from src.core.duplikate import pruefsumme, stand_text
from src.gui import doppelte_aufraeumen
from src.gui.doppelte_aufraeumen import DoppelteImIndexDialog
from tests.test_auto_next_after_move_gui import (  # noqa: F401 - Fixtures
    fresh_singletons,
    main_window,
)
from tests.test_doppelte_245_gui import fenster  # noqa: F401 - Fixture

BRIEF = b"%PDF-1.4\n Brief an Max Mustermann \n%%EOF\n" * 20
ANDERS = b"%PDF-1.4\n Brief an Erika Musterfrau\n%%EOF\n" * 20


def _datei(pfad: Path, inhalt: bytes, mtime: float) -> Path:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(inhalt)
    os.utime(pfad, (mtime, mtime))
    return pfad


class _Index:
    """Stellvertreter fuer ``fenster.db.suchindex``: Zeilen zum Stand der Dateien beim „Indexlauf“."""

    def __init__(self, pfade):
        self.zeilen = []
        for p in pfade:
            st = os.stat(p)
            self.zeilen.append({"pfad": str(p), "pruefsumme": pruefsumme(p),
                                "pruefsumme_stand": stand_text(st.st_size, st.st_mtime_ns),
                                "original_groesse": None, "original_pruefsumme": None})

    def doppelte_kandidaten(self):
        return list(self.zeilen)

    def fast_gleiche_kandidaten(self):  # Textvergleich (#566): hier ohne Text
        return []

    def seitentexte(self, ids):
        return {}

    def vorhanden(self):
        return True


@pytest.fixture
def ablage(fenster):  # noqa: F811
    """Derselbe Brief in drei verschiedenen Hauptordnern, dazu eine Datei, die zweimal vorkommt."""
    tmp = fenster.tmp
    d = {
        "alt": _datei(tmp / "Haus Müller" / "Brief.pdf", BRIEF, 1_700_000_000),
        "mitte": _datei(tmp / "Steuer 2026" / "Brief (1).pdf", BRIEF, 1_750_000_000),
        "neu": _datei(tmp / "Wichtig" / "Scan 0001.pdf", BRIEF, 1_800_000_000),
        "x1": _datei(tmp / "Haus Müller" / "Vertrag.pdf", ANDERS, 1_600_000_000),
        "x2": _datei(tmp / "Archiv" / "Vertrag.pdf", ANDERS, 1_650_000_000),
    }
    return d, _Index(d.values())


def _dialog(fenster, index, qtbot) -> DoppelteImIndexDialog:  # noqa: F811
    dlg = DoppelteImIndexDialog(fenster, index)
    qtbot.addWidget(dlg)
    qtbot.waitUntil(lambda: not dlg.sucht(), timeout=5000)
    return dlg


def _zeilen(dlg):
    return [[Path(z.data(0, doppelte_aufraeumen.PFAD_ROLLE)) for z in zeilen] for _, zeilen in dlg._zeilen()]


def test_dialog_zeigt_gruppen_ueber_ordnergrenzen_mit_vollem_ordner(fenster, ablage, qtbot):  # noqa: F811
    d, index = ablage
    dlg = _dialog(fenster, index, qtbot)

    assert sorted(_zeilen(dlg), key=len) == [[d["x1"], d["x2"]], [d["alt"], d["mitte"], d["neu"]]]
    gruppe = next(kopf for kopf, zeilen in dlg._zeilen() if len(zeilen) == 3)
    assert gruppe.child(0).text(0) == "Brief.pdf"
    assert gruppe.child(0).text(1) == str(fenster.tmp / "Haus Müller")  # ganzer Ordner, es gibt keine Wurzel
    assert gruppe.child(1).text(1) == str(fenster.tmp / "Steuer 2026")
    assert dlg.status_label.text() == "2 Gruppen mit zusammen 5 gleichen Dateien gefunden."
    assert dlg.windowTitle() == "Doppelte Dateien in der ganzen Ablage"
    assert not dlg.papierkorb_knopf.isEnabled()


def test_veralteter_index_wird_gemeldet(fenster, ablage, qtbot):  # noqa: F811
    d, index = ablage
    d["x2"].write_bytes(ANDERS + b"geaendert")  # nach dem Indexlauf
    dlg = _dialog(fenster, index, qtbot)
    assert _zeilen(dlg) == [[d["alt"], d["mitte"], d["neu"]]]
    assert dlg.status_label.text() == ("Eine Gruppe mit 3 gleichen Dateien gefunden. Eine Datei fehlt in der "
                                       "Liste: Sie wurde seit dem letzten Indexlauf geändert oder entfernt.")


def test_papierkorb_prueft_vorher_nach_und_strg_z_holt_zurueck(fenster, ablage, qtbot, monkeypatch):  # noqa: F811
    d, index = ablage
    dlg = _dialog(fenster, index, qtbot)
    monkeypatch.setattr(dlg, "_rueckfrage", lambda pfade: True)
    warnungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warnungen.append(a[2]))

    dlg.alle_ausser_aeltester_markieren()
    assert dlg.markierte() == [d["mitte"], d["neu"], d["x2"]] or dlg.markierte() == [d["x2"], d["mitte"], d["neu"]]
    # Zwischen Liste und Klick aendert sich eine markierte Datei (gleiche Groesse, anderer Inhalt)
    d["neu"].write_bytes(BRIEF.replace(b"Max", b"Mux"))
    dlg.papierkorb_knopf.click()

    assert d["neu"].exists()  # nicht mehr gleich: bleibt liegen
    assert not d["mitte"].exists() and not d["x2"].exists()
    assert d["alt"].exists() and d["x1"].exists()
    assert sorted(p.name for p in fenster.papierkorb.iterdir()) == ["Brief (1).pdf", "Vertrag.pdf"]
    assert len(warnungen) == 1 and "Scan 0001.pdf: nicht mehr gleich oder nicht prüfbar" in warnungen[0]
    eintrag = fenster._undo_stack[-1]
    assert eintrag["type"] == "wegraeumen" and len(eintrag["eintraege"]) == 2

    dlg.close()
    fenster.undo_last_action()
    assert d["mitte"].exists() and d["x2"].exists()


def test_bleibende_datei_geaendert_dann_wird_nichts_geloescht(fenster, ablage, qtbot, monkeypatch):  # noqa: F811
    d, index = ablage
    dlg = _dialog(fenster, index, qtbot)
    monkeypatch.setattr(dlg, "_rueckfrage", lambda pfade: True)
    warnungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warnungen.append(a[2]))

    dlg.alle_ausser_aeltester_markieren()
    d["x1"].write_bytes(ANDERS.replace(b"Erika", b"Erica"))  # die Datei, die bleiben sollte
    dlg.markierte_in_papierkorb()

    assert d["x2"].exists()  # ihr Gegenstueck ist nicht mehr gleich
    assert not d["mitte"].exists() and not d["neu"].exists()
    assert len(warnungen) == 1 and "Vertrag.pdf" in warnungen[0]


def test_ganze_gruppe_markiert_loescht_nichts(fenster, ablage, qtbot, monkeypatch):  # noqa: F811
    from PyQt6.QtCore import Qt

    d, index = ablage
    dlg = _dialog(fenster, index, qtbot)
    warnungen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warnungen.append(a[2]))
    monkeypatch.setattr(dlg, "_rueckfrage", lambda pfade: pytest.fail("keine Rueckfrage erwartet"))
    dlg._alle_setzen(lambda nr: Qt.CheckState.Checked)
    dlg.markierte_in_papierkorb()
    assert len(warnungen) == 1 and "mindestens eine Datei" in warnungen[0]
    assert all(p.exists() for p in d.values())


def test_menuepunkt_ohne_suchindex_grau_mit_hinweis(fenster, ablage, monkeypatch):  # noqa: F811
    _, index = ablage
    geoeffnet = []
    monkeypatch.setattr(DoppelteImIndexDialog, "exec", lambda self: geoeffnet.append(self.suchindex) or 0)
    monkeypatch.setattr(DoppelteImIndexDialog, "suchen", lambda self: None)
    aktion = fenster.doppelte_ablage_action
    assert aktion.text() == "Doppelte in der ganzen Ablage suchen …"
    menue = next(m for m in fenster.menuBar().actions() if aktion in m.menu().actions()).menu()
    assert menue.title() == "Extras" and menue.toolTipsVisible()

    monkeypatch.setattr(fenster.db.suchindex, "vorhanden", lambda: False)
    menue.aboutToShow.emit()
    assert not aktion.isEnabled()
    assert "Geht erst mit Suchindex" in aktion.toolTip()
    fenster.doppelte_in_ablage()  # auch direkt aufgerufen oeffnet sich nichts
    assert geoeffnet == []

    monkeypatch.setattr(fenster.db.suchindex, "vorhanden", lambda: True)
    menue.aboutToShow.emit()
    assert aktion.isEnabled()
    assert "Geht erst" not in aktion.toolTip()
    aktion.trigger()
    assert geoeffnet == [fenster.db.suchindex]
