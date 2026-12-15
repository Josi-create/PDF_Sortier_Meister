"""
Mehrere PDFs per KI umbenennen, ohne das Fenster anzuhalten (Issue #579)

"Ausgewählte (n) auto-umbenennen (LLM)" fragte die KI frueher fuer jede Datei im
GUI-Thread: Das Fenster stand, "Abbrechen" wirkte erst nach der laufenden Anfrage, und
ein schon vorhandener Vorschlag aus dem Vorabruf blieb ungenutzt.

Jetzt laufen Texterkennung und KI in den Hintergrund-Threads des PDF-Caches
(:meth:`PDFCache.vorziehen`). Damit gibt es weiterhin nur eine KI-Anfrage zur Zeit, auch
neben dem Vorabruf, und jede Antwort liegt danach im Cache. Der GUI-Thread sieht nur im
Takt nach, was fertig ist, und benennt je Schritt hoechstens eine Datei um.

GPL-3.0-or-later - Copyright (c) 2026
"""

import logging
import re
import time
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QObject, Qt, QTimer
from PyQt6.QtWidgets import QApplication, QMessageBox, QProgressDialog

from src.core import kontoauszug
from src.i18n import tr
from src.ml.llm_hinweis import anbieter_name, betrifft_nur_dokument, ki_hinweis, modell_von
from src.utils.netzpfad import existiert

logger = logging.getLogger(f"pdf_sortier_meister.{__name__}")

MIN_KONFIDENZ = 0.5
# So viele Dateien stehen hoechstens zugleich vorn in der KI-Warteschlange: die laufende und die
# naechste. Mit nur einer schoebe sich nach jeder Antwort erst eine Datei des Vorabrufs dazwischen.
VORAUS = 2
TAKT_MS = 100
PAUSE_MS = 250  # solange ein Dialog oder Menue offen ist
EXISTENZ_S = 1.0  # so oft wird geprueft, ob eine wartende Datei noch da ist
MAX_ANBIETER_FEHLER = 2  # danach fragt der Lauf die KI nicht weiter

_ZAEHLER = re.compile(r" \(\d+\)$")


def gleicher_name(alt: str, neu: str) -> bool:
    """Heisst die Datei schon so, abgesehen vom Zaehler " (1)" fuer doppelte Namen?

    Sonst machte jeder weitere Lauf aus "Rechnung (1).pdf" eine "Rechnung (2).pdf".
    """
    alt_stamm, neu_stamm = Path(alt).stem.casefold(), Path(neu).stem.casefold()
    return alt_stamm == neu_stamm or _ZAEHLER.sub("", alt_stamm) == neu_stamm


class UmbenennenLauf(QObject):
    """Ein Lauf ueber die markierten PDFs; gehoert dem Hauptfenster."""

    def __init__(self, fenster, dateien: list[Path]):
        super().__init__(fenster)
        self.fenster = fenster
        self.cache = fenster.pdf_cache
        self.gesamt = len(dateien)
        self._ungeprueft = list(dateien)  # noch nicht nachgesehen, ob ein Vorschlag da ist
        self._warten: list[Path] = []  # brauchen die KI, noch nicht angefragt
        self._angefragt: dict[Path, float] = {}  # Datei -> Zeitpunkt der Anfrage
        self._analysiert: dict[Path, float] = {}  # Datei -> Zeitpunkt, zu dem der Text vorlag
        self._ki_fehler: dict[Path, str] = {}
        self._fehler_in_folge = 0
        self.umbenannt = self.uebersprungen = self.fehler = 0
        self.grund = ""  # warum der Lauf vorzeitig endete (Fehler des KI-Anbieters)
        self.beendet = False
        self._letzter = time.perf_counter()
        self._existenz_geprueft = 0.0

        self.fortschritt = QProgressDialog("", tr("Abbrechen"), 0, self.gesamt, fenster)
        self.fortschritt.setWindowTitle(tr("Automatische Umbenennung"))
        self.fortschritt.setWindowModality(Qt.WindowModality.NonModal)  # das Fenster bleibt bedienbar
        self.fortschritt.setMinimumDuration(0)
        self.fortschritt.setAutoClose(False)
        self.fortschritt.setAutoReset(False)
        self.fortschritt.canceled.connect(self.abbrechen)
        self._takt = QTimer(self)
        self._takt.setSingleShot(True)
        self._takt.timeout.connect(self._weiter)

    # --- Steuerung ------------------------------------------------------------

    def starten(self) -> None:
        provider = getattr(self.fenster.hybrid_classifier, "llm_provider", None)
        logger.info(f"Stapel-Umbenennen: {self.gesamt} Dateien, KI {anbieter_name(provider)} "
                    f"{modell_von(provider)}".rstrip())
        self.cache.llm_suggestions_failed.connect(self._ki_fehlgeschlagen)
        self._anzeigen()
        self.fortschritt.show()
        self._takt.start(0)

    def abbrechen(self) -> None:
        """Sofort aufhoeren; eine laufende KI-Antwort landet noch im Cache, mehr nicht."""
        self._beenden(abgebrochen=True)

    def verwerfen(self) -> None:
        """Das Programm wird geschlossen: ohne Meldung aufhoeren."""
        self._beenden(abgebrochen=True, melden=False)

    @property
    def bearbeitet(self) -> int:
        return self.umbenannt + self.uebersprungen + self.fehler

    def _weiter(self) -> None:
        if self.beendet:
            return
        if QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None:
            # Ein offener Dialog oder ein Menue bezieht sich vielleicht auf genau die Datei,
            # die jetzt an der Reihe waere
            self._takt.start(PAUSE_MS)
            return
        etwas_getan = self._schritt()
        if self.beendet:
            return
        if self.grund or not (self._ungeprueft or self._warten or self._angefragt):
            self._beenden()
            return
        self._anzeigen()
        self._takt.start(0 if etwas_getan else TAKT_MS)

    def _schritt(self) -> bool:
        """Hoechstens eine Datei; zuerst alle, deren Vorschlag schon da ist."""
        if self._ungeprueft:
            pfad = self._ungeprueft.pop(0)
            if not existiert(pfad):
                self.uebersprungen += 1
                return True
            # get() verwirft den Eintrag, wenn sich die Datei seither geaendert hat
            if self.cache.get(pfad) is not None and self.cache.has_llm_suggestions(pfad):
                self._verarbeiten(pfad, aus_cache=True)
            else:
                self._warten.append(pfad)
            return True

        self._nachfuellen()
        for pfad in list(self._angefragt):
            if pfad in self._analysiert and not self.cache.ki_offen(pfad):
                self._verarbeiten(pfad, aus_cache=False)
                return True
        self._verschwundene_auslassen()
        return False

    def _nachfuellen(self) -> None:
        while self._warten and len(self._angefragt) < VORAUS:
            if not self.fenster.hybrid_classifier.is_llm_available():
                self.grund = tr("Die KI ist nicht mehr verfügbar.")
                return
            pfad = self._warten.pop(0)
            if not existiert(pfad):
                self.uebersprungen += 1
                continue
            self._angefragt[pfad] = time.perf_counter()
            self.cache.vorziehen(pfad, True, analysiert=lambda _r, p=pfad: self._text_da(p))

    def _text_da(self, pfad: Path) -> None:
        self._analysiert.setdefault(pfad, time.perf_counter())

    def _verschwundene_auslassen(self) -> None:
        """Inzwischen verschobene oder geloeschte Dateien melden sich nie fertig."""
        jetzt = time.perf_counter()
        if jetzt - self._existenz_geprueft < EXISTENZ_S:
            return
        self._existenz_geprueft = jetzt
        for pfad in list(self._angefragt):
            if not existiert(pfad):
                self._angefragt.pop(pfad)
                self.cache.anfrage_zuruecknehmen(pfad)
                self.uebersprungen += 1

    def _ki_fehlgeschlagen(self, pfad: Path, fehler: str) -> None:
        if pfad in self._angefragt:
            self._ki_fehler[pfad] = fehler or ""

    # --- Eine Datei -----------------------------------------------------------

    def _verarbeiten(self, pfad: Path, aus_cache: bool) -> None:
        bereit = time.perf_counter()
        beginn = max(self._angefragt.pop(pfad, bereit), self._letzter)
        text_da = min(max(self._analysiert.pop(pfad, bereit), beginn), bereit)
        schritte = {}
        vorher = self.bearbeitet
        try:
            self._umbenennen(pfad, schritte)
        except Exception as e:  # noqa: BLE001 - die uebrigen Dateien trotzdem
            print(f"Batch-Rename Fehler für {pfad.name}: {e}")
            if self.bearbeitet == vorher:  # sonst ist die Datei schon umbenannt und gezaehlt
                self.fehler += 1
        self._letzter = time.perf_counter()
        warten = ("KI aus dem Cache" if aus_cache else
                  f"Analyse {(text_da - beginn) * 1000:.0f} | KI {(bereit - text_da) * 1000:.0f}")
        rest = "".join(f" | {name} {ms:.0f}" for name, ms in schritte.items())
        logger.info(f"Stapel-Umbenennen {self.bearbeitet}/{self.gesamt} "
                    f"{(self._letzter - beginn) * 1000:.0f} ms: {warten}{rest}")

    def _umbenennen(self, pfad: Path, schritte: dict) -> None:
        fenster = self.fenster
        analyse = self.cache.get(pfad)
        ki_fehler = self._ki_fehler.pop(pfad, None)
        if ki_fehler is not None:
            self.fehler += 1
            if betrifft_nur_dokument(ki_fehler):
                self._fehler_in_folge = 0
                return
            self._fehler_in_folge += 1
            if self._fehler_in_folge >= MAX_ANBIETER_FEHLER:
                provider = getattr(fenster.hybrid_classifier, "llm_provider", None)
                hinweis = ki_hinweis(anbieter_name(provider), ki_fehler, modell_von(provider))
                self.grund = f"{hinweis.problem} {hinweis.abhilfe}".strip()
            return
        vorschlag, auszug_name = None, ""
        if analyse is not None:
            self._fehler_in_folge = 0
            ki = [s for s in self.cache.get_llm_suggestions(pfad) if s.source == "llm" and s.filename]
            # Issue #597: Monat und Konto liest das Programm selbst, von der KI kommt nur der Absender;
            # darum zaehlt hier auch ein unsicherer Vorschlag
            if ki:
                auszug_name = kontoauszug.dateiname(
                    analyse.extracted_text, (ki[0].metadata or {}).get("korrespondent"))
            vorschlag = next((s for s in ki if auszug_name or s.confidence > MIN_KONFIDENZ), None)
        if vorschlag is None:
            self.uebersprungen += 1
            return
        neuer_name = auszug_name or kontoauszug.nur_endziffern(vorschlag.filename, analyse.extracted_text)
        if gleicher_name(pfad.name, neuer_name):
            self.uebersprungen += 1
            return

        t = time.perf_counter()
        neuer_pfad = fenster.file_manager.rename_file(pfad, neuer_name)
        self.umbenannt += 1
        schritte["Umbenennen"] = (time.perf_counter() - t) * 1000
        t = time.perf_counter()
        fenster._write_pdf_metadata(neuer_pfad, neuer_name, analyse.keywords, vorschlag.metadata)
        schritte["Metadaten"] = (time.perf_counter() - t) * 1000
        # Erst nach dem Schreiben umziehen: Der Cache merkt sich die Aenderungszeit der Datei, sonst
        # gaelte der Eintrag gleich als veraltet und die KI wuerde fuer die Datei erneut gefragt
        self.cache.migrate_cache_entry(pfad, neuer_pfad)
        # Der Nutzer kann die Datei waehrend des Laufs angeklickt haben
        if fenster.detail_panel.get_current_pdf() == pfad:
            fenster.detail_panel._current_pdf = neuer_pfad
            fenster.detail_panel.header_setzen(neuer_pfad)
        fenster._update_pdf_widget_path(pfad, neuer_pfad)
        if vorschlag.metadata and vorschlag.metadata.get("korrespondent"):
            fenster.db.learn_korrespondent_metadata(vorschlag.metadata["korrespondent"], vorschlag.metadata)

    # --- Anzeige und Ende -----------------------------------------------------

    def _anzeigen(self) -> None:
        self.fortschritt.setValue(self.bearbeitet)
        naechste = next(iter(self._angefragt), None) or next(iter(self._ungeprueft), None)
        if naechste is not None:
            self.fortschritt.setLabelText(tr("Verarbeite: {name}").format(name=naechste.name))

    def _beenden(self, abgebrochen: bool = False, melden: bool = True) -> None:
        if self.beendet:
            return
        self.beendet = True
        self._takt.stop()
        try:
            self.cache.llm_suggestions_failed.disconnect(self._ki_fehlgeschlagen)
        except TypeError:
            pass  # nie verbunden
        for pfad in self._angefragt:
            self.cache.anfrage_zuruecknehmen(pfad)
        # QProgressDialog meldet auch beim Schliessen "canceled"
        self.fortschritt.canceled.disconnect(self.abbrechen)
        self.fortschritt.close()
        self.fortschritt.deleteLater()
        self.fenster._umbenennen_lauf = None
        offen = self.gesamt - self.bearbeitet
        logger.info(f"Stapel-Umbenennen {'abgebrochen' if abgebrochen else 'fertig'}: {self.umbenannt} umbenannt, "
                    f"{self.uebersprungen} übersprungen, {self.fehler} Fehler, {offen} offen")
        if melden:
            text = (tr("Batch-Umbenennung abgebrochen:\n\n") if abgebrochen
                    else tr("Batch-Umbenennung abgeschlossen:\n\n"))
            text += tr("✓ Umbenannt: {renamed_count}\n").format(renamed_count=self.umbenannt)
            if self.uebersprungen:
                text += tr("○ Übersprungen: {skipped_count}\n").format(skipped_count=self.uebersprungen)
            if self.fehler:
                text += tr("✗ Fehler: {error_count}").format(error_count=self.fehler) + "\n"
            if offen:
                text += tr("– Nicht bearbeitet: {anzahl}").format(anzahl=offen) + "\n"
            if self.grund:
                text += "\n" + self.grund
            QMessageBox.information(self.fenster, tr("Batch-Umbenennung"), text.rstrip())
        self.deleteLater()


class StapelUmbenennenMixin:
    """Menuepunkt "Ausgewählte (n) auto-umbenennen (LLM)" fuer das Hauptfenster."""

    _umbenennen_lauf: Optional[UmbenennenLauf] = None

    def on_batch_rename(self):
        """Benennt alle ausgewählten PDFs automatisch mit KI-Vorschlägen um, im Hintergrund."""
        if self._umbenennen_lauf is not None:
            self.statusbar.showMessage(tr("Die automatische Umbenennung läuft noch."), 4000)
            self._umbenennen_lauf.fortschritt.raise_()
            return
        dateien = [p for p in self.selected_pdfs if p.suffix.lower() == ".pdf"]  # Office-Dateien auslassen
        if len(self.selected_pdfs) < 2 or not dateien:
            QMessageBox.information(
                self, tr("Batch-Umbenennung"),
                tr("Bitte mindestens 2 PDFs mit Ctrl+Klick auswählen.")
            )
            return

        # Prüfen ob LLM verfügbar ist
        if not self.hybrid_classifier.is_llm_available():
            QMessageBox.warning(
                self, tr("LLM nicht verfügbar"),
                tr("Für die automatische Umbenennung wird ein LLM benötigt.\n"
                   "Bitte konfigurieren Sie einen LLM-Provider unter Extras → Einstellungen.")
            )
            return

        reply = QMessageBox.question(
            self,
            tr("Batch-Umbenennung"),
            tr(
                "{anzahl} PDFs automatisch mit LLM umbenennen?\n\n"
                "Die PDFs werden analysiert und mit dem besten LLM-Vorschlag umbenannt."
            ).format(anzahl=len(dateien)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # Die Auswahl gehoert ab jetzt wieder dem Nutzer (bisher wurde sie am Ende aufgehoben)
        self._clear_selection()
        self._umbenennen_lauf = UmbenennenLauf(self, dateien)
        self._umbenennen_lauf.starten()
