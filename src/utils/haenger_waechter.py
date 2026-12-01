"""
Haenger sichtbar machen (Issue #407).

Steht die Oberflaeche laenger als ``SCHWELLE_S`` still, kommt der Aufrufstapel
aller Threads ins Protokoll; antwortet sie wieder, folgt die Dauer.

Aufbau:

- Ein ``QTimer`` im Hauptthread ruft jede Sekunde ``puls()``. Jeder Puls stellt
  die Uhr von ``faulthandler.dump_traceback_later`` neu. Bleibt der Puls aus,
  schreibt ``faulthandler`` die Stapel in eine eigene Datei neben dem
  Protokoll. Das erledigt ein Thread der Laufzeitumgebung, der auch dann
  schreibt, wenn ein Aufruf das ganze Programm anhaelt (z. B. eine Bibliothek,
  die die Python-Sperre nicht freigibt).
- Ein kleiner Thread uebertraegt die Datei ins Protokoll, sobald er dazu kommt;
  sonst macht es der naechste Puls. Wird das Programm waehrend des Stillstands
  beendet, uebertraegt der naechste Programmstart den Rest.

In den Stapeln stehen nur Programmdateien, Zeilennummern und Funktionsnamen,
keine Werte von Variablen, also weder Namen noch Inhalte von Dokumenten. Die
Pfade der Programmdateien werden gekuerzt (kein Benutzerordner im Protokoll).

Braucht weder Konsole noch ``sys.stderr`` (Installationspaket mit ``pythonw``).

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import faulthandler
import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger("pdf_sortier_meister.haenger")

SCHWELLE_S = 10.0      # ab dieser Dauer ohne Puls gilt die Oberflaeche als stehend
PULS_MS = 1000         # Abstand der Pulse im Hauptthread
DATEINAME = "haenger_stapel.txt"
MAX_ZEICHEN = 40_000   # Obergrenze fuer einen Eintrag im Protokoll

_ZEILE = re.compile(r'^(\s*File ")(.+)(", line \d+.*)$')
_KOPF = re.compile(r"^Timeout \(.*\)!\s*$")


def pfad_kuerzen(pfad: str) -> str:
    """Pfad einer Programmdatei ohne den Ordner davor: ab ``src`` bzw. die letzten zwei Teile."""
    teile = [t for t in re.split(r"[\\/]+", pfad) if t]
    if "src" in teile:
        return "/".join(teile[teile.index("src"):])
    return "/".join(teile[-2:])


def stapel_aufbereiten(roh: str) -> str:
    """Ausgabe von ``faulthandler`` fuer das Protokoll: Pfade gekuerzt, Kopfzeile entfernt."""
    zeilen = []
    for zeile in roh.splitlines():
        if _KOPF.match(zeile):
            continue
        m = _ZEILE.match(zeile)
        zeilen.append(f"{m.group(1)}{pfad_kuerzen(m.group(2))}{m.group(3)}" if m else zeile.rstrip())
    text = "\n".join(zeilen).strip()
    if len(text) > MAX_ZEICHEN:
        text = text[:MAX_ZEICHEN] + "\n… (gekürzt)"
    return text


class HaengerWaechter:
    """Meldet einen Stillstand des Threads, der ``puls()`` ruft, mit Aufrufstapel im Protokoll."""

    def __init__(self, datei: Path, schwelle_s: float = SCHWELLE_S, takt_s: float = 1.0):
        self._pfad = Path(datei)
        self._schwelle_s = float(schwelle_s)
        self._takt_s = float(takt_s)
        self._lock = threading.Lock()
        self._datei = None
        self._letzter_puls = time.monotonic()
        self._gemeldet = False      # Stapel dieses Stillstands steht schon im Protokoll
        self._ende = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------------ Ablauf

    def starten(self) -> bool:
        """Im Hauptthread aufrufen. Liefert False, wenn die Stapel-Datei nicht zu oeffnen ist."""
        try:
            self._pfad.parent.mkdir(parents=True, exist_ok=True)
            self._datei = open(self._pfad, "a+", encoding="utf-8", errors="replace")
        except OSError as e:
            logger.warning("Hänger-Wächter nicht gestartet: %s", type(e).__name__)
            return False
        # Rest aus dem vorigen Lauf: Das Programm wurde waehrend eines Stillstands beendet
        self._uebertragen("Im vorigen Lauf stand die Oberfläche still, bis das Programm beendet wurde. "
                          "Aufrufstapel aller Threads:")
        self._gemeldet = False
        self._letzter_puls = time.monotonic()
        self._scharf_stellen()
        self._ende.clear()
        self._thread = threading.Thread(target=self._wachen, name="haenger-waechter", daemon=True)
        self._thread.start()
        return True

    def stoppen(self) -> None:
        """Beendet den Waechter (beim Schliessen des Programms)."""
        self._ende.set()
        faulthandler.cancel_dump_traceback_later()
        thread, self._thread = self._thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        with self._lock:
            if self._datei is not None:
                try:
                    self._datei.close()
                except OSError:
                    pass
                self._datei = None

    def puls(self) -> None:
        """Lebenszeichen der Oberflaeche (``QTimer`` im Hauptthread)."""
        if self._datei is None:
            return
        jetzt = time.monotonic()
        dauer = jetzt - self._letzter_puls
        self._letzter_puls = jetzt
        self._uebertragen(self._text_steht())
        if self._gemeldet:
            self._gemeldet = False
            logger.warning("Oberfläche antwortet wieder nach %.0f s Stillstand.", dauer)
        self._scharf_stellen()

    # ------------------------------------------------------------------ intern

    def _text_steht(self) -> str:
        return (f"Oberfläche steht seit mindestens {self._schwelle_s:g} s still. "
                "Aufrufstapel aller Threads:")

    def _scharf_stellen(self) -> None:
        try:
            faulthandler.dump_traceback_later(self._schwelle_s, repeat=False, file=self._datei)
        except (OSError, ValueError, RuntimeError):
            pass

    def _wachen(self) -> None:
        while not self._ende.wait(self._takt_s):
            try:
                self._uebertragen(self._text_steht())
            except Exception:  # noqa: BLE001 - der Waechter darf das Programm nie stoeren
                logger.debug("Hänger-Wächter: Übertragen fehlgeschlagen", exc_info=True)

    def _uebertragen(self, einleitung: str) -> bool:
        """Was ``faulthandler`` in die Datei geschrieben hat, ins Protokoll holen und die Datei leeren."""
        with self._lock:
            datei = self._datei
            if datei is None:
                return False
            try:
                groesse = os.fstat(datei.fileno()).st_size
                if groesse == 0:
                    return False
                # faulthandler schreibt Zeile fuer Zeile: warten, bis die Datei eine Viertelsekunde
                # nicht mehr waechst (hoechstens 3 s), sonst kaeme nur der Anfang ins Protokoll
                ruhig = 0
                for _ in range(60):
                    time.sleep(0.05)
                    neu = os.fstat(datei.fileno()).st_size
                    ruhig = ruhig + 1 if neu == groesse else 0
                    groesse = neu
                    if ruhig >= 5:
                        break
                datei.seek(0)
                roh = datei.read()
                datei.seek(0)
                datei.truncate(0)
                datei.flush()
            except (OSError, ValueError):
                return False
            self._gemeldet = True
        logger.warning("%s\n%s", einleitung, stapel_aufbereiten(roh))
        return True


_waechter: Optional[HaengerWaechter] = None


def starten(app, log_ordner: Path, schwelle_s: float = SCHWELLE_S, puls_ms: int = PULS_MS) -> Optional[HaengerWaechter]:
    """Waechter fuer die Oberflaeche von ``app`` starten (einmal je Programmlauf, im Hauptthread)."""
    global _waechter
    from PyQt6.QtCore import QTimer

    if _waechter is not None:
        return _waechter
    waechter = HaengerWaechter(Path(log_ordner) / DATEINAME, schwelle_s=schwelle_s)
    if not waechter.starten():
        return None
    timer = QTimer(app)
    timer.setInterval(puls_ms)
    timer.timeout.connect(waechter.puls)
    timer.start()
    waechter._timer = timer  # haelt den Timer am Leben

    def _beenden():
        global _waechter
        timer.stop()
        waechter.stoppen()
        _waechter = None

    app.aboutToQuit.connect(_beenden)
    waechter.beenden = _beenden
    _waechter = waechter
    return waechter
