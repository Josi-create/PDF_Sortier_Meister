"""Lokaler Verlauf erfolgreicher Papierkorb-Aktionen (#694)."""
import logging
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from src.utils.config import get_config


def _kennung(pfad: Path) -> str:
    # Papierkorb-Namen können nach dem Leeren neu vergeben werden.
    info = pfad.lstat()
    return f"{info.st_dev}:{info.st_ino}:{info.st_ctime_ns}" if info.st_ino else ""


def vermerken(original: Path, ziel: Path | None) -> None:
    """Ein Protokollfehler darf das bereits erfolgte Verschieben nicht zurücknehmen."""
    zeit = time.time()
    kennung = ""
    if ziel:
        try:
            kennung = _kennung(ziel)
        except OSError:
            pass
    try:
        ordner = get_config().data_dir
        ordner.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(ordner / "papierkorb.db")) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS verlauf "
                       "(zeit REAL, original TEXT, ziel TEXT, kennung TEXT)")
            db.execute("INSERT INTO verlauf VALUES (?, ?, ?, ?)",
                       (zeit, str(original.absolute()), str(ziel) if ziel else "", kennung))
    except (OSError, sqlite3.Error, UnicodeError):
        logging.exception("Papierkorb-Verlauf konnte nicht gespeichert werden")


def eintraege(tage: int):
    """Neueste zuerst, 0 bedeutet alle. Nur Protokolldaten lesen."""
    datei = get_config().data_dir / "papierkorb.db"
    if not datei.exists():
        return []
    seit = time.time() - tage * 86400 if tage else 0
    with closing(sqlite3.connect(datei)) as db:
        return db.execute("SELECT zeit, original, ziel, kennung FROM verlauf "
                          "WHERE zeit >= ? ORDER BY zeit DESC, rowid DESC", (seit,)).fetchall()


def vorhanden(ziel: str, kennung: str) -> bool | None:
    if not ziel or not kennung:
        return None
    try:
        aktuell = _kennung(Path(ziel))
    except FileNotFoundError:
        return False
    except OSError:
        return None
    return aktuell == kennung if aktuell else None
