"""Ordnerweise nur die PDF-Dateinamen bearbeiten, ohne den Scan-Ordner zu wechseln (#600)."""

from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread

from PyQt6.QtCore import Qt, QTimer, QStringListModel
from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QProgressBar, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from src.core.erechnung import metadaten_lesen
from src.core.filename_placeholders import render_with_values
from src.core.metadata_choices import RECENT_CATEGORIES_KEY, category_choices
from src.core.pdf_analyzer import PDFAnalyzer
from src.core.pdf_cache import PDFAnalysisResult, PDFAnalysisWorker
from src.gui.mausrad_schutz import mausrad_schuetzen
from src.gui.stapel_ablage import erkanntes_datum
from src.i18n import tr
from src.utils.filename_sanitizer import sanitize_filename


def _stand(pfad):
    info = pfad.stat()
    return info.st_ino, info.st_size, info.st_mtime_ns


def _lesen(dateien, ausgabe, stopp):
    """Lokal lesen. Der normale Scanordner-Cache würde ggf. neue KI-Anfragen auslösen."""
    for i, pfad in enumerate(dateien):
        # Keine langen OCR-Texte für den ganzen Ordner im Speicher sammeln.
        while ausgabe.qsize() >= 8 and not stopp.is_set():
            stopp.wait(0.05)
        if stopp.is_set():
            return
        ausgabe.put((i, None))
        try:
            stand = _stand(pfad)
            with PDFAnalyzer(pfad) as pdf:
                pdf.ocr_frist_s = PDFAnalysisWorker.OCR_FRIST_S
                pdf.ocr_abbrechen = stopp.is_set
                analyse = PDFAnalysisResult(
                    pdf_path=pfad, extracted_text=pdf.extract_text(),
                    keywords=pdf.extract_keywords(), dates=pdf.extract_dates(),
                )
                firma = pdf._extract_company_name(analyse.extracted_text)
            ausgabe.put((i, (stand, analyse, metadaten_lesen(pfad), firma)))
        except Exception as fehler:  # einzelne defekte PDF auslassen
            ausgabe.put((i, fehler))


def verzeichnis_umbenennen(fenster):
    ordner = QFileDialog.getExistingDirectory(
        fenster, tr("Verzeichnis umbenennen"), str(fenster.file_manager.scan_folder or ""))
    if not ordner:
        return
    try:
        dateien = sorted((p for p in Path(ordner).iterdir()
                          if p.suffix.lower() == ".pdf" and p.is_file() and not p.is_symlink()),
                         key=lambda p: p.name.casefold())
    except OSError as fehler:
        QMessageBox.warning(fenster, tr("Verzeichnis umbenennen"), str(fehler))
        return
    if not dateien:
        QMessageBox.information(fenster, tr("Verzeichnis umbenennen"), tr("Keine PDFs gefunden."))
        return
    dialog = VerzeichnisDialog(fenster, dateien)
    dialog.exec()
    dialog.deleteLater()


class VerzeichnisDialog(QDialog):
    def __init__(self, fenster, dateien):
        super().__init__(fenster)
        self.fenster = fenster
        self.dateien = dateien
        self.stand = {}
        self.setWindowTitle(tr("Verzeichnis umbenennen"))
        self.resize(960, 520)
        layout = QVBoxLayout(self)
        ordner = QLabel(str(dateien[0].parent))
        ordner.setTextFormat(Qt.TextFormat.PlainText)
        ordner.setWordWrap(True)
        layout.addWidget(ordner)
        hinweis = QLabel(tr("Nur angehakte PDFs werden umbenannt. Kategorie und Korrespondent ändern den "
                            "Namensvorschlag. Die PDF-Inhalte bleiben unverändert."))
        hinweis.setWordWrap(True)
        layout.addWidget(hinweis)
        self.tabelle = t = QTableWidget(len(dateien), 5)
        t.setHorizontalHeaderLabels([tr("Alter Name"), tr("Analyse"), tr("Kategorie"),
                                     tr("Korrespondent"), tr("Neuer Dateiname")])
        t.verticalHeader().setDefaultSectionSize(max(36, QComboBox().sizeHint().height() + 6))
        for spalte, breite in enumerate([190, 105, 150, 170]):
            t.setColumnWidth(spalte, breite)
        t.horizontalHeader().setMinimumSectionSize(90)
        t.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        for i, pfad in enumerate(dateien):
            alt = QTableWidgetItem(pfad.name)
            alt.setToolTip(pfad.name)
            alt.setFlags(Qt.ItemFlag.NoItemFlags)
            t.setItem(i, 0, alt)
            balken = QProgressBar()
            balken.setValue(0)
            t.setCellWidget(i, 1, balken)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(t)
        knoepfe = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.ok = knoepfe.addButton(tr("Umbenennen"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok.setEnabled(False)
        knoepfe.accepted.connect(self.uebernehmen)
        knoepfe.rejected.connect(self.reject)
        layout.addWidget(knoepfe)

        self.rechner = fenster._stapel_rechner()
        self.muster = self.rechner._config_pattern() or "{datum}_{kategorie}_{kontakt}_{betreff}"
        self.kategorien = QStringListModel(category_choices(
            fenster.config.get(RECENT_CATEGORIES_KEY, []), fenster.detail_panel._top_kategorien), self)
        self.kontakte = QStringListModel(fenster.detail_panel.korrespondenten, self)
        self.ausgabe = Queue()
        self.stopp = Event()
        self.fertig = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._anzeigen)
        self.finished.connect(lambda: self.stopp.set())
        self.finished.connect(self.timer.stop)
        self.timer.start(15)
        Thread(target=_lesen, args=(dateien, self.ausgabe, self.stopp), daemon=True).start()

    def _anzeigen(self):
        try:
            i, daten = self.ausgabe.get_nowait()
        except Empty:
            return
        balken = self.tabelle.cellWidget(i, 1)
        if daten is None:
            balken.setRange(0, 0)
            return
        balken.setRange(0, 100)
        balken.setValue(100)
        try:
            if isinstance(daten, Exception):
                raise daten
            self._zeile(i, *daten)
        except Exception as fehler:
            balken.setFormat(tr("Fehler"))
            balken.setToolTip(str(fehler))
        self.fertig += 1
        if self.fertig == len(self.dateien):
            self.timer.stop()
            self.ok.setEnabled(bool(self.stand))

    def _auswahl(self, i, spalte, modell, wert):
        feld = QComboBox()
        feld.setEditable(True)
        feld.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        mausrad_schuetzen(feld)
        feld.setModel(modell)
        feld.setEditText(wert)
        self.tabelle.setCellWidget(i, spalte, feld)
        return feld

    def _zeile(self, i, stand, analyse, metadaten, firma):
        pfad = self.dateien[i]
        r = self.rechner
        r.clear()
        r.set_pdf(pdf_path=pfad, suggestions=self.fenster._namens_vorschlaege(pfad, analyse),
                  extracted_text=analyse.extracted_text, keywords=analyse.keywords,
                  detected_date=erkanntes_datum(analyse.dates))
        r._on_pdf_metadata_read(pfad, *metadaten)
        werte = r._pattern_values()
        # Dieselben lokalen Hilfswerte wie beim Einzelvorschlag (#632).
        if analyse.keywords:
            werte.setdefault("kategorie", analyse.keywords[0].capitalize())
        if firma:
            werte.setdefault("kontakt", firma)
        rueckfall = r.get_new_name() or pfad.name
        art = self._auswahl(i, 2, self.kategorien, werte.get("kategorie", ""))
        kontakt = self._auswahl(i, 3, self.kontakte, werte.get("kontakt", ""))
        name = QLineEdit()
        self.tabelle.setCellWidget(i, 4, name)

        def aktualisieren():
            werte.update(kategorie=art.currentText().strip(), kontakt=kontakt.currentText().strip())
            if not werte.get("betreff"):
                werte["text"] = " ".join((werte["kategorie"], werte["kontakt"])).strip()
            name.setText(render_with_values(self.muster, werte) or rueckfall)
            name.home(False)

        art.currentTextChanged.connect(aktualisieren)
        kontakt.currentTextChanged.connect(aktualisieren)
        aktualisieren()
        alt = self.tabelle.item(i, 0)
        alt.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
        alt.setCheckState(Qt.CheckState.Checked)
        self.stand[pfad] = stand

    def uebernehmen(self):
        plan = []
        try:
            belegt = {p.name.casefold() for p in self.dateien[0].parent.iterdir()}
        except OSError as fehler:
            QMessageBox.warning(self, self.windowTitle(), str(fehler))
            return
        zaehler = {}
        for i, pfad in enumerate(self.dateien):
            if self.tabelle.item(i, 0).checkState() != Qt.CheckState.Checked:
                continue
            feld = self.tabelle.cellWidget(i, 4)
            if feld.text().strip() == pfad.name:
                continue
            name = sanitize_filename(feld.text().strip())
            if not name:
                self.tabelle.scrollToItem(self.tabelle.item(i, 0))
                feld.setFocus()
                QMessageBox.warning(self, self.windowTitle(), tr("Bitte einen Dateinamen eingeben."))
                return
            # Auch alte Namen reservieren, damit Strg+Z keine Umbenennungsketten auflösen muss.
            if name.casefold() == pfad.name.casefold():
                continue
            ziel = name
            key = name.casefold()
            while ziel.casefold() in belegt:
                zaehler[key] = zaehler.get(key, 0) + 1
                ziel = f"{Path(name).stem} ({zaehler[key]}).pdf"
            belegt.add(ziel.casefold())
            feld.setText(ziel)
            plan.append((pfad, ziel))

        if not plan:
            QMessageBox.information(self, self.windowTitle(), tr("Keine Änderungen."))
            return
        frage = tr("Übernehmen? {anzahl} PDFs werden umbenannt.").format(anzahl=len(plan))
        if QMessageBox.question(self, self.windowTitle(), frage) != QMessageBox.StandardButton.Yes:
            return
        self._ausfuehren(plan)
        self.accept()

    def _ausfuehren(self, plan):
        f = self.fenster
        f._wait_for_metadata_writes([pfad for pfad, _ in plan])
        paare = []
        fehler = []
        for pfad, name in plan:
            try:
                if pfad.is_symlink() or _stand(pfad) != self.stand[pfad]:
                    raise OSError(tr("Die Datei hat sich seit der Analyse geändert."))
                neu = f.file_manager.rename_file(pfad, name)
                paare.append((pfad, neu))
                f.pdf_cache.migrate_cache_entry(pfad, neu)
                f._update_pdf_widget_path(pfad, neu)
                if f.detail_panel.get_current_pdf() == pfad:
                    f.detail_panel._current_pdf = neu
                    f.detail_panel.header_setzen(neu)
            except Exception as ex:
                fehler.append(f"{pfad.name}: {ex}")
        if paare:
            text = tr("{anzahl} PDFs umbenannt").format(anzahl=len(paare))
            f._push_undo({"type": "renames", "moves": paare, "description": text})
            f.korrespondenten_view.pfade_aktualisieren(paare)
            f.statusbar.showMessage(text, 5000)
        if fehler:
            QMessageBox.warning(self, tr("Teilweise fehlgeschlagen"), "\n".join(fehler))
