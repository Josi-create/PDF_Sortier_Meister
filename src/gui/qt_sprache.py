"""Qt-eigene Texte in der Sprache der Oberfläche (Issue #410).

Die Standardknöpfe von ``QMessageBox``, ``QDialogButtonBox`` und Co. („Yes“, „No“, „Cancel“,
„Save“ …), die Rechtsklick-Menüs der Eingabefelder und die Namen der Tasten in Tastenkürzeln
kommen nicht aus ``en.po``, sondern aus Qt selbst, und Qt spricht ohne Übersetzungsdatei Englisch.
Für eine deutsche Oberfläche wird deshalb beim Start ``qtbase_de.qm`` geladen, die PyQt6 mitbringt
(und PyInstaller mit ins Installationspaket legt). Englisch braucht nichts.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtCore import QCoreApplication, QLibraryInfo, QTranslator

from src.i18n import FALLBACK_LANGUAGE, current_language

logger = logging.getLogger("pdf_sortier_meister.qt_sprache")

_uebersetzer: QTranslator | None = None


def _ordner() -> list[str]:
    """Wo die ``.qm``-Dateien von Qt liegen können: laut Qt, sonst neben PyQt6."""
    ordner = [QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)]
    try:
        import PyQt6
        ordner.append(str(Path(PyQt6.__file__).resolve().parent / "Qt6" / "translations"))
    except Exception:  # pragma: no cover - PyQt6 ist hier immer da
        pass
    return [o for o in ordner if o]


def qt_texte_einrichten(app: QCoreApplication, sprache: str | None = None) -> bool:
    """Lässt Qt seine eigenen Texte in ``sprache`` (Standard: Sprache der Oberfläche) schreiben.

    Wirkt auf alle danach erzeugten Dialoge. Ein früher geladener Übersetzer wird ersetzt.

    Returns:
        ``True``, wenn Qt jetzt in der gewünschten Sprache beschriftet (Englisch: immer).
    """
    global _uebersetzer
    sprache = sprache or current_language()
    if _uebersetzer is not None:
        app.removeTranslator(_uebersetzer)
        _uebersetzer = None
    if sprache == FALLBACK_LANGUAGE:
        return True  # Qt ist von Haus aus englisch
    uebersetzer = QTranslator(app)
    for ordner in _ordner():
        if uebersetzer.load(f"qtbase_{sprache}", ordner):
            app.installTranslator(uebersetzer)
            _uebersetzer = uebersetzer
            return True
    logger.warning("Qt-Übersetzung qtbase_%s nicht gefunden; Standardknöpfe bleiben englisch", sprache)
    return False
