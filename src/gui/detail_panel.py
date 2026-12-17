"""
Detail-Panel für das 3-Spalten-Layout.

Zeigt Umbenennungsvorschläge, Metadaten und Vorschau für die ausgewählte PDF.
Der Benutzer klickt links ein Thumbnail an, sieht hier die Details,
und klickt rechts auf einen Zielordner zum Verschieben+Umbenennen.
"""

from pathlib import Path
from datetime import date
from typing import Optional

import logging
import time

from PyQt6.QtCore import Qt, QEvent, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QGroupBox,
    QPlainTextEdit,
    QScrollArea,
    QApplication,
    QComboBox,
    QCompleter,
    QFrame,
    QGridLayout,
    QSizePolicy,
    QSplitter,
    QToolButton,
)

logger = logging.getLogger(f"pdf_sortier_meister.{__name__}")

from src.core import datum_eingabe
from src.core import fristen
from src.core import kontoauszug
from src.core import schlagwoerter as schlagwort_regeln
from src.core import standort_original
from src.core.document_date import bezugsjahr, is_iso_date, parse_user_date
from src.gui.farben import css, melder, qfarbe, stil
from src.gui.mausrad_schutz import mausrad_schuetzen
from src.gui.schlagwort_feld import SchlagwortFeld
from src.i18n import tr


def _datum_iso(text: str) -> Optional[str]:
    """Tag aus dem Feld "Datum" als JJJJ-MM-TT (None, wenn unlesbar oder kein ganzer Tag).

    Erst die freie Eingabe (Issue #161: "3.5.24", "3. Mai 2024"), danach wie
    bisher das erste Datum im Text (markierter Vorschautext).
    """
    tag = datum_eingabe.parse_tag(text)
    if isinstance(tag, date):
        return tag.isoformat()
    return parse_user_date(text)
from src.core.llm_activity import (
    KIND_SUGGEST,
    format_elapsed,
    get_llm_activity,
)
from src.core.office_convert import ist_office_datei
from src.gui.pdf_preview_widget import PdfPreviewWidget
from src.gui.rename_dialog import RenameSuggestion


def _erechnung_titel() -> str:
    """Titel der Metadaten-Gruppe bei einer E-Rechnung (Issue #601)."""
    return tr("Metadaten (E-Rechnung: nur im Suchindex, Datei bleibt unverändert)")


class _PdfMetadataReader(QThread):
    """Liest XMP-Metadaten einer PDF im Hintergrund.

    Der Lesezugriff kann auf OneDrive ("Files On-Demand") mehrere Sekunden
    dauern, weil die Datei erst heruntergeladen wird - das darf den Klick
    nicht blockieren (Issue #28).
    """

    finished_meta = pyqtSignal(object, object, object)  # (pdf_path, PDFMetadata | None, Rechnungsdaten | None)

    def __init__(self, pdf_path: Path, parent=None):
        super().__init__(parent)
        self._pdf_path = pdf_path

    def run(self):
        try:
            from src.core.erechnung import metadaten_lesen
            meta, rechnung = metadaten_lesen(self._pdf_path)  # Issue #606: E-Rechnung ergaenzt die Felder
        except Exception:
            meta, rechnung = None, None
        self.finished_meta.emit(self._pdf_path, meta, rechnung)


class _LLMMetadataWorker(QThread):
    """Ruft die KI fuer Dateiname + Metadaten im Hintergrund auf (Issue #68).

    Vorher lief der Aufruf im GUI-Thread und fror das Fenster fuer die Dauer
    der Anfrage ein - auf langsamen Rechnern oder bei haengender Cloud
    minutenlang, ohne dass man sah, ob noch etwas passiert.
    """

    # (pdf_path, suggestions, fehlertext)
    result_ready = pyqtSignal(Path, list, str)

    def __init__(self, classifier, pdf_path: Path, text: str, keywords: list,
                 detected_date, file_date, parent=None):
        super().__init__(parent)
        self._classifier = classifier
        self._pdf_path = pdf_path
        self._text = text
        self._keywords = keywords
        self._detected_date = detected_date
        self._file_date = file_date

    def run(self):
        from src.ml.hybrid_classifier import source_folder_hint

        activity = get_llm_activity()
        token = activity.begin(KIND_SUGGEST, self._pdf_path.name)
        ok = False
        try:
            suggestions = self._classifier.suggest_filename(
                text=self._text,
                current_filename=self._pdf_path.name,
                keywords=self._keywords,
                detected_date=self._detected_date,
                use_llm=True,
                file_date=self._file_date,
                source_folder=source_folder_hint(self._pdf_path),
            )
            # Issue #436: nur eine echte Antwort des Modells zaehlt, nicht der Rueckfall
            ok = any(getattr(s, "source", "") == "llm" for s in suggestions or [])
        except Exception as e:  # noqa: BLE001 - Fehler an die GUI melden
            self.result_ready.emit(self._pdf_path, [], str(e))
            return
        finally:
            activity.end(token, success=ok)
        self.result_ready.emit(self._pdf_path, list(suggestions or []), "")


class _CategoryCombo(QComboBox):
    """Kategorie-Feld als editierbare Auswahl (Issue #110).

    Verhaelt sich nach aussen wie das QLineEdit, das hier vorher stand
    (``text``/``setText``/``clear``/``textChanged``), zeigt aber im Aufklapp-
    Menue die haeufigsten Kategorien der Sammlung.
    """

    textChanged = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setMinimumContentsLength(6)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.lineEdit().textChanged.connect(self.textChanged)

    def text(self) -> str:
        return self.currentText()

    def setText(self, text: str) -> None:
        self.setEditText(text or "")

    def clear(self) -> None:  # nur den Text, nicht die Auswahlliste
        self.clearEditText()

    def setPlaceholderText(self, text: str) -> None:
        self.lineEdit().setPlaceholderText(text)

    def set_choices(self, choices: list[str]) -> None:
        current = self.currentText()
        self.blockSignals(True)
        self.lineEdit().blockSignals(True)
        super().clear()
        self.addItems(list(choices))
        self.setEditText(current)
        self.lineEdit().blockSignals(False)
        self.blockSignals(False)


def _ohne_absetzbar(gelernt: Optional[dict]) -> Optional[dict]:
    """Issue #511: "Absetzbar" wird nicht je Absender vorbelegt - jeder Beleg wird einzeln entschieden."""
    if not gelernt:
        return gelernt
    return {k: v for k, v in gelernt.items() if k != "steuerlich_absetzbar"}


def _von_ki(vorschlag) -> bool:
    """Issue #552: Stammt der Vorschlag (auch teilweise) aus einer Antwort der KI?"""
    if getattr(vorschlag, "source", "") in ("llm", "hybrid"):
        return True
    from src.core.suggestion_order import KIND_KI, kind_from_reason
    return kind_from_reason(getattr(vorschlag, "reason", "") or "") == KIND_KI


class _AbsetzbarCombo(QComboBox):
    """Feld "Absetzbar" (Issue #511): leer, ja, teilweise, nein.

    Nach aussen wie ein QLineEdit (``text``/``setText``/``clear``/``textChanged``);
    ``text()`` liefert den gespeicherten Wert ("ja", "teilweise", "nein" oder ""),
    nicht die angezeigte (ggf. uebersetzte) Beschriftung.
    """

    textChanged = pyqtSignal(str)
    WERTE = ("", "ja", "teilweise", "nein")

    def __init__(self, parent=None):
        super().__init__(parent)
        beschriftung = {"": "", "ja": tr("ja"), "teilweise": tr("teilweise"), "nein": tr("nein")}
        for wert in self.WERTE:
            self.addItem(beschriftung[wert], wert)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.currentIndexChanged.connect(lambda _i: self.textChanged.emit(self.text()))

    def text(self) -> str:
        return str(self.currentData() or "")

    def setText(self, text: str) -> None:
        wert = str(text or "").strip()
        while self.count() > len(self.WERTE):  # fremden Wert des vorigen Dokuments entfernen
            self.removeItem(self.count() - 1)
        idx = self.findData(wert.lower())
        if idx < 0:  # fremder Wert aus der Datei (anderes Programm): sichtbar lassen, nicht verlieren
            self.addItem(wert, wert)
            idx = self.count() - 1
        self.setCurrentIndex(idx)

    def clear(self) -> None:  # nur die Auswahl, nicht die Liste
        self.setCurrentIndex(0)

    def setPlaceholderText(self, text: str) -> None:
        pass  # leer bedeutet "nicht angegeben"


class DetailPanel(QWidget):
    """Mittleres Panel: Zeigt Rename-Vorschläge + Metadaten für ausgewählte PDF."""

    # Signal: Benutzer möchte Metadaten in PDF speichern (ohne Verschieben)
    save_metadata_requested = pyqtSignal()
    # Signal: Benutzer möchte Dateiname UND Metadaten speichern (ohne Verschieben)
    rename_and_save_metadata_requested = pyqtSignal()
    # Signale rund ums Öffnen (Issues #74/#76) - das Hauptfenster entscheidet,
    # ob integrierte Vorschau oder externes Programm
    open_pdf_requested = pyqtSignal(Path)            # Suchergebnis doppelgeklickt
    open_pdf_external_requested = pyqtSignal(Path)   # "Extern öffnen" in der Vorschau
    enlarge_preview_requested = pyqtSignal(Path)     # große Vorschau gewünscht
    office_preview_requested = pyqtSignal(Path)      # .docx/.xlsx: Seitenvorschau erzeugen lassen (Issue #9)
    # "Muster bearbeiten" in der Vorschlags-Kopfzeile: Einstellungen > Dateinamen
    edit_pattern_requested = pyqtSignal()
    # Issue #632: Bild ohne Text -> "In PDF umwandeln (mit Texterkennung)"
    bild_umwandeln_requested = pyqtSignal(Path)
    # Issue #642: .eml mit PDF-Anhaengen -> "PDF-Anhänge in den Scan-Ordner legen"
    anhaenge_herauslegen_requested = pyqtSignal(Path)
    # Rechtsklick auf das Feld Korrespondent: alle Dokumente zeigen (Issue #160)
    korrespondent_dokumente_requested = pyqtSignal(str)
    # Issue #382: geaenderte Notiz von selbst speichern (PDF, Notiztext; "" = entfernen)
    notiz_speichern_requested = pyqtSignal(Path, str)
    # Issue #393: Knopf „In den Kalender“ - Termin (frist, titel, beschreibung, kennung) als .ics oeffnen
    frist_kalender_requested = pyqtSignal(dict)
    # Welches Dokument die Vorschau gerade zeigt (Auswahl oder Chat-Quelle), None = keins.
    # Der Chat links zeigt damit oben Name und Ordner an.
    vorschau_dokument_geaendert = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_pdf: Optional[Path] = None
        # Issue #355: Hauptquelle einer Chat-Antwort, die die Vorschau statt der Auswahl zeigt
        self._chat_quelle: Optional[Path] = None
        self._suggestions: list[RenameSuggestion] = []
        # Tatsaechlich angezeigte Liste (#99/#106): _suggestions + ein
        # Muster-Vorschlag je Vorlage, sortiert nach der gemerkten Rangfolge;
        # _displayed_kinds haelt parallel dazu die Art jeder Zeile
        self._displayed_suggestions: list[RenameSuggestion] = []
        self._displayed_kinds: list[str] = []
        # Zuletzt gesehenes Einstellungs-Muster: aendert es sich (Dialog
        # gespeichert), wird das neue Muster sofort zum obersten Vorschlag
        self._seen_config_pattern: Optional[str] = None
        self._seen_kontoauszug: Optional[bool] = None  # Schalter "Kontoauszüge so benennen" (Issue #597)
        self._text: str = ""
        self._detected_date: Optional[str] = None
        self._metadata: dict = {}
        self._has_learned_overrides: bool = False
        # Quelle der aktuell angezeigten Metadaten: "pdf", "llm", "user", None
        self._metadata_source: Optional[str] = None
        # Zuletzt automatisch (aus Vorschlag) gesetzter Dateiname - dient zur
        # Erkennung, ob der Nutzer den Namen selbst geaendert hat
        self._auto_name: str = ""
        # Issue #113: True, solange der Dateiname aus der Vorschlagsliste
        # stammt (oberste Zeile, Klick, KI-Ergebnis) und nicht getippt wurde.
        # Dann zieht eine Metadaten-Eingabe (Kategorie, Korrespondent, ...)
        # den Namen sofort nach; _name_kind merkt sich die Art der Zeile.
        self._name_from_list: bool = False
        self._name_kind: Optional[str] = None
        # Snapshot der zuletzt gespeicherten Metadaten (entspricht PDF-Stand)
        self._saved_metadata_snapshot: dict = {}
        # Felder, die tatsaechlich aus dem PDF (XMP/Info) gelesen wurden - nur
        # diese gelten als "gespeichert"; Analyse-/KI-Werte daneben nicht
        self._pdf_field_keys: set = set()
        # Flag um textChanged-Signale während des programmatischen Füllens zu ignorieren
        self._loading_metadata: bool = False
        # Feld "Datum" (Issue #132): letzter lesbarer Wert (fuer "Steuerjahr
        # folgt dem Datum") und ob der aktuelle Text unlesbar ist
        self._date_prev_iso: Optional[str] = None
        self._date_invalid: bool = False
        # KI-Aufruf "Metadaten neu generieren" laeuft im Hintergrund (Issue #68)
        self._llm_worker: Optional[_LLMMetadataWorker] = None
        self._llm_started: Optional[float] = None
        self._llm_timer = QTimer(self)
        self._llm_timer.setInterval(1000)
        self._llm_timer.timeout.connect(self._tick_llm_button)
        # Schon benutzte Schlagwoerter (Issue #231): einmal aus dem Suchindex geladen,
        # danach um die selbst gespeicherten ergaenzt (der Index folgt verzoegert)
        self._schlagwort_wahl: Optional[list[str]] = None
        # Langsamer erster Klick nach dem Start: Schlagwoerter und haeufigste Kategorien
        # kommen aus dem Suchindex. Laedt das Hauptfenster sie im Hintergrund vor, fragt
        # das Panel bis dahin nicht selbst (der GUI-Thread wartete sonst bis zu 40 s).
        self._vorab_ausstehend = False
        self._top_kategorien: Optional[list[str]] = None

        # Feste Größenpolitik: Panel ändert seine Größe nicht beim Befüllen
        from PyQt6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)

        self._setup_ui()

    def _setup_ui(self):
        """Erstellt die UI-Komponenten."""
        # Scroll-Bereich für den gesamten Inhalt
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        # AsNeeded statt AlwaysOff: Wenn die Felder nicht in die Spalte passen
        # (z.B. 125% Windows-Skalierung), wird sonst rechts abgeschnitten (Issue #50)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(8)
        layout.setContentsMargins(8, 8, 8, 8)

        # Platzhalter wenn nichts ausgewählt
        self.placeholder = QLabel(
            tr("PDF auswählen\n\n"
            "Klicken Sie links auf ein PDF-Thumbnail,\n"
            "um hier die Details zu sehen.\n\n"
            "Dann klicken Sie rechts auf einen\n"
            "Zielordner zum Verschieben.")
        )
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stil(self.placeholder, "color: $grau_88; padding: 30px; font-size: 12px;")
        layout.addWidget(self.placeholder)

        # === Detail-Bereich (zunächst versteckt) ===
        self.detail_container = QWidget()
        detail_layout = QVBoxLayout(self.detail_container)
        detail_layout.setSpacing(4)
        detail_layout.setContentsMargins(0, 0, 0, 0)

        # Header: Aktueller Dateiname
        self.header_label = QLabel()
        stil(self.header_label,
            "font-size: 11px; color: $grau_66; padding: 4px; "
            "background-color: $grau_f5; border-radius: 3px;"
        )
        self.header_label.setWordWrap(True)
        # Pfad markier- und kopierbar; der Ordner steht in der zweiten Zeile
        self.header_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        detail_layout.addWidget(self.header_label)

        # Issue #415: Texterkennung an der Zeitgrenze abgebrochen, Vorschlaege aus einem Teil des Textes
        self.ocr_zeitgrenze_label = QLabel()
        stil(self.ocr_zeitgrenze_label, "color: $orange_text_hell; font-size: 11px; padding: 0 4px;")
        self.ocr_zeitgrenze_label.setWordWrap(True)
        self.ocr_zeitgrenze_label.hide()
        detail_layout.addWidget(self.ocr_zeitgrenze_label)

        # Issue #632: kein lesbarer Text (Foto ohne Textebene, leere Seite) - sagen statt
        # einen erfundenen Namen vorzuschlagen; bei Bildern gleich die Texterkennung anbieten
        self.kein_text_widget = QWidget()
        kein_text_row = QHBoxLayout(self.kein_text_widget)
        kein_text_row.setContentsMargins(4, 0, 4, 0)
        kein_text_row.setSpacing(6)
        self.kein_text_label = QLabel()
        stil(self.kein_text_label, "color: $orange_text_hell; font-size: 11px;")
        self.kein_text_label.setWordWrap(True)
        kein_text_row.addWidget(self.kein_text_label, 1)
        self.kein_text_btn = QPushButton(tr("In PDF umwandeln"))
        self.kein_text_btn.setToolTip(
            tr("Legt daneben ein durchsuchbares PDF an (mit Texterkennung); das Bild bleibt erhalten.")
        )
        self.kein_text_btn.clicked.connect(self._kein_text_umwandeln)
        kein_text_row.addWidget(self.kein_text_btn)
        self.kein_text_widget.hide()
        detail_layout.addWidget(self.kein_text_widget)

        # Issue #642: Mail (.eml) mit PDF-Anhaengen - die Anhaenge neben die Mail legen
        self.mail_anhaenge_widget = QWidget()
        mail_anhaenge_row = QHBoxLayout(self.mail_anhaenge_widget)
        mail_anhaenge_row.setContentsMargins(4, 0, 4, 0)
        mail_anhaenge_row.setSpacing(6)
        self.mail_anhaenge_label = QLabel()
        stil(self.mail_anhaenge_label, "font-size: 11px;")
        self.mail_anhaenge_label.setWordWrap(True)
        mail_anhaenge_row.addWidget(self.mail_anhaenge_label, 1)
        self.mail_anhaenge_btn = QPushButton(tr("PDF-Anhänge in den Scan-Ordner legen"))
        self.mail_anhaenge_btn.setToolTip(
            tr("Legt die PDF-Anhänge unverändert neben die Mail. "
               "Gleiche Namen bekommen eine Nummer; die Mail-Datei bleibt erhalten.")
        )
        self.mail_anhaenge_btn.clicked.connect(self._mail_anhaenge_herauslegen)
        mail_anhaenge_row.addWidget(self.mail_anhaenge_btn)
        self.mail_anhaenge_widget.hide()
        detail_layout.addWidget(self.mail_anhaenge_widget)

        # Neuer Dateiname mit einklappbaren Vorschlaegen (Issue #146).
        # Kopfzeile: Titel links, Pfeil "Vorschläge (n)" rechts. Eingeklappt
        # (Standard) stehen nur Namensfeld, Vorschau und Warnung da; der
        # oberste Vorschlag wird trotzdem automatisch als Name gesetzt.
        name_group = QGroupBox()
        name_layout = QVBoxLayout(name_group)
        name_layout.setSpacing(3)
        name_layout.setContentsMargins(6, 4, 6, 6)

        head_row = QHBoxLayout()
        head_row.setSpacing(6)
        name_title = QLabel(tr("<b>Neuer Dateiname</b>"))
        name_title.setToolTip(
            tr("Wird beim Klick auf einen Zielordner übernommen. Der oberste Vorschlag\n"
            "steht automatisch im Feld; weitere Vorschläge über den Pfeil rechts.")
        )
        head_row.addWidget(name_title)
        head_row.addStretch(1)
        self.suggestions_toggle = QToolButton()
        self.suggestions_toggle.setCheckable(True)
        self.suggestions_toggle.setAutoRaise(True)
        self.suggestions_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.suggestions_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.suggestions_toggle.setStyleSheet("QToolButton { font-size: 10px; padding: 0 2px; }")
        self.suggestions_toggle.setToolTip(
            tr("Alle Vorschläge für den Dateinamen ein- oder ausklappen.\n"
            "Der Zustand bleibt für die nächsten Dokumente erhalten.")
        )
        head_row.addWidget(self.suggestions_toggle)
        name_layout.addLayout(head_row)

        # Aufgeklappter Teil: Schalter-Zeile + Liste (unter Name/Vorschau/Warnung)
        self.suggestions_box = QWidget()
        suggestions_layout = QVBoxLayout(self.suggestions_box)
        suggestions_layout.setSpacing(2)
        suggestions_layout.setContentsMargins(0, 2, 0, 0)

        options_row = QHBoxLayout()
        options_row.setSpacing(6)
        # Issue #638: kein Schalter "Ordnerstruktur im Namen" mehr - ob Ordner-Bausteine
        # beim Ablegen in den Namen kommen, entscheidet allein das Muster
        options_row.addStretch(1)
        self.edit_pattern_btn = QPushButton(tr("Muster bearbeiten…"))
        self.edit_pattern_btn.setFlat(True)
        stil(self.edit_pattern_btn,
            "QPushButton { font-size: 10px; color: $blau_text; padding: 1px 4px; }"
            "QPushButton:hover { text-decoration: underline; }"
        )
        self.edit_pattern_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_pattern_btn.setToolTip(tr("Öffnet Einstellungen > Dateinamen (Muster und Vorlagen)"))
        self.edit_pattern_btn.clicked.connect(self.edit_pattern_requested)
        options_row.addWidget(self.edit_pattern_btn)
        suggestions_layout.addLayout(options_row)

        self.suggestions_list = QListWidget()
        self.suggestions_list.setFixedHeight(28)  # wird an die Anzahl angepasst
        self.suggestions_list.setToolTip(
            tr("Vorschlag anklicken, um Namen und Metadaten in die Felder unten zu übernehmen.\n"
            "Die zuletzt gewählte Art von Vorschlag steht beim nächsten Dokument ganz oben\n"
            "und wird automatisch als Dateiname vorgeschlagen.")
        )
        self.suggestions_list.itemClicked.connect(self._on_suggestion_clicked)
        self.suggestions_list.installEventFilter(self)
        suggestions_layout.addWidget(self.suggestions_list)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(tr("Neuen Dateinamen eingeben..."))
        self.name_input.setToolTip(
            tr("Neuer Dateiname für die PDF - wird beim Klick auf einen Zielordner übernommen.")
        )
        self.name_input.textChanged.connect(self._update_preview)
        # textEdited feuert nur bei Nutzereingaben, nicht bei setText()
        self.name_input.textEdited.connect(self._on_name_typed)
        font = QFont()
        font.setPointSize(11)
        self.name_input.setFont(font)
        name_layout.addWidget(self.name_input)

        # Vorschau
        self.preview_label = QLabel()
        stil(self.preview_label,
            "font-family: monospace; padding: 3px 6px; background-color: $gruen_flaeche; "
            "border: 1px solid $gruen_rand; border-radius: 3px; font-size: 11px;"
        )
        self.preview_label.setWordWrap(True)
        name_layout.addWidget(self.preview_label)

        self.warning_label = QLabel()
        stil(self.warning_label, "color: $rot; font-size: 10px;")
        self.warning_label.hide()
        name_layout.addWidget(self.warning_label)

        name_layout.addWidget(self.suggestions_box)
        detail_layout.addWidget(name_group)

        # Zustand aus der Config (Standard: eingeklappt), erst danach verbinden
        self._set_suggestion_count(0)
        self._apply_suggestions_expanded(self._config_suggestions_expanded())
        self.suggestions_toggle.toggled.connect(self._on_suggestions_toggled)

        # Metadaten
        self.metadata_group = QGroupBox(tr("Metadaten (werden am Dokument notiert)"))
        metadata_layout = QVBoxLayout(self.metadata_group)
        metadata_layout.setSpacing(3)
        metadata_layout.setContentsMargins(6, 4, 6, 6)

        # Statusanzeige: Quelle der Metadaten
        self.metadata_status_label = QLabel("")
        self.metadata_status_label.setStyleSheet("font-size: 10px; padding: 2px 4px; border-radius: 3px;")
        self.metadata_status_label.hide()
        metadata_layout.addWidget(self.metadata_status_label)

        # Issue #601/#606: E-Rechnung - Herkunft der Angaben und Warnungen zu den Summen
        self.erechnung_label = QLabel("")
        self.erechnung_label.setWordWrap(True)
        self.erechnung_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.erechnung_label.hide()
        self._erechnung_daten = None
        metadata_layout.addWidget(self.erechnung_label)

        self._metadata_inputs = {}
        # Grundstil je Feld - fuer die gruene Hervorhebung "neu gegenueber PDF"
        self._field_base_styles: dict[str, str] = {}
        melder.geaendert.connect(self._populate_suggestions)  # Listenfarben folgen dem Farbschema
        metadata_fields = [
            ("buchungsdatum", tr("Datum")),  # Issue #132
            ("steuerjahr", tr("Steuerjahr")),
            ("subject", tr("Kategorie")),
            ("korrespondent", tr("Korrespondent")),
            ("betrag_netto", tr("Betrag Netto")),
            ("betrag_brutto", tr("Betrag Brutto")),
            ("waehrung", tr("Währung")),
            ("mwst_satz", tr("MwSt-Satz")),
            ("iban", "IBAN"),
            ("einheit", tr("Einheit")),  # Issue #257
            ("steuerlich_absetzbar", tr("Absetzbar")),  # Issue #511
            ("standort", tr("Original")),  # Issue #593: wo das Papier-Original liegt
            ("frist", tr("Frist")),  # Issue #393: eigene Zeile mit Text und Knopf, nur bei eingeschaltetem Schalter
            ("schlagwoerter", tr("Schlagwörter")),  # Issue #231
            ("description", tr("Zusammenfassung")),
            ("notiz", tr("Notiz")),  # Issue #298
        ]
        # alle ausser Schlagwoertern, Zusammenfassung und Notiz (die laufen ueber die volle Breite)
        single_count = len(metadata_fields) - 3
        # Die Frist (letztes Einzelfeld) steht immer in einer eigenen Zeile unter den Paaren
        frist_row = single_count // 2  # = Zeilen fuer die uebrigen (single_count - 1) Felder, aufgerundet
        block_row = frist_row + 1  # Schlagwoerter, darunter Zusammenfassung und Notiz
        # Kurze Erklärung je Feld (Issue #51) - hilft neuen Nutzern, die
        # Bedeutung der Metadaten-Felder ohne Nachfragen zu verstehen.
        field_tooltips = {
            "buchungsdatum": self._DATE_TOOLTIP,
            "subject": tr("Kategorie des Dokuments (z.B. Rechnung, Vertrag)."),
            "korrespondent": (
                tr("Gegenpartei des Dokuments aus Ihrer Sicht: Absender fremder Post, bei eigenen\n"
                "Schreiben der Empfänger bzw. Vertragspartner (Person, Firma oder Behörde).\n"
                "Rechtsklick: alle Dokumente dieses Korrespondenten anzeigen.")
            ),
            "betrag_netto": tr("Rechnungsbetrag ohne MwSt."),
            "betrag_brutto": tr("Rechnungsbetrag inkl. MwSt."),
            "waehrung": tr("Währung des Betrags (z.B. EUR)."),
            "mwst_satz": tr("Mehrwertsteuersatz in Prozent (z.B. 19)."),
            "iban": tr("IBAN, falls im Dokument vorhanden."),
            "einheit": (
                tr("Wohnung bzw. Verbrauchsstelle, zu der das Dokument gehört (z. B. bei Strom, Gas,\n"
                "Nebenkosten) - kann von der Rechnungsanschrift abweichen.\n"
                "Beim Ablegen merkt sich das Programm den Ordner dieser Einheit.")
            ),
            "steuerjahr": tr("Steuerjahr, dem dieses Dokument zugeordnet wird."),
            "steuerlich_absetzbar": (
                tr("Ist der Beleg steuerlich absetzbar? Die Steuerauswertung (Extras) zählt den\n"
                "Bruttobetrag bei „ja“ unter „Summe absetzbar“, bei „teilweise“ in einer eigenen Spalte.")
            ),
            "standort": (
                tr("Wo das Papier-Original aufbewahrt wird, z. B. „Ordner 7, Keller“.\n"
                "Die Suche kann danach filtern. Beim Tippen erscheinen die zuletzt benutzten Orte.")
            ),
            "frist": (
                tr("Tag, bis zu dem dieses Dokument etwas verlangt, z. B. Zahlung oder Einspruch.\n"
                "Die KI trägt ihn ein, wenn er als Datum im Dokument steht; sie rechnet keine Fristen aus.\n"
                "Frei eintippen wie beim Datum (15.12.26); gespeichert wird JJJJ-MM-TT.")
            ),
            "schlagwoerter": (
                tr("Zusätzliche Themen neben dem Ordner, mehrere durch Komma getrennt.\n"
                "Ebenen mit Schrägstrich: „Steuer/Werbungskosten“ wird auch unter „Steuer“ gefunden.\n"
                "Beim Tippen erscheinen die schon benutzten Schlagwörter.")
            ),
            "description": tr("Kurze Zusammenfassung des Dokumentinhalts."),
            "notiz": (
                tr("Eigene Notiz zu diesem Dokument, z. B. „Kopie ans Finanzamt geschickt“.\n"
                "Wird von selbst am Dokument notiert, sobald Sie das Feld oder das Dokument verlassen,\n"
                "und wird von der Suche und vom Chat gefunden.")
            ),
        }

        # Zweispaltig, damit unten mehr Platz fuer die PDF-Vorschau bleibt:
        # Datum|Steuerjahr, Kategorie|Korrespondent, Netto|Brutto, Waehrung|MwSt,
        # IBAN|Einheit, Absetzbar (Issue #511)|Original (Issue #593), Frist (Issue #393, volle Breite);
        # Schlagwoerter und Zusammenfassung laufen ueber die volle Breite.
        grid = QGridLayout()
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(3)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)

        for idx, (field_key, field_label) in enumerate(metadata_fields):
            label = QLabel(f"{field_label}:")
            stil(label, "color: $grau_55; font-size: 10px;")

            if field_key in ("description", "notiz"):
                input_field = QPlainTextEdit()
                input_field.setStyleSheet("font-size: 11px; padding: 2px;")
                if field_key == "notiz":
                    input_field.setPlaceholderText(tr("Eigene Notiz, z. B. „Original beim Steuerberater“"))
                    input_field.setFixedHeight(42)  # zwei Zeilen
                    input_field.setTabChangesFocus(True)
                else:
                    input_field.setPlaceholderText(f"{field_label}...")
                    input_field.setFixedHeight(58)  # drei Zeilen
                label.setAlignment(Qt.AlignmentFlag.AlignTop)
                # unter den Paaren und den Schlagwoertern; die Notiz unter der Zusammenfassung
                row_idx = block_row + (2 if field_key == "notiz" else 1)
                grid.addWidget(label, row_idx, 0)
                grid.addWidget(input_field, row_idx, 1, 1, 3)
            elif field_key == "schlagwoerter":
                input_field = SchlagwortFeld()
                input_field.setPlaceholderText(tr("z. B. Steuer/Werbungskosten, Haus"))
                input_field.setStyleSheet("font-size: 10px; padding: 2px;")
                row_idx = block_row  # unter den Paaren und der Frist
                grid.addWidget(label, row_idx, 0)
                grid.addWidget(input_field, row_idx, 1, 1, 3)
            else:
                if field_key == "subject":
                    input_field = _CategoryCombo()  # Aufklappliste (Issue #110)
                    # Issue #381: Scrollen ueber das Feld hinweg aendert die Kategorie nicht
                    mausrad_schuetzen(input_field)
                elif field_key == "steuerlich_absetzbar":
                    input_field = _AbsetzbarCombo()  # Issue #511
                    mausrad_schuetzen(input_field)
                else:
                    input_field = QLineEdit()
                input_field.setPlaceholderText(f"{field_label}...")
                input_field.setStyleSheet("font-size: 10px; padding: 2px;")
                if field_key == "standort":
                    input_field.setPlaceholderText(tr("z. B. Ordner 7, Keller"))
                    self._standort_completer = QCompleter([], input_field)
                    self._standort_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
                    self._standort_completer.setFilterMode(Qt.MatchFlag.MatchContains)
                    input_field.setCompleter(self._standort_completer)
                if field_key == "buchungsdatum":
                    input_field.setPlaceholderText(tr("z. B. 3.5.24"))
                    # Vor dem allgemeinen textChanged-Handler: Steuerjahr nachziehen
                    input_field.textChanged.connect(self._on_date_field_changed)
                    input_field.editingFinished.connect(self._normalize_date_field)
                row_idx, col = divmod(idx, 2)
                # Die Frist laeuft in ihrer eigenen Zeile ueber die volle Breite
                span = 1
                if field_key == "frist":
                    row_idx, col, span = frist_row, 0, 3
                grid.addWidget(label, row_idx, col * 2)
                if field_key == "buchungsdatum":
                    # Feld + graue Deutung darunter (Issue #161)
                    cell = QWidget()
                    cell_layout = QVBoxLayout(cell)
                    cell_layout.setContentsMargins(0, 0, 0, 0)
                    cell_layout.setSpacing(1)
                    cell_layout.addWidget(input_field)
                    self._date_hint = QLabel("")
                    self._date_hint.setVisible(False)
                    cell_layout.addWidget(self._date_hint)
                    grid.addWidget(cell, row_idx, col * 2 + 1, 1, span)
                elif field_key == "frist":
                    grid.addWidget(self._frist_zeile_bauen(label, input_field), row_idx, col * 2 + 1, 1, span)
                else:
                    grid.addWidget(input_field, row_idx, col * 2 + 1, 1, span)

            tooltip = field_tooltips.get(field_key)
            if tooltip:
                input_field.setToolTip(tooltip)
            input_field.textChanged.connect(self._on_metadata_user_edit)
            self._metadata_inputs[field_key] = input_field
            self._field_base_styles[field_key] = input_field.styleSheet()
            if field_key == "korrespondent":
                input_field.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                input_field.customContextMenuRequested.connect(self._korrespondent_menue_zeigen)
            elif field_key == "notiz":
                input_field.installEventFilter(self)  # Feld verlassen: Notiz speichern (Issue #382)

        metadata_layout.addLayout(grid)
        self._load_standort_choices()
        self._frist_zeigen(fristen.aktiv())

        # Buttons: KI + Speichern
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        self.save_metadata_btn = QPushButton(tr("Metadaten speichern"))
        self.save_metadata_btn.setToolTip(
            tr("Angaben am Dokument notieren, ohne die Datei zu verschieben")
        )
        stil(self.save_metadata_btn,
            "QPushButton { background-color: $knopf_blau; color: $weiss_schrift; "
            "padding: 3px 10px; border: none; border-radius: 3px; font-size: 10px; }"
            "QPushButton:hover { background-color: $knopf_blau_hover; }"
            "QPushButton:disabled { background-color: $grau_bd; color: $grau_77; }"
        )
        self.save_metadata_btn.clicked.connect(self.save_metadata_requested)
        btn_row.addWidget(self.save_metadata_btn)

        self.rename_and_save_btn = QPushButton(tr("Umbenennen + Metadaten speichern"))
        self.rename_and_save_btn.setToolTip(
            tr("Dateinamen aktualisieren UND Angaben am Dokument notieren, ohne die Datei zu verschieben")
        )
        stil(self.rename_and_save_btn,
            "QPushButton { background-color: $knopf_gruen; color: $weiss_schrift; "
            "padding: 3px 10px; border: none; border-radius: 3px; font-size: 10px; }"
            "QPushButton:hover { background-color: $knopf_gruen_hover; }"
            "QPushButton:disabled { background-color: $grau_bd; color: $grau_77; }"
        )
        self.rename_and_save_btn.clicked.connect(self.rename_and_save_metadata_requested)
        btn_row.addWidget(self.rename_and_save_btn)

        self.llm_btn = QPushButton(tr("KI-Metadaten neu generieren"))
        self.llm_btn.setToolTip(
            tr("Metadaten und Dateinamen per KI erneut aus dem PDF-Text vorschlagen lassen")
        )
        stil(self.llm_btn,
            "QPushButton { background-color: $knopf_lila; color: $weiss_schrift; "
            "padding: 3px 10px; border: none; border-radius: 3px; font-size: 10px; }"
            "QPushButton:hover { background-color: $knopf_lila_hover; }"
            "QPushButton:disabled { background-color: $grau_bd; }"
        )
        self.llm_btn.clicked.connect(self._request_llm_metadata)
        btn_row.addWidget(self.llm_btn)
        metadata_layout.addLayout(btn_row)

        detail_layout.addWidget(self.metadata_group)

        # Der Schalter "Nur verschieben" samt Hinweiszeile ist entfernt (Issue
        # #100): reines Verschieben geht per Drag & Drop oder Kontextmenue.
        detail_layout.addStretch()

        self.detail_container.hide()
        layout.addWidget(self.detail_container)

        # Suchergebnis-Bereich (Phase 17)
        self.search_container = QWidget()
        search_layout = QVBoxLayout(self.search_container)
        search_layout.setContentsMargins(0, 0, 0, 0)

        self.search_header = QLabel(tr("Suchergebnisse"))
        stil(self.search_header,
            "font-size: 13px; font-weight: bold; padding: 6px; "
            "background-color: $blau_flaeche; border-radius: 3px;"
        )
        search_layout.addWidget(self.search_header)

        self.search_results_list = QListWidget()
        self.search_results_list.setStyleSheet("font-size: 11px;")
        self.search_results_list.setToolTip(tr("Doppelklick öffnet das Dokument im Standardprogramm."))
        self.search_results_list.itemDoubleClicked.connect(self._on_search_result_double_clicked)
        search_layout.addWidget(self.search_results_list)

        self.search_container.hide()
        layout.addWidget(self.search_container)

        scroll.setWidget(container)

        # PDF-Vorschau unten (Issue #74): vertikaler Splitter, oben die
        # Details, unten die Seitenansicht der ausgewählten PDF
        self.preview = PdfPreviewWidget(self, compact=True)
        self.preview.setToolTip(
            tr("Vorschau der ausgewählten PDF.\n"
            "Doppelklick auf die Seite oder „Groß“ öffnet die große Ansicht.")
        )
        self.preview.enlarge_requested.connect(self.enlarge_preview_requested)
        self.preview.open_external_requested.connect(self.open_pdf_external_requested)
        # Markierten Text aus der Vorschau in ein Metadaten-Feld (Issue #109)
        self.preview.apply_text_requested.connect(self._on_preview_text_applied)

        # Issue #355: Zeigt die Vorschau die Hauptquelle einer Chat-Antwort statt der
        # ausgewaehlten PDF, steht darueber eine Leiste mit Knopf zurueck zur Auswahl
        self.chat_quelle_leiste = QFrame()
        self.chat_quelle_leiste.setObjectName("chatQuelleLeiste")
        stil(self.chat_quelle_leiste,
            "#chatQuelleLeiste { background-color: $blau_flaeche; border-radius: 3px; }"
        )
        leiste = QHBoxLayout(self.chat_quelle_leiste)
        leiste.setContentsMargins(6, 3, 6, 3)
        self.chat_quelle_label = QLabel()
        # Lange Dateinamen werden abgeschnitten statt das Panel zu verbreitern (Tooltip: ganzer Pfad)
        self.chat_quelle_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.chat_quelle_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        leiste.addWidget(self.chat_quelle_label, 1)
        # Ordner der Quelle im Explorer/Finder zeigen (Datei markiert)
        from src.gui.pfad_aktionen import zeigen_text
        self.chat_quelle_ordner_btn = QPushButton("📂")
        self.chat_quelle_ordner_btn.setToolTip(zeigen_text())
        self.chat_quelle_ordner_btn.clicked.connect(self._chat_quelle_im_ordner_zeigen)
        leiste.addWidget(self.chat_quelle_ordner_btn)
        self.zurueck_zur_auswahl_btn = QPushButton(tr("Zurück zur ausgewählten PDF"))
        self.zurueck_zur_auswahl_btn.setToolTip(
            tr("Die Vorschau zeigt wieder die links ausgewählte PDF.")
        )
        self.zurueck_zur_auswahl_btn.clicked.connect(self.zurueck_zur_auswahl)
        leiste.addWidget(self.zurueck_zur_auswahl_btn)
        self.chat_quelle_leiste.hide()

        self.vorschau_bereich = QWidget()
        vorschau_layout = QVBoxLayout(self.vorschau_bereich)
        vorschau_layout.setContentsMargins(0, 0, 0, 0)
        vorschau_layout.setSpacing(2)
        vorschau_layout.addWidget(self.chat_quelle_leiste)
        vorschau_layout.addWidget(self.preview, 1)

        self.splitter = QSplitter(Qt.Orientation.Vertical, self)
        self.splitter.addWidget(scroll)
        self.splitter.addWidget(self.vorschau_bereich)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setCollapsible(0, False)
        self.splitter.setSizes([440, 400])

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(self.splitter)

    # === Öffentliche Methoden ===

    def set_pdf(
        self,
        pdf_path: Path,
        suggestions: list[RenameSuggestion],
        extracted_text: str = "",
        keywords: list[str] = None,
        detected_date: str = None,
    ):
        """Befüllt das Panel mit Daten für eine ausgewählte PDF."""
        from src.utils.timing import StepTimer

        # Schritte einzeln ins Log (ab 100 ms), damit ein langsamer Klick die Ursache nennt
        timer = StepTimer("Detail")
        self.notiz_sichern()  # Issue #382: die Notiz des bisherigen Dokuments geht nicht verloren
        # Issue #355: Frische KI-Vorschlaege fuer dieselbe PDF verdraengen eine gezeigte Chat-Quelle nicht
        vorschau_behalten = self._chat_quelle is not None and pdf_path == self._current_pdf
        self._current_pdf = pdf_path
        self._suggestions = suggestions or []
        self._text = extracted_text or ""
        self._detected_date = detected_date
        self._has_learned_overrides = False
        jahr = bezugsjahr(extracted_text or "")
        self._bezugsjahr = str(jahr) if jahr else ""
        self._kein_text_zeigen(pdf_path, self._text)
        self.mail_anhaenge_zeigen(pdf_path)

        if not vorschau_behalten:
            self._vorschau_laden(pdf_path)
        # Header: Name und Ordner der ausgewaehlten PDF (nach der Vorschau, damit der
        # Chat links das Dokument erfaehrt, das die Vorschau nun zeigt)
        self.header_setzen(pdf_path)
        timer.step("vorschau")

        # Metadaten vorbefüllen
        self._metadata = {}
        self._erechnung_anzeigen(None)  # Issue #601: zeigt der Hintergrund-Leser wieder, wenn noetig

        # 1. Gespeicherte XMP-Metadaten werden im Hintergrund gelesen und danach
        #    nachgetragen (siehe _on_pdf_metadata_read). Bis dahin: Basis aus Analyse.
        self._saved_metadata_snapshot = {}
        self._pdf_field_keys = set()
        pdf_had_data = False
        self._start_metadata_reader(pdf_path)
        timer.step("xmp_start")

        # 2. Nur wenn keine PDF-Metadaten vorhanden: Basis aus Analyse
        if not pdf_had_data:
            if keywords:
                self._metadata["subject"] = keywords[0].capitalize()
            # Erkanntes Datum ins Feld "Datum" (Issue #132); die KI darf es
            # mit ihrem "datum" ueberschreiben, das Steuerjahr folgt unten
            if detected_date and is_iso_date(str(detected_date)[:10]):
                self._metadata["buchungsdatum"] = str(detected_date)[:10]

            # LLM-Metadaten
            ki_beteiligt = False
            for s in self._suggestions:
                if s.metadata:
                    self._metadata.update(s.metadata)
                    ki_beteiligt = _von_ki(s)
                    break

            # Bekannter Korrespondent im Text (Issue #109): die vom Nutzer
            # gelernte Schreibweise schlaegt den KI-Vorschlag - aber nicht, wenn
            # die KI einen anderen Absender nennt, der selbst im Dokument steht
            # (dann ist der bekannte Name nur erwaehnt, z. B. die Bank im Fuss)
            known = self._known_korrespondent(extracted_text, self._metadata.get("korrespondent"))
            if known:
                self._metadata["korrespondent"] = known
            elif self._metadata.get("korrespondent"):
                # Issue #160: Alias bzw. gleichwertige Schreibweise -> Schreibweise der Verwaltung
                self._metadata["korrespondent"] = self._kanonisch(self._metadata["korrespondent"])
            timer.step("korrespondent")

            # Gelernte Korrespondent-Zuordnungen
            korrespondent = self._metadata.get("korrespondent")
            if korrespondent:
                try:
                    from src.utils.database import get_database
                    learned = _ohne_absetzbar(get_database().get_korrespondent_metadata(korrespondent))
                    if learned:
                        self._metadata.update(learned)
                        self._has_learned_overrides = True
                except Exception:
                    pass
            timer.step("gelernt")

            # Issue #254: Nennt das Dokument sein Bezugsjahr ("Bescheid fuer
            # 2020"), ist das das Steuerjahr - auch wenn die KI das Briefjahr liefert
            if self._bezugsjahr:
                self._metadata["steuerjahr"] = self._bezugsjahr

            # Steuerjahr = Jahr des Dokumentdatums, solange weder KI noch
            # Gelerntes ein Jahr gesetzt haben (Issue #132)
            self._derive_steuerjahr_into(self._metadata)

            # Metadaten-Felder befüllen und Quelle setzen
            self._loading_metadata = True
            self._apply_metadata_to_fields()
            self._loading_metadata = False
            if any(self._metadata.values()):
                # Issue #552: "KI-Vorschlag" nur, wenn die KI wirklich geantwortet hat
                self._metadata_source = "llm" if ki_beteiligt else "erkannt"
            else:
                self._metadata_source = None
            timer.step("felder")

        # Vorschläge befüllen (nach den Metadaten: die Muster-Vorschlaege
        # rendern aus den Feldern)
        self._load_category_choices()
        timer.step("kategorien")
        self._load_schlagwort_choices()
        timer.step("schlagwoerter")
        self.refresh_settings()
        self._populate_suggestions()
        timer.step("vorschlaege")

        # GroupBox-Titel
        if self._erechnung_daten is not None:  # Issue #601: Leser war schon fertig
            self.metadata_group.setTitle(_erechnung_titel())
        elif self._has_learned_overrides:
            self.metadata_group.setTitle(tr("Metadaten (gelernt + am Dokument notiert)"))
        else:
            self.metadata_group.setTitle(tr("Metadaten (werden am Dokument notiert)"))

        self._refresh_save_btn()

        # Obersten Vorschlag (= zuletzt gewaehlte Art, Issue #106) als Name setzen
        self._auto_name = ""
        self.name_input.setText("")
        self._apply_top_suggestion()

        # UI umschalten
        self.placeholder.hide()
        self.search_container.hide()
        self.detail_container.show()
        timer.step("rest")
        timer.done()

    def _kein_text_zeigen(self, pdf_path: Optional[Path], text: str) -> None:
        """Hinweis "Kein Text gefunden" fuer PDFs und Bilder ohne lesbaren Text (Issue #632)."""
        from src.core.bild_convert import ist_bild_datei
        from src.core.kein_inhalt import hat_lesbaren_text

        bild = pdf_path is not None and ist_bild_datei(pdf_path)
        pdf = pdf_path is not None and pdf_path.suffix.lower() == ".pdf"
        if not (bild or pdf) or hat_lesbaren_text(text):
            self.kein_text_widget.hide()
            return
        if bild:
            self.kein_text_label.setText(tr("Kein Text gefunden – In PDF umwandeln (mit Texterkennung)?"))
        else:
            self.kein_text_label.setText(
                tr("Kein Text gefunden – die KI wurde nicht gefragt, Vorschläge nur aus Dateiname und Datum."))
        self.kein_text_btn.setVisible(bild)
        self.kein_text_widget.show()

    def mail_anhaenge_zeigen(self, pdf_path: Optional[Path]) -> None:
        """Knopf "PDF-Anhänge in den Scan-Ordner legen", nur bei einer Mail mit PDF-Anhaengen (Issue #642)."""
        from src.core import eml_ansicht

        anzahl = eml_ansicht.pdf_anhang_anzahl(pdf_path) if pdf_path is not None and eml_ansicht.ist_mail(pdf_path) else 0
        if not anzahl:
            self.mail_anhaenge_widget.hide()
            return
        self.mail_anhaenge_label.setText(
            tr("📎 1 PDF-Anhang") if anzahl == 1 else tr("📎 {anzahl} PDF-Anhänge").format(anzahl=anzahl))
        self.mail_anhaenge_widget.show()

    def _mail_anhaenge_herauslegen(self) -> None:
        if self._current_pdf is not None:
            self.anhaenge_herauslegen_requested.emit(self._current_pdf)

    def _kein_text_umwandeln(self) -> None:
        if self._current_pdf is not None:
            self.bild_umwandeln_requested.emit(self._current_pdf)

    def ocr_zeitgrenze_zeigen(self, seiten) -> None:
        """Hinweis, dass die Texterkennung zu lange dauerte und ``seiten`` in den Vorschlaegen fehlen (Issue #415)."""
        seiten = sorted(set(seiten or ()))
        if not seiten:
            self.ocr_zeitgrenze_label.hide()
            return
        if len(seiten) == 1:
            text = tr("Texterkennung dauerte zu lange, Vorschläge ohne Seite {seite}").format(seite=seiten[0])
        elif seiten[-1] - seiten[0] == len(seiten) - 1:
            text = tr("Texterkennung dauerte zu lange, Vorschläge ohne Seiten {von} bis {bis}").format(
                von=seiten[0], bis=seiten[-1])
        else:
            text = tr("Texterkennung dauerte zu lange, Vorschläge ohne Seiten {seiten}").format(
                seiten=", ".join(str(nr) for nr in seiten))
        self.ocr_zeitgrenze_label.setText(text)
        self.ocr_zeitgrenze_label.show()

    def show_search_results(self, results: list[dict]):
        """Zeigt Suchergebnisse an."""
        self.placeholder.hide()
        self.detail_container.hide()
        self.search_container.show()

        self.search_header.setText(tr("Suchergebnisse ({anzahl} Treffer)").format(anzahl=len(results)))
        self.search_results_list.clear()

        for r in results:
            filename = r.get("filename", "?")
            korrespondent = r.get("korrespondent", "")
            kategorie = r.get("kategorie", "")
            betrag = r.get("betrag", "")
            steuerjahr = r.get("steuerjahr", "")
            target = r.get("target_folder", "")
            snippet = r.get("text_snippet", "")
            # Phase 3 (Issue #25): pdf_id aus dem DB-Dict (32-stellige
            # Hex-UUID). Optional - nicht-gesetzte Werte werden
            # toleriert (alter Aufruf).
            pdf_id = r.get("pdf_id", "") or ""

            # Mehrzeilige Anzeige
            line1 = filename
            details = []
            if korrespondent:
                details.append(korrespondent)
            if kategorie:
                details.append(kategorie)
            if betrag:
                # Issue #485: die Waehrung des Dokuments, nicht fest EUR
                details.append(f"{betrag} {r.get('waehrung') or ''}".strip())
            if steuerjahr:
                details.append(f"SJ {steuerjahr}")
            line2 = " | ".join(details) if details else ""
            line3 = tr("Ordner: {target}").format(target=target) if target else ""
            # Phase 3 (Issue #25): ID-Zeile mit gekuerzter pdf_id (falls
            # vorhanden). Vollstaendige UUID steht im toolTip.
            if pdf_id:
                short_id = pdf_id[:8] if len(pdf_id) >= 8 else pdf_id
                line4 = tr("ID: {short_id}…").format(short_id=short_id)
            else:
                line4 = ""

            display = line1
            if line2:
                display += f"\n  {line2}"
            if line3:
                display += f"\n  {line3}"
            if line4:
                display += f"\n  {line4}"
            if snippet:
                # >>> und <<< aus FTS5-Snippet entfernen
                clean_snippet = snippet.replace(">>>", "[").replace("<<<", "]")
                display += f"\n  ...{clean_snippet}..."

            item = QListWidgetItem(display)
            item.setData(Qt.ItemDataRole.UserRole, r.get("file_path", ""))
            # Phase 3 (Issue #25): toolTip enthaelt den vollstaendigen
            # Pfad UND die pdf_id (falls vorhanden). Damit der
            # Anwender die UUID per Hover einsehen / kopieren kann.
            tooltip = r.get("file_path", "")
            if pdf_id:
                tooltip = f"{tooltip}\npdf_id: {pdf_id}" if tooltip else f"pdf_id: {pdf_id}"
            item.setToolTip(tooltip)
            self.search_results_list.addItem(item)

    def _on_search_result_double_clicked(self, item: QListWidgetItem):
        """Öffnet ein Suchergebnis (integrierte Vorschau oder extern, je Einstellung)."""
        file_path = item.data(Qt.ItemDataRole.UserRole)
        if not file_path:
            return
        path = Path(file_path)
        if not path.exists():
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self, tr("Datei nicht gefunden"),
                tr("Die Datei existiert nicht mehr:\n{file_path}").format(file_path=file_path)
            )
            return
        self.open_pdf_requested.emit(path)

    def clear(self):
        """Leert das Panel (kein PDF ausgewählt)."""
        self.notiz_sichern()  # Issue #382
        self._current_pdf = None
        self._text = ""
        self._suggestions = []
        self._metadata = {}
        self._metadata_source = None
        self._saved_metadata_snapshot = {}
        self._name_from_list = False
        self._name_kind = None
        self._auto_name = ""
        self._date_prev_iso = None
        self._date_invalid = False
        self._chat_quelle_beenden()
        self.preview.clear()
        self.header_label.clear()
        self.header_label.setToolTip("")
        self.vorschau_dokument_geaendert.emit(None)

        self.name_input.clear()
        self.suggestions_list.clear()
        self._set_suggestion_count(0)
        self.preview_label.clear()
        self.warning_label.hide()
        self.ocr_zeitgrenze_label.hide()
        self.kein_text_widget.hide()
        self.mail_anhaenge_widget.hide()
        self.metadata_status_label.hide()
        self._erechnung_anzeigen(None)  # Issue #601
        for widget in self._metadata_inputs.values():
            if isinstance(widget, QPlainTextEdit):
                widget.clear()
            else:
                widget.clear()

        self.detail_container.hide()
        self.search_container.hide()
        self.placeholder.show()

    def get_new_name(self) -> Optional[str]:
        """Gibt den bereinigten Dateinamen zurück (mit .pdf) oder None."""
        from src.utils.filename_sanitizer import sanitize_filename
        return sanitize_filename(self.name_input.text()) or None

    def get_metadata(self) -> dict:
        """Gibt die aktuellen Metadaten zurück."""
        metadata = {}
        for field_key, input_field in self._metadata_inputs.items():
            if isinstance(input_field, QPlainTextEdit):
                value = input_field.toPlainText().strip()
            else:
                value = input_field.text().strip()
            if field_key in ("frist", "frist_text") and not self._frist_aktiv:
                continue  # Issue #393: ausgeschaltet - die Frist der Datei bleibt unberuehrt
            if field_key in ("buchungsdatum", "frist"):
                # Nur ein lesbares Datum wird gespeichert - als JJJJ-MM-TT
                value = _datum_iso(value) or ""
            elif field_key == "frist_text":
                value = fristen.text_saeubern(value)
            elif field_key == "schlagwoerter":
                # Normalform: "Steuer/Werbungskosten, Haus" (ohne doppelte, ohne leere Eintraege)
                # Neu getippte Eintraege in der schon vorhandenen Schreibweise (Issue #314); was das
                # Dokument schon traegt, bleibt unveraendert
                value = schlagwort_regeln.als_text(schlagwort_regeln.angleichen(
                    schlagwort_regeln.aus_eingabe(value), self._schlagwort_wahl or [],
                    behalten=self._saved_metadata_snapshot.get("schlagwoerter")))
            if value:
                metadata[field_key] = value
        if "frist" not in metadata:
            metadata.pop("frist_text", None)  # ohne Frist kein Text zur Frist
        return metadata

    def current_date(self) -> Optional[str]:
        """Datum aus dem Feld "Datum" als JJJJ-MM-TT (None, wenn leer oder unlesbar)."""
        widget = self._metadata_inputs.get("buchungsdatum")
        if widget is None:
            return None
        return _datum_iso(widget.text())

    def has_user_edits(self) -> bool:
        """True, wenn der Nutzer Dateiname oder Metadaten selbst geaendert hat.

        Wird genutzt, um das Panel nicht ueber Nutzereingaben hinweg zu
        aktualisieren, wenn spaeter KI-Vorschlaege aus dem Hintergrund eintreffen.
        """
        if self._metadata_source == "user":
            return True
        return self.name_input.text().strip() != self._auto_name

    def hat_gespeicherte_schlagwoerter(self) -> bool:
        """Stehen in der angezeigten PDF Schlagwoerter? Dann heisst ein leeres Feld "entfernen"."""
        return bool(self._saved_metadata_snapshot.get("schlagwoerter"))

    def hat_gespeicherte_notiz(self) -> bool:
        """Steht in der angezeigten PDF eine Notiz? Dann heisst ein leeres Feld "entfernen" (Issue #298)."""
        return bool(self._saved_metadata_snapshot.get("notiz"))

    # --- Feld "Frist" (Issue #393) --------------------------------------- #

    def _frist_zeile_bauen(self, label: QLabel, datum_feld: QLineEdit) -> QWidget:
        """Zeile "Frist": Datum, kurzer Text ("Einspruch bis") und der Knopf „In den Kalender“."""
        zelle = QWidget()
        zeile = QHBoxLayout(zelle)
        zeile.setContentsMargins(0, 0, 0, 0)
        zeile.setSpacing(4)
        datum_feld.setPlaceholderText(tr("z. B. 15.12.26"))
        datum_feld.setMaximumWidth(96)
        datum_feld.editingFinished.connect(self._frist_normalisieren)
        datum_feld.textChanged.connect(self._frist_knopf_aktualisieren)
        zeile.addWidget(datum_feld)

        text_feld = QLineEdit()
        text_feld.setPlaceholderText(tr("wofür, z. B. Einspruch bis"))
        text_feld.setMaxLength(fristen.TEXT_MAX_ZEICHEN)
        text_feld.setStyleSheet("font-size: 10px; padding: 2px;")
        text_feld.setToolTip(tr("Kurz, was bis zu diesem Tag zu tun ist, z. B. „Zahlung bis“ oder „Einspruch bis“.\n"
                                "Steht im Titel des Kalendertermins."))
        text_feld.textChanged.connect(self._on_metadata_user_edit)
        self._metadata_inputs["frist_text"] = text_feld
        self._field_base_styles["frist_text"] = text_feld.styleSheet()
        zeile.addWidget(text_feld, 1)

        self.frist_kalender_btn = QPushButton(tr("In den Kalender"))
        self.frist_kalender_btn.setToolTip(
            tr("Erzeugt einen ganztägigen Termin am Tag der Frist mit Erinnerung am Vortag (Datei .ics)\n"
               "und öffnet ihn im Kalenderprogramm dieses Rechners, z. B. Outlook, Apple Kalender\n"
               "oder Thunderbird. Dort bestätigen Sie den Termin.")
        )
        self.frist_kalender_btn.setStyleSheet("font-size: 10px; padding: 2px 8px;")
        self.frist_kalender_btn.setEnabled(False)
        self.frist_kalender_btn.clicked.connect(self._frist_in_kalender)
        zeile.addWidget(self.frist_kalender_btn)
        self._frist_widgets = (label, zelle)
        return zelle

    def _frist_zeigen(self, aktiv: bool) -> None:
        """Zeile "Frist" nur zeigen, wenn die Fristen-Erkennung in den Einstellungen an ist."""
        self._frist_aktiv = bool(aktiv)
        for widget in getattr(self, "_frist_widgets", ()):
            widget.setVisible(self._frist_aktiv)

    def _frist_normalisieren(self) -> None:
        """Nach der Eingabe: "15.12.26" -> "2026-12-15"; Unlesbares bleibt stehen."""
        widget = self._metadata_inputs.get("frist")
        iso = _datum_iso(widget.text()) if widget is not None else None
        if iso and widget.text().strip() != iso:
            widget.setText(iso)

    def _frist_knopf_aktualisieren(self, *_args) -> None:
        widget = self._metadata_inputs.get("frist")
        self.frist_kalender_btn.setEnabled(
            self._current_pdf is not None and widget is not None and _datum_iso(widget.text()) is not None)

    def frist_termin(self) -> Optional[dict]:
        """Angaben fuer den Kalendertermin zur Frist im Feld; None ohne Dokument oder lesbares Datum."""
        widget = self._metadata_inputs.get("frist")
        iso = _datum_iso(widget.text()) if widget is not None else None
        if not iso or self._current_pdf is None or not self._frist_aktiv:
            return None
        pdf = self._current_pdf
        name = self.get_new_name() or pdf.name
        return {
            "frist": iso,
            "titel": fristen.termin_titel(self._metadata_inputs["frist_text"].text(),
                                          self._metadata_inputs["korrespondent"].text(), name),
            "beschreibung": tr("Dokument: {name}\nOrdner: {ordner}").format(name=name, ordner=pdf.parent),
            "kennung": name,
        }

    def _frist_in_kalender(self) -> None:
        termin = self.frist_termin()
        if termin:
            self.frist_kalender_requested.emit(termin)

    def hat_gespeicherte_frist(self) -> bool:
        """Steht in der angezeigten PDF eine Frist? Dann heisst ein leeres Feld "entfernen"."""
        return self._frist_aktiv and bool(self._saved_metadata_snapshot.get("frist"))

    def mit_frist_leerung(self, metadata: dict) -> dict:
        """Metadaten zum Speichern: eine geleerte Frist bzw. ihr geleerter Text als ``""`` (= entfernen),
        ebenso ein geleerter Standort des Originals (Issue #593)."""
        metadata = dict(metadata or {})
        if "standort" not in metadata and self._saved_metadata_snapshot.get("standort"):
            metadata["standort"] = ""
        if not self._frist_aktiv:
            return metadata
        if "frist" not in metadata:
            if self._saved_metadata_snapshot.get("frist"):
                metadata["frist"] = ""
        elif "frist_text" not in metadata and self._saved_metadata_snapshot.get("frist_text"):
            metadata["frist_text"] = ""
        return metadata

    # --- Notiz speichert sich von selbst (Issue #382; Feld verlassen: eventFilter) --- #

    def notiz_sichern(self) -> None:
        """Weicht die Notiz von der gespeicherten ab, wird sie gespeichert (Signal ans Hauptfenster).

        Nur die Notiz: die uebrigen Felder bleiben, bis "Metadaten speichern" oder das Verschieben
        sie schreibt. Ein leeres Feld entfernt eine gespeicherte Notiz.
        """
        pdf = self._current_pdf
        feld = self._metadata_inputs.get("notiz")
        if pdf is None or feld is None or self._loading_metadata:
            return
        text = feld.toPlainText().strip()
        if text == (self._saved_metadata_snapshot.get("notiz") or ""):
            return
        self.notiz_speichern_requested.emit(pdf, text)

    def notiz_gespeichert(self, pdf_path: Path, text: str) -> None:
        """Nach dem Schreiben: die Notiz gilt als gespeichert, die uebrigen Felder bleiben, wie sie sind."""
        if pdf_path != self._current_pdf:
            return
        text = (text or "").strip()
        if text:
            self._saved_metadata_snapshot["notiz"] = text
            self._pdf_field_keys.add("notiz")
        else:
            self._saved_metadata_snapshot.pop("notiz", None)
            self._pdf_field_keys.discard("notiz")
        if self._saved_metadata_snapshot and self.get_metadata() == self._saved_metadata_snapshot:
            self._metadata_source = "pdf"
        self._refresh_save_btn()

    def get_current_pdf(self) -> Optional[Path]:
        """Gibt den Pfad der aktuell angezeigten PDF zurück."""
        return self._current_pdf

    # --- Hauptquelle einer Chat-Antwort in der Vorschau (Issue #355) --- #

    def chat_quelle_zeigen(self, pfad: Path) -> None:
        """Zeigt die Hauptquelle einer Chat-Antwort in der Vorschau; Auswahl und Felder bleiben.

        Ist eine PDF ausgewaehlt, erscheint ueber der Vorschau eine Leiste mit dem Namen der
        Quelle und dem Knopf "Zurück zur ausgewählten PDF". Ist die Quelle die Auswahl selbst,
        zeigt die Vorschau einfach wieder die Auswahl.
        """
        pfad = Path(pfad)
        if self._current_pdf is None:
            self._chat_quelle_beenden()
            self.preview.load_pdf(pfad)
            self.vorschau_dokument_geaendert.emit(pfad)
            return
        if pfad == self._current_pdf:
            self.zurueck_zur_auswahl()
            return
        self._chat_quelle = pfad
        self.chat_quelle_label.setText(
            tr("Quelle der Chat-Antwort: {name}").format(name=pfad.name)
            + "\n" + tr("Liegt in: {ordner}").format(ordner=pfad.parent)
        )
        self.chat_quelle_label.setToolTip(str(pfad))
        self.chat_quelle_leiste.show()
        self.preview.load_pdf(pfad)
        self.vorschau_dokument_geaendert.emit(pfad)

    def header_setzen(self, pdf_path: Path) -> None:
        """Kopfzeile oben in der Mitte: Name und Ordner der ausgewaehlten PDF.

        Wie links in der Ansicht "Sortieren" soll auch bei einer Suche oder im Chat zu sehen
        sein, wo das Dokument gerade liegt.
        """
        pdf_path = Path(pdf_path)
        self.header_label.setText(
            tr("Original: {name}").format(name=pdf_path.name)
            + "\n" + tr("Ordner: {ordner}").format(ordner=pdf_path.parent)
        )
        self.header_label.setToolTip(str(pdf_path))
        if self._current_pdf is not None and self._chat_quelle is None:
            self.vorschau_dokument_geaendert.emit(pdf_path)

    def _chat_quelle_im_ordner_zeigen(self) -> None:
        if self._chat_quelle is not None:
            from src.gui.pfad_aktionen import im_dateimanager_zeigen
            im_dateimanager_zeigen(self._chat_quelle)

    def zeigt_chat_quelle(self) -> bool:
        """Zeigt die Vorschau gerade eine Chat-Quelle statt der ausgewaehlten PDF?"""
        return self._chat_quelle is not None

    def zurueck_zur_auswahl(self) -> None:
        """Knopf "Zurück zur ausgewählten PDF": die Vorschau zeigt wieder die Auswahl."""
        self._chat_quelle_beenden()
        if self._current_pdf is not None:
            self._vorschau_laden(self._current_pdf)
            self.vorschau_dokument_geaendert.emit(self._current_pdf)

    def _chat_quelle_beenden(self) -> None:
        self._chat_quelle = None
        self.chat_quelle_leiste.hide()

    def _vorschau_laden(self, pdf_path: Path):
        """Vorschau unten nachladen (Issue #74) - liest im Hintergrund."""
        self._chat_quelle_beenden()  # Issue #355: eine neue Auswahl verdraengt die Chat-Quelle
        if ist_office_datei(pdf_path):
            self.preview.show_message(tr("Vorschau wird erstellt …"))
            self.office_preview_requested.emit(pdf_path)
        else:
            self.preview.load_pdf(pdf_path)

    def _start_metadata_reader(self, pdf_path: Path):
        """Startet das Hintergrund-Lesen der XMP-Metadaten fuer pdf_path."""
        reader = _PdfMetadataReader(pdf_path, self)
        reader.finished_meta.connect(self._on_pdf_metadata_read)
        reader.finished.connect(reader.deleteLater)
        self._metadata_reader = reader
        reader.start()

    def _on_pdf_metadata_read(self, pdf_path: Path, pdf_meta, rechnung=None):
        """Traegt gelesene PDF-Metadaten nach - nur, wenn die PDF noch ausgewaehlt ist."""
        if self._current_pdf != pdf_path:
            return
        self._erechnung_anzeigen(rechnung)  # Issue #601/#606, auch wenn der Nutzer schon editiert
        if self._metadata_source == "user":
            return  # Nutzer hat inzwischen editiert - nicht ueberschreiben
        self._apply_pdf_metadata(pdf_meta)
        if self._saved_metadata_snapshot:
            self.metadata_group.setTitle(tr("Metadaten (am Dokument notiert, dort gelesen)"))
            self._populate_suggestions()  # Muster-Vorschlaege mit den PDF-Werten
            if not self.has_user_edits():
                self._apply_top_suggestion()
        if rechnung is not None:
            self.metadata_group.setTitle(_erechnung_titel())

    def load_metadata_from_pdf(self, pdf_path: Path):
        """Liest XMP-Metadaten synchron aus der PDF und befüllt die Felder (Tests/Sonderfaelle)."""
        try:
            from src.core.erechnung import metadaten_lesen
            pdf_meta, rechnung = metadaten_lesen(pdf_path)
        except Exception:
            pdf_meta, rechnung = None, None
        self._erechnung_anzeigen(rechnung)
        self._apply_pdf_metadata(pdf_meta)

    def _erechnung_anzeigen(self, rechnung) -> None:
        """Issue #601/#606: Hinweis "E-Rechnung" mit Rechnungsnummer und Warnungen zu den Summen; None blendet aus."""
        self._erechnung_daten = rechnung
        label = self.erechnung_label
        if rechnung is None:
            label.hide()
            return
        if self._current_pdf is not None and self._current_pdf.suffix.lower() == ".xml":  # reine XRechnung
            text = tr("E-Rechnung{nummer}: Die Angaben stammen aus der XML-Datei. Sie ist das Original und bleibt "
                      "unverändert; die Vorschau zeigt nur eine lesbare Ansicht. Was Sie speichern, steht nur im "
                      "Suchindex.")
        else:
            text = tr("E-Rechnung{nummer}: Die Angaben stammen aus der eingebetteten Rechnung. Die Datei bleibt "
                      "unverändert; was Sie speichern, steht nur im Suchindex.")
        text = text.format(nummer=f" {rechnung.nummer}" if rechnung.nummer else "")
        if rechnung.warnungen:
            text += "\n" + tr("Achtung:") + " " + " ".join(rechnung.warnungen)
            stil(label, "font-size: 10px; padding: 2px 6px; border-radius: 3px; "
                        "background-color: $hinweis_flaeche; color: $orange_text_kraeftig;")
        else:
            stil(label, "font-size: 10px; padding: 2px 6px; border-radius: 3px; "
                        "background-color: $blau_flaeche; color: $blau_text;")
        label.setText(text)
        label.show()

    def feld_leeren(self, key: str) -> None:
        """Issue #602: Ein Feld, das Strg+Z nach "Feld für alle setzen" aus der Datei entfernt hat,
        auch im Panel leeren (``load_metadata_from_pdf`` setzt nur vorhandene Werte)."""
        self._metadata.pop(key, None)
        self._saved_metadata_snapshot.pop(key, None)
        self._pdf_field_keys.discard(key)
        widget = self._metadata_inputs.get(key)
        if widget is None:
            return
        vorher = self._loading_metadata
        self._loading_metadata = True
        try:
            if isinstance(widget, QPlainTextEdit):
                widget.setPlainText("")
            else:
                widget.setText("")
        finally:
            self._loading_metadata = vorher

    def _apply_pdf_metadata(self, pdf_meta):
        """Uebertraegt PDFMetadata in die Felder und setzt Quelle auf 'pdf'."""
        if pdf_meta is None or not pdf_meta.has_any_data():
            self._saved_metadata_snapshot = {}
            self._pdf_field_keys = set()
            return

        # Felder aus PDFMetadata in _metadata-Dict übertragen
        field_map = {
            "buchungsdatum": pdf_meta.buchungsdatum,
            "subject": pdf_meta.subject,
            "korrespondent": pdf_meta.korrespondent,
            "betrag_netto": pdf_meta.betrag_netto,
            "betrag_brutto": pdf_meta.betrag_brutto,
            "iban": pdf_meta.iban,
            "einheit": pdf_meta.einheit,
            "waehrung": pdf_meta.waehrung,
            "mwst_satz": pdf_meta.mwst_satz,
            "steuerjahr": pdf_meta.steuerjahr,
            "steuerlich_absetzbar": pdf_meta.steuerlich_absetzbar,  # Issue #511
            "description": pdf_meta.description,
            "schlagwoerter": pdf_meta.schlagwoerter,
            "notiz": pdf_meta.notiz,  # Issue #298
            "standort": pdf_meta.standort,  # Issue #593
        }
        if self._frist_aktiv:  # Issue #393
            field_map["frist"] = pdf_meta.frist
            field_map["frist_text"] = pdf_meta.frist_text
        pdf_keys = set()
        for key, value in field_map.items():
            if value:
                self._metadata[key] = value
                pdf_keys.add(key)
        if pdf_keys and "buchungsdatum" not in pdf_keys:
            # Gespeicherte Metadaten ohne Datum: das Analyse-Datum war nur ein
            # Vorschlag und soll die PDF nicht als "teilweise gespeichert"
            # erscheinen lassen (Issue #132). Fuer {datum} in den Mustern
            # bleibt _detected_date der Rueckfall.
            if self._metadata.get("buchungsdatum") == str(self._detected_date or "")[:10]:
                self._metadata.pop("buchungsdatum", None)
        if not pdf_keys:
            # Nur Felder vorhanden, die das Panel nicht anzeigt (z.B. Titel)
            self._saved_metadata_snapshot = {}
            self._pdf_field_keys = set()
            return

        self._loading_metadata = True
        self._apply_metadata_to_fields()
        self._loading_metadata = False

        # Als "gespeichert" gilt nur, was wirklich im PDF steht. Werte aus
        # Analyse/KI, die daneben in den Feldern stehen, sind noch ungesichert.
        self._pdf_field_keys = pdf_keys
        # Was die Datei traegt, stellt get_metadata nicht auf eine andere Schreibweise um (Issue #314)
        self._saved_metadata_snapshot = {"schlagwoerter": pdf_meta.schlagwoerter or ""}
        current = self.get_metadata()
        self._saved_metadata_snapshot = {
            k: v for k, v in current.items() if k in pdf_keys
        }
        if set(current.keys()) <= pdf_keys:
            self._metadata_source = "pdf"
        else:
            self._metadata_source = "pdf_partial"
        self._refresh_save_btn()

    def mark_metadata_saved(self):
        """Markiert den aktuellen Zustand als gespeichert (nach erfolgreichem Schreiben)."""
        self._metadata_source = "pdf"
        self._saved_metadata_snapshot = self.get_metadata()
        self._pdf_field_keys = set(self._saved_metadata_snapshot.keys())
        self._show_saved_schlagwoerter()
        self._remember_category()
        self._remember_schlagwoerter()
        self._remember_standort()
        self._refresh_save_btn()

    def _on_metadata_user_edit(self, *args):
        """Wird aufgerufen wenn der User ein Metadaten-Feld ändert.

        Issue #113: Die Vorschlagsliste wird mit den neuen Feldwerten neu
        gerendert (Muster-Zeilen, Kategorie/Korrespondent in KI-Zeilen).
        Stammt der Dateiname noch aus der Liste, zieht er sofort nach; ein
        selbst getippter Name bleibt unangetastet.
        """
        if self._loading_metadata:
            return
        if self._metadata_source != "user":
            self._metadata_source = "user"
        if self._current_pdf is not None:
            self._populate_suggestions()
            if self._name_from_list:
                self._apply_name_from_kind()
        self._refresh_save_btn()

    # --- Feld "Datum" (Issue #132) -------------------------------------- #

    _DATE_TOOLTIP = (
        tr("Datum des Dokuments - Quelle für {datum} im Dateinamen\n"
        "und Vorlage für das Steuerjahr.\n"
        "Frei eintippen: 3.5.24, 03.05.2024, 3. Mai 2024 oder 2024-05-03;\n"
        "gespeichert wird JJJJ-MM-TT. Oder das Datum in der Vorschau\n"
        "markieren und per Rechtsklick „Als Datum übernehmen“.")
    )
    _DATE_INVALID_HINT = tr("\n\nKein Datum erkannt - bitte einen ganzen Tag eingeben, z. B. 3.5.2024.")
    _INVALID_FIELD_STYLE = " border: 1px solid $rot; background-color: $rot_flaeche_feld; border-radius: 3px;"

    @staticmethod
    def _derive_steuerjahr_into(metadata: dict) -> None:
        """Steuerjahr aus dem Datum, wenn noch keins gesetzt ist."""
        if metadata.get("steuerjahr"):
            return
        year = str(metadata.get("buchungsdatum") or "")[:4]
        if year.isdigit():
            metadata["steuerjahr"] = year

    def _derive_steuerjahr_from_field(self) -> None:
        """Leeres Steuerjahr-Feld aus dem Datum-Feld fuellen (nach KI-Ergebnis)."""
        steuerjahr = self._metadata_inputs.get("steuerjahr")
        iso = self.current_date()
        if steuerjahr is not None and iso and not steuerjahr.text().strip():
            steuerjahr.setText(iso[:4])

    def _on_date_field_changed(self, text: str):
        """Datum geaendert: Steuerjahr folgt, solange es nicht eigenstaendig gesetzt war.

        "Eigenstaendig" heisst: das Steuerjahr entspricht weder dem Jahr des
        bisherigen Datums noch ist es leer - dann bleibt es unangetastet.
        """
        new_iso = _datum_iso(text)
        prev_year = (self._date_prev_iso or "")[:4]
        self._date_prev_iso = new_iso
        invalid = bool(text.strip()) and new_iso is None
        self._update_date_hint(text, new_iso)
        if invalid != self._date_invalid:
            self._date_invalid = invalid
            widget = self._metadata_inputs.get("buchungsdatum")
            if widget is not None:
                widget.setToolTip(self._DATE_TOOLTIP + (self._DATE_INVALID_HINT if invalid else ""))
            self._highlight_new_fields()
        if self._loading_metadata or not new_iso:
            return
        year = new_iso[:4]
        steuerjahr = self._metadata_inputs.get("steuerjahr")
        if steuerjahr is None:
            return
        current = steuerjahr.text().strip()
        if current in ("", prev_year) and current != year:
            steuerjahr.setText(year)

    def _update_date_hint(self, text: str, iso: Optional[str]) -> None:
        """Graue Deutung ("= 03.05.2024") bzw. roter Hinweis unter dem Feld "Datum"."""
        hint = getattr(self, "_date_hint", None)
        if hint is None:
            return
        text = text.strip()
        if not text or (iso and text == iso):
            hint.setVisible(False)
            return
        if iso:
            hint.setText(f"= {datum_eingabe.tag_text(date.fromisoformat(iso))}")
            stil(hint, "color: $grau_88; font-size: 10px;")
        else:
            hint.setText(datum_eingabe.beschreibe(datum_eingabe.parse_tag(text)))
            stil(hint, "color: $rot_text; font-size: 10px;")
        hint.setVisible(True)

    def _normalize_date_field(self):
        """Nach der Eingabe: "12.3.2004" -> "2004-03-12"; Unlesbares bleibt stehen."""
        widget = self._metadata_inputs.get("buchungsdatum")
        if widget is None:
            return
        iso = _datum_iso(widget.text())
        if iso and widget.text().strip() != iso:
            widget.setText(iso)

    def _on_name_typed(self, _text: str):
        """Nutzer tippt im Namensfeld: ab jetzt keine automatische Nachfuehrung."""
        self._name_from_list = False
        self._name_kind = None

    def _apply_name_from_kind(self):
        """Setzt den Namen auf die Zeile der gemerkten Art (sonst die oberste)."""
        if not self._displayed_suggestions:
            return
        idx = 0
        if self._name_kind is not None and self._name_kind in self._displayed_kinds:
            idx = self._displayed_kinds.index(self._name_kind)
        self._set_name_from_row(idx)

    def _set_name_from_row(self, idx: int):
        """Uebernimmt Zeile ``idx`` als automatischen Dateinamen (koppelt an die Liste)."""
        if not (0 <= idx < len(self._displayed_suggestions)):
            return
        name = self._displayed_suggestions[idx].name.replace('.pdf', '')
        self.name_input.setText(name)
        self._auto_name = name
        self._name_from_list = True
        self._name_kind = self._displayed_kinds[idx]

    def _refresh_save_btn(self):
        """Aktualisiert Text und Status des Speichern-Buttons und des Status-Labels."""
        current = self.get_metadata()
        is_saved = (current == self._saved_metadata_snapshot) and bool(self._saved_metadata_snapshot)

        if is_saved:
            self.save_metadata_btn.setText(tr("Metadaten gespeichert"))
            self.save_metadata_btn.setEnabled(False)
        else:
            self.save_metadata_btn.setText(tr("Metadaten speichern"))
            self.save_metadata_btn.setEnabled(True)

        # rename_and_save_btn: ausgrauen, wenn nichts mehr zu tun ist
        # (Dateiname schon = Wunschname UND Metadaten bereits gespeichert)
        name_pending = False
        if self._current_pdf:
            desired = self.get_new_name()
            if desired and desired != self._current_pdf.name:
                name_pending = True
        if is_saved and not name_pending:
            self.rename_and_save_btn.setText(tr("Bereits gespeichert"))
            self.rename_and_save_btn.setEnabled(False)
        else:
            self.rename_and_save_btn.setText(tr("Umbenennen + Metadaten speichern"))
            self.rename_and_save_btn.setEnabled(True)

        # Status-Label
        source = self._metadata_source
        if source == "pdf":
            self.metadata_status_label.setText(tr("Quelle: aus PDF gelesen"))
            stil(self.metadata_status_label,
                "font-size: 10px; padding: 2px 6px; border-radius: 3px; "
                "background-color: $gruen_flaeche; color: $gruen_text_hell;"
            )
            self.metadata_status_label.show()
        elif source == "pdf_partial":
            self.metadata_status_label.setText(
                tr("Quelle: aus PDF gelesen - grün = neue Vorschläge (noch nicht gespeichert)")
            )
            stil(self.metadata_status_label,
                "font-size: 10px; padding: 2px 6px; border-radius: 3px; "
                "background-color: $hinweis_flaeche; color: $orange_text_kraeftig;"
            )
            self.metadata_status_label.show()
        elif source == "llm":
            self.metadata_status_label.setText(tr("Quelle: KI-Vorschlag (noch nicht gespeichert)"))
            stil(self.metadata_status_label,
                "font-size: 10px; padding: 2px 6px; border-radius: 3px; "
                "background-color: $lila_flaeche; color: $lila_text;"
            )
            self.metadata_status_label.show()
        elif source == "erkannt":
            self.metadata_status_label.setText(
                tr("Quelle: automatisch erkannt (noch nicht gespeichert)"))
            stil(self.metadata_status_label,
                "font-size: 10px; padding: 2px 6px; border-radius: 3px; "
                "background-color: $hinweis_flaeche; color: $orange_text_kraeftig;"
            )
            self.metadata_status_label.show()
        elif source == "user":
            self.metadata_status_label.setText(tr("Quelle: editiert (noch nicht gespeichert)"))
            stil(self.metadata_status_label,
                "font-size: 10px; padding: 2px 6px; border-radius: 3px; "
                "background-color: $hinweis_flaeche; color: $orange_text_kraeftig;"
            )
            self.metadata_status_label.show()
        else:
            self.metadata_status_label.hide()
        self._highlight_new_fields()

    # Pastellgruen wie die Kacheln mit KI-Vorschlag (PDFThumbnailWidget.AI_BACKGROUND)
    _NEW_FIELD_STYLE = " background-color: $ki_flaeche; border: 1px solid $ki_rand; border-radius: 3px;"

    def _highlight_new_fields(self):
        """Felder gruen, deren Wert nicht (so) im PDF steht - erst nach dem Speichern weiss.

        Nur sinnvoll, wenn das PDF ueberhaupt Metadaten hatte: dann sieht man
        auf einen Blick, was die KI/Analyse ergaenzt hat und was schon drin war.
        """
        compare = bool(self._pdf_field_keys) and self._metadata_source != "pdf"
        for key, widget in self._metadata_inputs.items():
            if isinstance(widget, QPlainTextEdit):
                value = widget.toPlainText().strip()
            else:
                value = widget.text().strip()
            is_new = compare and bool(value) and value != self._saved_metadata_snapshot.get(key)
            style = self._field_base_styles.get(key, "") + (self._NEW_FIELD_STYLE if is_new else "")
            if key == "buchungsdatum" and self._date_invalid:
                style = self._field_base_styles.get(key, "") + self._INVALID_FIELD_STYLE
            if widget.styleSheet() != css(style):
                stil(widget, style)
            if isinstance(widget, _CategoryCombo):
                edit_style = "background-color: $ki_flaeche;" if is_new else ""
                if widget.lineEdit().styleSheet() != css(edit_style):
                    stil(widget.lineEdit(), edit_style)

    # === Interne Methoden ===

    def _populate_suggestions(self):
        """Fuellt die Vorschlagsliste: eine einheitliche, nach Art sortierte Liste.

        KI-Vorschlaege, ein Muster-Vorschlag je Vorlage (aus den Metadaten
        dieses Dokuments) und die einfachen Analyse-Vorschlaege stehen in der
        Rangfolge aus der Config (``suggestion_kind_order``, Issue #106): die
        zuletzt angeklickte Art zuoberst.
        """
        from src.core.suggestion_order import (
            KIND_DATE, KIND_KEEP, KIND_KI, KIND_KONTOAUSZUG, KIND_LEARNED, kind_from_reason, reason_display,
            sort_by_kind,
        )

        from src.core.llm_name_adapt import adapt_leading_date, adapt_llm_filename

        self.suggestions_list.clear()

        current_meta = self.get_metadata() if self._current_pdf else {}
        pairs: list[tuple[RenameSuggestion, str]] = []
        for s in self._suggestions:
            kind = kind_from_reason(s.reason)
            if kind in (KIND_DATE, KIND_LEARNED):
                # "Nur Datum" ist als Dateiname unbrauchbar; "Gelernt" (fremder
                # alter Dateiname) ebenso - die Historie fliesst stattdessen als
                # Beispiel in den KI-Prompt (src.core.rename_examples)
                continue
            if kind == KIND_KI:
                # Issue #113: "Sonstiges"/alte Kategorie im KI-Namen durch die
                # aktuelle Feld-Eingabe ersetzen (Anzeige-Kopie, Original bleibt)
                adapted = adapt_llm_filename(s.name, s.metadata, current_meta)
            else:
                adapted = s.name
            # Das Feld "Datum" gilt auch fuer das Datum am Namensanfang: Hat die
            # KI/Analyse es nicht lesen koennen, zieht die Korrektur von Hand nach
            adapted = adapt_leading_date(adapted, current_meta.get("buchungsdatum"))
            if adapted != s.name:
                s = RenameSuggestion(name=adapted, reason=s.reason,
                                     confidence=s.confidence, metadata=s.metadata)
            pairs.append((s, kind))
        pattern_pairs = self._pattern_suggestions()
        pairs.extend(pattern_pairs)
        pairs = sort_by_kind(pairs, self._kind_order())
        auszug_name = kontoauszug.dateiname(self._text, current_meta.get("korrespondent")) if self._current_pdf else ""
        if auszug_name:  # Issue #597: geht jeder Rangfolge vor, der Schalter ist die Entscheidung dafuer
            pairs.insert(0, (RenameSuggestion(name=auszug_name, reason=kontoauszug.GRUND, confidence=0.95),
                             KIND_KONTOAUSZUG))

        # Doppelte Namen (z.B. KI folgt exakt dem Muster): hoeher gereihte Zeile gewinnt
        seen: set[str] = set()
        displayed: list[tuple[RenameSuggestion, str]] = []
        for s, kind in pairs:
            key = s.name.lower()
            if key in seen:
                continue
            seen.add(key)
            displayed.append((s, kind))
        # Immer als letzte Zeile: den bisherigen Namen behalten (manchmal besser als die KI)
        keep_row = None
        if displayed and self._current_pdf is not None:
            stem = Path(self._current_pdf.name).stem
            if stem and f"{stem}.pdf".lower() not in seen and stem.lower() not in seen:
                keep_row = RenameSuggestion(
                    name=f"{stem}.pdf", reason="Aktuellen Namen behalten", confidence=1.0
                )
                displayed.append((keep_row, KIND_KEEP))
        self._displayed_suggestions = [s for s, _k in displayed]
        self._displayed_kinds = [k for _s, k in displayed]

        if not displayed:
            item = QListWidgetItem(tr("Keine Vorschläge verfügbar"))
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            self.suggestions_list.addItem(item)
            self._set_suggestion_count(0)
            self._fit_suggestions_height()
            return

        pattern_rows = {id(s) for s, _k in pattern_pairs}
        for suggestion, _kind in displayed:
            confidence_pct = int(suggestion.confidence * 100)
            display_text = f"{suggestion.name}"
            if suggestion.reason:
                display_text += f"  [{reason_display(suggestion.reason)}]"

            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, suggestion.name)

            if suggestion is keep_row:
                item.setToolTip(
                    tr("Die Datei behält ihren bisherigen Namen.\n"
                    "Anklicken übernimmt ihn ins Feld „Neuer Dateiname“.")
                )
                item.setForeground(qfarbe("grau_5a"))
            elif id(suggestion) in pattern_rows:
                item.setToolTip(
                    tr("Nach diesem Dateinamen-Muster aus den Metadaten dieses "
                    "Dokuments gebildet. Anklicken übernimmt den Namen.")
                )
                item.setBackground(qfarbe("muster_flaeche"))  # hellblau = Muster
                item.setForeground(qfarbe("muster_text"))
            else:
                item.setToolTip(tr("Konfidenz: {confidence_pct}%\n{reason}").format(confidence_pct=confidence_pct, reason=reason_display(suggestion.reason)))
                if confidence_pct >= 70:
                    item.setBackground(qfarbe("liste_ok_flaeche"))
                    item.setForeground(qfarbe("liste_ok_text"))
                elif confidence_pct >= 40:
                    item.setBackground(qfarbe("liste_warn_flaeche"))

            self.suggestions_list.addItem(item)
        # "Aktuellen Namen behalten" ist kein Vorschlag und zaehlt nicht mit
        self._set_suggestion_count(len(displayed) - (1 if keep_row is not None else 0))
        self._fit_suggestions_height()

    def _apply_top_suggestion(self):
        """Uebernimmt die oberste Zeile als (automatischen) Dateinamen."""
        self._set_name_from_row(0)

    # -- Metadaten-Hilfen (Issues #109/#110) ------------------------------- #

    def _load_category_choices(self):
        """Aufklappliste der Kategorie: zuletzt verwendet, dann haeufig, dann Standard."""
        from src.core.metadata_choices import RECENT_CATEGORIES_KEY, category_choices

        recent: list[str] = []
        try:
            from src.utils.config import get_config
            recent = list(get_config().get(RECENT_CATEGORIES_KEY, []) or [])
        except Exception:
            pass
        top: list[str] = []
        if self._vorab_ausstehend:
            top = []  # kommt mit vorab_listen_setzen nach
        elif self._top_kategorien is not None:
            top = self._top_kategorien
        else:
            try:
                from src.utils.database import get_database
                top = get_database().get_top_kategorien(10)
            except Exception:
                pass
        widget = self._metadata_inputs.get("subject")
        if isinstance(widget, _CategoryCombo):
            widget.set_choices(category_choices(recent, top))

    def _load_schlagwort_choices(self):
        """Vorschlagsliste der Schlagwoerter: die schon benutzten (einmal je Sitzung geladen)."""
        widget = self._metadata_inputs.get("schlagwoerter")
        if not isinstance(widget, SchlagwortFeld):
            return
        if self._schlagwort_wahl is None and not self._vorab_ausstehend:
            self._schlagwort_wahl = schlagwort_regeln.benutzte()
        widget.set_choices(self._schlagwort_wahl or [])

    def vorab_laden_ausstehend(self) -> None:
        """Das Hauptfenster laedt Schlagwoerter und Kategorien im Hintergrund vor."""
        self._vorab_ausstehend = True

    def vorab_listen_setzen(self, listen: dict) -> None:
        """Vorgeladene Listen aus dem Hintergrund-Thread uebernehmen (im GUI-Thread aufgerufen).

        ``listen``: ``{"schlagwoerter": [...], "kategorien": [...]}``; fehlt ein Eintrag
        (Fehler beim Vorladen), fragt das Panel beim naechsten Mal selbst.
        """
        self._vorab_ausstehend = False
        schlagwoerter = listen.get("schlagwoerter")
        if schlagwoerter is not None:
            # Inzwischen gespeicherte Schlagwoerter (_remember_schlagwoerter) bleiben erhalten
            bekannt = list(schlagwoerter)
            for wort in self._schlagwort_wahl or []:
                if wort not in bekannt:
                    bekannt.append(wort)
            self._schlagwort_wahl = sorted(bekannt, key=str.casefold)
        kategorien = listen.get("kategorien")
        if kategorien is not None:
            self._top_kategorien = list(kategorien)
        if self._current_pdf is None:
            return
        # Nur die Aufklapplisten auffrischen, eingegebene Werte bleiben stehen
        self._load_category_choices()
        widget = self._metadata_inputs.get("schlagwoerter")
        if isinstance(widget, SchlagwortFeld) and self._schlagwort_wahl is not None:
            widget.set_choices(self._schlagwort_wahl)

    def _show_saved_schlagwoerter(self):
        """Das Feld zeigt nach dem Speichern, was gespeichert wurde - etwa die vorhandene
        Schreibweise statt der getippten (Issue #314)."""
        widget = self._metadata_inputs.get("schlagwoerter")
        gespeichert = self._saved_metadata_snapshot.get("schlagwoerter", "")
        if not isinstance(widget, SchlagwortFeld) or widget.text().strip() == gespeichert:
            return
        vorher = self._loading_metadata
        self._loading_metadata = True
        try:
            widget.setText(gespeichert)
        finally:
            self._loading_metadata = vorher

    def _remember_schlagwoerter(self):
        """Gerade gespeicherte Schlagwoerter sofort in die Vorschlagsliste aufnehmen."""
        widget = self._metadata_inputs.get("schlagwoerter")
        if not isinstance(widget, SchlagwortFeld):
            return
        bekannt = list(self._schlagwort_wahl or [])
        for wort in schlagwort_regeln.aus_eingabe(widget.text()):
            for stufe in schlagwort_regeln.mit_oberebenen(wort):
                if stufe not in bekannt:
                    bekannt.append(stufe)
        self._schlagwort_wahl = sorted(bekannt, key=str.casefold)
        widget.set_choices(self._schlagwort_wahl)

    def _remember_category(self):
        """Die gerade gespeicherte Kategorie nach vorn in die Aufklappliste."""
        from src.core.metadata_choices import RECENT_CATEGORIES_KEY, remember_category

        category = self.get_metadata().get("subject", "")
        if not category:
            return
        try:
            from src.utils.config import get_config
            config = get_config()
            config.set(RECENT_CATEGORIES_KEY,
                       remember_category(config.get(RECENT_CATEGORIES_KEY, []), category))
        except Exception as e:  # noqa: BLE001 - Komfort, kein Muss
            logger.debug(f"Kategorie nicht gemerkt: {e}")
        self._load_category_choices()

    def _load_standort_choices(self):
        """Vorschlagsliste "Original" (Issue #593): die zuletzt benutzten Standorte."""
        completer = getattr(self, "_standort_completer", None)
        if completer is None:
            return
        try:
            from src.utils.config import get_config
            eintraege = standort_original.liste(get_config())
        except Exception:  # noqa: BLE001 - Komfort, kein Muss
            eintraege = []
        from PyQt6.QtCore import QStringListModel
        completer.setModel(QStringListModel(eintraege, completer))

    def _remember_standort(self):
        """Den gerade gespeicherten Standort des Originals nach vorn in die Vorschlagsliste."""
        wert = self.get_metadata().get("standort", "")
        if not wert:
            return
        try:
            from src.utils.config import get_config
            standort_original.merken(get_config(), wert)
        except Exception as e:  # noqa: BLE001 - Komfort, kein Muss
            logger.debug(f"Standort nicht gemerkt: {e}")
        self._load_standort_choices()

    def _known_korrespondent(self, text: str, ki_name: Optional[str] = None) -> Optional[str]:
        """Bekannter Korrespondent (Verwaltung), der im Dokumenttext vorkommt und den KI-Vorschlag ersetzen soll.

        Der Nutzer selbst und Formularverlage zaehlen nicht (Issue #160): ihr
        Name steht auf vielen Dokumenten, ohne die Gegenpartei zu sein.
        """
        if not text:
            return None
        from src.core.korrespondent_match import bekannter_statt_ki
        from src.core.korrespondenten import erkennbare_eintraege, owner_namen

        try:
            from src.utils.database import get_database
            from src.utils.config import get_config
            entries = erkennbare_eintraege(get_database().list_korrespondenten(), owner_namen(get_config()))
        except Exception:
            return None
        return bekannter_statt_ki(text, ki_name, entries)

    @staticmethod
    def _kanonisch(name: str) -> str:
        """Schreibweise der Korrespondenten-Verwaltung (Alias, gleichwertige Schreibweise; Issue #160)."""
        try:
            from src.utils.database import get_database
            return get_database().kanonischer_korrespondent(name) or name
        except Exception:  # noqa: BLE001 - ohne Datenbank bleibt der Name
            return name

    def korrespondent_menue(self) -> QMenu:
        """Kontextmenue des Felds Korrespondent: Standardaktionen und "Alle Dokumente von … anzeigen" (#160)."""
        feld = self._metadata_inputs["korrespondent"]
        menue = feld.createStandardContextMenu()
        name = feld.text().strip()
        menue.addSeparator()
        aktion = menue.addAction(
            tr("Alle Dokumente von „{name}“ anzeigen").format(name=name) if name else tr("Alle Dokumente des Korrespondenten anzeigen")
        )
        aktion.setEnabled(bool(name))
        aktion.triggered.connect(lambda: self.korrespondent_dokumente_requested.emit(name))
        return menue

    def _korrespondent_menue_zeigen(self, pos) -> None:
        feld = self._metadata_inputs["korrespondent"]
        menue = self.korrespondent_menue()
        menue.exec(feld.mapToGlobal(pos))
        menue.deleteLater()

    def apply_preview_text(self, field_key: str, text: str):
        """Markierten Text (auch aus dem grossen Vorschau-Fenster) in ein Feld uebernehmen."""
        self._on_preview_text_applied(field_key, text)

    def _on_preview_text_applied(self, field_key: str, text: str):
        """Markierter Text aus der Vorschau -> Metadaten-Feld; Korrespondent wird gelernt."""
        from src.core.metadata_choices import normalize_for_field

        text = normalize_for_field(field_key, text)
        widget = self._metadata_inputs.get(field_key)
        if widget is None or not text:
            return
        if isinstance(widget, QPlainTextEdit):
            widget.setPlainText(text)
        else:
            widget.setText(text)
        widget.setFocus()
        if field_key == "buchungsdatum" and not is_iso_date(text):
            # Kein Datum erkannt: Feld zeigt die Markierung rot mit Hinweis,
            # die naechste Eingabe ersetzt sie (Issue #132)
            widget.selectAll()
        if field_key == "korrespondent":
            self._learn_korrespondent(text)

    def _learn_korrespondent(self, name: str):
        """Nimmt den Namen in die Korrespondenten-Verwaltung auf (Issue #109).

        Bei spaeteren Dokumenten, in deren Text der Name vorkommt, wird er
        automatisch als Korrespondent gesetzt (siehe _known_korrespondent).
        """
        try:
            from src.utils.database import get_database
            get_database().add_or_update_korrespondent(name)
        except Exception as e:  # noqa: BLE001 - Lernen ist Komfort, kein Muss
            logger.debug(f"Korrespondent nicht gelernt: {e}")

    # -- Abgleich mit den Einstellungen ------------------------------------ #

    def refresh_settings(self):
        """Gleicht das Panel an die Config an (nach Einstellungs-Aenderung).

        Wurde in den Einstellungen ein neues Dateinamen-Muster gespeichert, rueckt
        es sofort an die Spitze der Vorschlaege und wird als neuer Dateiname
        uebernommen.
        """
        if fristen.aktiv() != self._frist_aktiv:  # Issue #393: Schalter in den Einstellungen
            self._frist_zeigen(fristen.aktiv())
            self._refresh_save_btn()

        auszug_aktiv = kontoauszug.aktiv()
        umgeschaltet = self._seen_kontoauszug is not None and auszug_aktiv != self._seen_kontoauszug
        self._seen_kontoauszug = auszug_aktiv
        if umgeschaltet and self._current_pdf is not None:  # Issue #597
            self._populate_suggestions()
            if self._name_from_list:
                self._apply_top_suggestion()

        pattern = self._config_pattern()
        if self._seen_config_pattern is None:
            self._seen_config_pattern = pattern  # erster Blick: nur merken
            return
        if pattern == self._seen_config_pattern:
            return
        self._seen_config_pattern = pattern
        if not pattern:
            return
        from src.core.suggestion_order import pattern_kind
        self._remember_kind(pattern_kind(pattern))
        if self._current_pdf is not None:
            self._populate_suggestions()
            self._apply_top_suggestion()

    # -- Rangfolge der Vorschlaege (Issue #106) --------------------------- #

    def _config_pattern(self) -> str:
        """Dateinamen-Muster aus Einstellungen > Dateinamen (migriert).

        Ohne die Ordner-Bausteine: die kommen erst beim Ablegen dazu (Issue #599).
        """
        from src.core.filename_placeholders import ai_pattern, migrate_legacy_pattern

        try:
            from src.utils.config import get_config
            return ai_pattern(migrate_legacy_pattern(get_config().get("filename_pattern", "") or ""))
        except Exception:
            return ""

    def _custom_patterns(self) -> list[tuple[str, str]]:
        """Vom Nutzer gespeicherte Muster (Einstellungen > Dateinamen)."""
        from src.core.filename_placeholders import CUSTOM_PATTERNS_KEY, load_custom_patterns

        try:
            from src.utils.config import get_config
            return load_custom_patterns(get_config().get(CUSTOM_PATTERNS_KEY, []))
        except Exception:
            return []

    def _kind_order(self) -> list[str]:
        """Gemerkte Rangfolge der Vorschlagsarten, um fehlende Arten ergaenzt."""
        from src.core.suggestion_order import CONFIG_KEY, effective_order

        saved = None
        try:
            from src.utils.config import get_config
            saved = get_config().get(CONFIG_KEY, None)
        except Exception:
            pass
        return effective_order(saved, self._config_pattern(), self._custom_patterns())

    def _remember_kind(self, kind: str):
        """Die angeklickte Art wird beim naechsten Dokument zuoberst gereiht."""
        from src.core.suggestion_order import CONFIG_KEY, KIND_KEEP, KIND_KONTOAUSZUG, KIND_OTHER, promote

        if not kind or kind in (KIND_OTHER, KIND_KEEP, KIND_KONTOAUSZUG):
            return
        try:
            from src.utils.config import get_config
            get_config().set(CONFIG_KEY, promote(self._kind_order(), kind))
        except Exception as e:  # noqa: BLE001 - Rangfolge ist Komfort, kein Muss
            logger.debug(f"Vorschlags-Rangfolge nicht gespeichert: {e}")

    def _pattern_values(self) -> dict:
        """Platzhalter-Werte aus den aktuellen Feldern + Dokumentdatum."""
        from src.core.filename_placeholders import placeholder_values_from_metadata

        initials = ""
        try:
            from src.utils.config import get_config
            from src.ml.llm_provider import derive_initials
            config = get_config()
            initials = (config.get("owner_initials", "") or "").strip()
            if not initials:
                initials = derive_initials(config.get("owner_name", "") or "")
        except Exception:
            pass

        # Feld "Datum" ist die Quelle fuer {datum} (Issue #132), dann Analyse
        doc_date = self.current_date() or self._detected_date
        if not doc_date:
            # Rueckfall: fuehrendes Datum eines KI-Vorschlags (YYYY-MM-DD)
            for s in self._suggestions:
                if s.reason == "KI-Vorschlag" and len(s.name) >= 10:
                    head = s.name[:10]
                    if head[4] == "-" and head[7] == "-" and head.replace("-", "").isdigit():
                        doc_date = head
                        break
        return placeholder_values_from_metadata(
            self.get_metadata(), doc_date, initials, kontoauszug.erkennen(self._text))

    def _pattern_suggestions(self) -> list[tuple[RenameSuggestion, str]]:
        """Ein Vorschlag je Vorlage (und eigenem Einstellungs-Muster), mit Art.

        Vorlagen, bei denen weniger als zwei Platzhalter einen Wert haben,
        fallen weg - „Rechnung.pdf“ oder ein blosses Datum sind als
        Dateiname unbrauchbar.
        """
        from src.core.filename_placeholders import pattern_choices, render_with_values
        from src.core.suggestion_order import pattern_kind

        if not self._current_pdf:
            return []
        values = self._pattern_values()
        result: list[tuple[RenameSuggestion, str]] = []
        for label, pattern in pattern_choices(self._config_pattern(), self._custom_patterns()):
            if not pattern:
                continue  # "Standard" = kein Muster
            name = render_with_values(pattern, values, min_values=2)
            if not name:
                continue
            short = label.split(" (")[0]
            result.append((
                RenameSuggestion(name=name, reason=f"Muster: {short}", confidence=0.75),
                pattern_kind(pattern),
            ))
        return result

    # -- Vorschlaege einklappen (Issue #146) ------------------------------ #

    SUGGESTIONS_EXPANDED_KEY = "suggestions_expanded"

    def _config_suggestions_expanded(self) -> bool:
        try:
            from src.utils.config import get_config
            return bool(get_config().get(self.SUGGESTIONS_EXPANDED_KEY, False))
        except Exception:  # noqa: BLE001
            return False

    @property
    def suggestions_expanded(self) -> bool:
        """True, wenn die Vorschlagsliste unter dem Namensfeld aufgeklappt ist."""
        return self.suggestions_toggle.isChecked()

    def _apply_suggestions_expanded(self, expanded: bool):
        """Setzt Pfeil, Knopf und Sichtbarkeit, ohne die Config zu schreiben."""
        self.suggestions_toggle.blockSignals(True)
        self.suggestions_toggle.setChecked(expanded)
        self.suggestions_toggle.blockSignals(False)
        self.suggestions_toggle.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.suggestions_box.setVisible(expanded)
        if expanded:
            self._fit_suggestions_height()

    def _on_suggestions_toggled(self, checked: bool):
        """Pfeil angeklickt: auf-/zuklappen und den Zustand merken."""
        self._apply_suggestions_expanded(checked)
        try:
            from src.utils.config import get_config
            get_config().set(self.SUGGESTIONS_EXPANDED_KEY, bool(checked))
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Zustand der Vorschlagsliste nicht gespeichert: {e}")

    def _set_suggestion_count(self, count: int):
        """Zaehler im Pfeil-Knopf (aendert sich auch, wenn KI-Vorschlaege eintreffen)."""
        self._suggestion_count = count
        self.suggestions_toggle.setText(tr("Vorschläge ({count})").format(count=count))

    def _fit_suggestions_height(self):
        """Liste nur so hoch wie noetig (max. ~8 Zeilen) - spart Platz fuer die Vorschau.

        Ragen Zeilen ueber die Breite hinaus (lange Muster-Namen), blendet Qt
        einen horizontalen Scrollbalken ein - der wird mitgerechnet, sonst
        verdeckt er die letzte Zeile. Eingeklappt (Issue #146) wird nichts
        gemessen; das Aufklappen holt es nach.
        """
        if not self.suggestions_toggle.isChecked():
            return
        lst = self.suggestions_list
        count = max(1, lst.count())
        row_h = lst.sizeHintForRow(0)
        if row_h <= 0:
            row_h = 22
        frame = 2 * lst.frameWidth() + 4
        extra = 0
        if lst.count() and lst.viewport().width() > 0:
            fm = lst.fontMetrics()
            widest = max(fm.horizontalAdvance(lst.item(i).text()) for i in range(lst.count()))
            if widest + 8 > lst.viewport().width():
                extra = lst.horizontalScrollBar().sizeHint().height()
        lst.setFixedHeight(min(8, count) * row_h + frame + extra)

    def eventFilter(self, obj, event):
        # Breite der Liste aendert sich (Fenster/Splitter): Scrollbalken-Bedarf neu pruefen
        if obj is self.suggestions_list and event.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self._fit_suggestions_height)
        # Feld "Notiz" verlassen: Notiz speichern, nicht beim Kontextmenue des Feldes selbst (Issue #382)
        elif (event.type() == QEvent.Type.FocusOut
                and obj is getattr(self, "_metadata_inputs", {}).get("notiz")
                and event.reason() != Qt.FocusReason.PopupFocusReason):
            self.notiz_sichern()
        return super().eventFilter(obj, event)

    def _on_suggestion_clicked(self, item: QListWidgetItem):
        """Übernimmt Vorschlag in Eingabefeld + Metadaten und merkt sich die Art."""
        name = item.data(Qt.ItemDataRole.UserRole)
        if name:
            self.name_input.setText(name.replace('.pdf', ''))

            idx = self.suggestions_list.row(item)
            if 0 <= idx < len(self._displayed_kinds):
                self._remember_kind(self._displayed_kinds[idx])
                # Issue #113: angeklickte Zeile bleibt an die Felder gekoppelt
                self._auto_name = name.replace('.pdf', '')
                self._name_from_list = True
                self._name_kind = self._displayed_kinds[idx]

            # Metadaten des Vorschlags übernehmen
            shown = self._displayed_suggestions
            if idx < len(shown) and shown[idx].metadata:
                self._loading_metadata = True
                for key, value in shown[idx].metadata.items():
                    widget = self._metadata_inputs.get(key)
                    if widget:
                        if isinstance(widget, QPlainTextEdit):
                            widget.setPlainText(str(value))
                        else:
                            widget.setText(str(value))
                self._loading_metadata = False
                if self._metadata_source != "pdf":
                    if _von_ki(shown[idx]):
                        self._metadata_source = "llm"
                    elif self._metadata_source != "llm":
                        self._metadata_source = "erkannt"  # Issue #552
                self._refresh_save_btn()

    def _apply_metadata_to_fields(self):
        """Setzt die Metadaten-Werte in die Eingabefelder."""
        for key, widget in self._metadata_inputs.items():
            value = self._metadata.get(key, "")
            if isinstance(widget, QPlainTextEdit):
                widget.setPlainText(str(value) if value else "")
            else:
                widget.setText(str(value) if value else "")

    def _update_preview(self, text: str):
        """Aktualisiert die Dateinamen-Vorschau.

        Die Vorschau-Zeile erscheint nur, wenn der endgueltige Name vom
        Eingetippten abweicht (ersetzte Zeichen, E-Mail, ungueltig) - sonst
        stuende derselbe Name zweimal untereinander (Issue #101).
        """
        if not text.strip():
            self.preview_label.clear()
            self.preview_label.hide()
            self.warning_label.hide()
            self._refresh_save_btn()
            return

        from src.utils.filename_sanitizer import (
            contains_email, find_problem_chars, sanitize_filename,
        )

        preview_name = sanitize_filename(text)
        found_invalid = find_problem_chars(text)
        has_email = contains_email(text)

        if not preview_name:
            self.warning_label.setText(tr("Name besteht nur aus ungültigen Zeichen"))
            self.warning_label.show()
            stil(self.preview_label,
                "font-family: monospace; padding: 6px; background-color: $rot_flaeche; "
                "border: 1px solid $rot_rand; border-radius: 3px; font-size: 11px;"
            )
            preview_name = tr("(ungültig)")
        elif found_invalid or has_email:
            hints = []
            if has_email:
                hints.append(tr("E-Mail-Adresse → Name"))
            if found_invalid:
                shown = ' '.join('␣' if c.isspace() else c for c in found_invalid)
                hints.append(f"{shown} → _")
            self.warning_label.setText(tr("Wird ersetzt: {0}").format(', '.join(hints)))
            self.warning_label.show()
            stil(self.preview_label,
                "font-family: monospace; padding: 6px; background-color: $hinweis_flaeche; "
                "border: 1px solid $hinweis_rand_kraeftig; border-radius: 3px; font-size: 11px;"
            )
        else:
            self.warning_label.hide()
            stil(self.preview_label,
                "font-family: monospace; padding: 6px; background-color: $gruen_flaeche; "
                "border: 1px solid $gruen_rand; border-radius: 3px; font-size: 11px;"
            )

        self._refresh_save_btn()

        self.preview_label.setText(preview_name)
        # Nur zeigen, wenn sich etwas aendert (".pdf" haengt ohnehin an)
        unchanged = preview_name == f"{text.strip()}.pdf" or preview_name == text.strip()
        self.preview_label.setVisible(not unchanged)

    LLM_BTN_TEXT = tr("KI-Metadaten neu generieren")

    def ki_metadaten_neu_generieren(self) -> bool:
        """Wie ein Klick auf "KI-Metadaten neu generieren" (z. B. nach "Als Text übernehmen").

        Gibt zurueck, ob danach ein KI-Aufruf laeuft (False: kein PDF, keine KI eingerichtet).
        """
        self._request_llm_metadata()
        return self._llm_worker is not None and self._llm_worker.isRunning()

    def _request_llm_metadata(self):
        """Startet den KI-Aufruf fuer Metadaten im Hintergrund (Issue #68)."""
        if not self._current_pdf:
            return
        if self._llm_worker is not None and self._llm_worker.isRunning():
            return

        try:
            from src.ml.hybrid_classifier import get_hybrid_classifier

            classifier = get_hybrid_classifier()
            if not classifier.is_llm_available():
                return

            detected_date = self.current_date() or self._detected_date

            from datetime import datetime
            file_date = None
            try:
                file_mtime = self._current_pdf.stat().st_mtime
                file_date = datetime.fromtimestamp(file_mtime).strftime("%Y-%m-%d")
            except Exception:
                pass

            # Aktuellen extrahierten Text aus dem Cache holen
            from src.core.pdf_cache import get_pdf_cache
            cached = get_pdf_cache().get(self._current_pdf)
            extracted_text = cached.extracted_text if cached else ""
            keywords = cached.keywords if cached else []
        except Exception as e:
            print(f"LLM-Metadaten Fehler: {e}")
            return

        self.llm_btn.setEnabled(False)
        self._llm_started = time.monotonic()
        self._tick_llm_button()
        self._llm_timer.start()

        worker = _LLMMetadataWorker(
            classifier, self._current_pdf, extracted_text, keywords,
            detected_date, file_date, self,
        )
        worker.result_ready.connect(self._on_llm_metadata_ready)
        worker.finished.connect(worker.deleteLater)
        self._llm_worker = worker
        worker.start()

    @staticmethod
    def _llm_fehler_satz(roh: str) -> str:
        """Verstaendlicher Satz zu einer technischen KI-Meldung, sonst leer.

        Leer bei Meldungen, die nur dieses Dokument betreffen (die sind schon
        lesbar), und wenn sich Anbieter oder Hinweis nicht ermitteln lassen.
        """
        try:
            from src.ml.hybrid_classifier import get_hybrid_classifier
            from src.ml.llm_hinweis import anbieter_name, betrifft_nur_dokument, ki_hinweis, modell_von

            if not roh or betrifft_nur_dokument(roh):
                return ""
            provider = getattr(get_hybrid_classifier(), "llm_provider", None)
            if provider is None:
                return ""
            h = ki_hinweis(anbieter_name(provider), roh, modell_von(provider))
            satz = f"{h.problem} {h.abhilfe}".strip()
            return satz if len(satz) <= 160 else h.problem
        except Exception:  # noqa: BLE001 - die Anzeige darf nie am Hinweis scheitern
            return ""

    def _show_llm_error(self, error: str):
        """Zeigt einen KI-Fehler im Status-Label des Metadaten-Bereichs an.

        Technische Meldungen des Anbieters ("Ollama HTTP 500: error reading ...")
        werden wie in Statusleiste und Chat in einen verstaendlichen Satz
        uebersetzt; die Rohmeldung steht im Tooltip.
        """
        roh = str(error).strip() if error else ""
        satz = self._llm_fehler_satz(roh)
        text = satz or (roh.splitlines()[0] if roh else "KI-Fehler")
        if len(text) > 160:
            text = text[:157] + "…"
        self.metadata_status_label.setText(tr("KI-Fehler: {text}").format(text=text))
        self.metadata_status_label.setToolTip(f"{satz}\n\n{roh}" if satz else roh)
        stil(self.metadata_status_label,
            "font-size: 10px; padding: 2px 6px; border-radius: 3px; "
            "background-color: $rot_flaeche; color: $rot_text;"
        )
        self.metadata_status_label.show()

    def _tick_llm_button(self):
        """Button zeigt laufende Uhr + Schaetzung, solange die KI arbeitet."""
        if self._llm_started is None:
            return
        text = tr("KI arbeitet… {0}").format(format_elapsed(time.monotonic() - self._llm_started))
        # Issue #343: beim ersten Aufruf eines lokalen Modells der Lade-Hinweis
        estimate = get_llm_activity().schaetzung_text(KIND_SUGGEST, kurz=True)
        if estimate:
            text += f" ({estimate})"
        self.llm_btn.setText(text)

    def _couple_name_to_llm(self, filename: str):
        """KI-Name gilt als automatisch gesetzt und folgt Feld-Aenderungen (#113)."""
        from src.core.suggestion_order import KIND_KI
        self._auto_name = filename.replace('.pdf', '')
        self._name_from_list = True
        self._name_kind = KIND_KI

    def _on_llm_metadata_ready(self, pdf_path: Path, suggestions: list, error: str):
        """Traegt das KI-Ergebnis ein - nur, wenn die PDF noch ausgewaehlt ist."""
        self._llm_timer.stop()
        self._llm_started = None
        self._llm_worker = None
        self.llm_btn.setEnabled(True)
        self.llm_btn.setText(self.LLM_BTN_TEXT)

        if error:
            print(f"LLM-Metadaten Fehler: {error}")
            if pdf_path == self._current_pdf:
                self._show_llm_error(error)
            return
        if pdf_path != self._current_pdf:
            return

        try:
            for s in suggestions:
                if s.source == "llm" and s.metadata:
                    self.name_input.setText(s.filename.replace('.pdf', ''))
                    self._loading_metadata = True
                    for key, value in s.metadata.items():
                        widget = self._metadata_inputs.get(key)
                        if key == "korrespondent" and value:
                            value = self._kanonisch(str(value))  # Issue #160
                        if key == "schlagwoerter" and widget:
                            # Issue #231: KI-Vorschlaege kommen dazu, eigene Schlagwoerter bleiben
                            value = schlagwort_regeln.als_text(
                                schlagwort_regeln.aus_eingabe(widget.text())
                                + schlagwort_regeln.aus_eingabe(value))
                        if widget:
                            if isinstance(widget, QPlainTextEdit):
                                widget.setPlainText(str(value))
                            else:
                                widget.setText(str(value))

                    # Gelernte Korrekturen anwenden
                    korr = s.metadata.get("korrespondent", "")
                    if korr:
                        try:
                            from src.utils.database import get_database
                            learned = _ohne_absetzbar(get_database().get_korrespondent_metadata(korr))
                            if learned:
                                for lk, lv in learned.items():
                                    w = self._metadata_inputs.get(lk)
                                    if w:
                                        if isinstance(w, QPlainTextEdit):
                                            w.setPlainText(str(lv))
                                        else:
                                            w.setText(str(lv))
                        except Exception:
                            pass
                    # Issue #254: Bezugsjahr aus dem Text schlaegt das Jahr der KI
                    sj = self._metadata_inputs.get("steuerjahr")
                    if sj is not None and getattr(self, "_bezugsjahr", "") and (
                            s.metadata.get("steuerjahr") or not sj.text().strip()):
                        sj.setText(self._bezugsjahr)
                    self._derive_steuerjahr_from_field()
                    self._loading_metadata = False
                    self._metadata_source = "llm"
                    self._couple_name_to_llm(s.filename)
                    self._refresh_save_btn()
                    break
            else:
                for s in suggestions:
                    if s.source == "llm":
                        self.name_input.setText(s.filename.replace('.pdf', ''))
                        self._couple_name_to_llm(s.filename)
                        break
                else:
                    # Kein KI-Vorschlag angekommen - Grund anzeigen (z.B. Token-Limit)
                    try:
                        from src.ml.hybrid_classifier import get_hybrid_classifier
                        reason = get_hybrid_classifier().last_llm_error
                    except Exception:
                        reason = None
                    self._show_llm_error(reason or tr("KI hat keinen Vorschlag geliefert."))

            from src.core.pdf_cache import get_pdf_cache, LLMSuggestion as CacheLLMSuggestion
            from src.core.suggestion_order import KIND_KONTOAUSZUG
            llm_cached = [
                CacheLLMSuggestion(filename=s.filename, confidence=s.confidence, source=s.source, metadata=s.metadata)
                for s in suggestions if s.source == "llm"
            ]
            if llm_cached:
                # Frische KI-Namen auch in der Liste zeigen; der Muster-Vorschlag
                # rendert mit den neuen Metadaten (Issue #99)
                fresh = [
                    RenameSuggestion(name=s.filename, reason="KI-Vorschlag",
                                     confidence=s.confidence, metadata=s.metadata)
                    for s in llm_cached
                ]
                self._suggestions = fresh + [
                    s for s in self._suggestions if s.reason != "KI-Vorschlag"
                ]
                self._populate_suggestions()
                if KIND_KONTOAUSZUG in self._displayed_kinds:
                    self._apply_top_suggestion()  # Issue #597: der Schalter geht dem KI-Namen vor
                get_pdf_cache().update_llm_suggestions(pdf_path, llm_cached)
        except Exception as e:
            print(f"LLM-Metadaten Fehler: {e}")
