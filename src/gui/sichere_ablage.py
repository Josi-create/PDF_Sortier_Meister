"""
Sichere Vorschläge auf einmal ablegen (Issue #591)

Wer einen Stapel Post auf einmal scannt, hat viele neue Dateien im Scan-Ordner, und bei den
meisten ist der beste Zielordner-Vorschlag eindeutig. Der Knopf "Sichere Vorschläge ablegen (N)"
in der Werkzeugleiste legt diese in einem Rutsch ab:

- "sicher" heisst: der beste Ordnervorschlag erreicht die Schwelle des Regenbogen-Rahmens
  (:data:`REGENBOGEN_SCHWELLE`, Issue #32), liegt deutlich vor dem zweitbesten, der Ordner
  besteht schon und es wird kein neuer Ordner vorgeschlagen (sonst stimmt evtl. das Jahr nicht);
- vorher eine Uebersicht (Datei, neuer Name, Zielordner), jede Zeile abwaehlbar;
- jede Datei bekommt Namen und Metadaten wie bei der Stapel-Ablage (Issue #218);
- ein einziger Schritt "Rueckgaengig" (Ctrl+Z) holt alle zurueck;
- die Kacheln, die liegen bleiben, werden gelb umrandet: hier muss man selbst entscheiden.

GPL-3.0-or-later - Copyright (c) 2026
"""

import logging
import time
from collections import Counter
from threading import Event
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QMessageBox

from src.core import duplikate, neuer_ordner
from src.gui import stapel_rueckfrage
from src.gui.folder_widget import REGENBOGEN_SCHWELLE
from src.gui.stapel_ablage import StapelEintrag, erkanntes_datum
from src.i18n import tr

logger = logging.getLogger(f"pdf_sortier_meister.{__name__}")

# So weit muss der beste Vorschlag vor dem zweitbesten liegen, damit er als eindeutig gilt
SICHER_ABSTAND = 0.10
# Wartezeit, bis nach neuen Analysen oder KI-Vorschlaegen neu gezaehlt wird
ZAEHLEN_VERZOEGERUNG_MS = 600


def sicherer_vorschlag(vorschlaege: list, schwelle: float = REGENBOGEN_SCHWELLE) -> Optional[object]:
    """Der Ordnervorschlag, der ohne Nachfrage gelten darf, sonst None.

    Kein sicherer Vorschlag, wenn ein neuer Ordner vorgeschlagen wird (Issue #116, meist das
    Jahr des Dokuments), der beste die Schwelle verfehlt, ein zweiter fast gleichauf liegt oder
    der Ordner nicht (mehr) besteht.
    """
    if not vorschlaege or any(neuer_ordner.ist_neu(v) for v in vorschlaege):
        return None
    geordnet = sorted(vorschlaege, key=lambda v: -float(v.confidence))
    beste = geordnet[0]
    if float(beste.confidence) < schwelle:
        return None
    if len(geordnet) > 1 and float(beste.confidence) - float(geordnet[1].confidence) < SICHER_ABSTAND:
        return None
    ordner = Path(beste.folder_path) if beste.folder_path else None
    if ordner is None or not ordner.is_dir():
        return None
    return beste


class SichereAblageMixin:
    """Knopf "Sichere Vorschläge ablegen (N)" fuer das Hauptfenster (Issue #591)."""

    # --- Zaehlen --------------------------------------------------------------

    def _sicher_zaehlen_spaeter(self, *_args) -> None:
        """Zaehlt die sicheren Vorschlaege kurz nach der letzten Aenderung neu (gebuendelt)."""
        timer = getattr(self, "_sicher_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(ZAEHLEN_VERZOEGERUNG_MS)
            timer.timeout.connect(self._sicher_start)
            self._sicher_portion_timer = QTimer(self)
            self._sicher_portion_timer.setSingleShot(True)
            self._sicher_portion_timer.timeout.connect(self._sicher_portion)
            self._sicher_timer = timer
        timer.start()

    def _sicher_start(self):
        # Neue KI-Antworten waehrend eines Laufs nicht zum Anlass nehmen,
        # immer wieder bei der ersten Kachel anzufangen.
        if self._sicher_portion_timer.isActive():
            self._sicher_timer.start()
            return
        self._sicher_rest = iter(self._kandidaten_pro_kachel())
        self._sicher_summe = 0
        self._sicher_portion()

    def _sicher_portion(self):
        """Zwischen kurzen Rechenschritten Klicks und Dialoge zulassen (#682, #683)."""
        ende = time.monotonic() + 0.008
        try:
            for kandidat in self._sicher_rest:
                self._sicher_summe += kandidat is not None
                if time.monotonic() >= ende:
                    self._sicher_portion_timer.start(5)
                    return
        except Exception as ex:
            logger.debug("Sichere Vorschlaege nicht gezaehlt: %s", ex)
            self._sicher_summe = 0
        self._sicher_anzeigen(self._sicher_summe)

    def _sicher_abbrechen(self):
        if hasattr(self, "_sicher_portion_timer"):
            self._sicher_portion_timer.stop()
            self._sicher_timer.stop()
            self._sicher_rest = iter(())

    def _sicher_zaehlen(self) -> int:
        """Setzt Text und Zustand des Knopfs; Rueckgabe: Zahl der sicheren Vorschlaege."""
        try:
            anzahl = len(self._sichere_kandidaten())
        except Exception as ex:  # noqa: BLE001 - der Knopf darf das Programm nie stoeren
            logger.debug(f"Sichere Vorschlaege nicht gezaehlt: {ex}")
            anzahl = 0
        return self._sicher_anzeigen(anzahl)

    def _sicher_anzeigen(self, anzahl: int) -> int:
        action = getattr(self, "sicher_action", None)
        if action is not None:
            action.setText(tr("Sichere Vorschläge ablegen ({anzahl})").format(anzahl=anzahl))
            action.setEnabled(anzahl > 0)
        return anzahl

    def _sichere_kandidaten(self) -> list[tuple[Path, object]]:
        """(Datei, sicherer Ordnervorschlag) fuer jede Kachel des Scan-Ordners, die einen hat."""
        return [k for k in self._kandidaten_pro_kachel() if k is not None]

    def _kandidaten_pro_kachel(self):
        if getattr(self, "_korr_aktiv", False):
            return  # Reiter "Korrespondenten": die Kacheln liegen schon irgendwo abgelegt
        if not self.classifier.is_model_ready():
            return
        for widget in list(self.pdf_widgets):
            try:
                pfad = widget.pdf_path
                if getattr(widget, "geschuetzt", False):
                    continue  # Passwortschutz: erst entsperren
            except RuntimeError:
                continue  # Widget schon von Qt geloescht
            vorschlag = self._sicherer_vorschlag_fuer(pfad)
            yield (pfad, vorschlag) if vorschlag is not None else None

    def _sicherer_vorschlag_fuer(self, pfad: Path):
        """Sicherer Ordnervorschlag einer Datei; je Analyse-Stand nur einmal gerechnet.

        Neu Gelerntes (nach jedem Verschieben) rechnet nicht alle Kacheln neu, das kostete
        bei vollen Scan-Ordnern spuerbar Zeit; der Klick auf den Knopf rechnet frisch.
        """
        result = self.pdf_cache.get(pfad)
        if result is None or not pfad.exists():
            return None
        schluessel = (
            result.analyzed_at, result.llm_fetched, len(result.llm_suggestions or []),
            tuple(str(o) for o in self.folder_manager.target_folders),
        )
        gemerkt = self.__dict__.setdefault("_sicher_gemerkt", {})
        alt = gemerkt.get(pfad)
        if alt is not None and alt[0] == schluessel:
            return alt[1]
        try:
            vorschlag = sicherer_vorschlag(self._stapel_ziele(pfad, result))
        except Exception as ex:  # noqa: BLE001 - ohne Vorschlag bleibt die Kachel liegen
            logger.debug(f"Kein sicherer Vorschlag fuer {pfad.name}: {ex}")
            vorschlag = None
        gemerkt[pfad] = (schluessel, vorschlag)
        return vorschlag

    def _stapel_ziele(self, pfad, result):
        datum = erkanntes_datum(result.dates)
        basis = self.classifier.suggest_with_subfolders(
            text=result.extracted_text, keywords=result.keywords, detected_date=datum,
            root_folders=self.folder_manager.target_folders,
            max_suggestions=self.config.get("max_suggestions", 5),
        )
        return self._with_ki_folder(pfad, basis, datum)

    def auswahl_nach_vorschlag_ablegen(self) -> None:
        """Nur die markierten PDFs prüfen. Bis zur Bestätigung bleibt jede Datei liegen."""
        auswahl = set(self.selected_pdfs)
        dateien = [w.pdf_path for w in self.pdf_widgets if w.pdf_path in auswahl]
        if len(dateien) < 2:
            return
        geschuetzt = {w.pdf_path for w in self.pdf_widgets if w.geschuetzt}
        self._stapel_vorbereiten([p for p in dateien if p not in geschuetzt])
        eintraege, zeilen, hinweise = [], [], []
        gesperrt = set()
        ziele = {}
        for i, pfad in enumerate(dateien):
            result = self.pdf_cache.get(pfad)
            vorschlaege = []
            if pfad not in geschuetzt and pfad.is_file() and result and self.classifier.is_model_ready():
                try:
                    vorschlaege = self._stapel_ziele(pfad, result)
                except Exception:
                    logger.exception("Zielvorschlag fehlgeschlagen")
            ziel = vorschlaege[0].folder_path if vorschlaege else None
            ordner = Path(ziel) if ziel else None
            relativ = self.folder_tree.get_relative_path(ordner) if ordner else ""
            hinweis = ""
            if not ordner or neuer_ordner.ist_neu(vorschlaege[0]) or not ordner.is_dir():
                gesperrt.add(i)
                hinweis = tr("Kein vorhandener Zielordner")
            elif (sicherer_vorschlag(vorschlaege) is None
                  or int(self.config.get("max_suggestions", 5) or 5) < 2):
                hinweis = tr("Ziel unsicher – einzeln bestätigen")
            eintrag = None
            name = pfad.name
            if pfad not in geschuetzt and pfad.is_file():
                eintrag, = self._stapel_eintraege([pfad], ordner, relativ)
                if eintrag.namen.new_name:
                    name = self.file_manager._mit_endung(pfad, eintrag.namen.new_name)
            if i not in gesperrt and eintrag:
                if Path(name).name != name or Path(name).drive:
                    gesperrt.add(i)
                    hinweis = tr("Namenskonflikt")
                else:
                    ziele[i] = ordner / name
            zeilen.append((pfad.name, name, str(ordner) if ordner else "–"))
            eintraege.append((eintrag, ordner, relativ))
            hinweise.append(hinweis)

        # Auch gleichartige Scans innerhalb der Auswahl prüfen, unabhängig vom Ziel.
        doppelt = set()
        fertig = Event()
        index = getattr(getattr(self.db, "suchindex", None), "gleiche_groesse", None)

        def pruefen():
            for gruppe in duplikate.gleiche_im_ordner(dateien):
                doppelt.update(gruppe)
            inhalte = {}
            for i, ziel in ziele.items():
                if ziel.parent not in inhalte:
                    inhalte[ziel.parent] = duplikate.ordner_nach_groesse(ziel.parent)
                if duplikate.gleiche_anderswo(dateien[i], inhalte[ziel.parent], index):
                    doppelt.add(dateien[i])
            fertig.set()

        self._stapel_ki_warten(pruefen, tr("Prüfe auf doppelte Dateien …"))
        if not fertig.is_set():
            self.statusbar.showMessage(tr("Prüfung unvollständig – keine Dateien abgelegt"), 5000)
            return
        anzahl = Counter(ziele.values())
        for i, pfad in enumerate(dateien):
            if pfad in doppelt:
                hinweise[i] = tr("Doppelte Datei")
                gesperrt.add(i)
            elif i in ziele and (anzahl[ziele[i]] > 1 or ziele[i].exists()):
                hinweise[i] = tr("Namenskonflikt")
                gesperrt.add(i)
        gewaehlt = stapel_rueckfrage.auswahl(
            self, tr("PDFs nach Vorschlag ablegen"),
            tr("Nur angehakte PDFs werden umbenannt und abgelegt. Prüfen Sie unsichere Ziele einzeln."),
            zeilen, tr("Ablegen"), hinweise=hinweise, gesperrt=gesperrt)
        if gewaehlt:
            bereit = [eintraege[i] for i in gewaehlt if i in ziele and i not in gesperrt]
            self._vorschlaege_ausfuehren(bereit, len(dateien))

    # --- Ablegen --------------------------------------------------------------

    def sichere_vorschlaege_ablegen(self) -> None:
        """Uebersicht zeigen und die angehakten Dateien in ihre sicheren Zielordner legen."""
        self.__dict__.setdefault("_sicher_gemerkt", {}).clear()  # mit allem, was inzwischen gelernt ist
        kandidaten = self._sichere_kandidaten()
        if kandidaten:
            # Namen brauchen die KI-Vorschlaege; die koennen auch den Ordner noch aendern
            self._stapel_vorbereiten([p for p, _v in kandidaten])
            self._sicher_gemerkt.clear()
            kandidaten = self._sichere_kandidaten()
        if not kandidaten:
            self._sicher_zaehlen()
            self.statusbar.showMessage(tr("Keine sicheren Vorschläge – bitte selbst entscheiden"), 4000)
            return

        je_ordner: dict[Path, list[Path]] = {}
        for pfad, vorschlag in kandidaten:
            je_ordner.setdefault(Path(vorschlag.folder_path), []).append(pfad)
        eintraege: list[tuple[StapelEintrag, Path, str]] = []
        for ordner, dateien in je_ordner.items():
            # Issue #245: Dateien, die es im Ziel oder im Archiv schon gibt, erst nachfragen
            dateien = self._doppelte_vor_ablage(dateien, ordner)
            if not dateien:
                continue
            relativ = self.folder_tree.get_relative_path(ordner)
            eintraege.extend((e, ordner, relativ) for e in self._stapel_eintraege(dateien, ordner, relativ))
        if not eintraege:
            self._sicher_zaehlen_spaeter()
            return

        zeilen = [(e.pfad.name, e.namen.new_name if e.namen.name_changed else None, relativ)
                  for e, _ordner, relativ in eintraege]
        gewaehlt = stapel_rueckfrage.auswahl(
            self, tr("Sichere Vorschläge ablegen"),
            tr("Diese {anzahl} Dateien haben einen eindeutigen Zielordner. Haken entfernen, um eine "
               "Datei liegen zu lassen. Ein Schritt „Rückgängig“ (Ctrl+Z) holt alle zurück.").format(
                anzahl=len(eintraege)),
            zeilen, tr("Ablegen"),
        )
        if not gewaehlt:
            return

        self._vorschlaege_ausfuehren([eintraege[i] for i in gewaehlt])

    def _vorschlaege_ausfuehren(self, eintraege, auswahlzahl=None):
        original_selected = self.selected_pdf
        paare: list[tuple[Path, Path]] = []
        fehler: list[str] = []
        ziele: set[Path] = set()
        for e, ordner, relativ in eintraege:
            name = self.file_manager._mit_endung(e.pfad, e.namen.new_name) if e.namen.new_name else e.pfad.name
            if auswahlzahl is not None and (ordner / name).exists():
                fehler.append(f"{e.pfad.name}: " + tr("Namenskonflikt"))
                continue
            try:
                neu, _umbenannt = self._stapel_eintrag_ablegen(e, ordner, relativ, True)
            except Exception as ex:  # noqa: BLE001 - die uebrigen Dateien trotzdem ablegen
                fehler.append(f"{e.pfad.name}: {ex}")
                continue
            paare.append((e.pfad, neu))
            ziele.add(ordner)

        self.training_label.setText(tr("Gelernt: {0}").format(self.classifier.get_training_count()))
        if paare:
            desc = (tr("PDFs nach Vorschlag ablegen") if auswahlzahl is not None else
                    tr("{anzahl} sichere Vorschläge abgelegt").format(anzahl=len(paare)))
            self._push_undo({"type": "move", "moves": paare, "description": desc})
        if fehler:
            QMessageBox.warning(
                self, tr("Teilweise fehlgeschlagen"),
                tr("Einige Dateien konnten nicht verschoben werden:\n{0}").format('\n'.join(fehler)),
            )

        verschoben = {alt for alt, _neu in paare}
        for alt in verschoben:
            self.remove_pdf_widget(alt)
        if original_selected in verschoben:
            if auswahlzahl is None:
                self.selected_pdfs = []
            self.clear_suggestions()
        quellen = {p.parent for p in verschoben}
        for ordner in ziele:
            self.config.add_to_last_used(ordner)
            self._refresh_after_move(ordner, *quellen)

        if auswahlzahl is not None:
            self.statusbar.showMessage(tr("{erfolg} abgelegt, {rest} ausgelassen").format(
                erfolg=len(paare), rest=auswahlzahl - len(paare)), 8000)
            if paare:
                self._auto_collect_korrespondenten()
            self._sicher_zaehlen_spaeter()
            return

        # Was liegen bleibt, braucht eine eigene Entscheidung
        bleiben = 0
        for widget in list(self.pdf_widgets):
            try:
                widget.selbst_entscheiden = True
                bleiben += 1
            except RuntimeError:
                continue
        if paare:
            self.statusbar.showMessage(
                tr("{anzahl} Dateien abgelegt, {bleiben} bleiben zum Selbst-Entscheiden liegen").format(
                    anzahl=len(paare), bleiben=bleiben), 6000)
            self._auto_collect_korrespondenten()
        self._sicher_zaehlen_spaeter()
