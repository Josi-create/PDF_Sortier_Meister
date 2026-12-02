"""Attrappe einer Freigabe, die nicht antwortet (Issues #488, #318).

``TOTE_FREIGABE`` ist ein erfundener Netzwerkpfad. Solange die Attrappe aktiv ist, gilt:

- Jede Dateisystem-Abfrage darauf aus dem **Thread der Oberflaeche** wird mit ihrem
  Aufrufstapel in ``zugriffe`` vermerkt (im Programm stuende dort das Fenster) und
  beantwortet mit "gibt es nicht".
- Abfragen aus anderen Threads warten ``wartezeit_s`` und scheitern dann, so wie Windows
  bei einem Rechner, der nicht antwortet.

Das Netz wird nie angefasst; die Attrappe laeuft auf jedem Betriebssystem.
"""
from __future__ import annotations

import os
import threading
import time
import traceback

TOTE_FREIGABE = "\\\\pdfsm-test-nas\\ablage"
_PRAEFIXE = (TOTE_FREIGABE.casefold(), TOTE_FREIGABE.replace("\\", "/").casefold())


def _ist_tot(pfad) -> bool:
    try:
        text = os.fspath(pfad)
    except TypeError:
        return False
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    return text.casefold().startswith(_PRAEFIXE)


class NetzAttrappe:
    """Ersetzt die Dateisystem-Aufrufe von ``os`` und ``os.path`` fuer ``TOTE_FREIGABE``."""

    # (Modul, Name, Ergebnis bei toter Freigabe: Ausnahme oder Rueckgabewert)
    _AUFRUFE = (
        (os, "stat", OSError), (os, "lstat", OSError), (os, "scandir", OSError),
        (os, "listdir", OSError), (os, "access", False), (os, "mkdir", OSError),
        (os, "makedirs", OSError),
        (os.path, "exists", False), (os.path, "isdir", False), (os.path, "isfile", False),
        (os.path, "getmtime", OSError), (os.path, "getsize", OSError),
        (os.path, "realpath", "selbst"),
    )

    def __init__(self, monkeypatch, wartezeit_s: float = 0.2):
        self.zugriffe: list[str] = []
        self.im_hintergrund = 0
        self.wartezeit_s = wartezeit_s
        self._haupt = threading.main_thread()
        for modul, name, ergebnis in self._AUFRUFE:
            monkeypatch.setattr(modul, name, self._huelle(name, getattr(modul, name), ergebnis))

    def _huelle(self, name, echt, ergebnis):
        def aufruf(pfad, *args, **kwargs):
            if not _ist_tot(pfad):
                return echt(pfad, *args, **kwargs)
            if threading.current_thread() is self._haupt:
                stapel = [
                    f"{os.path.basename(f.filename)}:{f.lineno} {f.name}"
                    for f in traceback.extract_stack()[:-1]
                    if os.sep + "src" + os.sep in f.filename
                ]
                self.zugriffe.append(f"{name}: " + " > ".join(stapel[-4:]))
            else:
                self.im_hintergrund += 1
                time.sleep(self.wartezeit_s)
            if ergebnis is OSError:
                # Windows meldet ERROR_BAD_NETPATH (53), Python macht daraus ENOENT
                raise FileNotFoundError(2, "Der Netzwerkpfad wurde nicht gefunden", os.fspath(pfad))
            return os.fspath(pfad) if ergebnis == "selbst" else ergebnis
        return aufruf
