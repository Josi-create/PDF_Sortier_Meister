"""Suchtreffer verschieben, ohne vorhandene Namen zu ersetzen (#695)."""
from __future__ import annotations

import errno
import os
import shutil
from pathlib import Path

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QProgressDialog

from src.i18n import tr
from src.search.meldungen import melden


def dateipfade(treffer: list[dict]) -> list[Path]:
    # Eine Mail kann nur ein Ausschnitt einer Mailbox sein. Nie den Container verschieben.
    return list(dict.fromkeys(Path(os.path.abspath(d["datei"])) for d in treffer
                              if d.get("datei") and d.get("typ") != "mail"))


def verschiebe(alt: Path, neu: Path) -> None:
    """Kein Überschreiben, auch wenn zwischen Bestätigung und Ablage eine Datei hinzukommt."""
    if alt == neu:
        raise ValueError(tr("Bereits im Zielordner"))
    if not alt.is_file() or alt.is_symlink():
        raise ValueError(tr("Keine reguläre Datei"))
    try:
        if os.name == "nt":
            alt.rename(neu)  # Unter Windows scheitert rename bei belegtem Ziel.
            return
        os.link(alt, neu)
    except FileExistsError:
        raise ValueError(tr("Name im Zielordner bereits belegt")) from None
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.ENOTSUP, errno.EPERM):
            raise
        # Anderes Laufwerk oder keine Hardlinks. Ausschließlich das selbst
        # angelegte Ziel entfernen, falls Kopieren oder Löschen scheitert.
        with alt.open("rb") as quelle:
            vorher = os.fstat(quelle.fileno())
            ausgabe = neu.open("xb")
            try:
                with ausgabe:
                    shutil.copyfileobj(quelle, ausgabe)
                shutil.copystat(alt, neu)
                jetzt = alt.stat()
                if (not os.path.samestat(vorher, jetzt) or vorher.st_size != jetzt.st_size
                        or vorher.st_mtime_ns != jetzt.st_mtime_ns):
                    raise ValueError(tr("Datei wurde inzwischen geändert"))
            except Exception:
                neu.unlink()
                raise
    try:
        alt.unlink()
    except OSError:
        neu.unlink()
        raise


class TrefferUmzug(QThread):
    fortschritt = pyqtSignal(int)

    def __init__(self, index, pfade, ziel):
        super().__init__()
        self.index = index
        self.pfade = pfade
        self.ziel = ziel
        self.paare = []
        self.offen = []
        self.indexfehler = []

    def run(self):
        for i, alt in enumerate(self.pfade):
            if self.isInterruptionRequested():
                self.offen.extend(map(str, self.pfade[i:]))
                break
            neu = self.ziel / alt.name
            try:
                verschiebe(alt, neu)
            except (OSError, ValueError) as exc:
                self.offen.append(f"{alt} — {exc}")
            else:
                self.paare.append((alt, neu))
                try:
                    if not self.index.datei_verschoben(str(alt), str(neu)):
                        self.indexfehler.append(str(neu))
                except Exception as exc:
                    self.indexfehler.append(f"{neu} — {exc}")
                    melden("datei_verschoben", str(alt), str(neu), index=self.index)
            self.fortschritt.emit(i + 1)


def treffer_verschieben(view, treffer):
    titel = tr("Treffer verschieben")
    pfade = dateipfade(treffer)
    if not pfade:
        QMessageBox.information(view, titel, tr("Keine verschiebbaren Dateien ausgewählt."))
        return
    ziel = QFileDialog.getExistingDirectory(view, tr("Zielordner auswählen"))
    if not ziel:
        return
    frage = QMessageBox(view)
    frage.setWindowTitle(titel)
    frage.setTextFormat(Qt.TextFormat.PlainText)
    frage.setText(tr("{n} Datei(en) nach {ziel} verschieben?").format(n=len(pfade), ziel=ziel))
    frage.setInformativeText(tr("Mails bleiben im Postfach. Belegte Namen werden übersprungen."))
    frage.setDetailedText("\n".join(map(str, pfade)))
    frage.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    frage.setDefaultButton(QMessageBox.StandardButton.No)
    antwort = frage.exec()
    frage.deleteLater()
    if antwort != QMessageBox.StandardButton.Yes:
        return

    view._liste_leeren(hilfe=True)
    view._letzte_id = None
    lauf = TrefferUmzug(view.index, pfade, Path(ziel))
    dialog = QProgressDialog(titel, tr("Abbrechen"), 0, len(pfade), view)
    dialog.setAutoClose(False)
    dialog.setAutoReset(False)
    lauf.fortschritt.connect(dialog.setValue)
    lauf.finished.connect(dialog.accept)
    dialog.canceled.connect(lauf.requestInterruption)
    lauf.start()
    dialog.exec()
    lauf.wait()
    dialog.deleteLater()
    if lauf.paare:
        view.treffer_verschoben.emit(lauf.paare)
    view._suche_starten()

    bericht = QMessageBox(view)
    bericht.setWindowTitle(titel)
    bericht.setText(tr("Verschoben: {ok} · Ausstehend: {offen} · Index prüfen: {fehler}").format(
        ok=len(lauf.paare), offen=len(lauf.offen), fehler=len(lauf.indexfehler)))
    bericht.setDetailedText("\n".join([
        tr("Verschoben"), *(f"{a} → {b}" for a, b in lauf.paare),
        tr("Ausstehend"), *lauf.offen, tr("Index prüfen"), *lauf.indexfehler,
    ]))
    bericht.exec()
    bericht.deleteLater()
