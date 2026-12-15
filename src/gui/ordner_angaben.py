"""
"Angaben aus Ordnernamen übernehmen…" (Issue #611): Rechtsklick auf einen Ordner.

Eine Übersicht zeigt je Ordner das erkannte Steuerjahr, Kategorie oder Korrespondent und die Zahl
der PDFs; jede Zeile lässt sich ändern oder abwählen. Erst "Übernehmen" schreibt, im Hintergrund
mit Fortschritt und "Abbrechen"; ein Strg+Z nimmt alles zurück. Erkennen und Schreiben stecken in
:mod:`src.core.ordner_angaben`.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from src.core import feld_fuer_alle as felder
from src.core import ordner_angaben as kern
from src.gui.mausrad_schutz import mausrad_schuetzen
from src.i18n import tr
from src.utils.netzpfad import ist_ordner

UNDO_TYP = "ordner_angaben"
_SP_ORDNER, _SP_PDFS, _SP_JAHR, _SP_ART, _SP_NAME = range(5)
_FEHLER_HOECHSTENS = 15  # so viele Dateinamen nennt eine Meldung

# Schluessel der Felder im Detail-Panel
_PANEL_FELD = {felder.STEUERJAHR: "steuerjahr", felder.KATEGORIE: "subject", felder.KORRESPONDENT: "korrespondent"}


def _titel() -> str:
    return tr("Angaben aus Ordnernamen übernehmen")


class OrdnerAngabenDialog(QDialog):
    """Übersicht der Ordner; :meth:`auftraege` liefert danach (PDF, {Feld: Wert}) der angehakten Zeilen."""

    def __init__(self, parent, zeilen: list[kern.Zeile]):
        super().__init__(parent)
        self.setWindowTitle(_titel())
        self._zeilen = zeilen
        self._combos: list[QComboBox] = []
        lay = QVBoxLayout(self)

        kopf = QLabel(tr(
            "Diese Angaben stecken in den Ordnernamen. Sie werden an den PDFs im jeweiligen Ordner notiert, "
            "aber nur dort, wo noch nichts steht: Vorhandene Angaben bleiben. Bei E-Rechnungen stehen sie nur "
            "im Suchindex, die Datei bleibt unverändert. Steuerjahr, Art und Name lassen sich in der Liste ändern."))
        kopf.setWordWrap(True)
        lay.addWidget(kopf)

        self.alle_check = QCheckBox(tr("Alle auswählen"))
        self.alle_check.setTristate(True)
        self.alle_check.clicked.connect(self._alle_geklickt)
        lay.addWidget(self.alle_check)

        self.tabelle = QTableWidget(len(zeilen), 5)
        self.tabelle.setHorizontalHeaderLabels(
            [tr("Ordner"), tr("PDFs"), tr("Steuerjahr"), tr("Art"), tr("Kategorie / Korrespondent")])
        self.tabelle.verticalHeader().hide()
        self.tabelle.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabelle.setEditTriggers(QAbstractItemView.EditTrigger.AllEditTriggers)  # ein Klick genügt
        for i, zeile in enumerate(zeilen):
            self._zeile_bauen(i, zeile)
        mausrad_schuetzen(self.tabelle)
        kopfzeile = self.tabelle.horizontalHeader()
        self.tabelle.resizeColumnsToContents()
        self.tabelle.setColumnWidth(_SP_ORDNER, min(self.tabelle.columnWidth(_SP_ORDNER) + 16, 380))
        self.tabelle.setColumnWidth(_SP_ART, max(self.tabelle.columnWidth(_SP_ART), 140))
        kopfzeile.setSectionResizeMode(_SP_NAME, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.tabelle)

        self.hinweis = QLabel()
        self.hinweis.setWordWrap(True)
        lay.addWidget(self.hinweis)

        knoepfe = QDialogButtonBox()
        self.ja_knopf = knoepfe.addButton("", QDialogButtonBox.ButtonRole.AcceptRole)
        knoepfe.addButton(tr("Abbrechen"), QDialogButtonBox.ButtonRole.RejectRole)
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        lay.addWidget(knoepfe)

        self.tabelle.itemChanged.connect(self._zelle_geaendert)
        self._stand_zeigen()
        self.resize(900, min(640, 260 + 32 * max(len(zeilen), 3)))

    def _zeile_bauen(self, i: int, zeile: kern.Zeile) -> None:
        fest = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        name = zeile.namen.get(zeile.art, "")
        ordner = QTableWidgetItem(zeile.anzeige)
        ordner.setFlags(fest | Qt.ItemFlag.ItemIsUserCheckable)
        # ohne erkannte Angabe gibt es nichts zu tun, bis der Nutzer etwas einträgt
        ordner.setCheckState(Qt.CheckState.Checked if zeile.jahr or name else Qt.CheckState.Unchecked)
        ordner.setToolTip(str(zeile.ordner))
        self.tabelle.setItem(i, _SP_ORDNER, ordner)
        anzahl = QTableWidgetItem(str(len(zeile.pdfs)))
        anzahl.setFlags(fest)
        anzahl.setTextAlignment(int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter))
        self.tabelle.setItem(i, _SP_PDFS, anzahl)
        self.tabelle.setItem(i, _SP_JAHR, QTableWidgetItem(zeile.jahr))
        art = QComboBox()
        art.addItem(tr("Kategorie"), felder.KATEGORIE)
        art.addItem(tr("Korrespondent"), felder.KORRESPONDENT)
        art.setCurrentIndex(art.findData(zeile.art))
        art.currentIndexChanged.connect(lambda _i, z=i: self._art_gewechselt(z))
        self._combos.append(art)
        self.tabelle.setCellWidget(i, _SP_ART, art)
        self.tabelle.setItem(i, _SP_NAME, QTableWidgetItem(name))

    # ------------------------------------------------------------------ Eingaben

    def _text(self, i: int, spalte: int) -> str:
        return " ".join(self.tabelle.item(i, spalte).text().split())

    def art(self, i: int) -> str:
        return self._combos[i].currentData()

    def _art_gewechselt(self, i: int) -> None:
        """Den Vorschlag der anderen Art einsetzen, außer der Nutzer hat den Namen schon selbst geändert."""
        namen = self._zeilen[i].namen
        neu = self.art(i)
        andere = felder.KATEGORIE if neu == felder.KORRESPONDENT else felder.KORRESPONDENT
        if self._text(i, _SP_NAME) == namen.get(andere, ""):
            self.tabelle.blockSignals(True)  # eine abgewählte Zeile bleibt dabei abgewählt
            self.tabelle.item(i, _SP_NAME).setText(namen.get(neu, ""))
            self.tabelle.blockSignals(False)
            self.tabelle.viewport().update()
        self._stand_zeigen()

    def _zelle_geaendert(self, zelle: QTableWidgetItem) -> None:
        if zelle.column() in (_SP_JAHR, _SP_NAME) and zelle.text().strip():
            ordner = self.tabelle.item(zelle.row(), _SP_ORDNER)
            if ordner.checkState() != Qt.CheckState.Checked:
                ordner.setCheckState(Qt.CheckState.Checked)  # wer etwas einträgt, will es übernehmen
        self._stand_zeigen()

    def _alle_geklickt(self) -> None:
        an = self.alle_check.checkState() != Qt.CheckState.Unchecked
        self.tabelle.blockSignals(True)
        for i in range(len(self._zeilen)):
            self.tabelle.item(i, _SP_ORDNER).setCheckState(Qt.CheckState.Checked if an else Qt.CheckState.Unchecked)
        self.tabelle.blockSignals(False)
        self.tabelle.viewport().update()
        self._stand_zeigen()

    def _angehakt(self, i: int) -> bool:
        return self.tabelle.item(i, _SP_ORDNER).checkState() == Qt.CheckState.Checked

    def werte(self, i: int) -> dict[str, str]:
        """Gesäuberte Angaben der Zeile; leere fehlen."""
        roh = {felder.STEUERJAHR: self._text(i, _SP_JAHR), self.art(i): self._text(i, _SP_NAME)}
        return {feld: wert for feld, text in roh.items() if (wert := felder.wert_saeubern(feld, text))}

    def _ungueltig(self, i: int) -> bool:
        """Steht in der Zeile ein Text, der als Steuerjahr bzw. Kategorie nicht geht?"""
        eingetragen = bool(self._text(i, _SP_JAHR)) + bool(self._text(i, _SP_NAME))
        return len(self.werte(i)) < eingetragen

    def auftraege(self) -> list[tuple[Path, dict[str, str]]]:
        ergebnis = []
        for i, zeile in enumerate(self._zeilen):
            werte = self.werte(i) if self._angehakt(i) else {}
            if werte:
                ergebnis.extend((pdf, dict(werte)) for pdf in zeile.pdfs)
        return ergebnis

    def _stand_zeigen(self) -> None:
        """Knopf, Hinweis und "Alle auswählen" an die Liste anpassen."""
        angehakt = [i for i in range(len(self._zeilen)) if self._angehakt(i)]
        anzahl = sum(len(self._zeilen[i].pdfs) for i in angehakt if self.werte(i))
        ungueltig = next((i for i in angehakt if self._ungueltig(i)), None)
        self.ja_knopf.setText(tr("Übernehmen (1 PDF)") if anzahl == 1
                              else tr("Übernehmen ({anzahl} PDFs)").format(anzahl=anzahl))
        self.ja_knopf.setEnabled(anzahl > 0 and ungueltig is None)
        if ungueltig is not None:
            self.hinweis.setText(tr(
                "„{ordner}“: Das Steuerjahr braucht vier Ziffern (z. B. 2025), die Kategorie genau einen Namen."
            ).format(ordner=self._zeilen[ungueltig].anzeige))
        elif anzahl >= kern.HINWEIS_AB:
            self.hinweis.setText(tr(
                "Das sind {anzahl} PDFs: Das Schreiben dauert eine Weile und lässt sich abbrechen. Dateien, die "
                "nur in der Cloud liegen, werden dafür heruntergeladen.").format(anzahl=anzahl))
        else:
            self.hinweis.clear()
        self.hinweis.setVisible(bool(self.hinweis.text()))
        self.alle_check.setCheckState(
            Qt.CheckState.Checked if len(angehakt) == len(self._zeilen)
            else Qt.CheckState.PartiallyChecked if angehakt else Qt.CheckState.Unchecked)


def fragen(parent, zeilen: list[kern.Zeile]) -> Optional[list[tuple[Path, dict[str, str]]]]:
    """Übersicht zeigen; liefert die Aufträge oder None (abgebrochen). Tests ersetzen das."""
    dlg = OrdnerAngabenDialog(parent, zeilen)
    ja = dlg.exec() == QDialog.DialogCode.Accepted
    auftraege = dlg.auftraege() if ja else None
    dlg.deleteLater()
    return auftraege


# --------------------------------------------------------------------------- Ablauf im Hauptfenster

def _bekannte(main) -> dict[str, str]:
    from src.core.korrespondenten import owner_namen

    eintraege, namen = [], []
    try:
        eintraege = main.db.list_korrespondenten()
        namen = [*main.db.get_all_korrespondenten(), *main.db.get_distinct_korrespondenten()]
    except Exception as e:  # noqa: BLE001 - dann wird jeder Name als Kategorie vorgeschlagen
        print(f"Bekannte Korrespondenten nicht gelesen: {e}")
    return kern.bekannte_korrespondenten(eintraege, namen, owner_namen(main.config))


def _laeuft_schon(main) -> bool:
    if main._ordner_laeuft:
        main.statusbar.showMessage(tr("Es läuft schon ein Ordner-Vorgang"), 3000)
    return main._ordner_laeuft


def starten(main, ordner) -> None:
    """Menüeintrag: Ordner durchsehen (im Hintergrund), Übersicht zeigen, übernehmen."""
    ordner = Path(ordner)
    if _laeuft_schon(main):
        return
    if not ist_ordner(ordner):
        main.statusbar.showMessage(tr("Der Ordner ist nicht erreichbar."), 5000)
        return
    bekannte = _bekannte(main)
    main._ordner_job_starten(
        tr("Ordner „{name}“ wird durchgesehen …").format(name=ordner.name or str(ordner)),
        lambda _fortschritt, abbruch: kern.erkennen(ordner, bekannte, abbruch),
        lambda zeilen: _uebersicht(main, ordner, zeilen), fehler_titel=_titel())


def _uebersicht(main, ordner: Path, zeilen: Optional[list[kern.Zeile]]) -> None:
    if zeilen is None:  # abgebrochen
        return
    if not zeilen:
        main.statusbar.showMessage(tr("In diesem Ordner und seinen Unterordnern ist keine PDF."), 5000)
        return
    auftraege = fragen(main, zeilen)
    if not auftraege or _laeuft_schon(main):
        return
    _job(main, tr("Angaben werden übernommen …"), kern.uebernehmen, auftraege,
         lambda bilanz: _fertig(main, ordner, bilanz))


def _job(main, titel: str, aktion, auftraege, fertig) -> None:
    """``aktion`` (uebernehmen/zuruecknehmen) im Hintergrund; der Fortschritt sperrt das Fenster sofort."""
    from src.search.meldungen import meldungen

    def melden(pfad: Path, index_felder: dict, sofort: bool) -> bool:
        return main.db.set_document_metadata(str(pfad), index_felder, sofort=sofort)

    def arbeit(fortschritt, abbruch):
        main._wait_for_metadata_writes([pfad for pfad, _ in auftraege])
        return aktion(auftraege, melden, fortschritt, abbruch, meldungen.warten)

    main._ordner_job_starten(titel, arbeit, fertig, fehler_titel=_titel(), sofort=True)


def _fertig(main, ordner: Path, bilanz: kern.Bilanz) -> None:
    _ansicht_nachziehen(main, bilanz)
    anzahl = len(bilanz.geaendert)
    if anzahl:
        text = (tr("Angaben aus Ordnernamen an 1 Dokument notiert") if anzahl == 1
                else tr("Angaben aus Ordnernamen an {anzahl} Dokumenten notiert").format(anzahl=anzahl))
        main._push_undo({"type": UNDO_TYP, "ordner": ordner, "aenderungen": bilanz.geaendert, "description": text})
        meldung = tr("{text} (Ctrl+Z macht es rückgängig)").format(text=text)
    else:
        meldung = tr("Nichts geändert.")
    if bilanz.unveraendert:
        meldung += " " + tr("{anzahl} hatten schon Angaben und bleiben, wie sie sind.").format(
            anzahl=bilanz.unveraendert)
    if bilanz.offen:
        meldung += " " + tr("Abgebrochen: {anzahl} Dateien nicht bearbeitet.").format(anzahl=len(bilanz.offen))
    main.statusbar.showMessage(meldung, 10000)
    if bilanz.fehler:
        QMessageBox.warning(main, _titel(), tr(
            "Bei {anzahl} Dateien ließ sich nichts notieren (geöffnet, schreibgeschützt oder beschädigt). "
            "Sie sind unverändert:\n\n{namen}").format(anzahl=len(bilanz.fehler), namen=_namen(bilanz.fehler, ordner)))


def rueckgaengig(main, entry: dict) -> None:
    """Strg+Z: die gefüllten Felder wieder leeren; was nicht geht, bleibt für ein weiteres Strg+Z stehen."""
    if _laeuft_schon(main):
        return
    main._undo_stack.pop()
    main._update_undo_ui()
    _job(main, tr("Angaben werden zurückgenommen …"), kern.zuruecknehmen, entry["aenderungen"],
         lambda bilanz: _zurueckgenommen(main, entry, bilanz))


def _zurueckgenommen(main, entry: dict, bilanz: kern.Bilanz) -> None:
    _ansicht_nachziehen(main, bilanz)
    # Verschobene oder gelöschte Dateien findet auch ein zweiter Versuch nicht; gesperrte schon
    rest = [a for a in bilanz.fehler if os.path.isfile(a[0])] + bilanz.offen
    if rest:
        main._push_undo({**entry, "aenderungen": rest})
    meldung = tr("Rückgängig: {description}").format(description=entry["description"])
    if bilanz.offen:
        meldung += " " + tr("Abgebrochen: {anzahl} Dateien nicht bearbeitet.").format(anzahl=len(bilanz.offen))
    main.statusbar.showMessage(meldung, 8000)
    if bilanz.fehler:
        QMessageBox.warning(main, tr("Rückgängig machen"), tr(
            "Diese Dateien wurden nicht zurückgesetzt (verschoben, umbenannt oder "
            "gesperrt):\n\n{namen}").format(namen=_namen(bilanz.fehler, entry["ordner"])))


def _namen(dateien, ordner: Path) -> str:
    namen = [kern.kurzname(pfad, ordner) for pfad, _ in dateien[:_FEHLER_HOECHSTENS]]
    return "\n".join(namen) + ("\n…" if len(dateien) > _FEHLER_HOECHSTENS else "")


def _ansicht_nachziehen(main, bilanz: kern.Bilanz) -> None:
    """Detail-Panel und sichtbare Trefferkarten auf den neuen Stand bringen (der Index ist schon gemeldet)."""
    panel = getattr(main, "detail_panel", None)
    aktuell = panel.get_current_pdf() if panel is not None else None
    if aktuell in bilanz.index_felder and not panel.has_user_edits():
        for spalte in bilanz.index_felder[aktuell].get("_leeren") or ():
            panel.feld_leeren(_PANEL_FELD[spalte])
        panel.load_metadata_from_pdf(aktuell)
    suche = getattr(main, "search_view", None)
    karten = suche.karten() if suche is not None else []
    if not karten:
        return

    def norm(pfad) -> str:
        return os.path.normcase(os.path.normpath(str(pfad)))

    sichtbar = {norm(k.dok.get("datei")) for k in karten if k.dok.get("datei")}
    for pfad, index_felder in bilanz.index_felder.items():
        if norm(pfad) in sichtbar:
            neu = {k: v for k, v in index_felder.items() if k != "_leeren"}
            neu.update({spalte: None for spalte in index_felder.get("_leeren") or ()})
            suche.metadaten_aktualisieren(pfad, neu)
