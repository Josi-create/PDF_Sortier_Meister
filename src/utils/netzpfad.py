"""
Netzlaufwerke und Freigaben abfragen, ohne dass die Oberflaeche steht (Issue #488).

Antwortet eine Freigabe nicht, wartet Windows bei jeder Frage "gibt es diese
Datei?" mehrere Sekunden bis zu einer halben Minute. Im Thread der Oberflaeche
steht so lange das Fenster. Deshalb fragt die Oberflaeche zuerst hier, ob die
Freigabe (``\\\\server\\freigabe``) bzw. das verbundene Netzlaufwerk (``Z:``)
ueberhaupt antwortet:

- Geprueft wird in einem eigenen Thread; der Aufrufer wartet hoechstens
  ``WARTEN_S``. Kommt bis dahin keine Antwort, gilt der Pfad als nicht
  erreichbar. Solange die Pruefung noch haengt, bekommen weitere Fragen
  sofort "nicht erreichbar".
- Das Ergebnis gilt ``GUELTIG_S`` Sekunden fuer alle Pfade derselben Freigabe.
- Lokale Pfade kosten nichts: fuer sie laeuft keine Pruefung.
- Antwortet eine Freigabe erst nach der Wartezeit (z. B. ein NAS, dessen
  Platten anlaufen), erfahren es die mit ``bei_wiederkehr`` angemeldeten
  Funktionen.

Nicht erkannt werden Verknuepfungen und Junctions, die auf eine Freigabe
zeigen, sowie unter macOS und Linux eingehaengte Netzlaufwerke (dort sind es
gewoehnliche Ordner).

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Callable, Optional

logger = logging.getLogger("pdf_sortier_meister.netzpfad")

WARTEN_S = 2.0          # so lange wartet die Oberflaeche hoechstens auf eine Freigabe
WARTEN_FEHLT_S = 0.3    # ... wenn sie zuletzt schon nicht erreichbar war
GUELTIG_S = 5.0         # so lange gilt ein Ergebnis
_LAUFWERKSTYP_GUELTIG_S = 30.0
_DRIVE_REMOTE = 4

_LAUFWERK = re.compile(r"^([A-Za-z]):")
_lock = threading.Lock()
_laufwerkstypen: dict[str, tuple[bool, float]] = {}
_melder: list[Callable[[str], None]] = []


class _Stand:
    """Was ueber eine Freigabe bekannt ist."""

    def __init__(self):
        self.ok: Optional[bool] = None
        self.zeit = 0.0
        self.thread: Optional[threading.Thread] = None
        self.fertig = threading.Event()
        self.ueberfaellig = False  # jemand hat die Wartezeit schon ausgeschoepft


_staende: dict[str, _Stand] = {}


def _ist_netzlaufwerk(buchstabe: str) -> bool:
    """Ist ``Z:`` ein verbundenes Netzlaufwerk? Fragt nur die Laufwerkstabelle, nicht das Netz."""
    if os.name != "nt":
        return False
    buchstabe = buchstabe.upper()
    jetzt = time.monotonic()
    with _lock:
        bekannt = _laufwerkstypen.get(buchstabe)
        if bekannt is not None and jetzt - bekannt[1] < _LAUFWERKSTYP_GUELTIG_S:
            return bekannt[0]
    try:
        import ctypes

        netz = ctypes.windll.kernel32.GetDriveTypeW(f"{buchstabe}:\\") == _DRIVE_REMOTE
    except Exception:  # noqa: BLE001 - ohne Auskunft gilt das Laufwerk als lokal
        netz = False
    with _lock:
        _laufwerkstypen[buchstabe] = (netz, jetzt)
    return netz


def unc_teile(pfad) -> Optional[tuple[str, str]]:
    """``(Server, Freigabe)`` eines Netzwerkpfads; die Freigabe ist leer, solange sie fehlt.

    None, wenn der Text kein Netzwerkpfad ist (auch ``\\\\?\\C:\\...`` und ``\\\\.\\...``).
    """
    text = str(pfad).replace("/", "\\")
    if not text.startswith("\\\\"):
        return None
    rest = text[2:]
    if rest[:2] in ("?\\", ".\\"):
        if rest[2:6].upper() != "UNC\\":
            return None
        rest = rest[6:]
    teile = rest.split("\\")
    server = teile[0]
    freigabe = teile[1] if len(teile) > 1 else ""
    return (server, freigabe) if server else None


def netz_wurzel(pfad) -> Optional[str]:
    """Die Freigabe (``\\\\server\\freigabe\\``) oder das Netzlaufwerk (``Z:\\``) eines Pfads.

    None bei lokalen Pfaden und solange von einem Netzwerkpfad nur der Server dasteht.
    """
    text = str(pfad)
    unc = unc_teile(text)
    if unc is not None:
        server, freigabe = unc
        return f"\\\\{server}\\{freigabe}\\" if freigabe else None
    if text.replace("/", "\\").startswith("\\\\?\\"):
        text = text[4:]
    m = _LAUFWERK.match(text)
    if m and _ist_netzlaufwerk(m.group(1)):
        return f"{m.group(1).upper()}:\\"
    return None


def ist_netzpfad(pfad) -> bool:
    """Liegt der Pfad auf einer Freigabe oder einem verbundenen Netzlaufwerk?"""
    return unc_teile(pfad) is not None or netz_wurzel(pfad) is not None


def _pruefen(wurzel: str, stand: _Stand) -> None:
    try:
        ok = os.path.isdir(wurzel)
    except Exception:  # noqa: BLE001 - jede Stoerung heisst: nicht erreichbar
        ok = False
    with _lock:
        melden = ok and stand.ueberfaellig
        stand.ok = ok
        stand.zeit = time.monotonic()
        stand.thread = None
        stand.ueberfaellig = False
        stand.fertig.set()
        melder = list(_melder) if melden else []
    for funktion in melder:
        try:
            funktion(wurzel)
        except Exception:  # noqa: BLE001 - z. B. Fenster inzwischen geschlossen
            logger.debug("Meldung 'Freigabe wieder da' nicht zugestellt", exc_info=True)


def erreichbar(pfad, warten_s: Optional[float] = None) -> bool:
    """Antwortet die Freigabe, auf der der Pfad liegt? Lokale Pfade: immer True.

    Wartet hoechstens ``warten_s`` (Vorgabe ``WARTEN_S``; ``WARTEN_FEHLT_S``, wenn die
    Freigabe zuletzt schon fehlte). Sagt nichts darueber, ob es den Pfad selbst gibt.
    Mit ausdruecklichem ``warten_s`` (nur aus Hintergrund-Threads, Issue #532) wird auch
    auf eine Pruefung gewartet, die schon jemand anderem zu lange gedauert hat.
    """
    wurzel = netz_wurzel(pfad)
    if wurzel is None:
        return True
    with _lock:
        stand = _staende.setdefault(wurzel.casefold(), _Stand())
        if stand.thread is None:
            if stand.ok is not None and time.monotonic() - stand.zeit < GUELTIG_S:
                return stand.ok
            stand.fertig = threading.Event()
            stand.thread = threading.Thread(
                target=_pruefen, args=(wurzel, stand), name="Freigabe pruefen", daemon=True
            )
            stand.thread.start()
        elif stand.ueberfaellig and warten_s is None:
            return False  # die Pruefung haengt noch: die Oberflaeche wartet nicht noch einmal
        fertig = stand.fertig
        if warten_s is None:
            warten_s = WARTEN_FEHLT_S if stand.ok is False else WARTEN_S
    if fertig.wait(warten_s):
        return bool(stand.ok)
    with _lock:
        if fertig.is_set():
            return bool(stand.ok)
        stand.ueberfaellig = True
    logger.info("Netzlaufwerk oder Freigabe antwortet nicht; Ordner darauf gelten als nicht erreichbar")
    return False


def existiert(pfad) -> bool:
    """``Path.exists()``, das bei einer Freigabe ohne Antwort nicht wartet (dann False)."""
    return erreichbar(pfad) and Path(pfad).exists()


def ist_ordner(pfad) -> bool:
    """``Path.is_dir()``, das bei einer Freigabe ohne Antwort nicht wartet (dann False)."""
    return erreichbar(pfad) and Path(pfad).is_dir()


def ist_datei(pfad) -> bool:
    """``Path.is_file()``, das bei einer Freigabe ohne Antwort nicht wartet (dann False)."""
    return erreichbar(pfad) and Path(pfad).is_file()


def bei_wiederkehr(funktion: Callable[[str], None]) -> None:
    """Meldet ``funktion(wurzel)``, wenn eine Freigabe nach abgelaufener Wartezeit doch antwortet.

    Der Aufruf kommt aus dem Pruef-Thread (in Qt: ein Signal aussenden, nichts anfassen).
    """
    with _lock:
        if funktion not in _melder:
            _melder.append(funktion)


def abmelden(funktion: Callable[[str], None]) -> None:
    with _lock:
        if funktion in _melder:
            _melder.remove(funktion)


def vergessen() -> None:
    """Verwirft alle gemerkten Ergebnisse (Tests, "Aktualisieren")."""
    with _lock:
        _staende.clear()
        _laufwerkstypen.clear()
