"""Einzelinstanz-Server laeuft schon waehrend des Starts (Issue #543).

Ein zweiter Programmstart, waehrend das Hauptfenster noch gebaut wird, darf kein
zweites Programm oeffnen. Pfade aus dieser Zeit werden gemerkt und nachgereicht.
"""
from src.utils.single_instance import SingleInstanceServer


def _ankunft(server, daten: str) -> None:
    """Simuliert eine eingehende Nachricht ohne echte Pipe."""
    class _Sock:
        def waitForReadyRead(self, ms): return True
        def readAll(self): return daten.encode("utf-8")
        def disconnectFromServer(self): pass

    server._server.nextPendingConnection = lambda: _Sock()
    server._on_new_connection()


def test_pfad_vor_dem_verbinden_wird_nachgereicht(qtbot):
    server = SingleInstanceServer()
    _ankunft(server, "C:/Scans/a.pdf\n")
    erhalten = []
    server.verbinden(erhalten.append)
    assert erhalten == ["C:/Scans/a.pdf"]
    _ankunft(server, "C:/Scans\n")
    assert erhalten == ["C:/Scans/a.pdf", "C:/Scans"]


def test_leere_nachricht_wird_nicht_gemerkt(qtbot):
    server = SingleInstanceServer()
    _ankunft(server, "\n")
    erhalten = []
    server.verbinden(erhalten.append)
    assert erhalten == []
