"""Laufzeit pro Chatfrage. Keine Inhalte, Pfade oder Messwerte im Protokoll."""
from __future__ import annotations

import os
import time
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock


_aktiv: ContextVar[Messung | None] = ContextVar("chat_messung", default=None)


class Messung:
    """Ein Worker pro Messung. Die GUI kann auch mitten im Aufruf Bilanz ziehen."""

    def __init__(self, start=None, uhr=time.monotonic):
        self.uhr = uhr
        self.start = uhr() if start is None else start
        self._lock = Lock()
        self._zeiten = {"ki": 0.0, "suche": 0.0, "werkzeuge": 0.0}
        self._laufend = None
        self._versuche = 0
        self._dokumente = set()
        self._kontext = set()
        self._zahlen = {"aufrufe": 0, "wiederholt": 0, "rueckfall": 0, "cache": 0}

    @contextmanager
    def aktiv(self):
        token = _aktiv.set(self)
        try:
            yield
        finally:
            _aktiv.reset(token)

    def bilanz(self):
        with self._lock:
            jetzt = self.uhr()
            werte = self._zeiten.copy()
            if self._laufend:
                art, beginn = self._laufend
                werte[art] += jetzt - beginn
            return dict(werte, **self._zahlen, gesamt=jetzt - self.start, dokumente=len(self._dokumente | self._kontext))


def zaehle(art):
    m = _aktiv.get()
    if m is not None:
        with m._lock:
            m._zahlen[art] += 1


def modellversuch():
    """Weitere HTTP-Versuche innerhalb desselben Ollama-Aufrufs mitzaehlen."""
    m = _aktiv.get()
    if m is not None:
        with m._lock:
            if m._laufend and m._laufend[0] == "ki":
                if m._versuche:
                    m._zahlen["aufrufe"] += 1
                    m._zahlen["wiederholt"] += 1
                m._versuche += 1


def _kennung(pfad):
    return hash(os.path.normcase(os.path.normpath(str(pfad))))


def dokument(pfad, text):
    """Nur nichtleere Textauszuege, dieselbe Datei auch bei mehreren Seiten nur einmal."""
    m = _aktiv.get()
    if m is not None and pfad and str(text or "").strip():
        with m._lock:
            m._dokumente.add(_kennung(pfad))


def kontext(docs):
    """Ein Provider darf den Kontext vor dem Senden nochmals kuerzen."""
    m = _aktiv.get()
    if m is not None:
        with m._lock:
            m._kontext = {_kennung(pfad) for doc in docs
                          if (pfad := doc.get("file_path") or doc.get("pdf_id"))
                          and str(doc.get("text_snippet") or "").strip()}


def gemessen(art, funktion, *args, **kwargs):
    """Misst getrennte, nicht verschachtelte Arbeitsschritte auch im Fehlerfall."""
    m = _aktiv.get()
    if m is None:
        return funktion(*args, **kwargs)
    with m._lock:
        if art == "ki":
            m._versuche = 0
            m._zahlen["aufrufe"] += 1
        beginn = m.uhr()
        m._laufend = (art, beginn)
    try:
        return funktion(*args, **kwargs)
    finally:
        with m._lock:
            if art == "ki":
                m._dokumente.update(m._kontext)
                m._kontext.clear()
            m._zeiten[art] += m.uhr() - beginn
            m._laufend = None
