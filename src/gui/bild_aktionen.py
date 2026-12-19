"""Hauptfenster-Teil fuer Bilder und das Wegraeumen von Originalen (Issues #184, #187).

:class:`BildAktionenMixin` haelt, getrennt von ``main_window.py``: "In PDF
umwandeln" und "Zu einem PDF zusammenfuegen" fuer Bilder, die Frage "Original
in den Papierkorb?" nach Umwandeln und Trennen (siehe ``original_wegraeumen``)
und das Entfernen der Kachel eines weggeraeumten Originals.

GPL-3.0-or-later - Copyright (c) 2026
"""

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox

from src.core import zip_ansicht
from src.core.bild_convert import ist_bild_datei, pdf_lesbar
from src.core.entzerren import TONWERT_STANDARD, TONWERTE, Entzerrung
from src.gui import original_wegraeumen as ow
from src.gui.bild_convert_worker import BildConvertWorker, BilderEinzelnWorker, EntzerrErkennungWorker
from src.gui.entzerren_dialog import EntzerrenDialog
from src.search.meldungen import melden as index_melden
from src.i18n import tr


def _dateistand(pfad):
    """Ersetzte oder nachbearbeitete PDFs beim Rückgängigmachen schützen."""
    try:
        st = pfad.stat()
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns
    except OSError:
        return None


def _seiten_summe(pdfs: list[Path]) -> int:
    """Seiten aller PDFs zusammen; nicht lesbare zaehlen als sehr viele (dann wird nichts weggeraeumt)."""
    import pymupdf

    summe = 0
    for pdf in pdfs:
        try:
            with pymupdf.open(str(pdf)) as doc:
                summe += doc.page_count
        except Exception:  # noqa: BLE001
            return 10**9
    return summe


def _namen(pfade: list[Path], maximal: int = 3) -> str:
    namen = [p.name for p in pfade[:maximal]]
    if len(pfade) > maximal:
        namen.append(f"… (+{len(pfade) - maximal})")
    return ", ".join(namen)


def seiten_fehlen(original: Path, teile: list[Path]) -> bool:
    """True, wenn die neuen Dateien zusammen weniger Seiten haben als das Original (Issue #463)."""
    return _seiten_summe(teile) < _seiten_summe([original])


def trennen_meldung(original: Path, teile: list[Path]) -> str:
    """Frage nach dem Trennen, mit der richtigen Zahl der Dateien (Issue #347).

    Stehen alle Seiten des Originals in den neuen Dateien, wurde es aufgeteilt.
    Sonst wurden nur einzelne Seiten herausgeholt (kopiert): Das Original bleibt
    daneben stehen und enthält weiterhin alle Seiten; das sagt die Frage.
    """
    anzahl = len(teile)
    seitenzahl = _seiten_summe([original])
    if anzahl >= 2 and _seiten_summe(teile) >= seitenzahl:
        return tr(
            "'{name}' wurde in {anzahl} Dateien getrennt.\n\n"
            "Original in den Papierkorb verschieben?"
        ).format(name=original.name, anzahl=anzahl)
    if anzahl == 1:
        text = tr(
            "Aus '{name}' wurden Seiten in eine neue Datei kopiert. Das Original "
            "enthält weiterhin alle Seiten."
        ).format(name=original.name)
    else:
        text = tr(
            "Aus '{name}' wurden Seiten in {anzahl} neue Dateien kopiert. Das Original "
            "enthält weiterhin alle Seiten."
        ).format(name=original.name, anzahl=anzahl)
    return text + "\n\n" + tr(
        "Original in den Papierkorb verschieben? Die übrigen Seiten liegen dann nur "
        "noch im Papierkorb."
    )


class BildAktionenMixin:
    """Mixin fuer ``MainWindow``; braucht ``statusbar``, ``config``, ``file_manager``, ``pdf_widgets`` usw."""

    _bild_worker: Optional[BildConvertWorker] = None
    _bild_vorschau_timer = None
    _erkennung_worker: Optional[EntzerrErkennungWorker] = None  # Blatt suchen (Issue #205)

    # --- Bilder -> PDF -----------------------------------------------------------

    def on_bild_convert(self, pfad: Path):
        """Kontextmenue "In PDF umwandeln" eines Bildes."""
        self._bilder_umwandeln([pfad])

    def on_bilder_zusammenfuegen(self, pfad: Path):
        """Kontextmenue "Zu einem PDF zusammenfügen": die markierten Bilder, in Ansichtsreihenfolge."""
        markiert = [p for p in self.selected_pdfs if ist_bild_datei(p)]
        if pfad not in markiert:
            markiert = [pfad]
        reihenfolge = {w.pdf_path: i for i, w in enumerate(self.pdf_widgets)}
        markiert.sort(key=lambda p: reihenfolge.get(p, len(reihenfolge)))
        self._bilder_umwandeln(markiert)

    def _bild_beschaeftigt(self) -> bool:
        return (self._bild_worker is not None or self._bild_vorschau_timer is not None or self._erkennung_worker is not None
                or self._office_worker is not None)

    # --- Entzerren (Issue #205) ----------------------------------------------------

    def on_bild_entzerren(self, pfad: Path, art: str, modus: str):
        """Kontextmenue "... und automatisch/von Hand entzerren".

        ``art``: ``einzeln`` (je Bild ein PDF) oder ``zusammen`` (ein PDF aus allen markierten Bildern);
        ``modus``: ``auto`` oder ``hand``.
        """
        markiert = [p for p in self.selected_pdfs if ist_bild_datei(p)]
        if pfad not in markiert:
            markiert = [pfad]
        reihenfolge = {w.pdf_path: i for i, w in enumerate(self.pdf_widgets)}
        markiert.sort(key=lambda p: reihenfolge.get(p, len(reihenfolge)))
        self.bilder_entzerren(markiert, art, modus)

    def bilder_entzerren(self, pfade: list[Path], art: str, modus: str):
        """Sucht im Hintergrund das Blatt je Foto; danach Dialog (von Hand / unsichere) oder direkt umwandeln."""
        if self._bild_beschaeftigt():
            self.statusbar.showMessage(tr("Eine Umwandlung läuft noch - bitte warten."), 4000)
            return
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        text = pfade[0].name if len(pfade) == 1 else tr("{anzahl} Bildern").format(anzahl=len(pfade))
        self.statusbar.showMessage(tr("Suche das Blatt in {text}…").format(text=text))
        worker = EntzerrErkennungWorker(pfade, self)
        worker.fertig.connect(lambda ergebnisse: self._on_erkennung_fertig(ergebnisse, art, modus))
        self._erkennung_worker = worker
        worker.start()

    def _tonwerte_standard(self) -> str:
        wert = self.config.get("bild_tonwerte", TONWERT_STANDARD)
        return wert if wert in TONWERTE else TONWERT_STANDARD

    def _on_erkennung_fertig(self, ergebnisse: list, art: str, modus: str):
        self._erkennung_worker = None
        QApplication.restoreOverrideCursor()
        tonwerte = self._tonwerte_standard()
        lesbar = [(p, erk) for p, erk, fehler in ergebnisse if erk is not None]
        fehler = [f"{p.name}: {text}" for p, erk, text in ergebnisse if erk is None]
        if fehler:
            QMessageBox.warning(self, tr("Entzerren"), "\n".join(fehler))
        if not lesbar:
            self.statusbar.showMessage(tr("Entzerren: kein Bild lesbar."), 6000)
            return
        vorgaben = {p: erk.ecken for p, erk in lesbar}
        unsicher = {p for p, erk in lesbar if not erk.sicher}
        auftraege = {p: Entzerrung(list(erk.ecken), tonwerte) for p, erk in lesbar}
        # Von Hand: alle im Fenster; automatisch: nur die Bilder, bei denen die Erkennung unsicher war
        im_fenster = [p for p, _ in lesbar if modus == "hand" or p in unsicher]
        if im_fenster:
            dialog = EntzerrenDialog(im_fenster, vorgaben, tonwerte, self, unsicher=unsicher)
            if dialog.exec() != EntzerrenDialog.DialogCode.Accepted:
                self.statusbar.showMessage(tr("Entzerren abgebrochen - nichts wurde geändert."), 5000)
                return
            auftraege.update(dialog.ergebnis())
            tonwerte = dialog.tonwerte()  # die Wahl im Fenster gilt fuer alle Bilder dieses Auftrags
            for auftrag in auftraege.values():
                auftrag.tonwerte = tonwerte
        pfade = [p for p, _ in lesbar if p in auftraege]
        if art == "zusammen" or len(pfade) == 1:
            self._bilder_umwandeln(pfade, entzerrung=auftraege)
        else:
            self.bilder_einzeln_umwandeln(pfade, entzerrung=auftraege)

    def bilder_einzeln_umwandeln(self, pfade: list[Path], entzerrung: Optional[dict] = None):
        """Mehrfachauswahl "Einzeln in PDFs umwandeln": jedes Bild ein eigenes PDF (Live-Test 08.11.2026)."""
        if self._bild_beschaeftigt():
            self.statusbar.showMessage(tr("Eine Umwandlung läuft noch - bitte warten."), 4000)
            return
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        self.statusbar.showMessage(tr("Wandle {anzahl} Bilder einzeln in PDFs um (mit Texterkennung)…").format(anzahl=len(pfade)))
        worker = BilderEinzelnWorker(pfade, self, entzerrung)
        worker.fortschritt.connect(lambda i, n, p: self.statusbar.showMessage(
            tr("Wandle in PDF um ({i}/{n}, mit Texterkennung): {name}…").format(i=i, n=n, name=p.name)))
        worker.fertig.connect(self._on_bilder_einzeln_converted)
        self._bild_worker = worker
        worker.start()

    def _on_bilder_einzeln_converted(self, ergebnisse: list):
        self._bild_worker = None
        QApplication.restoreOverrideCursor()
        fehler, hinweise, erzeugt, lesbar = [], [], [], []
        for quelle, erg, fehlertext in ergebnisse:
            if erg is None:
                fehler.append(f"{quelle.name}: {fehlertext}")
                continue
            erzeugt.append(erg.pdf)
            index_melden("datei_aufnehmen", str(erg.pdf))
            if erg.ocr_hinweis:
                hinweise.append(erg.ocr_hinweis)
            if pdf_lesbar(erg.pdf, erg.seiten):
                lesbar.append((quelle, erg.pdf))
        if erzeugt:
            meldung = tr("{anzahl} PDF(s) erstellt").format(anzahl=len(erzeugt))
            if hinweise:
                meldung += f" - {hinweise[0]}"  # z. B. "ohne Texterkennung", gilt fuer alle
            self._bild_ergebnis_zeigen(erzeugt, lesbar, meldung)
        if fehler:
            QMessageBox.warning(self, tr("In PDF umwandeln"), "\n".join(fehler))

    def _bilder_umwandeln(self, pfade: list[Path], entzerrung: Optional[dict] = None):
        if self._bild_beschaeftigt():
            self.statusbar.showMessage(tr("Eine Umwandlung läuft noch - bitte warten."), 4000)
            return
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        text = pfade[0].name if len(pfade) == 1 else tr("{anzahl} Bilder").format(anzahl=len(pfade))
        self.statusbar.showMessage(tr("Wandle in PDF um (mit Texterkennung): {text}…").format(text=text))
        worker = BildConvertWorker(pfade, self, entzerrung)
        worker.fertig.connect(self._on_bild_converted)
        self._bild_worker = worker
        worker.start()

    def _on_bild_converted(self, quellen: list, erg, fehlertext):
        self._bild_worker = None
        QApplication.restoreOverrideCursor()
        if erg is None:
            QMessageBox.warning(self, tr("In PDF umwandeln"), f"{_namen(quellen)}: {fehlertext}")
            return
        index_melden("datei_aufnehmen", str(erg.pdf))
        meldung = tr("PDF erstellt ({seiten} Seite(n)").format(seiten=erg.seiten)
        meldung += tr(", durchsuchbar)") if erg.ocr_seiten else ")"
        meldung += f": {erg.pdf.name}"
        if erg.ocr_hinweis:
            meldung += f" - {erg.ocr_hinweis}"
        lesbar = [(q, erg.pdf) for q in quellen] if pdf_lesbar(erg.pdf, erg.seiten) else []
        self._bild_ergebnis_zeigen([erg.pdf], lesbar, meldung)

    def _bild_ergebnis_zeigen(self, erzeugt, lesbar, meldung):
        """Erst Kachel und Vorschau laden. Bei Auswahlwechsel oder Fehler Originale behalten."""
        # Vor dem Wegraeumen merken: Strg+Z stellt zuerst die Quellen wieder her.
        dateien = {pfad: _dateistand(pfad) for _, pfad in lesbar}
        quellen = {quelle: _dateistand(quelle) for quelle, _ in lesbar}
        if dateien and all(dateien.values()):
            self._push_undo({
                "type": "bild_pdf", "dateien": dateien, "quellen": quellen,
                "description": tr("PDF aus Bildern erstellt: {namen}").format(namen=_namen(list(dateien))),
            })
        pdf = lesbar[0][1] if lesbar else erzeugt[0]
        self.neues_pdf_auswaehlen(pdf)
        self.statusbar.showMessage(meldung, 8000)
        if self.selected_pdf != pdf:
            return
        preview = self.detail_panel.preview
        if preview.current_path != pdf:
            self.detail_panel.clear()
            self.detail_panel.header_label.setText(tr("Metadaten werden ermittelt…"))
            preview.load_pdf(pdf)
        # Entpackte Bilder sind Arbeitskopien. Das Archiv bleibt unangetastet.
        paare = [(q, p) for q, p in lesbar if not zip_ansicht.herkunft(q.parent)]
        if not paare:
            return
        timer = QTimer(self)
        self._bild_vorschau_timer = timer
        timer.setInterval(40)
        versuche = 0
        war_bereit = False

        def pruefen():
            nonlocal versuche, war_bereit
            versuche += 1
            widget = self._pdf_widget_for(pdf)
            aktuell = self.selected_pdf == pdf and widget is not None and preview.current_path == pdf
            bereit = (aktuell and preview.is_showing_document()
                      and widget.thumbnail_label.pixmap() is not None
                      and not widget.thumbnail_label.pixmap().isNull())
            # Ein weiterer Ereignisdurchlauf, damit Qt auch zeichnen kann.
            if aktuell and not (bereit and war_bereit) and versuche < 200:
                war_bereit = bereit
                return
            timer.stop()
            timer.deleteLater()
            self._bild_vorschau_timer = None
            if (bereit and all(stand and _dateistand(p) == stand for p, stand in dateien.items())
                    and all(stand and _dateistand(q) == stand for q, stand in quellen.items())):
                self.zur_kachel_scrollen(pdf)
                self.original_nach_umwandeln([q for q, _ in paare], list(dict.fromkeys(p for _, p in paare)))
            else:
                self.statusbar.showMessage(tr("Vorschau nicht verfügbar. Originale wurden behalten."), 6000)

        timer.timeout.connect(pruefen)
        timer.start()

    def _undo_bild_pdf(self, entry):
        """Nur unveränderte Ergebnisse in den Papierkorb legen, nie endgültig löschen."""
        self._undo_stack.pop()
        self._update_undo_ui()
        self._bild_pdf_entfernen(entry, [], 0)

    def _bild_pdf_entfernen(self, entry, probleme, versuch):
        gesperrt = {}
        for pdf, stand in entry["dateien"].items():
            if not stand or _dateistand(pdf) != stand:
                probleme.append(tr("PDF geändert oder nicht mehr vorhanden: {name}").format(name=pdf.name))
                continue
            # Auch nach einem fehlgeschlagenen Wiederherstellen keine letzte Kopie entfernen.
            if any(not q.is_file() for q in entry["quellen"]):
                probleme.append(tr("Original fehlt. PDF bleibt erhalten: {name}").format(name=pdf.name))
                continue
            try:
                self.file_manager.delete_file(pdf)
            except Exception as exc:
                # Windows sperrt die gerade analysierte Datei kurzzeitig. Beim
                # nächsten Versuch Dateistand und Quellen erneut prüfen.
                if (getattr(exc, "winerror", None) in (32, 33)
                        or self.pdf_cache.is_analyzing(pdf)) and versuch < 40:
                    gesperrt[pdf] = stand
                    continue
                probleme.append(f"{pdf.name}: {exc}")
                continue
            if self.selected_pdf == pdf:
                self._end_analysis_wait()
            self.original_entfernt(pdf)
        if gesperrt:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(timer.deleteLater)
            timer.timeout.connect(lambda: self._bild_pdf_entfernen(
                dict(entry, dateien=gesperrt), probleme, versuch + 1))
            timer.start(150)
            return
        if probleme:
            QMessageBox.warning(self, tr("Rückgängig nicht (ganz) möglich"), "\n".join(probleme))
        else:
            self.statusbar.showMessage(tr("Rückgängig: {description}").format(description=entry["description"]), 3000)

    # --- Original wegraeumen -------------------------------------------------------

    def original_nach_umwandeln(self, quellen: list[Path], pdf) -> list[Path]:
        """Fragt (oder nutzt die gemerkte Antwort), ob die umgewandelten Originale in den Papierkorb sollen.

        ``pdf``: das erzeugte PDF oder die Liste der erzeugten PDFs (eine Frage fuer alle).
        """
        pdfs = list(pdf) if isinstance(pdf, (list, tuple)) else [pdf]
        if len(pdfs) == 1:
            text = (tr(
                "Das PDF '{name}' wurde erstellt.\n\nOriginal in den Papierkorb "
                "verschieben?\n{0}"
            ).format(_namen(quellen), name=pdfs[0].name))
        else:
            text = (tr(
                "{anzahl} PDFs wurden erstellt.\n\nDie {anzahl2} Originale in den Papierkorb "
                "verschieben?\n{0}"
            ).format(_namen(quellen), anzahl=len(pdfs), anzahl2=len(quellen)))
        beschreibung = tr("Original weggeräumt: {0}").format(_namen(quellen))
        return ow.original_wegraeumen(self, quellen, "umwandeln", text, beschreibung)

    def original_nach_trennen(self, original: Path, teile: list[Path]) -> list[Path]:
        """Wie ``original_nach_umwandeln``, nach dem Trennen eines PDFs.

        Stehen nicht alle Seiten des Originals in den neuen Dateien, wird trotz gemerktem "Ja"
        gefragt (Issue #463): Die übrigen Seiten lägen sonst ohne Rückfrage nur noch im Papierkorb.
        """
        if not teile or not all(pdf_lesbar(t) for t in teile):
            return []  # nur nach erfolgreichem Trennen
        text = trennen_meldung(original, teile)
        return ow.original_wegraeumen(self, [original], "trennen", text,
                                      tr("Original nach dem Trennen weggeräumt: {name}").format(name=original.name),
                                      ja_nie_ohne_frage=seiten_fehlen(original, teile))

    def originale_nach_zusammenfuegen(self, quellen: list[Path], ziel: Path) -> list[Path]:
        """Wie ``original_nach_trennen``: die Einzel-PDFs nach dem Zusammenfügen wegräumen."""
        quellen = [q for q in quellen if q != ziel]
        if not quellen or not pdf_lesbar(ziel, _seiten_summe(quellen)):
            return []  # nur wenn das zusammengefügte PDF wirklich alle Seiten hat
        text = (tr(
            "{anzahl} PDFs wurden zu '{name}' zusammengefügt.\n\n"
            "Die {anzahl} einzelnen PDFs in den Papierkorb verschieben?\n"
            "{0}"
        ).format(_namen(quellen), anzahl=len(quellen), name=ziel.name))
        return ow.original_wegraeumen(self, quellen, "zusammenfuegen", text,
                                      tr("Einzel-PDFs nach dem Zusammenfügen weggeräumt: {0}").format(_namen(quellen)))

    def original_entfernt(self, pfad: Path):
        """Kachel, Analyse und Detailansicht eines weggeraeumten Originals aufraeumen."""
        war_ausgewaehlt = self.selected_pdf == pfad
        self.remove_pdf_widget(pfad)
        self.pdf_cache.clear_for_pdf(pfad)
        if war_ausgewaehlt:
            self.detail_panel.clear()

    def neues_pdf_auswaehlen(self, pdf: Path):
        """Kacheln neu laden und das neue PDF wie angeklickt auswaehlen."""
        if Path(self.config.get_scan_folder() or "") != pdf.parent:
            self._navigate_to_folder(pdf.parent, auswaehlen=False)
        else:
            self.load_pdfs()
        widget = self._pdf_widget_for(pdf)
        if widget is not None:
            self.on_pdf_clicked(pdf)
            self.zur_kachel_scrollen(pdf)

