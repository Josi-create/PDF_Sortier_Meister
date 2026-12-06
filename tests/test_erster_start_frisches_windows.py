"""Tests zum Bündel „Erster Start auf frischem Windows“ (Issues #546, #550, #551).

- #551: Zertifikatsprüfung über das Betriebssystem (``truststore``), mit Rückfall
- #550: Vorladen und erstes Laden warten, solange der Einrichtungs-Assistent offen ist
- #546: Hinweis im Bootloader-Startbild, wenn der Start nach 5 s noch läuft

``truststore`` wird nie echt eingeschaltet, sonst gälte es für alle folgenden Tests
im selben Prozess; ein Ersatzmodul in ``sys.modules`` nimmt den Aufruf entgegen.
"""
from __future__ import annotations

import logging
import sys
import threading
import types

from src.utils import startbild
from src.utils.zertifikate import systemzertifikate_nutzen

# --------------------------------------------------------------------- #
# #551: truststore
# --------------------------------------------------------------------- #


def test_truststore_wird_eingeschaltet(monkeypatch, caplog):
    aufrufe = []
    ersatz = types.ModuleType("truststore")
    ersatz.inject_into_ssl = lambda: aufrufe.append("inject")
    monkeypatch.setitem(sys.modules, "truststore", ersatz)

    with caplog.at_level(logging.INFO, logger="pdf_sortier_meister.zertifikate"):
        assert systemzertifikate_nutzen() is True
    assert aufrufe == ["inject"]
    assert "Betriebssystem" in caplog.text


def test_ohne_truststore_bleibt_alles_wie_bisher(monkeypatch, caplog):
    # None in sys.modules: ``import truststore`` wirft ImportError
    monkeypatch.setitem(sys.modules, "truststore", None)

    with caplog.at_level(logging.INFO, logger="pdf_sortier_meister.zertifikate"):
        assert systemzertifikate_nutzen() is False
    assert "truststore fehlt" in caplog.text


def test_scheiternder_truststore_verhindert_den_start_nicht(monkeypatch, caplog):
    ersatz = types.ModuleType("truststore")

    def kaputt():
        raise RuntimeError("kein Zertifikatspeicher")

    ersatz.inject_into_ssl = kaputt
    monkeypatch.setitem(sys.modules, "truststore", ersatz)

    with caplog.at_level(logging.WARNING, logger="pdf_sortier_meister.zertifikate"):
        assert systemzertifikate_nutzen() is False
    assert "kein Zertifikatspeicher" in caplog.text


def test_truststore_steht_in_den_abhaengigkeiten():
    from pathlib import Path

    wurzel = Path(__file__).resolve().parent.parent
    assert "truststore" in (wurzel / "requirements.txt").read_text(encoding="utf-8")
    assert "truststore" in (wurzel / "pyproject.toml").read_text(encoding="utf-8")


# --------------------------------------------------------------------- #
# #546: Hinweis im Startbild
# --------------------------------------------------------------------- #


def test_hinweis_erscheint_wenn_der_start_noch_laeuft():
    gezeigt = []
    fertig = threading.Event()

    def anzeigen(text):
        gezeigt.append(text)
        fertig.set()

    zeitgeber = startbild.erststart_hinweis_planen(anzeigen, "Erster Start", nach_s=0.01)
    assert fertig.wait(2)
    assert gezeigt == ["Erster Start"]
    assert zeitgeber.daemon  # haelt das Programmende nicht auf


def test_hinweis_entfaellt_wenn_das_startbild_vorher_schliesst():
    gezeigt = []
    zeitgeber = startbild.erststart_hinweis_planen(gezeigt.append, "Erster Start", nach_s=0.2)
    zeitgeber.cancel()
    zeitgeber.join(1)
    assert gezeigt == []


def test_fehler_beim_anzeigen_wird_verschluckt():
    def kaputt(_text):
        raise ConnectionError("Startbild schon zu")

    zeitgeber = startbild.erststart_hinweis_planen(kaputt, "x", nach_s=0.01)
    zeitgeber.join(2)
    assert not zeitgeber.is_alive()


def test_hinweis_liegt_im_hellen_rand_des_startbilds():
    x, y = startbild.HINWEIS_POS
    assert 0 <= x < startbild.BOOTLOADER_BREITE // 2
    assert startbild.BOOTLOADER_HOEHE - 20 <= y <= startbild.BOOTLOADER_HOEHE
    assert startbild.HINWEIS_NACH_S == 5.0


def test_main_schreibt_den_hinweis_ins_bootloader_startbild(qtbot, monkeypatch):
    """Gebautes Programm (pyi_splash da): der übersetzte Satz geht an update_text."""
    import src.main as main_mod

    geschrieben = []
    fertig = threading.Event()
    ersatz = types.SimpleNamespace(
        is_alive=lambda: True,
        update_text=lambda t: (geschrieben.append(t), fertig.set()),
    )
    monkeypatch.setattr(main_mod, "_HAS_PYI_SPLASH", True)
    monkeypatch.setattr(main_mod, "pyi_splash", ersatz, raising=False)
    echt = startbild.erststart_hinweis_planen
    monkeypatch.setattr(
        startbild, "erststart_hinweis_planen", lambda anzeigen, text: echt(anzeigen, text, nach_s=0.01)
    )

    zeitgeber = main_mod._erststart_hinweis_planen()
    assert zeitgeber is not None
    assert fertig.wait(2)
    assert geschrieben == ["Erster Start: Windows prüft das Programm, das kann bis zu einer Minute dauern."]


def test_main_ohne_bootloader_startbild_plant_nichts(qtbot):
    import src.main as main_mod

    assert main_mod._HAS_PYI_SPLASH is False
    assert main_mod._erststart_hinweis_planen() is None


def test_hinweis_hat_eine_englische_uebersetzung():
    from src.i18n import LOCALE_DIR, read_po

    eintraege, _ = read_po(LOCALE_DIR / "en.po")
    englisch = eintraege["Erster Start: Windows prüft das Programm, das kann bis zu einer Minute dauern."]
    assert "Windows" in englisch and "minute" in englisch


# --------------------------------------------------------------------- #
# #550: Vorladen erst nach dem Assistenten
# --------------------------------------------------------------------- #


def _fenster(start_laden=None):
    """Steht fuer das Hauptfenster: nur dessen Start-Zeitgeber und Assistenten-Schalter.

    Ein echtes MainWindow braucht Datenbank, Klassifikator und Cache; hier reicht
    ein QObject mit denselben Methoden, das Laden und Vorladen nur mitzaehlt.
    """
    from PyQt6.QtCore import QObject

    from src.gui.main_window import MainWindow

    class Fenster(QObject):
        _start_zeitgeber_planen = MainWindow._start_zeitgeber_planen
        einrichtung_beginnt = MainWindow.einrichtung_beginnt
        einrichtung_beendet = MainWindow.einrichtung_beendet
        _start_laden_planmaessig = MainWindow._start_laden_planmaessig
        _start_warmup_planmaessig = MainWindow._start_warmup_planmaessig

        def __init__(self):
            super().__init__()
            self.aufrufe = []
            self._start_zeitgeber_planen()

        def _start_laden(self):
            self._laden_wartet = False  # wie das echte _start_laden
            self.aufrufe.append("laden")

        def _start_warmup(self):
            self.aufrufe.append("warmup")

    return Fenster()


def test_assistent_offen_vorladen_wartet(qtbot):
    hauptfenster = _fenster()
    hauptfenster.einrichtung_beginnt()
    qtbot.wait(500)  # beide Start-Zeitgeber (100 / 300 ms) sind abgelaufen
    assert hauptfenster.aufrufe == []

    hauptfenster.einrichtung_beendet()
    assert hauptfenster.aufrufe == ["laden", "warmup"]

    # Ein zweiter Aufruf (main ruft ihn auch ohne Assistent) holt nichts doppelt nach
    hauptfenster.einrichtung_beendet()
    assert hauptfenster.aufrufe == ["laden", "warmup"]


def test_ohne_assistent_bleibt_das_timing(qtbot):
    hauptfenster = _fenster()
    qtbot.waitUntil(lambda: hauptfenster.aufrufe == ["laden", "warmup"], timeout=2000)
    hauptfenster.einrichtung_beendet()  # ohne einrichtung_beginnt: ohne Wirkung
    assert hauptfenster.aufrufe == ["laden", "warmup"]


def test_assistent_hat_schon_geladen_kein_zweites_laden(qtbot):
    """Mit Scan-Ordner laedt _apply_wizard_result selbst; einrichtung_beendet holt nur das Vorladen nach."""
    hauptfenster = _fenster()
    hauptfenster.einrichtung_beginnt()
    qtbot.wait(500)
    hauptfenster._start_laden()  # wie _apply_wizard_result
    hauptfenster.einrichtung_beendet()
    assert hauptfenster.aufrufe == ["laden", "warmup"]


def test_main_meldet_den_assistenten_vor_dem_zeigen_des_fensters():
    """Die Reihenfolge in main(): einrichtung_beginnt vor window.show() (dessen processEvents
    die Zeitgeber schon ausloesen kann), einrichtung_beendet nach _apply_wizard_result."""
    import inspect

    import src.main as main_mod

    quelle = inspect.getsource(main_mod.main)
    assert quelle.index("window.einrichtung_beginnt()") < quelle.index("\n    window.show()\n")
    assert quelle.index("_apply_wizard_result(window, config)") < quelle.index("window.einrichtung_beendet()")


def test_laden_nach_dem_assistenten_loescht_die_vormerkung(qtbot):
    """Hat _apply_wizard_result schon geladen (Scan-Ordner gesetzt), lädt einrichtung_beendet nicht noch einmal."""
    from unittest.mock import MagicMock

    from src.gui.main_window import MainWindow

    fenster = MagicMock()
    fenster._laden_wartet = True
    MainWindow._start_laden(fenster)
    assert fenster._laden_wartet is False
    fenster.initial_load.assert_called_once()
