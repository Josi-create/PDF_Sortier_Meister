"""Issue #532: Netzwerkpfad im Zielordner-Suchfeld im Hintergrund pruefen.

Die Oberflaeche darf bei einer haengenden Freigabe nicht stehen, und ein NAS,
das erst nach 5 s antwortet, wird trotzdem gefunden.
"""
from __future__ import annotations

import os
import threading
import time

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from src.gui.ordner_suchfeld import OrdnerSuchfeld
from src.utils import netzpfad
from tests.netz_attrappe import TOTE_FREIGABE, NetzAttrappe

PRUEFE = "Prüfe Netzwerkpfad …"
NICHT_ERREICHBAR = "Netzlaufwerk nicht erreichbar"


@pytest.fixture(autouse=True)
def _frisch(monkeypatch):
    # Meldungen "Freigabe wieder da" nicht an Fenster frueherer Tests schicken (dort schon geloescht)
    monkeypatch.setattr(netzpfad, "_melder", [])
    netzpfad.vergessen()
    yield
    netzpfad.vergessen()


def _feld(qtbot, wurzeln):
    f = OrdnerSuchfeld(lambda: wurzeln, pfad_eingabe=True)
    f._timer.setInterval(10)
    f._netz_timer.setInterval(10)
    qtbot.addWidget(f)
    f.show()
    return f


def _texte(f):
    return [f.liste.item(i).text() for i in range(f.liste.count())]


def _langsames_nas(monkeypatch, wurzel, antwort_s):
    """Ordner ``wurzel`` gilt als Freigabe, die erst nach ``antwort_s`` antwortet."""
    wurzel_text = str(wurzel) + os.sep
    echt_wurzel = netzpfad.netz_wurzel
    echt_isdir = os.path.isdir

    def netz_wurzel(pfad):
        text = str(pfad)
        if os.path.normcase(text).startswith(os.path.normcase(str(wurzel))):
            return wurzel_text
        return echt_wurzel(pfad)

    def isdir(pfad):
        if str(pfad) == wurzel_text:
            assert threading.current_thread() is not threading.main_thread(), "Oberflaeche wartet auf das NAS"
            time.sleep(antwort_s)
        return echt_isdir(pfad)

    monkeypatch.setattr(netzpfad, "netz_wurzel", netz_wurzel)
    monkeypatch.setattr(os.path, "isdir", isdir)


def _ablage(tmp_path):
    nas = tmp_path / "nas"
    for p in ("Ablage/Banken", "Ablage/Steuer"):
        (nas / p).mkdir(parents=True)
    (tmp_path / "Ziel").mkdir()
    return nas, tmp_path / "Ziel"


def test_tote_freigabe_laesst_die_oberflaeche_nicht_stehen(qtbot, monkeypatch):
    attrappe = NetzAttrappe(monkeypatch, wartezeit_s=0.5)
    f = _feld(qtbot, [])
    f.eingabe.setText(TOTE_FREIGABE + r"\Rechnungen")
    assert _texte(f) == [PRUEFE]

    qtbot.waitUntil(lambda: f._netz_laeuft, timeout=2000)
    start = time.monotonic()
    QTest.qWait(100)  # die Ereignisschleife laeuft weiter, waehrend die Freigabe haengt
    assert time.monotonic() - start < 0.4
    assert _texte(f) == [PRUEFE]

    qtbot.waitUntil(lambda: _texte(f) == [NICHT_ERREICHBAR], timeout=5000)
    assert attrappe.zugriffe == []  # nichts im Thread der Oberflaeche
    assert attrappe.im_hintergrund >= 1
    # Plus am Suchfeld nimmt das Ergebnis, ohne noch einmal zu fragen
    assert f.pfad_eingabe_jetzt().ordner is None
    assert attrappe.zugriffe == []


def test_ergebnis_zu_altem_text_wird_verworfen(qtbot, monkeypatch, tmp_path):
    NetzAttrappe(monkeypatch, wartezeit_s=0.5)
    f = _feld(qtbot, [])
    f.eingabe.setText(TOTE_FREIGABE + r"\Rechnungen")
    qtbot.waitUntil(lambda: f._netz_laeuft, timeout=2000)

    (tmp_path / "Lokal").mkdir()
    f.eingabe.setText(str(tmp_path / "Lokal"))
    qtbot.waitUntil(lambda: _texte(f) and _texte(f)[0].startswith("➕"), timeout=5000)
    QTest.qWait(800)  # das alte Netz-Ergebnis ist jetzt da und muss verworfen sein
    assert NICHT_ERREICHBAR not in _texte(f)
    assert _texte(f)[0].startswith("➕")


def test_nas_das_erst_nach_5_s_antwortet_wird_gefunden(qtbot, monkeypatch, tmp_path):
    nas, ziel = _ablage(tmp_path)
    assert netzpfad.WARTEN_S < 5  # mit der alten Zeitgrenze galt es als "nicht gefunden"
    _langsames_nas(monkeypatch, nas, antwort_s=5.0)
    f = _feld(qtbot, [ziel])
    f.eingabe.setText(str(nas / "Ablage"))
    QTest.qWait(300)
    assert _texte(f) == [PRUEFE]
    qtbot.waitUntil(lambda: _texte(f) != [PRUEFE], timeout=10000)
    assert _texte(f) == ["➕ „Ablage“ als Zielordner hinzufügen", "    ↳ Banken", "    ↳ Steuer"]


def test_enter_waehrend_der_pruefung_nimmt_den_ordner(qtbot, monkeypatch, tmp_path):
    nas, ziel = _ablage(tmp_path)
    _langsames_nas(monkeypatch, nas, antwort_s=0.5)
    f = _feld(qtbot, [ziel])
    hinzu = []
    f.hinzufuegen_gewuenscht.connect(hinzu.append)
    f.eingabe.setText(str(nas / "Ablage"))
    QTest.keyClick(f.eingabe, Qt.Key.Key_Return)  # vor Ablauf der Tipp-Pause
    assert hinzu == []
    qtbot.waitUntil(lambda: hinzu == [nas / "Ablage"], timeout=5000)


def test_erreichbar_mit_wartezeit_wartet_auf_haengende_pruefung(monkeypatch, tmp_path):
    nas, _ziel = _ablage(tmp_path)
    ergebnis = {}

    def im_hintergrund():
        assert not netzpfad.erreichbar(nas, warten_s=0.05)  # die Pruefung dauert laenger
        start = time.monotonic()
        assert not netzpfad.erreichbar(nas)  # Oberflaechen-Weg: nicht noch einmal warten
        ergebnis["schnell"] = time.monotonic() - start < 0.2
        ergebnis["ok"] = netzpfad.erreichbar(nas, warten_s=5)

    _langsames_nas(monkeypatch, nas, antwort_s=0.6)
    t = threading.Thread(target=im_hintergrund)
    t.start()
    t.join(10)
    assert ergebnis == {"schnell": True, "ok": True}
