"""Issue #407: Steht die Oberflaeche still, kommt der Aufrufstapel ins Protokoll."""

import logging
import time

import pytest

from src.utils import haenger_waechter
from src.utils.haenger_waechter import HaengerWaechter, pfad_kuerzen, stapel_aufbereiten

LOGGER = "pdf_sortier_meister.haenger"


def _warten_bis(bedingung, sekunden: float = 20.0) -> bool:
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if bedingung():
            return True
        time.sleep(0.02)
    return bedingung()


def _kuenstlicher_stillstand(bedingung) -> bool:
    """Blockiert den aufrufenden Thread (wie eine haengende Oberflaeche), bis ``bedingung`` gilt."""
    return _warten_bis(bedingung)


@pytest.fixture
def waechter(tmp_path):
    w = HaengerWaechter(tmp_path / "haenger_stapel.txt", schwelle_s=0.2, takt_s=0.05)
    yield w
    w.stoppen()


def _meldungen(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == LOGGER]


def test_stillstand_schreibt_aufrufstapel_ins_protokoll(waechter, caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    assert waechter.starten()
    waechter.puls()

    # Kein Puls mehr: der Waechter-Thread meldet den Stillstand von selbst, noch waehrend er andauert
    assert _kuenstlicher_stillstand(lambda: any("steht seit mindestens" in m for m in _meldungen(caplog)))

    stapel = [m for m in _meldungen(caplog) if "Aufrufstapel aller Threads" in m]
    assert len(stapel) == 1
    assert "_kuenstlicher_stillstand" in stapel[0]          # die Stelle, an der das Programm stand
    assert "test_haenger_waechter_407.py" in stapel[0]
    assert "most recent call first" in stapel[0]

    # Höchstens einmal je Stillstand, auch wenn er weiter andauert
    time.sleep(0.5)
    assert len([m for m in _meldungen(caplog) if "Aufrufstapel aller Threads" in m]) == 1

    # Die Oberflaeche antwortet wieder: Dauer steht im Protokoll
    waechter.puls()
    assert any("antwortet wieder nach" in m for m in _meldungen(caplog))


def test_stillstand_wird_auch_ohne_waechter_thread_beim_naechsten_puls_gemeldet(tmp_path, caplog):
    """Haelt ein Aufruf das ganze Programm an, schreibt nur faulthandler; der naechste Puls traegt es nach."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    w = HaengerWaechter(tmp_path / "haenger_stapel.txt", schwelle_s=0.2, takt_s=3600)
    try:
        assert w.starten()
        w.puls()
        datei = tmp_path / "haenger_stapel.txt"
        # Der Stillstand dauert, bis faulthandler fertig geschrieben hat (Datei waechst 0,5 s nicht
        # mehr): sonst steht der Hauptthread beim Schreiben seines Stapels schon wieder woanders
        stand = {"groesse": 0, "seit": time.monotonic()}

        def fertig_geschrieben() -> bool:
            groesse = datei.stat().st_size
            if groesse != stand["groesse"]:
                stand["groesse"], stand["seit"] = groesse, time.monotonic()
            return groesse > 0 and time.monotonic() - stand["seit"] >= 0.5

        assert _kuenstlicher_stillstand(fertig_geschrieben)
        assert _meldungen(caplog) == []
        w.puls()
        meldungen = _meldungen(caplog)
        assert any("_kuenstlicher_stillstand" in m for m in meldungen)
        assert any("antwortet wieder nach" in m for m in meldungen)
        assert datei.stat().st_size == 0  # uebertragen und geleert
    finally:
        w.stoppen()


def test_normalbetrieb_schreibt_nichts(tmp_path, caplog):
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    w = HaengerWaechter(tmp_path / "haenger_stapel.txt", schwelle_s=30.0, takt_s=0.02)
    try:
        assert w.starten()
        for _ in range(20):
            w.puls()
            time.sleep(0.01)
    finally:
        w.stoppen()
    assert _meldungen(caplog) == []
    assert (tmp_path / "haenger_stapel.txt").stat().st_size == 0


def test_rest_aus_vorigem_lauf_wird_beim_start_uebertragen(tmp_path, caplog):
    """Programm waehrend des Stillstands beendet: der naechste Start holt den Stapel ins Protokoll."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    datei = tmp_path / "haenger_stapel.txt"
    datei.write_text(
        'Timeout (0:00:10)!\nThread 0x00001a2c (most recent call first):\n'
        '  File "C:\\Users\\Max Mustermann\\Programme\\PDFSM\\src\\gui\\main_window.py", line 12 in klick\n',
        encoding="utf-8",
    )
    w = HaengerWaechter(datei, schwelle_s=30.0, takt_s=3600)
    try:
        assert w.starten()
    finally:
        w.stoppen()
    meldungen = _meldungen(caplog)
    assert len(meldungen) == 1
    assert "Im vorigen Lauf" in meldungen[0]
    assert 'File "src/gui/main_window.py", line 12 in klick' in meldungen[0]
    assert "Mustermann" not in meldungen[0]
    assert datei.stat().st_size == 0


def test_pfade_werden_gekuerzt():
    assert pfad_kuerzen(r"C:\Users\Max Mustermann\App\src\core\pdf_cache.py") == "src/core/pdf_cache.py"
    assert pfad_kuerzen("/home/max/venv/lib/python3.11/site-packages/pymupdf/__init__.py") == "pymupdf/__init__.py"
    assert pfad_kuerzen("<frozen importlib._bootstrap>") == "<frozen importlib._bootstrap>"
    roh = 'Timeout (0:00:10)!\nThread 0x1 (most recent call first):\n  File "D:\\x\\y\\z.py", line 3 in f\n'
    assert stapel_aufbereiten(roh) == 'Thread 0x1 (most recent call first):\n  File "y/z.py", line 3 in f'


def test_datei_nicht_schreibbar_startet_nicht(tmp_path):
    ordner = tmp_path / "ordner"
    ordner.mkdir()
    w = HaengerWaechter(ordner, schwelle_s=30.0)  # ein Ordner laesst sich nicht als Datei oeffnen
    try:
        assert w.starten() is False
        w.puls()  # darf nichts tun und nichts werfen
    finally:
        w.stoppen()


def test_timer_im_hauptthread_meldet_blockierte_oberflaeche(qapp, tmp_path, caplog, monkeypatch):
    """Mit echtem QTimer: blockiert der Hauptthread, steht danach Stapel und Dauer im Protokoll."""
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    monkeypatch.setattr(haenger_waechter, "_waechter", None)
    w = haenger_waechter.starten(qapp, tmp_path, schwelle_s=0.2, puls_ms=20)
    assert w is not None
    try:
        assert haenger_waechter.starten(qapp, tmp_path) is w  # nur einmal je Programmlauf
        qapp.processEvents()
        assert _kuenstlicher_stillstand(lambda: any("steht seit mindestens" in m for m in _meldungen(caplog)))
        assert _warten_bis(lambda: (qapp.processEvents(), any("antwortet wieder" in m for m in _meldungen(caplog)))[1])
    finally:
        w.beenden()
        try:
            qapp.aboutToQuit.disconnect(w.beenden)
        except TypeError:
            pass
    assert haenger_waechter._waechter is None
