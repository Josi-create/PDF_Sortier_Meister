"""
"Feld für alle setzen …" (Issue #602): Steuerjahr, Kategorie, Schlagwort oder Standort des
Originals für viele markierte Dokumente auf einmal - aus der Ordneransicht und dem Reiter "Suche".

Der Dialog fragt Feld und Wert ab und nennt die Anzahl; dann schreibt :func:`ausfuehren`
in die PDFs und meldet dem Suchindex, Strg+Z (:func:`rueckgaengig`) stellt die alten Werte
wieder her. Die Arbeit an den Dateien macht :mod:`src.core.feld_fuer_alle`.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QMessageBox,
    QVBoxLayout,
)

from src.core import feld_fuer_alle as kern
from src.core import schlagwoerter as schlagwort_regeln
from src.core import standort_original
from src.core.pdf_metadata import ist_pdf
from src.i18n import tr
from src.utils.netzpfad import existiert

UNDO_TYP = "feld_fuer_alle"


def feld_namen() -> dict[str, str]:
    """Anzeigenamen der Felder (in der Reihenfolge der Auswahl)."""
    return {
        kern.STEUERJAHR: tr("Steuerjahr"),
        kern.KATEGORIE: tr("Kategorie"),
        kern.SCHLAGWORT: tr("Schlagwort hinzufügen"),
        kern.STANDORT: tr("Standort des Originals"),
    }


def _hinweise() -> dict[str, str]:
    return {
        kern.STEUERJAHR: tr("Ein Steuerjahr, das schon im Dokument steht, wird ersetzt."),
        kern.KATEGORIE: tr("Eine Kategorie, die schon im Dokument steht, wird ersetzt."),
        kern.SCHLAGWORT: tr("Vorhandene Schlagwörter bleiben, das neue kommt dazu. "
                            "Mehrere mit Komma trennen."),
        kern.STANDORT: tr("Wo das Papier-Original liegt, z. B. „Ordner 7, Keller“. "
                          "Ein vorhandener Standort wird ersetzt."),
    }


class FeldFuerAlleDialog(QDialog):
    """Feld und Wert wählen; der Knopf nennt die Zahl der Dokumente."""

    def __init__(self, parent, anzahl: int, andere: int, auswahl: dict[str, list[str]]):
        super().__init__(parent)
        self.setWindowTitle(tr("Feld für alle setzen"))
        self._anzahl = anzahl
        self._auswahl = auswahl
        lay = QVBoxLayout(self)

        kopf = QLabel(tr("Gilt für {anzahl} markierte PDFs.").format(anzahl=anzahl))
        kopf.setWordWrap(True)
        lay.addWidget(kopf)
        if andere:
            rest = QLabel(tr("{anzahl} andere markierte Dateien (Word, Excel, Bilder, Mails) bleiben "
                             "unverändert: Nur PDFs tragen diese Angaben.").format(anzahl=andere))
            rest.setWordWrap(True)
            lay.addWidget(rest)

        form = QFormLayout()
        self.feld_combo = QComboBox()
        for feld, name in feld_namen().items():
            self.feld_combo.addItem(name, feld)
        form.addRow(tr("Feld:"), self.feld_combo)
        self.wert_combo = QComboBox()
        self.wert_combo.setEditable(True)
        self.wert_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.wert_combo.setMinimumWidth(260)
        form.addRow(tr("Wert:"), self.wert_combo)
        lay.addLayout(form)

        self.hinweis_label = QLabel()
        self.hinweis_label.setWordWrap(True)
        lay.addWidget(self.hinweis_label)

        self.knoepfe = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.ok_knopf = self.knoepfe.button(QDialogButtonBox.StandardButton.Ok)
        self.ok_knopf.setText(tr("Für {anzahl} Dokumente setzen").format(anzahl=anzahl))
        self.knoepfe.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Abbrechen"))
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)
        lay.addWidget(self.knoepfe)

        self.feld_combo.currentIndexChanged.connect(self._feld_gewechselt)
        self.wert_combo.editTextChanged.connect(self._pruefen)
        self._feld_gewechselt()

    def feld(self) -> str:
        return self.feld_combo.currentData()

    def wert(self) -> str:
        return kern.wert_saeubern(self.feld(), self.wert_combo.currentText())

    def _feld_gewechselt(self) -> None:
        feld = self.feld()
        self.wert_combo.blockSignals(True)
        self.wert_combo.clear()
        self.wert_combo.addItems(self._auswahl.get(feld) or [])
        self.wert_combo.setEditText(str(date.today().year - 1) if feld == kern.STEUERJAHR else "")
        self.wert_combo.blockSignals(False)
        self.hinweis_label.setText(_hinweise()[feld])
        self._pruefen()
        self.wert_combo.setFocus()

    def _pruefen(self, *_args) -> None:
        self.ok_knopf.setEnabled(bool(self.wert()))


def fragen(parent, anzahl: int, andere: int, auswahl: dict[str, list[str]]) -> Optional[tuple[str, str]]:
    """Dialog zeigen; liefert (Feld, gesäuberter Wert) oder None (abgebrochen). Tests ersetzen das."""
    dlg = FeldFuerAlleDialog(parent, anzahl, andere, auswahl)
    if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.wert():
        return None
    return dlg.feld(), dlg.wert()


def _auswahllisten(main) -> dict[str, list[str]]:
    """Vorschläge je Feld: Jahre, bekannte Kategorien, benutzte Schlagwörter, letzte Standorte."""
    from src.core.metadata_choices import RECENT_CATEGORIES_KEY, category_choices

    jahr = date.today().year
    listen: dict[str, list[str]] = {kern.STEUERJAHR: [str(j) for j in range(jahr, jahr - 6, -1)]}
    try:
        top = main.db.get_top_kategorien(10)
    except Exception:  # noqa: BLE001 - nur Vorschläge
        top = []
    try:
        zuletzt = list(main.config.get(RECENT_CATEGORIES_KEY, []) or [])
    except Exception:  # noqa: BLE001
        zuletzt = []
    listen[kern.KATEGORIE] = category_choices(zuletzt, top, limit=20)
    listen[kern.SCHLAGWORT] = schlagwort_regeln.benutzte()
    listen[kern.STANDORT] = standort_original.liste(main.config)
    return listen


def beschreibung(feld: str, wert: str, anzahl: int) -> str:
    """Text für den Rückgängig-Eintrag und die Statuszeile."""
    if feld == kern.SCHLAGWORT:
        return tr("Schlagwort „{wert}“ zu {anzahl} Dokumenten hinzugefügt").format(wert=wert, anzahl=anzahl)
    name = {kern.STEUERJAHR: tr("Steuerjahr"), kern.KATEGORIE: tr("Kategorie"),
            kern.STANDORT: tr("Standort des Originals")}[feld]
    return tr("{feld} „{wert}“ für {anzahl} Dokumente gesetzt").format(feld=name, wert=wert, anzahl=anzahl)


def ausfuehren(main, pfade) -> None:
    """Rückfrage, dann das Feld in alle markierten PDFs schreiben (Strg+Z macht es rückgängig)."""
    pfade = list(dict.fromkeys(Path(p) for p in pfade or []))
    pdfs = [p for p in pfade if ist_pdf(p) and existiert(p)]
    if not pdfs:
        main.statusbar.showMessage(tr("Unter den markierten Dateien ist keine PDF."), 5000)
        return
    antwort = fragen(main, len(pdfs), len(pfade) - len(pdfs), _auswahllisten(main))
    if antwort is None:
        return
    feld, wert = antwort
    main._wait_for_metadata_writes(pdfs)

    aenderungen: list[tuple[Path, Optional[str]]] = []
    unveraendert = 0
    fehler: list[str] = []
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        for pfad in pdfs:
            erg = kern.setzen(pfad, feld, wert)
            if erg.status == "gesetzt":
                aenderungen.append((pfad, erg.alt))
                _nachziehen(main, pfad, feld, erg.index_felder)
            elif erg.status == "unveraendert":
                unveraendert += 1
            else:
                fehler.append(pfad.name)
    finally:
        QApplication.restoreOverrideCursor()

    _wert_merken(main, feld, wert)
    if aenderungen:
        text = beschreibung(feld, wert, len(aenderungen))
        main._push_undo({"type": UNDO_TYP, "feld": feld, "wert": wert, "aenderungen": aenderungen,
                         "description": text})
        meldung = tr("{text} (Ctrl+Z macht es rückgängig)").format(text=text)
    else:
        meldung = tr("Nichts geändert.")
    if unveraendert:
        meldung += " " + tr("{anzahl} hatten den Wert schon.").format(anzahl=unveraendert)
    main.statusbar.showMessage(meldung, 8000)
    if fehler:
        QMessageBox.warning(main, tr("Feld für alle setzen"),
                            tr("In diese Dateien konnte nichts geschrieben werden (geöffnet, schreibgeschützt "
                               "oder beschädigt):\n\n{namen}").format(namen="\n".join(fehler)))


def rueckgaengig(main, entry: dict) -> None:
    """Strg+Z: die Werte von vorher in jede Datei zurückschreiben, die noch am selben Ort liegt."""
    main._undo_stack.pop()
    main._update_undo_ui()
    feld = entry["feld"]
    pfade = [p for p, _ in entry["aenderungen"]]
    main._wait_for_metadata_writes(pfade)
    fehlt: list[str] = []
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        for pfad, alt in entry["aenderungen"]:
            erg = kern.zuruecksetzen(pfad, feld, alt)
            if erg.status == "gesetzt":
                _nachziehen(main, Path(pfad), feld, erg.index_felder)
            else:
                fehlt.append(Path(pfad).name)
    finally:
        QApplication.restoreOverrideCursor()
    main.statusbar.showMessage(tr("Rückgängig: {description}").format(description=entry["description"]), 5000)
    if fehlt:
        QMessageBox.warning(main, tr("Rückgängig machen"),
                            tr("Diese Dateien wurden nicht zurückgesetzt (verschoben, umbenannt oder "
                               "gesperrt):\n\n{namen}").format(namen="\n".join(fehlt)))


def _nachziehen(main, pfad: Path, feld: str, index_felder: dict) -> None:
    """Suchindex, Detail-Panel und Trefferkarten auf den neuen Stand bringen."""
    if index_felder:
        try:
            main.db.set_document_metadata(str(pfad), index_felder, sofort=False)
        except Exception as e:  # noqa: BLE001 - der Index ist Zusatz, nie Blocker
            print(f"Suchindex: Metadaten nicht gemeldet: {e}")
    spalte = kern.INDEX_FELD[feld]
    panel = getattr(main, "detail_panel", None)
    if panel is not None and panel.get_current_pdf() == pfad and not panel.has_user_edits():
        if spalte in (index_felder.get("_leeren") or ()):
            panel.feld_leeren(_PANEL_FELD[feld])
        panel.load_metadata_from_pdf(pfad)
    suche = getattr(main, "search_view", None)
    if suche is not None:
        suche.metadaten_aktualisieren(pfad, {spalte: index_felder.get(spalte) or None})


# Schluessel der Felder im Detail-Panel
_PANEL_FELD = {kern.STEUERJAHR: "steuerjahr", kern.KATEGORIE: "subject", kern.SCHLAGWORT: "schlagwoerter",
               kern.STANDORT: "standort"}


def _wert_merken(main, feld: str, wert: str) -> None:
    """Kategorie und Standort nach vorn in die Vorschlagslisten (wie im Detail-Panel)."""
    try:
        if feld == kern.KATEGORIE:
            from src.core.metadata_choices import RECENT_CATEGORIES_KEY, remember_category
            main.config.set(RECENT_CATEGORIES_KEY, remember_category(main.config.get(RECENT_CATEGORIES_KEY, []), wert))
        elif feld == kern.STANDORT:
            standort_original.merken(main.config, wert)
    except Exception:  # noqa: BLE001 - Komfort, kein Muss
        pass
