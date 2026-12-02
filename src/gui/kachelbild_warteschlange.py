"""Warteschlange fuer das Laden der Kachelbilder (Issue #435).

Frueher startete jede Kachel beim Anlegen sofort ihren eigenen Lade-Thread - in einem Ordner
mit 400 PDFs also 400 Threads auf einmal, die sich mit der Oberflaeche um den Prozessor
stritten. Jetzt reihen sich die Lader hier ein; es laufen nur wenige gleichzeitig, und Kacheln,
die gerade zu sehen sind, kommen zuerst an die Reihe.
"""
from __future__ import annotations

from typing import Callable, Optional

from PyQt6 import sip
from PyQt6.QtCore import QObject, QThread


class KachelbildWarteschlange(QObject):
    """Startet eingereihte Lade-Threads, hoechstens ``GLEICHZEITIG`` auf einmal."""

    GLEICHZEITIG = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        # Lader -> Abfrage "ist die Kachel gerade zu sehen?" (in der Reihenfolge des Einreihens)
        self._wartend: dict[QThread, Optional[Callable[[], bool]]] = {}
        self._laufend: list[QThread] = []

    def einreihen(self, lader: QThread, sichtbar: Optional[Callable[[], bool]] = None) -> None:
        """Reiht einen noch nicht gestarteten Lader ein; er startet, sobald ein Platz frei ist."""
        lader.finished.connect(self._fertig)
        self._wartend[lader] = sichtbar
        self._weiter()

    def entfernen(self, lader: Optional[QThread]) -> bool:
        """Nimmt einen wartenden Lader heraus (Kachel entfernt oder Bild neu angefordert)."""
        if lader is None or self._wartend.pop(lader, self) is self:
            return False
        try:
            lader.finished.disconnect(self._fertig)
        except (TypeError, RuntimeError):
            pass
        return True

    def wartet(self, lader: Optional[QThread]) -> bool:
        """Steht der Lader noch in der Schlange (eingereiht, aber nicht gestartet)?"""
        return lader is not None and lader in self._wartend

    def wartend(self) -> int:
        return len(self._wartend)

    def laufend(self) -> int:
        self._aufraeumen()
        return len(self._laufend)

    def _fertig(self) -> None:
        # isRunning() ist in diesem Augenblick noch nicht verlaesslich False (Qt meldet
        # "finished", bevor es den Zustand umstellt): den Absender deshalb selbst austragen
        lader = self.sender()
        if lader in self._laufend:
            self._laufend.remove(lader)
        self._weiter()

    def _aufraeumen(self) -> None:
        self._laufend = [t for t in self._laufend if not sip.isdeleted(t) and t.isRunning()]

    def _naechster(self) -> QThread:
        """Der erste wartende Lader einer sichtbaren Kachel, sonst der aelteste."""
        for lader, sichtbar in self._wartend.items():
            if sichtbar is None:
                continue
            try:
                if sichtbar():
                    return lader
            except RuntimeError:
                continue  # Kachel inzwischen geloescht
        return next(iter(self._wartend))

    def _weiter(self) -> None:
        self._aufraeumen()
        while self._wartend and len(self._laufend) < self.GLEICHZEITIG:
            lader = self._naechster()
            del self._wartend[lader]
            if sip.isdeleted(lader):
                continue
            lader.start()
            if lader.isRunning():
                self._laufend.append(lader)


_schlange: Optional[KachelbildWarteschlange] = None


def kachelbild_warteschlange() -> KachelbildWarteschlange:
    """Die eine Warteschlange des Programms (entsteht beim ersten Kachelbild im Thread der Oberflaeche)."""
    global _schlange
    if _schlange is None or sip.isdeleted(_schlange):
        _schlange = KachelbildWarteschlange()
    return _schlange
