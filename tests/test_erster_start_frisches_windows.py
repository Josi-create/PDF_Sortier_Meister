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


# --------------------------------------------------------------------- #
# #546 (Ursache): weniger Programmbibliotheken beim Start, ein „gestartet“
# --------------------------------------------------------------------- #

_START_IMPORTE = """
import sys
import src.core.entzerren as entzerren
import src.gui.main_window, src.gui.setup_wizard
geladen = sorted(m for m in sys.modules if m.split(".")[0] in ("numpy", "scipy"))
assert not geladen, geladen[:10]
# Beim ersten Gebrauch kommen NumPy und SciPy nach
maske = entzerren._quadrat(3)
beschriftet, n = entzerren.ndimage.label(maske)
assert n == 1 and "numpy" in sys.modules and "scipy.ndimage" in sys.modules
print("ok")
"""


def test_start_laedt_weder_numpy_noch_scipy(tmp_path):
    """Defender prüft beim ersten Start jede geladene DLL; NumPy und SciPy (rund 55 MB)
    braucht erst das Entzerren eines Fotos, nicht das Hauptfenster."""
    import os
    import subprocess
    from pathlib import Path

    umgebung = dict(os.environ, PDFSM_DATA_DIR=str(tmp_path), QT_QPA_PLATFORM="offscreen")
    r = subprocess.run(
        [sys.executable, "-c", _START_IMPORTE],
        cwd=str(Path(__file__).resolve().parents[1]),
        env=umgebung, capture_output=True, text=True, timeout=180,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.strip().endswith("ok")


def test_gestartet_steht_nur_einmal_im_protokoll(monkeypatch, tmp_path):
    """Ein Modul ruft beim Import schon get_logger(), main() richtet das Protokoll
    danach neu ein: das darf kein zweites „gestartet“ ergeben."""
    from src.utils import logging_config as lc

    haupt = logging.getLogger("pdf_sortier_meister")
    monkeypatch.setattr(haupt, "handlers", list(haupt.handlers))
    monkeypatch.setattr(haupt, "level", haupt.level)
    monkeypatch.setattr(lc, "_logger", lc._logger)
    monkeypatch.setattr(lc, "_start_gemeldet", False)
    monkeypatch.setattr(lc, "get_log_directory", lambda: tmp_path)

    lc.setup_logging(console_output=False)
    lc.setup_logging(console_output=False)
    for h in haupt.handlers:
        h.close()

    text = (tmp_path / "pdf_sortier_meister.log").read_text(encoding="utf-8")
    assert text.count("PDF Sortier Meister gestartet") == 1


# --------------------------------------------------------------------- #
# #628: Klassifikator-Modell erst nach dem Assistenten laden
# --------------------------------------------------------------------- #


def _klassifikator(tmp_path, monkeypatch, sofort_laden):
    from src.ml import classifier as cl_mod
    from src.utils import config as cfg_mod
    from src.utils import database as db_mod
    from tests.conftest import patch_singletons

    cfg = cfg_mod.Config(config_path=tmp_path / "config.json")
    db = db_mod.Database(db_path=str(tmp_path / "history.db"))
    patch_singletons(monkeypatch, {"get_config": lambda: cfg, "get_database": lambda: db})
    return cl_mod.PDFClassifier(sofort_laden=sofort_laden)


def _ladethreads():
    return [t for t in threading.enumerate() if t.name == "classifier-load"]


def test_klassifikator_wartet_auf_laden_starten(tmp_path, monkeypatch):
    vorher = len(_ladethreads())
    c = _klassifikator(tmp_path, monkeypatch, sofort_laden=False)
    assert len(_ladethreads()) == vorher
    assert not c._model_ready.wait(0.3)  # ohne Anstoss laedt nichts

    c.laden_starten()
    c.laden_starten()  # zweiter Aufruf: kein zweiter Ladethread
    assert c._model_ready.wait(30)
    assert c.is_model_ready()
    assert c._laden_gestartet


def test_nachfrage_startet_das_aufgeschobene_laden(tmp_path, monkeypatch):
    """Wer auf das Modell wartet (Vorschlagsanzeige fragt is_model_ready), haengt nie fest."""
    c = _klassifikator(tmp_path, monkeypatch, sofort_laden=False)
    assert c.is_model_ready() is False  # startet das Laden
    assert c._laden_gestartet
    assert c._model_ready.wait(30)

    (tmp_path / "zwei").mkdir()
    d = _klassifikator(tmp_path / "zwei", monkeypatch, sofort_laden=False)
    d._ensure_model()  # suggest()/learn(): laedt und wartet
    assert d.is_model_ready()


_ASSISTENT_LAEDT_NICHTS = """
import sys
from PyQt6.QtWidgets import QApplication
app = QApplication(sys.argv)
from src.gui.main_window import MainWindow
from src.gui.setup_wizard import SetupWizard

def schwer():
    return sorted({m.split(".")[0] for m in sys.modules} & {"numpy", "scipy", "sklearn"})

fenster = MainWindow()  # PDFSM_DATA_DIR ist leer: kein Scan-Ordner, erster Start
fenster.einrichtung_beginnt()
fenster.show()
app.processEvents()
assistent = SetupWizard(fenster)
assistent.show()
ende = __import__("time").monotonic() + 2.0
while __import__("time").monotonic() < ende:
    app.processEvents()
assert schwer() == [], schwer()
assert not fenster.classifier._laden_gestartet

assistent.close()
fenster.einrichtung_beendet()  # startet das Vorladen und damit das Modell
assert fenster.classifier._model_ready.wait(120)
assert "sklearn" in sys.modules
print("ok")
"""


def test_assistent_offen_laedt_weder_sklearn_noch_numpy(tmp_path):
    """Issue #628: Neben dem Einrichtungs-Assistenten laedt kein Thread sklearn, NumPy oder
    SciPy. Auf frischem Windows prueft Defender dabei jede Bibliothek, und das gerade
    erschienene Fenster reagierte bis zu 6,6 s nicht."""
    import os
    import subprocess
    from pathlib import Path

    umgebung = dict(os.environ, PDFSM_DATA_DIR=str(tmp_path), QT_QPA_PLATFORM="offscreen")
    r = subprocess.run(
        [sys.executable, "-c", _ASSISTENT_LAEDT_NICHTS],
        cwd=str(Path(__file__).resolve().parents[1]),
        env=umgebung, capture_output=True, text=True, timeout=240,
    )
    assert r.returncode == 0, r.stderr[-3000:]
    assert r.stdout.strip().endswith("ok")


def test_beenden_ohne_gebrauch_laedt_das_modell_nicht(tmp_path, monkeypatch):
    """Schliesst jemand das Programm noch im Assistenten, laedt closeEvent (flush_training)
    nicht erst sklearn samt Modell, nur um nichts zu trainieren."""
    c = _klassifikator(tmp_path, monkeypatch, sofort_laden=False)
    c.flush_training(timeout=1)
    assert not c._laden_gestartet
    assert not c._model_ready.is_set()
