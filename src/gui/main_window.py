"""
Hauptfenster der PDF Sortier Meister Anwendung
"""

import logging
import os
import sys
import time
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QEvent, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QKeySequence, QPixmap
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QSplitter,
    QTabWidget,
    QLabel,
    QScrollArea,
    QFrame,
    QToolBar,
    QStatusBar,
    QFileDialog,
    QMessageBox,
    QGridLayout,
    QInputDialog,
    QApplication,
    QPushButton,
    QLineEdit,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QToolButton,
)

from src.gui.farben import css, melder, stil
from src.gui.lupe import lupen_symbol
from src.utils.config import get_config
from src.utils.database import get_database
from src.utils import netzpfad
from src.utils.netzpfad import erreichbar, existiert, ist_datei, ist_ordner
from src.gui.pdf_thumbnail import PDFThumbnailWidget
from src.gui.favoriten_leiste import FavoritenLeiste, aktuellen_ordner_menue
from src.gui.ordner_suchfeld import OrdnerSuchfeld
from src.gui.ordner_titel import (
    KOPF_AUSWAHL_HOEHE,
    KOPF_ZAHL_HOEHE,
    KOPF_ZAHL_SCHRIFT,
    KachelKopf,
    OrdnerTitel,
)
from src.core.ordner_beobachter import ordner_lesen
from src.core.ordnersuche import anzeigename
from src.gui.folder_tile import FolderTileWidget
from src.utils.timing import StepTimer
from src.gui.folder_widget import FolderWidget, REGENBOGEN_SCHWELLE
from src.gui.einrasten import LoslassMelder, spalten_breite
from src.gui.vorschlag_liste import VorschlagListe, VorschlagTeiler, VorschlagZeile
from src.gui.folder_tree_widget import FolderTreeWidget
from src.core.sortierung import SORT_OPTIONEN, sortiere_pfade, sortierung_id
from src.core import einheiten
from src.core import kontoauszug
from src.core import scan_programm
from src.core import schlagwoerter as schlagwort_regeln
from src.gui.tile_view import TILE_VIEWS, tile_view
from src.gui.rename_dialog import RenameDialog, RenameSuggestion, generate_rename_suggestions
from src.gui.detail_panel import DetailPanel
from src.utils.update_check import UpdateCheckError, UpdateInfo, check_for_update
from src.utils.platform_paths import adresse_oeffnen, open_with_default_app
from src.utils.pdf_open import OPEN_MODE_INTEGRATED, normalize_open_mode, open_pdf_externally
from src.gui.pdf_preview_window import PdfPreviewWindow
from src.gui.settings_dialog import SettingsDialog
from src.gui.setup_wizard import SetupWizard
from src.gui.korrespondenten_view import KorrespondentenView, dokument_pfad
from src.core.backup_reminder import is_question_due, macrium_last_backup, parse_date
from src.core.file_manager import FileManager, FolderManager, PapierkorbNichtVerfuegbar
from src.gui.hierhin_kopieren import HierhinKopierenMixin
from src.gui.sichere_ablage import SichereAblageMixin
from src.gui.stapel_ablage import StapelAblageMixin, erkanntes_datum
from src.gui.stapel_umbenennen import StapelUmbenennenMixin
from src.gui.ordner_verschieben_gui import KEINE_VORSCHLAEGE_TEXT, STANDARD_PLATZHALTER, OrdnerVerschiebenMixin
from src.gui.was_ist_neu import WasIstNeuMixin
from src.gui.zuletzt_verschoben import ZuletztVerschobenMixin
from src.i18n import tr


def _iso_to_date(value):
    """"JJJJ-MM-TT" -> date (None bei leer/unlesbar), Issue #132."""
    from datetime import date as _date

    if not value:
        return None
    try:
        return _date.fromisoformat(str(value)[:10])
    except ValueError:
        return None
from src.core.pdf_cache import get_pdf_cache, PDFAnalysisResult
from src.core.pdf_analyzer import thumbnail_vergessen
from src.core.pdf_rotate import (
    DrehenNichtMoeglich,
    ausrichtung_zuruecknehmen,
    gegenrichtung,
    gerade_ausrichten,
    rotate_pdf,
)
from src.gui.ocr_neu_worker import OcrNeuWorker
from src.gui.ocr_schwer_lesbar import OcrSchwerLesbar
from src.gui.ordner_beobachtung import OrdnerBeobachtung
from src.gui.scan_eingang import ScanEingang
from src.gui.doppelte import DoppelteImOrdner, DoppelteMixin
from src.core import office_vorschau
from src.core import zip_ansicht
from src.core.bild_convert import ist_bild_datei, pdf_lesbar
from src.core.bild_drehen import bild_drehen, ist_drehbares_bild
from src.core.office_convert import MAIL_ENDUNGEN, endung_tauschen, ist_office_datei, ist_sortierbar, ist_xrechnung
from src.gui import original_wegraeumen
from src.gui import zip_zeile
from src.gui import duplex_zusammensetzen, seiten_bearbeiten
from src.gui import feld_fuer_alle as feld_fuer_alle_gui
from src.gui import ordner_angaben as ordner_angaben_gui
from src.gui import pdf_extern as pdf_extern_gui
from src.gui.nicht_lesbar import melden_falls_nicht_lesbar
from src.gui.bild_aktionen import BildAktionenMixin
from src.gui.entsperren import EntsperrenMixin
from src.gui.ki_trennen_dialog import KiTrennenMixin
from src.gui.office_convert_worker import OfficeConvertWorker, OfficeVorschauWorker
from src.gui.office_thumbnail import OfficeThumbnailWidget
from src.ml.classifier import get_classifier, Suggestion
from src.ml.hybrid_classifier import get_hybrid_classifier, source_folder_hint
from src.ml.provider_factory import erzeuge_provider, grund_text
from src.gui.chat_seite import ChatSeite
from src.gui.chat_view import ChatView
from src.rag.bezug import Bezug
from src.gui.search_view import SearchView
from src.gui.zeitraum_feld import ZeitraumFeld
from src.search.meldungen import melden as index_melden


# Nach einem Ordnerwechsel eine Kachel auswaehlen (Issue #340). Die Tests stellen das
# ab (tests/conftest.py), weil viele davon "nichts ausgewaehlt" voraussetzen.
AUSWAHL_NACH_ORDNERWECHSEL = True

# Anzeigenamen der Provider-Kennungen des "llm"-/"chat"-Blocks (wie
# HybridClassifier.get_llm_provider_name, dort aber ueber die Instanz)
_PROVIDER_ANZEIGENAMEN = {
    "claude": "Claude",
    "openai": "OpenAI",
    "poe": "Poe",
    "openrouter": "OpenRouter",
    "ollama": "Ollama",
    "ollama_cloud": "Ollama Cloud",
    "strata": "Strata",
    "lmstudio": "LM Studio",
}


def provider_anzeigename(provider_id: str) -> str:
    """Anzeigename zu einer Provider-Kennung (unbekannte Kennung unveraendert)."""
    kennung = str(provider_id or "").strip().lower()
    return _PROVIDER_ANZEIGENAMEN.get(kennung, kennung or tr("Unbekannt"))


def modell_name(provider, fallback: str = "", short: bool = False) -> str:
    """Modell-ID eines LLM-Providers (Issue #166/#167).

    Gleiche Logik wie ``HybridClassifier.get_llm_model_name``: zuerst
    ``_get_model_id()`` des Providers (loest Kurznamen wie "haiku" auf), sonst
    ``config.model``, sonst ``fallback``. ``short`` laesst das Anbieter-Praefix
    wie "z-ai/" (OpenRouter) weg - fuer die knappe Anzeige in der Statusleiste.
    """
    model = ""
    getter = getattr(provider, "_get_model_id", None)
    if callable(getter):
        try:
            model = getter() or ""
        except Exception:  # noqa: BLE001 - Anzeige darf nie scheitern
            model = ""
    if not model:
        model = getattr(getattr(provider, "config", None), "model", "") or fallback or ""
    if short and "/" in model:
        model = model.rsplit("/", 1)[-1]
    return model


class _ClickableLabel(QLabel):
    """QLabel, das bei Doppelklick ein Signal sendet (Statusleiste)."""

    doubleClicked = pyqtSignal()
    clicked = pyqtSignal()

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.doubleClicked.emit()
        super().mouseDoubleClickEvent(event)


class _UpdateCheckThread(QThread):
    """Fragt im Hintergrund das neueste GitHub-Release ab (Issue #73)."""

    # (UpdateInfo | None, Fehlertext) - leerer Fehlertext = Pruefung ok
    result_ready = pyqtSignal(object, str)

    def __init__(self, current_version: str, parent=None):
        super().__init__(parent)
        self._current_version = current_version

    def run(self):
        try:
            info = check_for_update(self._current_version)
        except UpdateCheckError as e:
            self.result_ready.emit(None, str(e))
            return
        except Exception as e:  # noqa: BLE001 - Hintergrund-Thread darf nie crashen
            self.result_ready.emit(None, tr("Unerwarteter Fehler: {e}").format(e=e))
            return
        self.result_ready.emit(info, "")


class MainWindow(BildAktionenMixin, HierhinKopierenMixin, OrdnerVerschiebenMixin, StapelAblageMixin,
                 SichereAblageMixin, StapelUmbenennenMixin, KiTrennenMixin, EntsperrenMixin, DoppelteMixin,
                 ZuletztVerschobenMixin, WasIstNeuMixin, QMainWindow):
    """Hauptfenster der Anwendung."""

    # Signal das gefeuert wird wenn alle Thumbnails geladen sind
    thumbnails_loaded = pyqtSignal()
    # (Generation, (erreichbar, Detail) | None) aus dem Pruef-Thread
    _llm_connection_checked = pyqtSignal(int, object)
    _ollama_start_ergebnis = pyqtSignal(bool, str)  # (ok, Meldung) aus dem Start-Thread, Issue #432
    _metadaten_nicht_geschrieben = pyqtSignal(str, str)  # (Dateiname, Grund), Issue #414
    _vorab_listen_geladen = pyqtSignal(object)  # dict fuer DetailPanel.vorab_listen_setzen
    _freigabe_wieder_da = pyqtSignal(str)  # Freigabe antwortet nach der Wartezeit doch, Issue #488
    METADATEN_HINWEIS_MS = 60_000  # so lange bleibt der Hinweis rechts in der Statusleiste stehen
    LLM_CHECK_INTERVAL_MS = 60_000

    def __init__(self):
        super().__init__()
        # Issue #388: Qt zeigt Tooltips sonst nur, solange das Fenster aktiv ist
        # (z. B. nicht, wenn gerade ein Aufnahmeprogramm oder ein anderes Fenster vorne ist)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)
        self.config = get_config()
        self.db = get_database()
        # Issue #231: Vorschlagsliste im Detail-Panel und Auswahl fuer die KI kommen aus dem Suchindex
        schlagwort_regeln.quelle_setzen(lambda haeufigste=None: self.db.suchindex.schlagwoerter(haeufigste))
        # Issue #257: die KI bekommt die schon bekannten Einheiten (Wohnungen/Verbrauchsstellen) genannt
        einheiten.quelle_setzen(self._einheiten_fuer_prompt)
        self.file_manager = FileManager()
        self.folder_manager = FolderManager()
        # Issue #628: Ohne Scan-Ordner (erster Start) laedt das Modell erst mit dem Vorladen,
        # also nach dem Einrichtungs-Assistenten. Sein sklearn-Import zieht NumPy und SciPy
        # nach; neben dem gerade erschienenen Assistenten stand das Fenster sonst sekundenlang.
        self.classifier = get_classifier(sofort_laden=bool(self.config.get_scan_folder()))
        self.hybrid_classifier = get_hybrid_classifier()
        self.pdf_cache = get_pdf_cache()
        # Issue #414: Metadaten liessen sich nicht in die PDF schreiben (auch aus dem Schreib-Thread).
        # Immer verzoegert anzeigen: sonst ueberschriebe die Meldung des Aufrufers ("Verschoben nach ...") sie
        self._metadaten_nicht_geschrieben.connect(
            self._on_metadaten_nicht_geschrieben, Qt.ConnectionType.QueuedConnection)

        # Eigenes Chat-Modell (Issue #166/#167): Provider-Instanz zum
        # "chat"-Block, gecacht ueber das Konfigurations-Dict (Schluessel);
        # _chat_llm_grund = Grund-Code der Provider-Fabrik, wenn keine gebaut
        # werden konnte (fuer den Tooltip der Statusleiste).
        self._chat_llm_provider = None
        self._chat_llm_key: Optional[dict] = None
        self._chat_llm_grund = ""

        # UI-Elemente
        self.pdf_widgets: list[PDFThumbnailWidget] = []
        self.folder_widgets: list[FolderWidget] = []
        self.suggestion_widgets: list[FolderWidget] = []
        self.selected_pdf: Optional[Path] = None
        self.selected_pdf_text: Optional[str] = None
        self.selected_pdf_keywords: Optional[list[str]] = None
        self.selected_pdf_dates: Optional[list] = None
        self.selected_pdfs: list[Path] = []  # Mehrfachauswahl
        # Auswahl im Reiter "Korrespondenten" (#160): sie ersetzt selected_pdf(s), solange sie aktiv ist;
        # die Auswahl der Liste "PDFs" wird derweil hier gemerkt (selected_pdf, selected_pdfs)
        self._korr_aktiv = False
        self._pdf_auswahl_gemerkt: Optional[tuple] = None
        # Angezeigte Ordnervorschlaege der Auswahl (fuer den Chat, Issue #148)
        self._shown_suggestions: list = []

        # Undo-Historie für Verschiebe- und Umbenennungs-Aktionen
        # Move-Eintrag: {"type": "move", "moves": [(source, dest), ...], "description": str}
        # Rename-Eintrag: {"type": "rename", "old_path": Path, "new_path": Path, "description": str}
        # Loesch-Eintrag: {"type": "delete", "original": Path, "papierkorb": Path, "description": str}
        # Stapel-Eintrag: {"type": "stack", "backups": [(original, sicherung), ...], "description": str}
        # Ordner-Eintrag: {"type": "ordner", "ergebnis": OrdnerErgebnis, "description": str} (Issue #196)
        self._undo_stack: list[dict] = []

        # Ordner-Navigations-Historie für Zurück-Button
        self._folder_history: list[Path] = []
        # Zuletzt allein ausgewaehlte Datei je Ordner, nur fuer diese Sitzung (Issue #340)
        self._letzte_auswahl_je_ordner: dict[str, str] = {}

        # Debounce-Timer: Raster-Spaltenzahl an Panelbreite anpassen (Issue #50)
        self._grid_relayout_timer = QTimer(self)
        self._grid_relayout_timer.setSingleShot(True)
        self._grid_relayout_timer.setInterval(150)
        self._grid_relayout_timer.timeout.connect(self._relayout_pdf_grid)
        # Issue #435: grosse Ordner entstehen beim Ordnerwechsel in Portionen
        self._laden_in_portionen = False           # nur waehrend eines Ordnerwechsels gesetzt
        self._kacheln_offen: list[Path] = []       # PDFs, deren Kachel noch fehlt
        self._office_offen: list[Path] = []        # ... danach die Office-Dateien und Bilder
        self._aufbau_pdfs: list[Path] = []         # alle PDFs des laufenden Aufbaus (fuer die Analyse)
        self._aufbau_staende: Optional[dict] = None  # (Aenderungszeit, Groesse) je Dateiname
        self._auswahl_nach_aufbau: Optional[Path] = None  # Ordner, dessen gemerkte Datei noch fehlt
        self._kachel_aufbau_timer = QTimer(self)
        self._kachel_aufbau_timer.setSingleShot(True)
        self._kachel_aufbau_timer.setInterval(0)
        self._kachel_aufbau_timer.timeout.connect(self._kacheln_portion)
        self._grid_cols = 3
        self._folder_cols = 1  # Ordnerzeilen-Spalten (Issue #147)
        self.folder_tiles: list = []
        self.zip_zeilen: list = []  # ZIP-Dateien unter den Ordnerzeilen (Issue #629)
        # Kachelgroesse im Scan-Bereich: Klein / Mittel / Gross (Issue #117)
        self._tile_view = tile_view(self.config.get("tile_view"))
        self._sortierung = sortierung_id(self.config.get("kachel_sortierung"))  # Issue #33

        # Issue #488: ein Netzlaufwerk, das beim Start nicht rechtzeitig antwortet, wird nachgeladen
        self._scan_ordner_nicht_erreichbar = False
        self._freigabe_wieder_da.connect(self._on_freigabe_wieder_da)
        self._freigabe_melder = self._freigabe_wieder_da.emit
        netzpfad.bei_wiederkehr(self._freigabe_melder)

        self.setup_ui()
        self.setup_menu()
        self.setup_toolbar()
        self.setup_statusbar()
        self.load_settings()

        # PDF-Cache Signale verbinden
        self.pdf_cache.pdf_analyzed.connect(self._on_pdf_analyzed)
        self.pdf_cache.llm_suggestions_ready.connect(self._on_llm_suggestions_ready)
        # Issue #591: Zahl im Knopf "Sichere Vorschläge ablegen (N)" nachfuehren
        self.pdf_cache.pdf_analyzed.connect(self._sicher_zaehlen_spaeter)
        self.pdf_cache.llm_suggestions_ready.connect(self._sicher_zaehlen_spaeter)
        # Aktivitaetsanzeige (Issue #68): solange die KI arbeitet, tickt die
        # Statusleiste sekuendlich mit laufender Uhr und Schaetzung.
        from src.core.llm_activity import get_llm_activity
        self._activity_timer = QTimer(self)
        self._activity_timer.setInterval(1000)
        self._activity_timer.timeout.connect(self._update_cache_status)
        get_llm_activity().changed.connect(self._on_llm_activity_changed)
        self.pdf_cache.llm_suggestions_failed.connect(self._on_llm_suggestions_failed)
        self._last_llm_error: Optional[tuple[str, str]] = None  # (pdf_name, fehler)
        self._llm_success_since_error = False  # seit dem letzten Fehler kam ein Erfolg
        # Wiederverwendetes Vorschau-Fenster (Issue #76), erst bei Bedarf erzeugt
        self._preview_window: Optional[PdfPreviewWindow] = None
        # "OCR neu durchführen" im Hintergrund (Issue #150)
        self._ocr_neu_worker: Optional[OcrNeuWorker] = None
        self._office_worker: Optional[OfficeConvertWorker] = None
        self._bild_worker = None  # Bilder -> PDF (Issue #184)
        self._office_vorschau_worker: Optional[OfficeVorschauWorker] = None
        self._office_preview_pfad: Optional[Path] = None  # .docx/.xlsx, deren Seitenvorschau gewuenscht ist
        self._ocr_neu_paths: list[Path] = []
        # Schwer lesbare Scans: OCR mit anderen Sprachen, Handschrift per KI (Issue #47)
        self._ocr_schwer_lesbar = OcrSchwerLesbar(self)
        # Neue Dateien im Scan-Ordner erscheinen von selbst (Issue #232)
        self._ordner_beobachtung = OrdnerBeobachtung(self)
        # Nach „Jetzt scannen“ den neuen Scan auswaehlen (Issue #339)
        self._scan_eingang = ScanEingang(self)
        # Hinweis auf inhaltsgleiche Dateien im Scan-Bereich (Issue #245)
        self._doppelte_im_ordner = DoppelteImOrdner(self)
        # Laufende Hintergrund-Schreibvorgaenge (XMP-Metadaten) je Zielpfad
        self._pending_metadata_writes: dict[Path, "threading.Thread"] = {}

        # Schlagwoerter und Kategorien aus dem Suchindex sofort im Hintergrund holen: beim
        # ersten Klick nach dem Start las der GUI-Thread sie selbst und hing dabei 10-40 s
        self._vorab_listen_geladen.connect(
            self.detail_panel.vorab_listen_setzen, Qt.ConnectionType.QueuedConnection)
        self._listen_vorladen()

        # Initial laden (beim ersten Start erst nach dem Einrichtungs-Assistenten, #550)
        self._start_zeitgeber_planen()

    # Mindestbreiten links / Mitte / rechts im Vorschau-Splitter (Issue #188)
    SPALTEN_MINDESTBREITEN = (300, 320, 240)

    def setup_ui(self):
        """Initialisiert die Haupt-UI-Komponenten."""
        self.setWindowTitle(tr("PDF Sortier Meister"))
        self.setMinimumSize(800, 600)
        # Anzeige (maximiert oder gespeicherte Groesse) entscheidet load_settings()

        # Zentrales Widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Hauptlayout (vertikal: Filterleiste + Inhalt)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Filterleiste (initial ausgeblendet, Phase 18)
        self.filter_bar = self._create_filter_bar()
        main_layout.addWidget(self.filter_bar)

        # Issue #596: Hinweis, wenn die lokale KI ohne Grafikkarte rechnet
        from src.gui.hinweis_ohne_grafikkarte import HinweisOhneGrafikkarte
        self.hinweis_ohne_grafikkarte = HinweisOhneGrafikkarte(central_widget)
        self.hinweis_ohne_grafikkarte.anbieter_waehlen.connect(
            lambda: self._open_settings_dialog(tab=tr("KI-Assistent (LLM)")))
        self.hinweis_ohne_grafikkarte.ausgeblendet.connect(self._hinweis_ohne_grafikkarte_aus)
        self._hinweis_ohne_grafikkarte_geprueft = False
        main_layout.addWidget(self.hinweis_ohne_grafikkarte)

        # Center-Bereich: QTabWidget mit Tabs "Sortieren" (bis #385 "Vorschau") + "Suche"
        self.center_tabs = QTabWidget()
        main_layout.addWidget(self.center_tabs, 1)

        # Tab "Sortieren": der bisherige 3-Spalten-Splitter
        preview_container = QWidget()
        preview_layout = QVBoxLayout(preview_container)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        preview_layout.setSpacing(0)

        # Splitter für flexible Größenanpassung
        splitter = QSplitter(Qt.Orientation.Horizontal)
        preview_layout.addWidget(splitter, 1)

        # Linke Spalte: PDF-Thumbnails und Korrespondenten. Der Chat hat seit
        # Issue #548 einen eigenen Hauptreiter (mit eigener Vorschau, siehe unten).
        pdf_panel = self.create_pdf_panel()
        self.chat_view = ChatView(
            self.db,
            self.hybrid_classifier,
            self.config.get_chat_config(),
            kompakt=True,
        )
        self.chat_view.open_pdf_requested.connect(self._open_pdf_external)
        self.chat_view.open_pdf_page_requested.connect(self._open_pdf_page)
        # Bezugsdokument (Issue #148): Text, KI-Metadaten, Ordnervorschlaege
        self.chat_view.bezug_daten = self._chat_bezug_daten
        # Eigenes Chat-Modell (Issue #166/#167): Quelle fuer den Provider des
        # Chats; None = Modell der Sortierung (hybrid_classifier.llm_provider)
        self.chat_view.chat_provider_quelle = self._chat_provider
        # Phase 3: "Nach … verschieben" und Ordner der Belege als Vorschlag
        self.chat_view.verschieben_requested.connect(self._on_chat_verschieben)
        self.chat_view.ordner_belegt.connect(self._on_chat_ordner_belegt)
        # Baustein 2: weitere Vorschlaege des Chats und "Im Ordner anzeigen" fuer Quellen
        self.chat_view.umbenennen_requested.connect(self._on_chat_umbenennen)
        self.chat_view.metadaten_requested.connect(self._on_chat_metadaten)
        # Issue #540: Termine aus dem Chat wie der Knopf „In den Kalender“ (#393)
        self.chat_view.termin_requested.connect(self._on_frist_in_kalender)
        self.chat_view.termin_speichern_requested.connect(self._termin_speichern_unter)
        self.chat_view.quellen_verschieben.connect(self._chat_quellen_verschieben)
        self.chat_view.im_ordner_anzeigen_requested.connect(self.zeige_datei_im_ordner)
        # Issue #297/#548: beste Quelle einer Antwort in der Vorschau des Reiters „Chat“
        self.chat_view.beste_quelle.connect(self._on_chat_beste_quelle)
        self.chat_view.handbuch_requested.connect(self.show_handbuch_stelle)  # Issue #365
        # Issue #336: Antwort auf eine Frage zum Programm führt zur Einstellung
        self._einstellungs_orte_liste: Optional[list] = None
        self.chat_view.einstellungs_orte = self._einstellungs_orte
        self.chat_view.einstellung_requested.connect(self.zeige_einstellung)
        self.left_tabs = QTabWidget()
        self.left_tabs.addTab(pdf_panel, tr("PDFs"))
        self.left_tabs.setTabToolTip(0, tr("Scan-Ordner: PDF auswählen, Details prüfen, Zielordner anklicken"))
        # Korrespondenten aus dem Suchindex mit ihren Dokumenten (Issue #160)
        self.korrespondenten_view = KorrespondentenView(
            self.db, self.config, self.hybrid_classifier,
            wurzeln=lambda: list(self.folder_manager.target_folders),
        )
        self.korrespondenten_view.dokumente_gewaehlt.connect(self._on_korrespondent_dokumente)
        self.korrespondenten_view.dokument_oeffnen.connect(self.open_pdf_external)
        self.korrespondenten_view.ordner_oeffnen.connect(self._on_korrespondent_ordner)
        self.korrespondenten_view.einrichten_requested.connect(lambda: self._open_settings_dialog(tab=tr("Suche")))
        self.left_tabs.addTab(self.korrespondenten_view, tr("Korrespondenten"))
        self.left_tabs.setTabToolTip(1, tr("Alle Korrespondenten aus dem Suchindex - anklicken zeigt ihre Dokumente"))
        self.left_tabs.currentChanged.connect(self._on_left_tab_changed)
        splitter.addWidget(self.left_tabs)

        # Mittlere Spalte: Detail-Panel (Umbenennung + Metadaten)
        self.detail_panel = DetailPanel()
        self.detail_panel.save_metadata_requested.connect(self._on_save_metadata_in_place)
        self.detail_panel.rename_and_save_metadata_requested.connect(self._on_rename_and_save_metadata)
        self.detail_panel.notiz_speichern_requested.connect(self._on_notiz_speichern)  # Issue #382
        self.detail_panel.frist_kalender_requested.connect(self._on_frist_in_kalender)  # Issue #393
        self.detail_panel.open_pdf_requested.connect(self.open_pdf)
        self.detail_panel.open_pdf_external_requested.connect(self.open_pdf_external)
        self.detail_panel.office_preview_requested.connect(self._on_office_preview_requested)
        self.detail_panel.enlarge_preview_requested.connect(self.show_preview_window)
        self.detail_panel.edit_pattern_requested.connect(self.open_filename_settings)
        self.detail_panel.bild_umwandeln_requested.connect(self.on_bild_convert)  # Issue #632
        self.detail_panel.anhaenge_herauslegen_requested.connect(self.on_mail_anhaenge_herauslegen)  # Issue #642
        self.detail_panel.korrespondent_dokumente_requested.connect(self.show_korrespondent)
        # Aufteilung Details/Vorschau aus der letzten Sitzung wiederherstellen
        saved_sizes = self.config.get("detail_splitter_sizes") or []
        if (len(saved_sizes) == 2 and all(isinstance(v, int) and v > 0 for v in saved_sizes)):
            self.detail_panel.splitter.setSizes(saved_sizes)
        splitter.addWidget(self.detail_panel)

        # Rechte Spalte: Zielordner
        folder_panel = self.create_folder_panel()
        splitter.addWidget(folder_panel)

        # Issue #188: Die Mindestbreiten der Spalten kommen sonst aus den Inhalten
        # (Kopfzeilen, Platzhaltertexte, Vorschlags-Chips: zusammen > 2400 px bei
        # Schriftskalierung/RDP). Dann liegen die Spalten schon am Minimum, ein
        # Griff laesst sich nicht greifen oder das Fenster springt. Feste, kleine
        # Mindestbreiten (Summe < 1024 px) und keine kollabierenden Spalten.
        splitter.setChildrenCollapsible(False)
        for spalte, mindestbreite in zip(
            (self.left_tabs, self.detail_panel, folder_panel), self.SPALTEN_MINDESTBREITEN
        ):
            spalte.setMinimumWidth(mindestbreite)
        self.main_splitter = splitter

        # Splitter-Größenverhältnis fixieren (30/40/30%)
        splitter.setStretchFactor(0, 3)  # Links: 30%
        splitter.setStretchFactor(1, 4)  # Mitte: 40%
        splitter.setStretchFactor(2, 3)  # Rechts: 30%
        splitter.setSizes([300, 400, 300])
        # Beim Verschieben des Splitters die Raster-Spalten anpassen (Issue #50)
        splitter.splitterMoved.connect(lambda *_: self._grid_relayout_timer.start())
        # Issue #341: die Linie zwischen links und Mitte rastet beim Loslassen auf ganze Kachelspalten
        self._links_gezogen = False
        splitter.splitterMoved.connect(self._linke_linie_bewegt)
        self._links_loslass_melder = LoslassMelder(splitter.handle(1), self.linke_spalte_einrasten)

        self.center_tabs.addTab(preview_container, tr("Sortieren"))  # #385: Hauptseite, keine reine Vorschau
        self.center_tabs.setTabToolTip(
            0, tr("3-Spalten-Ansicht: PDF auswählen, Details prüfen, Zielordner anklicken")
        )

        # Tab "Suche": Volltextsuche im Index der Dokumentensuche (PDFsuche-Integration, Phase 4)
        self.search_view = SearchView(self.config)
        self.search_view.open_pdf_requested.connect(self.open_pdf)
        self.search_view.open_pdf_external_requested.connect(self.open_pdf_external)
        self.search_view.im_ordner_anzeigen_requested.connect(self.zeige_datei_im_ordner)
        self.search_view.einrichten_requested.connect(lambda: self._open_settings_dialog(tab=tr("Suche")))
        self.search_view.treffer_verschoben.connect(self._treffer_verschoben)
        self.search_view.suche_fertig.connect(self._on_search_view_result)
        self.search_view.chat_requested.connect(self._on_suche_zum_chat)  # Issue #351
        self.search_view.feld_fuer_alle_requested.connect(  # Issue #602
            lambda pfade: feld_fuer_alle_gui.ausfuehren(self, pfade))
        self.center_tabs.addTab(self.search_view, tr("Suche"))
        self.center_tabs.setTabToolTip(
            1, tr("Volltextsuche in PDFs (auch gescannten), Office-Dateien, Markdown und Mails")
        )

        # Issue #548: Chat als eigener Hauptreiter, links das Gespraech, rechts die Vorschau
        self.chat_seite = ChatSeite(self.chat_view)
        self.chat_seite.open_external_requested.connect(self.open_pdf_external)
        self.center_tabs.addTab(self.chat_seite, tr("Chat"))
        self.center_tabs.setTabToolTip(
            2, tr("Fragen zur ausgewählten PDF und zur Sammlung per KI beantworten lassen (Strg+J)")
        )

        # Indexstand aktualisieren, wenn der Tab gewaehlt wird
        self._voriger_hauptreiter: Optional[QWidget] = self.center_tabs.currentWidget()
        self.center_tabs.currentChanged.connect(self._on_center_tab_changed)

    def _on_center_tab_changed(self, index: int) -> None:
        """Aktualisiert den Indexstand (Suche); beim Wechsel in den Chat kommt der Bezug mit (#548)."""
        widget = self.center_tabs.widget(index)
        vorher, self._voriger_hauptreiter = self._voriger_hauptreiter, widget
        if widget is self.search_view:
            self.search_view.tab_gezeigt()
        elif widget is self.chat_seite:
            if vorher is self.search_view:
                treffer = self._suche_markierte_pdf()
                if treffer is not None:
                    self._chat_bezug_setzen(treffer)
            elif vorher is not None and vorher is not self.chat_seite:
                self._chat_bezug_setzen(self._chat_bezug_pfad())
            self.chat_view.refresh_llm_status()

    def _suche_markierte_pdf(self) -> Optional[Path]:
        """Der markierte Treffer im Reiter „Suche“, falls er eine vorhandene PDF ist."""
        karte = self.search_view.aktuelle_karte()
        pfad = karte.dok.get("pfad") if karte is not None else None
        if not pfad or Path(pfad).suffix.lower() != ".pdf" or not ist_datei(Path(pfad)):
            return None
        return Path(pfad)

    def _chat_bezug_setzen(self, pfad: Optional[Path]) -> None:
        """Bezug des Chats setzen und die PDF rechts in der Vorschau des Reiters „Chat“ zeigen."""
        self.chat_view.set_bezug(pfad)
        if pfad is not None:
            self.chat_seite.zeige(pfad)

    def _on_left_tab_changed(self, index: int) -> None:
        """Linke Spalte: Korrespondenten auffrischen bzw. die Auswahl der Liste "PDFs" wiederherstellen."""
        widget = self.left_tabs.widget(index)
        if widget is self.korrespondenten_view:
            self.korrespondenten_view.refresh()
        elif self._korr_aktiv:
            self._korr_auswahl_beenden()  # die Auswahl der Liste "PDFs" gilt wieder (#160)

    def show_korrespondent(self, name: str) -> None:
        """Reiter "Korrespondenten" mit diesem Korrespondenten zeigen (Rechtsklick im Detailbereich, #160)."""
        self.left_tabs.setCurrentWidget(self.korrespondenten_view)
        self.korrespondenten_view.waehlen(name)

    def _on_korrespondent_dokumente(self, doks: list) -> None:
        """Markierte Dokumente des Reiters "Korrespondenten" wie eine Auswahl unter "PDFs" behandeln.

        Sie laufen ueber den normalen Weg (selected_pdf/selected_pdfs, Analyse bzw. Cache,
        Ordnervorschlaege, Felder, Vorschau): Verschieben, Kopieren, Umbenennen, Lernen und
        Rueckgaengig sind dieselben wie fuer eine PDF im Eingangsordner.
        """
        pfade = [p for p in (dokument_pfad(d) for d in doks) if ist_datei(p) and ist_sortierbar(p)]
        if not pfade:
            if doks:
                self.statusbar.showMessage(tr("Diese Dokumente lassen sich hier nicht bearbeiten (Mail oder Datei fehlt)"), 4000)
            if self._korr_aktiv:
                self._korr_auswahl_leeren()
            return
        if not self._korr_aktiv:
            self._pdf_auswahl_gemerkt = (self.selected_pdf, list(self.selected_pdfs))
            self._korr_aktiv = True
        self._end_analysis_wait()
        self.selected_pdfs = pfade if len(pfade) > 1 else []
        self.selected_pdf = pfade[-1]  # wie unter "PDFs": die letzte ist die "aktive"
        self.datei_werkzeuge.aktualisieren()
        self._auswahl_anzeigen()
        if len(pfade) > 1:
            self.statusbar.showMessage(tr("{anzahl} Dokumente ausgewählt").format(anzahl=len(pfade)))
        else:
            self.statusbar.showMessage(tr("Ausgewählt: {name}").format(name=pfade[0].name))

    def _auswahl_anzeigen(self) -> None:
        """Felder, Vorschau und Vorschlaege fuer ``selected_pdf`` zeigen.

        Ist die Analyse noch nicht da, wird die Anzeige vorher geleert: Das Detailfeld darf
        nie Felder eines anderen Dokuments zeigen, sonst gingen Namen und Metadaten beim
        Speichern oder Verschieben an die falsche Datei.
        """
        self.selected_pdf_text = None
        self.selected_pdf_keywords = None
        self.selected_pdf_dates = None
        if self.pdf_cache.get(self.selected_pdf) is None:
            self.detail_panel.clear()
            self.clear_suggestions()
        self.update_suggestions_for_pdf(self.selected_pdf)

    def _korr_auswahl_leeren(self) -> None:
        """Nichts mehr ausgewaehlt (Korrespondenten-Reiter bleibt aktiv, die gemerkte Auswahl auch)."""
        self._end_analysis_wait()
        self.selected_pdf = None
        self.selected_pdfs = []
        self.datei_werkzeuge.aktualisieren()
        self.selected_pdf_text = None
        self.selected_pdf_keywords = None
        self.selected_pdf_dates = None
        self.clear_suggestions()
        self.detail_panel.clear()
        self.korrespondenten_view.auswahl_aufheben()

    def _korr_auswahl_beenden(self) -> None:
        """Zurueck zu "PDFs" (oder Chat): deren Auswahl gilt wieder."""
        pdf, pdfs = self._pdf_auswahl_gemerkt or (None, [])
        self._korr_aktiv = False
        self._pdf_auswahl_gemerkt = None
        self._end_analysis_wait()
        self.korrespondenten_view.auswahl_aufheben()
        self.selected_pdf = Path(pdf) if pdf is not None and existiert(pdf) else None
        self.selected_pdfs = [Path(p) for p in pdfs if existiert(p)]
        self.datei_werkzeuge.aktualisieren()
        self._detail_panel_zuruecksetzen()

    def _korr_auswahl_verwerfen(self) -> None:
        """Auswahl ganz aufheben, auch die gemerkte (Wechsel in einen anderen Ordner)."""
        self._korr_aktiv = False
        self._pdf_auswahl_gemerkt = None
        self.korrespondenten_view.auswahl_aufheben()
        self._clear_selection()

    def _on_korrespondent_ordner(self, ordner: Path) -> None:
        """Kontextmenue "Ordner links öffnen": Ordner in der Liste "PDFs" zeigen."""
        self._korr_auswahl_verwerfen()
        self._navigate_to_folder(Path(ordner))
        self.left_tabs.setCurrentIndex(0)

    def _detail_panel_zuruecksetzen(self) -> None:
        """Detailbereich wieder fuer die ausgewaehlte PDF fuellen (oder leeren)."""
        if self.selected_pdf is not None and existiert(self.selected_pdf):
            self._auswahl_anzeigen()
        else:
            self.selected_pdf = None
            self.datei_werkzeuge.aktualisieren()
            self.selected_pdf_text = None
            self.selected_pdf_keywords = None
            self.clear_suggestions()
            self.detail_panel.clear()

    def show_chat_tab(self) -> None:
        """Wechselt auf den Hauptreiter „Chat“ und setzt den Cursor ins Eingabefeld (Strg+J, #548).

        Kommt man aus „Sortieren“, wird die ausgewaehlte PDF zum Bezug, aus „Suche“ der
        markierte Treffer (siehe :meth:`_on_center_tab_changed`).
        """
        self.center_tabs.setCurrentWidget(self.chat_seite)
        self.chat_view.input_edit.setFocus()

    def _on_suche_zum_chat(self, text: str, senden: bool) -> None:
        """Reiter „Suche“ → Chat (Issue #351): Vorschau mit dem Chat zeigen, Text übernehmen.

        Eine Frage aus der Suche gilt der ganzen Sammlung, nicht der PDF, die im Reiter
        „Sortieren“ zufällig ausgewählt ist: der Bezug wird deshalb entfernt.
        """
        self.show_chat_tab()
        self.chat_view.set_handbuch_modus(False)  # die Frage gilt den Dokumenten (Issue #365)
        self.chat_view.set_bezug(None)
        self.chat_view.frage_uebernehmen(text, senden=senden)

    def frage_zum_programm(self) -> None:
        """Hilfe › Frage zum Programm… (Issue #365): Chat zeigen, Antworten kommen aus dem Handbuch."""
        self.show_chat_tab()
        self.chat_view.set_handbuch_modus(True)

    def _on_chat_verschieben(self, ordner_pfad: str, quelle: str = "") -> None:
        """Knopf "Nach … verschieben" im Chat: ``quelle`` (Standard: Bezug) in den Ordner verschieben.

        Das Bezugsdokument (Phase 3) laeuft ueber denselben Weg wie ein Klick auf
        den Zielordner (Rueckfrage, Lernen, Rueckgaengig). Danach zeigt die linke
        Spalte wieder die PDFs; der Chat bleibt mit seinem Verlauf im
        Hintergrund, nur der Bezug ist weg (die Datei liegt nicht mehr im
        Scan-Ordner). Ein anderes Dokument (Baustein 2) geht ueber
        :meth:`_chat_datei_verschieben`.
        """
        bezug = self.chat_view.bezug
        if quelle and not (bezug and Path(bezug) == Path(quelle)):
            if ordner_pfad:
                self._chat_datei_verschieben(Path(quelle), Path(ordner_pfad))
            return
        if not bezug or not ordner_pfad:
            return
        bezug = Path(bezug)
        if not existiert(bezug):
            self.statusbar.showMessage(tr("{name} liegt nicht mehr im Scan-Ordner").format(name=bezug.name), 4000)
            return
        self.move_pdf_to_folder_and_learn(bezug, Path(ordner_pfad))
        if not existiert(bezug):
            neu = Path(ordner_pfad) / bezug.name
            self.chat_view.vorschlag_erledigt("verschieben", str(bezug), str(neu) if existiert(neu) else "")
            self.chat_view.set_bezug(None)
            self.center_tabs.setCurrentIndex(0)  # weiter mit der naechsten PDF in „Sortieren“
            self.left_tabs.setCurrentIndex(0)

    # Felder eines Metadaten-Vorschlags (src.rag.werkzeug_kern.METADATEN_FELDER) -> Felder des Detail-Panels
    _CHAT_METADATEN = {"korrespondent": "korrespondent", "kategorie": "subject", "steuerjahr": "steuerjahr",
                       "betrag": "betrag_brutto", "datum": "buchungsdatum"}

    def _chat_quellen_verschieben(self, pfade: list[Path]) -> None:
        ziel = QFileDialog.getExistingDirectory(self, tr("Zielordner auswählen"), str(pfade[0].parent))
        if not ziel:
            return
        ordner = Path(ziel)
        if any(p.parent.resolve() == ordner.resolve() for p in pfade):
            QMessageBox.information(self, tr("Quellen"), tr("Bitte wählen Sie einen anderen Zielordner."))
            return
        self.move_multiple_pdfs_to_folder(pfade, ordner, auswahl_behalten=True)
        for pfad in pfade:
            if not existiert(pfad):
                self.chat_view.vorschlag_erledigt("verschieben", str(pfad))
                if self.chat_view.bezug and Path(self.chat_view.bezug) == pfad:
                    self.chat_view.set_bezug(None)

    def _chat_datei_verschieben(self, pfad: Path, ziel: Path) -> None:
        """Vorschlag „Nach … verschieben“ fuer ein anderes Dokument als den Bezug (Baustein 2).

        Die ausgewaehlte PDF geht ueber den Weg des Zielordner-Klicks, jede andere
        Datei ueber das Verschieben mehrerer Dateien (Rueckfrage, Lernen aus dem
        gecachten Text, Rueckgaengig) - ohne die Auswahl aufzuheben.
        """
        if not ist_datei(pfad):
            self.statusbar.showMessage(tr("„{name}“ gibt es nicht mehr unter {parent}").format(name=pfad.name, parent=pfad.parent), 5000)
            return
        if not ist_ordner(ziel):
            self.statusbar.showMessage(tr("Den Ordner {ziel} gibt es nicht mehr").format(ziel=ziel), 5000)
            return
        if self.selected_pdf is not None and Path(self.selected_pdf) == pfad:
            self.move_pdf_to_folder_and_learn(pfad, ziel)
        else:
            self.move_multiple_pdfs_to_folder([pfad], ziel, auswahl_behalten=True)
        if not existiert(pfad):
            neu = ziel / pfad.name
            self.chat_view.vorschlag_erledigt("verschieben", str(pfad), str(neu) if existiert(neu) else "")

    def _on_chat_umbenennen(self, quelle: str, name: str) -> None:
        """Vorschlag „Umbenennen in …“ aus dem Chat (Baustein 2).

        Wie die Umbenennung im Dialog: Cache mitnehmen, Rueckgaengig, aus der
        Umbenennung lernen (mit dem gecachten Text), Kachel und Bezug nachziehen.
        """
        pfad = Path(quelle)
        if not name or not ist_datei(pfad):
            self.statusbar.showMessage(tr("„{name}“ gibt es nicht mehr unter {parent}").format(name=pfad.name, parent=pfad.parent), 5000)
            return
        try:
            neu = self.file_manager.rename_file(pfad, name)
        except Exception as e:  # noqa: BLE001 - Meldung statt Absturz
            QMessageBox.warning(self, tr("Fehler"), tr("Umbenennen fehlgeschlagen:\n{e}").format(e=e))
            return
        try:
            self.pdf_cache.migrate_cache_entry(pfad, neu)
        except Exception:  # noqa: BLE001 - der Cache ist Zusatz
            pass
        self._push_undo({
            "type": "rename",
            "old_path": pfad,
            "new_path": neu,
            "description": tr("Umbenennung: {name} → {name2}").format(name=pfad.name, name2=neu.name),
        })
        try:
            gecacht = self.pdf_cache.get(neu)
            if gecacht is not None and gecacht.keywords:
                self.db.add_rename_entry(
                    original_filename=pfad.name,
                    new_filename=neu.name,
                    extracted_text=gecacht.extracted_text,
                    keywords=gecacht.keywords,
                    detected_date=None,
                )
        except Exception as e:  # noqa: BLE001 - Lernen ist Zusatz
            logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Umbenennung aus dem Chat nicht gelernt: {e}")
        if self.detail_panel.get_current_pdf() == pfad:
            self.detail_panel._current_pdf = neu
            self.detail_panel.header_setzen(neu)
        self._update_pdf_widget_path(pfad, neu)
        bezug = self.chat_view.bezug
        if bezug is not None and Path(bezug) == pfad:
            self.chat_view.set_bezug(neu)
        self.chat_view.vorschlag_erledigt("umbenennen", quelle, str(neu))
        self.statusbar.showMessage(tr("Umbenannt zu: {name}").format(name=neu.name), 4000)

    def _on_chat_metadaten(self, quelle: str, felder: dict) -> None:
        """Vorschlag „Metadaten übernehmen“ aus dem Chat (Baustein 2).

        Wie „Metadaten speichern“ im Detail-Panel: in die PDF schreiben (nur die
        vorgeschlagenen Felder), dem Suchindex melden, den Korrespondenten lernen.
        Zeigt das Detail-Panel diese PDF ohne eigene Eingaben, liest es die Werte neu.
        """
        pfad = Path(quelle)
        if not ist_datei(pfad):
            self.statusbar.showMessage(tr("„{name}“ gibt es nicht mehr unter {parent}").format(name=pfad.name, parent=pfad.parent), 5000)
            return
        if not ist_xrechnung(pfad) and (ist_office_datei(pfad) or pfad.suffix.lower() != ".pdf"):
            self.statusbar.showMessage(tr("Metadaten lassen sich nur in PDFs speichern - erst in PDF umwandeln"), 4000)
            return
        metadata = {ziel: str(felder[feld]) for feld, ziel in self._CHAT_METADATEN.items() if felder.get(feld)}
        if not metadata:
            return
        self._write_pdf_metadata(pfad, pfad.name, None, metadata)
        if metadata.get("korrespondent"):
            self.db.learn_korrespondent_metadata(metadata["korrespondent"], metadata)
        if self.detail_panel.get_current_pdf() == pfad and not self.detail_panel.has_user_edits():
            self.detail_panel.load_metadata_from_pdf(pfad)
        self.chat_view.vorschlag_erledigt("metadaten", quelle)
        self.statusbar.showMessage(tr("Metadaten in '{name}' gespeichert").format(name=pfad.name), 4000)

    def _on_chat_ordner_belegt(self, ordner_pfad: str, begruendung: str) -> None:
        """Der Chat hat einen Zielordner belegt (Phase 3): als Vorschlag ins Detail-Panel.

        Nur, wenn das Bezugsdokument die ausgewaehlte PDF ist; sonst gehoerte
        der Vorschlag zu einem anderen Dokument.
        """
        bezug = self.chat_view.bezug
        if not bezug or self.selected_pdf is None or Path(bezug) != Path(self.selected_pdf):
            return
        try:
            from src.core.similar_documents import merge_folder_suggestion
            from src.rag.verknuepfung import ordner_vorschlag_aus_chat
            vorschlag = ordner_vorschlag_aus_chat(ordner_pfad, begruendung, self.folder_manager.target_folders)
            if vorschlag is None:
                return
            suggestions = self._ordnen(self.selected_pdf, merge_folder_suggestion(
                list(self._shown_suggestions), vorschlag, bestaetigung=tr("Chat bestätigt"),
            ))
            self.display_suggestions(suggestions)
            self.folder_tree.set_suggestion_folders([s.folder_path for s in suggestions])
        except Exception as e:  # noqa: BLE001 - Vorschlag ist optional
            logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Chat-Ordnervorschlag nicht uebernommen: {e}")

    def _chat_bezug_pfad(self) -> Optional[Path]:
        """Das ausgewaehlte PDF als Bezug fuer den Chat; bei Mehrfachauswahl keins."""
        if len(self.selected_pdfs) > 1:
            return None
        path = self.selected_pdf
        if path is None or not existiert(path):
            return None
        return Path(path)

    def _chat_bezug_daten(self, path: Path) -> Bezug:
        """Was die Oberflaeche zum Bezugsdokument schon weiss (Issue #148).

        Text und KI-Metadaten aus dem Analyse-Cache, die angezeigten
        Ordnervorschlaege (Sortierlogik inkl. KI-Zielordner) und die
        Zielordner. Der Chat liest zuerst den Suchindex und nimmt diese
        Werte nur, wo dort etwas fehlt.
        """
        path = Path(path)
        ist_auswahl = self.selected_pdf is not None and Path(self.selected_pdf) == path
        text = ""
        metadaten: dict = {}
        try:
            result = self.pdf_cache.get(path)
            if result is not None:
                text = result.extracted_text or ""
            for s in self.pdf_cache.get_llm_suggestions(path) or []:
                meta = getattr(s, "metadata", None)
                if isinstance(meta, dict) and meta:
                    metadaten = _bezug_metadaten(meta)
                    break
        except Exception as e:  # noqa: BLE001 - Zusatzdaten sind optional
            logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Chat-Bezug ohne Cache-Daten: {e}")
        if not text and ist_auswahl:
            text = self.selected_pdf_text or ""
        vorschlaege: list[str] = []
        if ist_auswahl:
            for s in self._shown_suggestions:
                name = s.relative_path or s.folder_name
                angabe = f"{int(round(s.confidence * 100))} %"
                if s.reason:
                    angabe += f", {s.reason}"
                vorschlaege.append(f"{name} ({angabe})")
        return Bezug(
            pfad=path,
            text=text,
            metadaten=metadaten,
            sortier_vorschlaege=vorschlaege,
            wurzeln=list(self.folder_manager.target_folders),
            scan_ordner=self.file_manager.scan_folder,
        )

    def show_search_tab(self) -> None:
        """Wechselt auf den Reiter „Suche“ und setzt den Fokus ins Suchfeld (Strg+Umschalt+F)."""
        self.center_tabs.setCurrentWidget(self.search_view)
        self.search_view.fokus()

    def _open_pdf_external(self, file_path: str) -> None:
        """Quelle aus dem Chat (Zitat-Link): PDFs in der Vorschau des Reiters „Chat“ (#548), sonst nach Einstellung."""
        if not file_path:
            return
        if not self._chat_vorschau_zeigen(file_path, 0):
            self.open_pdf(Path(file_path))

    def _open_pdf_page(self, file_path: str, seite: int) -> None:
        """Zitat mit Seite (Phase 5): die Vorschau des Reiters „Chat“ springt auf die Fundstelle."""
        if not file_path:
            return
        if not self._chat_vorschau_zeigen(file_path, seite):
            self.open_pdf(Path(file_path), seite=seite)

    def _chat_vorschau_zeigen(self, file_path: str, seite: int) -> bool:
        """Vorhandene PDF rechts im Reiter „Chat“ zeigen; False fuer Word, Excel, Bilder oder fehlende Dateien."""
        pfad = Path(file_path)
        if pfad.suffix.lower() != ".pdf" or not ist_datei(pfad):
            return False
        self.chat_seite.zeige(pfad, int(seite or 0))
        return True

    def _on_chat_beste_quelle(self, file_path: str, seite: int) -> None:
        """Issues #297, #548: Die Hauptquelle einer Chat-Antwort rechts im Reiter „Chat“ zeigen.

        Zeigt die Vorschau die Quelle schon, springt sie nur auf die Seite. Nur PDFs; Word,
        Excel und Bilder brauchen eine Umwandlung. Auswahl und Vorschau in „Sortieren“ bleiben.
        """
        if file_path:
            self._chat_vorschau_zeigen(file_path, seite)

    # ------------------------------------------------------------------ #
    # PDF oeffnen / Vorschau (Issues #74, #76)
    # ------------------------------------------------------------------ #

    def open_pdf(self, pdf_path: Path, seite: int | None = None) -> None:
        """Oeffnet eine PDF so, wie es in den Einstellungen gewaehlt ist.

        Default ist die integrierte Vorschau (QtPdf, schnell); alternativ das
        Standardprogramm des Systems oder ein eigenes Programm (PDF-XChange, ...).
        ``seite`` (1-basiert) springt in der integrierten Vorschau auf die Fundstelle.
        """
        pdf_path = Path(pdf_path)
        mode = normalize_open_mode(self.config.get("pdf_open_mode"))
        if mode == OPEN_MODE_INTEGRATED:
            self.show_preview_window(pdf_path, seite)
        else:
            self.open_pdf_external(pdf_path)

    def open_pdf_external(self, pdf_path: Path) -> None:
        """Oeffnet eine PDF ausserhalb der App (Standard- oder eigenes Programm)."""
        mode = normalize_open_mode(self.config.get("pdf_open_mode"))
        command = self.config.get("pdf_open_command", "") or ""
        ok, note = open_pdf_externally(Path(pdf_path), mode, command)
        if note:
            self.statusbar.showMessage(note, 6000)
        if not ok:
            QMessageBox.warning(self, tr("PDF öffnen"), note)

    def show_preview_window(self, pdf_path: Path, seite: int | None = None) -> None:
        """Zeigt die PDF im (wiederverwendeten) Vorschau-Fenster, optional direkt auf ``seite``."""
        if self._preview_window is None:
            self._preview_window = PdfPreviewWindow(
                self, geometry=self.config.get("preview_window_geometry") or None
            )
            self._preview_window.open_external_requested.connect(self.open_pdf_external)
            self._preview_window.geometry_changed.connect(self._on_preview_geometry_changed)
            self._preview_window.apply_text_requested.connect(self._on_preview_window_text_applied)
        self._preview_window.show_pdf(Path(pdf_path), seite)

    def _on_preview_window_text_applied(self, field_key: str, text: str) -> None:
        """Markierter Text aus dem grossen Vorschau-Fenster -> Metadaten-Feld (Issue #109).

        Nur, wenn das Fenster dieselbe PDF zeigt wie das Detail-Panel - sonst
        landete der Text bei einem anderen Dokument.
        """
        shown = self._preview_window.current_path() if self._preview_window else None
        selected = self.detail_panel.get_current_pdf()
        if shown is None or selected is None or Path(shown) != Path(selected):
            self.statusbar.showMessage(
                tr("Die Vorschau zeigt nicht die ausgewählte PDF - Text nicht übernommen."), 5000
            )
            return
        self.detail_panel.apply_preview_text(field_key, text)

    def _on_preview_geometry_changed(self, geometry: list) -> None:
        self.config.set("preview_window_geometry", list(geometry))

    def create_pdf_panel(self) -> QWidget:
        """Erstellt das Panel für die PDF-Anzeige."""
        panel = QWidget()
        layout = QVBoxLayout(panel)

        # Kopfzeile mit Ordnername, Anzahl und Auswahlfeldern. Die Knoepfe "Zurück" und
        # "Nach oben" standen bis Issue #342 links daneben: "Nach oben" ist die Zeile "..",
        # "Zurück" steht jetzt in dieser Zeile (FolderTileWidget.zurueck_btn). Alt+Links
        # und Alt+Hoch bleiben (Menue "Ansicht").

        # Überschrift mit Ordnerpfad
        # Der Ordnername bekommt den freien Platz; reicht er nicht, bleibt der
        # rechte Teil stehen (Issue #269). Schrift und Rand per QFont/Margins statt
        # Stylesheet, damit die Kuerzung mit derselben Schrift misst, die gemalt wird.
        self.pdf_header = OrdnerTitel(tr("Neue PDFs im Scan-Ordner"))
        titel_schrift = self.pdf_header.font()
        titel_schrift.setPixelSize(14)
        titel_schrift.setBold(True)
        self.pdf_header.setFont(titel_schrift)
        self.pdf_header.setContentsMargins(5, 5, 0, 5)

        # Rechts: ganz klein die Anzahl, darunter die beiden Auswahlfelder ohne
        # Beschriftung - zusammen so hoch wie die Zeile vorher (Issue #269)
        self.pdf_folder_count_label = QLabel("")
        zahl_schrift = self.pdf_folder_count_label.font()
        zahl_schrift.setPixelSize(KOPF_ZAHL_SCHRIFT)
        self.pdf_folder_count_label.setFont(zahl_schrift)
        stil(self.pdf_folder_count_label, "color: $grau_88;")
        self.pdf_folder_count_label.setFixedHeight(KOPF_ZAHL_HOEHE)
        self.pdf_folder_count_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        # Kachelgroesse wie im Explorer umschalten (Issue #117)
        self.tile_view_combo = QComboBox()
        for view in TILE_VIEWS:
            self.tile_view_combo.addItem(view.label, view.id)
        self.tile_view_combo.setCurrentIndex(self.tile_view_combo.findData(self._tile_view.id))
        self.tile_view_combo.setToolTip(
            tr("Größe der Kacheln im Scan-Bereich.\n"
            "Bei kleinen und mittleren Kacheln zeigt der Mauszeiger auf einer PDF\n"
            "kurz darauf die große Vorschau.")
        )
        self.tile_view_combo.currentIndexChanged.connect(self._on_tile_view_combo_changed)
        self.tile_view_combo.setAccessibleName(tr("Ansicht:"))
        self.tile_view_combo.setFixedHeight(KOPF_AUSWAHL_HOEHE)

        # Sortierung der Kacheln (Issue #33)
        self.sort_combo = QComboBox()
        for sid, text, _kriterium, _ab in SORT_OPTIONEN:
            self.sort_combo.addItem(text, sid)
        self.sort_combo.setCurrentIndex(self.sort_combo.findData(self._sortierung))
        # Die Spalte ist oft schmaler als der laengste Eintrag ("Datum: neueste zuerst",
        # "Date: newest first"); die geschlossene Auswahl wird dann gekuerzt. Die
        # aufgeklappte Liste zeigt jeden Eintrag ganz (Issue #118).
        self.sort_combo.view().setMinimumWidth(self.sort_combo.sizeHint().width() + 8)
        self.sort_combo.setToolTip(tr("Reihenfolge der Dateien im Scan-Bereich."))
        self.sort_combo.currentIndexChanged.connect(self._on_sort_combo_changed)
        self.sort_combo.setAccessibleName(tr("Reihenfolge:"))  # #385: nicht mit dem Reiter verwechseln
        self.sort_combo.setFixedHeight(KOPF_AUSWAHL_HOEHE)

        # Ein- oder zweizeilig je nach Breite: bei 300 px bleibt alles lesbar (Issue #342)
        self.kachel_kopf = KachelKopf(
            self.pdf_header, self.pdf_folder_count_label, self.tile_view_combo, self.sort_combo
        )
        layout.addWidget(self.kachel_kopf)

        # Favoriten-Leiste ueber der Pfadzeile (Issue #114)
        self._favoriten_vorbelegen()
        self.favoriten_leiste = FavoritenLeiste(self.config)
        self._scan_favorit_abgleichen()  # Issue #636, auch fuer Bestandsnutzer
        self.favoriten_leiste.ordner_geoeffnet.connect(self._on_favorit_geoeffnet)
        self.verbinde_hierhin_kopieren(self.favoriten_leiste)  # Issue #179
        # Favoriten und Pfadzeile eng beieinander, ohne den Panel-Abstand
        navi_layout = QVBoxLayout()
        navi_layout.setContentsMargins(0, 0, 0, 0)
        navi_layout.setSpacing(0)
        navi_layout.addWidget(self.favoriten_leiste)

        # Breadcrumb: klickbarer Pfad zum aktuellen Scan-Ordner (Explorer-Gefuehl)
        self.breadcrumb_widget = QWidget()
        self.breadcrumb_widget.setFixedHeight(20)
        self.breadcrumb_layout = QHBoxLayout(self.breadcrumb_widget)
        self.breadcrumb_layout.setContentsMargins(6, 0, 6, 0)
        self.breadcrumb_layout.setSpacing(2)
        self.breadcrumb_layout.addStretch()
        self.breadcrumb_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.breadcrumb_widget.customContextMenuRequested.connect(self._breadcrumb_menue)
        # Ordnersuche (Issue #159): Klick auf die freie Pfadzeile oder die Lupe
        # blendet das Suchfeld an Stelle der Pfadzeile ein (wie im Explorer).
        self.breadcrumb_widget.setToolTip(tr("Klicken zum Suchen nach Ordnern"))
        self.breadcrumb_widget.mousePressEvent = self._breadcrumb_klick
        self.breadcrumb_suche_btn = QToolButton()
        # Einfarbige Lupe in der Textfarbe des Schemas statt des bunten Emojis (Issue #295)
        self.breadcrumb_suche_btn.setIconSize(QSize(14, 14))
        self._lupe_einfaerben()
        melder.geaendert.connect(self._lupe_einfaerben)
        self.breadcrumb_suche_btn.setAutoRaise(True)
        self.breadcrumb_suche_btn.setFixedSize(20, 20)
        self.breadcrumb_suche_btn.setToolTip(tr("Ordner suchen"))
        self.breadcrumb_suche_btn.clicked.connect(self._ordnersuche_links_oeffnen)
        self.breadcrumb_zeile = QWidget()
        zeile_layout = QHBoxLayout(self.breadcrumb_zeile)
        zeile_layout.setContentsMargins(0, 0, 0, 0)
        zeile_layout.setSpacing(0)
        zeile_layout.addWidget(self.breadcrumb_widget, stretch=1)
        zeile_layout.addWidget(self.breadcrumb_suche_btn)
        navi_layout.addWidget(self.breadcrumb_zeile)
        # Ordner-Symbol im Feld oeffnet den Ordnerdialog des Systems (Issue #635)
        self.ordner_suche_links = OrdnerSuchfeld(
            self._ordnersuche_wurzeln, schwebend=True,
            ordnerdialog_start=lambda: str(self.config.get_scan_folder() or ""),
            pfad_oeffnen=True,  # getippter Pfad + Enter oeffnet den Ordner (Issue #650)
        )
        self.ordner_suche_links.setFixedHeight(20)
        self.ordner_suche_links.eingabe.setFixedHeight(20)
        self.ordner_suche_links.eingabe.setStyleSheet("font-size: 11px;")
        self.ordner_suche_links.treffer_gewaehlt.connect(self._on_favorit_geoeffnet)
        self.ordner_suche_links.beendet.connect(self._ordnersuche_links_schliessen)
        self.ordner_suche_links.setVisible(False)
        navi_layout.addWidget(self.ordner_suche_links)
        layout.addLayout(navi_layout)

        # Info-Label für leeren Ordner
        self.empty_label = QLabel(
            tr("Kein Scan-Ordner ausgewählt.\n\n"
            "Klicken Sie auf 'Scan-Ordner' in der Werkzeugleiste,\n"
            "um einen Ordner mit PDFs auszuwählen.")
        )
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        stil(self.empty_label, "color: $grau_66; padding: 40px;")
        layout.addWidget(self.empty_label)

        # Scroll-Bereich für PDF-Thumbnails
        self.pdf_scroll_area = QScrollArea()
        self.pdf_scroll_area.setWidgetResizable(True)
        # Ein Klick auf Kachel oder Flaeche gibt der Kachelansicht den Fokus,
        # damit Strg+A dort alle Kacheln markiert (Live-Test 08.11.2026)
        self.pdf_scroll_area.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # Kein waagerechter Rollbalken: die letzte Kachelspalte darf rechts
        # ein Stueck abgeschnitten sein (siehe _pdf_grid_columns)
        self.pdf_scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        # Container für Ordnerzeilen und Thumbnails
        self.pdf_container = QWidget()
        self.pdf_container.mousePressEvent = self._on_pdf_container_clicked
        container_layout = QVBoxLayout(self.pdf_container)
        container_layout.setSpacing(10)
        # Schmale Seitenraender: jede gesparte Breite hilft einer weiteren Kachelspalte
        raender = container_layout.contentsMargins()
        container_layout.setContentsMargins(4, raender.top(), 4, raender.bottom())
        # Ordner als Zeilen (Issue #147): eigenes Raster mit 1 oder 2 Spalten
        # ueber den PDF-Kacheln; Hoehe und Schrift unabhaengig von der
        # Kachelgroesse (#117)
        self.folder_rows_layout = QGridLayout()
        self.folder_rows_layout.setContentsMargins(0, 0, 0, 0)
        self.folder_rows_layout.setHorizontalSpacing(8)
        self.folder_rows_layout.setVerticalSpacing(3)
        container_layout.addLayout(self.folder_rows_layout)
        self.pdf_layout = QGridLayout()
        self.pdf_layout.setContentsMargins(0, 0, 0, 0)
        self.pdf_layout.setSpacing(10)
        self.pdf_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        container_layout.addLayout(self.pdf_layout)
        container_layout.addStretch(1)

        self.pdf_scroll_area.setWidget(self.pdf_container)
        self.pdf_scroll_area.hide()  # Anfangs versteckt
        layout.addWidget(self.pdf_scroll_area)

        return panel

    def create_folder_panel(self) -> QWidget:
        """Erstellt das Panel für die Zielordner.

        Inhalt:
            * Kopfzeile (Titel + Buttons)
            * Vorschlagsbereich
            * Trennlinie zum Ziehen (VorschlagTeiler, Issue #268)
            * Zielordner-Baum (FolderTreeWidget); die Korrespondenten sind seit
              Issue #160 ein Reiter der linken Spalte
        """
        panel = QWidget()
        layout = QVBoxLayout(panel)

        # Überschrift mit Buttons
        header_layout = QHBoxLayout()
        header = QLabel(tr("Zielordner"))
        header.setStyleSheet("font-size: 14px; font-weight: bold; padding: 5px;")
        header_layout.addWidget(header)
        header_layout.addStretch()

        # Button: Zielordner hinzufügen
        add_folder_btn = QPushButton(tr("+ Hinzufügen"))
        add_folder_btn.setToolTip(tr("Neuen Zielordner hinzufügen"))
        add_folder_btn.setStyleSheet("padding: 3px 8px;")
        add_folder_btn.clicked.connect(self.add_target_folder)
        header_layout.addWidget(add_folder_btn)

        # Button: Zielordner neu aufbauen
        rebuild_btn = QPushButton(tr("↻ Neu laden"))
        rebuild_btn.setToolTip(tr("Zielordner-Ansicht neu aufbauen (Lerninhalte bleiben erhalten)"))
        rebuild_btn.setStyleSheet("padding: 3px 8px;")
        rebuild_btn.clicked.connect(self.rebuild_folder_view)
        header_layout.addWidget(rebuild_btn)

        # Button: Zielordner-Ansicht leeren
        clear_btn = QPushButton(tr("🗑 Leeren"))
        clear_btn.setToolTip(tr("Zielordner-Ansicht leeren (Lerninhalte bleiben erhalten)"))
        clear_btn.setStyleSheet("padding: 3px 8px;")
        clear_btn.clicked.connect(self.clear_folder_view)
        header_layout.addWidget(clear_btn)

        layout.addLayout(header_layout)

        # Vorschläge-Bereich
        self.suggestions_label = QLabel(tr("Vorgeschlagene Ziele:"))
        self.suggestions_label.setStyleSheet("font-weight: bold; margin-top: 10px;")
        # Issue #196: "KI fragen" erscheint, solange links ein Ordner markiert ist
        suggestions_kopf = QHBoxLayout()
        suggestions_kopf.addWidget(self.suggestions_label, 1)
        self.ordner_ki_btn = self.ordner_ki_knopf_bauen()
        suggestions_kopf.addWidget(self.ordner_ki_btn)
        layout.addLayout(suggestions_kopf)

        # Kompakte Zeilen in 1-3 Spalten; die Hoehe bestimmt der Teiler weiter unten (#268)
        self.suggestions_container = VorschlagListe()
        self.suggestions_layout = self.suggestions_container.spalten

        # Platzhalter wenn keine Vorschläge
        self.no_suggestions_label = QLabel(tr("Wählen Sie eine PDF aus für Vorschläge"))
        stil(self.no_suggestions_label, "color: $grau_99; font-style: italic; padding: 10px;")
        self.suggestions_layout.addWidget(self.no_suggestions_label)

        # Zielordner-Baum
        folder_tree_container = QWidget()
        ft_layout = QVBoxLayout(folder_tree_container)
        ft_layout.setContentsMargins(0, 0, 0, 0)
        ft_layout.setSpacing(0)

        # NEU: Ordner-Baumansicht für hierarchische Struktur
        self.folder_tree = FolderTreeWidget()
        self.folder_tree.folder_selected.connect(self.on_tree_folder_selected)
        self.folder_tree.folder_double_clicked.connect(self.on_tree_folder_double_clicked)
        self.folder_tree.pdf_dropped.connect(self.on_pdf_dropped_on_folder)
        self.verbinde_hierhin_kopieren(self.folder_tree)  # Issue #179
        self.folder_tree.folder_removed.connect(self.on_folder_remove)
        self.folder_tree.move_here_requested.connect(self.on_tree_folder_selected)  # Issue #93
        self.folder_tree.folder_renamed.connect(self.on_tree_folder_renamed)
        self.folder_tree.status_message.connect(lambda t: self.statusbar.showMessage(t, 8000))
        self.folder_tree.folder_trashed.connect(self.on_ordner_in_papierkorb)  # Ordner löschen, Strg+Z
        self.folder_tree.has_pdf_selection = lambda: bool(
            self.selected_pdf or self.selected_pdfs or self._markierter_ordner is not None
        )
        self.folder_tree.ordner_dropped.connect(self.on_tree_ordner_dropped)  # Issue #196
        self.folder_tree.ordner_copy_dropped.connect(self.on_tree_ordner_copy_dropped)
        self.folder_tree.doppelte_suchen_requested.connect(self.doppelte_aufraeumen)  # Issue #299
        self.folder_tree.ordner_angaben_requested.connect(  # Issue #611
            lambda ordner: ordner_angaben_gui.starten(self, ordner))
        self.folder_tree.favorit_pruefer = self.favoriten_leiste.ist_favorit
        self.folder_tree.favorit_umschalten.connect(self.favoriten_leiste.umschalten)
        self.folder_tree.zielordner_hinzufuegen.connect(self._on_zielordner_hinzufuegen)  # Issue #258
        ft_layout.addWidget(self.folder_tree, stretch=1)

        # Alte Grid-Ansicht (ausgeblendet, für Kompatibilität)
        self.folder_container = QWidget()
        self.folder_layout = QGridLayout(self.folder_container)
        self.folder_layout.setSpacing(10)
        self.folder_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.folder_container.hide()  # Grid-Ansicht versteckt
        ft_layout.addWidget(self.folder_container)

        # Issue #268: alle Vorschlaege ohne Scrollen, Trennlinie zum Ordnerbaum ziehbar
        self.vorschlag_teiler = VorschlagTeiler(self.suggestions_container, folder_tree_container)
        self.vorschlag_teiler.merken(
            self.config.get("vorschlaege_hoehe", 0), self.config.get("vorschlaege_hoehe_fenster") or [])
        layout.addWidget(self.vorschlag_teiler, stretch=1)

        return panel


    def _auto_collect_korrespondenten(self) -> None:
        """Phase 20: Sammelt Korrespondenten aus der Sortierhistorie
        in die Verwaltungstabelle (Wiedererkennen im Text, Issue #109).

        Wird nach jedem PDF-Move aufgerufen. Idempotent: bereits
        vorhandene Korrespondenten werden nicht doppelt angelegt.
        Wir cachen den letzten Collection-Status (pro Session), um
        in schnellen Bulk-Moves nicht jedes Mal die DB zu scannen.
        """
        if not hasattr(self, "_auto_collect_done"):
            self._auto_collect_done = False
        if self._auto_collect_done:
            return
        try:
            self.db.auto_collect_from_history()
            # Nach dem ersten Sammeln pro Session sind alle
            # bisherigen Korrespondenten erfasst; neue Moves
            # fuegen nur weitere hinzu (was auto_collect_from_history
            # ebenfalls korrekt behandelt). Wir setzen den Flag
            # NICHT permanent, damit z.B. nach einem
            # historisch-Import die Liste neu befuellt wird.
        except Exception as e:
            print(f"Auto-Collect Korrespondenten Warnung: {e}")

    def _start_zeitgeber_planen(self):
        """Erstes Laden nach 100 ms, Vorladen der Bibliotheken nach 300 ms.

        Beide warten, solange der Einrichtungs-Assistent offen ist (Issue #550,
        siehe ``einrichtung_beginnt``).
        """
        self._einrichtung_offen = False
        self._laden_wartet = False
        self._warmup_wartet = False
        # Beim Bau festhalten, was die Zeitgeber aufrufen (wie frueher der direkt
        # uebergebene Bound-Method-Slot; Tests ersetzen _start_laden nur fuer den Bau)
        self._zeitgeber_laden = self._start_laden
        self._zeitgeber_warmup = self._start_warmup
        QTimer.singleShot(100, self._start_laden_planmaessig)
        QTimer.singleShot(300, self._start_warmup_planmaessig)

    def einrichtung_beginnt(self):
        """Der Einrichtungs-Assistent des ersten Starts oeffnet gleich (Issue #550).

        Bis ``einrichtung_beendet()`` warten das erste Laden und das Vorladen der
        Bibliotheken. Auf frischem Windows prueft Defender beim ersten Laden jede
        Programmbibliothek; lief das Vorladen neben dem Assistenten, stand dieser
        beim ersten „Weiter“ rund 45 s. Der Assistent braucht keins von beiden:
        er liest und schreibt nur die Einstellungen, und ohne Scan-Ordner gibt es
        noch nichts zu laden.
        """
        self._einrichtung_offen = True

    def einrichtung_beendet(self):
        """Der Assistent ist zu: wartendes Laden und Vorladen jetzt nachholen.

        Hat ``_apply_wizard_result`` schon geladen (Scan-Ordner gesetzt), faellt
        das Laden hier weg. Mehrfacher Aufruf schadet nicht.
        """
        if not self._einrichtung_offen:
            return
        self._einrichtung_offen = False
        if self._laden_wartet:
            self._start_laden()
        if self._warmup_wartet:
            self._warmup_wartet = False
            self._start_warmup()

    def _start_laden_planmaessig(self):
        """Zeitgeber des Starts: laedt gleich oder merkt das Laden fuer nach dem Assistenten vor."""
        if self._einrichtung_offen:
            self._laden_wartet = True
            return
        self._zeitgeber_laden()

    def _start_warmup_planmaessig(self):
        """Zeitgeber des Starts: laedt vor oder wartet auf das Ende des Assistenten (Issue #550)."""
        if self._einrichtung_offen:
            self._warmup_wartet = True
            return
        self._zeitgeber_warmup()

    def _start_laden(self):
        """Erstes Laden nach dem Programmstart; die erste Kachel ist gleich ausgewaehlt (Issue #292)."""
        self._laden_wartet = False
        self.initial_load()
        self._erste_kachel_auswaehlen()
        self.search_view.wiedervorlagen_pruefen(self._wiedervorlagen_hinweis)

    def _wiedervorlagen_hinweis(self, _generation, ergebnis):
        anzahl = ergebnis.get("gesamt", 0)
        if anzahl:
            self.statusbar.showMessage(
                tr("Zur Wiedervorlage fällig: {anzahl} – siehe Suche").format(anzahl=anzahl), 15000)

    def _erste_kachel_auswaehlen(self):
        """Waehlt die erste Kachel im Scan-Bereich aus, wenn noch nichts ausgewaehlt ist.

        Vorschau, Metadaten und Zielvorschlaege sind dann sofort gefuellt statt
        des leeren Hinweises (Issue #292). Ohne Dateien bleibt alles leer.
        """
        if self.selected_pdf is not None or self.selected_pdfs or not self.pdf_widgets:
            return
        self.on_pdf_clicked(self.pdf_widgets[0].pdf_path)

    def initial_load(self):
        """Lädt die initialen Daten nach dem Start."""
        # Scan-Ordner laden
        scan_folder = self.config.get_scan_folder()
        # Issue #629: Lief beim letzten Beenden eine ZIP-Ansicht, gilt der Ordner der ZIP-Datei;
        # Arbeitsordner aus frueheren Sitzungen werden geloescht
        if zip_ansicht.herkunft(scan_folder) is not None:
            scan_folder = zip_ansicht.echter_ordner(scan_folder)
            self.config.set_scan_folder(str(scan_folder))
        zip_ansicht.aufraeumen()
        # Issue #488: Antwortet das Netzlaufwerk nicht, bleibt der Ordner eingestellt;
        # load_pdfs zeigt dann den Hinweis, statt auf die Freigabe zu warten
        if scan_folder and (existiert(scan_folder) or not erreichbar(scan_folder)):
            self.file_manager.set_scan_folder(scan_folder)
            self._lade_scan_in_portionen()

        # Zielordner laden
        target_folders = self.config.get_target_folders()
        self.folder_manager.load_folders(target_folders)
        self.load_folders()

    def _on_freigabe_wieder_da(self, wurzel: str):
        """Ein Netzlaufwerk antwortet erst nach der Wartezeit: Fehlendes nachladen (Issue #488)."""
        nachgeladen = False
        scan_folder = self.file_manager.scan_folder
        if self._scan_ordner_nicht_erreichbar and scan_folder and netzpfad.netz_wurzel(scan_folder) == wurzel:
            self.load_pdfs()
            self._erste_kachel_auswaehlen()
            nachgeladen = True
        if any(netzpfad.netz_wurzel(f) == wurzel for f in self.folder_manager.nicht_erreichbar):
            self.folder_manager.load_folders(self.config.get_target_folders())
            self.load_folders()
            nachgeladen = True
        if nachgeladen:
            self.statusbar.showMessage(tr("Netzlaufwerk wieder erreichbar: {name}").format(name=wurzel), 5000)

    # Issue #435: Beim Ordnerwechsel entstehen so viele Kacheln sofort; der Rest folgt in
    # Portionen von hoechstens KACHEL_PORTION_MS, dazwischen bleibt das Fenster bedienbar
    KACHELN_SOFORT = 30
    KACHEL_PORTION_MS = 25

    def kacheln_im_aufbau(self) -> bool:
        """Fehlen nach einem Ordnerwechsel noch Kacheln (Issue #435)?"""
        return bool(self._kacheln_offen or self._office_offen) or self._kachel_aufbau_timer.isActive()

    def _kachel_aufbau_abbrechen(self):
        self._kachel_aufbau_timer.stop()
        self._kacheln_offen = []
        self._office_offen = []
        self._aufbau_pdfs = []
        self._aufbau_staende = None
        self._auswahl_nach_aufbau = None

    def _kacheln_portion(self):
        """Legt die naechsten Kacheln eines grossen Ordners an (Issue #435)."""
        ende = time.monotonic() + self.KACHEL_PORTION_MS / 1000.0
        while self._kacheln_offen:
            pdf_path = self._kacheln_offen.pop(0)
            i = len(self.pdf_widgets)
            try:
                widget = self._erzeuge_pdf_kachel(pdf_path)
            except Exception:  # noqa: BLE001 - eine Kachel darf den Aufbau der uebrigen nicht anhalten
                logging.getLogger(f"pdf_sortier_meister.{__name__}").exception("Kachel konnte nicht angelegt werden: %s", pdf_path.name)
                continue
            self.pdf_layout.addWidget(widget, i // self._grid_cols, i % self._grid_cols)
            self.pdf_widgets.append(widget)
            if time.monotonic() >= ende:
                break
        if self._kacheln_offen:
            self._kachel_aufbau_timer.start()
            return
        office_files, self._office_offen = self._office_offen, []
        pdf_files, self._aufbau_pdfs = self._aufbau_pdfs, []
        ordner, self._auswahl_nach_aufbau = self._auswahl_nach_aufbau, None
        staende, self._aufbau_staende = self._aufbau_staende, None
        self._add_office_widgets(office_files, len(self.pdf_widgets))
        self._sortiere_kacheln(staende)
        self._sicher_zaehlen_spaeter()
        self._schedule_pre_caching(pdf_files)
        self._doppelte_im_ordner.neu_geladen()
        # Die gemerkte Datei des Ordners stand nicht in der ersten Portion (Issue #340);
        # hat der Nutzer inzwischen selbst etwas ausgewaehlt, bleibt es dabei
        if ordner is not None and self.selected_pdf is None and not self.selected_pdfs:
            self._auswahl_nach_ordnerwechsel(ordner)

    def _dateizahlen_anzeigen(self):
        """Beide Zaehler aus demselben Stand, auch waehrend des Kachelaufbaus."""
        count = len(self.pdf_widgets) + len(self._kacheln_offen) + len(self._office_offen)
        pdfs = count - len(self.office_widgets) - len(self._office_offen)
        ordner = sum(not k.is_parent for k in self.folder_tiles)
        text = (tr("{anzahl} Datei") if count == 1 else tr("{anzahl} Dateien")).format(anzahl=count)
        if ordner:
            text += f" · {ordner} Ordner"
        if self.zip_zeilen:
            text += f" · {len(self.zip_zeilen)} ZIP"
        self.pdf_folder_count_label.setText(text)
        self.pdf_count_label.setText(tr("PDFs: {anzahl}").format(anzahl=pdfs))

    def load_pdfs(self):
        """Lädt die PDFs aus dem Scan-Ordner.

        Nach der Rueckkehr stehen alle Kacheln in ``pdf_widgets``. Ausnahme ist der
        Ordnerwechsel (``_laden_in_portionen``, Issue #435): In einem grossen Ordner entstehen
        dann nur die ersten Kacheln sofort, die uebrigen nach und nach (:meth:`_kacheln_portion`).
        """
        self._sicher_abbrechen()
        self._sicher_anzeigen(0)
        in_portionen = self._laden_in_portionen
        self._kachel_aufbau_abbrechen()
        # Alte Widgets aus beiden Rastern entfernen (Ordnerzeilen, PDFs)
        for grid in (self.folder_rows_layout, self.pdf_layout):
            while grid.count():
                item = grid.takeAt(0)
                if item.widget():
                    item.widget().cleanup() if hasattr(item.widget(), 'cleanup') else None
                    item.widget().deleteLater()
        self.pdf_widgets.clear()
        self.folder_tiles = []
        self.zip_zeilen = []

        # Issue #488: Antwortet das Netzlaufwerk nicht, wird der Ordner gar nicht erst gelesen
        self._scan_ordner_nicht_erreichbar = bool(
            self.file_manager.scan_folder and not erreichbar(self.file_manager.scan_folder)
        )
        if self._scan_ordner_nicht_erreichbar:
            self._update_breadcrumb(self.file_manager.scan_folder)
            self.empty_label.setText(
                tr("Der Scan-Ordner liegt auf einem Netzlaufwerk, das gerade nicht erreichbar ist.\n\n"
                   "Ordner: {scan_folder}\n\n"
                   "Sobald das Laufwerk wieder antwortet: „Aktualisieren“ (F5).").format(
                    scan_folder=self.file_manager.scan_folder)
            )
            self.empty_label.show()
            self.pdf_scroll_area.hide()
            self.pdf_count_label.setText(tr("PDFs: 0"))
            self.pdf_folder_count_label.setText(tr("0 Dateien"))
            return

        # PDFs und Unterordner laden (Explorer-Gefuehl, Issue #29)
        pdf_files = self.file_manager.get_pdf_files()
        office_files = self.file_manager.get_office_files()
        scan_folder = self.file_manager.scan_folder
        subfolders = self.folder_manager.get_subfolders(scan_folder) if scan_folder else []
        parent_folder = None
        if scan_folder and scan_folder.parent != scan_folder and existiert(scan_folder.parent):
            parent_folder = scan_folder.parent
        zip_herkunft = zip_ansicht.herkunft(scan_folder)  # Issue #629: Ansicht einer ZIP-Datei
        if zip_herkunft is not None and not zip_herkunft[1]:
            parent_folder = zip_herkunft[0].parent  # ".." fuehrt zurueck zum Ordner des ZIPs
        zip_dateien = [] if zip_herkunft is not None else zip_ansicht.zip_dateien(scan_folder) if scan_folder else []
        self._update_breadcrumb(scan_folder)
        self.favoriten_leiste.set_aktueller_ordner(scan_folder)

        if not pdf_files and not office_files and not subfolders and not zip_dateien and parent_folder is None:
            self.empty_label.setText(
                tr("Keine PDFs im Scan-Ordner gefunden.\n\nOrdner: {scan_folder}").format(scan_folder=self.file_manager.scan_folder)
            )
            self.empty_label.show()
            self.pdf_scroll_area.hide()
            self.pdf_count_label.setText(tr("PDFs: 0"))
            self.pdf_folder_count_label.setText(tr("0 Dateien"))
            return

        self.empty_label.hide()
        self.pdf_scroll_area.show()

        # Header aktualisieren
        ordnername = self.file_manager.scan_folder.name
        self.pdf_header.setze_ordner(tr("PDFs in: {name}").format(name=ordnername), ordnername)
        self.pdf_header.setToolTip(str(self.file_manager.scan_folder))
        # Ordnerzeilen zuerst (".." und Unterordner, Issue #147), darunter die PDFs
        self._grid_cols = self._pdf_grid_columns()
        self._folder_cols = self._folder_grid_columns()
        tile_folders = ([(parent_folder, True)] if parent_folder else []) + [
            (f, False) for f in subfolders
        ]
        for folder, is_parent in tile_folders:
            self.folder_tiles.append(self._erzeuge_ordnerzeile(
                folder,
                pdf_count=None if is_parent else self.folder_manager.count_pdfs(folder),
                is_parent=is_parent,
            ))
        self.zip_zeilen = zip_zeile.erzeuge_zeilen(self, scan_folder) if zip_dateien else []
        self._place_folder_rows()
        self._ordner_markierung_anwenden()  # Issue #196: markierter Ordner bleibt markiert

        if not pdf_files:
            self._add_office_widgets(office_files, 0)
            self._dateizahlen_anzeigen()
            self._pending_thumbnails = 0
            self._thumbnails_signal_emitted = True
            self.thumbnails_loaded.emit()
            self._schedule_pre_caching([])
            self._doppelte_im_ordner.neu_geladen()  # Issue #245
            return

        # Thumbnail-Ladetracking initialisieren
        self._pending_thumbnails = len(pdf_files)
        self._thumbnails_signal_emitted = False

        spaeter: list[Path] = []
        if in_portionen and len(pdf_files) > self.KACHELN_SOFORT:
            # Gleich in der Reihenfolge der Anzeige anlegen: die ersten Kacheln stehen dann oben.
            # Aenderungszeit und Groesse einmal aus dem Verzeichnis, nicht je Datei von der Platte
            try:
                self._aufbau_staende = {
                    n: (e.mtime_ns / 1e9, e.groesse) for n, e in ordner_lesen(scan_folder, (".pdf",)).items()
                }
            except OSError:
                self._aufbau_staende = None
            pdf_files = self._kachel_reihenfolge(pdf_files, self._aufbau_staende)
            spaeter = pdf_files[self.KACHELN_SOFORT:]

        # Widgets erstellen
        for i, pdf_path in enumerate(pdf_files[:len(pdf_files) - len(spaeter)]):
            widget = self._erzeuge_pdf_kachel(pdf_path)
            self.pdf_layout.addWidget(widget, i // self._grid_cols, i % self._grid_cols)
            self.pdf_widgets.append(widget)

        if spaeter:
            # Zahl und Meldung gelten schon fuer den ganzen Ordner; Office-Dateien, Analyse und
            # die Suche nach doppelten Dateien folgen, wenn alle Kacheln stehen
            self._kacheln_offen = spaeter
            self._office_offen = list(office_files)
            self._aufbau_pdfs = list(pdf_files)
            self._dateizahlen_anzeigen()
            self.statusbar.showMessage(tr("{anzahl} PDFs geladen").format(anzahl=len(pdf_files)), 3000)
            self._kachel_aufbau_timer.start()
            return

        self._add_office_widgets(office_files, len(pdf_files))

        # Falls keine PDFs, Signal sofort senden
        if self._pending_thumbnails == 0:
            self.thumbnails_loaded.emit()
            self._thumbnails_signal_emitted = True

        self._sortiere_kacheln()

        # Statusleiste aktualisieren
        self._dateizahlen_anzeigen()
        self.statusbar.showMessage(tr("{anzahl} PDFs geladen").format(anzahl=len(pdf_files)), 3000)

        # Pre-Caching starten: PDFs im Hintergrund analysieren
        # Verzögert starten damit UI erstmal fertig geladen wird
        self._schedule_pre_caching(pdf_files)
        # Inhaltsgleiche Dateien kennzeichnen (Issue #245); gerechnet wird im Hintergrund
        self._doppelte_im_ordner.neu_geladen()
        self._sicher_zaehlen_spaeter()  # Issue #591

    def _erzeuge_ordnerzeile(self, folder: Path, pdf_count, is_parent: bool = False) -> FolderTileWidget:
        """Ordnerzeile mit allen Signalen (``load_pdfs`` und Ordner-Beobachtung, Issue #319)."""
        tile = FolderTileWidget(folder, pdf_count=pdf_count, is_parent=is_parent)
        tile.double_clicked.connect(self.on_folder_tile_double_clicked)
        if is_parent:
            # Die ".."-Zeile wirkt wie eine Schaltflaeche -> Einfachklick (Issue #50)
            tile.clicked.connect(self.on_parent_tile_clicked)
            # Der Knopf "Zurück" steht in dieser Zeile (Issue #342)
            tile.zurueck_requested.connect(self.on_navigate_back)
            tile.setze_zurueck(self._folder_history[-1] if self._folder_history else None)
        tile.pdf_dropped.connect(self.on_pdf_dropped_on_folder)
        self.verbinde_hierhin_kopieren(tile)  # Issue #179
        self.verbinde_ordnerzeile(tile)  # Issue #183
        self.verbinde_ordner_markierung(tile)  # Issue #196
        tile.favorit_pruefer = self.favoriten_leiste.ist_favorit
        tile.favorit_umschalten.connect(self.favoriten_leiste.umschalten)
        return tile

    def _erzeuge_pdf_kachel(self, pdf_path: Path) -> PDFThumbnailWidget:
        """Kachel einer PDF mit allen Signalen (``load_pdfs`` und Ordner-Beobachtung, Issue #232)."""
        widget = PDFThumbnailWidget(pdf_path, view=self._tile_view)
        self._kopie_hinweis_anwenden(widget)  # Issue #179
        widget.clicked.connect(self.on_pdf_clicked)
        widget.ctrl_clicked.connect(self.on_pdf_ctrl_clicked)
        widget.shift_clicked.connect(self.on_pdf_shift_clicked)
        widget.double_clicked.connect(self.on_pdf_double_clicked)
        widget.open_requested.connect(self.open_pdf)
        widget.rename_requested.connect(self.on_pdf_rename)
        widget.delete_requested.connect(self.on_pdf_delete)
        widget.move_requested.connect(self.on_pdf_move)
        widget.copy_requested.connect(self.on_pdf_copy)
        widget.batch_rename_requested.connect(self.on_batch_rename)
        widget.auswahl_ablegen_requested.connect(self.auswahl_nach_vorschlag_ablegen)
        widget.feld_fuer_alle_requested.connect(  # Issue #602
            lambda: feld_fuer_alle_gui.ausfuehren(self, list(self.selected_pdfs)))
        widget.split_requested.connect(self.on_pdf_split)
        widget.seiten_requested.connect(self.on_pdf_seiten)  # Issue #280
        widget.extern_requested.connect(self.on_pdf_extern)  # Issue #335
        widget.ki_split_requested.connect(self.on_pdf_ki_split)
        widget.merge_requested.connect(self.on_pdf_merge)
        widget.duplex_requested.connect(self.on_pdf_duplex)  # Issue #492
        widget.stack_requested.connect(self.on_pdf_stacked)
        widget.rotate_requested.connect(self.on_pdf_rotate)
        widget.reocr_requested.connect(self.on_pdf_reocr)
        widget.straighten_requested.connect(self.on_pdf_straighten)
        widget.reocr_sprache_requested.connect(self._ocr_schwer_lesbar.sprache_wiederholen)
        widget.handschrift_requested.connect(self._ocr_schwer_lesbar.handschrift)
        widget.entsperren_requested.connect(self.on_pdf_entsperren)  # Issue #244
        # Thumbnail-Ladetracking
        widget.thumbnail_ready.connect(self._on_thumbnail_loaded)
        # Gruen, wenn schon ein KI-Vorschlag im Cache liegt (Issue #81)
        widget.has_ai_suggestion = self.pdf_cache.has_llm_suggestions(pdf_path)
        # Warndreieck, wenn der OCR-Text laut Analyse schlecht erkannt ist (Issue #47)
        widget.ocr_schlecht = self.pdf_cache.ocr_schlecht(pdf_path)
        return widget

    @property
    def office_widgets(self) -> list[OfficeThumbnailWidget]:
        """Die Kacheln der .docx/.xlsx (sie stehen mit den PDFs in ``pdf_widgets``, Issue #9)."""
        return [w for w in self.pdf_widgets if isinstance(w, OfficeThumbnailWidget)]

    def _add_office_widgets(self, office_files: list[Path], start_index: int):
        """Kacheln fuer .docx/.xlsx hinter den PDFs im Raster (Issue #9).

        Sie nutzen dieselben Signale und Wege wie PDF-Kacheln (Auswahl,
        Vorschlaege, Verschieben, Ziehen); Stapeln, Drehen, OCR usw. gibt es
        nur bei PDFs.
        """
        for j, pfad in enumerate(office_files):
            widget = OfficeThumbnailWidget(pfad, view=self._tile_view)
            self._kopie_hinweis_anwenden(widget)  # Issue #179
            widget.clicked.connect(self.on_pdf_clicked)
            widget.ctrl_clicked.connect(self.on_pdf_ctrl_clicked)
            widget.shift_clicked.connect(self.on_pdf_shift_clicked)
            widget.double_clicked.connect(self.open_office_file)
            widget.open_requested.connect(self.open_office_file)
            widget.move_requested.connect(self.on_pdf_move)
            widget.delete_requested.connect(self.on_office_delete)
            widget.convert_requested.connect(self.on_office_convert)
            widget.bilder_zusammenfuegen_requested.connect(self.on_bilder_zusammenfuegen)
            widget.bild_entzerren_requested.connect(self.on_bild_entzerren)  # Issue #205
            widget.rotate_requested.connect(self.on_bild_rotate)  # Issue #252
            widget.mehrere_umwandeln_requested.connect(self.on_mehrere_umwandeln)
            widget.anhaenge_herauslegen_requested.connect(self.on_mail_anhaenge_herauslegen)  # Issue #642
            widget.selected = pfad == self.selected_pdf or pfad in self.selected_pdfs
            i = start_index + j
            self.pdf_layout.addWidget(widget, i // self._grid_cols, i % self._grid_cols)
            self.pdf_widgets.append(widget)

    def _on_office_preview_requested(self, pfad: Path):
        """Das Detail-Panel zeigt eine .docx/.xlsx: Seitenvorschau im Hintergrund erzeugen."""
        self._office_preview_pfad = pfad
        self._start_office_vorschau()

    def _start_office_vorschau(self):
        """Erzeugt die gewuenschte Vorschau; es laeuft hoechstens eine Umwandlung zugleich."""
        if self._office_vorschau_worker is not None or self._office_preview_pfad is None:
            return
        worker = OfficeVorschauWorker(self._office_preview_pfad, self)
        worker.fertig.connect(self._on_office_vorschau)
        worker.mail_anhaenge.connect(self.detail_panel.mail_anhaenge_zeigen)
        self._office_vorschau_worker = worker
        worker.start()

    def _on_office_vorschau(self, pfad: Path, pdf, fehler):
        self._office_vorschau_worker = None
        if self._office_preview_pfad is None:
            return
        if self._office_preview_pfad != pfad:
            self._start_office_vorschau()  # inzwischen eine andere Datei gewuenscht
            return
        if self.selected_pdf != pfad:
            return  # inzwischen etwas anderes ausgewaehlt
        if pdf is not None:
            self.detail_panel.preview.load_pdf(pdf)
        else:
            self.detail_panel.preview.show_message(tr("Vorschau nicht möglich:\n{fehler}").format(fehler=fehler))

    def on_office_delete(self, pfad: Path):
        """Kontextmenue "Loeschen" einer .docx/.xlsx (gleicher Weg und gleiche Rueckfrage wie bei PDFs)."""
        if self._auswahl_loeschen_statt(pfad):
            return
        self._datei_loeschen(pfad, tr("Datei löschen"), tr("diese Datei"), self._remove_office_widget)

    def _remove_office_widget(self, pfad: Path):
        was_selected = self.selected_pdf == pfad
        self.remove_pdf_widget(pfad)
        if was_selected:
            self.detail_panel.clear()
        office_vorschau.vorschau_loeschen(pfad)
        self._relayout_pdf_grid(force=True)

    def open_office_file(self, pfad: Path):
        """Oeffnet eine .docx/.xlsx im Standardprogramm."""
        try:
            open_with_default_app(pfad)
        except OSError:
            QMessageBox.warning(self, tr("Öffnen"), tr("Datei konnte nicht geöffnet werden:\n{pfad}").format(pfad=pfad))

    def on_office_convert(self, pfad: Path, pdfa: bool):
        """Kontextmenue "In PDF umwandeln": Hintergrund-Thread, PDF entsteht neben der Datei."""
        if ist_bild_datei(pfad):  # Issue #184
            self.on_bild_convert(pfad)
            return
        self._office_umwandeln([pfad], pdfa)

    def on_mail_anhaenge_herauslegen(self, pfad: Path):
        """PDF-Anhaenge einer Mail neben das Original legen; sie erscheinen als neue Kacheln (Issue #642)."""
        from src.core import eml_ansicht

        try:
            abgelegt = eml_ansicht.pdf_anhaenge_herauslegen(pfad)
        except (eml_ansicht.MailFehler, OSError) as e:
            QMessageBox.warning(self, tr("PDF-Anhänge in den Scan-Ordner legen"),
                                tr("Die Anhänge konnten nicht abgelegt werden: {e}").format(e=e))
            return
        if not abgelegt:
            self.statusbar.showMessage(tr("Die Mail enthält keine PDF-Anhänge."), 6000)
            return
        for neu in abgelegt:
            index_melden("datei_aufnehmen", str(neu))
        if len(abgelegt) == 1:
            self.statusbar.showMessage(
                tr("1 Anhang in den Scan-Ordner gelegt: {name}").format(name=abgelegt[0].name), 6000)
        else:
            self.statusbar.showMessage(
                tr("{anzahl} Anhänge in den Scan-Ordner gelegt").format(anzahl=len(abgelegt)), 6000)
        self.load_pdfs()
        if self._pdf_widget_for(abgelegt[0]) is not None:
            self.on_pdf_clicked(abgelegt[0])
            self.zur_kachel_scrollen(abgelegt[0])

    def on_mehrere_umwandeln(self, pfade: list, pdfa: bool):
        """Kontextmenue der Mehrfachauswahl: jede markierte Datei ein eigenes PDF (Live-Test 08.11.2026)."""
        reihenfolge = {w.pdf_path: i for i, w in enumerate(self.pdf_widgets)}
        pfade = sorted((Path(p) for p in pfade), key=lambda p: reihenfolge.get(p, len(reihenfolge)))
        if pfade and all(ist_bild_datei(p) for p in pfade):
            self.bilder_einzeln_umwandeln(pfade)
        elif pfade:
            office = [p for p in pfade if not ist_bild_datei(p)]
            bilder = [p for p in pfade if ist_bild_datei(p)]
            if bilder:
                self._office_umwandeln(office, pdfa, danach_bilder=bilder)
            else:
                self._office_umwandeln(office, pdfa)

    def _office_umwandeln(self, pfade: list[Path], pdfa: bool, danach_bilder=None):
        if self._office_worker is not None or self._bild_beschaeftigt():
            self.statusbar.showMessage(tr("Eine Umwandlung läuft noch - bitte warten."), 4000)
            return
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        self.statusbar.showMessage(tr("Wandle in PDF um: {name}…").format(name=pfade[0].name))
        worker = OfficeConvertWorker(pfade, pdfa, self)
        if len(pfade) > 1:
            worker.fortschritt.connect(
                lambda i, n, p: self.statusbar.showMessage(tr("Wandle in PDF um ({i}/{n}): {name}…").format(i=i, n=n, name=p.name)))
        worker.fertig.connect(self._on_office_converted)
        if danach_bilder:
            # Erst nach der Office-Verarbeitung ist die Fortschrittsanzeige wieder frei.
            worker.fertig.connect(lambda _: self.bilder_einzeln_umwandeln(danach_bilder))
        self._office_worker = worker
        worker.start()

    def _on_office_converted(self, ergebnisse: list):
        self._office_worker = None
        QApplication.restoreOverrideCursor()
        fehler = []
        hinweise = []
        erzeugt = []
        lesbar = []  # (Quelle, PDF): nur diese Originale werden zur Wahl gestellt (Issue #184)
        for quelle, erg, fehlertext in ergebnisse:
            if erg is None:
                fehler.append(f"{quelle.name}: {fehlertext}")
                continue
            erzeugt.append(erg.pdf)
            index_melden("datei_aufnehmen", str(erg.pdf))
            # Eine XRechnung (Issue #606) ist das Original; ihre Ansicht ersetzt sie nie
            # ebenso eine Mail (Issue #630): ihre Ansicht enthaelt die Anhaenge nicht
            if pdf_lesbar(erg.pdf) and not ist_xrechnung(quelle) and quelle.suffix.lower() not in MAIL_ENDUNGEN:
                lesbar.append((quelle, erg.pdf))
            hinweise.extend(f"{quelle.name}: {h}" for h in erg.hinweise)
            self.statusbar.showMessage(
                tr("PDF erstellt ({werkzeug}{0}): {name}").format(', PDF/A' if erg.pdfa else '', werkzeug=erg.werkzeug, name=erg.pdf.name), 6000
            )
        if lesbar:
            # Eine Frage fuer alle Originale, nicht eine je Datei
            self.original_nach_umwandeln([q for q, _ in lesbar], [p for _, p in lesbar])
        if len(erzeugt) > 1:
            self.statusbar.showMessage(tr("{anzahl} PDFs erstellt").format(anzahl=len(erzeugt)), 6000)
        if erzeugt:
            self.load_pdfs()
            # Das neue PDF wie angeklickt auswaehlen (load_pdfs baut die Kacheln synchron)
            widget = self._pdf_widget_for(erzeugt[0])
            if widget is not None:
                self.on_pdf_clicked(erzeugt[0])
                self.zur_kachel_scrollen(erzeugt[0])
        if fehler:
            QMessageBox.warning(self, tr("In PDF umwandeln"), "\n".join(fehler))
        elif hinweise:
            QMessageBox.information(self, tr("In PDF umwandeln"), "\n".join(hinweise))

    def _schedule_pre_caching(self, pdf_files: list[Path], delay_ms: int = 500):
        """Startet das Pre-Caching verzoegert ueber einen fenstergebundenen Timer.

        Ein freies QTimer.singleShot(lambda) wuerde auch nach dem Schliessen des
        Fensters noch feuern und auf geloeschte Widgets zugreifen.
        """
        if not hasattr(self, "_precache_timer"):
            self._precache_timer = QTimer(self)
            self._precache_timer.setSingleShot(True)
            self._precache_timer.timeout.connect(
                lambda: self._start_pre_caching(self._precache_pending or [])
            )
        self._precache_pending = list(pdf_files)
        self._precache_timer.start(delay_ms)

    def _start_pre_caching(self, pdf_files: list[Path]):
        """Startet das Pre-Caching für alle PDFs im Hintergrund."""
        analysis_n, llm_n = self.pdf_cache.pre_cache(pdf_files)
        self._update_cache_status()
        self._hinweis_ohne_grafikkarte_pruefen(analysis_n + llm_n)
        if analysis_n:
            self.statusbar.showMessage(tr("Analysiere {analysis_n} PDFs im Hintergrund...").format(analysis_n=analysis_n), 2000)
        elif llm_n:
            self.statusbar.showMessage(tr("Hole KI-Vorschläge für {llm_n} PDFs im Hintergrund...").format(llm_n=llm_n), 2000)

    def _hinweis_ohne_grafikkarte_pruefen(self, anzahl: int) -> None:
        """Beim ersten Analysieren der Sitzung: Hinweis, wenn Ollama auf dem Prozessor rechnet (Issue #596)."""
        from src.gui.hinweis_ohne_grafikkarte import KONFIG_AUS, rechnet_lokal_ohne_grafikkarte
        if anzahl <= 0 or self._hinweis_ohne_grafikkarte_geprueft:
            return
        if self.config.get(KONFIG_AUS, False):
            return
        if not (self.hybrid_classifier.is_llm_available()
                and self.config.get("llm_precache_enabled", True)):
            return
        self._hinweis_ohne_grafikkarte_geprueft = True
        if rechnet_lokal_ohne_grafikkarte(self.hybrid_classifier):
            self.hinweis_ohne_grafikkarte.zeigen(anzahl)

    def _hinweis_ohne_grafikkarte_aus(self) -> None:
        from src.gui.hinweis_ohne_grafikkarte import KONFIG_AUS
        self.config.set(KONFIG_AUS, True)

    def _precache_progress(self) -> tuple[int, int, int]:
        """Liefert (analysiert, mit KI-Vorschlägen, gesamt) für die geladenen PDFs."""
        # Ohne Dateizugriffe: wird bei jeder fertigen Analyse und jedem KI-Aufruf gerufen
        pfade = [widget.pdf_path for widget in self.pdf_widgets]
        analyzed, llm_done = self.pdf_cache.fortschritt(pfade)
        return analyzed, llm_done, len(pfade)

    def _on_llm_activity_changed(self):
        """KI-Aufruf hat begonnen oder geendet: Uhr starten/stoppen."""
        from src.core.llm_activity import get_llm_activity
        if get_llm_activity().is_busy():
            if not self._activity_timer.isActive():
                self._activity_timer.start()
        else:
            self._activity_timer.stop()
        self._update_cache_status()

    def _update_cache_status(self):
        """Aktualisiert die Fortschrittsanzeige der Hintergrund-Analyse."""
        from src.core.llm_activity import get_llm_activity
        activity = get_llm_activity()
        analyzed, llm_done, total = self._precache_progress()
        parts = []
        if total > 0:
            if analyzed < total:
                parts.append(tr("Durchsuche PDFs… {analyzed}/{total}").format(analyzed=analyzed, total=total))
            llm_active = (
                self.hybrid_classifier.is_llm_available()
                and self.config.get("llm_precache_enabled", True)
            )
            hinweis = self._llm_health()[1] if getattr(self, "_llm_request_error", None) else None
            if llm_active and llm_done < total and hinweis is not None:
                # Issue #291: Der Anbieter scheitert (z.B. Modell fehlt) - sagen, woran es
                # haengt, statt eines Zaehlers, der stehen bleibt
                parts.append(tr("KI kommt nicht weiter ({llm_done}/{total}): {problem}").format(
                    llm_done=llm_done, total=total, problem=hinweis.problem))
            elif llm_active and llm_done < total:
                # Issue #596: Zaehler „Dokument 3 von 12“ (das gerade bearbeitete)
                parts.append(tr("KI verschlagwortet Ihre PDFs… Dokument {nummer} von {total}").format(
                    nummer=llm_done + 1, total=total))
        # Laufender KI-Aufruf (Pre-Cache, Metadaten, Chat): Uhr + Schaetzung (Issue #68)
        jobs = activity.jobs()
        if jobs:
            job = jobs[0]
            label = f" „{job.label}“" if job.label else ""
            parts.append(tr("KI arbeitet{label} {0}").format(activity.describe(), label=label))
        if self._last_llm_error:
            name, error = self._last_llm_error
            parts.append(tr("⚠ KI-Fehler (Doppelklick)"))
            self.cache_status_label.setToolTip(
                tr(
                    "Letzter KI-Fehler bei „{name}“:\n{error}\n\n"
                    "Doppelklick zeigt Details und öffnet die Log-Datei."
                ).format(name=name, error=error)
            )
        else:
            self.cache_status_label.setToolTip(tr("Doppelklick zeigt Details zur Hintergrund-Analyse."))
        self.cache_status_label.setText(" | ".join(parts))

    def _on_llm_suggestions_ready(self, pdf_path: Path):
        """KI-Vorschläge für eine PDF wurden abgerufen (Cache-Signal)."""
        self._clear_llm_error_if_recovered(pdf_path)
        self._set_llm_reachable(True)
        self._update_cache_status()
        self._mark_thumbnail_ai_suggestion(pdf_path)
        self._refresh_detail_panel_after_llm(pdf_path)
        if self._sortierung.startswith(("korrespondent_", "kategorie_")):
            # Neue Zuordnungen gebündelt zeigen, ohne die Kacheln neu anzulegen.
            if not hasattr(self, "_sortier_timer"):
                self._sortier_timer = QTimer(self)
                self._sortier_timer.setSingleShot(True)
                self._sortier_timer.timeout.connect(self._sortiere_kacheln)
            self._sortier_timer.start(500)

    def _mark_thumbnail_ai_suggestion(self, pdf_path: Path):
        """Hinterlegt die Kachel der PDF gruen, sobald ein KI-Vorschlag da ist (Issue #81)."""
        for widget in self.pdf_widgets:
            if widget.pdf_path == pdf_path:
                widget.has_ai_suggestion = self.pdf_cache.has_llm_suggestions(pdf_path)
                break

    def _clear_llm_error_if_recovered(self, pdf_path: Path):
        """Setzt „KI-Fehler“ zurück, wenn der Fehler behoben ist.

        Behoben heißt: die betroffene PDF hat jetzt ein Ergebnis, oder der
        Pre-Cache-Lauf ist zu Ende und nach dem Fehler kamen nur noch Erfolge
        (z.B. weil der Provider auf einen Rückfall umgeschaltet hat).
        """
        if not self._last_llm_error:
            return
        self._llm_success_since_error = True
        failed_name = self._last_llm_error[0]
        run_finished = self.pdf_cache.llm_pending_count() == 0
        if pdf_path.name == failed_name or run_finished:
            self._last_llm_error = None
            self._llm_success_since_error = False

    def _refresh_detail_panel_after_llm(self, pdf_path: Path) -> bool:
        """Traegt frische KI-Vorschlaege ins Detail-Panel ein, wenn die PDF
        gerade ausgewaehlt ist und der Nutzer dort noch nichts geaendert hat.

        Vorher blieb das Panel auf dem Stand von vor der KI-Abfrage stehen; man
        musste eine andere PDF und dann wieder diese anklicken.

        Returns:
            True, wenn das Panel aktualisiert wurde.
        """
        if self.selected_pdf != pdf_path or len(self.selected_pdfs) > 1:
            return False
        panel = getattr(self, "detail_panel", None)
        if panel is None or panel.get_current_pdf() != pdf_path:
            return False
        if panel.has_user_edits():
            return False
        result = self.pdf_cache.get(pdf_path)
        if result is None or not self.pdf_cache.get_llm_suggestions(pdf_path):
            return False
        detected_date = self._detected_date_from(result.dates)
        self._populate_detail_panel(pdf_path, result, detected_date)
        # Ordnervorschlaege nachziehen: die KI nennt jetzt evtl. einen Ablageort
        base = getattr(self, "_folder_suggestions_base", None)
        if base is not None:
            suggestions = self._with_ki_folder(pdf_path, base, detected_date)
            self.display_suggestions(suggestions)
            self.folder_tree.set_suggestion_folders([s.folder_path for s in suggestions])
        self.statusbar.showMessage(tr("KI-Vorschläge für {name} eingetragen").format(name=pdf_path.name), 4000)
        return True

    def _with_ki_folder(self, pdf_path: Path, suggestions: list, detected_date: str = None) -> list:
        """Ergaenzt die Ordnervorschlaege um den "zielordner" aus dem KI-Vorschlag.

        Die KI kennt die Ablageorte aehnlicher Dokumente (Sortierhistorie und
        Suchindex) und nennt den passenden Ordner mit dem Jahr DIESES Dokuments.
        Dazu kommt hoechstens ein Vorschlag fuer einen NEUEN Ordner (Issue #116).
        """
        merged = self._with_existing_ki_folder(pdf_path, suggestions, detected_date)
        merged = self._with_einheit_folder(pdf_path, merged, detected_date)
        geordnet = self._ordnen(pdf_path, self._with_new_folder(pdf_path, merged, detected_date))
        # Issue #268: KI-, Einheiten- und Neuer-Ordner-Vorschlag kamen bisher zusaetzlich zu
        # "Max. Vorschlaege" dazu; jetzt fallen dafuer die schwaechsten am Ende weg
        return geordnet[:max(int(self.config.get("max_suggestions", 5) or 5), 1)]

    def _einheiten_fuer_prompt(self) -> list[dict]:
        """Gelernte Einheiten mit Ablageort relativ zum Zielordner (fuer den KI-Prompt, Issue #257)."""
        from src.core.similar_documents import relative_folder
        roots = self.config.get_target_folders()
        return [{**z, "ablageort": relative_folder(z.get("target_folder"), roots)}
                for z in self.db.get_einheit_zuordnungen()]

    def _with_einheit_folder(self, pdf_path: Path, suggestions: list, detected_date: str = None) -> list:
        """Ordner, in den Dokumente derselben Einheit/Verbrauchsstelle zuletzt abgelegt wurden (Issue #257).

        Die Einheit kommt aus dem KI-Vorschlag, die Zaehlernummer bzw. das Vertragskonto
        zusaetzlich aus dem Text - der gelernte Ordner steht dann oben, auch wenn aehnliche
        Dokumente einer anderen Wohnung haeufiger sind.
        """
        try:
            from src.core.similar_documents import merge_folder_suggestion, vorschlag_jahr
            zuordnungen = self.db.get_einheit_zuordnungen()
            if not zuordnungen:
                return list(suggestions)
            metas = [m for s in (self.pdf_cache.get_llm_suggestions(pdf_path) or [])
                     if isinstance(m := getattr(s, "metadata", None), dict)]
            meta = next((m for m in metas if m.get("einheit") or m.get("einheit_kennung")), {})
            steuerjahr = next((m["steuerjahr"] for m in metas if m.get("steuerjahr")), None)
            text = self._vorschlag_text(pdf_path)
            vorschlag = einheiten.ordner_vorschlag(
                meta, text, zuordnungen, self.folder_manager.target_folders,
                vorschlag_jahr(text, detected_date, steuerjahr),
            )
            return merge_folder_suggestion(suggestions, vorschlag, bestaetigung=tr("Einheit passt"))
        except Exception as e:  # noqa: BLE001 - Vorschlag ist optional
            logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Vorschlag aus der Einheit nicht verfuegbar: {e}")
            return list(suggestions)

    @staticmethod
    def _ordnen(pdf_path: Path, suggestions: list) -> list:
        """Endgueltige Reihenfolge: Neuer Ordner (#116) vorne, dann absteigend nach Konfidenz.

        Stabil, damit bei Gleichstand die Begruendungsreihenfolge bleibt. Der Ordner,
        in dem die PDF schon liegt, wird nie vorgeschlagen (Verschieben waere wirkungslos).
        """
        from src.core import neuer_ordner
        from src.core.systemordner import liegt_in_systemordner
        from src.rag.bezug import selber_ordner
        eigener = Path(pdf_path).parent if pdf_path else None
        # selber_ordner: auch ueber eine Junction (Documents -> OneDrive) derselbe Ordner
        rest = [s for s in suggestions
                if not (eigener and not neuer_ordner.ist_neu(s) and selber_ordner(s.folder_path, eigener))
                # Letzter Filter: nie in Papierkorb oder Systemordner (Issue #633)
                and not liegt_in_systemordner(s.folder_path)]
        rest.sort(key=lambda s: (not neuer_ordner.ist_neu(s), -float(s.confidence)))
        return rest

    def _with_new_folder(self, pdf_path: Path, suggestions: list, detected_date: str = None) -> list:
        """Hoechstens ein Neuer-Ordner-Vorschlag, vorne (Issue #116).

        Jahresregel (A) vor KI (B); ist der Schalter aus, bleibt alles wie bisher.
        """
        from src.core import neuer_ordner
        if not neuer_ordner.aktiv(self.config):
            return list(suggestions)
        try:
            roots = self.folder_manager.target_folders
            metas = [m for s in (self.pdf_cache.get_llm_suggestions(pdf_path) or [])
                     if isinstance(m := getattr(s, "metadata", None), dict)]
            year = neuer_ordner.dokument_jahr(
                detected_date, metas[0] if metas else None, self._vorschlag_text(pdf_path))
            neu = neuer_ordner.jahres_neuer_ordner(suggestions, year, roots)
            # Ein sicherer bestehender Unterordner hat Vorrang vor einem
            # neuen KI-Pfad. Die Jahresregel bleibt davon unberührt.
            if neu is None and any(s.folder_path not in roots and s.confidence >= 0.85
                                   for s in suggestions):
                return list(suggestions)
            for meta in metas:
                if neu is not None:
                    break
                neu = neuer_ordner.ki_neuer_ordner(meta, roots)
            if neu is None and metas:
                neu = neuer_ordner.themenordner(metas[0], roots)
                if neu and not neuer_ordner.ist_neu(neu):
                    if any(s.folder_path == neu.folder_path for s in suggestions):
                        return list(suggestions)
                    return [neu, *(s for s in suggestions if s.folder_path not in roots)]
            if neu is None:
                return list(suggestions)
            return neuer_ordner.hoechstens_einer_vorne([neu, *suggestions])
        except Exception as e:  # noqa: BLE001 - Vorschlag ist optional
            logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Neuer-Ordner-Vorschlag nicht verfuegbar: {e}")
            return list(suggestions)

    def _vorschlag_text(self, pdf_path: Path) -> str:
        """Text der PDF fuer die Ordnervorschlaege (Cache, sonst die angezeigte PDF)."""
        try:
            result = self.pdf_cache.get(pdf_path)
        except Exception:  # noqa: BLE001 - Text ist optional
            result = None
        text = (getattr(result, "extracted_text", "") or "") if result is not None else ""
        if not text and self.selected_pdf == pdf_path:
            text = self.selected_pdf_text or ""
        return text

    def _aehnliche_ordner(self, pdf_path: Path, text: str, year) -> list:
        """Hoechstens zwei Ordner, in denen aehnliche Dokumente schon liegen (Issue #564).

        Aus Sortierhistorie und Suchindex, also auch ohne KI und ohne Lerndaten. Die
        Treffer werden je PDF gemerkt, weil die Liste nach der KI-Antwort neu entsteht.
        """
        from src.core.similar_documents import find_similar_documents, folder_suggestions_from_similar
        roots = self.folder_manager.target_folders
        if not roots or not text:
            return []
        schluessel = (Path(pdf_path), len(text))
        gemerkt = getattr(self, "_aehnliche_gemerkt", None)
        if gemerkt and gemerkt[0] == schluessel:
            aehnliche = gemerkt[1]
        else:
            try:
                result = self.pdf_cache.get(pdf_path)
            except Exception:  # noqa: BLE001 - Stichwoerter sind optional
                result = None
            keywords = getattr(result, "keywords", None) if result is not None else None
            aehnliche = find_similar_documents(text, keywords, roots, db=self.db, limit=10)
            self._aehnliche_gemerkt = (schluessel, aehnliche)
        return folder_suggestions_from_similar(aehnliche, roots, year, ausser=Path(pdf_path).parent)

    def _with_existing_ki_folder(self, pdf_path: Path, suggestions: list, detected_date: str = None) -> list:
        """KI-Ordner und verknuepfte Dokumente (nur bestehende Ordner)."""
        # Issue #254: Bezugsjahr im Text ("Bescheid fuer 2020"), sonst Steuerjahr der KI,
        # erst danach das Briefdatum
        text = self._vorschlag_text(pdf_path)
        year = None
        try:
            from src.core.similar_documents import (
                folder_suggestion_from_metadata, merge_folder_suggestion, vorschlag_jahr,
            )
            roots = self.folder_manager.target_folders
            metas = [getattr(s, "metadata", None) for s in self.pdf_cache.get_llm_suggestions(pdf_path) or []]
            steuerjahr = next((m["steuerjahr"] for m in metas if isinstance(m, dict) and m.get("steuerjahr")), None)
            year = vorschlag_jahr(text, detected_date, steuerjahr)
            if not suggestions:
                # Issue #564: ohne Lerndaten die Ablageorte aehnlicher, schon abgelegter Dokumente
                suggestions = self._aehnliche_ordner(pdf_path, text, year)
            ki = None
            for meta in metas:
                ki = folder_suggestion_from_metadata(meta, roots, year)
                if ki:
                    break
            merged = merge_folder_suggestion(suggestions, ki)
        except Exception as e:  # noqa: BLE001 - KI-Ordner ist optional
            logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"KI-Ordnervorschlag nicht verfuegbar: {e}")
            return list(suggestions)
        # Phase 3 (Issue #166/#167): Dokumente mit derselben Vertrags-, Zaehler-
        # oder Kundennummer liegen schon in einem Zielordner -> staerkster Beleg,
        # darum ganz oben
        try:
            from src.rag.verknuepfung import ordner_vorschlag_aus_kennungen
            verknuepft = ordner_vorschlag_aus_kennungen(
                text, self.db, self.folder_manager.target_folders, ausser=pdf_path, year=year,
            )
            return merge_folder_suggestion(merged, verknuepft, bestaetigung=tr("verknüpfte Dokumente"))
        except Exception as e:  # noqa: BLE001 - Vorschlag ist optional
            logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Vorschlag aus verknuepften Dokumenten nicht verfuegbar: {e}")
            return merged

    @staticmethod
    def _detected_date_from(dates) -> Optional[str]:
        """Erstes erkanntes Datum als YYYY-MM-DD (oder None)."""
        if not dates:
            return None
        first_date = dates[0]
        if hasattr(first_date, "strftime"):
            return first_date.strftime("%Y-%m-%d")
        return str(first_date)

    def _on_llm_suggestions_failed(self, pdf_path: Path, error: str):
        """KI-Abruf für eine PDF ist fehlgeschlagen (Cache-Signal)."""
        self._last_llm_error = (pdf_path.name, error)
        self._llm_success_since_error = False
        from src.ml.llm_hinweis import betrifft_nur_dokument
        if not betrifft_nur_dokument(error):
            # Anbieter-Problem: Anzeige bleibt rot, bis wieder eine Anfrage
            # gelingt - die Minutenpruefung allein macht sie nicht gruen.
            self._llm_request_error = error
            self._set_llm_reachable(False)
        self._update_cache_status()

    def _show_precache_details(self):
        """Zeigt Details zur Hintergrund-Analyse (Doppelklick auf Statuslabel)."""
        from src.utils.logging_config import get_log_directory
        analyzed, llm_done, total = self._precache_progress()
        health, hinweis = self._llm_health()
        provider = self.hybrid_classifier.get_llm_provider_name()
        ollama = self._ollama_lage_fuer_dialog(health, hinweis)
        if (ollama is not None and ollama["laeuft"] and ollama["hinweis"].art == "laeuft_nicht"
                and self._veralteten_verbindungsfehler_vergessen()):
            # Issue #431: Ollama antwortet inzwischen - der gemerkte Fehler
            # „läuft nicht“ gilt nicht mehr
            health, hinweis = self._llm_health()
            ollama = self._ollama_lage_fuer_dialog(health, hinweis)
        if ollama is not None:
            hinweis = ollama["hinweis"]
        if health == "fehler":
            llm_state = (tr(
                "{provider} funktioniert gerade nicht.\n  Problem: {problem}\n"
                "  Abhilfe: {abhilfe}"
            ).format(provider=provider, problem=hinweis.problem, abhilfe=hinweis.abhilfe))
        elif health == "pruefen":
            llm_state = tr("{provider} (Verbindung wird geprüft …)").format(provider=provider)
        elif health == "bereit":
            llm_state = tr("bereit ({provider})").format(provider=provider)
        else:
            llm_state = tr("aus")
        precache = tr("an") if self.config.get("llm_precache_enabled", True) else tr("aus")
        lines = [
            tr("PDFs im Ordner: {total}").format(total=total),
            tr("Analysiert (Text/Datum): {analyzed}/{total}").format(analyzed=analyzed, total=total),
            tr("KI-Vorschläge vorhanden: {llm_done}/{total}").format(llm_done=llm_done, total=total),
            tr("KI-Assistent: {llm_state}").format(llm_state=llm_state),
            tr("KI-Vorabfrage im Hintergrund: {precache}").format(precache=precache),
        ]
        if ollama is not None:
            lines[4:4] = [f"  {zeile}" for zeile in ollama["zeilen"]]
        if self._last_llm_error:
            name, error = self._last_llm_error
            lines.append(tr("\nLetzter KI-Fehler ({name}):\n{error}").format(name=name, error=error))
        log_file = get_log_directory() / "pdf_sortier_meister.log"
        lines.append(tr("\nLog-Datei: {log_file}").format(log_file=log_file))

        box = QMessageBox(self)
        box.setWindowTitle(tr("Hintergrund-Analyse"))
        warn = bool(self._last_llm_error) or health == "fehler"
        box.setIcon(QMessageBox.Icon.Warning if warn else QMessageBox.Icon.Information)
        box.setText("\n".join(lines))
        # Issue #390: fehlt das Modell, eines der installierten anbieten (wirkt erst
        # nach dem Klick); laeuft Ollama nicht, es von hier aus starten
        modell_btn = start_btn = None
        if ollama is not None and ollama["modelle"] and hinweis.art == "modell_fehlt":
            modelle = ollama["modelle"]
            modell_btn = box.addButton(
                tr("„{modell}“ übernehmen").format(modell=modelle[0]) if len(modelle) == 1
                else tr("Installiertes Modell übernehmen …"),
                QMessageBox.ButtonRole.ActionRole)
        if ollama is not None and ollama["starten"]:
            start_btn = box.addButton(tr("Ollama starten"), QMessageBox.ButtonRole.ActionRole)
        settings_btn = box.addButton(tr("Einstellungen öffnen"), QMessageBox.ButtonRole.ActionRole)
        open_log_btn = box.addButton(tr("Log-Datei öffnen"), QMessageBox.ButtonRole.ActionRole)
        ok_btn = box.addButton(QMessageBox.StandardButton.Ok)
        # Issue #430: ohne Escape-Knopf graut Qt das X aus; X und Esc wirken wie „OK“
        box.setEscapeButton(ok_btn)
        box.exec()
        if modell_btn is not None and box.clickedButton() is modell_btn:
            self._ollama_modell_uebernehmen(ollama["modelle"])
        elif start_btn is not None and box.clickedButton() is start_btn:
            self._ollama_starten(ollama["base_url"])
        elif box.clickedButton() is settings_btn:
            self.open_settings()
        elif box.clickedButton() is open_log_btn:
            from src.utils.platform_paths import open_with_default_app
            try:
                open_with_default_app(log_file)
            except Exception as e:
                QMessageBox.warning(self, tr("Log-Datei"), tr("Konnte die Log-Datei nicht öffnen:\n{e}").format(e=e))

    def _ollama_lage_fuer_dialog(self, health, hinweis):
        """Lage von Ollama fuer das Fenster „Hintergrund-Analyse“ (Issue #390).

        Nur bei einem Fehler mit dem lokalen Ollama: fragt kurz nach, ob Ollama
        laeuft und welche Modelle installiert sind. Liefert None oder ein Dict mit
        ``hinweis`` (Problem/Abhilfe nach dem aktuellen Stand), ``zeilen`` (fuer den
        Text), ``modelle`` (installiert), ``starten`` (Knopf „Ollama starten“
        sinnvoll), ``base_url`` und ``laeuft`` (Ollama antwortet).
        """
        if health != "fehler" or hinweis is None:
            return None
        if self.hybrid_classifier.get_llm_provider_name() != "Ollama":
            return None
        from src.ml import ollama_launcher
        from src.ml.hybrid_classifier import _ollama_model_installed
        from src.ml.llm_hinweis import KIHinweis
        provider = self.hybrid_classifier.llm_provider
        base_url = ""
        getter = getattr(provider, "_get_base_url", None)
        if callable(getter):
            try:
                base_url = getter()
            except Exception:  # noqa: BLE001 - dann Standard
                base_url = ""
        base_url = base_url or "http://localhost:11434"
        model = self.hybrid_classifier.get_llm_model_name()
        laeuft, modelle = ollama_launcher.ollama_lage(base_url)
        lage = {"hinweis": hinweis, "zeilen": [], "modelle": [], "starten": False, "base_url": base_url,
                "laeuft": laeuft}
        if not laeuft:
            gefunden = bool(ollama_launcher.find_ollama_app() or ollama_launcher.find_ollama_executable())
            lage["starten"] = gefunden
            lage["zeilen"].append(tr("Ollama läuft nicht (keine Antwort unter {url}).").format(url=base_url))
            lage["hinweis"] = KIHinweis(
                tr("Ollama läuft nicht."),
                tr("Mit „Ollama starten“ starten.") if gefunden else
                tr("Ollama wurde auf diesem Rechner nicht gefunden. Ollama von ollama.com "
                   "installieren und starten (Windows: Startmenü → Ollama; macOS: Programme → "
                   "Ollama)."),
                "laeuft_nicht",
            )
            return lage
        lage["zeilen"].append(tr("Ollama läuft (erreichbar unter {url}).").format(url=base_url))
        lage["modelle"] = list(modelle)
        if modelle:
            lage["zeilen"].append(tr("Installierte Modelle: {modelle}").format(modelle=", ".join(modelle)))
        else:
            lage["zeilen"].append(tr("In Ollama ist noch kein Modell installiert."))
        if not _ollama_model_installed(model, modelle):
            lage["hinweis"] = KIHinweis(
                tr("Ollama läuft, aber das Modell „{model}“ ist dort nicht installiert.").format(model=model),
                tr("Eines der installierten Modelle übernehmen.") if modelle else
                tr("In den Einstellungen ein Modell auswählen und herunterladen "
                   "(oder in der Eingabeaufforderung „ollama pull“ mit dem Modellnamen)."),
                "modell_fehlt",
            )
        return lage

    def _ollama_modell_uebernehmen(self, modelle: list[str]) -> bool:
        """Stellt eines der installierten Ollama-Modelle ein (Issue #390, erst nach Klick)."""
        if not modelle:
            return False
        if len(modelle) == 1:
            modell = modelle[0]
        else:
            modell, ok = QInputDialog.getItem(
                self, tr("Modell übernehmen"),
                tr("Welches installierte Ollama-Modell soll die KI benutzen?"),
                modelle, 0, False)
            if not ok or not modell:
                return False
        self.config.set_llm_model(modell)
        self._on_settings_changed()
        self.statusbar.showMessage(tr("KI-Modell „{modell}“ eingestellt.").format(modell=modell), 6000)
        return True

    # Issue #432: so lange fragt das Programm nach einem gescheiterten Start
    # noch nach, ob Ollama doch antwortet (und in diesem Takt)
    OLLAMA_NACHPRUEFEN_S = 90.0
    OLLAMA_NACHPRUEF_TAKT_S = 2.0

    def _ollama_starten(self, base_url: str) -> bool:
        """Startet Ollama im Hintergrund (Issues #390, #432).

        Die Oberflaeche bleibt bedienbar; die Statusleiste zeigt „Ollama wird
        gestartet …“. Das Ergebnis kommt ueber ``_ollama_start_ergebnis``.
        Antwortet Ollama nach Ablauf der Wartezeit doch noch, nimmt
        ``_on_ollama_start_ergebnis`` die Fehlermeldung von selbst zurueck.

        Returns:
            True, wenn ein Start angestossen wurde (nicht schon einer laeuft).
        """
        if getattr(self, "_ollama_start_laeuft", False):
            return False
        import threading
        from src.ml import ollama_launcher

        self._ollama_start_laeuft = True
        self.statusbar.showMessage(tr("Ollama wird gestartet …"))
        signal = self._ollama_start_ergebnis
        nachpruefen, takt = self.OLLAMA_NACHPRUEFEN_S, self.OLLAMA_NACHPRUEF_TAKT_S

        def _run():
            try:
                ok, meldung = ollama_launcher.ensure_running(base_url)
            except Exception as e:  # noqa: BLE001 - Meldung an die Oberflaeche
                ok, meldung = False, str(e)
            try:
                signal.emit(ok, meldung)
            except RuntimeError:
                return  # Fenster bereits geschlossen
            if ok:
                return
            ende = time.monotonic() + nachpruefen
            while time.monotonic() < ende:
                time.sleep(takt)
                if ollama_launcher.quick_ping(base_url, timeout=1.0):
                    try:
                        signal.emit(True, "")
                    except RuntimeError:
                        pass
                    return

        threading.Thread(target=_run, name="ollama-start", daemon=True).start()
        return True

    def _on_ollama_start_ergebnis(self, ok: bool, meldung: str) -> None:
        """Ergebnis von ``_ollama_starten`` (GUI-Thread, Issue #432)."""
        self._ollama_start_laeuft = False
        box = getattr(self, "_ollama_start_fehlerbox", None)
        if not ok:
            self.statusbar.clearMessage()
            if box is not None:
                try:
                    box.close()
                except RuntimeError:
                    pass  # schon geschlossen
            box = QMessageBox(
                QMessageBox.Icon.Warning, tr("Ollama starten"),
                meldung + "\n\n" + tr("Antwortet Ollama doch noch, verschwindet diese Meldung von selbst."),
                QMessageBox.StandardButton.Ok, self)
            box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            box.open()  # nicht modal blockierend: die Nachpruefung laeuft weiter
            self._ollama_start_fehlerbox = box
            return
        if box is not None:
            self._ollama_start_fehlerbox = None
            try:
                box.close()
            except RuntimeError:
                pass  # vom Nutzer schon geschlossen
        # Wie nach den Einstellungen: Verbindung neu pruefen, Vorabfrage neu anstossen
        self._on_settings_changed()
        self.statusbar.showMessage(tr("Ollama läuft."), 6000)

    def _on_thumbnail_loaded(self):
        """Wird aufgerufen wenn ein Thumbnail fertig geladen ist."""
        self._pending_thumbnails -= 1
        if self._pending_thumbnails <= 0 and not self._thumbnails_signal_emitted:
            self._thumbnails_signal_emitted = True
            self.thumbnails_loaded.emit()

    def remove_pdf_widget(self, pdf_path: Path) -> Optional[int]:
        """Entfernt ein einzelnes PDF-Widget aus der Ansicht (ohne vollständigen Refresh).

        Gibt die Rasterposition zurück, an der das Widget stand (Issue #75:
        automatische Auswahl der nächsten PDF), oder None falls nicht gefunden.
        """
        index = None
        for i, widget in enumerate(self.pdf_widgets):
            if widget.pdf_path == pdf_path:
                index = i
                # Widget aus Layout entfernen
                self.pdf_layout.removeWidget(widget)
                widget.cleanup() if hasattr(widget, 'cleanup') else None
                widget.deleteLater()
                self.pdf_widgets.remove(widget)
                if pdf_path in self._aufbau_pdfs:
                    self._aufbau_pdfs.remove(pdf_path)
                break

        # Luecke im Raster schliessen: nachfolgende Kacheln ruecken auf
        if index is not None:
            self._relayout_pdf_grid(force=True)
            self._doppelte_im_ordner.datei_betroffen(pdf_path)  # Issue #245: Hinweis der Zwillingsdatei

        # PDF-Zähler aktualisieren
        self._dateizahlen_anzeigen()
        self._sicher_zaehlen_spaeter()  # Issue #591

        # Falls es die ausgewählte PDF war, Auswahl zurücksetzen
        if self.selected_pdf == pdf_path:
            self.selected_pdf = None
            self.selected_pdf_text = None
            self.selected_pdf_keywords = None

        # Aus Mehrfachauswahl entfernen
        if pdf_path in self.selected_pdfs:
            self.selected_pdfs.remove(pdf_path)
        self.datei_werkzeuge.aktualisieren()

        # War die PDF der Bezug des Chats (Phase 3, Issue #166): Bezug loeschen -
        # gleich, ob aus dem Chat, per Klick auf Zielordner oder Vorschlag verschoben wurde
        chat_view = getattr(self, "chat_view", None)
        if chat_view is not None and chat_view.bezug and Path(chat_view.bezug) == Path(pdf_path):
            chat_view.set_bezug(None)

        return index

    def _remove_pdf_widget_and_select_next(self, pdf_path: Path) -> bool:
        """Entfernt ein PDF-Widget und wählt danach automatisch die nächste PDF
        an derselben Rasterposition aus, falls die entfernte PDF die aktuell
        ausgewählte war (Issue #75: nach dem Wegsortieren automatisch weiter).

        Läuft über den normalen Klick-Pfad (on_pdf_clicked), damit Detail-Panel,
        Vorschläge und Ordner-Highlights wie bei einem echten Klick aktualisiert
        werden. Gibt True zurück, wenn eine Folge-PDF automatisch ausgewählt wurde.
        """
        # Im Reiter "Korrespondenten" gibt es keine "naechste PDF" der Liste (#160)
        was_selected = self.selected_pdf == pdf_path and not self._korr_aktiv
        index = self.remove_pdf_widget(pdf_path)
        if was_selected and index is not None and self.pdf_widgets:
            next_index = min(index, len(self.pdf_widgets) - 1)
            next_path = self.pdf_widgets[next_index].pdf_path
            self.on_pdf_clicked(next_path)
            return True
        return False

    def _update_pdf_widget_path(self, old_path: Path, new_path: Path):
        """Aktualisiert den Pfad eines PDF-Widgets nach Umbenennung."""
        for widget in self.pdf_widgets:
            if widget.pdf_path == old_path:
                # Pfad aktualisieren
                widget.pdf_path = new_path

                # Namen-Label aktualisieren
                name = new_path.name
                if len(name) > 25:
                    name = name[:22] + "..."
                widget.name_label.setText(name)
                widget.name_label.setToolTip(new_path.name)

                # Falls ausgewählt, auch selected_pdf aktualisieren
                if self.selected_pdf == old_path:
                    self.selected_pdf = new_path

                # In Mehrfachauswahl aktualisieren
                if old_path in self.selected_pdfs:
                    self.selected_pdfs.remove(old_path)
                    self.selected_pdfs.append(new_path)

                break
        self._doppelte_im_ordner.datei_betroffen(old_path)  # Issue #245: der Hinweis nennt den Namen

    def _listen_vorladen(self):
        """Holt die Aufklapplisten des Detail-Panels (Schlagwoerter, haeufigste Kategorien)
        im Hintergrund. Bis sie da sind, zeigt das Panel sie leer statt zu warten."""
        import threading

        self.detail_panel.vorab_laden_ausstehend()

        def _run():
            from src.utils.timing import StepTimer

            timer = StepTimer("Listen vorladen")
            listen = {}
            try:
                listen["schlagwoerter"] = schlagwort_regeln.benutzte()
            except Exception as e:  # noqa: BLE001 - dann fragt das Panel selbst
                logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Schlagwoerter nicht vorgeladen: {e}")
            timer.step("schlagwoerter")
            try:
                listen["kategorien"] = self.db.get_top_kategorien(10)
            except Exception as e:  # noqa: BLE001
                logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Kategorien nicht vorgeladen: {e}")
            timer.step("kategorien")
            try:
                listen["korrespondenten"] = [k["name"] for k in self.db.list_korrespondenten()]
            except Exception as e:
                logging.getLogger(f"pdf_sortier_meister.{__name__}").debug(f"Korrespondenten nicht vorgeladen: {e}")
            timer.done()
            try:
                self._vorab_listen_geladen.emit(listen)
            except RuntimeError:
                pass  # Fenster bereits geschlossen

        threading.Thread(target=_run, name="listen-vorladen", daemon=True).start()

    def _start_warmup(self):
        """Laedt teure Module im Hintergrund vor, damit der erste Klick nicht wartet."""
        import threading

        # Beim ersten Start wartete das Modell bis hierher (Issue #628); sonst laeuft es schon
        self.classifier.laden_starten()

        def _run():
            try:
                import pikepdf  # noqa: F401  (Detail-Panel liest Metadaten aus der PDF)
                import sklearn.metrics.pairwise  # noqa: F401  (erste Aehnlichkeitssuche)
                # Ordner-Cache des Klassifikators (rglob ueber alle Zielordner) vorab
                self.classifier.warm_folder_cache()
            except Exception:
                pass

        threading.Thread(target=_run, name="warmup", daemon=True).start()

    def _wait_for_model_then_apply(self, pdf_path: Path, result: PDFAnalysisResult):
        """
        Der Klassifikator laedt nach dem Start noch im Hintergrund. Statt den
        UI-Thread zu blockieren: Wartecursor + Statusmeldung, und sobald das
        Modell da ist, werden die Vorschlaege nachgezogen.
        """
        if self.selected_pdf != pdf_path:
            self._end_model_wait()
            return
        if self.classifier.is_model_ready():
            self._end_model_wait()
            self._apply_analysis_result(pdf_path, result)
            return
        if not getattr(self, "_model_wait_active", False):
            self._model_wait_active = True
            QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
            self.statusbar.showMessage(tr("KI-Modell wird geladen, Vorschläge folgen gleich…"))
        if not hasattr(self, "_model_wait_timer"):
            self._model_wait_timer = QTimer(self)
            self._model_wait_timer.setSingleShot(True)
            self._model_wait_timer.timeout.connect(
                lambda: self._wait_for_model_then_apply(*self._model_wait_args)
            )
        self._model_wait_args = (pdf_path, result)
        self._model_wait_timer.start(100)

    def _end_model_wait(self):
        if getattr(self, "_model_wait_active", False):
            self._model_wait_active = False
            QApplication.restoreOverrideCursor()

    def _refresh_after_move(self, target_folder: Path, *source_folders: Path):
        """Aktualisiert nach einem Verschieben nur die betroffenen Zaehler (Issue #28).

        Der Scan-Ordner (Quelle) ist meist kein Zielordner und daher nicht im
        Baum - das ist kein Grund fuer einen Voll-Neuaufbau. Nur wenn der
        Zielordner selbst fehlt (z.B. gerade neu angelegt), wird neu geladen.
        """
        target_folder = Path(target_folder)
        if not self.folder_tree.has_folder(target_folder):
            # Neuer Ordner: unter dem Elternteil einhaengen; nur wenn auch der
            # fehlt, den Baum neu scannen (laeuft im Hintergrund, blockiert nicht)
            if not self.folder_tree.add_folder_incremental(target_folder):
                self.folder_tree.refresh_tree()
                return
        self.folder_tree.refresh_counts({target_folder, *(Path(f) for f in source_folders if f)})

    def _write_pdf_metadata_async(self, pdf_path: Path, new_name: str,
                                  keywords: list[str] = None, dialog_metadata: dict = None):
        """Schreibt XMP-Metadaten im Hintergrund; Undo wartet ggf. darauf."""
        import threading

        def _run():
            try:
                self._write_pdf_metadata(pdf_path, new_name, keywords, dialog_metadata)
            finally:
                self._pending_metadata_writes.pop(pdf_path, None)

        t = threading.Thread(target=_run, name="pdf-metadata-write", daemon=True)
        self._pending_metadata_writes[pdf_path] = t
        t.start()

    def _wait_for_metadata_writes(self, paths, timeout: float = 15.0):
        """Wartet, bis Hintergrund-Schreibvorgaenge fuer diese Pfade fertig sind."""
        for p in paths:
            t = self._pending_metadata_writes.get(Path(p))
            if t is not None:
                t.join(timeout)

    def load_folders(self):
        """Lädt die Zielordner in die Baumansicht."""
        # Ordner laden
        folders = self.folder_manager.target_folders

        # Baumansicht aktualisieren (Issue #488: Zielordner auf einem Netzlaufwerk,
        # das nicht antwortet, stehen grau darunter)
        self.folder_tree.set_nicht_erreichbar(self.folder_manager.nicht_erreichbar)
        self.folder_tree.set_root_folders(folders)

        # Alte Grid-Ansicht auch aktualisieren (für Kompatibilität)
        while self.folder_layout.count():
            item = self.folder_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.folder_widgets.clear()

        if not folders:
            return

        # Widgets für Grid erstellen (optional, versteckt)
        for i, folder_path in enumerate(folders):
            try:
                folder_info = self.folder_manager.get_folder_info(folder_path)
                pdf_count = folder_info.get("pdf_count", 0)
            except ValueError:
                pdf_count = 0

            widget = FolderWidget(folder_path, pdf_count)
            widget.clicked.connect(self.on_folder_clicked)
            widget.double_clicked.connect(self.on_folder_double_clicked)
            widget.pdf_dropped.connect(self.on_pdf_dropped_on_folder)
            self.verbinde_hierhin_kopieren(widget)  # Issue #179
            widget.remove_requested.connect(self.on_folder_remove)

            row = i // 4
            col = i % 4
            self.folder_layout.addWidget(widget, row, col)
            self.folder_widgets.append(widget)

    def rebuild_folder_view(self):
        """
        Baut die Zielordner-Ansicht komplett neu auf.

        Die Lerninhalte (Datenbank) bleiben erhalten, nur die Ansicht wird
        neu eingelesen. Nützlich wenn:
        - Der Zielordner gewechselt wurde
        - Die Ordnerstruktur sich geändert hat
        - Neue Ordner angelegt wurden
        """
        # Bestätigungsdialog
        reply = QMessageBox.question(
            self,
            tr("Zielordner neu laden"),
            tr("Möchten Sie die Zielordner-Ansicht neu aufbauen?\n\n"
            "• Die Ordnerstruktur wird neu eingelesen\n"
            "• Gelernte Zuordnungen bleiben erhalten\n"
            "• Nicht mehr existierende Ordner werden entfernt"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Aktuelle Zielordner aus Config holen
        target_folders = self.config.get_target_folders()

        # Prüfen welche noch existieren
        # Issue #488: Ein Zielordner auf einem Netzlaufwerk, das gerade nicht antwortet,
        # ist nicht geloescht - er bleibt eingetragen
        existing_folders = [f for f in target_folders if existiert(f) or not erreichbar(f)]
        removed_count = len(target_folders) - len(existing_folders)

        # Ordner neu laden
        self.folder_manager.load_folders(existing_folders)

        # Config aktualisieren (nur existierende Ordner behalten)
        if removed_count > 0:
            # Nicht mehr existierende Ordner aus Config entfernen
            for folder in target_folders:
                if folder not in existing_folders:
                    self.config.remove_target_folder(folder)

        # Ansicht neu aufbauen
        self.load_folders()

        # Classifier-Cache invalidieren (damit neue Ordnerstruktur erkannt wird)
        if hasattr(self, 'classifier'):
            self.classifier._folder_cache = {}
            self.classifier._folder_cache_roots = []

        # Statusmeldung
        if removed_count > 0:
            self.statusbar.showMessage(
                tr(
                    "Zielordner neu geladen. {removed_count} nicht mehr existierende Ordner "
                    "entfernt."
                ).format(removed_count=removed_count),
                5000
            )
        else:
            self.statusbar.showMessage(tr("Zielordner-Ansicht neu aufgebaut."), 3000)

    def clear_folder_view(self):
        """
        Leert die Zielordner-Ansicht komplett.

        Die Lerninhalte (Datenbank) bleiben erhalten, nur die Ansicht wird
        geleert. Danach können Zielordner manuell neu hinzugefügt werden.
        """
        # Bestätigungsdialog
        reply = QMessageBox.question(
            self,
            tr("Zielordner-Ansicht leeren"),
            tr("Möchten Sie alle Zielordner aus der Ansicht entfernen?\n\n"
            "• Die Ansicht wird geleert\n"
            "• Gelernte Zuordnungen bleiben erhalten\n"
            "• Sie können danach neue Zielordner hinzufügen"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            # Ordner aus Config entfernen (einzeln, da set_target_folders nicht existiert)
            current_folders = self.config.get_target_folders()
            for folder in current_folders:
                self.config.remove_target_folder(folder)

            # FolderManager leeren
            self.folder_manager.load_folders([])

            # Ansicht leeren
            self.folder_tree.set_root_folders([])

            # Grid-Ansicht auch leeren
            while self.folder_layout.count():
                item = self.folder_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            self.folder_widgets.clear()

            # Classifier-Cache invalidieren
            if hasattr(self, 'classifier'):
                self.classifier._folder_cache = {}
                self.classifier._folder_cache_roots = []

            self.statusbar.showMessage(tr("Zielordner-Ansicht geleert. Fügen Sie neue Zielordner hinzu."), 5000)

        except Exception as e:
            QMessageBox.critical(self, tr("Fehler"), tr("Fehler beim Leeren der Ansicht:\n{e}").format(e=e))

    def setup_menu(self):
        """Erstellt die Menüleiste."""
        menubar = self.menuBar()

        # Datei-Menü
        file_menu = menubar.addMenu(tr("Datei"))

        open_folder_action = QAction(tr("Scan-Ordner öffnen..."), self)
        open_folder_action.setShortcut("Ctrl+O")
        open_folder_action.triggered.connect(self.open_scan_folder)
        file_menu.addAction(open_folder_action)

        add_target_action = QAction(tr("Zielordner hinzufügen..."), self)
        add_target_action.triggered.connect(self.add_target_folder)
        file_menu.addAction(add_target_action)

        file_menu.addSeparator()

        exit_action = QAction(tr("Beenden"), self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # Bearbeiten-Menü
        edit_menu = menubar.addMenu(tr("Bearbeiten"))

        self.undo_action = QAction(tr("Rückgängig"), self)
        self.undo_action.setShortcut("Ctrl+Z")
        self.undo_action.setToolTip(tr("Letzte Aktion rückgängig machen (Verschieben/Umbenennen)"))
        self.undo_action.triggered.connect(self.undo_last_action)
        self.undo_action.setEnabled(False)
        edit_menu.addAction(self.undo_action)

        rename_action = QAction(tr("Umbenennen..."), self)
        rename_action.setShortcut("F2")
        rename_action.setToolTip(tr("Ausgewählte PDF umbenennen (F2)"))
        rename_action.triggered.connect(self._rename_selected_pdf)
        edit_menu.addAction(rename_action)

        from src.gui.verzeichnis_umbenennen import verzeichnis_umbenennen
        edit_menu.addAction(tr("Verzeichnis umbenennen…")).triggered.connect(
            lambda: verzeichnis_umbenennen(self))

        # Entf legt die markierten Kacheln in den Papierkorb (Issue #272). Das Kuerzel gilt nur,
        # solange der Fokus in der Kachelansicht liegt; in Textfeldern loescht Entf weiter Zeichen
        self.papierkorb_action = QAction(tr("In den Papierkorb"), self)
        kuerzel = [QKeySequence(Qt.Key.Key_Delete)]
        if sys.platform == "darwin":
            kuerzel.insert(0, QKeySequence("Ctrl+Backspace"))  # Cmd+Rueckschritt wie im Finder
        self.papierkorb_action.setShortcuts(kuerzel)
        self.papierkorb_action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.papierkorb_action.setToolTip(tr("Markierte Dateien in den Papierkorb verschieben (Entf)"))
        self.papierkorb_action.triggered.connect(self.auswahl_loeschen)
        self.pdf_scroll_area.addAction(self.papierkorb_action)
        edit_menu.addAction(self.papierkorb_action)
        from src.gui.papierkorb_verlauf import PapierkorbVerlauf
        verlauf = edit_menu.addAction(tr("Papierkorb-Verlauf"))
        verlauf.triggered.connect(lambda: PapierkorbVerlauf(self).exec())

        edit_menu.addSeparator()

        deselect_action = QAction(tr("Auswahl aufheben"), self)
        deselect_action.setShortcut("Escape")
        deselect_action.setToolTip(tr("Alle Selektionen aufheben (Escape)"))
        deselect_action.triggered.connect(self._clear_selection)
        edit_menu.addAction(deselect_action)

        # Strg+A im ganzen Fenster: in Textfeldern und Listen markiert es dort alles,
        # sonst alle Kacheln im Reiter "PDFs" - egal, wo zuletzt geklickt wurde
        self.select_all_action = QAction(tr("Alle markieren"), self)
        self.select_all_action.setShortcut(QKeySequence.StandardKey.SelectAll)
        self.select_all_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.select_all_action.setToolTip(tr("Alle Kacheln im Bereich PDFs markieren (Strg+A)"))
        self.select_all_action.triggered.connect(self._strg_a)
        self.addAction(self.select_all_action)
        edit_menu.addAction(self.select_all_action)
        # Listen ohne Mehrfachauswahl (z. B. der Zielordner-Baum) schnappen sich Strg+A sonst selbst
        QApplication.instance().installEventFilter(self)

        # Ansicht-Menü
        view_menu = menubar.addMenu(tr("Ansicht"))

        refresh_action = QAction(tr("Aktualisieren"), self)
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self.refresh_view)
        view_menu.addAction(refresh_action)

        view_menu.addSeparator()

        back_action = QAction(tr("Zurück"), self)
        back_action.setShortcut("Alt+Left")
        back_action.setToolTip(tr("Zum vorherigen Scan-Ordner zurückkehren"))
        back_action.triggered.connect(self.on_navigate_back)
        view_menu.addAction(back_action)

        up_action = QAction(tr("Übergeordneter Ordner"), self)
        up_action.setShortcut("Alt+Up")
        up_action.setToolTip(tr("Ein Verzeichnis nach oben (wie im Dateimanager)"))
        up_action.triggered.connect(self.on_navigate_up)
        view_menu.addAction(up_action)

        # Issue #253: nach dem Verschieben in den Zielordner springen
        ziele_menu = view_menu.addMenu(tr("Zuletzt verschoben nach"))
        ziele_menu.aboutToShow.connect(lambda: self.zuletzt_verschoben_menue_fuellen(ziele_menu))

        view_menu.addSeparator()

        search_action = QAction(tr("Dokumentensuche..."), self)
        search_action.setShortcut("Ctrl+F")
        search_action.setToolTip(tr("Alle sortierten Dokumente durchsuchen"))
        search_action.triggered.connect(lambda: self.search_input.setFocus())
        view_menu.addAction(search_action)

        volltext_action = QAction(tr("Volltextsuche (Reiter „Suche“)"), self)
        volltext_action.setShortcut("Ctrl+Shift+F")
        volltext_action.setToolTip(tr("PDFs, Office-Dateien, Markdown und Mails im Suchindex durchsuchen"))
        volltext_action.triggered.connect(self.show_search_tab)
        view_menu.addAction(volltext_action)

        # Issue #548: Chat von jedem Reiter aus, mit der Auswahl bzw. dem markierten Treffer als Bezug
        chat_action = QAction(tr("Chat (Reiter „Chat“)"), self)
        chat_action.setShortcut("Ctrl+J")
        chat_action.setToolTip(tr("Öffnet den Chat; die ausgewählte PDF oder der markierte Treffer wird zum Bezug"))
        chat_action.triggered.connect(self.show_chat_tab)
        view_menu.addAction(chat_action)

        # Extras-Menü
        extras_menu = menubar.addMenu(tr("Extras"))

        steuer_action = QAction(tr("Steuerauswertung..."), self)
        steuer_action.setToolTip(tr("Jahressummen nach Kategorie anzeigen und als CSV exportieren"))
        steuer_action.triggered.connect(self._open_steuerauswertung)
        extras_menu.addAction(steuer_action)

        # Issue #299: gleiche Dateien im geoeffneten Ordner (mit Unterordnern) aufraeumen
        self.doppelte_action = QAction(tr("Doppelte Dateien suchen …"), self)
        self.doppelte_action.setToolTip(
            tr("Dateien mit gleichem Inhalt im geöffneten Ordner und seinen Unterordnern finden und aufräumen"))
        self.doppelte_action.triggered.connect(lambda: self.doppelte_aufraeumen())
        extras_menu.addAction(self.doppelte_action)

        # Issue #469: Doppelte in allen Ordnern des Suchindex (Liste aus seinen Pruefsummen)
        self.doppelte_ablage_action = QAction(tr("Doppelte in der ganzen Ablage suchen …"), self)
        self.doppelte_ablage_action.triggered.connect(lambda: self.doppelte_in_ablage())
        extras_menu.addAction(self.doppelte_ablage_action)
        extras_menu.setToolTipsVisible(True)  # der Hinweis, warum der Eintrag grau ist, muss zu sehen sein
        extras_menu.aboutToShow.connect(self._doppelte_ablage_action_nachfuehren)
        self._doppelte_ablage_action_nachfuehren()

        # Issue #313: gelernte Zuordnungen Einheit -> Ordner ansehen und loeschen
        self.einheiten_action = QAction(tr("Gelernte Einheiten..."), self)
        self.einheiten_action.setToolTip(
            tr("Gelernte Zuordnungen von Einheiten (Wohnung, Zähler, Vertragskonto) zu Ordnern ansehen und löschen"))
        self.einheiten_action.triggered.connect(self._open_einheiten)
        extras_menu.addAction(self.einheiten_action)

        extras_menu.addSeparator()

        index_folder_action = QAction(tr("Ordner zum Suchindex hinzufügen..."), self)
        index_folder_action.setToolTip(tr("Bestehende PDF-Sammlung scannen und in den Suchindex aufnehmen"))
        index_folder_action.triggered.connect(self._index_folder_dialog)
        extras_menu.addAction(index_folder_action)

        extras_menu.addSeparator()

        backup_action = QAction(tr("Backup-Status prüfen"), self)
        backup_action.triggered.connect(self.check_backup_status)
        extras_menu.addAction(backup_action)

        # Anwendungsdaten sichern/wiederherstellen (Issue #98)
        self.backup_data_action = QAction(tr("Daten sichern (ZIP)..."), self)
        self.backup_data_action.setToolTip(
            tr("Datenbank, Suchindex, KI-Cache, Modell und Einstellungen als ZIP sichern")
        )
        self.backup_data_action.triggered.connect(self.backup_app_data)
        extras_menu.addAction(self.backup_data_action)

        self.restore_data_action = QAction(tr("Daten aus Sicherung wiederherstellen..."), self)
        self.restore_data_action.setToolTip(
            tr("Eine mit „Daten sichern“ erstellte ZIP-Datei beim nächsten Start einspielen")
        )
        self.restore_data_action.triggered.connect(self.restore_app_data)
        extras_menu.addAction(self.restore_data_action)

        extras_menu.addSeparator()

        wizard_action = QAction(tr("Einrichtungs-Assistent..."), self)
        wizard_action.triggered.connect(self.open_setup_wizard)
        extras_menu.addAction(wizard_action)

        settings_action = QAction(tr("Einstellungen..."), self)
        settings_action.triggered.connect(self.open_settings)
        extras_menu.addAction(settings_action)

        # Hilfe-Menü
        help_menu = menubar.addMenu(tr("Hilfe"))

        # Handbuch im Programm (Issue #365): Markdown aus docs/handbuch, ohne KI und Internet
        handbuch_action = QAction(tr("Handbuch"), self)
        handbuch_action.setShortcut("F1")
        handbuch_action.setToolTip(tr("Zeigt das Handbuch in der Sprache der Oberfläche"))
        handbuch_action.triggered.connect(self.show_handbuch)
        help_menu.addAction(handbuch_action)

        # Frage zum Programm (Issue #365): der Chat antwortet aus dem Handbuch, ohne KI mit der Stelle
        frage_action = QAction(tr("Frage zum Programm…"), self)
        frage_action.setToolTip(
            tr("Öffnet den Chat; die Antwort stützt sich auf das Handbuch, nicht auf die eigenen Dokumente")
        )
        frage_action.triggered.connect(self.frage_zum_programm)
        help_menu.addAction(frage_action)

        first_steps_action = QAction(tr("Erste Schritte"), self)
        first_steps_action.setToolTip(tr("Zeigt die Kurzanleitung zum 3-Spalten-Workflow erneut an"))
        first_steps_action.triggered.connect(lambda: self.show_first_steps_hint(force=True))
        help_menu.addAction(first_steps_action)

        # Änderungen seit der zuvor benutzten Version (Issue #585)
        neu_action = QAction(tr("Was ist neu"), self)
        neu_action.triggered.connect(self.show_was_ist_neu)
        help_menu.addAction(neu_action)

        update_action = QAction(tr("Nach Updates suchen..."), self)
        update_action.setToolTip(tr("Prüft, ob auf GitHub eine neuere Version veröffentlicht wurde"))
        update_action.triggered.connect(lambda: self.check_for_updates(manual=True))
        help_menu.addAction(update_action)

        support_action = QAction(tr("Unterstützen ..."), self)
        support_action.setToolTip(tr("Freiwillige Unterstützung - keine Freischaltung von Funktionen"))
        support_action.triggered.connect(lambda: self.show_support_hint(force=True))
        help_menu.addAction(support_action)

        about_action = QAction(tr("Über PDF Sortier Meister"), self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def show_handbuch(self):
        """Öffnet das Handbuch (Issue #365) als eigenes Fenster, nicht modal."""
        from src.gui.handbuch import HandbuchDialog

        dialog = getattr(self, "_handbuch_dialog", None)
        if dialog is None:
            dialog = HandbuchDialog(self)
            self._handbuch_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        return dialog

    def show_handbuch_stelle(self, datei: str, abschnitt: str) -> None:
        """Handbuch an einer Stelle öffnen (Link in einer Antwort auf „Frage zum Programm“)."""
        dialog = self.show_handbuch()
        if datei:
            dialog.zeige_stelle(datei, abschnitt)

    def setup_toolbar(self):
        """Erstellt die Werkzeugleiste."""
        toolbar = QToolBar(tr("Hauptwerkzeugleiste"))
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        # Aktualisieren-Button
        refresh_action = QAction(tr("Aktualisieren"), self)
        refresh_action.setToolTip(tr("Scan-Ordner neu einlesen (F5)"))
        refresh_action.triggered.connect(self.refresh_view)
        toolbar.addAction(refresh_action)

        toolbar.addSeparator()

        # Scan-Ordner öffnen
        open_action = QAction(tr("Scan-Ordner"), self)
        open_action.setToolTip(tr("Scan-Ordner auswählen"))
        open_action.triggered.connect(self.open_scan_folder)
        toolbar.addAction(open_action)

        # Hinterlegtes Scanprogramm starten (Issue #270)
        self.scan_starten_action = QAction(tr("Jetzt scannen"), self)
        self.scan_starten_action.setToolTip(
            tr("Scanprogramm starten (hinterlegt unter Einstellungen › Allgemein › Scannen)")
        )
        self.scan_starten_action.triggered.connect(self.scan_starten)
        toolbar.addAction(self.scan_starten_action)

        # Zielordner hinzufügen
        add_folder_action = QAction(tr("+ Zielordner"), self)
        add_folder_action.setToolTip(tr("Neuen Zielordner hinzufügen"))
        add_folder_action.triggered.connect(self.add_target_folder)
        toolbar.addAction(add_folder_action)

        toolbar.addSeparator()

        from src.gui.datei_werkzeuge import DateiWerkzeuge
        self.datei_werkzeuge = DateiWerkzeuge(self, toolbar)
        toolbar.addSeparator()

        # Issue #591: alle sicheren Vorschlaege auf einmal ablegen (Zahl folgt nach der Analyse)
        self.sicher_action = QAction(tr("Sichere Vorschläge ablegen ({anzahl})").format(anzahl=0), self)
        self.sicher_action.setToolTip(tr(
            "Legt alle Dateien, deren bester Zielordner-Vorschlag eindeutig ist, auf einmal ab – "
            "vorher kommt eine Übersicht, in der sich jede Datei abwählen lässt. "
            "Ein Schritt „Rückgängig“ holt alle zurück."))
        self.sicher_action.triggered.connect(self.sichere_vorschlaege_ablegen)
        self.sicher_action.setEnabled(False)
        toolbar.addAction(self.sicher_action)

        # Rückgängig-Button
        self.undo_toolbar_action = QAction(tr("↩ Rückgängig"), self)
        self.undo_toolbar_action.setToolTip(tr("Letzte Aktion rückgängig machen (Ctrl+Z)"))
        self.undo_toolbar_action.triggered.connect(self.undo_last_action)
        self.undo_toolbar_action.setEnabled(False)
        toolbar.addAction(self.undo_toolbar_action)

        toolbar.addSeparator()

        # Suchleiste (Phase 17)
        search_label = QLabel(tr(" Suche: "))
        toolbar.addWidget(search_label)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(tr("Dokumente durchsuchen... (Ctrl+F)"))
        self.search_input.setFixedWidth(250)
        self.search_input.setStyleSheet("padding: 3px 6px;")
        self.search_input.returnPressed.connect(self._execute_search)
        self.search_input.textChanged.connect(self._on_search_text_changed)
        # Issue #349: Tippt man im Reiter „Suche“ weiter, zeigt das Feld oben denselben Text
        self.search_view.search_edit.textChanged.connect(self._suchtext_nach_oben)
        toolbar.addWidget(self.search_input)

        self.search_count_label = QLabel("")
        stil(self.search_count_label, "color: $grau_66; padding-left: 5px;")
        toolbar.addWidget(self.search_count_label)

        clear_search_action = QAction(tr("Suche leeren"), self)
        clear_search_action.setToolTip(tr("Suchfilter zurücksetzen"))
        clear_search_action.triggered.connect(self._clear_search)
        toolbar.addAction(clear_search_action)

        # Filter-Leiste Toggle (Phase 18)
        self.filter_toggle_btn = QToolButton()
        self.filter_toggle_btn.setText(tr("Filter ▼"))
        self.filter_toggle_btn.setToolTip(tr("Erweiterte Filter ein-/ausblenden"))
        self.filter_toggle_btn.setCheckable(True)
        self.filter_toggle_btn.setChecked(False)
        self.filter_toggle_btn.toggled.connect(self._toggle_filter_bar)
        toolbar.addWidget(self.filter_toggle_btn)

    def setup_statusbar(self):
        """Erstellt die Statusleiste."""
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)

        # Permanente Anzeigen
        self.pdf_count_label = QLabel(tr("PDFs: 0"))
        self.statusbar.addPermanentWidget(self.pdf_count_label)

        # Trainingsstand anzeigen
        training_count = self.classifier.get_training_count()
        self.training_label = QLabel(tr("Gelernt: {training_count}").format(training_count=training_count))
        self.training_label.setToolTip(tr("Anzahl gelernter Sortierentscheidungen"))
        self.statusbar.addPermanentWidget(self.training_label)

        # Cache-Status (Pre-Caching-Fortschritt)
        self.cache_status_label = _ClickableLabel("")
        stil(self.cache_status_label, "color: $grau_88; font-size: 11px;")
        self.cache_status_label.setToolTip(tr("Doppelklick zeigt Details zur Hintergrund-Analyse."))
        self.cache_status_label.doubleClicked.connect(self._show_precache_details)
        self.statusbar.addPermanentWidget(self.cache_status_label)

        # LLM-Status anzeigen
        self.llm_status_label = _ClickableLabel("")
        # Issue #430: dasselbe Fenster wie der Text daneben; die Einstellungen
        # erreicht man von dort ueber „Einstellungen öffnen“
        self.llm_status_label.doubleClicked.connect(self._show_precache_details)
        # Erreichbarkeit lokaler Server (Ollama, Strata): Ergebnis der letzten
        # Hintergrund-Pruefung, None = noch offen / nicht pruefbar
        self._llm_connection: Optional[tuple[bool, str]] = None
        # Letzter echter KI-Fehler (Anbieter-Problem), bis wieder eine Anfrage
        # gelingt oder die Einstellungen geaendert werden. None = kein Fehler.
        self._llm_request_error: Optional[str] = None
        self._llm_check_generation = 0
        self._llm_connection_checked.connect(self._on_llm_connection_checked)
        self._ollama_start_ergebnis.connect(self._on_ollama_start_ergebnis)
        self._llm_check_timer = QTimer(self)
        self._llm_check_timer.setInterval(self.LLM_CHECK_INTERVAL_MS)
        self._llm_check_timer.timeout.connect(self._on_llm_check_tick)
        self._llm_check_timer.start()
        self._update_llm_status()
        self._check_llm_connection()
        self.statusbar.addPermanentWidget(self.llm_status_label)

        # Backup-Erinnerung (Issue #14): nur sichtbar, solange "Nein" gilt
        self.backup_status_label = _ClickableLabel(tr("Kein aktuelles Backup gemacht"))
        stil(self.backup_status_label, "color: $orange_text_hell; font-weight: bold;")
        self.backup_status_label.setToolTip(tr("Klicken, um ein gemachtes Backup zu bestätigen."))
        self.backup_status_label.clicked.connect(self.confirm_backup_done)
        self.backup_status_label.setVisible(bool(self.config.get("backup_pending", False)))
        self.statusbar.addPermanentWidget(self.backup_status_label)

        # Issue #414: Metadaten nicht in die PDF geschrieben. Bleibt eine Weile stehen, auch wenn
        # danach eine andere Meldung (z. B. "Ausgewählt: ...") die Statuszeile belegt
        self.metadaten_hinweis_label = _ClickableLabel("")
        stil(self.metadaten_hinweis_label, "color: $orange_text_hell; font-weight: bold;")
        self.metadaten_hinweis_label.clicked.connect(self.metadaten_hinweis_label.hide)
        self.metadaten_hinweis_label.setVisible(False)
        self._metadaten_hinweis_timer = QTimer(self)
        self._metadaten_hinweis_timer.setSingleShot(True)
        self._metadaten_hinweis_timer.setInterval(self.METADATEN_HINWEIS_MS)
        self._metadaten_hinweis_timer.timeout.connect(self.metadaten_hinweis_label.hide)
        self.statusbar.addPermanentWidget(self.metadaten_hinweis_label)

        # Update-Hinweis (Issue #73): erst sichtbar, wenn ein Update gefunden wurde
        self.update_status_label = _ClickableLabel("")
        stil(self.update_status_label, "color: $orange_text_hell; font-weight: bold;")
        self.update_status_label.setToolTip(tr("Doppelklick zeigt Details zum Update."))
        self.update_status_label.doubleClicked.connect(self._show_available_update)
        self.update_status_label.setVisible(False)
        self.statusbar.addPermanentWidget(self.update_status_label)
        self._update_thread: Optional[_UpdateCheckThread] = None
        self._available_update: Optional[UpdateInfo] = None

        self.was_ist_neu_einrichten()  # Issue #585
        self.zuletzt_verschoben_einrichten()  # Issue #253

        self.statusbar.showMessage(tr("Bereit"))

    def load_settings(self):
        """Lädt die gespeicherten Einstellungen."""
        width = self.config.get("window_width", 1200)
        height = self.config.get("window_height", 800)
        # Auf den verfügbaren Bildschirm begrenzen: gespeicherte Größen von
        # einem anderen Monitor / anderer Windows-Skalierung würden sonst
        # über den Bildschirmrand hinausragen (Issue #50, Titelleiste)
        screen = self.screen() or QApplication.primaryScreen()
        if screen:
            available = screen.availableGeometry()
            width = min(width, available.width())
            height = min(height, available.height())
        self.resize(width, height)
        if self.config.get("window_maximized", True):
            self.showMaximized()

    def save_settings(self):
        """Speichert die aktuellen Einstellungen."""
        # Im maximierten Zustand die normale (wiederhergestellte) Größe
        # speichern, nicht die Bildschirmgröße (Issue #50)
        size = self.normalGeometry().size() if self.isMaximized() else self.size()
        self.config.set("window_width", size.width(), auto_save=False)
        self.config.set("window_maximized", self.isMaximized(), auto_save=False)
        # Aufteilung Details/Vorschau im mittleren Panel (Issue #74)
        sizes = self.detail_panel.splitter.sizes()
        if len(sizes) == 2 and all(v > 0 for v in sizes):
            self.config.set("detail_splitter_sizes", list(sizes), auto_save=False)
        # Gezogene Hoehe der Vorschlaege samt Fenstergroesse (Issue #268)
        hoehe, fenster = self.vorschlag_teiler.gemerkt()
        self.config.set("vorschlaege_hoehe", hoehe, auto_save=False)
        self.config.set("vorschlaege_hoehe_fenster", fenster, auto_save=False)
        self.config.set("window_height", size.height(), auto_save=True)

    def closeEvent(self, event):
        netzpfad.abmelden(self._freigabe_melder)
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        """Wird beim Schließen des Fensters aufgerufen."""
        # Issue #629: aus einer ZIP-Ansicht heraus beginnt der naechste Start im Ordner der ZIP-Datei
        if zip_ansicht.herkunft(self.config.get_scan_folder()) is not None:
            self.config.set_scan_folder(str(zip_ansicht.echter_ordner(self.config.get_scan_folder())))
        self.save_settings()
        # Issue #382: eine eben getippte Notiz nicht verlieren
        try:
            self.detail_panel.notiz_sichern()
        except Exception as e:  # noqa: BLE001 - Schliessen darf daran nie scheitern
            print(f"Notiz beim Schliessen nicht gespeichert: {e}")

        # Fenstergebundene Timer anhalten: Nach dem Schliessen darf kein
        # verzoegerter Callback (Pre-Caching, Modell-Warten, Raster-Relayout)
        # mehr auf ein halb zerstoertes Fenster treffen.
        for name in ("_precache_timer", "_model_wait_timer", "_grid_relayout_timer",
                     "_activity_timer", "_pdf_extern_timer"):
            timer = getattr(self, name, None)
            if timer is not None:
                timer.stop()
        self._kachel_aufbau_abbrechen()  # Issue #435: keine weiteren Kacheln anlegen

        # Thumbnail-Threads beenden
        for widget in self.pdf_widgets:
            widget.cleanup()

        # Kind-Threads (Ordner-Scan, Metadaten-Leser) zu Ende laufen lassen.
        # Wird ein noch laufender QThread mitsamt seinem Eltern-Widget
        # zerstoert, bricht Qt den Prozess hart ab.
        # Vorschau-Fenster schliessen; Lese-Threads der Vorschau sind Kinder
        # des Detail-Panels und werden unten mit abgewartet.
        if self._preview_window is not None:
            self._preview_window.close()
        # Reiter „Suche“: Abfrage-Threads und PDF-Leser der eigenen Vorschau
        self.search_view.shutdown()
        self.korrespondenten_view.shutdown()

        # "OCR neu" bricht vor der naechsten Seite ab (Issue #150)
        if self._ocr_neu_worker is not None:
            self._ocr_neu_worker.requestInterruption()
        if self._umbenennen_lauf is not None:
            self._umbenennen_lauf.verwerfen()  # Issue #579
        self._ocr_schwer_lesbar.abbrechen()
        self._sicher_abbrechen()
        self._ordner_beobachtung.stoppen()
        self._doppelte_im_ordner.stoppen()
        if self._office_worker is not None:
            self._office_worker.requestInterruption()
        if self._erkennung_worker is not None:
            self._erkennung_worker.requestInterruption()
        if self._bild_vorschau_timer is not None:
            self._bild_vorschau_timer.stop()
        if self._bild_worker is not None:
            self._bild_worker.requestInterruption()
        self._office_preview_pfad = None  # laufende Vorschau-Umwandlung nicht mehr nachziehen

        for thread in self.findChildren(QThread):
            thread.wait(5000)

        # Ausstehendes Hintergrund-Training des Klassifikators abschliessen
        try:
            self.classifier.flush_training(timeout=10)
        except Exception:
            pass

        # PDF-Cache Worker stoppen
        self.pdf_cache.stop_worker()
        self.pdf_cache.stop_llm_worker()
        zip_ansicht.aufraeumen()  # entpackte Dateien aus ZIP-Ansichten (Issue #629)

        event.accept()

    def resizeEvent(self, event):
        """Passt bei Größenänderung die Raster-Spaltenzahl an (Issue #50)."""
        super().resizeEvent(event)
        if hasattr(self, "_grid_relayout_timer"):
            self._grid_relayout_timer.start()

    # Ordnerzeilen in zwei Spalten erst ab dieser Breite je Spalte (Issue #147)
    FOLDER_ROW_COLUMN_MIN_WIDTH = 240

    def _scan_viewport_width(self) -> int:
        """Sichtbare Breite des Scan-Bereichs (eigene Methode, damit Tests sie setzen koennen)."""
        return self.pdf_scroll_area.viewport().width()

    # So viel der letzten Kachelspalte muss sichtbar sein, damit sie angezeigt wird
    GRID_LETZTE_SPALTE_SICHTBAR = 0.9

    def _pdf_grid_columns(self) -> int:
        """Spaltenzahl fürs PDF-Raster aus der sichtbaren Panelbreite.

        So viele Spalten, wie mit der Mindestbreite der Kachel hineinpassen
        (abhaengig von der Kachelgroesse, Issue #117). Frueher zaehlte die
        Hoechstbreite; dann blieb rechts oft fast eine ganze Kachel frei.
        Die letzte Spalte kommt schon dazu, wenn von ihr GRID_LETZTE_SPALTE_SICHTBAR
        (90 %) zu sehen sind; der Rest ist rechts abgeschnitten.
        """
        raender = self.pdf_container.layout().contentsMargins()
        abstand = self.pdf_layout.horizontalSpacing()
        frei = self._scan_viewport_width() - raender.left() - raender.right()
        kachel = self._tile_view.tile_w
        verdeckt = int(kachel * (1 - self.GRID_LETZTE_SPALTE_SICHTBAR))
        return max(1, (frei + abstand + verdeckt) // (kachel + abstand))

    def _linke_linie_bewegt(self, _pos: int, index: int) -> None:
        if index == 1:  # Griff zwischen linker Spalte und Mitte
            self._links_gezogen = True

    def linke_spalte_einrasten(self) -> None:
        """Nach dem Loslassen der Linie links/Mitte (Issue #341): ganze Kachelspalten links.

        Die linke Spalte wird so breit, dass die Kacheln genau in eine ganze Zahl von Spalten
        passen (keine halbe Kachel, kein leerer Streifen); die Mitte gibt den Unterschied ab
        oder bekommt ihn. Die Mindestbreiten (links 300 px) bleiben. Nur im Reiter "PDFs".
        """
        gezogen, self._links_gezogen = self._links_gezogen, False
        if not gezogen or self.left_tabs.currentIndex() != 0 or not self.pdf_scroll_area.isVisible():
            return
        groessen = self.main_splitter.sizes()
        if len(groessen) != 3 or min(groessen) <= 0:
            return
        links, mitte, rechts = groessen
        raender = self.pdf_container.layout().contentsMargins()
        abstand = self.pdf_layout.horizontalSpacing()
        frei = self._scan_viewport_width() - raender.left() - raender.right()
        min_links = max(self.left_tabs.minimumWidth(), 1)
        min_mitte = max(self.detail_panel.minimumWidth(), 1)
        ziel = spalten_breite(frei, self._tile_view.tile_w, abstand,
                              unten=frei - (links - min_links), oben=frei + (mitte - min_mitte))
        if ziel == frei:
            return
        unterschied = ziel - frei
        self.main_splitter.setSizes([links + unterschied, mitte - unterschied, rechts])
        self._grid_relayout_timer.start()

    def _folder_grid_columns(self) -> int:
        """Ordnerzeilen: 2 Spalten ab 2 x 240 px sichtbarer Breite, sonst 1 (Issue #147)."""
        if self._scan_viewport_width() >= 2 * self.FOLDER_ROW_COLUMN_MIN_WIDTH:
            return 2
        return 1

    def _place_folder_rows(self):
        """Verteilt die Ordnerzeilen zeilenweise auf self._folder_cols Spalten."""
        cols = self._folder_cols
        grid = self.folder_rows_layout
        # Die ZIP-Zeilen (Issue #629) stehen hinter den Ordnern; die Ordner-Beobachtung kennt sie nicht
        zeilen = self.folder_tiles + [z for z in self.zip_zeilen if z not in self.folder_tiles]
        for tile in zeilen:
            grid.removeWidget(tile)
        for c in range(2):
            grid.setColumnStretch(c, 1 if c < cols else 0)
        for i, tile in enumerate(zeilen):
            grid.addWidget(tile, i // cols, i % cols)

    def _relayout_pdf_grid(self, force: bool = False):
        """Ordnet Ordnerzeilen und Thumbnails neu an, wenn sich die
        nutzbare Spaltenzahl geändert hat (Issues #50, #147)."""
        cols = self._pdf_grid_columns()
        folder_cols = self._folder_grid_columns()
        if cols == self._grid_cols and folder_cols == self._folder_cols and not force:
            return
        if folder_cols != self._folder_cols or force:
            self._folder_cols = folder_cols
            self._place_folder_rows()
        if cols != self._grid_cols or force:
            self._grid_cols = cols
            for i, widget in enumerate(self.pdf_widgets):
                self.pdf_layout.addWidget(widget, i // cols, i % cols)

    def set_tile_view(self, view_id: str):
        """Schaltet die Kachelgroesse im Scan-Bereich um (Issue #117).

        Wirkt sofort auf alle PDF-Thumbnails (die Ordnerzeilen haben eine
        feste Groesse, Issue #147), ordnet das
        Raster neu und merkt sich die Wahl in der Konfiguration.
        """
        view = tile_view(view_id)
        if view.id != self._tile_view.id:
            self._tile_view = view
            self.config.set("tile_view", view.id)
            # Ordnerzeilen haben eine feste Groesse (Issue #147)
            for widget in self.pdf_widgets:
                widget.set_view(view)
            self._relayout_pdf_grid(force=True)
        combo = getattr(self, "tile_view_combo", None)
        if combo is not None and combo.currentData() != view.id:
            combo.blockSignals(True)
            combo.setCurrentIndex(combo.findData(view.id))
            combo.blockSignals(False)

    def _kachel_reihenfolge(self, pfade, staende):
        feld = self._sortierung.split("_", 1)[0]
        if feld not in ("korrespondent", "kategorie"):
            return sortiere_pfade(pfade, self._sortierung, staende)
        try:
            index = self.db.suchindex.sortierfelder(pfade)
        except Exception as ex:
            logging.getLogger(f"pdf_sortier_meister.{__name__}").debug("Sortierung ohne Suchindex: %s", ex)
            index = {}
        gruppen = {}
        for pfad in pfade:
            # Gespeicherte Angaben haben Vorrang. Keine neue Analyse oder KI-Anfrage.
            wert = _bezug_metadaten(index.get(pfad, {})).get(feld)
            if not wert:
                for v in self.pdf_cache.get_llm_suggestions(pfad) or []:
                    wert = _bezug_metadaten(v.metadata or {}).get(feld)
                    if wert:
                        break
            gruppen[pfad] = wert or ""
        return sortiere_pfade(pfade, self._sortierung, staende, gruppen)

    def _sortiere_kacheln(self, staende=None):
        """Ordnet die vorhandenen Kacheln nach ``self._sortierung`` um (Issue #33).

        ``staende``: schon bekannte (Aenderungszeit, Groesse) je Dateiname, siehe
        ``sortiere_pfade`` (Issue #232).

        Es werden keine Widgets neu gebaut - Thumbnails, Analyse und Auswahl
        bleiben unberuehrt, nur das Raster wird neu belegt. Weitere Kachellisten
        (Office-Kacheln, Issue #9) werden je fuer sich sortiert und stehen
        weiter hinter den PDFs.
        """
        geaendert = False
        for liste in [self.pdf_widgets] + (
            [self.office_widgets] if hasattr(self, "office_widgets") else []
        ):
            nach_pfad = {w.pdf_path: w for w in liste}
            neu = [nach_pfad[p] for p in self._kachel_reihenfolge(nach_pfad, staende)]
            if neu != liste:
                liste[:] = neu
                geaendert = True
        if geaendert:
            self._relayout_pdf_grid(force=True)

    def set_sortierung(self, sortierung: str):
        """Schaltet die Sortierung um, speichert sie und ordnet das Raster neu."""
        sortierung = sortierung_id(sortierung)
        if sortierung != self._sortierung:
            self._sortierung = sortierung
            self.config.set("kachel_sortierung", sortierung)
            self._sortiere_kacheln()
        combo = getattr(self, "sort_combo", None)
        if combo is not None and combo.currentData() != sortierung:
            combo.blockSignals(True)
            combo.setCurrentIndex(combo.findData(sortierung))
            combo.blockSignals(False)

    def _on_sort_combo_changed(self, index: int):
        self.set_sortierung(self.sort_combo.itemData(index))

    def _on_tile_view_combo_changed(self, index: int):
        view_id = self.tile_view_combo.itemData(index)
        if view_id:
            self.set_tile_view(view_id)

    # === PDF-Aktionen ===

    def on_pdf_clicked(self, pdf_path: Path):
        """Wird aufgerufen wenn eine PDF angeklickt wird."""
        self._ordner_markierung_aufheben()  # Issue #196: Ordnermarkierung und PDF-Auswahl schliessen sich aus
        # Klick auf die bereits allein ausgewählte PDF: sie bleibt ausgewählt (#251).
        # Abgewählt wird über einen Klick in den leeren Bereich (_on_pdf_container_clicked).
        if self.selected_pdf == pdf_path and not self.selected_pdfs:
            widget = self._pdf_widget_for(pdf_path)
            if widget is not None and not widget.selected:
                widget.selected = True  # z. B. nach einem Neuaufbau der Kacheln
            return

        # Alte Auswahl aufheben (Einzelauswahl)
        for widget in self.pdf_widgets:
            widget.selected = False

        # Mehrfachauswahl zurücksetzen
        self.selected_pdfs = []

        # Neue Auswahl setzen
        self.selected_pdf = pdf_path
        self.datei_werkzeuge.aktualisieren()
        for widget in self.pdf_widgets:
            if widget.pdf_path == pdf_path:
                widget.selected = True
                break

        self.statusbar.showMessage(tr("Ausgewählt: {name}").format(name=pdf_path.name))

        # Wartezustand einer noch laufenden Erst-Analyse fuer die vorige PDF beenden
        self._end_analysis_wait()

        # PDF analysieren und Vorschläge aktualisieren
        self._click_timer = StepTimer("Klick")
        self.update_suggestions_for_pdf(pdf_path)
        self._click_timer.step("vorschlaege+detail")
        self._click_timer.done()

    def on_pdf_ctrl_clicked(self, pdf_path: Path):
        """Wird aufgerufen wenn eine PDF mit Ctrl angeklickt wird (Mehrfachauswahl)."""
        self._ordner_markierung_aufheben()  # Issue #196
        # Falls noch keine Mehrfachauswahl aktiv ist, aber eine Einzelauswahl existiert,
        # diese in die Mehrfachauswahl übernehmen
        if not self.selected_pdfs and self.selected_pdf:
            self.selected_pdfs.append(self.selected_pdf)

        # Toggle-Verhalten: Wenn bereits ausgewählt, entfernen
        if pdf_path in self.selected_pdfs:
            self.selected_pdfs.remove(pdf_path)
            for widget in self.pdf_widgets:
                if widget.pdf_path == pdf_path:
                    widget.selected = False
                    break
        else:
            # Zur Mehrfachauswahl hinzufügen
            self.selected_pdfs.append(pdf_path)
            for widget in self.pdf_widgets:
                if widget.pdf_path == pdf_path:
                    widget.selected = True
                    break

        # Statusbar aktualisieren
        self._update_selection_status()

    def on_pdf_shift_clicked(self, pdf_path: Path):
        """Wird aufgerufen wenn eine PDF mit Shift angeklickt wird (Bereichsauswahl)."""
        self._ordner_markierung_aufheben()  # Issue #196
        # Für Bereichsauswahl brauchen wir einen Ankerpunkt
        # Der Ankerpunkt ist entweder die letzte Einzelauswahl oder die letzte aus der Mehrfachauswahl
        anchor = self.selected_pdf
        if not anchor:
            # Kein Ankerpunkt - verhält sich wie normaler Klick
            self.on_pdf_clicked(pdf_path)
            return

        # Indizes der Widgets finden
        anchor_index = -1
        target_index = -1
        for i, widget in enumerate(self.pdf_widgets):
            if widget.pdf_path == anchor:
                anchor_index = i
            if widget.pdf_path == pdf_path:
                target_index = i

        if anchor_index == -1 or target_index == -1:
            # Eines der PDFs nicht gefunden
            self.on_pdf_clicked(pdf_path)
            return

        # Bereich bestimmen (von...bis)
        start_index = min(anchor_index, target_index)
        end_index = max(anchor_index, target_index)

        # Alle PDFs im Bereich auswählen
        self.selected_pdfs = []
        for i in range(start_index, end_index + 1):
            widget = self.pdf_widgets[i]
            widget.selected = True
            self.selected_pdfs.append(widget.pdf_path)

        # Widgets außerhalb des Bereichs deselektieren
        for i, widget in enumerate(self.pdf_widgets):
            if i < start_index or i > end_index:
                widget.selected = False

        # Statusbar aktualisieren
        self._update_selection_status()

    def eventFilter(self, obj, event):
        """Strg+A in Listen, in denen man nichts mehrfach markieren kann, geht ans Fenster."""
        if event.type() == QEvent.Type.ShortcutOverride:
            from PyQt6.QtWidgets import QAbstractItemView

            if (isinstance(obj, QAbstractItemView) and event.matches(QKeySequence.StandardKey.SelectAll)
                    and obj.window() is self
                    and obj.selectionMode() not in (QAbstractItemView.SelectionMode.ExtendedSelection,
                                                    QAbstractItemView.SelectionMode.MultiSelection)):
                event.ignore()
                return True
        return super().eventFilter(obj, event)

    def _strg_a(self):
        """Strg+A: Text bzw. Listeneintraege im fokussierten Feld, sonst alle Kacheln."""
        from PyQt6.QtWidgets import QAbstractItemView, QAbstractSpinBox, QLineEdit, QPlainTextEdit, QTextEdit

        fokus = QApplication.focusWidget()
        if isinstance(fokus, (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)):
            fokus.selectAll()
            return
        if isinstance(fokus, QComboBox) and fokus.isEditable() and fokus.lineEdit():
            fokus.lineEdit().selectAll()
            return
        if (isinstance(fokus, QAbstractItemView) and not self.pdf_scroll_area.isAncestorOf(fokus)
                and fokus.selectionMode() in (QAbstractItemView.SelectionMode.ExtendedSelection,
                                              QAbstractItemView.SelectionMode.MultiSelection)):
            fokus.selectAll()  # z. B. die Dokumentliste im Reiter "Korrespondenten"
            return
        if self.left_tabs.currentIndex() == 0:
            self.alle_markieren()

    def alle_markieren(self):
        """Strg+A in der Kachelansicht: alle Kacheln markieren (Live-Test 08.11.2026).

        Die bisher aktive PDF bleibt die aktive (Detailansicht, Vorschlaege, Anker fuer Shift+Klick).
        """
        pfade = [w.pdf_path for w in self.pdf_widgets]
        if not pfade:
            return
        self._ordner_markierung_aufheben()  # Issue #196: Ordnermarkierung und PDF-Auswahl schliessen sich aus
        if len(pfade) == 1:
            if self.selected_pdf != pfade[0] or self.selected_pdfs:
                self.on_pdf_clicked(pfade[0])
            return
        aktiv = self.selected_pdf if self.selected_pdf in pfade else None
        if aktiv is not None:
            pfade.remove(aktiv)
            pfade.append(aktiv)  # _update_selection_status nimmt die letzte als aktive
        for widget in self.pdf_widgets:
            widget.selected = True
        self.selected_pdfs = pfade
        self._update_selection_status()

    def _update_selection_status(self):
        """Aktualisiert die Statusbar basierend auf der aktuellen Auswahl."""
        count = len(self.selected_pdfs)
        if count == 0:
            self.statusbar.showMessage(tr("Keine Auswahl"))
            self.selected_pdf = None
        elif count == 1:
            self.selected_pdf = self.selected_pdfs[0]
            self.statusbar.showMessage(tr("Ausgewählt: {name}").format(name=self.selected_pdf.name))
            self.update_suggestions_for_pdf(self.selected_pdf)
        else:
            self.selected_pdf = self.selected_pdfs[-1]  # Letzte PDF als "aktiv" für Vorschläge
            self.statusbar.showMessage(tr("{count} PDFs ausgewählt (Shift/Ctrl+Klick für weitere)").format(count=count))
            # Vorschläge für die letzte ausgewählte PDF anzeigen
            self.update_suggestions_for_pdf(self.selected_pdf)
        self.datei_werkzeuge.aktualisieren()

    def _clear_selection(self):
        """Hebt die aktuelle Auswahl vollständig auf."""
        self._end_analysis_wait()
        self._ordner_markierung_aufheben()  # Issue #196
        try:
            # Alle Widgets deselektieren
            for widget in self.pdf_widgets:
                widget.selected = False

            # Auswahl-Listen zurücksetzen
            self.selected_pdf = None
            self.selected_pdfs = []
            self.datei_werkzeuge.aktualisieren()
            self.selected_pdf_text = None
            self.selected_pdf_keywords = None

            # Vorschläge im Ordner-Baum und grüne Buttons leeren
            if hasattr(self, 'folder_tree'):
                self.folder_tree.clear_suggestions()
            self.clear_suggestions()

            # Detail-Panel leeren
            if hasattr(self, 'detail_panel'):
                self.detail_panel.clear()

            self.statusbar.showMessage(tr("Auswahl aufgehoben"), 2000)
        except Exception as e:
            print(f"Fehler beim Aufheben der Auswahl: {e}")

    def _on_pdf_container_clicked(self, event):
        """Wird aufgerufen wenn auf die leere Fläche im PDF-Container geklickt wird."""
        # Nur bei linkem Mausklick
        if event.button() == Qt.MouseButton.LeftButton:
            # Prüfen ob Klick wirklich auf leere Fläche war (nicht auf ein PDF-Widget)
            # Events von Child-Widgets werden via super().mousePressEvent() weitergeleitet,
            # daher muss geprüft werden ob unter dem Klickpunkt ein Widget liegt
            child = self.pdf_container.childAt(event.pos())
            if child is None and (self.selected_pdf or self.selected_pdfs):
                self._clear_selection()

    def update_suggestions_for_pdf(self, pdf_path: Path):
        """Aktualisiert die Vorschläge für eine ausgewählte PDF."""
        # Prüfe ob im Cache
        cached_result = self.pdf_cache.get(pdf_path)

        if cached_result:
            # Sofort aus Cache verwenden - keine Verzögerung!
            self._apply_analysis_result(pdf_path, cached_result)
        else:
            # Noch nicht analysiert - Hintergrund-Analyse starten. Bei Scan-PDFs
            # ist das die OCR (mehrere Sekunden): Wartezeiger + Kachelzustand,
            # damit der Klick sichtbar angekommen ist (Issue #108)
            self._begin_analysis_wait(pdf_path)

            # Analyse anfordern mit Callback
            self.pdf_cache.request_analysis(
                pdf_path,
                callback=lambda result: self._on_analysis_result_ready(pdf_path, result),
                urgent=True  # Höchste Priorität weil User geklickt hat
            )

    def _begin_analysis_wait(self, pdf_path: Path):
        """Wartezeiger + "Analysiere…" auf der Kachel, bis die Erst-Analyse da ist."""
        self._end_analysis_wait()
        self._analysis_wait_pdf = pdf_path
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        self.statusbar.showMessage(
            tr("Analysiere {name}… (Texterkennung kann einige Sekunden dauern)").format(name=pdf_path.name)
        )
        widget = self._pdf_widget_for(pdf_path)
        if widget is not None:
            widget.analyzing = True

    def _end_analysis_wait(self):
        """Beendet den Wartezustand der Erst-Analyse (idempotent)."""
        pdf_path = getattr(self, "_analysis_wait_pdf", None)
        if pdf_path is None:
            return
        self._analysis_wait_pdf = None
        QApplication.restoreOverrideCursor()
        widget = self._pdf_widget_for(pdf_path)
        if widget is not None:
            widget.analyzing = False

    def _pdf_widget_for(self, pdf_path: Path):
        for widget in self.pdf_widgets:
            try:
                if widget.pdf_path == pdf_path:
                    return widget
            except RuntimeError:
                continue  # Widget bereits von Qt geloescht
        return None

    def _on_analysis_result_ready(self, pdf_path: Path, result: PDFAnalysisResult):
        """Wird aufgerufen wenn eine Analyse fertig ist (aus Cache-Worker)."""
        # Wartezustand IMMER zuruecksetzen - auch wenn der Nutzer inzwischen
        # etwas anderes ausgewaehlt hat, sonst bleibt der Wartezeiger haengen
        if getattr(self, "_analysis_wait_pdf", None) == pdf_path:
            self._end_analysis_wait()
        # Nur anwenden wenn diese PDF noch ausgewählt ist
        if self.selected_pdf == pdf_path:
            # Eigene Log-Zeile fuer den asynchronen Pfad: der "Klick"-Timer
            # ist laengst abgeschlossen, seine Schritte gingen bisher verloren
            self._click_timer = StepTimer("Klick nach Analyse")
            self._apply_analysis_result(pdf_path, result)
            self._click_timer.done()

    def _on_pdf_analyzed(self, pdf_path: Path):
        """Wird aufgerufen wenn irgendeine PDF analysiert wurde (Cache-Signal)."""
        self._update_cache_status()
        widget = self._pdf_widget_for(pdf_path)
        # Warndreieck nur an PDF-Kacheln, nicht an .docx/.xlsx (Issue #47 / #9)
        if widget is not None and not isinstance(widget, OfficeThumbnailWidget):
            widget.ocr_schlecht = self.pdf_cache.ocr_schlecht(pdf_path)  # Issue #47

        # Auch eine erneute Hintergrundanalyse ohne Klick-Callback kann
        # neue Vorschläge liefern. Niemals eine weitere Analyse anfordern.
        if self.selected_pdf != pdf_path or len(self.selected_pdfs) > 1:
            return
        panel = self.detail_panel
        if panel.get_current_pdf() != pdf_path or panel.has_user_edits():
            return
        result = self.pdf_cache.get(pdf_path)
        if result is not None and result is not getattr(self, "_angezeigte_analyse", None):
            self._apply_analysis_result(pdf_path, result)

    def _apply_analysis_result(self, pdf_path: Path, result: PDFAnalysisResult):
        """Wendet ein Analyse-Ergebnis an und zeigt Vorschläge."""
        if not self.classifier.is_model_ready():
            self._wait_for_model_then_apply(pdf_path, result)
            return
        try:
            # Ergebnisse speichern
            self.selected_pdf_text = result.extracted_text
            self.selected_pdf_keywords = result.keywords
            self.selected_pdf_dates = result.dates

            # Erkanntes Datum für Jahr-Erkennung
            detected_date = erkanntes_datum(self.selected_pdf_dates)

            timer = getattr(self, "_click_timer", None) or StepTimer("Vorschlaege")
            # Vorschläge mit hierarchischen Pfaden holen
            suggestions = self.classifier.suggest_with_subfolders(
                text=self.selected_pdf_text,
                keywords=self.selected_pdf_keywords,
                detected_date=detected_date,
                root_folders=self.folder_manager.target_folders,
                max_suggestions=self.config.get("max_suggestions", 5),
            )
            # KI-Ordner (aus dem Ablageort aehnlicher Dokumente) an die Spitze,
            # sobald ein gecachter KI-Vorschlag ihn nennt
            self._folder_suggestions_base = list(suggestions)
            suggestions = self._with_ki_folder(pdf_path, suggestions, detected_date)
            timer.step("suggest")

            # Vorschläge anzeigen (alte grüne Buttons)
            self.display_suggestions(suggestions)
            timer.step("buttons")

            # Vorgeschlagene Ordner in der Baumansicht hervorheben
            suggested_folders = [s.folder_path for s in suggestions]
            self.folder_tree.set_suggestion_folders(suggested_folders)
            timer.step("baum")

            # Detail-Panel befüllen (3-Spalten-Layout)
            self._populate_detail_panel(pdf_path, result, detected_date)
            # Der Cache meldet dasselbe Ergebnis nach dem Klick-Callback noch per Signal.
            self._angezeigte_analyse = result
            timer.step("detail")

            if suggestions:
                self.statusbar.showMessage(
                    tr("Ausgewählt: {name} - {anzahl} Vorschläge").format(name=pdf_path.name, anzahl=len(suggestions)), 3000
                )
            else:
                self.statusbar.showMessage(
                    tr("Ausgewählt: {name} - Keine Vorschläge verfügbar").format(name=pdf_path.name), 3000
                )

        except Exception as e:
            print(f"Fehler bei Vorschlägen: {e}")
            self.selected_pdf_text = None
            self.selected_pdf_keywords = None
            self.selected_pdf_dates = None
            self.clear_suggestions()
            self.folder_tree.clear_suggestions()
            self.statusbar.showMessage(tr("Ausgewählt: {name}").format(name=pdf_path.name), 3000)

    def _namens_vorschlaege(self, pdf_path: Path, result: PDFAnalysisResult) -> list[RenameSuggestion]:
        """Umbenennungsvorschlaege einer Datei fuers Detail-Panel (auch fuer die Stapel-Ablage, #218)."""
        # Rename-Suggestions generieren (gleiche Logik wie on_pdf_rename)
        rename_suggestions = generate_rename_suggestions(
            pdf_path=pdf_path,
            extracted_text=result.extracted_text,
            keywords=result.keywords,
            dates=result.dates,
        )

        # Gelernte Muster aus DB
        if result.keywords:
            from src.utils.database import get_database
            rename_history = get_database().get_rename_suggestions_by_keywords(result.keywords, limit=3)
            for entry in rename_history:
                rename_suggestions.append(RenameSuggestion(
                    name=entry.new_filename,
                    reason=f"Gelernt: ähnlich zu {entry.original_filename}",
                    confidence=0.7,
                ))

        # Gecachte LLM-Vorschläge hinzufügen
        cached_llm = self.pdf_cache.get_llm_suggestions(pdf_path)
        if cached_llm:
            for llm_s in cached_llm:
                rename_suggestions.insert(0, RenameSuggestion(
                    name=llm_s.filename,
                    reason="KI-Vorschlag",
                    confidence=llm_s.confidence,
                    metadata=getattr(llm_s, 'metadata', None),
                ))
        return rename_suggestions

    def _populate_detail_panel(self, pdf_path: Path, result: PDFAnalysisResult, detected_date: str = None):
        """Befüllt das Detail-Panel mit Umbenennungsvorschlägen und Metadaten."""
        try:
            rename_suggestions = self._namens_vorschlaege(pdf_path, result)

            # Detail-Panel befüllen
            self.detail_panel.set_pdf(
                pdf_path=pdf_path,
                suggestions=rename_suggestions,
                extracted_text=result.extracted_text,
                keywords=result.keywords,
                detected_date=detected_date,
            )
            # Issue #415: sagen, wenn die Texterkennung an der Zeitgrenze abgebrochen wurde
            self.detail_panel.ocr_zeitgrenze_zeigen(getattr(result, "ocr_ohne_seiten", ()))

        except Exception as e:
            print(f"Fehler beim Befüllen des Detail-Panels: {e}")

    def display_suggestions(self, suggestions: list):
        """Zeigt die Sortiervorschläge an."""
        # Alte Vorschläge entfernen
        self.clear_suggestions()
        # Fuer den Chat mit Bezugsdokument (Issue #148)
        self._shown_suggestions = list(suggestions or [])

        if not suggestions:
            # Issue #564: PDF ausgewaehlt, aber (noch) nichts gelernt und nichts Aehnliches abgelegt
            if getattr(self, "selected_pdf", None) is not None:
                self.no_suggestions_label.setText(KEINE_VORSCHLAEGE_TEXT)
            self.no_suggestions_label.show()
            return

        self.no_suggestions_label.hide()

        # Issue #116: ein Vorschlag fuer einen neuen Ordner steht immer vorne
        suggestions = sorted(suggestions, key=lambda s: not getattr(s, "new_source", ""))
        first_existing = True

        # Vorschlag-Widgets erstellen
        for suggestion in suggestions:
            is_new = bool(getattr(suggestion, "new_source", ""))
            widget = VorschlagZeile(suggestion.folder_path)
            widget.is_suggestion = True
            if is_new:
                widget.set_neu(True)

            # Voller Pfad auf zwei Zeilen: unten das Ende mit dem Zielordner fett, oben der
            # Anfang; was nicht passt, faellt oben links weg (Live-Test 08.11.2026)
            rel = (suggestion.relative_path or suggestion.folder_name).replace("\\", "/")
            elternpfad, _, name = rel.rpartition("/")
            if not name:
                name = suggestion.folder_name
            ordner = Path(suggestion.folder_path) if suggestion.folder_path else None
            if ordner is not None and ordner.is_absolute():
                elternpfad = str(ordner.parent)
            widget.set_anzeige(name, elternpfad, tr("➕ neu: ") if is_new else "")

            # Tooltip mit vollständigem Pfad, Begründung und Konfidenz
            voller_pfad = str(ordner) if ordner is not None and ordner.is_absolute() else (
                suggestion.relative_path or suggestion.folder_name)
            tooltip = tr("Pfad: {voller_pfad}\n").format(voller_pfad=voller_pfad)
            tooltip += f"{suggestion.reason}\n"
            tooltip += tr("Konfidenz: {0}%\n").format(int(suggestion.confidence * 100))
            if is_new:
                tooltip += (tr("Diesen Ordner gibt es noch nicht. Anklicken legt ihn nach "
                            "einer Rückfrage an und verschiebt die ausgewählte Datei dorthin "
                            "(Rechtsklick: hierhin kopieren)."))
            else:
                tooltip += tr("Anklicken verschiebt die ausgewählte PDF hierher.")
            widget.setToolTip(tooltip)

            # Konfidenz im Namen anzeigen
            confidence_text = f"{int(suggestion.confidence * 100)}%"
            widget.count_label.setText(confidence_text)
            farbe = "$neu_blau" if is_new else "$vorschlag_gruen"
            stil(widget.count_label,
                f"font-size: 11px; color: {farbe}; font-weight: bold; background: transparent; border: none;")

            widget.clicked.connect(self.on_suggestion_clicked)
            if not is_new:
                # Neuer Ordner: kein Doppelklick-Navigieren (es gibt ihn noch nicht)
                widget.double_clicked.connect(self.on_folder_double_clicked)
                self.verbinde_zielkachel(widget)  # Issue #427: "Im Baum zeigen"
            # Drop auf eine Vorschlagskachel verschiebt wie ein Drop auf den Baum; bei einem
            # neuen Ordner legt stapel_verschieben ihn nach der Rueckfrage an (#218)
            widget.pdf_dropped.connect(self.on_pdf_dropped_on_folder)
            # Issue #179: Kopieren (Menue, Strg-Drop) auch in einen neuen Ordner; er wird angelegt
            self.verbinde_hierhin_kopieren(widget)

            # Issue #32: nur der erste bestehende (beste) Vorschlag, nur bei hoher
            # Konfidenz - nie ein neuer Ordner (Issue #116)
            if not is_new:
                if first_existing and suggestion.confidence >= REGENBOGEN_SCHWELLE:
                    widget.set_regenbogen(True)
                first_existing = False

            self.suggestions_layout.addWidget(widget)
            self.suggestion_widgets.append(widget)

    def clear_suggestions(self):
        """Entfernt alle Vorschlag-Widgets."""
        for widget in self.suggestion_widgets:
            widget.set_regenbogen(False)  # Animation sauber stoppen (Issue #32)
            widget.deleteLater()
        self.suggestion_widgets.clear()
        self._shown_suggestions = []
        if self.no_suggestions_label.text() == KEINE_VORSCHLAEGE_TEXT:
            self.no_suggestions_label.setText(STANDARD_PLATZHALTER)
        self.no_suggestions_label.show()
        # Auch Hervorhebungen in der Baumansicht entfernen
        if hasattr(self, 'folder_tree'):
            self.folder_tree.clear_suggestions()

    def on_suggestion_clicked(self, folder_path: Path):
        """Wird aufgerufen wenn ein Vorschlag angeklickt wird."""
        neu = self._new_folder_suggestion_for(folder_path)
        if neu is not None:
            # Issue #116: neuer Ordner nur fuer die eine ausgewaehlte Datei
            if len(self.selected_pdfs) > 1:
                self.statusbar.showMessage(
                    tr("Neuer Ordner: bitte nur eine Datei auswählen"), 4000
                )
            elif self.selected_pdf:
                self._move_rename_and_learn(self.selected_pdf, folder_path, create_folder=True)
            return
        # Multi-Selektion: Mehrere PDFs verschieben
        if len(self.selected_pdfs) > 1:
            self.move_multiple_pdfs_to_folder(self.selected_pdfs, folder_path)
        elif self.selected_pdf:
            self._move_rename_and_learn(self.selected_pdf, folder_path)

    def _new_folder_suggestion_for(self, folder_path: Path):
        """Der angezeigte Neuer-Ordner-Vorschlag fuer diesen Pfad (oder None, Issue #116)."""
        if existiert(folder_path):
            return None  # inzwischen angelegt: wie ein bestehender Vorschlag
        for s in getattr(self, "_shown_suggestions", None) or []:
            if getattr(s, "new_source", "") and Path(s.folder_path) == Path(folder_path):
                return s
        return None

    def _invalidate_folder_caches(self):
        """Neue bzw. weggeraeumte Ordner: Classifier-Cache und Prompt-Ordnerliste vergessen."""
        if hasattr(self, 'classifier'):
            self.classifier._folder_cache = {}
            self.classifier._folder_cache_roots = []
        from src.core import neuer_ordner
        neuer_ordner.invalidieren()

    def _neuen_zielordner_aufnehmen(self, folder_path: Path) -> None:
        """Neu angelegter Jahresordner neben einem Zielordner wird selbst Zielordner (Issue #513).

        "Steuer 2026/Werbungskosten 2026" nach dem Muster des Zielordners
        "Steuer 2025": "Steuer 2026" kommt in die Zielordner.
        """
        from src.core import neuer_ordner
        oben = neuer_ordner.neuer_zielordner(Path(folder_path), self.folder_manager.target_folders)
        if oben is None or not oben.is_dir():
            return
        self.config.add_target_folder(oben)
        self.folder_manager.add_folder(oben)
        self.load_folders()

    def _kopie_bei_sperre(self, fehler: Exception, quelle: Path, ziel: Path) -> bool:
        if getattr(fehler, "winerror", None) != 32 or not quelle.is_file():
            return False
        antwort = QMessageBox.question(
            self, tr("Datei in Verwendung"),
            tr("Die Datei bleibt hier: {quelle}\nBitte schließen Sie sie im anderen Programm "
               "und versuchen Sie es erneut.\n\nStattdessen nur nach {ziel} kopieren?")
            .format(quelle=quelle, ziel=ziel),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            self._kopiere_dateien([quelle], ziel)
        return True

    def _move_rename_and_learn(self, pdf_path: Path, folder_path: Path, create_folder: bool = False):
        """Verschiebt eine PDF mit optionaler Umbenennung und Metadaten (3-Spalten-Workflow).

        Mit ``create_folder`` (Issue #116) wird der noch fehlende Zielordner nach
        der Rueckfrage angelegt; Rueckgaengig raeumt ihn wieder weg, wenn er leer ist.
        """
        # Issue #245: Gibt es den Inhalt im Ziel oder im Archiv schon?
        if not self._doppelte_vor_ablage([pdf_path], folder_path):
            return
        relative_path = self.folder_tree.get_relative_path(folder_path)

        # Name und Metadaten (gemeinsamer Kern mit "Hierhin kopieren", Issue #179)
        namen = self._ablage_namen(pdf_path, folder_path, relative_path)
        new_name, metadata = namen.new_name, namen.metadata
        office_ext, name_changed = namen.office_ext, namen.name_changed

        # Bestätigungsdialog
        if create_folder:
            msg = tr("Ordner '{relative_path}' anlegen und Datei dorthin verschieben?").format(relative_path=relative_path)
            if name_changed:
                msg += f"\n\n'{pdf_path.name}'\n→ '{new_name}'"
            else:
                new_name = None
        elif name_changed:
            msg = tr("'{name}'\n→ '{new_name}'\n\nnach '{relative_path}' verschieben?").format(name=pdf_path.name, new_name=new_name, relative_path=relative_path)
        else:
            msg = tr("'{name}' nach '{relative_path}' verschieben?").format(name=pdf_path.name, relative_path=relative_path)

        reply = QMessageBox.question(
            self, tr("Neuen Ordner anlegen") if create_folder else tr("PDF verschieben"),
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        created_dirs: list[Path] = []
        if create_folder:
            from src.core import neuer_ordner
            try:
                created_dirs = neuer_ordner.anlegen(folder_path)
            except OSError as e:
                QMessageBox.critical(self, tr("Fehler"), tr("Ordner konnte nicht angelegt werden:\n{e}").format(e=e))
                return
            self._invalidate_folder_caches()
            self._neuen_zielordner_aufnehmen(folder_path)

        timer = StepTimer("Verschieben")
        try:
            # Datei verschieben (mit optionalem neuen Namen)
            new_path = self.file_manager.move_file(pdf_path, folder_path, new_name=new_name)
            timer.step("move")

            # Cache-Eintrag migrieren
            self.pdf_cache.migrate_cache_entry(pdf_path, new_path)
            timer.step("cache")

            # Metadaten in PDF schreiben (pikepdf schreibt die Datei komplett neu
            # -> auf OneDrive/Netzlaufwerken langsam, daher im Hintergrund)
            # E-Rechnung (PDF) und XRechnung (XML) bleiben unveraendert, ihre Angaben stehen nur im
            # Suchindex (Issue #601/#617): erst nach dem Umzug des Indexeintrags melden (weiter unten)
            from src.core.pdf_metadata import nur_im_suchindex
            nur_index = bool(metadata) and nur_im_suchindex(new_path)
            if metadata and not nur_index:
                if not office_ext:  # in .docx/.xlsx schreiben wir keine PDF-Metadaten
                    self._write_pdf_metadata_async(new_path, new_path.name,
                                                   self.selected_pdf_keywords, metadata)
            timer.step("metadata")

            # Undo-Eintrag
            desc = f"{pdf_path.name} → {relative_path}"
            if name_changed:
                desc = f"{pdf_path.name} → {new_path.name} → {relative_path}"
            undo_entry = {
                "type": "move",
                "moves": [(pdf_path, new_path)],
                "description": desc,
            }
            if created_dirs:
                # Issue #116: beim Rueckgaengigmachen wieder wegraeumen (wenn leer)
                undo_entry["created_dirs"] = list(created_dirs)
            self._push_undo(undo_entry)

            # Aus der Entscheidung lernen (Klassifikator, Umbenennung, Korrespondent;
            # gemeinsamer Kern mit "Hierhin kopieren", Issue #179)
            self._aus_ablage_lernen(
                pdf_path, folder_path, relative_path, new_path, namen,
                text=self.selected_pdf_text,
                keywords=self.selected_pdf_keywords,
                dates=self.selected_pdf_dates,
            )
            timer.step("learn")

            # Volltext-Suchindex befüllen (Phase 17)
            self.db.update_pdf_path(
                old_path=str(pdf_path),
                new_path=str(new_path),
                new_filename=new_path.name,
                extracted_text=self.selected_pdf_text or "",
                keywords=schlagwort_regeln.zusammenfuehren(
                    self.selected_pdf_keywords, (metadata or {}).get("schlagwoerter")),
                korrespondent=metadata.get("korrespondent", "") if metadata else "",
                kategorie=metadata.get("subject", "") if metadata else "",
                steuerjahr=metadata.get("steuerjahr", "") if metadata else "",
                betrag=metadata.get("betrag", "") if metadata else "",
                zusammenfassung=metadata.get("description", "") if metadata else "",
                target_folder=relative_path,
            )
            if nur_index:
                # schreibt nichts in die Datei, meldet aber alle Angaben (auch Notiz, Frist, Standort)
                self._write_pdf_metadata(new_path, new_path.name, self.selected_pdf_keywords, metadata)
            timer.step("index")

            # Status
            training_count = self.classifier.get_training_count()
            self.training_label.setText(tr("Gelernt: {training_count}").format(training_count=training_count))

            meta_info = tr(" + {anzahl} Metadaten").format(anzahl=len(metadata)) if metadata else ""
            rename_info = f" (umbenannt)" if name_changed else ""
            self.statusbar.showMessage(
                tr("Verschoben nach '{relative_path}'{rename_info}{meta_info}").format(relative_path=relative_path, rename_info=rename_info, meta_info=meta_info), 3000
            )

            # UI aktualisieren
            self.config.add_to_last_used(folder_path)
            if not self._remove_pdf_widget_and_select_next(pdf_path):
                self.detail_panel.clear()
            if self._korr_aktiv:
                self._korr_auswahl_leeren()  # Dokument aus dem Reiter "Korrespondenten" ist abgelegt
            timer.step("ui")
            self._refresh_after_move(folder_path, pdf_path.parent)
            timer.step("tree")
            # Phase 20: Korrespondenten aus Historie in Verwaltungstabelle sammeln
            self._auto_collect_korrespondenten()
            timer.step("korrespondenten")
            timer.done()

        except Exception as e:
            if created_dirs:
                from src.core import neuer_ordner
                neuer_ordner.leere_wegraeumen(created_dirs)
                self._invalidate_folder_caches()
            if not self._kopie_bei_sperre(e, pdf_path, folder_path):
                QMessageBox.critical(self, tr("Fehler"), tr("Verschieben fehlgeschlagen:\n{e}").format(e=e))

    def move_pdf_to_folder_and_learn(self, pdf_path: Path, folder_path: Path):
        """Verschiebt eine PDF und lernt aus der Entscheidung."""
        # Issue #245: Gibt es den Inhalt im Ziel oder im Archiv schon?
        if not self._doppelte_vor_ablage([pdf_path], folder_path):
            return
        # Relativen Pfad für die Baumansicht berechnen
        relative_path = self.folder_tree.get_relative_path(folder_path)

        reply = QMessageBox.question(
            self,
            tr("PDF verschieben"),
            tr("PDF '{name}' nach '{relative_path}' verschieben?").format(name=pdf_path.name, relative_path=relative_path),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                # Datei verschieben
                new_path = self.file_manager.move_file(pdf_path, folder_path)

                # Cache-Eintrag migrieren (behält LLM-Vorschläge bei)
                self.pdf_cache.migrate_cache_entry(pdf_path, new_path)

                # Undo-Eintrag erstellen
                self._push_undo({
                    "type": "move",
                    "moves": [(pdf_path, new_path)],
                    "description": f"{pdf_path.name} → {relative_path}",
                })

                # Aus der Entscheidung lernen (mit relativem Pfad)
                if self.selected_pdf_text:
                    self.classifier.learn(
                        pdf_path=pdf_path,
                        target_folder=folder_path,
                        extracted_text=self.selected_pdf_text,
                        keywords=self.selected_pdf_keywords,
                        relative_path=relative_path,  # NEU: Relativer Pfad
                    )
                    training_count = self.classifier.get_training_count()
                    self.training_label.setText(tr("Gelernt: {training_count}").format(training_count=training_count))
                    self.statusbar.showMessage(
                        tr(
                            "Verschoben nach '{relative_path}' und gelernt! "
                            "({training_count} Trainingsbeispiele)"
                        ).format(relative_path=relative_path, training_count=training_count), 3000
                    )
                else:
                    self.statusbar.showMessage(tr("Verschoben nach: {relative_path}").format(relative_path=relative_path), 3000)

                # Volltext-Suchindex befüllen (Phase 17)
                self.db.update_pdf_path(
                    old_path=str(pdf_path),
                    new_path=str(new_path),
                    new_filename=new_path.name,
                    extracted_text=self.selected_pdf_text or "",
                    keywords=", ".join(self.selected_pdf_keywords) if self.selected_pdf_keywords else "",
                    target_folder=relative_path,
                )

                # Zuletzt verwendet aktualisieren
                self.config.add_to_last_used(folder_path)

                # Nur das verschobene PDF-Widget entfernen (NICHT refresh_view!)
                self._remove_pdf_widget_and_select_next(pdf_path)

                # Ordneransicht aktualisieren (um PDF-Zähler zu aktualisieren)
                self._refresh_after_move(folder_path, pdf_path.parent)

                # Phase 20: Korrespondenten aus Historie sammeln
                self._auto_collect_korrespondenten()

            except Exception as e:
                if not self._kopie_bei_sperre(e, pdf_path, folder_path):
                    QMessageBox.critical(self, tr("Fehler"), tr("Verschieben fehlgeschlagen:\n{e}").format(e=e))

    def move_multiple_pdfs_to_folder(self, pdf_paths: list[Path], folder_path: Path,
                                     auswahl_behalten: bool = False):
        """Verschiebt mehrere PDFs in einen Zielordner - jede mit ihrem Namen (Issue #218).

        ``auswahl_behalten`` (Vorschlag aus dem Chat, Baustein 2): die Auswahl und
        ihre Ordnervorschlaege bleiben, solange die ausgewaehlte PDF nicht selbst
        verschoben wurde.
        """
        self.stapel_verschieben(pdf_paths, folder_path, auswahl_behalten=auswahl_behalten)

    def on_pdf_double_clicked(self, pdf_path: Path):
        """Doppelklick auf ein Thumbnail: PDF öffnen (Vorschau oder extern)."""
        self.open_pdf(pdf_path)

    def _write_pdf_metadata(
        self,
        pdf_path: Path,
        new_name: str,
        keywords: list[str] = None,
        dialog_metadata: dict = None,
    ):
        """Schreibt Metadaten in die PDF-Datei (XMP + Info Dictionary)."""
        geschrieben = gemeldet = False
        try:
            from src.core.metadata_choices import clean_category
            from src.core.pdf_metadata import PDFMetadata, ist_pdf, write_metadata

            if not ist_pdf(pdf_path) and not ist_xrechnung(pdf_path):
                return  # Word/Excel/Bilder: keine XMP-Metadaten (XRechnung-XML: Suchindex, Issue #617)

            metadata = PDFMetadata()

            # Titel aus neuem Dateinamen (ohne .pdf)
            metadata.title = Path(new_name).stem.replace("_", " ").replace("-", " ")

            # Keywords aus Analyse
            if keywords:
                metadata.keywords = ", ".join(keywords)
                # Erste Kategorie als Subject (falls nicht aus Dialog)
                if not (dialog_metadata and dialog_metadata.get("subject")):
                    metadata.subject = keywords[0].capitalize()

            # Felder aus dem Dialog (LLM-Vorschläge, ggf. vom User editiert)
            if dialog_metadata:
                if dialog_metadata.get("subject"):
                    metadata.subject = dialog_metadata["subject"]
                if dialog_metadata.get("buchungsdatum"):
                    metadata.buchungsdatum = dialog_metadata["buchungsdatum"]
                if dialog_metadata.get("korrespondent"):
                    metadata.korrespondent = dialog_metadata["korrespondent"]
                if dialog_metadata.get("betrag_netto"):
                    metadata.betrag_netto = dialog_metadata["betrag_netto"]
                if dialog_metadata.get("betrag_brutto"):
                    metadata.betrag_brutto = dialog_metadata["betrag_brutto"]
                if dialog_metadata.get("iban"):
                    metadata.iban = dialog_metadata["iban"]
                if dialog_metadata.get("einheit"):
                    metadata.einheit = dialog_metadata["einheit"]
                if dialog_metadata.get("waehrung"):
                    metadata.waehrung = dialog_metadata["waehrung"]
                if dialog_metadata.get("mwst_satz"):
                    metadata.mwst_satz = dialog_metadata["mwst_satz"]
                if dialog_metadata.get("steuerjahr"):
                    metadata.steuerjahr = dialog_metadata["steuerjahr"]
                if dialog_metadata.get("steuerlich_absetzbar"):  # Issue #511
                    metadata.steuerlich_absetzbar = dialog_metadata["steuerlich_absetzbar"]
                if dialog_metadata.get("description"):
                    metadata.description = dialog_metadata["description"]
                if "schlagwoerter" in dialog_metadata:
                    # Issue #231: nur wer das Feld mitgibt, aendert die Schlagwoerter ("" = entfernen);
                    # sonst bleiben die der Datei (write_metadata)
                    metadata.schlagwoerter = schlagwort_regeln.als_text(
                        schlagwort_regeln.aus_eingabe(dialog_metadata["schlagwoerter"]))
                if "notiz" in dialog_metadata:
                    # Issue #298: wie die Schlagwoerter - "" entfernt die Notiz, ohne Schluessel bleibt sie
                    metadata.notiz = str(dialog_metadata["notiz"] or "").strip()
                # Issue #393: Frist und ihr Text ebenso - "" entfernt, ohne Schluessel bleibt, was in der Datei steht
                if "frist" in dialog_metadata:
                    metadata.frist = str(dialog_metadata["frist"] or "").strip()
                if "frist_text" in dialog_metadata:
                    metadata.frist_text = str(dialog_metadata["frist_text"] or "").strip()
                if "wiedervorlage" in dialog_metadata:
                    metadata.wiedervorlage = dialog_metadata["wiedervorlage"]
                    metadata.wiedervorlage_notiz = dialog_metadata.get("wiedervorlage_notiz", "")
                # Issue #593: Standort des Papier-Originals ebenso
                if "standort" in dialog_metadata:
                    metadata.standort = " ".join(str(dialog_metadata["standort"] or "").split())

            # Eine Kategorie, keine abgeschriebene KI-Auswahlliste - auch fuer den Suchindex
            metadata.subject = clean_category(metadata.subject) or None

            if metadata.has_any_data():
                success = write_metadata(pdf_path, metadata)
                geschrieben = bool(success)
                if success:
                    # Erst der Index, dann die Ausgabe: ein Konsolenfehler beim Drucken
                    # (Zeichensatz) darf die Index-Meldung nicht verhindern
                    self._metadaten_an_index(pdf_path, metadata)
                    print(f"Metadaten in {pdf_path.name} geschrieben: {metadata.to_dict()}")
                else:
                    self._metadaten_fehler_melden(pdf_path)
                    gemeldet = True
                    print(f"Metadaten konnten nicht in {pdf_path.name} geschrieben werden")

        except ImportError:
            pass  # pikepdf nicht installiert - kein Fehler
        except Exception as e:
            if not geschrieben and not gemeldet:  # ein Fehler erst bei der Konsolenausgabe zaehlt nicht
                self._metadaten_fehler_melden(pdf_path)
            print(f"Fehler beim Schreiben der PDF-Metadaten: {e}")

    def _metadaten_fehler_melden(self, pdf_path: Path) -> None:
        """Issue #414: Die Datei ist abgelegt, aber ohne Titel, Datum usw. in der PDF - das sagen,
        mit Grund. Laeuft auch im Schreib-Thread; die Anzeige uebernimmt der GUI-Thread."""
        from src.core.pdf_lesbarkeit import pruefen

        fehler = pruefen(pdf_path)
        grund = fehler.grund() if fehler else tr("die Datei ist geöffnet oder schreibgeschützt")
        try:
            self._metadaten_nicht_geschrieben.emit(pdf_path.name, grund)
        except RuntimeError:
            pass  # Fenster bereits geschlossen

    def _on_metadaten_nicht_geschrieben(self, name: str, grund: str) -> None:
        text = tr("„{name}“: Titel, Datum und übrige Angaben konnten nicht am Dokument notiert "
                  "werden – {grund}.").format(name=name, grund=grund)
        self.statusbar.showMessage(text, 10000)
        label = self.metadaten_hinweis_label
        kurz = name if len(name) <= 40 else name[:39] + "…"
        label.setText(tr("Metadaten fehlen in „{name}“").format(name=kurz))
        label.setToolTip(text + "\n\n" + tr("Anklicken blendet den Hinweis aus."))
        label.show()
        self._metadaten_hinweis_timer.start()

    def _metadaten_an_index(self, pdf_path: Path, metadata) -> None:
        """Nach dem Schreiben in die PDF: Inhalt neu lesen lassen und die PDFSM-Metadaten (Vorrang)
        in den Suchindex melden - beides ueber die Warteschlange, nie im GUI-Thread (Phase 5)."""
        try:
            index_melden("datei_geaendert", str(pdf_path))
            felder = {
                "korrespondent": metadata.korrespondent,
                "kategorie": metadata.subject,
                "steuerjahr": metadata.steuerjahr,
                "betrag": metadata.betrag_brutto or metadata.betrag,
                "buchungsdatum": metadata.buchungsdatum,
                "zusammenfassung": metadata.description,
                "schlagwoerter": metadata.keywords,
                "notiz": metadata.notiz,
                "frist": metadata.frist,
                "frist_text": metadata.frist_text,
                "wiedervorlage": metadata.wiedervorlage,
                "wiedervorlage_notiz": metadata.wiedervorlage_notiz,
                "standort": metadata.standort,  # Issue #593
            }
            # Geleerte Schlagwoerter (Issue #231), eine entfernte Notiz (Issue #298) und eine
            # entfernte Frist (Issue #393) muessen auch im Index verschwinden
            geleert = {k for k in ("frist", "frist_text", "standort", "wiedervorlage",
                                  "wiedervorlage_notiz") if getattr(metadata, k) == ""}
            if metadata.schlagwoerter is not None and not metadata.keywords:
                geleert.add("schlagwoerter")
            if metadata.notiz is not None and not metadata.notiz:
                geleert.add("notiz")
            self.db.set_document_metadata(
                str(pdf_path), {k: v for k, v in felder.items() if v or k in geleert},
                sofort=False)
        except Exception as e:  # noqa: BLE001 - der Index ist Zusatz, nie Blocker
            print(f"Suchindex: Metadaten nicht gemeldet: {e}")

    @staticmethod
    def _mit_schlagwort_feld(metadata: dict) -> dict:
        """Metadaten des Detail-Panels fuer "in der PDF speichern": Das Panel zeigt die Schlagwoerter
        und die Notiz dieser Datei, ein leeres Feld heisst deshalb "entfernen" (Issues #231, #298)."""
        return {**(metadata or {}), "schlagwoerter": (metadata or {}).get("schlagwoerter", ""),
                "notiz": (metadata or {}).get("notiz", "")}

    @staticmethod
    def _NUR_PDF_NOTIZ() -> str:
        return tr("Notiz nicht gespeichert: Das geht nur bei PDFs und XRechnungen - die Datei erst in PDF umwandeln")

    def _on_notiz_speichern(self, pdf_path: Path, notiz: str):
        """Issue #382: Nur die Notiz in PDF und Suchindex schreiben ("" entfernt sie).

        Die uebrigen Felder des Panels bleiben ungespeichert, bis der Nutzer "Metadaten speichern"
        klickt oder die Datei verschiebt. Kein Neueinlesen der Datei anstossen: das hielte sie unter
        Windows offen, und ein gleich folgendes Speichern oder Verschieben schluege fehl.
        """
        from src.core.pdf_metadata import PDFMetadata, ist_pdf, write_metadata

        pdf_path = Path(pdf_path)
        if not existiert(pdf_path):
            return  # schon verschoben/geloescht (dann schreibt das Verschieben sie)
        if not ist_pdf(pdf_path) and not ist_xrechnung(pdf_path):
            # Issue #617: nicht still verlieren - Word, Excel und Bilder tragen keine Notiz
            if (notiz or "").strip():
                self.statusbar.showMessage(self._NUR_PDF_NOTIZ(), 8000)
            return
        self._wait_for_metadata_writes([pdf_path])
        if not write_metadata(pdf_path, PDFMetadata(notiz=notiz)):
            self.statusbar.showMessage(tr("Notiz konnte nicht gespeichert werden"), 4000)
            return
        self.db.set_document_metadata(str(pdf_path), {"notiz": notiz}, sofort=False)
        self.detail_panel.notiz_gespeichert(pdf_path, notiz)
        self.statusbar.showMessage(tr("Notiz gespeichert"), 2000)

    def _on_frist_in_kalender(self, termin: dict):
        """Issue #393: Termin zur Frist als .ics-Datei schreiben und mit dem Kalenderprogramm oeffnen.

        Das Programm selbst traegt nichts in einen Kalender ein und merkt sich keinen Termin:
        Das Kalenderprogramm des Rechners zeigt den Termin, der Nutzer bestaetigt ihn dort.
        """
        from src.core import fristen
        from src.utils.platform_paths import open_with_default_app

        try:
            datei = fristen.ics_datei(termin["frist"], termin.get("titel", ""), termin.get("beschreibung", ""),
                                      termin.get("kennung", ""))
            open_with_default_app(datei)
        except Exception as e:  # noqa: BLE001 - kein Kalenderprogramm, Temp-Ordner nicht beschreibbar
            print(f"Frist: Kalendertermin nicht geoeffnet: {e}")
            self.statusbar.showMessage(
                tr("Der Kalendertermin konnte nicht geöffnet werden – ist ein Kalenderprogramm "
                   "für .ics-Dateien eingerichtet?"), 8000)
            return
        self.statusbar.showMessage(
            tr("Termin „{titel}“ am {tag} an das Kalenderprogramm übergeben").format(
                titel=termin.get("titel", ""), tag=fristen.anzeige(termin["frist"])), 6000)

    def _termin_speichern_unter(self, termin: dict):
        """Issue #540: Termin als .ics-Datei an einen selbst gewaehlten Ort speichern."""
        from src.core import fristen

        tag = fristen.als_datum(termin.get("frist"))
        if tag is None:
            return
        vorschlag = fristen.ics_dateiname(tag.isoformat(), termin.get("titel", ""))
        pfad, _ = QFileDialog.getSaveFileName(
            self, tr("Termin speichern"), str(Path.home() / vorschlag), tr("Kalendertermin (*.ics)"))
        if not pfad:
            return
        ziel = Path(pfad)
        if ziel.suffix.lower() != ".ics":
            ziel = ziel.with_name(ziel.name + ".ics")
        try:
            inhalt = fristen.ics_inhalt(tag.isoformat(), termin.get("titel", ""), termin.get("beschreibung", ""),
                                        termin.get("kennung", ""))
            ziel.write_bytes(inhalt.encode("utf-8"))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, tr("Fehler"), tr("Der Termin konnte nicht gespeichert werden:\n{e}").format(e=e))
            return
        self.statusbar.showMessage(tr("Termin gespeichert: {pfad}").format(pfad=ziel), 5000)

    def _on_save_metadata_in_place(self):
        """Speichert Metadaten aus dem Detail-Panel in die PDF, ohne sie zu verschieben."""
        pdf_path = self.detail_panel.get_current_pdf()
        if not pdf_path or not existiert(pdf_path):
            self.statusbar.showMessage(tr("Keine PDF ausgewählt"), 2000)
            return
        if ist_office_datei(pdf_path) and not ist_xrechnung(pdf_path):  # XRechnung: Suchindex (Issue #617)
            self.statusbar.showMessage(tr("Metadaten lassen sich nur in PDFs speichern - erst in PDF umwandeln"), 4000)
            return

        metadata = self.detail_panel.mit_frist_leerung(self.detail_panel.get_metadata())
        if not metadata and not (self.detail_panel.hat_gespeicherte_schlagwoerter()
                                 or self.detail_panel.hat_gespeicherte_notiz()):
            self.statusbar.showMessage(tr("Keine Metadaten eingegeben"), 2000)
            return

        self._write_pdf_metadata(
            pdf_path,
            pdf_path.name,
            self.selected_pdf_keywords,
            self._mit_schlagwort_feld(metadata),
        )

        # Korrespondent-Zuordnung lernen
        if metadata.get("korrespondent"):
            self.db.learn_korrespondent_metadata(metadata["korrespondent"], metadata)

        self.detail_panel.mark_metadata_saved()
        self.statusbar.showMessage(
            tr("Metadaten in '{name}' gespeichert").format(name=pdf_path.name), 3000
        )

    def _on_rename_and_save_metadata(self):
        """Benennt die PDF um (Dateiname aus Detail-Panel) und speichert Metadaten in-place.

        Bei Mehrfachauswahl gilt es fuer alle markierten PDFs (Issue #218).
        """
        pdf_path = self.detail_panel.get_current_pdf()
        if len(self.selected_pdfs) > 1 and pdf_path in self.selected_pdfs:
            self.stapel_umbenennen_speichern(list(self.selected_pdfs))
            return
        if not pdf_path or not existiert(pdf_path):
            self.statusbar.showMessage(tr("Keine PDF ausgewählt"), 2000)
            return
        if ist_office_datei(pdf_path) and not ist_xrechnung(pdf_path):  # XRechnung: Suchindex (Issue #617)
            self.statusbar.showMessage(tr("Metadaten lassen sich nur in PDFs speichern - erst in PDF umwandeln"), 4000)
            return

        new_name = self.detail_panel.get_new_name()
        metadata = self.detail_panel.mit_frist_leerung(self.detail_panel.get_metadata())

        if not new_name:
            self.statusbar.showMessage(tr("Kein Dateiname eingegeben"), 2000)
            return
        if ist_xrechnung(pdf_path):
            new_name = endung_tauschen(new_name, pdf_path.suffix.lower())  # Issue #617: .xml bleibt

        name_changed = new_name != pdf_path.name

        try:
            if name_changed:
                new_path = self.file_manager.rename_file(pdf_path, new_name)
                self.pdf_cache.migrate_cache_entry(pdf_path, new_path)
                # Undo-Eintrag
                self._push_undo({
                    "type": "rename",
                    "old_path": pdf_path,
                    "new_path": new_path,
                    "description": f"{pdf_path.name} → {new_name}",
                })
                # Umbenennung lernen
                if self.selected_pdf_keywords:
                    self.db.add_rename_entry(
                        original_filename=pdf_path.name,
                        new_filename=new_path.name,
                        extracted_text=self.selected_pdf_text,
                        keywords=self.selected_pdf_keywords,
                        detected_date=None,
                    )
                self.selected_pdf = new_path
                self.detail_panel._current_pdf = new_path
                self.detail_panel.header_setzen(new_path)
            else:
                new_path = pdf_path

            if (metadata or self.detail_panel.hat_gespeicherte_schlagwoerter()
                    or self.detail_panel.hat_gespeicherte_notiz()):
                self._write_pdf_metadata(new_path, new_path.name, self.selected_pdf_keywords,
                                         self._mit_schlagwort_feld(metadata))
                if metadata.get("korrespondent"):
                    self.db.learn_korrespondent_metadata(metadata["korrespondent"], metadata)

            self.detail_panel.mark_metadata_saved()

            rename_info = tr(" und umbenannt zu '{new_name}'").format(new_name=new_name) if name_changed else ""
            self.statusbar.showMessage(
                tr("Metadaten in '{name}' gespeichert{rename_info}").format(name=new_path.name, rename_info=rename_info), 3000
            )

            # Thumbnail-Widget aktualisieren falls umbenannt
            if name_changed:
                for widget in self.pdf_widgets:
                    if widget.pdf_path == pdf_path:
                        widget.pdf_path = new_path
                        widget.update_name_display()
                        break

        except Exception as e:
            QMessageBox.warning(self, tr("Fehler"), tr("Umbenennen/Speichern fehlgeschlagen:\n{e}").format(e=e))

    def _rename_selected_pdf(self):
        """F2-Shortcut: Öffnet den Umbenennungsdialog für die ausgewählte PDF."""
        if self.selected_pdf and existiert(self.selected_pdf):
            self.on_pdf_rename(self.selected_pdf)
        else:
            self.statusbar.showMessage(tr("Keine PDF ausgewählt zum Umbenennen"), 2000)

    def on_pdf_rename(self, pdf_path: Path):
        """Wird aufgerufen wenn eine PDF umbenannt werden soll."""
        if ist_office_datei(pdf_path):
            self.statusbar.showMessage(
                tr("Word-, Excel-, Bild- und XML-Dateien werden beim Verschieben umbenannt "
                   "(Namensfeld in der Mitte)"), 4000)
            return
        from src.core.pdf_cache import get_pdf_cache

        # Prüfe ob gecachte LLM-Vorschläge vorhanden sind
        pdf_cache = get_pdf_cache()
        cached_llm = pdf_cache.get_llm_suggestions(pdf_path)

        if cached_llm:
            self.statusbar.showMessage(tr("Verwende gecachte KI-Vorschläge..."))
        else:
            self.statusbar.showMessage(tr("Analysiere PDF für Umbenennung..."))
        QApplication.processEvents()

        # PDF analysieren falls noch nicht geschehen
        extracted_text = None
        keywords = None
        dates = None

        # Erst aus Cache versuchen
        cached_result = pdf_cache.get(pdf_path)
        if cached_result:
            extracted_text = cached_result.extracted_text
            keywords = cached_result.keywords
            dates = cached_result.dates
        elif pdf_path == self.selected_pdf:
            # Bereits analysiert (lokale Variablen)
            extracted_text = self.selected_pdf_text
            keywords = self.selected_pdf_keywords
            dates = self.selected_pdf_dates
        else:
            # Neu analysieren
            try:
                from src.core.pdf_analyzer import PDFAnalyzer
                with PDFAnalyzer(pdf_path) as analyzer:
                    extracted_text = analyzer.extract_text()
                    keywords = analyzer.extract_keywords()
                    dates = analyzer.extract_dates()
            except Exception as e:
                print(f"Fehler bei PDF-Analyse: {e}")

        # Gelernte Muster aus Datenbank holen
        learned_patterns = []
        if keywords:
            rename_history = self.db.get_rename_suggestions_by_keywords(keywords, limit=3)
            for entry in rename_history:
                learned_patterns.append(RenameSuggestion(
                    name=entry.new_filename,
                    reason=f"Gelernt: ähnlich zu {entry.original_filename}",
                    confidence=0.7
                ))

        # Vorschläge generieren (lokal)
        suggestions = generate_rename_suggestions(
            pdf_path=pdf_path,
            extracted_text=extracted_text,
            keywords=keywords,
            dates=dates,
            learned_patterns=learned_patterns if learned_patterns else None
        )

        # Datum als String für Dialog und LLM
        detected_date_str = None
        if dates and len(dates) > 0:
            first_date = dates[0]
            if hasattr(first_date, 'strftime'):
                detected_date_str = first_date.strftime("%Y-%m-%d")
            else:
                detected_date_str = str(first_date)

        # Gecachte LLM-Vorschläge verwenden wenn vorhanden
        if cached_llm:
            for llm_s in cached_llm:
                suggestions.insert(0, RenameSuggestion(
                    name=llm_s.filename,
                    reason="KI (gecacht): Vorschlag",
                    confidence=llm_s.confidence,
                    metadata=getattr(llm_s, 'metadata', None),
                ))
        # Sonst: LLM-Vorschlag live holen wenn verfügbar
        elif self.hybrid_classifier.is_llm_available():
            self.statusbar.showMessage(tr("Frage KI nach Vorschlag..."))
            QApplication.processEvents()
            try:
                # Datei-Änderungsdatum als Fallback (Scandatum)
                from datetime import datetime
                file_mtime = pdf_path.stat().st_mtime
                file_date = datetime.fromtimestamp(file_mtime).strftime("%Y-%m-%d")

                llm_suggestions = self.hybrid_classifier.suggest_filename(
                    text=extracted_text or "",
                    current_filename=pdf_path.name,
                    keywords=keywords,
                    detected_date=detected_date_str,
                    use_llm=True,
                    file_date=file_date,
                    source_folder=source_folder_hint(pdf_path),
                )

                # LLM-Vorschläge zu den Suggestions hinzufügen
                for llm_s in llm_suggestions:
                    if llm_s.source == "llm":
                        suggestions.insert(0, RenameSuggestion(
                            name=llm_s.filename,
                            reason=f"KI: {llm_s.reason}",
                            confidence=llm_s.confidence,
                            metadata=llm_s.metadata,
                        ))
            except Exception as e:
                print(f"Fehler bei LLM-Vorschlag: {e}")

        # Issue #597: erkannter Kontoauszug nach oben, wenn der Schalter an ist (auch mit Vorschlag aus dem Cache)
        ki_metadaten = next((s.metadata for s in suggestions if s.metadata), None)
        auszug_name = kontoauszug.dateiname(extracted_text, (ki_metadaten or {}).get("korrespondent"))
        if auszug_name:
            suggestions.insert(0, RenameSuggestion(
                name=auszug_name, reason=kontoauszug.GRUND, confidence=0.95, metadata=ki_metadaten))

        # Dialog anzeigen
        dialog = RenameDialog(
            pdf_path=pdf_path,
            suggestions=suggestions,
            extracted_text=extracted_text,
            keywords=keywords,
            detected_date=detected_date_str,
            parent=self
        )

        if dialog.exec() == RenameDialog.DialogCode.Accepted:
            new_name = dialog.get_new_name()
            dialog_metadata = dialog.get_metadata()
            if new_name:
                try:
                    # Datei umbenennen
                    new_path = self.file_manager.rename_file(pdf_path, new_name)

                    # Cache-Eintrag migrieren (behält LLM-Vorschläge bei)
                    self.pdf_cache.migrate_cache_entry(pdf_path, new_path)

                    # Gewählten LLM-Vorschlag für neuen Pfad im Cache speichern
                    from src.core.pdf_cache import LLMSuggestion as CacheLLMSuggestion
                    chosen_conf = 0.85
                    for s in suggestions:
                        if (s.name or '').replace('.pdf', '') == new_name and "KI" in (s.reason or ''):
                            chosen_conf = s.confidence
                            break
                    self.pdf_cache.update_llm_suggestions(new_path, [CacheLLMSuggestion(
                        filename=new_path.name,
                        confidence=chosen_conf,
                        source="llm",
                        metadata=dialog_metadata,
                    )])
                    if self.detail_panel._current_pdf == pdf_path:
                        self.detail_panel._current_pdf = new_path
                        self.detail_panel.header_setzen(new_path)

                    # Metadaten in PDF schreiben (Phase 16)
                    self._write_pdf_metadata(new_path, new_name, keywords, dialog_metadata)

                    # Korrespondent-Metadaten lernen (für künftige Dokumente)
                    if dialog_metadata and dialog_metadata.get("korrespondent"):
                        self.db.learn_korrespondent_metadata(
                            dialog_metadata["korrespondent"], dialog_metadata
                        )

                    # Aus der Umbenennung lernen
                    detected_date = None
                    if dates and len(dates) > 0:
                        try:
                            first_date = dates[0]
                            if hasattr(first_date, 'strftime'):
                                detected_date = first_date.strftime("%Y-%m-%d")
                            else:
                                detected_date = str(first_date)
                        except Exception:
                            pass

                    self.db.add_rename_entry(
                        original_filename=pdf_path.name,
                        new_filename=new_path.name,
                        extracted_text=extracted_text,
                        keywords=keywords,
                        detected_date=detected_date,
                    )

                    # Undo-Eintrag für Umbenennung
                    self._push_undo({
                        "type": "rename",
                        "old_path": pdf_path,
                        "new_path": new_path,
                        "description": tr("Umbenennung: {name} → {name2}").format(name=pdf_path.name, name2=new_path.name),
                    })

                    meta_info = ""
                    if dialog_metadata:
                        meta_info = tr(" + {anzahl} Metadaten").format(anzahl=len(dialog_metadata))
                    self.statusbar.showMessage(
                        tr("Umbenannt zu: {name} (gelernt{meta_info})").format(name=new_path.name, meta_info=meta_info), 3000
                    )
                    # Widget-Namen aktualisieren statt vollständigem Refresh
                    self._update_pdf_widget_path(pdf_path, new_path)

                except Exception as e:
                    QMessageBox.critical(self, tr("Fehler"), tr("Umbenennung fehlgeschlagen:\n{e}").format(e=e))

    def on_pdf_delete(self, pdf_path: Path):
        """Wird aufgerufen wenn eine PDF gelöscht werden soll."""
        if self._auswahl_loeschen_statt(pdf_path):
            return
        self._datei_loeschen(pdf_path, tr("PDF löschen"), tr("diese PDF"), self.remove_pdf_widget)

    def _auswahl_loeschen_statt(self, pfad: Path) -> bool:
        """Gehoert die Kachel zur Mehrfachauswahl, loescht "Löschen" im Kontextmenue alle
        markierten wie Entf (Issue #353; vorher nur die angeklickte). True, wenn erledigt."""
        if len(self.selected_pdfs) < 2 or pfad not in self.selected_pdfs:
            return False
        pfade = [p for p in self.selected_pdfs if self._pdf_widget_for(p) is not None]
        if len(pfade) < 2:
            return False
        self._dateien_loeschen(pfade)
        return True

    def _datei_loeschen(self, pdf_path: Path, titel: str, objekt: str, widget_entfernen):
        """Rueckfrage, Loeschen und Kachel entfernen - gemeinsam fuer PDFs und Office-Dateien.

        Verschiebt in den Papierkorb (Issue #124), mit Undo-Eintrag; ohne
        Papierkorb nur nach ausdruecklicher Rueckfrage endgueltig.
        """
        reply = QMessageBox.question(
            self,
            titel,
            tr("Möchten Sie {objekt} in den Papierkorb verschieben?\n\n{name}").format(objekt=objekt, name=pdf_path.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                try:
                    papierkorb = self.file_manager.delete_file(pdf_path)
                except PapierkorbNichtVerfuegbar:
                    antwort = QMessageBox.question(
                        self,
                        tr("Papierkorb nicht verfügbar"),
                        tr("Papierkorb nicht verfügbar – endgültig löschen?\n\n{name}").format(name=pdf_path.name),
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No,
                    )
                    if antwort != QMessageBox.StandardButton.Yes:
                        return
                    papierkorb = self.file_manager.delete_file(pdf_path, endgueltig=True)
                self.statusbar.showMessage(tr("Gelöscht: {name}").format(name=pdf_path.name), 3000)
                if papierkorb is not None:
                    self._push_undo({
                        "type": "delete",
                        "original": pdf_path,
                        "papierkorb": papierkorb,
                        "description": tr("Löschen: {name}").format(name=pdf_path.name),
                    })
                # Nur das gelöschte Widget entfernen
                widget_entfernen(pdf_path)
            except Exception as e:
                QMessageBox.critical(self, tr("Fehler"), tr("Löschen fehlgeschlagen:\n{e}").format(e=e))

    def auswahl_loeschen(self):
        """Entf: die markierte(n) Kachel(n) in den Papierkorb, wie "Löschen" im Kontextmenue (Issue #272)."""
        if self.left_tabs.currentIndex() != 0:
            return  # nur in der Kachelansicht "PDFs"
        if len(self.selected_pdfs) > 1:
            pfade = list(self.selected_pdfs)
        else:
            pfade = [self.selected_pdf] if self.selected_pdf else []
        pfade = [p for p in pfade if self._pdf_widget_for(p) is not None]
        if not pfade:
            self.statusbar.showMessage(tr("Keine Datei markiert"), 2000)
            return
        if len(pfade) > 1:
            self._dateien_loeschen(pfade)
        elif isinstance(self._pdf_widget_for(pfade[0]), OfficeThumbnailWidget):
            self.on_office_delete(pfade[0])
        else:
            self.on_pdf_delete(pfade[0])

    # So viele Namen nennt die Rueckfrage beim Loeschen mehrerer Dateien hoechstens
    LOESCHEN_NAMEN_MAX = 10

    def _namen_liste(self, pfade: list[Path]) -> str:
        namen = [p.name for p in pfade[:self.LOESCHEN_NAMEN_MAX]]
        if len(pfade) > len(namen):
            namen.append(tr("… und {anzahl} weitere").format(anzahl=len(pfade) - len(namen)))
        return "\n".join(namen)

    def _dateien_loeschen(self, pfade: list[Path]):
        """Mehrere markierte Dateien nach einer Rueckfrage in den Papierkorb (Issue #272).

        Alle stehen in einem Eintrag des Rueckgaengig-Stapels: ein Strg+Z holt sie zurueck.
        Dateien, fuer die der Papierkorb nicht geht, werden nur nach einer zweiten,
        ausdruecklichen Rueckfrage endgueltig geloescht (wie bei einer einzelnen Datei).
        """
        ja = QMessageBox.StandardButton.Yes
        nein = QMessageBox.StandardButton.No
        reply = QMessageBox.question(
            self,
            tr("Dateien löschen"),
            tr("Möchten Sie {anzahl} Dateien in den Papierkorb verschieben?\n\n{namen}").format(
                anzahl=len(pfade), namen=self._namen_liste(pfade)),
            ja | nein,
            nein,
        )
        if reply != ja:
            return

        eintraege: list[tuple[Path, Path]] = []
        entfernt: list[Path] = []
        ohne_papierkorb: list[Path] = []
        fehler: list[str] = []
        for pfad in pfade:
            try:
                papierkorb = self.file_manager.delete_file(pfad)
            except PapierkorbNichtVerfuegbar:
                ohne_papierkorb.append(pfad)
                continue
            except Exception as e:  # noqa: BLE001 - je Datei melden, die uebrigen trotzdem loeschen
                fehler.append(f"{pfad.name}: {e}")
                continue
            if papierkorb is not None:
                eintraege.append((pfad, papierkorb))
            entfernt.append(pfad)

        if ohne_papierkorb:
            antwort = QMessageBox.question(
                self,
                tr("Papierkorb nicht verfügbar"),
                tr("Papierkorb nicht verfügbar – {anzahl} Datei(en) endgültig löschen?\n\n{namen}").format(
                    anzahl=len(ohne_papierkorb), namen=self._namen_liste(ohne_papierkorb)),
                ja | nein,
                nein,
            )
            if antwort == ja:
                for pfad in ohne_papierkorb:
                    try:
                        self.file_manager.delete_file(pfad, endgueltig=True)
                    except Exception as e:  # noqa: BLE001
                        fehler.append(f"{pfad.name}: {e}")
                        continue
                    entfernt.append(pfad)

        for pfad in entfernt:
            if isinstance(self._pdf_widget_for(pfad), OfficeThumbnailWidget):
                self._remove_office_widget(pfad)
            else:
                self.remove_pdf_widget(pfad)
        if entfernt:
            self._clear_selection()  # Details und Vorschlaege der geloeschten Dateien leeren
            self.statusbar.showMessage(tr("Gelöscht: {anzahl} Dateien").format(anzahl=len(entfernt)), 3000)
        if eintraege:
            self._push_undo({
                "type": "wegraeumen",
                "eintraege": eintraege,
                "description": tr("Löschen: {anzahl} Dateien").format(anzahl=len(eintraege)),
            })
        if fehler:
            QMessageBox.critical(self, tr("Fehler"), tr("Löschen fehlgeschlagen:\n{e}").format(e="\n".join(fehler)))

    def on_pdf_move(self, pdf_path: Path):
        """Wird aufgerufen wenn eine PDF verschoben werden soll."""
        folder = QFileDialog.getExistingDirectory(
            self,
            tr("Zielordner auswählen"),
        )

        if folder and self._doppelte_vor_ablage([pdf_path], Path(folder)):  # Issue #245
            try:
                new_path = self.file_manager.move_file(pdf_path, folder)
                self.statusbar.showMessage(tr("Verschoben nach: {name}").format(name=new_path.parent.name), 3000)

                # Undo-Eintrag erstellen
                self._push_undo({
                    "type": "move",
                    "moves": [(pdf_path, new_path)],
                    "description": f"{pdf_path.name} → {new_path.parent.name}",
                })

                # Nur das verschobene PDF-Widget entfernen
                self._remove_pdf_widget_and_select_next(pdf_path)
                # Ordneransicht aktualisieren
                self._refresh_after_move(Path(folder), pdf_path.parent)
                # Phase 20: Korrespondenten aus Historie sammeln
                self._auto_collect_korrespondenten()
            except Exception as e:
                QMessageBox.critical(self, tr("Fehler"), tr("Verschieben fehlgeschlagen:\n{e}").format(e=e))

    def on_pdf_copy(self, pdf_path: Path):
        """Erstellt eine Kopie der PDF im selben Verzeichnis mit Suffix '_kopie'."""
        try:
            import shutil
            # Neuen Dateinamen erstellen: name_kopie.pdf
            new_name = pdf_path.stem + "_kopie" + pdf_path.suffix
            new_path = pdf_path.parent / new_name

            # Falls Datei bereits existiert, nummerieren
            counter = 2
            while existiert(new_path):
                new_name = f"{pdf_path.stem}_kopie_{counter}{pdf_path.suffix}"
                new_path = pdf_path.parent / new_name
                counter += 1

            # Datei kopieren
            shutil.copy2(pdf_path, new_path)
            index_melden("datei_aufnehmen", str(new_path))

            self.statusbar.showMessage(tr("Kopie erstellt: {new_name}").format(new_name=new_name), 3000)

            # PDF-Ansicht aktualisieren um neue Datei anzuzeigen
            self.load_pdfs()

        except Exception as e:
            QMessageBox.critical(self, tr("Fehler"), tr("Kopieren fehlgeschlagen:\n{e}").format(e=e))

    def on_pdf_split(self, pdf_path: Path):
        """Wird aufgerufen wenn eine PDF getrennt werden soll."""
        from src.gui.split_pdf_dialog import SplitPDFDialog

        if melden_falls_nicht_lesbar(self, tr("PDF trennen"), [pdf_path]):  # Issue #414
            return

        # Seitenanzahl ermitteln
        try:
            import fitz
            with fitz.open(str(pdf_path)) as doc:
                page_count = len(doc)
        except Exception as e:
            QMessageBox.critical(self, tr("Fehler"), tr("PDF konnte nicht geöffnet werden:\n{e}").format(e=e))
            return

        if page_count < 2:
            QMessageBox.information(
                self, tr("PDF trennen"),
                tr("'{name}' hat nur eine Seite und kann nicht getrennt werden.").format(name=pdf_path.name)
            )
            return

        dialog = SplitPDFDialog(pdf_path, page_count, parent=self)
        if dialog.exec() != SplitPDFDialog.DialogCode.Accepted:
            return

        pages = dialog.get_pages()
        target_folder = pdf_path.parent

        try:
            output_files = self.file_manager.split_pdf(pdf_path, target_folder, pages)
            n = len(output_files)
            if n == 1:  # Issue #347: kein "1 Datei(en)"
                erstellt = tr("PDF getrennt: 1 Datei erstellt")
            else:
                erstellt = tr("PDF getrennt: {n} Dateien erstellt").format(n=n)
            self.statusbar.showMessage(erstellt, 4000)
            if self.original_nach_trennen(pdf_path, output_files):  # Issue #187
                self.statusbar.showMessage(
                    erstellt + tr(", Original im Papierkorb (Strg+Z holt es zurück)"), 6000)
            self.load_pdfs()
        except Exception as e:
            QMessageBox.critical(self, tr("Fehler"), tr("PDF trennen fehlgeschlagen:\n{e}").format(e=e))

    def on_pdf_seiten(self, pdf_path: Path):
        """Kontextmenue "Seiten bearbeiten…": einzelne Seiten loeschen, umsortieren, drehen (Issue #280)."""
        seiten_bearbeiten.bearbeiten(self, pdf_path)

    def on_pdf_extern(self, pdf_path: Path):
        """Kontextmenue "PDF bearbeiten (LibreOffice)…": Inhalt einer Seite in LibreOffice Draw aendern (Issue #335)."""
        pdf_extern_gui.bearbeiten(self, pdf_path)

    def on_pdf_duplex(self):
        """Kontextmenue "Vorder- und Rückseiten zusammensetzen…" fuer zwei markierte PDFs (Issue #492)."""
        duplex_zusammensetzen.zusammensetzen(self)

    def on_pdf_merge(self):
        """Wird aufgerufen wenn ausgewählte PDFs zusammengefügt werden sollen."""
        pdfs_to_merge = [p for p in self.selected_pdfs if p.suffix.lower() == ".pdf"]
        if len(pdfs_to_merge) < 2:
            QMessageBox.information(
                self, tr("PDFs zusammenfügen"),
                tr("Bitte mindestens 2 PDFs mit Ctrl+Klick auswählen.")
            )
            return
        if melden_falls_nicht_lesbar(self, tr("PDFs zusammenfügen"), pdfs_to_merge):  # Issue #414
            return

        # Standard-Ausgabename vorschlagen
        first_stem = pdfs_to_merge[0].stem
        default_name = f"{first_stem}_zusammengefuegt.pdf"

        new_name, ok = QInputDialog.getText(
            self,
            tr("PDFs zusammenfügen"),
            tr("{anzahl} PDFs zusammenfügen.\n\nName der Zieldatei:").format(anzahl=len(pdfs_to_merge)),
            text=default_name,
        )

        if not ok or not new_name.strip():
            return

        new_name = new_name.strip()
        target_folder = pdfs_to_merge[0].parent

        try:
            merged_path = self.file_manager.merge_pdfs(pdfs_to_merge, target_folder, new_name)
            self.selected_pdfs = []
            self.datei_werkzeuge.aktualisieren()
            entfernt = self.originale_nach_zusammenfuegen(pdfs_to_merge, merged_path)
            self.load_pdfs()
            # Das neue PDF vor allen wartenden auswerten (wie beim Stapeln per Ziehen)
            self.pdf_cache.vorziehen(merged_path, mit_ki=bool(self.config.get("llm_precache_enabled", True)))
            # Erst nach dem Neuladen: load_pdfs schreibt selbst in die Statuszeile
            if entfernt:
                self.statusbar.showMessage(
                    tr(
                        "Zusammengefügt: {name}, {anzahl} Einzel-PDFs im Papierkorb (Strg+Z "
                        "holt sie zurück)"
                    ).format(name=merged_path.name, anzahl=len(entfernt)), 6000)
            else:
                self.statusbar.showMessage(tr("Zusammengefügt: {name}").format(name=merged_path.name), 4000)
        except Exception as e:
            QMessageBox.critical(self, tr("Fehler"), tr("Zusammenfügen fehlgeschlagen:\n{e}").format(e=e))

    # --- Stapeln: PDF auf PDF ziehen (wie PaperPort) ---

    # Sicherungen fuer "Stapeln rueckgaengig" werden so lange aufbewahrt
    STACK_BACKUP_DAYS = 30

    def _stack_backup_root(self) -> Path:
        from src.utils.platform_paths import get_app_data_dir
        return get_app_data_dir() / "stapel_sicherung"

    def _prune_stack_backups(self):
        """Loescht Stapel-Sicherungen, die aelter als STACK_BACKUP_DAYS sind."""
        import shutil
        root = self._stack_backup_root()
        if not ist_ordner(root):
            return
        cutoff = time.time() - self.STACK_BACKUP_DAYS * 86400
        for entry in root.iterdir():
            try:
                if entry.is_dir() and entry.stat().st_mtime < cutoff:
                    shutil.rmtree(entry)
            except OSError as e:
                logging.getLogger(f"pdf_sortier_meister.{__name__}").warning(
                    "Alte Stapel-Sicherung nicht entfernt: %s (%s)", entry, e
                )

    def on_pdf_stacked(self, sources: list, target: Path):
        """Legt die auf eine PDF gezogenen PDFs davor (wie Papier: oben liegt Seite 1) -
        ohne Rueckfrage, rueckgaengig mit Ctrl+Z."""
        from datetime import datetime
        sources = [Path(s) for s in sources if Path(s) != target]
        if not sources:
            return
        if melden_falls_nicht_lesbar(self, tr("Stapeln"), [*sources, target]):  # Issue #414
            return
        self._wait_for_metadata_writes([target, *sources])

        backup_dir = self._stack_backup_root() / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        try:
            backups = self.file_manager.stack_pdfs(target, sources, backup_dir)
        except Exception as e:
            QMessageBox.critical(self, tr("Fehler"), tr("Stapeln fehlgeschlagen:\n{e}").format(e=e))
            return
        self._prune_stack_backups()

        if len(sources) == 1:
            desc = tr("{name} vor {name2} gelegt").format(name=sources[0].name, name2=target.name)
        else:
            desc = tr("{anzahl} PDFs vor {name} gelegt").format(anzahl=len(sources), name=target.name)
        self._push_undo({"type": "stack", "backups": backups, "description": desc})

        # Inhalt der Ziel-PDF hat sich geaendert: Analyse neu, Vorschau neu
        self.pdf_cache.clear_for_pdf(target)
        for original, _ in backups[1:]:
            self.pdf_cache.clear_for_pdf(original)
            self.remove_pdf_widget(original)
        for widget in self.pdf_widgets:
            if widget.pdf_path == target:
                widget.load_thumbnail()
                widget.has_ai_suggestion = False  # der alte Vorschlag galt dem alten Inhalt
                break
        # Analyse und KI-Vorschlag des Stapels vor allen wartenden PDFs: sonst stuende er hinter
        # der ganzen Vorabfrage des Ordners und bekaeme lange (oder mit dem alten Text) nichts
        self.pdf_cache.vorziehen(target, mit_ki=bool(self.config.get("llm_precache_enabled", True)))
        # Stapel auswaehlen (ein Klick auf die schon gewaehlte PDF wuerde abwaehlen)
        if self.selected_pdf != target or self.selected_pdfs:
            self.on_pdf_clicked(target)
        self.statusbar.showMessage(tr("{desc} (Ctrl+Z macht es rückgängig)").format(desc=desc), 5000)

    def _undo_stack_pdfs(self, entry: dict):
        """Macht ein Stapeln rueckgaengig."""
        backups = entry["backups"]
        target = backups[0][0]
        reply = QMessageBox.question(
            self, tr("Rückgängig machen"),
            tr("Stapeln rückgängig machen?\n\n{description}").format(description=entry['description']),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            self.file_manager.restore_stack(backups)
        except Exception as e:
            QMessageBox.critical(
                self, tr("Fehler"), tr("Stapeln konnte nicht rückgängig gemacht werden:\n{e}").format(e=e)
            )
            return  # Eintrag bleibt: die Sicherung ist noch da, ein neuer Versuch ist moeglich
        self._undo_stack.pop()
        self._update_undo_ui()

        for original, _ in backups:
            self.pdf_cache.clear_for_pdf(original)
        self.statusbar.showMessage(tr("Rückgängig: {description}").format(description=entry['description']), 3000)
        self.load_pdfs()

    # --- Drehen und OCR neu (Issue #150) ---

    def _aktion_ziele(self, pdf_path: Path) -> list[Path]:
        """Gehoert die Kachel zur Mehrfachauswahl, gilt die Aktion fuer alle markierten PDFs."""
        if len(self.selected_pdfs) > 1 and pdf_path in self.selected_pdfs:
            ziele = list(self.selected_pdfs)
        else:
            ziele = [pdf_path]
        return [p for p in ziele if p.suffix.lower() == ".pdf"]  # Office-Dateien in der Auswahl auslassen

    def on_pdf_rotate(self, pdf_path: Path, grad: int):
        """Kontextmenue "Drehen": ganze PDF(s) verlustfrei drehen."""
        self._rotate_pdfs(self._aktion_ziele(pdf_path), grad)

    def on_bild_rotate(self, pfad: Path, grad: int):
        """Kontextmenue "Drehen" einer Bildkachel (Issue #252): das Bild bzw. alle markierten drehbaren Bilder."""
        if len(self.selected_pdfs) > 1 and pfad in self.selected_pdfs:
            ziele = [p for p in self.selected_pdfs if ist_drehbares_bild(p)]
        else:
            ziele = [pfad]
        self._rotate_pdfs(ziele, grad)

    def _rotate_pdfs(self, paths: list[Path], grad: int, undo: bool = True) -> list[Path]:
        """Dreht die PDFs (oder Bilder, Issue #252) um ``grad`` (im Uhrzeigersinn) und frischt Kachel, Vorschau und Index auf.

        Mit ``undo`` kommt ein Eintrag mit der Gegenrotation auf den
        Rueckgaengig-Stapel. Liefert die gedrehten Pfade.
        """
        gedreht: list[Path] = []
        fehler: list[str] = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for path in paths:
                try:
                    if ist_drehbares_bild(path):
                        bild_drehen(path, grad)
                    else:
                        rotate_pdf(path, grad)
                except DrehenNichtMoeglich as e:
                    fehler.append(f"{path.name}: {e}")
                    continue
                except PermissionError:
                    fehler.append(tr("{name}: Die Datei ist geöffnet oder gesperrt.").format(name=path.name))
                    continue
                except Exception as e:  # noqa: BLE001 - je Datei melden
                    fehler.append(f"{path.name}: {e}")
                    continue
                gedreht.append(path)
                self._pdf_inhalt_geaendert(path)
        finally:
            QApplication.restoreOverrideCursor()

        richtung = {90: tr("90° nach rechts"), -90: tr("90° nach links"), 270: tr("90° nach links"), 180: "180°"}[grad]
        wer = gedreht[0].name if len(gedreht) == 1 else f"{len(gedreht)} PDFs"
        if len(gedreht) > 1 and all(ist_drehbares_bild(p) for p in gedreht):
            wer = tr("{anzahl} Bilder").format(anzahl=len(gedreht))
        if gedreht and undo:
            self._push_undo({
                "type": "rotate",
                "paths": list(gedreht),
                "grad": grad,
                "description": f"{wer} {richtung} gedreht",
            })
            self.statusbar.showMessage(tr("{wer} {richtung} gedreht (Ctrl+Z macht es rückgängig)").format(wer=wer, richtung=richtung), 5000)
        if fehler:
            QMessageBox.warning(self, tr("Drehen"), tr("Nicht gedreht:\n\n{0}").format('\n'.join(fehler)))
        return gedreht

    def _undo_rotate(self, entry: dict):
        """Dreht die PDFs zurueck (Gegenrotation)."""
        self._undo_stack.pop()
        self._update_undo_ui()
        vorhanden = [p for p in entry["paths"] if existiert(p)]
        fehlen = len(entry["paths"]) - len(vorhanden)
        if vorhanden:
            self._rotate_pdfs(vorhanden, gegenrichtung(entry["grad"]), undo=False)
        text = tr("Rückgängig: {description}").format(description=entry['description'])
        if fehlen:
            text += tr(" ({fehlen} PDF(s) nicht mehr am alten Ort)").format(fehlen=fehlen)
        self.statusbar.showMessage(text, 5000)

    # --- Gerade ausrichten (Issue #165) ---

    def on_pdf_straighten(self, pdf_path: Path):
        """Kontextmenue "Drehen > Gerade ausrichten": schief gescannte Seiten gerade drehen."""
        self._straighten_pdfs(self._aktion_ziele(pdf_path))

    def _straighten_pdfs(self, paths: list[Path]) -> dict[Path, dict[int, float]]:
        """Misst die Seiten, richtet schiefe gerade aus und frischt Kachel, Vorschau und Index auf.

        Messen und Schreiben dauern je Seite nur Bruchteile einer Sekunde (wie
        beim Drehen ohne eigenen Thread). Ausgerichtete PDFs kommen mit ihren
        Seiten auf den Rueckgaengig-Stapel. Liefert ``{pfad: {seite: winkel}}``.
        """
        ausgerichtet: dict[Path, dict[int, float]] = {}
        schon_gerade = 0
        fehler: list[str] = []
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for path in paths:
                try:
                    winkel = gerade_ausrichten(path)
                except DrehenNichtMoeglich as e:
                    fehler.append(f"{path.name}: {e}")
                    continue
                except PermissionError:
                    fehler.append(tr("{name}: Die Datei ist geöffnet oder gesperrt.").format(name=path.name))
                    continue
                except Exception as e:  # noqa: BLE001 - je Datei melden
                    fehler.append(f"{path.name}: {e}")
                    continue
                if not winkel:
                    schon_gerade += 1
                    continue
                ausgerichtet[path] = winkel
                self._pdf_inhalt_geaendert(path)
        finally:
            QApplication.restoreOverrideCursor()

        if ausgerichtet:
            erste = next(iter(ausgerichtet))
            if len(ausgerichtet) == 1:
                wer = erste.name
                was = ", ".join(f"S. {s}: {f'{abs(w):.1f}'.replace('.', ',')}°"
                                for s, w in sorted(ausgerichtet[erste].items()))
            else:
                wer = f"{len(ausgerichtet)} PDFs"
                was = tr("{0} Seiten").format(sum((len(w) for w in ausgerichtet.values())))
            self._push_undo({
                "type": "gerade",
                "seiten": {p: sorted(w) for p, w in ausgerichtet.items()},
                "description": tr("{wer} gerade ausgerichtet").format(wer=wer),
            })
            text = tr("{wer} gerade ausgerichtet ({was})").format(wer=wer, was=was)
            if schon_gerade:
                text += tr(", {schon_gerade} PDF(s) waren schon gerade").format(schon_gerade=schon_gerade)
            self.statusbar.showMessage(tr("{text} – Ctrl+Z macht es rückgängig").format(text=text), 6000)
        elif not fehler:
            self.statusbar.showMessage(tr("Keine schief gescannte Seite gefunden – nichts geändert."), 5000)
        if fehler:
            QMessageBox.warning(self, tr("Gerade ausrichten"), tr("Nicht ausgerichtet:\n\n{0}").format('\n'.join(fehler)))
        return ausgerichtet

    def _undo_gerade(self, entry: dict):
        """Nimmt die Ausrichtung wieder heraus (die Seiten stehen danach wie vorher)."""
        self._undo_stack.pop()
        self._update_undo_ui()
        nicht = 0
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for path, seiten in entry["seiten"].items():
                path = Path(path)
                try:
                    ok = existiert(path) and bool(ausrichtung_zuruecknehmen(path, seiten))
                except Exception:  # noqa: BLE001 - je Datei zaehlen
                    ok = False
                if ok:
                    self._pdf_inhalt_geaendert(path)
                else:
                    nicht += 1
        finally:
            QApplication.restoreOverrideCursor()
        text = tr("Rückgängig: {description}").format(description=entry['description'])
        if nicht:
            text += tr(" ({nicht} PDF(s) nicht mehr möglich)").format(nicht=nicht)
        self.statusbar.showMessage(text, 5000)

    def _pdf_inhalt_geaendert(self, path: Path):
        """Nach einer Aenderung am Inhalt (Drehen): Thumbnail, Analyse, Vorschau und Index auffrischen."""
        thumbnail_vergessen(path)
        widget = self._pdf_widget_for(path)
        if widget is not None:
            widget.load_thumbnail()
        self.pdf_cache.clear_for_pdf(path)
        index_melden("datei_geaendert", str(path))
        if self._preview_window is not None and self._preview_window.current_path() == path:
            self._preview_window.show_pdf(path)
        if self.selected_pdf == path and not self.selected_pdfs:
            if self.detail_panel.has_user_edits():
                # Eingaben des Nutzers nicht verwerfen: nur die Vorschau neu laden
                if ist_drehbares_bild(path):
                    self._on_office_preview_requested(path)  # Bild: Vorschau-PDF im Hintergrund neu
                else:
                    self.detail_panel.preview.load_pdf(path)
            else:
                if not ist_drehbares_bild(path):
                    # Vorschau sofort neu (Issue #345): Die neue Analyse (OCR) dauert bei
                    # Scans Sekunden, bis dahin zeigte die Vorschau noch den alten Stand
                    self.detail_panel.preview.load_pdf(path)
                self.update_suggestions_for_pdf(path)

    def on_pdf_reocr(self, pdf_path: Path):
        """Kontextmenue "OCR neu durchführen"."""
        self._reocr_pdfs(self._aktion_ziele(pdf_path))

    def _reocr_pdfs(self, paths: list[Path]):
        """Startet die neue Texterkennung im Hintergrund (Wartezeiger, Kacheln "Analysiere…")."""
        if self._ocr_neu_worker is not None:
            self.statusbar.showMessage(tr("Die Texterkennung läuft noch - bitte warten."), 4000)
            return
        self._ocr_neu_paths = list(paths)
        for path in paths:
            widget = self._pdf_widget_for(path)
            if widget is not None:
                widget.analyzing = True
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        self.statusbar.showMessage(tr("Texterkennung neu: {anzahl} PDF(s)…").format(anzahl=len(paths)))
        worker = OcrNeuWorker(paths, self)
        worker.fortschritt.connect(self._on_reocr_progress)
        worker.fertig.connect(self._on_reocr_done)
        self._ocr_neu_worker = worker
        worker.start()

    def _on_reocr_progress(self, nummer: int, anzahl: int, path: Path):
        self.statusbar.showMessage(tr("Texterkennung neu ({nummer}/{anzahl}): {name}…").format(nummer=nummer, anzahl=anzahl, name=path.name))

    def _on_reocr_done(self, ergebnisse: list):
        """Ergebnis der neuen Texterkennung: Analysen verwerfen, ausgewaehlte PDF neu laden."""
        self._ocr_neu_worker = None
        QApplication.restoreOverrideCursor()
        for path in self._ocr_neu_paths:
            widget = self._pdf_widget_for(path)
            if widget is not None:
                widget.analyzing = False
        self._ocr_neu_paths = []
        fehler = []
        seiten = 0
        gedreht = 0
        for path, erg in ergebnisse:
            self.pdf_cache.clear_for_pdf(path)
            seiten += int(erg.get("seiten") or 0)
            gedreht += int(erg.get("gedreht") or 0)
            if erg.get("fehler"):
                fehler.append(f"{path.name}: {erg['fehler']}")
        if self.selected_pdf is not None and not self.selected_pdfs and any(
            path == self.selected_pdf for path, _ in ergebnisse
        ):
            self.update_suggestions_for_pdf(self.selected_pdf)
        text = tr("Texterkennung neu: {anzahl} PDF(s)").format(anzahl=len(ergebnisse))
        if seiten:
            text += tr(", {seiten} Seite(n) erkannt").format(seiten=seiten)
        if gedreht:
            # Issue #151: die Datei dreht der naechste Indexlauf (je nach Einstellung)
            text += tr(", {gedreht} davon erst gedreht lesbar").format(gedreht=gedreht)
        self.statusbar.showMessage(text, 6000)
        if fehler:
            QMessageBox.warning(self, tr("OCR neu durchführen"), "\n".join(fehler))

    # --- Undo-Funktionalität ---

    def _push_undo(self, entry: dict):
        """Fügt einen Eintrag zum Undo-Stack hinzu."""
        self._undo_stack.append(entry)
        # Der Reiter "Korrespondenten" zeigt neue Pfade sofort (der Suchindex zieht per Warteschlange nach)
        paare = list(entry.get("moves") or [])
        if entry.get("type") == "rename":
            paare.append((entry["old_path"], entry["new_path"]))
        view = getattr(self, "korrespondenten_view", None)
        if paare and view is not None:
            view.pfade_aktualisieren(paare)
        if entry.get("type") == "move":
            self._ziel_merken(entry.get("moves"))  # Issue #253: "Zuletzt verschoben nach"
        # Maximal 20 Einträge behalten
        if len(self._undo_stack) > 20:
            self._undo_stack.pop(0)
        self._update_undo_ui()

    def _update_undo_ui(self):
        """Aktualisiert den Zustand der Undo-Buttons und Menüeinträge."""
        has_undo = len(self._undo_stack) > 0
        if has_undo:
            desc = self._undo_stack[-1]["description"]
            text = tr("Rückgängig: {desc}").format(desc=desc)
            self.undo_action.setText(text)
            self.undo_action.setEnabled(True)
            self.undo_toolbar_action.setText(tr("↩ Rückgängig"))
            self.undo_toolbar_action.setToolTip(tr("Rückgängig: {desc} (Ctrl+Z)").format(desc=desc))
            self.undo_toolbar_action.setEnabled(True)
        else:
            self.undo_action.setText(tr("Rückgängig"))
            self.undo_action.setEnabled(False)
            self.undo_toolbar_action.setText(tr("↩ Rückgängig"))
            self.undo_toolbar_action.setToolTip(tr("Keine Aktion zum Rückgängig machen"))
            self.undo_toolbar_action.setEnabled(False)

    def undo_last_action(self):
        """Macht die letzte Aktion (Verschiebung oder Umbenennung) rückgängig."""
        if not self._undo_stack:
            return

        entry = self._undo_stack[-1]
        entry_type = entry.get("type", "move")

        if entry_type == "rename":
            self._undo_rename(entry)
        elif entry_type == "renames":
            self._undo_renames(entry)  # Stapel-Umbenennung (Issue #218)
        elif entry_type == "stack":
            self._undo_stack_pdfs(entry)
        elif entry_type == "rotate":
            self._undo_rotate(entry)
        elif entry_type == "gerade":
            self._undo_gerade(entry)
        elif entry_type == "seiten":  # Issue #280: Seiten geloescht/umsortiert/gedreht
            seiten_bearbeiten.rueckgaengig(self, entry)
        elif entry_type == "delete":
            self._undo_delete(entry)
        elif entry_type == "bild_pdf":
            self._undo_bild_pdf(entry)
        elif entry_type == "wegraeumen":  # Issues #184/#187: Original(e) nach Umwandeln/Trennen
            original_wegraeumen.rueckgaengig(self, entry)
        elif entry_type == "ordner":  # Issue #196: ganzer Ordner verschoben/kopiert
            self._undo_ordner(entry)
        elif entry_type == "ordner_geloescht":  # leerer Ordner im Papierkorb
            self._undo_ordner_geloescht(entry)
        elif entry_type == feld_fuer_alle_gui.UNDO_TYP:  # Issue #602
            feld_fuer_alle_gui.rueckgaengig(self, entry)
        elif entry_type == ordner_angaben_gui.UNDO_TYP:  # Issue #611
            ordner_angaben_gui.rueckgaengig(self, entry)
        else:
            self._undo_move(entry)

    def _undo_delete(self, entry: dict):
        """Holt eine gelöschte Datei aus dem Papierkorb zurück."""
        import shutil
        original = Path(entry["original"])
        papierkorb = Path(entry["papierkorb"])
        self._undo_stack.pop()
        self._update_undo_ui()
        if not existiert(papierkorb):
            QMessageBox.warning(
                self, tr("Rückgängig nicht möglich"),
                tr(
                    "'{name}' ist nicht mehr im Papierkorb.\n\n"
                    "Möglicherweise wurde der Papierkorb geleert oder die Datei "
                    "wiederhergestellt."
                ).format(name=original.name)
            )
            return
        if existiert(original):
            QMessageBox.warning(
                self, tr("Rückgängig nicht möglich"),
                tr("Am ursprünglichen Ort existiert bereits eine Datei '{name}'.").format(name=original.name)
            )
            return
        try:
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(papierkorb), str(original))
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, tr("Rückgängig fehlgeschlagen"), f"{original.name}:\n{e}")
            return
        index_melden("datei_aufnehmen", str(original))
        self.statusbar.showMessage(tr("Rückgängig: {description}").format(description=entry['description']), 3000)
        self.refresh_view()

    def _undo_rename(self, entry: dict):
        """Macht eine Umbenennung rückgängig."""
        old_path = entry["old_path"]  # Originaler Pfad
        new_path = entry["new_path"]  # Aktueller Pfad (nach Umbenennung)
        desc = entry["description"]

        # Prüfen ob die Datei noch am neuen Ort existiert
        if not existiert(new_path):
            QMessageBox.warning(
                self, tr("Rückgängig nicht möglich"),
                tr(
                    "Die Datei '{name}' wurde nicht gefunden.\n\n"
                    "Möglicherweise wurde sie bereits manuell umbenannt oder gelöscht."
                ).format(name=new_path.name)
            )
            self._undo_stack.pop()
            self._update_undo_ui()
            return

        # Prüfen ob der alte Name schon vergeben ist
        if existiert(old_path):
            QMessageBox.warning(
                self, tr("Rückgängig nicht möglich"),
                tr("Eine Datei mit dem Namen '{name}' existiert bereits.").format(name=old_path.name)
            )
            self._undo_stack.pop()
            self._update_undo_ui()
            return

        # Bestätigung
        reply = QMessageBox.question(
            self, tr("Umbenennung rückgängig"),
            tr("Umbenennung rückgängig machen?\n\n'{name}'\n→ '{name2}'").format(name=new_path.name, name2=old_path.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            # Datei zurückbenennen
            restored_path = self.file_manager.rename_file(new_path, old_path.name)

            # Cache-Eintrag migrieren
            self.pdf_cache.migrate_cache_entry(new_path, restored_path)

            # Undo-Eintrag entfernen
            self._undo_stack.pop()
            self._update_undo_ui()

            self.statusbar.showMessage(tr("Rückgängig: {name}").format(name=old_path.name), 3000)

            # Widget-Namen aktualisieren
            self._update_pdf_widget_path(new_path, restored_path)
            self.korrespondenten_view.pfade_aktualisieren([(new_path, restored_path)])

        except Exception as e:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Umbenennung konnte nicht rückgängig gemacht werden:\n{e}").format(e=e)
            )

    def _undo_move(self, entry: dict):
        """Macht eine Verschiebe-Aktion rückgängig."""
        moves = entry["moves"]
        desc = entry["description"]

        # Laufende Hintergrund-Schreibvorgaenge (XMP) erst abschliessen lassen
        self._wait_for_metadata_writes([dest for _, dest in moves])

        # Prüfen ob alle Dateien noch existieren (am Zielort)
        missing = [dest for _, dest in moves if not existiert(dest)]
        if missing:
            names = "\n".join(p.name for p in missing)
            QMessageBox.warning(
                self, tr("Rückgängig nicht möglich"),
                tr(
                    "Folgende Dateien wurden am Zielort nicht mehr gefunden:\n"
                    "{names}\n\nMöglicherweise wurden sie bereits manuell verschoben oder "
                    "gelöscht."
                ).format(names=names)
            )
            # Eintrag trotzdem entfernen, da ungültig
            self._undo_stack.pop()
            self._update_undo_ui()
            return

        # Bestätigung
        if len(moves) == 1:
            source, dest = moves[0]
            msg = tr("Datei zurückverschieben?\n\n{name}\nvon: {parent}\nnach: {parent2}").format(name=dest.name, parent=dest.parent, parent2=source.parent)
        elif len({dest.parent for _source, dest in moves}) > 1:  # Issue #591: aus mehreren Zielordnern
            msg = tr("{anzahl} Dateien aus {ordner} Ordnern zurückverschieben?\n\nNach: {parent2}").format(
                anzahl=len(moves), ordner=len({dest.parent for _source, dest in moves}), parent2=moves[0][0].parent)
        else:
            msg = tr("{anzahl} Dateien zurückverschieben?\n\nVon: {parent}\nNach: {parent2}").format(anzahl=len(moves), parent=moves[0][1].parent, parent2=moves[0][0].parent)

        reply = QMessageBox.question(
            self, tr("Rückgängig machen"),
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        # Dateien zurückverschieben
        import shutil
        restored = 0
        errors = []
        zurueck = []

        for source_orig, dest_path in moves:
            try:
                # Zurück zum ursprünglichen Ordner verschieben
                target_dir = source_orig.parent
                if not existiert(target_dir):
                    target_dir.mkdir(parents=True, exist_ok=True)
                # Mit dem alten Namen zurueck (beim Verschieben ggf. umbenannt, Issue #218);
                # ist der inzwischen wieder vergeben, mit Zusatz "(1)"
                restored_path = self.file_manager._get_unique_path(target_dir / source_orig.name)
                shutil.move(str(dest_path), str(restored_path))
                self.pdf_cache.migrate_cache_entry(dest_path, restored_path)
                index_melden("datei_verschoben", str(dest_path), str(restored_path))
                zurueck.append((dest_path, restored_path))
                restored += 1
            except Exception as e:
                errors.append(f"{dest_path.name}: {e}")

        # Undo-Eintrag entfernen
        self._undo_stack.pop()
        self._update_undo_ui()
        self.korrespondenten_view.pfade_aktualisieren(zurueck)
        self._ziel_vergessen([dest for dest, _ in zurueck])  # Issue #253

        # Issue #116: beim Verschieben neu angelegte Ordner wieder wegraeumen -
        # nur die aus diesem Schritt und nur, wenn sie jetzt leer sind
        if entry.get("created_dirs") and not errors:
            from src.core import neuer_ordner
            neuer_ordner.leere_wegraeumen(entry["created_dirs"])
            self._invalidate_folder_caches()

        if errors:
            QMessageBox.warning(
                self, tr("Teilweise fehlgeschlagen"),
                tr("{restored} von {anzahl} Dateien zurückverschoben.\n\nFehler:\n{0}").format('\n'.join(errors), restored=restored, anzahl=len(moves))
            )
        else:
            if restored == 1:
                self.statusbar.showMessage(tr("Rückgängig: {desc}").format(desc=desc), 3000)
            else:
                self.statusbar.showMessage(tr("Rückgängig: {restored} Dateien zurückverschoben").format(restored=restored), 3000)

        # Ansichten aktualisieren
        self.load_pdfs()
        self.load_folders()

    # === Ordner-Aktionen ===

    # --- Ordner-Navigation ---

    def handle_external_path(self, external_path: str):
        """
        Wird vom SingleInstanceServer aufgerufen, wenn ein zweiter
        Programmstart einen Pfad uebergibt (z.B. aus dem Explorer-
        Kontextmenue). Akzeptiert einen Ordner ODER eine .pdf-Datei.

        - Ordner: Scan-Ordner wechseln.
        - PDF-Datei: enthaltenden Ordner setzen, die Datei selektieren
          und direkt den Rename-Dialog (inkl. LLM-Vorschlag) oeffnen.
        """
        # Fenster nach vorne holen.
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

        if not external_path:
            return
        try:
            p = Path(external_path)
        except OSError:
            return
        if not existiert(p):
            return

        if ist_ordner(p):
            self._navigate_to_folder(p.resolve())
            return

        if ist_datei(p) and p.suffix.lower() == ".pdf":
            pdf = p.resolve()
            parent = pdf.parent

            # Nur wechseln, wenn wir noch nicht im richtigen Ordner sind
            # (vermeidet unnoetiges Neuladen aller PDFs).
            current = self.config.get_scan_folder()
            if not current or Path(current).resolve() != parent:
                self._navigate_to_folder(parent, auswaehlen=False)  # die PDF wird gleich ausgewaehlt

            # Auto-Selektion + Rename-Dialog leicht verzoegert, damit
            # load_pdfs() die Widgets erstellt hat und das UI rendern
            # kann, bevor der modale Dialog erscheint.
            QTimer.singleShot(
                150,
                lambda path=pdf: self._select_pdf_and_open_rename(path),
            )

    def zeige_datei_im_ordner(self, pfad: Path) -> None:
        """"Im Ordner anzeigen" aus dem Reiter Suche: Ordner in "PDFs" oeffnen,
        die Datei auswaehlen und in der Vorschau zeigen (umbenennen, verschieben)."""
        from src.rag.bezug import gleicher_pfad

        pfad = Path(pfad)
        if not ist_datei(pfad):
            self.statusbar.showMessage(tr("Datei nicht gefunden: {pfad}").format(pfad=pfad), 5000)
            return
        aktuell = self.config.get_scan_folder()
        gewechselt = not aktuell or not gleicher_pfad(aktuell, pfad.parent)
        if gewechselt:
            # load_pdfs baut die Kacheln synchron; ausgewaehlt wird unten die Datei selbst
            self._navigate_to_folder(pfad.parent, auswaehlen=False)
        self.left_tabs.setCurrentIndex(0)
        self.center_tabs.setCurrentIndex(0)
        widget = next(
            (w for w in self.pdf_widgets if gleicher_pfad(getattr(w, "pdf_path", ""), pfad)), None
        )
        if widget is None:
            if gewechselt:
                self._auswahl_nach_ordnerwechsel(pfad.parent)  # Issue #340
            self.statusbar.showMessage(
                tr("„{name}“ ist in der Liste nicht zu sehen (Filter aktiv?)").format(name=pfad.name), 6000
            )
            return
        # Ein Klick auf das bereits ausgewaehlte PDF hebt die Auswahl auf - das nicht
        if self.selected_pdf != widget.pdf_path or self.selected_pdfs:
            self.on_pdf_clicked(widget.pdf_path)
        self.zur_kachel_scrollen(widget.pdf_path)
        self.statusbar.showMessage(tr("Im Ordner angezeigt: {name}").format(name=pfad.name), 4000)

    def zur_kachel_scrollen(self, pfad: Path) -> None:
        """Scrollt die Liste "PDFs" so, dass die Kachel von ``pfad`` sichtbar ist.

        Direkt nach ``load_pdfs`` hat die Liste ihre Hoehe noch nicht - das Layout
        rechnet erst einige hundert Millisekunden spaeter (offscreen gemessen). Ein
        sofortiges ``ensureWidgetVisible`` blieb wirkungslos (Live-Test: das aus einer
        docx erzeugte PDF stand ausgewaehlt, aber unsichtbar ganz unten). Deshalb
        wird gleich, nach dem naechsten Ereignisdurchlauf und bei jeder Aenderung
        des Scrollbereichs (``rangeChanged``) gescrollt, bis die Liste fertig ist.
        """
        leiste = self.pdf_scroll_area.verticalScrollBar()
        alte = getattr(self, "_kachel_scroll_slot", None)
        if alte is not None:
            try:
                leiste.rangeChanged.disconnect(alte)
            except (TypeError, RuntimeError):
                pass

        def scrollen(*_):
            try:
                widget = self._pdf_widget_for(pfad)
                if widget is not None:
                    self.pdf_scroll_area.ensureWidgetVisible(widget)
            except RuntimeError:
                pass  # Fenster bzw. Kachel inzwischen geschlossen

        def beenden():
            if getattr(self, "_kachel_scroll_slot", None) is scrollen:
                self._kachel_scroll_slot = None
                try:
                    leiste.rangeChanged.disconnect(scrollen)
                except (TypeError, RuntimeError):
                    pass

        self._kachel_scroll_slot = scrollen
        leiste.rangeChanged.connect(scrollen)
        scrollen()
        QTimer.singleShot(0, scrollen)
        QTimer.singleShot(2000, beenden)

    def _select_pdf_and_open_rename(self, pdf_path: Path):
        """
        Hilfsmethode fuer handle_external_path: selektiert eine PDF
        im Thumbnail-Grid und oeffnet danach den Umbenennungsdialog.
        """
        if not existiert(pdf_path):
            return
        # Pruefen ob die PDF tatsaechlich im aktuellen Ordner ist
        # (z.B. weil load_pdfs noch nicht durch ist).
        found = any(w.pdf_path == pdf_path for w in self.pdf_widgets)
        if not found:
            # Nochmal kurz warten und erneut versuchen.
            QTimer.singleShot(
                200,
                lambda: self._select_pdf_and_open_rename(pdf_path),
            )
            return
        self.on_pdf_clicked(pdf_path)
        # Rename-Dialog im naechsten Event-Loop-Durchgang oeffnen,
        # damit das Selektions-Highlight schon sichtbar ist.
        QTimer.singleShot(0, lambda: self.on_pdf_rename(pdf_path))

    def _navigate_to_folder(self, folder_path: Path, add_to_history: bool = True, auswaehlen: bool = True):
        """Zentrale Methode zum Wechseln des Scan-Ordners mit History-Tracking.

        ``auswaehlen``: danach eine Kachel des neuen Ordners auswaehlen (Issue #340).
        Aufrufer, die selbst eine bestimmte Datei auswaehlen, geben False.
        """
        self._auswahl_im_ordner_merken()
        self._scan_eingang.ordner_gewechselt(folder_path)  # Issue #339
        current = self.config.get_scan_folder()
        if current and add_to_history:
            current_path = Path(current)
            if current_path != folder_path:
                self._folder_history.append(current_path)
                # Maximal 50 Einträge behalten
                if len(self._folder_history) > 50:
                    self._folder_history.pop(0)

        self.config.set_scan_folder(str(folder_path))
        self.file_manager.set_scan_folder(str(folder_path))
        # Issue #435: grosse Ordner in Portionen - nur, wenn danach nicht der Aufrufer
        # eine bestimmte Datei auswaehlt (er braucht alle Kacheln sofort)
        self._laden_in_portionen = auswaehlen
        try:
            self.load_pdfs()
        finally:
            self._laden_in_portionen = False
        self._update_navigation_buttons()
        if auswaehlen:
            name = self._letzte_auswahl_je_ordner.get(self._ordner_schluessel(folder_path))
            if AUSWAHL_NACH_ORDNERWECHSEL and name and any(p.name == name for p in self._kacheln_offen):
                # Die gemerkte Datei bekommt ihre Kachel erst gleich: bis dahin nichts auswaehlen
                if self.selected_pdf is not None or self.selected_pdfs:
                    self._clear_selection()
                self._auswahl_nach_aufbau = Path(folder_path)
            else:
                self._auswahl_nach_ordnerwechsel(Path(folder_path))

    @staticmethod
    def _ordner_schluessel(ordner) -> str:
        """Vergleichbarer Schluessel eines Ordners (Gross-/Kleinschreibung unter Windows)."""
        return os.path.normcase(os.path.normpath(str(ordner)))

    def _auswahl_im_ordner_merken(self):
        """Merkt sich beim Verlassen eines Ordners die allein ausgewaehlte Datei (Issue #340).

        Bei Mehrfachauswahl oder ohne Auswahl wird nichts gemerkt (ein alter
        Eintrag fuer den Ordner entfaellt dann).
        """
        ordner = self.file_manager.scan_folder
        if not ordner:
            return
        schluessel = self._ordner_schluessel(ordner)
        pdf = self.selected_pdf
        if (pdf is not None and not self.selected_pdfs
                and self._ordner_schluessel(Path(pdf).parent) == schluessel):
            self._letzte_auswahl_je_ordner[schluessel] = Path(pdf).name
        else:
            self._letzte_auswahl_je_ordner.pop(schluessel, None)

    def _auswahl_nach_ordnerwechsel(self, ordner: Path):
        """Nach einem Ordnerwechsel eine Kachel auswaehlen (Issue #340).

        War in dieser Sitzung genau eine Datei des Ordners ausgewaehlt und gibt es
        sie noch, wird sie wieder ausgewaehlt und die Liste dorthin gerollt; sonst
        die erste Kachel. Ohne Dateien wird die Mitte geleert.
        """
        if not AUSWAHL_NACH_ORDNERWECHSEL:
            return
        if not self.pdf_widgets:
            if self.selected_pdf is not None or self.selected_pdfs:
                self._clear_selection()
            return
        name = self._letzte_auswahl_je_ordner.get(self._ordner_schluessel(ordner))
        gemerkt = next((w.pdf_path for w in self.pdf_widgets if name and w.pdf_path.name == name), None)
        ziel = gemerkt if gemerkt is not None else self.pdf_widgets[0].pdf_path
        self.on_pdf_clicked(ziel)
        if gemerkt is not None:
            self.zur_kachel_scrollen(ziel)

    def _favoriten_vorbelegen(self):
        """Beim ersten Start den Scan-Ordner als ersten Favoriten eintragen (#114).

        Nur einmal (Merker ``favoriten_vorbelegt``), damit eine bewusst geleerte
        Liste leer bleibt.
        """
        if self.config.get("favoriten_vorbelegt", False):
            return
        self.config.set("favoriten_vorbelegt", True, auto_save=False)
        scan = self.config.get_scan_folder()
        if scan and ist_ordner(scan) and not self.config.get("favoriten"):
            self.config.set("favoriten", [{"pfad": str(scan), "name": ""}])
        else:
            self.config.save()

    def _scan_favorit_abgleichen(self) -> None:
        """Festgelegten Scan-Ordner als Favoriten zeigen (Issue #636, ``FavoritenLeiste``)."""
        from src.gui import scan_eingang
        self.favoriten_leiste.scan_ordner_abgleichen(self.config.get(scan_eingang.KONFIG_ORDNER, ""))

    def _on_favorit_geoeffnet(self, folder_path: Path):
        """Klick auf einen Favoriten: Ordner ueber die zentrale Navigation oeffnen."""
        if self.config.get_scan_folder() == folder_path:
            return
        self._navigate_to_folder(folder_path)
        self.statusbar.showMessage(tr("Ordner geöffnet: {name}").format(name=anzeigename(folder_path)), 3000)

    def _breadcrumb_menue(self, pos):
        """Rechtsklick auf die Pfadzeile: aktuellen Ordner als Favorit merken."""
        scan = self.config.get_scan_folder()
        if not scan:
            return
        menu = aktuellen_ordner_menue(self, self.favoriten_leiste, Path(scan))
        menu.exec(self.breadcrumb_widget.mapToGlobal(pos))

    def _breadcrumb_klick(self, event):
        """Linksklick auf die freie Pfadzeile: Ordnersuche einblenden (#159)."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._ordnersuche_links_oeffnen()

    def _ordnersuche_wurzeln(self) -> list[Path]:
        """Gesucht wird unter dem Scan-Ordner und den Zielordnern."""
        wurzeln = []
        scan = self.config.get_scan_folder()
        if scan:
            wurzeln.append(Path(scan))
        wurzeln.extend(self.config.get_target_folders())
        return wurzeln

    def _lupe_einfaerben(self):
        """Lupe an der Pfadzeile in der Textfarbe des aktiven Schemas (Issue #295)."""
        self.breadcrumb_suche_btn.setIcon(lupen_symbol(14))

    def _ordnersuche_links_oeffnen(self):
        self.breadcrumb_zeile.setVisible(False)
        self.ordner_suche_links.setVisible(True)
        self.ordner_suche_links.fokus_setzen()

    def _ordnersuche_links_schliessen(self):
        self.ordner_suche_links.setVisible(False)
        self.breadcrumb_zeile.setVisible(True)

    def _update_navigation_buttons(self):
        """Aktualisiert den Knopf "Zurück" in der ".."-Zeile (Issue #342)."""
        ziel = self._folder_history[-1] if self._folder_history else None
        for tile in self.folder_tiles:
            if tile.is_parent:
                tile.setze_zurueck(ziel)

    def on_navigate_back(self):
        """Navigiert zum vorherigen Scan-Ordner aus der History."""
        if not self._folder_history:
            self.statusbar.showMessage(tr("Kein vorheriger Ordner in der History"), 2000)
            return

        previous_folder = self._folder_history.pop()

        if existiert(previous_folder):
            self._navigate_to_folder(previous_folder, add_to_history=False)
            self.statusbar.showMessage(tr("Zurück zu: {name}").format(name=previous_folder.name), 3000)
        else:
            self.statusbar.showMessage(tr("Ordner existiert nicht mehr: {previous_folder}").format(previous_folder=previous_folder), 3000)
            self._update_navigation_buttons()

    def on_folder_clicked(self, folder_path: Path):
        """Wird aufgerufen wenn ein Ordner angeklickt wird."""
        # Wenn eine PDF ausgewählt ist, diese verschieben
        if self.selected_pdf:
            self.move_selected_pdf_to_folder(folder_path)

    def on_parent_tile_clicked(self, folder_path: Path):
        """Einfachklick auf die ".."-Kachel: eine Ebene nach oben (Issue #50).

        Zeitfenster-Guard: Nach dem Wechsel wird das Raster neu aufgebaut und
        die neue ".."-Kachel liegt an derselben Stelle - der zweite Klick eines
        Doppelklicks wuerde sonst gleich zwei Ebenen nach oben springen.
        """
        now = time.monotonic()
        last = getattr(self, "_last_parent_tile_click", 0.0)
        if (now - last) * 1000 < QApplication.doubleClickInterval():
            return
        self._last_parent_tile_click = now
        self.on_folder_tile_double_clicked(folder_path)

    def on_folder_tile_double_clicked(self, folder_path: Path):
        """Doppelklick auf eine Ordner-Kachel im Scan-Bereich: hineinwechseln."""
        if not existiert(folder_path):
            if not erreichbar(folder_path):  # Issue #488: nicht geloescht, nur gerade nicht da
                self.statusbar.showMessage(
                    tr("Netzlaufwerk nicht erreichbar: {name}").format(name=folder_path), 5000)
                return
            self.statusbar.showMessage(tr("Ordner existiert nicht mehr: {folder_path}").format(folder_path=folder_path), 3000)
            self.load_pdfs()
            return
        self._navigate_to_folder(folder_path)
        self.statusbar.showMessage(tr("Ordner geöffnet: {name}").format(name=folder_path.name), 3000)

    def _update_breadcrumb(self, folder: Optional[Path]):
        """Baut den klickbaren Pfad zum aktuellen Scan-Ordner neu auf."""
        while self.breadcrumb_layout.count() > 1:  # letzter Eintrag ist der Stretch
            item = self.breadcrumb_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not folder:
            return
        parts = list(Path(folder).parts)
        ziele = [Path(*parts[: i + 1]) for i in range(len(parts))]
        zip_herkunft = zip_ansicht.herkunft(folder)
        if zip_herkunft is not None:  # Issue #629: Pfad der ZIP-Datei zeigen, nicht den Arbeitsordner
            zip_pfad, innen = zip_herkunft
            wurzel = Path(folder)
            for _ in innen:
                wurzel = wurzel.parent
            parts = list(zip_pfad.parts) + list(innen)
            ziele = ([Path(*zip_pfad.parts[: i + 1]) for i in range(len(zip_pfad.parts) - 1)]
                     + [wurzel.joinpath(*innen[:i]) for i in range(len(innen) + 1)])
        max_parts = 5
        start = max(0, len(parts) - max_parts)
        pos = 0
        if start > 0:
            ellipsis = QLabel("…")
            stil(ellipsis, "color: $grau_88; padding: 0 2px;")
            self.breadcrumb_layout.insertWidget(pos, ellipsis)
            pos += 1
        for i in range(start, len(parts)):
            target = ziele[i]
            is_last = i == len(parts) - 1
            btn = QToolButton()
            btn.setAutoRaise(True)
            btn.setText(parts[i].rstrip("\\/") or parts[i])
            btn.setToolTip(str(target))
            btn.setEnabled(not is_last)
            stil(btn,
                "QToolButton { padding: 0px 4px; margin: 0px; font-size: 11px; }"
                + (" QToolButton:disabled { color: $grau_22; font-weight: bold; }" if is_last else "")
            )
            btn.clicked.connect(lambda _=False, p=target: self.on_folder_tile_double_clicked(p))
            self.breadcrumb_layout.insertWidget(pos, btn)
            pos += 1
            if not is_last:
                sep = QLabel("›")
                stil(sep, "color: $grau_99;")
                self.breadcrumb_layout.insertWidget(pos, sep)
                pos += 1

    def on_folder_double_clicked(self, folder_path: Path):
        """Wird aufgerufen wenn ein Ordner doppelgeklickt wird."""
        self._navigate_to_folder(folder_path)
        self.statusbar.showMessage(tr("Scan-Ordner gewechselt: {name}").format(name=folder_path.name), 3000)

    def on_tree_folder_selected(self, folder_path: Path):
        """Wird aufgerufen wenn ein Ordner in der Baumansicht ausgewählt wird."""
        # Issue #196: links ist ein Ordner markiert -> den ganzen Ordner hierher verschieben
        if self._markierter_ordner is not None:
            self.ordner_uebertragen(self._markierter_ordner, Path(folder_path), False)
            return
        # Multi-Selektion: Mehrere PDFs verschieben
        if len(self.selected_pdfs) > 1:
            self.move_multiple_pdfs_to_folder(self.selected_pdfs, folder_path)
        elif self.selected_pdf:
            self._move_rename_and_learn(self.selected_pdf, folder_path)

    def on_tree_folder_renamed(self, old: Path, new: Path):
        """Zieht gespeicherte Pfade nach, wenn ein Ordner im Baum umbenannt wurde.

        Seit Issue #196 mit dem gemeinsamen Helfer: Zielordner, Favoriten, gelernte
        Zuordnungen, Analyse-Cache und Suchindex wandern mit.
        """
        self._ordner_pfade_umziehen(old, new, None, umbenannt=True)
        self._invalidate_folder_caches()
        self.classifier._schedule_retrain()
        self.statusbar.showMessage(tr("Ordner umbenannt: {name} -> {name2}").format(name=old.name, name2=new.name), 3000)

    def on_tree_folder_double_clicked(self, folder_path: Path):
        """Wird aufgerufen wenn ein Ordner in der Baumansicht doppelgeklickt wird."""
        self._navigate_to_folder(folder_path)
        self.statusbar.showMessage(tr("Scan-Ordner gewechselt: {name}").format(name=folder_path.name), 3000)

    def on_navigate_up(self):
        """Navigiert ein Verzeichnis nach oben (übergeordneter Ordner)."""
        current_scan_folder = Path(self.config.get_scan_folder())
        parent_folder = current_scan_folder.parent

        # Prüfen ob wir noch höher navigieren können
        if existiert(parent_folder) and parent_folder != current_scan_folder:
            self._navigate_to_folder(parent_folder)
            self.statusbar.showMessage(tr("Navigiert zu: {name}").format(name=parent_folder.name), 3000)
        else:
            self.statusbar.showMessage(tr("Bereits im obersten Verzeichnis"), 2000)

    def on_pdf_dropped_on_folder(self, pdf_path: Path, folder_path: Path):
        """Wird aufgerufen wenn eine oder mehrere PDFs auf einen Ordner gezogen werden."""
        # Ein Drop mehrerer Dateien ruft diese Methode je Datei auf; die erste verschiebt schon
        # die ganze Mehrfachauswahl, die folgenden duerfen dann nicht mehr meckern
        if pdf_path in self.__dict__.get("_drop_erledigt", ()):
            return

        # Relativen Pfad für die Baumansicht berechnen
        relative_path = self.folder_tree.get_relative_path(folder_path)

        # Mehrfachauswahl: die ganze Auswahl, jede Datei mit ihrem Namen (Issue #218)
        if len(self.selected_pdfs) > 1 and pdf_path in self.selected_pdfs:
            pdfs_to_move = list(self.selected_pdfs)
            erledigt = self.__dict__.setdefault("_drop_erledigt", set())
            erledigt.update(pdfs_to_move)
            try:
                self.stapel_verschieben(pdfs_to_move, folder_path)
            finally:
                # Erst danach: die Rueckfrage hat eine eigene Ereignisschleife, ein frueher
                # eingeplantes Leeren liefe darin ab, bevor die uebrigen Dateien dieses
                # Drops hier ankommen - die wuerden dann einzeln (und vergeblich) verschoben
                QTimer.singleShot(0, erledigt.clear)  # gilt nur fuer diesen einen Drop
            return
        # Die ausgewaehlte Datei bekommt wie beim Klick auf einen Ordner ihren Namen (Issue #218);
        # Dateien von aussen (Explorer) werden wie bisher nur verschoben
        # Auf einen vorgeschlagenen, noch nicht angelegten Ordner: dort wird er angelegt
        if (pdf_path == self.selected_pdf and not self.selected_pdfs) or not existiert(folder_path):
            self.stapel_verschieben([pdf_path], folder_path)
            return
        pdfs_to_move = [pdf_path]

        moved_count = 0
        moved_pdfs = []
        move_pairs = []  # (source, dest) für Undo
        errors = []

        for current_pdf in pdfs_to_move:
            try:
                # Datei verschieben
                new_path = self.file_manager.move_file(current_pdf, folder_path)
                moved_count += 1
                moved_pdfs.append(current_pdf)
                move_pairs.append((current_pdf, new_path))

                # Versuchen zu lernen (wenn PDF vorher analysiert wurde)
                if current_pdf == self.selected_pdf and self.selected_pdf_text:
                    self.classifier.learn(
                        pdf_path=current_pdf,
                        target_folder=folder_path,
                        extracted_text=self.selected_pdf_text,
                        keywords=self.selected_pdf_keywords,
                        relative_path=relative_path,
                    )

            except Exception as e:
                errors.append(f"{current_pdf.name}: {e}")

        # Status aktualisieren
        training_count = self.classifier.get_training_count()
        self.training_label.setText(tr("Gelernt: {training_count}").format(training_count=training_count))

        if moved_count == 1:
            self.statusbar.showMessage(tr("Verschoben nach: {relative_path}").format(relative_path=relative_path), 3000)
        else:
            self.statusbar.showMessage(tr("{moved_count} PDFs nach '{relative_path}' verschoben").format(moved_count=moved_count, relative_path=relative_path), 3000)

        # Fehler anzeigen
        if errors:
            QMessageBox.warning(
                self,
                tr("Teilweise fehlgeschlagen"),
                tr("Einige Dateien konnten nicht verschoben werden:\n{0}").format('\n'.join(errors))
            )

        # Undo-Eintrag erstellen (nur wenn Dateien verschoben wurden)
        if move_pairs:
            if moved_count == 1:
                desc = f"{move_pairs[0][0].name} → {relative_path}"
            else:
                desc = tr("{moved_count} PDFs → {relative_path}").format(moved_count=moved_count, relative_path=relative_path)
            self._push_undo({"type": "move", "moves": move_pairs, "description": desc})

        # Nur die verschobenen PDF-Widgets entfernen (NICHT refresh_view!)
        for moved_pdf in moved_pdfs:
            self.remove_pdf_widget(moved_pdf)

        # Auswahl zurücksetzen (falls noch nicht durch remove_pdf_widget geschehen)
        self.selected_pdf = None
        self.selected_pdf_text = None
        self.selected_pdf_keywords = None
        self.selected_pdfs = []
        self.datei_werkzeuge.aktualisieren()
        if self._korr_aktiv:
            self._korr_auswahl_leeren()  # Dokumente aus dem Reiter "Korrespondenten" sind abgelegt

        # Zuletzt verwendet aktualisieren
        self.config.add_to_last_used(folder_path)

        # Ordneransicht aktualisieren (um PDF-Zähler zu aktualisieren)
        self._refresh_after_move(folder_path, *{p.parent for p in pdfs_to_move})

    def on_folder_remove(self, folder_path: Path):
        """Wird aufgerufen wenn ein Ordner aus der Liste entfernt werden soll."""
        self.config.remove_target_folder(folder_path)
        self.folder_manager.remove_folder(folder_path)
        # Der Baum hat sich beim Kontextmenue-Aufruf bereits selbst neu
        # gescannt; ein zweiter Voll-Scan ueber load_folders() ist nur noetig,
        # wenn der Aufruf von woanders kam (z.B. aus dem versteckten Raster).
        if self.folder_tree.has_folder(Path(folder_path)):
            self.load_folders()

        # Auch aus den Vorschlag-Widgets entfernen (grüne Buttons)
        for widget in self.suggestion_widgets[:]:  # Kopie der Liste für sichere Iteration
            if widget.folder_path == folder_path:
                self.suggestions_layout.removeWidget(widget)
                widget.deleteLater()
                self.suggestion_widgets.remove(widget)

        # Falls keine Vorschläge mehr übrig, Platzhalter anzeigen
        if not self.suggestion_widgets:
            self.no_suggestions_label.show()

        self.statusbar.showMessage(tr("Ordner entfernt: {name}").format(name=folder_path.name), 3000)

    def move_selected_pdf_to_folder(self, folder_path: Path):
        """Verschiebt die ausgewählte PDF in den angegebenen Ordner."""
        if not self.selected_pdf:
            return

        # Nutze die Lern-Funktion für alle Verschiebungen
        self.move_pdf_to_folder_and_learn(self.selected_pdf, folder_path)

    # === Menü-Aktionen ===

    def open_scan_folder(self):
        """Öffnet einen Dialog zur Auswahl des Scan-Ordners."""
        current = self.config.get_scan_folder()
        folder = QFileDialog.getExistingDirectory(
            self,
            tr("Scan-Ordner auswählen"),
            str(current) if current else "",
        )
        if folder:
            self._navigate_to_folder(Path(folder))
            self.statusbar.showMessage(tr("Scan-Ordner gesetzt: {folder}").format(folder=folder))

    def scan_starten(self):
        """Startet das hinterlegte Scanprogramm (Issue #270).

        Ohne hinterlegtes Programm fuehrt der Knopf in die Einstellungen. Gescannt
        wird im Scanprogramm; die neue Datei erscheint ueber die Ordner-Beobachtung.
        """
        pfad = scan_programm.bereinigt(self.config.get(scan_programm.KONFIG_SCHLUESSEL, ""))
        if not pfad:
            QMessageBox.information(
                self,
                tr("Jetzt scannen"),
                tr("Es ist noch kein Scanprogramm hinterlegt.\n\n"
                "Wählen Sie es im nächsten Fenster unter „Scannen“ aus. "
                "Danach startet dieser Knopf das Programm."),
            )
            self._open_settings_dialog(tab=tr("Allgemein"))
            return
        # Issue #339: vor dem Start in den Scan-Ordner wechseln (mit Rueckfrage), damit die
        # Frage nicht hinter dem Fenster des Scanprogramms liegt
        scan_ordner = self._scan_eingang.vor_dem_scannen() if existiert(pfad) else None
        self._scan_favorit_abgleichen()  # dort evtl. erstmals festgelegt (Issue #636)
        try:
            schon_offen = scan_programm.starten(pfad)
        except scan_programm.ScanprogrammFehler as e:
            fehler = str(e) if existiert(pfad) else tr("Die Datei wurde nicht gefunden.")
            QMessageBox.warning(
                self,
                tr("Jetzt scannen"),
                tr("Das Scanprogramm konnte nicht gestartet werden:\n{pfad}\n\n{fehler}\n\n"
                "Prüfen Sie den Pfad unter Einstellungen › Allgemein › Scannen.").format(pfad=pfad, fehler=fehler),
            )
            return
        if scan_ordner is not None:  # auch wenn es nur nach vorn geholt wurde (#337)
            self._scan_eingang.erwarten(scan_ordner)
        if schon_offen:  # Issue #337: laeuft schon, nur nach vorn geholt
            self.statusbar.showMessage(tr("Scanprogramm läuft bereits: {name}").format(name=Path(pfad).name), 5000)
            return
        self.statusbar.showMessage(tr("Scanprogramm gestartet: {name}").format(name=Path(pfad).name), 5000)

    def add_target_folder(self):
        """Öffnet einen Dialog zum Hinzufügen eines Zielordners."""
        folder = QFileDialog.getExistingDirectory(
            self,
            tr("Zielordner auswählen"),
            self.config.dialog_start_dir(),
        )
        if folder:
            self._zielordner_aufnehmen(Path(folder))

    def _on_zielordner_hinzufuegen(self, pfad):
        """Plus am Suchfeld des Ordnerbaums (#258): getippten Pfad aufnehmen, sonst Dialog."""
        if pfad is None:
            self.add_target_folder()
        else:
            self._zielordner_aufnehmen(Path(pfad))

    def _zielordner_aufnehmen(self, folder_path: Path):
        """Nimmt den Ordner in die Zielordner auf und zeigt ihn im Baum."""
        if not ist_ordner(folder_path):
            if not erreichbar(folder_path):  # Issue #488
                self.statusbar.showMessage(
                    tr("Netzlaufwerk nicht erreichbar: {name}").format(name=folder_path), 5000)
                return
            self.statusbar.showMessage(tr("Ordner nicht gefunden: {name}").format(name=folder_path), 5000)
            return
        if folder_path in self.folder_manager.target_folders:
            self.folder_tree.reveal_folder(folder_path)
            self.statusbar.showMessage(tr("Ist schon Zielordner: {name}").format(name=anzeigename(folder_path)), 3000)
            return
        self.config.add_target_folder(folder_path)
        self.folder_manager.add_folder(folder_path)
        self.folder_tree.reveal_after_scan(folder_path)
        self.load_folders()
        self.statusbar.showMessage(tr("Zielordner hinzugefügt: {name}").format(name=anzeigename(folder_path)), 3000)

    # === Volltextsuche mit kombinierbaren Filtern (Phase 17/18) ===

    def _create_filter_bar(self) -> QWidget:
        """Erstellt die ausklappbare Filterleiste."""
        bar = QWidget()
        bar.setVisible(False)
        stil(bar,
            "QWidget { background: $grau_f5; border-bottom: 1px solid $grau_cc; }"
        )

        layout = QGridLayout(bar)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        # Zeile 0: Steuerjahr, Kategorie, Korrespondent
        layout.addWidget(QLabel(tr("Steuerjahr:")), 0, 0)
        self.filter_steuerjahr = QComboBox()
        self.filter_steuerjahr.addItem(tr("Alle"))
        self.filter_steuerjahr.setMinimumWidth(90)
        self.filter_steuerjahr.setToolTip(tr("Nur Dokumente aus diesem Steuerjahr anzeigen"))
        layout.addWidget(self.filter_steuerjahr, 0, 1)

        layout.addWidget(QLabel(tr("Kategorie:")), 0, 2)
        self.filter_kategorie = QComboBox()
        self.filter_kategorie.addItem(tr("Alle"))
        self.filter_kategorie.setMinimumWidth(130)
        self.filter_kategorie.setToolTip(tr("Nur Dokumente dieser Kategorie anzeigen"))
        layout.addWidget(self.filter_kategorie, 0, 3)

        layout.addWidget(QLabel(tr("Korrespondent:")), 0, 4)
        self.filter_korrespondent = QComboBox()
        self.filter_korrespondent.addItem(tr("Alle"))
        self.filter_korrespondent.setMinimumWidth(150)
        self.filter_korrespondent.setToolTip(tr("Nur Dokumente dieses Korrespondenten anzeigen"))
        layout.addWidget(self.filter_korrespondent, 0, 5)

        # Issue #231: Schlagwort, Unterebenen eingeschlossen
        layout.addWidget(QLabel(tr("Schlagwort:")), 0, 6)
        self.filter_schlagwort = QComboBox()
        self.filter_schlagwort.addItem(tr("Alle"))
        self.filter_schlagwort.setMinimumWidth(150)
        self.filter_schlagwort.setToolTip(
            tr("Nur Dokumente mit diesem Schlagwort anzeigen; Unterebenen zählen mit\n"
               "(„Steuer“ findet auch „Steuer/Werbungskosten“)"))
        layout.addWidget(self.filter_schlagwort, 0, 7)

        # Reset-Button (Zeile 0–1, letzte Spalte)
        reset_btn = QPushButton(tr("Filter zurücksetzen"))
        reset_btn.setToolTip(tr("Alle Filter dieser Leiste auf 'Alle' zurücksetzen"))
        reset_btn.clicked.connect(self._reset_filters)
        layout.addWidget(reset_btn, 0, 8, 2, 1)

        # Zeile 1: Datum, Betrag
        datum_label = QLabel(tr("Zeitraum:"))
        layout.addWidget(datum_label, 1, 0, Qt.AlignmentFlag.AlignTop)
        self.filter_zeitraum = ZeitraumFeld()
        self.filter_zeitraum.setToolTip(tr("Nur Dokumente aus diesem Zeitraum anzeigen; leer = keine Grenze"))
        layout.addWidget(self.filter_zeitraum, 1, 1, 1, 3)

        betrag_label = QLabel(tr("Betrag (€):"))
        layout.addWidget(betrag_label, 1, 4)
        betrag_widget = QWidget()
        betrag_layout = QHBoxLayout(betrag_widget)
        betrag_layout.setContentsMargins(0, 0, 0, 0)
        betrag_layout.setSpacing(4)
        self.filter_betrag_von = QDoubleSpinBox()
        self.filter_betrag_von.setRange(0, 999999.99)
        self.filter_betrag_von.setDecimals(2)
        self.filter_betrag_von.setSpecialValueText(tr("ab –"))
        self.filter_betrag_von.setValue(0.0)
        self.filter_betrag_von.setMinimumWidth(80)
        self.filter_betrag_von.setToolTip(tr("Nur Dokumente mit mindestens diesem Betrag anzeigen"))
        betrag_layout.addWidget(self.filter_betrag_von)
        self.filter_betrag_bis = QDoubleSpinBox()
        self.filter_betrag_bis.setRange(0, 999999.99)
        self.filter_betrag_bis.setDecimals(2)
        self.filter_betrag_bis.setSpecialValueText(tr("bis –"))
        self.filter_betrag_bis.setValue(0.0)
        self.filter_betrag_bis.setMinimumWidth(80)
        self.filter_betrag_bis.setToolTip(tr("Nur Dokumente bis zu diesem Betrag anzeigen"))
        betrag_layout.addWidget(self.filter_betrag_bis)
        layout.addWidget(betrag_widget, 1, 5)

        # Signals verdrahten
        self.filter_steuerjahr.currentTextChanged.connect(self._execute_search)
        self.filter_kategorie.currentTextChanged.connect(self._execute_search)
        self.filter_korrespondent.currentTextChanged.connect(self._execute_search)
        self.filter_schlagwort.currentTextChanged.connect(self._execute_search)
        self.filter_zeitraum.geaendert.connect(self._execute_search)
        self.filter_betrag_von.valueChanged.connect(self._execute_search)
        self.filter_betrag_bis.valueChanged.connect(self._execute_search)

        return bar

    def _toggle_filter_bar(self, checked: bool):
        """Blendet die Filterleiste ein oder aus."""
        self.filter_bar.setVisible(checked)
        self.filter_toggle_btn.setText(tr("Filter ▲") if checked else tr("Filter ▼"))
        if checked:
            self._populate_filter_dropdowns()

    def _populate_filter_dropdowns(self):
        """Befüllt die Filter-Dropdowns mit aktuellen Datenbankwerten."""
        for combo, getter in (
            (self.filter_steuerjahr, self.db.get_distinct_steuerjahre),
            (self.filter_kategorie, self.db.get_distinct_kategorien),
            (self.filter_korrespondent, self.db.get_distinct_korrespondenten),
            (self.filter_schlagwort, self.db.suchindex.schlagwoerter),
        ):
            current = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(tr("Alle"))
            combo.addItems(getter())
            idx = combo.findText(current)
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.blockSignals(False)

    def _has_active_filters(self) -> bool:
        """Prüft ob mindestens ein Filter aktiv ist."""
        if not hasattr(self, 'filter_steuerjahr'):
            return False
        if self.filter_steuerjahr.currentText() not in ("", tr("Alle")):
            return True
        if self.filter_kategorie.currentText() not in ("", tr("Alle")):
            return True
        if self.filter_korrespondent.currentText() not in ("", tr("Alle")):
            return True
        if self.filter_schlagwort.currentText() not in ("", tr("Alle")):
            return True
        if self.filter_zeitraum.hat_grenze():
            return True
        if self.filter_betrag_von.value() > 0 or self.filter_betrag_bis.value() > 0:
            return True
        return False

    def _reset_filters(self):
        """Setzt alle Filterfelder zurück."""
        widgets = [
            self.filter_steuerjahr, self.filter_kategorie, self.filter_korrespondent,
            self.filter_schlagwort, self.filter_zeitraum,
            self.filter_betrag_von, self.filter_betrag_bis,
        ]
        for w in widgets:
            w.blockSignals(True)
        self.filter_steuerjahr.setCurrentIndex(0)
        self.filter_kategorie.setCurrentIndex(0)
        self.filter_korrespondent.setCurrentIndex(0)
        self.filter_schlagwort.setCurrentIndex(0)
        self.filter_zeitraum.zuruecksetzen()
        self.filter_betrag_von.setValue(0.0)
        self.filter_betrag_bis.setValue(0.0)
        for w in widgets:
            w.blockSignals(False)
        self._execute_search()

    def _on_search_text_changed(self, text: str):
        """Live-Suche bei Texteingabe (mit Verzögerung)."""
        # Issue #349: auch kurze Eingaben (noch ohne Suche) im Reiter „Suche“ mitschreiben
        edit = self.search_view.search_edit
        if edit.text() != text:
            edit.blockSignals(True)
            edit.setText(text)
            edit.blockSignals(False)
        if not text.strip():
            if not self._has_active_filters():
                self._clear_search()
                return
            self._execute_search()
            return
        if len(text.strip()) >= 2:
            self._execute_search()

    def _execute_search(self):
        """Führt die Volltextsuche mit allen aktiven Filtern aus."""
        query = self.search_input.text().strip()

        # Filter-Werte sammeln
        steuerjahr = ""
        kategorie = ""
        korrespondent = ""
        schlagwort = ""
        datum_von = ""
        datum_bis = ""
        betrag_von = 0.0
        betrag_bis = 0.0

        if hasattr(self, 'filter_steuerjahr'):
            val = self.filter_steuerjahr.currentText()
            steuerjahr = "" if val == tr("Alle") else val
            val = self.filter_kategorie.currentText()
            kategorie = "" if val == tr("Alle") else val
            val = self.filter_korrespondent.currentText()
            korrespondent = "" if val == tr("Alle") else val
            val = self.filter_schlagwort.currentText()
            schlagwort = "" if val == tr("Alle") else val
            datum_von, datum_bis = self.filter_zeitraum.grenzen()
            betrag_von = self.filter_betrag_von.value()
            betrag_bis = self.filter_betrag_bis.value()

        has_filters = any([steuerjahr, kategorie, korrespondent, schlagwort,
                           datum_von, datum_bis, betrag_von > 0, betrag_bis > 0])

        if not query and not has_filters:
            self._clear_search()
            return

        # Phase 5 der PDFsuche-Integration: Die Treffer erscheinen im Reiter „Suche“
        # (Volltext in PDFs, Office-Dateien, Markdown und Mails), die Metadatenfilter
        # der Filterleiste gelten dort mit.
        self.search_view.suchen(
            query,
            steuerjahr=steuerjahr,
            kategorie=kategorie,
            korrespondent=korrespondent,
            von=datum_von,
            bis=datum_bis,
            betrag_von=betrag_von,
            betrag_bis=betrag_bis,
            schlagwort=schlagwort,
        )
        if self.center_tabs.currentWidget() is not self.search_view:
            # Issue #349: Wer oben tippt, tippt oben weiter (der Reiter nimmt sonst den Fokus)
            oben_fokus = self.search_input.hasFocus()
            self.center_tabs.setCurrentWidget(self.search_view)
            if oben_fokus:
                self.search_input.setFocus()

    def _suchtext_nach_oben(self, text: str) -> None:
        """Text des Reiters „Suche“ ins Feld der Werkzeugleiste uebernehmen, ohne neu zu suchen (#349)."""
        if self.search_input.text() != text:
            self.search_input.blockSignals(True)
            self.search_input.setText(text)
            self.search_input.blockSignals(False)

    def _treffer_verschoben(self, paare: list) -> None:
        self.db.dateipfade_umziehen(paare)
        self.pdf_cache.pfade_umziehen(paare)
        self._refresh_after_move(paare[0][1].parent, *{alt.parent for alt, _ in paare})
        self.load_pdfs()

    def _on_search_view_result(self, ergebnis: dict) -> None:
        """Trefferzahl des Reiters „Suche“ in der Werkzeugleiste anzeigen."""
        # Auch Text, der ohne Signal gesetzt wurde (gespeicherte Suche), oben zeigen (#349)
        self._suchtext_nach_oben(self.search_view.search_edit.text())
        gesamt = int(ergebnis.get("gesamt") or 0)
        self.search_count_label.setText(tr("{gesamt} Treffer").format(gesamt=gesamt) if gesamt else tr("Keine Treffer"))

    def _show_search_results(self, results: list[dict]):
        """Zeigt Suchergebnisse der alten Fassade im Detail-Panel an (nur noch fuer Aufrufer von aussen)."""
        self.detail_panel.show_search_results(results)

    def _clear_search(self):
        """Setzt den Suchfilter zurück."""
        self.search_input.clear()
        self.search_count_label.setText("")
        self.search_view.leeren()
        # Zurück zur normalen Ansicht wenn ein PDF ausgewählt war
        if self.selected_pdf:
            cached = self.pdf_cache.get(self.selected_pdf)
            if cached:
                detected_date = None
                if cached.dates:
                    d = cached.dates[0]
                    detected_date = d.strftime("%Y-%m-%d") if hasattr(d, 'strftime') else str(d)
                self._populate_detail_panel(self.selected_pdf, cached, detected_date)
        else:
            self.detail_panel.clear()

    def doppelte_aufraeumen(self, ordner: Optional[Path] = None):
        """Uebersicht der doppelten Dateien in ``ordner`` (Standard: geoeffneter Scan-Ordner), Issue #299."""
        from src.gui.doppelte_aufraeumen import DoppelteAufraeumenDialog
        ordner = Path(ordner) if ordner else self.file_manager.scan_folder
        if not ordner or not ist_ordner(ordner):
            self.statusbar.showMessage(tr("Kein Ordner geöffnet"), 3000)
            return
        DoppelteAufraeumenDialog(self, Path(ordner)).exec()

    def _doppelte_ablage_action_nachfuehren(self):
        """Issue #469: Ohne Suchindex ist der Menuepunkt grau; der Tooltip sagt, warum."""
        bereit = self.db.suchindex.vorhanden()
        self.doppelte_ablage_action.setEnabled(bereit)
        self.doppelte_ablage_action.setToolTip(
            tr("Dateien mit gleichem Inhalt in allen Ordnern des Suchindex finden und aufräumen") if bereit else
            tr("Geht erst mit Suchindex: Er kennt die Dateien der ganzen Ablage. Im Reiter „Suche“ einrichten "
               "und einmal laufen lassen."))

    def doppelte_in_ablage(self):
        """Uebersicht der doppelten Dateien in allen Ordnern des Suchindex (Issue #469)."""
        from src.gui.doppelte_aufraeumen import DoppelteImIndexDialog
        if not self.db.suchindex.vorhanden():
            self.statusbar.showMessage(tr("Der Suchindex ist noch nicht eingerichtet"), 4000)
            return
        DoppelteImIndexDialog(self, self.db.suchindex).exec()

    def _open_steuerauswertung(self):
        """Oeffnet den Steuerauswertungs-Dialog."""
        from src.gui.steuerauswertung_dialog import SteuerauswertungDialog
        dlg = SteuerauswertungDialog(self)
        dlg.exec()

    def _open_einheiten(self):
        """Oeffnet die Liste der gelernten Einheiten (Issue #313)."""
        from src.gui.einheiten_dialog import EinheitenDialog
        dlg = EinheitenDialog(self.db, self)
        dlg.exec()

    def _index_folder_dialog(self):
        """Dialog: Ordner zum Suchindex hinzufügen."""
        from PyQt6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFormLayout

        # Ordner auswählen
        folder = QFileDialog.getExistingDirectory(
            self, tr("Ordner zum Suchindex hinzufügen")
        )
        if not folder:
            return

        folder_path = Path(folder)

        # Optionen-Dialog
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Indexierungs-Optionen"))
        dlg.setMinimumWidth(400)
        form = QFormLayout(dlg)

        folder_label = QLabel(str(folder_path))
        folder_label.setWordWrap(True)
        folder_label.setStyleSheet("font-weight: bold;")
        form.addRow(tr("Ordner:"), folder_label)

        include_subfolders = QCheckBox(tr("Unterordner einbeziehen"))
        include_subfolders.setChecked(True)
        form.addRow(include_subfolders)

        use_llm = QCheckBox(tr("KI-Metadaten generieren (Zusammenfassung, Kategorie, ...)"))
        llm_available = bool(self.hybrid_classifier.is_llm_available())
        from src.ml.llm_provider import is_cloud_provider
        provider = (self.config.get("llm", {}) or {}).get("provider", "none")
        cloud = is_cloud_provider(provider)
        use_llm.setChecked(llm_available and not cloud)
        use_llm.setEnabled(llm_available)
        if not llm_available:
            use_llm.setToolTip(tr("Kein LLM konfiguriert - nur Textextraktion"))
        form.addRow(use_llm)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        form.addRow(buttons)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        # PDFs sammeln
        if include_subfolders.isChecked():
            from src.core.systemordner import liegt_in_systemordner
            pdf_files = [p for p in folder_path.rglob("*.pdf")
                         if not liegt_in_systemordner(p.parent.relative_to(folder_path))]
        else:
            pdf_files = list(folder_path.glob("*.pdf"))

        if not pdf_files:
            QMessageBox.information(self, tr("Keine PDFs"), tr("Keine PDF-Dateien in '{name}' gefunden.").format(name=folder_path.name))
            return

        if not use_llm.isChecked():
            # Ohne KI-Metadaten liest der Hintergrunddienst den Ordner (Phase 5): Textebene, OCR,
            # Metadaten aus den PDFs - die Oberflaeche bleibt frei
            self._index_folder_im_dienst(folder_path, len(pdf_files))
            return

        if cloud:
            name = self.hybrid_classifier.get_llm_provider_name() or provider
            antwort = QMessageBox.question(
                self, tr("Ordner zum Suchindex hinzufügen"),
                tr(
                    "{anzahl} PDFs gefunden.\n\n"
                    "Für jede PDF mit lesbarem Text gehen ein Textauszug und die unter "
                    "„Datenschutz“ bei „Vorschläge“ genannten Angaben an {name}. "
                    "Das kann je nach Tarif Kosten verursachen.\n\nJetzt starten?"
                ).format(anzahl=len(pdf_files), name=name),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if antwort != QMessageBox.StandardButton.Yes:
                return

        # Batch-Indexierung starten
        self._index_pdfs_batch(pdf_files, use_llm=True)

    def _index_folder_im_dienst(self, folder_path: Path, anzahl: int) -> None:
        """Startet ``pdfsm-dienst index --pfad`` fuer den Ordner als eigenen Prozess."""
        try:
            prozess = self.db.suchindex.lauf_starten(pfad=str(folder_path))
        except OSError as e:
            QMessageBox.warning(self, tr("Suchindex"), tr("Der Indexlauf konnte nicht gestartet werden:\n{e}").format(e=e))
            return
        if prozess is None:
            self.statusbar.showMessage(tr("Ein Indexlauf läuft bereits – der Ordner kommt beim nächsten Lauf dazu."),
                                       6000)
            return
        self.statusbar.showMessage(
            tr("Suchindex: {anzahl} PDFs in '{name}' werden im Hintergrund gelesen").format(anzahl=anzahl, name=folder_path.name), 6000
        )
        self.search_view.refresh_status()

    def _index_pdfs_batch(self, pdf_files: list[Path], use_llm: bool = False):
        """Indexiert eine Liste von PDFs in den Suchindex (mit Fortschrittsanzeige)."""
        from PyQt6.QtWidgets import QProgressDialog

        progress = QProgressDialog(
            tr("Indexiere PDFs..."), tr("Abbrechen"), 0, len(pdf_files), self
        )
        progress.setWindowTitle(tr("Suchindex aufbauen"))
        progress.setMinimumDuration(0)
        progress.setWindowModality(Qt.WindowModality.WindowModal)

        indexed = 0
        skipped = 0
        errors = 0

        for i, pdf_path in enumerate(pdf_files):
            if progress.wasCanceled():
                break

            progress.setValue(i)
            progress.setLabelText(tr("Analysiere: {name}\n({0}/{anzahl})").format(i + 1, name=pdf_path.name, anzahl=len(pdf_files)))
            QApplication.processEvents()

            try:
                # Text extrahieren
                from src.core.pdf_analyzer import PDFAnalyzer
                extracted_text = ""
                keywords = []
                detected_date = None

                try:
                    with PDFAnalyzer(pdf_path) as analyzer:
                        extracted_text = analyzer.extract_text() or ""
                        keywords = analyzer.extract_keywords() or []
                        dates = analyzer.extract_dates()
                        if dates:
                            d = dates[0]
                            detected_date = d.strftime("%Y-%m-%d") if hasattr(d, 'strftime') else str(d)
                except Exception as e:
                    print(f"Analyse-Fehler {pdf_path.name}: {e}")
                    errors += 1
                    continue

                # LLM-Metadaten holen (optional)
                metadata = {}
                if use_llm and extracted_text:
                    try:
                        from datetime import datetime
                        file_mtime = pdf_path.stat().st_mtime
                        file_date = datetime.fromtimestamp(file_mtime).strftime("%Y-%m-%d")

                        suggestions = self.hybrid_classifier.suggest_filename(
                            text=extracted_text,
                            current_filename=pdf_path.name,
                            keywords=keywords,
                            detected_date=detected_date,
                            use_llm=True,
                            file_date=file_date,
                            source_folder=source_folder_hint(pdf_path),
                        )
                        for s in suggestions:
                            if s.source == "llm" and s.metadata:
                                metadata = s.metadata
                                break
                    except Exception as e:
                        print(f"LLM-Fehler {pdf_path.name}: {e}")

                # Gelernte Korrespondent-Overrides anwenden
                korrespondent = metadata.get("korrespondent", "")
                if korrespondent:
                    learned = self.db.get_korrespondent_metadata(korrespondent)
                    if learned:
                        metadata.update(learned)

                # Relative Ordner-Position ermitteln
                target_folder = str(pdf_path.parent)

                # In Suchindex aufnehmen
                self.db.index_document(
                    file_path=str(pdf_path),
                    filename=pdf_path.name,
                    extracted_text=extracted_text,
                    keywords=", ".join(keywords) if keywords else "",
                    korrespondent=metadata.get("korrespondent", ""),
                    kategorie=metadata.get("subject", ""),
                    steuerjahr=metadata.get("steuerjahr", ""),
                    betrag=metadata.get("betrag", ""),
                    zusammenfassung=metadata.get("description", ""),
                    target_folder=target_folder,
                )

                # XMP-Metadaten in PDF schreiben (falls LLM-Daten vorhanden)
                if metadata:
                    self._write_pdf_metadata(pdf_path, pdf_path.name, keywords, metadata)

                indexed += 1

            except Exception as e:
                print(f"Indexierung Fehler {pdf_path.name}: {e}")
                errors += 1

        progress.setValue(len(pdf_files))

        # Ergebnis
        msg = tr("{indexed} PDFs indexiert").format(indexed=indexed)
        if skipped:
            msg += tr(", {skipped} übersprungen").format(skipped=skipped)
        if errors:
            msg += tr(", {errors} Fehler").format(errors=errors)
        if progress.wasCanceled():
            msg += " (abgebrochen)"

        total_indexed = self.db.get_search_index_count()
        self.statusbar.showMessage(tr("{msg} | Gesamt im Index: {total_indexed}").format(msg=msg, total_indexed=total_indexed), 5000)

        QMessageBox.information(
            self, tr("Indexierung abgeschlossen"),
            tr("{msg}\n\nGesamt im Suchindex: {total_indexed} Dokumente").format(msg=msg, total_indexed=total_indexed)
        )

    def _lade_scan_in_portionen(self):
        self._laden_in_portionen = True
        try:
            self.load_pdfs()
        finally:
            self._laden_in_portionen = False

    def refresh_view(self):
        """Aktualisiert die Ansicht."""
        self.statusbar.showMessage(tr("Aktualisiere..."))
        QApplication.processEvents()

        self._lade_scan_in_portionen()
        self.load_folders()

        self.statusbar.showMessage(tr("Ansicht aktualisiert"), 3000)

    def check_backup_status(self):
        """Zeigt den Backup-Hinweis (Menue). Macrium-Log-Parsing: Issue #14."""
        self.show_backup_hint(force=True)

    # === Anwendungsdaten sichern / wiederherstellen (Issue #98) ===

    @staticmethod
    def _documents_dir() -> str:
        from PyQt6.QtCore import QStandardPaths
        return QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        ) or str(Path.home())

    def backup_app_data(self):
        """Extras > Daten sichern: ZIP mit Datenbank, Cache, Modell und Einstellungen."""
        from src.utils.backup import create_backup, default_backup_name

        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Daten sichern"),
            str(Path(self._documents_dir()) / default_backup_name()),
            tr("ZIP-Archiv (*.zip)"),
        )
        if not path:
            return
        version = QApplication.applicationVersion() or ""
        QApplication.setOverrideCursor(Qt.CursorShape.BusyCursor)
        try:
            info = create_backup(self.config.data_dir, Path(path), version=version)
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, tr("Sicherung fehlgeschlagen"), str(e))
            return
        QApplication.restoreOverrideCursor()
        size_mb = info.total_bytes / (1024 * 1024)
        QMessageBox.information(
            self,
            tr("Daten gesichert"),
            tr(
                "{anzahl} Dateien ({size_mb:.1f} MB) gesichert nach:\n"
                "{path}\n\nEnthalten: Datenbank (Verlauf, Suchindex, Korrespondenten, "
                "Regeln), KI-Cache, ML-Modell und Einstellungen.\n\n"
                "Hinweis: Die Einstellungen enthalten Ihre API-Schlüssel – bewahren Sie das "
                "Archiv entsprechend geschützt auf."
            ).format(anzahl=len(info.entries), size_mb=size_mb, path=path),
        )
        self.statusbar.showMessage(tr("Daten gesichert: {name}").format(name=Path(path).name), 5000)

    def restore_app_data(self):
        """Extras > Daten wiederherstellen: ZIP vormerken, beim naechsten Start einspielen."""
        from src.utils.backup import PREVIOUS_DIR, inspect_backup, stage_restore

        path, _ = QFileDialog.getOpenFileName(
            self, tr("Sicherung wiederherstellen"), self._documents_dir(), tr("ZIP-Archiv (*.zip)")
        )
        if not path:
            return
        try:
            info = inspect_backup(Path(path))
        except Exception as e:
            QMessageBox.critical(self, tr("Keine gültige Sicherung"), str(e))
            return

        version = info.version or "unbekannt"
        answer = QMessageBox.question(
            self,
            tr("Sicherung wiederherstellen?"),
            tr(
                "Sicherung vom {created_display} (Version {version}, {anzahl} Dateien).\n\n"
                "Beim nächsten Start ersetzen diese Daten die aktuelle Datenbank, den "
                "KI-Cache, das Modell und die Einstellungen. Die bisherigen Dateien bleiben "
                "im Datenordner unter „{PREVIOUS_DIR}“ erhalten.\n\n"
                "PDF Sortier Meister wird dazu jetzt beendet. Fortfahren?"
            ).format(created_display=info.created_display, version=version, anzahl=len(info.entries), PREVIOUS_DIR=PREVIOUS_DIR),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            stage_restore(Path(path), self.config.data_dir)
        except Exception as e:
            QMessageBox.critical(self, tr("Wiederherstellung fehlgeschlagen"), str(e))
            return
        QMessageBox.information(
            self,
            tr("Wiederherstellung vorbereitet"),
            tr("Bitte PDF Sortier Meister jetzt neu starten – die Sicherung wird "
            "beim Start eingespielt."),
        )
        self.close()

    def show_first_steps_hint(self, force: bool = False) -> bool:
        """
        Erklaert den 3-Spalten-Workflow beim ersten Start (Issue #51).
        Erscheint vor dem Backup-Hinweis, bis der Nutzer "nicht mehr
        anzeigen" abhakt; ueber das Hilfe-Menue jederzeit erneut.
        Liefert True, wenn der Hinweis angezeigt wurde.
        """
        if not force and self.config.get("first_steps_hint_dismissed", False):
            return False
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(tr("Erste Schritte"))
        box.setText(tr("So sortieren Sie eine PDF in drei Schritten:"))
        box.setInformativeText(
            tr("1. Links: Ein PDF anklicken, um es auszuwählen.\n"
            "2. Mitte: Vorgeschlagenen Namen und Metadaten prüfen und bei "
            "Bedarf anpassen.\n"
            "3. Rechts: Auf einen Zielordner klicken - das PDF wird dorthin "
            "verschoben, umbenannt und die Metadaten werden gespeichert.\n\n"
            "Doppelklick auf einen Ordner im Baum (rechts) klappt ihn auf, "
            "ohne etwas zu verschieben. Rechtsklick > \"Ordner links öffnen\" "
            "zeigt ihn links an.")
        )
        dismiss = QCheckBox(tr("Diesen Hinweis nicht mehr anzeigen"))
        dismiss.setChecked(self.config.get("first_steps_hint_dismissed", False))
        box.setCheckBox(dismiss)
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.exec()
        self.config.set("first_steps_hint_dismissed", dismiss.isChecked())
        return True

    def check_backup_reminder(self) -> bool:
        """Fragt alle X Tage, ob ein Backup gemacht wurde (Issue #14).

        Liefert True, wenn die Frage gestellt wurde."""
        days = self.config.get("backup_check_days", 7)
        if not is_question_due(
            days,
            parse_date(self.config.get("backup_last_confirmed", "")),
            bool(self.config.get("backup_pending", False)),
            macrium_last_backup(),
        ):
            return False
        antwort = QMessageBox.question(
            self, tr("Backup-Erinnerung"),
            tr("Haben Sie in den letzten {0} Tagen ein Backup gemacht?").format(int(days)),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            self.confirm_backup_done()
        else:
            self.config.set("backup_pending", True)
            self.backup_status_label.setVisible(True)
        return True

    def confirm_backup_done(self):
        """Backup bestaetigt: Datum speichern, Statusleisten-Hinweis ausblenden."""
        from datetime import datetime
        self.config.set("backup_last_confirmed", datetime.now().isoformat(timespec="seconds"))
        self.config.set("backup_pending", False)
        self.backup_status_label.setVisible(False)

    def show_backup_hint(self, force: bool = False) -> bool:
        """
        Erinnert daran, dass die App Dateien veraendert und ein Backup
        ratsam ist (Issue #7). Erscheint beim Start, bis der Nutzer
        "nicht mehr anzeigen" abhakt; ueber das Menue jederzeit erneut.
        Liefert True, wenn der Hinweis angezeigt wurde.
        """
        if not force and self.config.get("backup_hint_dismissed", False):
            return False
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(tr("Backup empfohlen"))
        box.setText(tr("PDF Sortier Meister verschiebt, benennt um und schreibt Metadaten "
                    "direkt in Ihre PDF-Dateien."))
        box.setInformativeText(
            tr("Legen Sie regelmäßig ein Backup Ihres Arbeitsordners an - z.B. per "
            "Cloud-Sync (OneDrive, Dropbox) oder einem Backup-Programm wie "
            "Macrium Reflect.\n\n"
            "Rückgängig (Strg+Z) hilft bei Ausrutschern, ersetzt aber kein Backup.")
        )
        dismiss = QCheckBox(tr("Diesen Hinweis nicht mehr anzeigen"))
        dismiss.setChecked(self.config.get("backup_hint_dismissed", False))
        box.setCheckBox(dismiss)
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.exec()
        self.config.set("backup_hint_dismissed", dismiss.isChecked())
        return True

    def show_support_hint(self, force: bool = False) -> bool:
        """Zeigt den Unterstuetzen-Dialog (Issue #115).

        Automatisch nur, wenn ``support.should_show`` es erlaubt (ab 50
        sortierten Dokumenten, danach alle 30 Tage). Gezaehlt wird die
        Sortierhistorie (``Database.get_entry_count``). Ueber das Hilfe-Menue
        jederzeit mit ``force=True``.
        """
        from datetime import date

        from src.core import support
        from src.gui.support_dialog import SupportDialog
        from src.utils.database import get_database

        if not force:
            try:
                sorted_count = get_database().get_entry_count()
            except Exception:
                return False
            if not support.should_show(self.config, sorted_count, date.today()):
                return False
        SupportDialog(self.config, self).exec()
        support.mark_shown(self.config, date.today())
        return True

    # ------------------------------------------------------------------ #
    # Update-Pruefung (Issue #73)
    # ------------------------------------------------------------------ #

    def schedule_update_check(self, delay_ms: int = 3000) -> bool:
        """Plant die automatische Update-Pruefung kurz nach dem Start.

        Returns:
            True, wenn eine Pruefung geplant wurde (Einstellung aktiv).
        """
        if not self.config.get("update_check_enabled", True):
            return False
        QTimer.singleShot(delay_ms, lambda: self.check_for_updates(manual=False))
        return True

    def check_for_updates(self, manual: bool = False) -> None:
        """Startet die Update-Pruefung im Hintergrund.

        Args:
            manual: True bei Aufruf ueber das Hilfe-Menue - dann wird auch
                    "keine neue Version" bzw. ein Fehler als Dialog gemeldet.
        """
        if self._update_thread is not None and self._update_thread.isRunning():
            if manual:
                self.statusbar.showMessage(tr("Update-Prüfung läuft bereits..."), 3000)
            return
        from src.main import __version__

        thread = _UpdateCheckThread(__version__, self)
        thread.result_ready.connect(
            lambda info, error, m=manual: self._on_update_check_finished(info, error, m)
        )
        self._update_thread = thread
        if manual:
            self.statusbar.showMessage(tr("Suche nach Updates..."), 5000)
        thread.start()

    def _on_update_check_finished(self, info: Optional[UpdateInfo], error: str,
                                  manual: bool = False) -> None:
        """Verarbeitet das Ergebnis der Update-Pruefung im GUI-Thread."""
        from src.main import __version__

        if error:
            logging.getLogger(f"pdf_sortier_meister.{__name__}").info("Update-Pruefung fehlgeschlagen: %s", error)
            if manual:
                QMessageBox.warning(
                    self,
                    tr("Update-Prüfung fehlgeschlagen"),
                    tr(
                        "Die Update-Prüfung konnte nicht durchgeführt werden:\n"
                        "{error}\n\nBitte prüfen Sie Ihre Internetverbindung oder versuchen "
                        "Sie es später erneut."
                    ).format(error=error),
                )
            return

        if info is None:
            if manual:
                QMessageBox.information(
                    self,
                    tr("Kein Update verfügbar"),
                    tr("Sie verwenden bereits die aktuelle Version {version}.").format(version=__version__),
                )
            return

        skipped = self.config.get("update_skipped_version", "")
        if not manual and info.version == skipped:
            # Nutzer hat diese Version bewusst ausgeblendet - nicht nerven.
            logging.getLogger(f"pdf_sortier_meister.{__name__}").info(
                "Update %s verfuegbar, vom Nutzer uebersprungen", info.version
            )
            return

        self._available_update = info
        self.update_status_label.setText(tr("Update: v{version} verfügbar").format(version=info.version))
        self.update_status_label.setVisible(True)
        self._show_update_dialog(info)

    def _show_available_update(self) -> None:
        """Doppelklick auf den Statusleisten-Hinweis: Dialog erneut zeigen."""
        if self._available_update is not None:
            self._show_update_dialog(self._available_update)

    def _show_update_dialog(self, info: UpdateInfo) -> None:
        """Zeigt den Update-Dialog (Download-Seite / Überspringen / Später)."""
        from src.main import __version__

        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(tr("Update verfügbar"))
        box.setText(
            tr(
                "<b>Version {version}</b> von PDF Sortier Meister ist "
                "verfügbar.<br>Installiert ist Version {version2}."
            ).format(version=info.version, version2=__version__)
        )
        hint = (
            tr("Auf der Download-Seite finden Sie den Installer und die Liste der "
            "Änderungen. Installieren Sie die neue Version einfach über die "
            "bestehende - Ihre Einstellungen und Lerndaten bleiben erhalten.")
        )
        if info.asset_name:
            hint += tr("\n\nDatei für Ihr System: {asset_name}").format(asset_name=info.asset_name)
        box.setInformativeText(hint)
        if info.notes:
            box.setDetailedText(info.notes)

        download_btn = box.addButton(tr("Download-Seite öffnen"), QMessageBox.ButtonRole.AcceptRole)
        skip_btn = box.addButton(tr("Diese Version überspringen"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(tr("Später"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(download_btn)
        box.exec()

        clicked = box.clickedButton()
        if clicked is download_btn:
            adresse_oeffnen(info.page_url)
        elif clicked is skip_btn:
            self._skip_update(info)

    def _skip_update(self, info: UpdateInfo) -> None:
        """Blendet diese Version bis zum naechsten Release aus."""
        self.config.set("update_skipped_version", info.version)
        self._available_update = None
        self.update_status_label.setVisible(False)
        self.statusbar.showMessage(
            tr(
                "Version {version} wird übersprungen (Hilfe > Nach Updates suchen zeigt sie "
                "erneut)."
            ).format(version=info.version),
            5000,
        )

    def open_setup_wizard(self):
        """Oeffnet den Einrichtungs-Assistenten (auch nachtraeglich nutzbar)."""
        wizard = SetupWizard(self)
        wizard.exec()
        # Scan-Ordner, Zielordner und LLM-Status aktualisieren (Closes #61, #64):
        # initial_load() laedt beides neu, nicht nur die PDFs.
        self.initial_load()
        self._on_settings_changed()

    def open_settings(self):
        """Öffnet den Einstellungsdialog."""
        self._open_settings_dialog()

    def open_filename_settings(self):
        """Einstellungen direkt auf dem Tab "Dateinamen" (Muster bearbeiten)."""
        self._open_settings_dialog(tab=tr("Dateinamen"))

    def _open_settings_dialog(self, tab: str | None = None, zeigen: tuple[str, str, str] | None = None):
        dialog = SettingsDialog(self, example_values_provider=self.detail_panel.vorschau_werte)
        dialog.settings_changed.connect(self._on_settings_changed)
        if tab:
            dialog.show_tab(tab)
        if zeigen:
            dialog.zeige_einstellung(*zeigen)
        dialog.exec()
        self._scan_favorit_abgleichen()  # Scan-Ordner evtl. geaendert (Issue #636)

    def zeige_einstellung(self, reiter: str, gruppe: str = "", feld: str = "") -> None:
        """Öffnet die Einstellungen an einer Stelle und markiert sie rot (Issue #336)."""
        self._open_settings_dialog(zeigen=(reiter, gruppe, feld))

    def _einstellungs_orte(self) -> list:
        """Reiter, Gruppen und Beschriftungen der Einstellungen, einmal je Sitzung gelesen.

        Dafür wird das Einstellungsfenster einmal gebaut, aber nicht gezeigt.
        """
        if self._einstellungs_orte_liste is None:
            from src.gui.einstellungen_suche import orte_sammeln

            dialog = SettingsDialog(self)
            try:
                self._einstellungs_orte_liste = orte_sammeln(dialog.tab_widget)
            finally:
                dialog.deleteLater()
        return self._einstellungs_orte_liste

    def _on_settings_changed(self):
        """Wird aufgerufen wenn Einstellungen geändert wurden."""
        # Hybrid-Klassifikator neu initialisieren
        self.hybrid_classifier._init_llm_provider()
        self._llm_connection = None  # anderer Provider/Server: neu pruefen
        self._llm_request_error = None
        # Issue #596: Anbieter vielleicht gewechselt - der Hinweis passt dann nicht mehr
        self.hinweis_ohne_grafikkarte.hide()
        # Eigenes Chat-Modell (Issue #166/#167): Cache verwerfen, Chat informieren.
        # provider_geaendert() entsteht parallel in der ChatView - getattr-defensiv.
        self._chat_llm_provider = None
        self._chat_llm_key = None
        self._chat_llm_grund = ""
        # Neue ChatConfig (Schnellfragen, Werkzeuge, Chat-Modell) in den Chat
        konfig_geaendert = getattr(self.chat_view, "konfig_geaendert", None)
        if callable(konfig_geaendert):
            konfig_geaendert(self.config.get_chat_config())
        else:  # aeltere ChatView ohne die Methode
            provider_geaendert = getattr(self.chat_view, "provider_geaendert", None)
            if callable(provider_geaendert):
                provider_geaendert()
        self.chat_view.refresh_llm_status()
        self._update_llm_status()
        self._check_llm_connection()
        # Vorschlaege an geaenderte Einstellungen (Muster, Fristen, Kontoauszuege) angleichen
        self.detail_panel.refresh_settings()
        # Reiter „Suche“: Suche ein-/ausgeschaltet, anderer Speicherort
        self.search_view.refresh_settings()
        # Issue #306: Hinweis bei doppelten Dateien ein-/ausgeschaltet
        self._doppelte_im_ordner.einstellung_geaendert()
        self.statusbar.showMessage(tr("Einstellungen gespeichert"), 3000)
        # KI-Vorabfrage neu anstossen: PDFs, die ohne verfuegbares LLM
        # uebersprungen wurden, werden jetzt eingereiht.
        self._last_llm_error = None
        if self.pdf_widgets and self.hybrid_classifier.is_llm_available():
            self._start_pre_caching([w.pdf_path for w in self.pdf_widgets])
        else:
            self._update_cache_status()

    LLM_STATUS_RED = "$rot_text_status"

    def _llm_health(self):
        """Zustand des KI-Assistenten fuer Statusleiste und Details-Dialog.

        Liefert (zustand, hinweis): zustand ist "aus", "pruefen", "bereit" oder
        "fehler"; hinweis (nur bei "fehler") sagt verstaendlich, was los ist
        und was der Nutzer tun kann. Ein echter Fehler einer KI-Anfrage zaehlt
        mehr als die Minutenpruefung: Ollama kann z.B. antworten und Modelle
        auflisten, sie aber nicht laden (fehlender llama-server).
        """
        hc = self.hybrid_classifier
        if not hc.is_llm_available():
            return "aus", None
        from src.ml.llm_hinweis import ki_hinweis
        provider = hc.get_llm_provider_name()
        model = hc.get_llm_model_name()
        request_error = getattr(self, "_llm_request_error", None)
        if request_error:
            return "fehler", ki_hinweis(provider, request_error, model)
        if not hc.llm_connection_checkable():
            return "bereit", None
        connection = self._llm_connection
        if connection is None:
            return "pruefen", None
        if connection[0]:
            return "bereit", None
        return "fehler", ki_hinweis(provider, connection[1], model)

    def _chat_provider(self):
        """Provider des eigenen Chat-Modells (Issue #166/#167); None = Modell der Sortierung.

        Quelle fuer ``ChatView.chat_provider_quelle``. Die Instanz wird ueber das
        Dict aus ``Config.get_chat_llm_config()`` gecacht und erst nach einer
        Aenderung neu gebaut (``_on_settings_changed`` verwirft den Cache).
        Konnte keine gebaut werden (Einwilligung, Key, Konstruktorfehler), steht
        der Grund-Code in ``self._chat_llm_grund``; ``grund_text()`` uebersetzt
        ihn fuer die Oberflaeche. Wirft nie.
        """
        cfg = self.config.get_chat_llm_config()
        if cfg is None:
            self._chat_llm_provider = None
            self._chat_llm_key = None
            self._chat_llm_grund = ""
            return None
        if cfg != self._chat_llm_key:
            provider, grund = erzeuge_provider(cfg)
            self._chat_llm_provider = provider
            self._chat_llm_grund = grund
            self._chat_llm_key = dict(cfg)
        return self._chat_llm_provider

    def _chat_status_zusatz(self) -> tuple[str, str]:
        """Zusatz der LLM-Statusanzeige, wenn der Chat ein eigenes Modell hat (Issue #166/#167).

        Returns:
            (Anhang fuer den Text der Statusleiste, Zeile fuer den Tooltip);
            beides leer, wenn der Chat das Modell der Sortierung nutzt.
        """
        try:
            cfg = self.config.get_chat_llm_config()
        except Exception:  # noqa: BLE001 - Anzeige darf nie scheitern
            cfg = None
        if not cfg:
            return "", ""
        name = provider_anzeigename(cfg.get("provider", ""))
        provider = self._chat_provider()
        if provider is None:
            grund = grund_text(self._chat_llm_grund) or tr("Kein KI-Anbieter eingestellt.")
            return tr(" · Chat: {name} (aus)").format(name=name), tr("Chat: {name} – nicht aktiv. {grund}").format(name=name, grund=grund)
        try:
            verfuegbar = bool(provider.is_available())
        except Exception:  # noqa: BLE001 - Anzeige darf nie scheitern
            verfuegbar = False
        if not verfuegbar:
            # Der Chat nimmt dann das Modell der Sortierung (ChatView._llm_provider_fuer_chat)
            return (tr(" · Chat: {name} (aus)").format(name=name),
                    tr(
                        "Chat: {name} – Anbieter nicht verfügbar (Paket oder API-Key fehlt); "
                        "der Chat nutzt das Modell der Sortierung."
                    ).format(name=name))
        model_full = modell_name(provider, cfg.get("model", ""))
        model_short = modell_name(provider, cfg.get("model", ""), short=True)
        text = tr(" · Chat: {name}/{model_short}").format(name=name, model_short=model_short) if model_short else tr(" · Chat: {name}").format(name=name)
        tip = tr("Chat: {name}, Modell: {model_full}").format(name=name, model_full=model_full) if model_full else tr("Chat: {name}").format(name=name)
        return text, tip

    def _update_llm_status(self):
        """Aktualisiert die LLM-Statusanzeige (Farbe, Text, Tooltip)."""
        health, hinweis = self._llm_health()
        # Eigenes Chat-Modell (Issue #166/#167) - getattr-defensiv, weil Tests
        # Fenster-Attrappen nur mit einzelnen MainWindow-Methoden bauen
        zusatz = getattr(self, "_chat_status_zusatz", None)
        chat_text, chat_tip = zusatz() if callable(zusatz) else ("", "")
        chat_zeile = f"\n{chat_tip}" if chat_tip else ""
        if health != "aus":
            provider = self.hybrid_classifier.get_llm_provider_name()
            model_short = self.hybrid_classifier.get_llm_model_name(short=True)
            model_full = self.hybrid_classifier.get_llm_model_name()
            # z.B. "LLM: OpenRouter/glm-5.3-flash" - das Modell entscheidet
            # ueber Tempo und Qualitaet, deshalb gehoert es in die Anzeige
            text = tr("LLM: {provider}/{model_short}").format(provider=provider, model_short=model_short) if model_short else f"LLM: {provider}"
            detail = tr("{provider}, Modell: {model_full}").format(provider=provider, model_full=model_full) if model_full else provider
            if health == "pruefen":
                color = "$grau_hinweis"
                state = tr("KI-Assistent eingerichtet ({detail}).\nVerbindung wird geprüft …").format(detail=detail)
            elif health == "bereit":
                color = "$gruen_status"
                state = tr("KI-Assistent bereit ({detail}).").format(detail=detail)
            else:
                color = self.LLM_STATUS_RED
                text = f"⚠ {text}"
                state = (tr(
                    "Die KI funktioniert gerade nicht ({detail}).\n\n"
                    "Problem: {problem}\nAbhilfe: {abhilfe}"
                ).format(detail=detail, problem=hinweis.problem, abhilfe=hinweis.abhilfe))
            self.llm_status_label.setText(text + chat_text)
            stil(self.llm_status_label, f"color: {color};")
            self.llm_status_label.setToolTip(
                tr("{state}{chat_zeile}\n\nDoppelklick zeigt Details zur Hintergrund-Analyse "
                   "(dort auch „Einstellungen öffnen“).").format(state=state, chat_zeile=chat_zeile)
            )
        else:
            from src.ml.llm_provider import is_cloud_provider
            llm_cfg = self.config.get_llm_config()
            if (is_cloud_provider(llm_cfg.get("provider", "none"))
                    and not llm_cfg.get("cloud_consent", False)):
                reason = tr("Keine Einwilligung zur Datenübertragung erteilt.")
            else:
                reason = tr("Nicht konfiguriert.")
            self.llm_status_label.setText(tr("LLM: Aus{chat_text}").format(chat_text=chat_text))
            stil(self.llm_status_label, "color: $grau_hinweis;")
            self.llm_status_label.setToolTip(
                tr(
                    "KI-Assistent deaktiviert. {reason}{chat_zeile}\n"
                    "Doppelklick zeigt Details zur Hintergrund-Analyse (dort auch „Einstellungen öffnen“)."
                ).format(reason=reason, chat_zeile=chat_zeile)
            )

    def _on_llm_check_tick(self):
        """Minuten-Takt: Erreichbarkeit pruefen; nach einem KI-Fehler zusaetzlich
        eine gescheiterte PDF erneut anfragen, damit sich die Anzeige nach der
        Behebung (z.B. Ollama neu installiert) von selbst wieder erholt."""
        if self._llm_request_error and self.hybrid_classifier.is_llm_available():
            if self.config.get("llm_precache_enabled", True):
                self.pdf_cache.retry_one_failed_llm()
        self._check_llm_connection()

    def _check_llm_connection(self):
        """Prueft im Hintergrund, ob der lokale LLM-Server (Ollama, Strata) antwortet."""
        if not self.hybrid_classifier.llm_connection_checkable():
            return
        import threading

        self._llm_check_generation += 1
        generation = self._llm_check_generation
        classifier = self.hybrid_classifier

        def _run():
            try:
                result = classifier.check_llm_connection()
            except Exception as e:  # noqa: BLE001
                result = (False, tr("Fehler: {e}").format(e=e))
            try:
                self._llm_connection_checked.emit(generation, result)
            except RuntimeError:
                pass  # Fenster bereits geschlossen

        threading.Thread(target=_run, name="llm-ping", daemon=True).start()

    def _on_llm_connection_checked(self, generation: int, result):
        """Ergebnis der Erreichbarkeitspruefung (GUI-Thread)."""
        if generation != self._llm_check_generation:
            return  # inzwischen neu gestartet (z.B. Einstellungen geaendert)
        self._llm_connection = result
        # Issue #431 - getattr-defensiv, weil Tests Fenster-Attrappen nur mit
        # einzelnen MainWindow-Methoden bauen
        vergessen = getattr(self, "_veralteten_verbindungsfehler_vergessen", None)
        if result and result[0] and callable(vergessen):
            vergessen()
        self._update_llm_status()

    def _veralteten_verbindungsfehler_vergessen(self) -> bool:
        """Vergisst einen gemerkten Fehler „Server läuft nicht“, wenn er wieder antwortet (Issue #431).

        Bisher blieb der Fehler einer KI-Anfrage stehen, bis wieder eine Analyse
        gelang - auch wenn Ollama laengst lief (Fenster „Hintergrund-Analyse“ und
        Statusleiste widersprachen sich). Nur Verbindungsfehler: ein fehlendes oder
        abgestuerztes Modell bleibt gemerkt. Danach wird eine gescheiterte PDF neu
        angefragt; gelingt das, folgen die uebrigen von selbst.

        Returns:
            True, wenn ein Fehler vergessen wurde.
        """
        from src.ml.llm_hinweis import ki_hinweis
        hc = self.hybrid_classifier
        provider = hc.get_llm_provider_name()
        model = hc.get_llm_model_name()

        def veraltet(fehler) -> bool:
            return bool(fehler) and ki_hinweis(provider, fehler, model).art == "laeuft_nicht"

        geaendert = False
        if veraltet(getattr(self, "_llm_request_error", None)):
            self._llm_request_error = None
            geaendert = True
        letzter = getattr(self, "_last_llm_error", None)
        if letzter and veraltet(letzter[1]):
            self._last_llm_error = None
            self._llm_success_since_error = False
            geaendert = True
        if not geaendert:
            return False
        if hc.llm_connection_checkable():
            self._llm_connection = (True, "")
        self._update_llm_status()
        self._update_cache_status()
        if hc.is_llm_available() and self.config.get("llm_precache_enabled", True):
            self.pdf_cache.retry_one_failed_llm()
        return True

    def _set_llm_reachable(self, reachable: bool):
        """Echte KI-Antwort bzw. -Fehler: Anzeige sofort anpassen."""
        if reachable:
            changed = self._llm_request_error is not None
            self._llm_request_error = None
            if (self.hybrid_classifier.llm_connection_checkable()
                    and (self._llm_connection is None or not self._llm_connection[0])):
                self._llm_connection = (True, "")
                changed = True
            if changed:
                self._update_llm_status()
        else:
            self._update_llm_status()
            self._check_llm_connection()

    def show_about(self):
        """Zeigt den Über-Dialog an."""
        from src.main import __version__
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QPushButton
        from PyQt6.QtCore import Qt

        # LLM-Status ermitteln
        llm_status = tr("Nicht konfiguriert")
        if self.hybrid_classifier.is_llm_available():
            llm_status = self.hybrid_classifier.get_llm_provider_name()

        # Lernstatistik holen
        try:
            from src.utils.database import get_database
            db = get_database()
            learn_count = db.get_entry_count()
        except Exception:
            learn_count = 0

        # Dialog erstellen
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("Über PDF Sortier Meister"))
        dialog.setFixedSize(450, 600)

        layout = QVBoxLayout(dialog)
        layout.setSpacing(15)

        # Titel und Version
        title_label = QLabel(
            css(tr("<h2>PDF Sortier Meister</h2><p style='color: $grau_66;'>Version {version}</p>")).format(version=__version__)
        )
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)

        # Beschreibung
        desc_label = QLabel(
            tr("Ein intelligentes Programm zum Sortieren und<br>"
            "Umbenennen von gescannten PDF-Dokumenten.")
        )
        desc_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc_label)

        # Issue #386: Vorschaubild des Musikvideos, ein Klick oeffnet es bei YouTube
        video = musikvideo_vorschau(dialog)
        if video is not None:
            layout.addWidget(video, 0, Qt.AlignmentFlag.AlignCenter)

        # Status-Info
        status_label = QLabel(
            tr(
                "<table style='margin: "
                "10px;'><tr><td><b>LLM-Provider:</b></td><td>{llm_status}</td></tr><tr><td><b>Gelernte "
                "Zuordnungen:</b></td><td>{learn_count}</td></tr></table>"
            ).format(llm_status=llm_status, learn_count=learn_count)
        )
        status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(status_label)

        from src.core.support import supporter_label
        supporter_text = supporter_label(self.config)
        if supporter_text:
            supporter = QLabel(tr("<b>{supporter_text}</b> - danke!").format(supporter_text=supporter_text))
            supporter.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(supporter)

        # GitHub-Link
        github_label = QLabel(
            tr('<p><b>GitHub:</b> '
            '<a href="https://github.com/Josi-create/PDF_Sortier_Meister">'
            'github.com/Josi-create/PDF_Sortier_Meister</a></p>')
        )
        github_label.setOpenExternalLinks(True)
        github_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(github_label)

        # Lizenz
        license_label = QLabel(
            css(tr("<p style='color: $grau_66; font-size: 11px;'>"
            "<b>Lizenz:</b> GPL-3.0-or-later<br>"
            "Copyright (c) 2024-2026<br>"
            "Freie Software - Open Source. Lizenztext: "
            '<a href="https://www.gnu.org/licenses/gpl-3.0.html">gnu.org/licenses/gpl-3.0</a></p>'))
        )
        license_label.setOpenExternalLinks(True)
        license_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(license_label)

        # Log-Pfad (für Support)
        from src.utils.logging_config import get_log_file_path
        log_path = get_log_file_path()
        log_label = QLabel(
            css(tr("<p style='color: $grau_99; font-size: 10px;'>Log-Datei: {log_path}</p>")).format(log_path=log_path)
        )
        log_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        log_label.setWordWrap(True)
        layout.addWidget(log_label)

        layout.addStretch()

        # OK-Button
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        ok_button = QPushButton(tr("OK"))
        ok_button.setFixedWidth(80)
        ok_button.clicked.connect(dialog.accept)
        button_layout.addWidget(ok_button)
        button_layout.addStretch()
        layout.addLayout(button_layout)

        dialog.exec()


# Issue #386: Musikvideo „Sort It, Meister“ im Über-Fenster. Adresse nur hier aendern.
MUSIKVIDEO_URL = "https://www.youtube.com/watch?v=ecXdlILPUic"
MUSIKVIDEO_BILD = Path(__file__).resolve().parent / "bilder" / "musikvideo-vorschau.png"
MUSIKVIDEO_BREITE = 320  # logische Pixel, 16:9


class _BildLink(QLabel):
    """Bild, das wie ein Link wirkt: Handzeiger, Tooltip, Klick oeffnet ``url`` im Browser."""

    def __init__(self, url: str, parent=None) -> None:
        super().__init__(parent)
        self.url = url
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tr("Musikvideo „Sort It, Meister“ bei YouTube ansehen") + "\n" + url)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt-Name
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            adresse_oeffnen(self.url)
        super().mouseReleaseEvent(event)


def musikvideo_vorschau(parent=None) -> Optional[QLabel]:
    """Vorschaubild des Musikvideos fuer das Über-Fenster; None, wenn das Bild fehlt."""
    dpr = parent.devicePixelRatioF() if parent is not None else 1.0
    doppelt = MUSIKVIDEO_BILD.with_name(MUSIKVIDEO_BILD.stem + "@2x" + MUSIKVIDEO_BILD.suffix)
    quelle = doppelt if dpr > 1 and doppelt.exists() else MUSIKVIDEO_BILD
    bild = QPixmap(str(quelle))
    if bild.isNull():
        return None
    breite = round(MUSIKVIDEO_BREITE * dpr)
    bild = bild.scaledToWidth(breite, Qt.TransformationMode.SmoothTransformation)
    bild.setDevicePixelRatio(dpr)
    label = _BildLink(MUSIKVIDEO_URL, parent)
    label.setPixmap(bild)
    label.setFixedSize(MUSIKVIDEO_BREITE, round(MUSIKVIDEO_BREITE * 9 / 16))
    label.setScaledContents(False)
    return label


def _bezug_metadaten(meta: dict) -> dict:
    """KI-Metadaten (kanonische Schluessel) auf die Felder des Chat-Bezugs abbilden (Issue #148)."""
    from src.core.platzhalter import ist_platzhalter

    def wert(*schluessel):
        for s in schluessel:
            v = meta.get(s)
            if not ist_platzhalter(v):
                return str(v).strip()
        return ""

    felder = {
        "korrespondent": wert("korrespondent"),
        "kategorie": wert("kategorie", "subject"),
        "steuerjahr": wert("steuerjahr"),
        "betrag": wert("betrag", "betrag_brutto"),
    }
    return {k: v for k, v in felder.items() if v}
