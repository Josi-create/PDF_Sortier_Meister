"""
Einstellungsdialog für PDF Sortier Meister

Ermöglicht die Konfiguration von LLM-Providern und anderen Einstellungen.

GPL-3.0-or-later - Copyright (c) 2026
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QLineEdit, QComboBox, QPushButton,
    QGroupBox, QCheckBox, QMessageBox, QTabWidget,
    QWidget, QSpinBox, QDoubleSpinBox, QRadioButton,
    QButtonGroup, QPlainTextEdit, QScrollArea, QStyle, QCompleter, QMenu
)
from PyQt6.QtCore import QEvent, QObject, QPoint, QSize, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QKeySequence, QShortcut

import re
import sys
import threading
from pathlib import Path

from src.core import scan_programm
from src.gui import scan_eingang
from src.gui import farben
from src.gui.farben import stil
from src.gui.einstellungen_suche import EinklappGruppe, EinstellungsSuche
from src.gui.mausrad_schutz import mausrad_schuetzen
from src.core import ki_sprache
from src.i18n import AUTO, available_languages, tr
from src.core.entzerren import TONWERT_NAMEN, TONWERT_STANDARD, TONWERTE
from src.gui.original_wegraeumen import AKTIONEN, antwort_speichern, gespeicherte_antwort
from src.search import mcp_einrichtung
from src.utils.config import get_config
from src.utils.pdf_open import OPEN_MODE_CUSTOM, OPEN_MODES, normalize_open_mode
from src.ml.llm_provider import is_cloud_provider
from src.rag.bezug import SCHNELLFRAGEN, schnellfragen_aus_text


def _modellsuche_einrichten(combo: QComboBox) -> None:
    """Macht eine editierbare Modell-Auswahl durchsuchbar (#293).

    Tippen zeigt nur die Einträge, die den Text irgendwo im Namen enthalten,
    ohne Rücksicht auf Groß-/Kleinschreibung. Der Completer arbeitet direkt
    auf dem Modell der Auswahl, bleibt also nach ``clear()``/``addItems()``
    aktuell.
    """
    completer = QCompleter(combo.model(), combo)
    completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    completer.setFilterMode(Qt.MatchFlag.MatchContains)
    completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    completer.setMaxVisibleItems(15)
    combo.setCompleter(completer)


class _ModellAuswahl(QComboBox):
    geoeffnet = pyqtSignal()
    laedt = False
    geladen = False

    def verwerfen(self):
        self.geladen = False

    def showPopup(self):
        super().showPopup()
        self.geoeffnet.emit()


class _Hintergrund(QObject):
    """Fuehrt eine Funktion in einem Python-Thread aus und liefert das Ergebnis im GUI-Thread.

    Fuer ``claude mcp get``/``add`` (Gruppe „KI-Assistenten (MCP)“), die einige Sekunden
    brauchen. Ist der Dialog beim Ende schon geschlossen, verfaellt das Ergebnis.
    """

    _fertig = pyqtSignal(object, object)

    def __init__(self, parent: QObject):
        super().__init__(parent)
        self._fertig.connect(self._ausliefern)

    def starten(self, funktion, rueckruf) -> None:
        def lauf():
            try:
                ergebnis = funktion()
            except Exception as exc:  # noqa: BLE001 - Fehler als Ergebnis in den GUI-Thread
                ergebnis = exc
            try:
                self._fertig.emit(rueckruf, ergebnis)
            except RuntimeError:
                pass  # Dialog (und damit dieses Objekt) ist schon geloescht

        threading.Thread(target=lauf, daemon=True, name="pdfsm-mcp-einrichtung").start()

    @pyqtSlot(object, object)
    def _ausliefern(self, rueckruf, ergebnis) -> None:
        rueckruf(ergebnis)


class _SichtbarLabel(QLabel):
    """Text, der im sichtbaren Teil eines Rollbereichs umbricht (Issue #623).

    Breite Zeilen anderswo im Reiter (Modellauswahl) machen den Inhalt breiter als ein
    schmales Fenster; gewoehnlicher umbrochener Text liefe dann rechts aus dem Bild.
    Linksbuendig ins Layout legen: Die Breite kommt aus ``sizeHint``. Die Mindestbreite
    bleibt unberuehrt, sonst wuechse der Inhalt mit jeder Anpassung weiter.
    """

    def __init__(self, text: str):
        super().__init__(text)
        self.setWordWrap(True)
        self._breite = 0  # 0 = noch kein Rollbereich
        self._scroll: QScrollArea | None = None

    def folge(self, scroll: QScrollArea) -> None:
        """Richtet die Breite ab jetzt nach dem sichtbaren Teil von ``scroll``."""
        self._scroll = scroll
        scroll.viewport().installEventFilter(self)

    def eventFilter(self, objekt, event):
        if event.type() == QEvent.Type.Resize:
            self._anpassen()
        return False

    def moveEvent(self, event):
        super().moveEvent(event)
        self._anpassen()

    def _anpassen(self) -> None:
        if self._scroll is None:
            return
        links = self.mapTo(self._scroll.widget(), QPoint(0, 0)).x()
        breite = max(1, self._scroll.viewport().width() - 2 * links)  # rechts derselbe Rand
        if breite != self._breite:
            self._breite = breite
            self.updateGeometry()

    def sizeHint(self) -> QSize:
        if not self._breite:
            return super().sizeHint()
        return QSize(self._breite, super().heightForWidth(self._breite))

    def heightForWidth(self, breite: int) -> int:
        return super().heightForWidth(min(breite, self._breite) if self._breite else breite)


class SettingsDialog(QDialog):
    """Dialog für Anwendungseinstellungen."""

    # Signal wenn Einstellungen geändert wurden
    settings_changed = pyqtSignal()

    # Provider-Combo: (provider_id, Anzeigetext) in Anzeige-Reihenfolge.
    # Ollama (lokal, kein Key) zuerst, "Ohne KI" ganz unten (Issue #67 -
    # KI ist ein Hauptfeature, nicht "optional"). Kein hartkodierter Index
    # mehr noetig - siehe _provider_id_at()/_index_for_provider().
    _LLM_PROVIDERS: list[tuple[str, str]] = [
        ("ollama", tr("Ollama (lokal auf diesem Rechner, empfohlen — kein API-Key nötig)")),
        ("ollama_cloud", tr("Ollama Cloud (Ollama-Modelle in der Cloud, API-Key)")),
        ("strata", tr("Strata (lokaler Modell-Server, OpenAI-kompatibel, eigener Key)")),
        ("lmstudio", tr("LM Studio (lokal auf diesem Rechner, kein API-Key nötig)")),
        ("openrouter", tr("OpenRouter (viele Modelle, ein API-Key)")),
        ("poe", tr("Poe.com (viele KI-Modelle, ein API-Key)")),
        ("claude", tr("Anthropic Claude")),
        ("openai", tr("OpenAI GPT")),
        ("none", tr("Ohne KI-Assistent (nur einfache lokale Stichwort-Zuordnung — stark eingeschränkt)")),
    ]
    _LLM_PROVIDER_INDEX = {pid: i for i, (pid, _) in enumerate(_LLM_PROVIDERS)}
    # Provider-Combo des eigenen Chat-Modells (Issue #166/#167): dieselben
    # Anbieter ohne "Ohne KI" - abgeschaltet wird das eigene Modell ueber die
    # Checkbox davor, dann nimmt der Chat das Modell der Sortierung.
    _CHAT_PROVIDERS: list[tuple[str, str]] = [
        (pid, label) for pid, label in _LLM_PROVIDERS if pid != "none"
    ]
    _CHAT_PROVIDER_INDEX = {pid: i for i, (pid, _) in enumerate(_CHAT_PROVIDERS)}

    def __init__(self, parent=None, example_values_provider=None):
        """Initialisiert den Einstellungsdialog.

        Args:
            example_values_provider: optionaler Callable, der Platzhalter-Werte
                der gerade ausgewaehlten PDF fuer die Vorschau liefert.
                None bedeutet keine Auswahl.
        """
        super().__init__(parent)
        self.config = get_config()

        self._ki_preview_name = ""
        self._pdf_vorschau_werte = example_values_provider() if example_values_provider else None
        self._setup_ui()
        self._load_settings()
        # Erst nach dem Laden: gespeicherte Modellnamen machen die Auswahlfelder breiter
        self._set_initial_size()

    def show_tab(self, title: str) -> bool:
        """Schaltet auf den Tab mit diesem Titel (z.B. "Dateinamen")."""
        for idx in range(self.tab_widget.count()):
            if self.tab_widget.tabText(idx) == title:
                self.tab_widget.setCurrentIndex(idx)
                return True
        return False

    def zeige_einstellung(self, reiter: str, gruppe: str = "", feld: str = "") -> bool:
        """Springt zu einer Einstellung und markiert sie rot, mit Hinweis (Issue #336)."""
        return self.einstellungs_suche.zeige_ort(reiter, gruppe, feld)

    def _setup_ui(self):
        """Erstellt die Benutzeroberfläche."""
        self.setWindowTitle(tr("Einstellungen"))
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)

        layout = QVBoxLayout(self)

        # Tab-Widget für verschiedene Kategorien
        tab_widget = QTabWidget()

        # LLM-Tab
        llm_tab = self._create_llm_tab()
        tab_widget.addTab(llm_tab, tr("KI-Assistent (LLM)"))

        # Persönliche Daten Tab (vor "Dateinamen": dort werden die Initialen
        # definiert, die das Dateinamen-Muster benutzt)
        personal_tab = self._create_personal_tab()
        tab_widget.addTab(personal_tab, tr("Persönliche Daten"))

        # Dateinamen Tab
        filename_tab = self._create_filename_pattern_tab()
        tab_widget.addTab(filename_tab, tr("Dateinamen"))

        # Name/Initialen wirken auf die Muster-Vorschau
        self.owner_name_input.textChanged.connect(self._on_owner_name_changed)
        self.owner_initials_input.textChanged.connect(self._update_filename_previews)

        # Allgemeine Einstellungen Tab
        general_tab = self._create_general_tab()
        tab_widget.addTab(general_tab, tr("Allgemein"))

        # Dokumentensuche (Integration von PDFsuche, Phase 3)
        search_tab = self._create_search_tab()
        tab_widget.addTab(search_tab, tr("Suche"))

        # Selten Gebrauchtes, einklappbar (Issue #317)
        tab_widget.addTab(self._create_advanced_tab(), tr("Erweitert"))

        # Issue #317: Suchfeld ueber allen Reitern, Strg+F setzt den Cursor hinein
        self.einstellungs_suche = EinstellungsSuche(tab_widget)
        layout.addWidget(self.einstellungs_suche)
        suchen_kuerzel = QShortcut(QKeySequence(QKeySequence.StandardKey.Find), self)
        suchen_kuerzel.activated.connect(self.einstellungs_suche.feld.setFocus)

        layout.addWidget(tab_widget)
        self.tab_widget = tab_widget
        # Claude Code/Desktop erst pruefen, wenn der Reiter „Suche“ sichtbar wird
        self._search_tab = search_tab
        tab_widget.currentChanged.connect(self._on_tab_changed_mcp)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.test_button = QPushButton(tr("Verbindung testen"))
        self.test_button.clicked.connect(self._test_connection)
        button_layout.addWidget(self.test_button)
        # "Verbindung testen" gehoert zum KI-Tab - auf den anderen ausblenden
        tab_widget.currentChanged.connect(
            lambda index: self.test_button.setVisible(index == 0)
        )
        self.test_button.setVisible(tab_widget.currentIndex() == 0)

        self.save_button = QPushButton(tr("Speichern"))
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self._save_settings)
        button_layout.addWidget(self.save_button)

        self.cancel_button = QPushButton(tr("Abbrechen"))
        self.cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_button)

        # Issue #255: uebernehmen, ohne das Fenster zu schliessen
        self.apply_button = QPushButton(tr("Anwenden"))
        self.apply_button.setToolTip(
            tr("Übernimmt die Einstellungen sofort und lässt dieses Fenster offen.")
        )
        self.apply_button.clicked.connect(self._apply_settings)
        button_layout.addWidget(self.apply_button)

        layout.addLayout(button_layout)

        # Issue #381: Scrollen ueber Auswahl- und Zahlenfelder verstellt sie nicht
        mausrad_schuetzen(self)

    # Konfigurationsschluessel der gemerkten Fenstergroesse [Breite, Hoehe]
    _SIZE_KEY = "settings_dialog_size"

    def _content_size(self) -> QSize:
        """Groesse, bei der jeder Reiter ohne Bildlaufleiste passt (Issue #235, #255).

        Die Reiter mit Scrollbereich melden dem Dialog nur eine kleine feste
        Wunschgroesse (hoechstens 36 Zeichen breit, 24 Zeilen hoch), deshalb
        wird ihr Inhalt selbst gemessen.
        """
        pages = [self.tab_widget.widget(i) for i in range(self.tab_widget.count())]
        hint = self.sizeHint()
        # Rahmen des Dialogs um die Reiter-Seite (Reiterleiste, Knoepfe, Raender)
        frame_w = hint.width() - max(p.sizeHint().width() for p in pages)
        frame_h = hint.height() - max(p.sizeHint().height() for p in pages)
        bar = self.style().pixelMetric(QStyle.PixelMetric.PM_ScrollBarExtent)
        width = height = 0
        for page in pages:
            inner = page.widget() if isinstance(page, QScrollArea) else page
            size = inner.sizeHint().expandedTo(inner.minimumSizeHint())
            # Platz fuer die senkrechte Leiste, falls die Hoehe am Bildschirm endet
            extra = bar + 2 * page.frameWidth() if isinstance(page, QScrollArea) else 0
            width = max(width, size.width() + extra)
            height = max(height, size.height())
        # Alle Reiter nebeneinander, ohne Pfeile zum Blaettern (Issue #317: sechster Reiter)
        width = max(width, self.tab_widget.tabBar().sizeHint().width())
        return QSize(frame_w + width, frame_h + height)

    def _set_initial_size(self) -> None:
        """Startgroesse: zuletzt benutzte Groesse, sonst passend zum Inhalt (Issue #255).

        Nie groesser als 90 % des Bildschirms; was dann nicht passt, scrollt.
        """
        size = self._content_size()
        saved = self.config.get(self._SIZE_KEY)
        if (isinstance(saved, (list, tuple)) and len(saved) == 2
                and all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in saved)):
            size = QSize(saved[0], saved[1])
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry().size()
            size = size.boundedTo(QSize(int(available.width() * 0.9), int(available.height() * 0.9)))
        self.resize(size.expandedTo(self.minimumSize()))
        self._initial_size = self.size()

    def done(self, result: int) -> None:
        """Merkt sich beim Schliessen die Groesse, wenn sie von Hand geaendert wurde."""
        if self.size() != self._initial_size and not (self.isMaximized() or self.isFullScreen()):
            self.config.set(self._SIZE_KEY, [self.width(), self.height()])
        super().done(result)

    def _create_llm_tab(self) -> QWidget:
        """Erstellt den LLM-Einstellungs-Tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Provider-Auswahl
        provider_group = QGroupBox(tr("LLM-Provider"))
        provider_layout = QFormLayout(provider_group)

        # API-Keys pro Provider (Puffer, bis "Speichern" gedrueckt wird)
        self._api_keys: dict[str, str] = {}
        self._key_provider = ""  # Provider, dessen Key gerade im Feld steht
        # Server-URLs pro lokalem Provider (Ollama, Strata), gleiches Prinzip
        self._base_urls: dict[str, str] = {}
        self._url_provider = ""
        # Zuletzt gewaehltes Modell je Provider: beim Zurueckwechseln wieder gewaehlt
        self._models: dict[str, str] = {}
        self._model_provider = ""

        self.provider_combo = QComboBox()
        self.provider_combo.addItems([label for _, label in self._LLM_PROVIDERS])
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        provider_layout.addRow(tr("Provider:"), self.provider_combo)

        layout.addWidget(provider_group)

        # API-Konfiguration
        api_group = QGroupBox(tr("API-Konfiguration"))
        api_layout = QFormLayout(api_group)

        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText(tr("sk-... oder anthropic-..."))
        self.api_key_label = QLabel(tr("API-Key:"))
        api_layout.addRow(self.api_key_label, self.api_key_input)

        # Show/Hide Button für API-Key
        key_button_layout = QHBoxLayout()
        self.show_key_button = QPushButton(tr("Anzeigen"))
        self.show_key_button.setCheckable(True)
        self.show_key_button.toggled.connect(self._toggle_key_visibility)
        key_button_layout.addWidget(self.show_key_button)
        key_button_layout.addStretch()
        api_layout.addRow("", key_button_layout)

        # Server-URL (nur fuer lokale Server: Ollama, Strata)
        self.base_url_input = QLineEdit()
        self.base_url_input.setPlaceholderText("http://localhost:11434")
        self.base_url_input.setToolTip(
            tr("Nur für lokale Server (Ollama, Strata, LM Studio): URL des Servers.\n"
            "Leer = Standard-URL (siehe Platzhalter).")
        )
        api_layout.addRow(tr("Server-URL:"), self.base_url_input)

        # Modell-Auswahl mit Aktualisieren-Button
        model_row_layout = QHBoxLayout()
        self._modellabruf = _Hintergrund(self)
        self.model_combo = _ModellAuswahl()
        self.model_combo.geoeffnet.connect(lambda: self._openai_laden(False))
        self.model_combo.setEditable(True)
        _modellsuche_einrichten(self.model_combo)
        model_row_layout.addWidget(self.model_combo, 1)

        self.refresh_models_button = QPushButton(tr("Modelle aktualisieren"))
        self.refresh_models_button.setToolTip(
            tr("Ruft die aktuell verfügbaren Modelle vom API-Provider ab.\n"
            "Erfordert einen gültigen API-Key.")
        )
        self.refresh_models_button.clicked.connect(self._refresh_models)
        model_row_layout.addWidget(self.refresh_models_button)

        api_layout.addRow(tr("Modell:"), model_row_layout)

        # Erkennungsstatus (nur bei LM Studio sichtbar)
        self.lmstudio_status_label = QLabel("")
        self.lmstudio_status_label.setWordWrap(True)
        self.lmstudio_status_label.setVisible(False)
        api_layout.addRow("", self.lmstudio_status_label)

        # Ollama (Issue #390, #343): laeuft es, welche Modelle, erste Analyse dauert
        self.ollama_status_label = QLabel("")
        self.ollama_status_label.setWordWrap(True)
        self.ollama_status_label.setVisible(False)
        api_layout.addRow("", self.ollama_status_label)
        self._ollama_modelle: list[str] | None = None  # None = Ollama laeuft nicht
        # Laeuft Ollama nicht, aber ist installiert: von hier aus starten (wie im
        # Fenster „Hintergrund-Analyse“, Issue #390); danach Modelle neu abrufen
        self._ollama_gefunden = False
        self._ollama_start_hintergrund = _Hintergrund(self)
        start_row_layout = QHBoxLayout()
        self.ollama_start_button = QPushButton(tr("Ollama starten"))
        self.ollama_start_button.setToolTip(
            tr("Startet Ollama auf diesem Rechner und ruft danach die installierten Modelle ab."))
        self.ollama_start_button.clicked.connect(self._ollama_starten)
        self.base_url_input.textChanged.connect(self._ollama_url_geaendert)
        self.ollama_start_button.setVisible(False)
        start_row_layout.addWidget(self.ollama_start_button)
        start_row_layout.addStretch()
        api_layout.addRow("", start_row_layout)

        layout.addWidget(api_group)

        # Datenschutz: Einwilligung fuer Cloud-Provider
        consent_group = QGroupBox(tr("Datenschutz"))
        consent_layout = QVBoxLayout(consent_group)
        self.cloud_consent_check = QCheckBox(
            tr("Ich willige ein, dass Inhalte meiner Dokumente und die\n"
            "unten genannten Angaben an den gewählten Cloud-Anbieter\n"
            "übertragen werden.")
        )
        self.cloud_consent_check.toggled.connect(self._update_consent_hint)
        consent_layout.addWidget(self.cloud_consent_check)
        self.consent_hint_label = QLabel("")
        self.consent_hint_label.setWordWrap(True)
        consent_layout.addWidget(self.consent_hint_label)
        # Was gesendet wird, immer sichtbar (Issue #623). Aendert sich ein Prompt,
        # gehoert es hier, in README(.en).md und ins Handbuch (Kapitel KI).
        self.consent_detail_labels: list[_SichtbarLabel] = []
        for text in (
            tr("<b>Vorschläge:</b> ein Textauszug der PDF (Länge: „Text-Limit“), Datei- und "
               "Ordnernamen, auch von ähnlichen Dokumenten, Namen von Korrespondenten, Ihre "
               "Schlagwörter, bekannte Wohnungen mit Zähler- oder Vertragsnummer sowie Name, "
               "Namensvarianten, Firma und E-Mail-Adressen aus „Persönliche Daten“. Ist „LLM-Vorschläge "
               "im Hintergrund vorladen“ eingeschaltet, geschieht das für alle PDFs im geöffneten "
               "Ordner von selbst."),
            tr("<b>Ordner zum Suchindex hinzufügen:</b> Für KI-Metadaten werden die Angaben "
               "unter „Vorschläge“ für jede PDF mit lesbarem Text gesendet, auf Wunsch auch "
               "aus Unterordnern. Bei Cloud-Anbietern nur nach Rückfrage."),
            tr("<b>Chat:</b> Ihre Fragen, die letzten Nachrichten des Gesprächs, Suchtreffer mit Namen, "
               "Ablageort und Angaben wie Absender oder Betrag sowie der Text der Dokumente, die der "
               "Chat dazu liest. Das können lange Texte sein, auch aus Office-Dateien und Mails im "
               "Suchindex."),
            tr("<b>KI-unterstütztes Trennen:</b> Textauszüge der Seiten."),
            tr("<b>Handschrift mit KI entziffern:</b> Bilder der Seiten, nur nach Rückfrage."),
            tr("Die PDF-Datei selbst wird nicht hochgeladen."),
        ):
            label = _SichtbarLabel(text)
            consent_layout.addWidget(label, 0, Qt.AlignmentFlag.AlignLeft)
            self.consent_detail_labels.append(label)
        layout.addWidget(consent_group)

        # Erweiterte Einstellungen
        advanced_group = QGroupBox(tr("Erweiterte Einstellungen"))
        advanced_layout = QFormLayout(advanced_group)

        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(100, 8000)
        self.max_tokens_spin.setValue(2000)
        self.max_tokens_spin.setToolTip(
            tr("Obergrenze für die Antwortlänge. Reasoning-Modelle (z.B. GLM, "
            "DeepSeek-R1) verbrauchen davon zuerst ihr 'Nachdenken' - bei zu "
            "kleinem Wert kommt eine leere Antwort zurück.")
        )
        self.max_tokens_spin.setSuffix(tr(" Tokens"))
        advanced_layout.addRow(tr("Max. Tokens:"), self.max_tokens_spin)

        self.temperature_spin = QDoubleSpinBox()
        self.temperature_spin.setRange(0.0, 1.0)
        self.temperature_spin.setSingleStep(0.1)
        self.temperature_spin.setValue(0.3)
        self.temperature_spin.setToolTip(
            tr("Zufallsanteil der Antworten (niedrig = gleichbleibender). Neuere "
            "Claude-Modelle (ab Claude 4.6) nehmen den Wert nicht mehr an; "
            "dort wird er weggelassen.")
        )
        advanced_layout.addRow(tr("Temperatur:"), self.temperature_spin)

        self.text_limit_spin = QSpinBox()
        self.text_limit_spin.setRange(500, 5000)
        self.text_limit_spin.setValue(1500)
        self.text_limit_spin.setSingleStep(500)
        self.text_limit_spin.setSuffix(tr(" Zeichen"))
        self.text_limit_spin.setToolTip(
            tr("Maximale Textlänge je PDF, die für Vorschläge an die LLM gesendet wird.\n"
            "Weniger = schneller + günstiger, aber weniger Kontext.\n"
            "Empfohlen: 1500 (meist ausreichend für Kopfzeile/Absender)\n"
            "Gilt nicht für den Chat und das KI-unterstützte Trennen. Bekämen mehrere PDFs\n"
            "denselben Namen, sind es zum Unterscheiden immer bis zu 1500 Zeichen je PDF.")
        )
        advanced_layout.addRow(tr("Text-Limit:"), self.text_limit_spin)

        layout.addWidget(advanced_group)

        # Chat (Reiter „Chat“): eigenes Modell und Werkzeuge (Issue #166/#167)
        layout.addWidget(self._create_chat_group())

        layout.addStretch()

        # Mit der Chat-Gruppe wird der Reiter hoch; auf kleinen Bildschirmen
        # scrollt er, statt den Dialog zu sprengen (wie der Reiter „Suche“).
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(tab)
        for label in self.consent_detail_labels:
            label.folge(scroll)
        # Der Dialog soll sich weiter nach dem Inhalt richten (sonst liefert der
        # Scrollbereich einen festen, kleinen sizeHint und der Reiter bekommt
        # auf grossen Bildschirmen unnoetig Scrollbalken, Review-Befund)
        from PyQt6.QtWidgets import QAbstractScrollArea
        scroll.setSizeAdjustPolicy(QAbstractScrollArea.SizeAdjustPolicy.AdjustToContents)
        return scroll

    def _create_chat_group(self) -> QGroupBox:
        """Gruppe „Chat“ im KI-Reiter: eigenes Modell und Werkzeuge (Issue #166/#167).

        Das eigene Chat-Modell wird wie das Sortier-Modell eingestellt
        (Provider, Modell, API-Key, Server-URL, Verbindungstest), landet aber im
        ``"chat"``-Block (``Config.update_chat_config``). Leerer Key bzw. leere
        URL heisst: Wert des gleichen Anbieters aus der API-Konfiguration oben
        (``Config.get_chat_llm_config``). Die Cloud-Einwilligung gilt global.
        """
        group = QGroupBox(tr("Chat (Reiter „Chat“)"))
        layout = QVBoxLayout(group)

        # API-Key/Server-URL je Chat-Provider (Puffer bis "Speichern", wie oben)
        self._chat_api_keys: dict[str, str] = {}
        self._chat_key_provider = ""
        self._chat_base_urls: dict[str, str] = {}
        self._chat_url_provider = ""

        self.chat_own_model_check = QCheckBox(tr("Eigenes Modell für den Chat verwenden"))
        self.chat_own_model_check.setToolTip(
            tr("Aus: Der Chat nutzt das Modell der Sortierung (oben).\n"
            "An: Der Chat nutzt den hier gewählten Anbieter und das Modell - z.B. ein\n"
            "großes Modell mit Werkzeugunterstützung, während die Sortierung ein\n"
            "kleines lokales Modell behält.")
        )
        self.chat_own_model_check.toggled.connect(self._on_chat_own_model_toggled)
        layout.addWidget(self.chat_own_model_check)

        form = QFormLayout()

        self.chat_provider_combo = QComboBox()
        self.chat_provider_combo.addItems([label for _, label in self._CHAT_PROVIDERS])
        self.chat_provider_combo.currentIndexChanged.connect(self._on_chat_provider_changed)
        form.addRow(tr("Provider:"), self.chat_provider_combo)

        model_row = QHBoxLayout()
        self.chat_model_combo = _ModellAuswahl()
        self.chat_model_combo.geoeffnet.connect(lambda: self._openai_laden(True))
        self.api_key_input.textChanged.connect(self.model_combo.verwerfen)
        self.api_key_input.textChanged.connect(self.chat_model_combo.verwerfen)
        self.provider_combo.currentIndexChanged.connect(self.model_combo.verwerfen)
        self.chat_provider_combo.currentIndexChanged.connect(self.chat_model_combo.verwerfen)
        self.chat_model_combo.setEditable(True)
        _modellsuche_einrichten(self.chat_model_combo)
        model_row.addWidget(self.chat_model_combo, 1)
        self.chat_refresh_models_button = QPushButton(tr("Modelle aktualisieren"))
        self.chat_refresh_models_button.setToolTip(
            tr("Ruft die aktuell verfügbaren Modelle vom gewählten Anbieter ab.")
        )
        self.chat_refresh_models_button.clicked.connect(self._refresh_chat_models)
        model_row.addWidget(self.chat_refresh_models_button)
        form.addRow(tr("Modell:"), model_row)

        self.chat_api_key_input = QLineEdit()
        self.chat_api_key_input.textChanged.connect(self.chat_model_combo.verwerfen)
        self.chat_api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.chat_api_key_label = QLabel(tr("API-Key:"))
        form.addRow(self.chat_api_key_label, self.chat_api_key_input)

        self.chat_base_url_input = QLineEdit()
        self.chat_base_url_input.setToolTip(
            tr("Nur für lokale Server (Ollama, Strata): URL des Servers.\n"
            "Leer = URL des gleichen Anbieters von oben bzw. Standard-URL.")
        )
        form.addRow(tr("Server-URL:"), self.chat_base_url_input)

        test_row = QHBoxLayout()
        self.chat_test_button = QPushButton(tr("Verbindung testen"))
        self.chat_test_button.clicked.connect(self._test_chat_connection)
        test_row.addWidget(self.chat_test_button)
        test_row.addStretch()
        form.addRow("", test_row)

        layout.addLayout(form)

        self.chat_consent_hint_label = QLabel("")
        self.chat_consent_hint_label.setWordWrap(True)
        layout.addWidget(self.chat_consent_hint_label)
        # Einwilligung oben geaendert -> Hinweis hier nachziehen
        self.cloud_consent_check.toggled.connect(self._update_chat_consent_hint)

        self.chat_tools_check = QCheckBox(
            tr("Werkzeuge im Chat verwenden (Suche, Lesen, Ordnervorschlag, Korrespondent)")
        )
        self.chat_tools_check.setToolTip(
            tr("Das Modell darf selbst in der Dokumentensuche suchen, Dokumente lesen,\n"
            "Ordner vorschlagen und Korrespondenten nachschlagen - nur bei Anbietern\n"
            "und Modellen mit Werkzeugunterstützung, sonst antwortet es wie bisher.")
        )
        layout.addWidget(self.chat_tools_check)

        steps_row = QHBoxLayout()
        steps_row.addWidget(QLabel(tr("Höchstens")))
        self.chat_steps_spin = QSpinBox()
        self.chat_steps_spin.setRange(1, 12)
        self.chat_steps_spin.setValue(8)
        self.chat_steps_spin.setToolTip(
            tr("Obergrenze für die Modellaufrufe mit Werkzeugen je Frage.\n"
            "Mehr Schritte = gründlicher, aber langsamer (und bei Cloud-Anbietern teurer).")
        )
        steps_row.addWidget(self.chat_steps_spin)
        steps_row.addWidget(QLabel(tr("Werkzeugschritte je Frage")))
        steps_row.addStretch()
        layout.addLayout(steps_row)

        self.chat_sql_check = QCheckBox(
            tr("SQL-Abfragen auf der Suchdatenbank erlauben (nur lesend)")
        )
        self.chat_sql_check.setToolTip(
            tr("Das Modell darf lesende SQL-Abfragen auf der Suchdatenbank stellen\n"
            "(z.B. Zählungen, Zeiträume). Kleine Modelle formulieren oft falsches SQL.\n"
            "Gilt auch für KI-Assistenten über MCP (Reiter „Suche“ › KI-Assistenten).")
        )
        layout.addWidget(self.chat_sql_check)

        # Schrittzahl und SQL betreffen nur die Werkzeug-Schleife
        self.chat_tools_check.toggled.connect(self.chat_steps_spin.setEnabled)
        self.chat_tools_check.toggled.connect(self.chat_sql_check.setEnabled)

        # Eigene Schnellfragen (Phase 3, Issue #166): eine je Zeile
        fragen_kopf = QHBoxLayout()
        fragen_kopf.addWidget(QLabel(tr("Schnellfragen im Chat (eine je Zeile):")))
        fragen_kopf.addStretch(1)
        self.chat_schnellfragen_standard_btn = QPushButton(tr("Standard wiederherstellen"))
        self.chat_schnellfragen_standard_btn.clicked.connect(
            lambda: self.chat_schnellfragen_edit.setPlainText("\n".join(SCHNELLFRAGEN))
        )
        fragen_kopf.addWidget(self.chat_schnellfragen_standard_btn)
        layout.addLayout(fragen_kopf)
        self.chat_schnellfragen_edit = QPlainTextEdit()
        self.chat_schnellfragen_edit.setPlaceholderText("\n".join(SCHNELLFRAGEN))
        self.chat_schnellfragen_edit.setToolTip(
            tr("Knöpfe über dem Eingabefeld des Chats, wenn eine PDF der Bezug ist.\n"
            "Leer = Standardfragen. Höchstens 12 Fragen.")
        )
        self.chat_schnellfragen_edit.setFixedHeight(96)
        layout.addWidget(self.chat_schnellfragen_edit)

        self._on_chat_provider_changed(self.chat_provider_combo.currentIndex())
        self._update_chat_fields_enabled()
        return group

    # Beispiel-Zielordner fuer die Vorschau "Beim Verschieben"
    _PREVIEW_FOLDER = "069-03-05 Arbeitsamt"
    _PREVIEW_RELATIVE_PATH = "Behoerden/069-03-05 Arbeitsamt"
    _PREVIEW_DEFAULT_PATTERN = "{datum}_{kategorie}_{betreff}"

    def _create_filename_pattern_tab(self) -> QWidget:
        """Tab "Dateinamen": die eine Namensvorlage mit Live-Vorschau.

        Seit Issue #599 gibt es nur noch ein Muster: Die Ordner-Bausteine
        ({ordnernummern}, {ordnerpfad}) der frueheren zweiten Vorlage "Beim
        Verschieben" sind normale Bausteine. Seit #638 entscheidet das Muster
        allein, ob sie beim Ablegen in den Namen kommen (kein eigener Schalter
        mehr). Die Bedeutungen kommen aus src.core.filename_placeholders und
        landen genauso im KI-Prompt; die Erklaerung je Baustein steht im Tooltip.
        """
        from PyQt6.QtWidgets import QComboBox, QGridLayout, QSizePolicy
        from src.core.filename_placeholders import ALL_PLACEHOLDERS, placeholder_name
        from src.gui.namens_bausteine import BausteinKnopf, BausteinZeile, baustein_stil, baustein_tooltip

        tab = QWidget()
        layout = QVBoxLayout(tab)

        intro = QLabel(tr("Nach diesem Muster schlägt die KI Dateinamen vor."))
        stil(intro, "color: $grau_55; padding: 2px 0 6px 0;")
        layout.addWidget(intro)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        # Vorlage (Combo) fuellt das Muster-Feld; Tippen schaltet auf "Eigenes"
        self.pattern_preset_combo = QComboBox()
        self._pattern_presets: list[tuple[str, str | None]] = []
        self._rebuild_pattern_presets()
        self.pattern_preset_combo.activated.connect(self._on_pattern_preset_activated)
        preset_row = QHBoxLayout()
        preset_row.setSpacing(6)
        preset_row.addWidget(self.pattern_preset_combo, 1)
        # Eigenes Muster unter einem Namen merken -> erscheint in der Vorlagen-
        # Liste und als Muster-Vorschlag im Detail-Panel
        self.pattern_save_btn = QPushButton(tr("Muster speichern…"))
        self.pattern_save_btn.setToolTip(
            tr("Das Muster im Feld unter einem Namen in die Vorlagen-Liste aufnehmen.")
        )
        self.pattern_save_btn.clicked.connect(self._save_custom_pattern)
        preset_row.addWidget(self.pattern_save_btn)
        self.pattern_delete_btn = QPushButton(tr("Löschen"))
        self.pattern_delete_btn.setToolTip(tr("Das gewählte gespeicherte Muster aus der Liste entfernen."))
        self.pattern_delete_btn.clicked.connect(self._delete_custom_pattern)
        preset_row.addWidget(self.pattern_delete_btn)
        menu = QMenu(self)
        self.pattern_export = menu.addAction(tr("Vorlage exportieren…"))
        self.pattern_export.triggered.connect(self._export_pattern)
        menu.addAction(tr("Vorlage importieren…")).triggered.connect(self._import_pattern)
        exchange = QPushButton(tr("Austausch"))
        exchange.setMenu(menu)
        preset_row.addWidget(exchange)
        form.addRow(tr("Vorlage:"), preset_row)

        # Issue #599: das Muster als farbige Bausteine - ziehen sortiert um, × entfernt.
        # Zeigt immer genau das Muster des Textfelds darunter.
        self.pattern_bausteine = BausteinZeile()
        self.pattern_bausteine.setToolTip(
            tr("Das Muster als Bausteine: mit der Maus an eine andere Stelle ziehen,\n"
               "mit × entfernen. Neue Bausteine fügen die farbigen Knöpfe unten ein.")
        )
        self.pattern_bausteine.muster_geaendert.connect(self._on_bausteine_geaendert)
        form.addRow(tr("Bausteine:"), self.pattern_bausteine)

        self.pattern_input = QLineEdit()
        self.pattern_input.setPlaceholderText(tr("leer = KI entscheidet selbst"))
        self.pattern_input.setStyleSheet("font-family: monospace;")
        self.pattern_input.setToolTip(
            tr("Platzhalter in geschweiften Klammern, dazwischen beliebige Trennzeichen.\n"
            "Klick auf einen Platzhalter unten fügt ihn an der Cursorposition ein.")
        )
        self.pattern_input.textChanged.connect(self._on_pattern_text_changed)
        self.pattern_advanced = QCheckBox(tr("Erweitert"))
        self.pattern_advanced.toggled.connect(self.pattern_input.setVisible)
        self.pattern_input.hide()
        form.addRow(self.pattern_advanced, self.pattern_input)

        # Platzhalter-Chips: Klick fuegt an der Cursorposition ein
        chips_widget = QWidget()
        chips = QGridLayout(chips_widget)
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setHorizontalSpacing(4)
        chips.setVerticalSpacing(4)
        self.pattern_chip_buttons = []
        per_row = 5
        for i, ph in enumerate(ALL_PLACEHOLDERS):
            # Klartext-Name in der Farbe des Bausteins (Issue #599); der Schluessel
            # steht im Tooltip und als Eigenschaft "baustein" am Knopf
            btn = BausteinKnopf(placeholder_name(ph.key), self.pattern_bausteine)
            btn.setProperty("baustein", ph.key)
            btn.setToolTip(baustein_tooltip(ph.key))
            stil(btn, baustein_stil(ph.key, knopf=True))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            btn.clicked.connect(lambda _checked=False, key=ph.key: self._insert_placeholder(key))
            chips.addWidget(btn, i // per_row, i % per_row)
            self.pattern_chip_buttons.append(btn)
        # Issue #638: keine aufklappbare Liste "Alle Platzhalter" mehr, die Erklaerung
        # je Baustein steht im Tooltip des Knopfs
        last_row = (len(ALL_PLACEHOLDERS) - 1) // per_row
        chips.setColumnStretch(per_row, 1)

        # Trennzeichen + Zuruecknehmen: Muster ganz ohne Tastatur zusammenklicken
        sep_row = QHBoxLayout()
        sep_row.setSpacing(4)
        self.pattern_sep_buttons = []
        for label, sep, tip in (
            (tr("Leerzeichen"), " ", tr("Leerzeichen einfügen")),
            ("_", "_", tr("Unterstrich einfügen")),
            ("-", "-", tr("Bindestrich einfügen")),
        ):
            btn = QPushButton(label)
            btn.setToolTip(tip)
            btn.setStyleSheet(
                "QPushButton { padding: 1px 8px; font-family: monospace; font-size: 11px; }"
            )
            btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            btn.clicked.connect(lambda _checked=False, s=sep: self._insert_separator(s))
            sep_row.addWidget(btn)
            self.pattern_sep_buttons.append(btn)
        self.pattern_text_btn = QPushButton(tr("+ Eigener Text"))
        self.pattern_text_btn.setToolTip(
            tr("Ein festes Wort einfügen, das in jedem Namen steht (z. B. „Akte“).")
        )
        self.pattern_text_btn.setStyleSheet("QPushButton { padding: 1px 8px; font-size: 11px; }")
        self.pattern_text_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.pattern_text_btn.clicked.connect(self._insert_own_text)
        sep_row.addWidget(self.pattern_text_btn)
        sep_row.addStretch(1)
        self.pattern_undo_btn = QPushButton(tr("⌫ Zurücknehmen"))
        self.pattern_undo_btn.setToolTip(
            tr("Letzten Baustein vor dem Cursor entfernen (ganzer Platzhalter oder ein Trennzeichen)")
        )
        self.pattern_undo_btn.setStyleSheet("QPushButton { padding: 1px 8px; font-size: 11px; }")
        self.pattern_undo_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.pattern_undo_btn.clicked.connect(self._remove_last_pattern_token)
        sep_row.addWidget(self.pattern_undo_btn)
        chips.addLayout(sep_row, last_row + 1, 0, 1, per_row + 1)
        form.addRow("", chips_widget)

        self.pattern_warning_label = QLabel()
        stil(self.pattern_warning_label, "color: $rot; font-size: 11px;")
        self.pattern_warning_label.hide()
        form.addRow("", self.pattern_warning_label)

        # Live-Vorschau mit Beispieldokument (+ optional echte PDF)
        preview_widget = QWidget()
        preview_row = QHBoxLayout(preview_widget)
        preview_row.setContentsMargins(0, 0, 0, 0)
        # Read-only QLineEdit statt QLabel: lange Namen werden gescrollt statt
        # (wie bei QLabel+wordWrap im QFormLayout) vertikal abgeschnitten.
        self.pattern_preview_label = QLineEdit()
        self.pattern_preview_label.setReadOnly(True)
        stil(self.pattern_preview_label,
            "font-family: monospace; padding: 4px; background-color: $gruen_flaeche; "
            "border: 1px solid $gruen_rand; border-radius: 3px; color: $gruen_text;"
        )
        preview_row.addWidget(self.pattern_preview_label, 1)
        real = self._pdf_vorschau_werte is not None
        form.addRow(tr("Vorschau:") if real else tr("Beispiel:"), preview_widget)
        self.pattern_missing = QLabel()
        self.pattern_missing.setWordWrap(True)
        form.addRow("", self.pattern_missing)

        # Issue #638: Name beim Ablegen, nur wenn das Muster Ordner-Bausteine hat
        # (dasselbe Beispieldokument wie die Vorschau darueber)
        self.ablage_vorschau_widget = QWidget()
        ablage_layout = QVBoxLayout(self.ablage_vorschau_widget)
        ablage_layout.setContentsMargins(0, 0, 0, 0)
        ablage_layout.setSpacing(2)
        self.ablage_vorschau_titel = QLabel(
            tr("Beim Ablegen in „{ordner}“:").format(ordner=self._PREVIEW_FOLDER)
        )
        stil(self.ablage_vorschau_titel, "color: $grau_55; font-size: 11px;")
        ablage_layout.addWidget(self.ablage_vorschau_titel)
        self.folder_naming_preview_label = QLineEdit()
        self.folder_naming_preview_label.setReadOnly(True)
        stil(self.folder_naming_preview_label,
            "font-family: monospace; padding: 4px; background-color: $grau_f5; "
            "border: 1px solid $grau_dd; border-radius: 3px; color: $grau_44;"
        )
        self.folder_naming_preview_label.setToolTip(
            tr("Die Ordner-Bausteine des Musters werden erst beim Ablegen gefüllt,\n"
               "hier am Beispiel-Zielordner. Ihre Initialen stellen Sie unter\n"
               "„Persönliche Daten“ ein.")
        )
        ablage_layout.addWidget(self.folder_naming_preview_label)
        form.addRow("", self.ablage_vorschau_widget)

        # Issue #597, seit #638 ab Werk an
        self.kontoauszug_check = QCheckBox(tr("Kontoauszüge so benennen: {beispiel}").format(
            beispiel="2026-11_Musterbank_Konto-1234.pdf"))
        self.kontoauszug_check.setToolTip(
            tr("Erkennt das Programm ein Dokument sicher als Kontoauszug oder Kreditkartenabrechnung,\n"
               "heißt es nach Auszugsmonat, Korrespondent und den letzten vier Ziffern von Konto oder\n"
               "Karte – unabhängig vom Muster oben. Die ganze Nummer steht nie im Namen.")
        )
        form.addRow("", self.kontoauszug_check)
        # Issue #638: die Ausnahme sichtbar machen, solange das Kaestchen an ist
        self.kontoauszug_vorschau_label = QLabel(
            tr("Ausnahme Kontoauszüge: {beispiel}").format(beispiel="2026-11_Musterbank_Konto-1234.pdf")
        )
        stil(self.kontoauszug_vorschau_label, "color: $grau_55; font-size: 11px; font-family: monospace;")
        self.kontoauszug_vorschau_label.setVisible(False)
        self.kontoauszug_check.toggled.connect(self.kontoauszug_vorschau_label.setVisible)
        form.addRow("", self.kontoauszug_vorschau_label)

        layout.addLayout(form)

        layout.addStretch()

        self._update_filename_previews()
        return tab

    # -- Handler Dateinamen-Tab ------------------------------------------ #

    def _on_pattern_preset_activated(self, index: int):
        """Vorlage gewaehlt -> Muster-Feld befuellen ("Eigenes": Feld behalten)."""
        _name, pattern = self._pattern_presets[index]
        if pattern is None:
            self.pattern_input.setFocus()
            return
        self.pattern_input.setText(pattern)

    # -- Gespeicherte Muster ------------------------------------------------ #

    def _custom_patterns(self) -> list[tuple[str, str]]:
        from src.core.filename_placeholders import CUSTOM_PATTERNS_KEY, load_custom_patterns
        return load_custom_patterns(self.config.get(CUSTOM_PATTERNS_KEY, []))

    def _store_custom_patterns(self, patterns: list[tuple[str, str]]):
        from src.core.filename_placeholders import CUSTOM_PATTERNS_KEY
        self.config.set(CUSTOM_PATTERNS_KEY, [{"name": n, "pattern": p} for n, p in patterns])

    def _rebuild_pattern_presets(self):
        """Combo neu befuellen: eingebaute Vorlagen, gespeicherte Muster, "Eigenes"."""
        from src.core.filename_placeholders import all_presets, preset_display_name
        self._pattern_presets = all_presets(self._custom_patterns())
        self.pattern_preset_combo.blockSignals(True)
        self.pattern_preset_combo.clear()
        for name, _pattern in self._pattern_presets:
            self.pattern_preset_combo.addItem(preset_display_name(name))
        self.pattern_preset_combo.blockSignals(False)

    def _selected_custom_pattern(self) -> tuple[str, str] | None:
        """(Name, Muster), wenn die Combo gerade ein gespeichertes Muster zeigt."""
        from src.core.filename_placeholders import builtin_pattern_names
        idx = self.pattern_preset_combo.currentIndex()
        if not 0 <= idx < len(self._pattern_presets):
            return None
        name, pattern = self._pattern_presets[idx]
        if pattern is None or name in builtin_pattern_names():
            return None
        return name, pattern

    def _update_custom_pattern_buttons(self):
        from src.core.filename_placeholders import PRESETS
        text = self.pattern_input.text().strip()
        is_builtin = any(p == text for _n, p in PRESETS if p)
        self.pattern_save_btn.setEnabled(bool(text) and not is_builtin)
        selected = self._selected_custom_pattern() is not None
        self.pattern_delete_btn.setEnabled(selected)
        self.pattern_export.setEnabled(selected)

    def _export_pattern(self):
        from src.gui.vorlagentausch import export_template
        export_template(self, self._selected_custom_pattern())

    def _import_pattern(self):
        from src.gui.vorlagentausch import import_template
        patterns = import_template(self, self._custom_patterns())
        if patterns is not None:
            self._store_custom_patterns(patterns)
            self._rebuild_pattern_presets()
            self._sync_pattern_combo(self.pattern_input.text())

    def _save_custom_pattern(self):
        """"Muster speichern…": Namen erfragen, in die Config schreiben, Combo neu."""
        from PyQt6.QtWidgets import QInputDialog
        pattern = self.pattern_input.text().strip()
        if not pattern:
            return
        existing = self._custom_patterns()
        default_name = next((n for n, p in existing if p == pattern), "")
        name, ok = QInputDialog.getText(
            self, tr("Muster speichern"), tr("Name für dieses Muster:"), text=default_name
        )
        name = (name or "").strip()
        if not ok or not name:
            return
        from src.core.filename_placeholders import builtin_pattern_names
        if name in builtin_pattern_names():
            QMessageBox.warning(self, tr("Muster speichern"),
                                tr(
                                    "„{name}“ ist eine eingebaute Vorlage - bitte einen "
                                    "anderen Namen wählen."
                                ).format(name=name))
            return
        # Gleicher Name oder gleiches Muster -> Eintrag ersetzen
        patterns = [(n, p) for n, p in existing if n.lower() != name.lower() and p != pattern]
        patterns.append((name, pattern))
        self._store_custom_patterns(patterns)
        self._rebuild_pattern_presets()
        self._sync_pattern_combo(pattern)

    def _delete_custom_pattern(self):
        selected = self._selected_custom_pattern()
        if selected is None:
            return
        name, _pattern = selected
        self._store_custom_patterns([(n, p) for n, p in self._custom_patterns() if n != name])
        self._rebuild_pattern_presets()
        self._sync_pattern_combo(self.pattern_input.text())

    def _on_pattern_text_changed(self, text: str):
        self.pattern_bausteine.set_muster(text)
        self._sync_pattern_combo(text)
        self._update_filename_previews()

    def _sync_pattern_combo(self, text: str):
        """Combo auf die passende Vorlage stellen, sonst auf "Eigenes"."""
        text = text.strip()
        index = len(self._pattern_presets) - 1
        for i, (_name, pattern) in enumerate(self._pattern_presets):
            if pattern is not None and pattern == text:
                index = i
                break
        self.pattern_preset_combo.blockSignals(True)
        self.pattern_preset_combo.setCurrentIndex(index)
        self.pattern_preset_combo.blockSignals(False)
        self._update_custom_pattern_buttons()

    _PATTERN_SEPARATORS = " _-"

    def _insert_placeholder(self, key: str):
        """Chip geklickt -> Platzhalter an der Cursorposition einfuegen.

        Steht davor bereits etwas, aber kein Trennzeichen, kommt automatisch
        ein "_" dazwischen - so laesst sich ein Muster nur mit Chips
        zusammenklicken. Wer "-" oder Leerzeichen will, klickt das vorher.
        """
        before = self.pattern_input.text()[: self.pattern_input.cursorPosition()]
        sep = "_" if before and before[-1] not in self._PATTERN_SEPARATORS else ""
        self.pattern_input.insert(sep + "{" + key + "}")
        self.pattern_input.setFocus()

    def _insert_own_text(self):
        """"+ Eigener Text": festes Wort erfragen und wie einen Baustein einfuegen."""
        from PyQt6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(
            self, tr("Eigener Text"), tr("Text, der in jedem Dateinamen stehen soll:")
        )
        text = (text or "").strip().replace("{", "").replace("}", "")
        if not ok or not text:
            return
        before = self.pattern_input.text()[: self.pattern_input.cursorPosition()]
        sep = "_" if before and before[-1] not in self._PATTERN_SEPARATORS else ""
        self.pattern_input.insert(sep + text)
        self.pattern_input.setFocus()

    def _on_bausteine_geaendert(self, muster: str):
        """Baustein gezogen oder mit × entfernt -> Textfeld nachziehen."""
        if muster != self.pattern_input.text():
            self.pattern_input.setText(muster)

    def _insert_separator(self, sep: str):
        """Trennzeichen-Knopf -> an der Cursorposition einfuegen."""
        self.pattern_input.insert(sep)
        self.pattern_input.setFocus()

    def _remove_last_pattern_token(self):
        """Baustein vor dem Cursor entfernen: ganzer {platzhalter} oder ein Zeichen.

        Ein Chip-Klick = Trennzeichen + Platzhalter, ein Klick auf
        "Zuruecknehmen" macht genau das wieder rueckgaengig.
        """
        text = self.pattern_input.text()
        pos = self.pattern_input.cursorPosition()
        before, after = text[:pos], text[pos:]
        if not before:
            return
        if before.endswith("}") and "{" in before:
            before = before[:before.rfind("{")]
            # das automatisch eingefuegte Trennzeichen gehoert zum Baustein
            if before and before[-1] in self._PATTERN_SEPARATORS:
                before = before[:-1]
        else:
            before = before[:-1]
        self.pattern_input.setText(before + after)
        self.pattern_input.setCursorPosition(len(before))
        self.pattern_input.setFocus()

    def _on_owner_name_changed(self, text: str):
        """Abgeleitete Initialen als Platzhalter zeigen + Vorschau aktualisieren."""
        from src.ml.llm_provider import derive_initials
        derived = derive_initials(text)
        self.owner_initials_input.setPlaceholderText(
            tr("{derived} (aus dem Namen)").format(derived=derived) if derived else tr("z.B. MM")
        )
        self._update_filename_previews()

    def _current_initials(self) -> str:
        """Initialen aus dem Feld, sonst aus dem Namen abgeleitet."""
        initials_input = getattr(self, "owner_initials_input", None)
        name_input = getattr(self, "owner_name_input", None)
        if initials_input is not None and initials_input.text().strip():
            return initials_input.text().strip().upper()
        if name_input is not None:
            from src.ml.llm_provider import derive_initials
            return derive_initials(name_input.text())
        return ""

    def _update_filename_previews(self, *_):
        """Vorschau der aktuellen PDF. Nur ohne Auswahl Beispieldaten verwenden."""
        from src.core.filename_placeholders import (
            ai_pattern, find_placeholders, placeholder_name, render_example,
            render_with_values, _with_derived_dates,
        )
        from src.utils.filename_sanitizer import find_problem_chars

        pattern = self.pattern_input.text().strip()

        problems = [c for c in find_problem_chars(pattern) if not c.isspace()]
        if problems:
            self.pattern_warning_label.setText(
                tr("Im Dateinamen nicht erlaubt: {0} – wird durch _ ersetzt").format(' '.join(problems))
            )
            self.pattern_warning_label.show()
        else:
            self.pattern_warning_label.hide()

        values = dict(self._pdf_vorschau_werte or {})
        initials = self._current_initials()
        if initials:
            values["initialen"] = initials
        # Vor dem Ablegen: ohne Ordner-Bausteine; {text} allein = KI entscheidet frei
        pattern = ai_pattern(pattern)
        self.pattern_missing.clear()
        if self._pdf_vorschau_werte is not None:
            ki_name = values.pop("_ki_name", "")
            if pattern:
                available = _with_derived_dates(values)
                missing = [placeholder_name(k) for k in find_placeholders(pattern) if not available.get(k)]
                if missing:
                    self.pattern_missing.setText(tr("Nicht erkannt: {felder}").format(felder=", ".join(missing)))
                self._ki_preview_name = render_with_values(pattern, values)
                self.pattern_preview_label.setText(self._ki_preview_name or tr("(leer)"))
            else:
                self._ki_preview_name = ki_name
                self.pattern_preview_label.setText(ki_name or tr("KI-Vorschlag noch nicht verfügbar"))
        elif pattern:
            self._ki_preview_name = render_example(pattern, values or None)
            self.pattern_preview_label.setText(self._ki_preview_name or tr("(leer)"))
        else:
            self._ki_preview_name = render_example(self._PREVIEW_DEFAULT_PATTERN, values or None)
            self.pattern_preview_label.setText(
                tr("KI entscheidet selbst, z.B. {ki_preview_name}").format(ki_preview_name=self._ki_preview_name)
            )
        self.pattern_missing.setVisible(bool(self.pattern_missing.text()))
        self._update_folder_naming_preview()

    def _update_folder_naming_preview(self):
        """Zeile "Beim Ablegen in …": nur bei Ordner-Bausteinen im Muster (Issue #638)."""
        from datetime import date
        from pathlib import PurePath
        from src.core.folder_naming import (
            build_folder_based_name, has_folder_placeholder, move_template,
        )

        muster = self.pattern_input.text().strip()
        zeigen = has_folder_placeholder(muster)
        self.ablage_vorschau_widget.setVisible(zeigen)
        if not zeigen:
            self.folder_naming_preview_label.setText("")
            return
        if self._pdf_vorschau_werte is not None:
            self.ablage_vorschau_titel.setText(tr("Ordnerangaben werden beim Ablegen ergänzt."))
            self.folder_naming_preview_label.clear()
            return
        datum = date(2024, 3, 12)
        name = build_folder_based_name(
            self._ki_preview_name or "Dokument.pdf",
            PurePath(self._PREVIEW_FOLDER),
            self._PREVIEW_RELATIVE_PATH,
            template=move_template(muster),
            initials=self._current_initials(),
            fallback_date=datum,
        )
        self.folder_naming_preview_label.setText(name)

    def _create_personal_tab(self) -> QWidget:
        """Erstellt den Tab für persönliche Daten."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Erklärung
        info_label = QLabel(
            tr("Damit das System Sie nicht als Korrespondent erkennt, geben Sie hier\n"
            "Ihren Namen ein. Der Korrespondent ist immer die andere Partei\n"
            "(Firma, Behörde, Person) — nicht Sie selbst.")
        )
        stil(info_label, "color: $grau_55; font-size: 11px; padding: 5px;")
        layout.addWidget(info_label)

        # Benutzerinformationen
        user_group = QGroupBox(tr("Ihre Daten"))
        user_layout = QFormLayout(user_group)

        self.owner_name_input = QLineEdit()
        self.owner_name_input.setPlaceholderText(tr("z.B. Max Mustermann"))
        self.owner_name_input.setToolTip(tr("Ihr vollständiger Name"))
        user_layout.addRow(tr("Name:"), self.owner_name_input)

        self.owner_initials_input = QLineEdit()
        self.owner_initials_input.setPlaceholderText(tr("z.B. MM"))
        self.owner_initials_input.setMaximumWidth(80)
        self.owner_initials_input.setToolTip(
            tr("2-3 Großbuchstaben für den Platzhalter {initialen} in Dateinamen.\n"
            "Leer = aus dem Namen abgeleitet.")
        )
        user_layout.addRow(tr("Initialen:"), self.owner_initials_input)

        self.owner_variants_input = QLineEdit()
        self.owner_variants_input.setPlaceholderText(tr("z.B. M. Mustermann, Mustermann"))
        self.owner_variants_input.setToolTip(
            tr("Weitere Schreibweisen Ihres Namens (kommagetrennt),\n"
            "die auf Dokumenten vorkommen können.")
        )
        user_layout.addRow(tr("Namensvarianten:"), self.owner_variants_input)

        self.owner_company_input = QLineEdit()
        self.owner_company_input.setPlaceholderText(tr("z.B. Mustermann GbR (optional)"))
        self.owner_company_input.setToolTip(tr("Ihre eigene Firma (falls vorhanden)"))
        user_layout.addRow(tr("Eigene Firma:"), self.owner_company_input)

        self.owner_emails_input = QLineEdit()
        self.owner_emails_input.setPlaceholderText(
            tr("z.B. ich@example.com, privat@example.com (kommagetrennt)")
        )
        self.owner_emails_input.setToolTip(
            tr("Ihre eigenen E-Mail-Adressen (kommagetrennt).\n"
            "Mehrere Adressen möglich. Hilft der KI, Sie als Empfänger\n"
            "und nicht als Korrespondent zu erkennen, wenn die Adresse\n"
            "auf einem Dokument steht.")
        )
        user_layout.addRow(tr("E-Mail-Adressen:"), self.owner_emails_input)

        layout.addWidget(user_group)

        layout.addStretch()
        return tab

    def _create_general_tab(self) -> QWidget:
        """Erstellt den Tab für allgemeine Einstellungen."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Sprache der Oberflaeche (Issue #118) als erste Gruppe; der Titel steht
        # in beiden Sprachen, damit man ihn auch in der fremden Sprache findet
        # (Issue #235)
        language_group = QGroupBox("Sprache / Language")
        language_layout = QFormLayout(language_group)
        self.language_combo = QComboBox()
        self.language_combo.addItem(tr("Automatisch (Sprache des Systems)"), AUTO)
        for kuerzel, name in available_languages():
            self.language_combo.addItem(name, kuerzel)
        self.language_combo.setToolTip(tr(
            "„Automatisch“ zeigt das Programm auf Deutsch, wenn das System deutsch\n"
            "eingestellt ist, sonst auf Englisch."
        ))
        language_layout.addRow(tr("Sprache:"), self.language_combo)
        language_hint = QLabel(tr("Eine andere Sprache gilt nach dem Neustart des Programms."))
        stil(language_hint, "color: $grau_hinweis;")
        language_hint.setWordWrap(True)
        language_layout.addRow(language_hint)
        # Issue #454: Sprache, in der die KI Dateiname, Kategorie und Zusammenfassung vorschlaegt
        self.ki_sprache_combo = QComboBox()
        self.ki_sprache_combo.addItem(tr("Wie die Oberfläche"), ki_sprache.WIE_OBERFLAECHE)
        self.ki_sprache_combo.addItem("Deutsch", ki_sprache.DEUTSCH)
        self.ki_sprache_combo.addItem("English", ki_sprache.ENGLISCH)
        self.ki_sprache_combo.setToolTip(tr(
            "In dieser Sprache schlägt die KI Dateiname, Kategorie und Zusammenfassung vor.\n"
            "Ihre Ordnernamen, Schlagwörter und Korrespondenten bleiben, wie sie sind.\n"
            "Gilt sofort für neue Vorschläge; schon berechnete bleiben, bis unter\n"
            "„Erweitert“ der Cache geleert wird."
        ))
        language_layout.addRow(tr("Sprache der KI-Vorschläge:"), self.ki_sprache_combo)
        layout.addWidget(language_group)

        # Darstellung
        display_group = QGroupBox(tr("Darstellung"))
        display_layout = QFormLayout(display_group)

        # Issue #238: helles oder dunkles Farbschema, Standard: wie das System
        self.farbschema_combo = QComboBox()
        self.farbschema_combo.addItem(tr("Wie das System"), farben.SYSTEM)
        self.farbschema_combo.addItem(tr("Hell"), farben.HELL)
        self.farbschema_combo.addItem(tr("Dunkel"), farben.DUNKEL)
        self.farbschema_combo.setToolTip(tr(
            "„Wie das System“ folgt der Einstellung von Windows oder macOS (heller\n"
            "oder dunkler Modus), auch wenn sie sich bei laufendem Programm ändert.\n"
            "Die Seiten der Dokumente bleiben in jedem Farbschema unverändert."
        ))
        display_layout.addRow(tr("Farbschema:"), self.farbschema_combo)

        tile_hint = QLabel(
            tr("Die Größe der Kacheln stellen Sie im Auswahlfeld „Klein / Mittel / Groß“ "
               "direkt über dem Scan-Bereich ein.")
        )
        stil(tile_hint, "color: $grau_hinweis;")
        tile_hint.setWordWrap(True)
        display_layout.addRow(tile_hint)

        self.max_suggestions_spin = QSpinBox()
        self.max_suggestions_spin.setRange(1, 10)
        self.max_suggestions_spin.setValue(5)
        display_layout.addRow(tr("Max. Vorschläge:"), self.max_suggestions_spin)

        # Issue #116: auch Ordner vorschlagen, die es noch nicht gibt
        self.suggest_new_folders_check = QCheckBox(tr("Neue Ordner vorschlagen"))
        self.suggest_new_folders_check.setChecked(True)
        self.suggest_new_folders_check.setToolTip(
            tr("Fehlt der Ordner für das Jahr des Dokuments (z. B. „Steuer 2027/Medikamente“)\n"
            "oder nennt die KI einen passenden neuen Unterordner, erscheint er als\n"
            "Vorschlag „➕ neu:“. Angelegt wird er erst nach Ihrer Rückfrage.")
        )
        display_layout.addRow(self.suggest_new_folders_check)

        # Issue #232: neue Scans erscheinen ohne F5
        self.scan_ordner_beobachten_check = QCheckBox(tr("Scan-Ordner beobachten (neue Dateien erscheinen von selbst)"))
        self.scan_ordner_beobachten_check.setChecked(True)
        self.scan_ordner_beobachten_check.setToolTip(
            tr("Solange das Programm offen ist, erscheint eine neue Datei im geöffneten\n"
            "Ordner nach wenigen Sekunden als Kachel, sobald sie fertig geschrieben ist.\n"
            "Verschwundene Dateien werden aus der Ansicht genommen.\n"
            "Ausgeschaltet zeigt erst F5 den neuen Stand.")
        )
        display_layout.addRow(self.scan_ordner_beobachten_check)

        # Issue #306: Hinweis auf doppelte Dateien (Issue #245) abschaltbar
        self.doppelte_hinweis_check = QCheckBox(tr("Hinweis bei doppelten Dateien"))
        self.doppelte_hinweis_check.setChecked(True)
        self.doppelte_hinweis_check.setToolTip(
            tr("Liegt dieselbe Datei (gleicher Inhalt) zweimal im geöffneten Ordner,\n"
            "tragen die Kacheln den Streifen „Doppelt: wie …“ und die Statusleiste meldet es.\n"
            "Gibt es den Inhalt im Zielordner oder im Archiv schon, fragt das Programm\n"
            "vor dem Ablegen nach. Ausgeschaltet entfällt beides.")
        )
        display_layout.addRow(self.doppelte_hinweis_check)

        # Issue #393: Fristen aus Dokumenten erkennen (Standard aus)
        self.fristen_erkennen_check = QCheckBox(tr("Fristen aus Dokumenten erkennen (Zahlungsziel, Einspruch)"))
        self.fristen_erkennen_check.setChecked(False)
        self.fristen_erkennen_check.setToolTip(
            tr("Die KI nennt bei der normalen Analyse zusätzlich den Tag, bis zu dem ein Dokument\n"
            "etwas verlangt, z. B. Zahlung oder Einspruch – ohne zusätzliche KI-Anfrage und nur,\n"
            "wenn der Tag als Datum im Dokument steht. Rechts erscheint das Feld „Frist“ mit dem\n"
            "Knopf „In den Kalender“, im Reiter „Suche“ der Filter „Frist in den nächsten 30 Tagen“.\n"
            "Das Programm erinnert nicht selbst; das übernimmt Ihr Kalender.")
        )
        display_layout.addRow(self.fristen_erkennen_check)

        layout.addWidget(display_group)

        # Issue #270: Scanprogramm fuer den Knopf „Jetzt scannen“
        scan_group = QGroupBox(tr("Scannen"))
        scan_layout = QFormLayout(scan_group)
        scan_row = QHBoxLayout()
        self.scan_programm_input = QLineEdit()
        self.scan_programm_input.setPlaceholderText(tr("Pfad zum Scanprogramm"))
        self.scan_programm_input.setToolTip(
            tr("Dieses Programm startet der Knopf „Jetzt scannen“ in der Werkzeugleiste.\n"
            "Gescannt wird dort; der neue Scan erscheint danach von selbst im Scan-Ordner.")
        )
        scan_row.addWidget(self.scan_programm_input, 1)
        self.scan_programm_browse = QPushButton(tr("Durchsuchen…"))
        self.scan_programm_browse.clicked.connect(self._browse_scan_programm)
        scan_row.addWidget(self.scan_programm_browse)
        # Issue #338: gefundene Scanprogramme zur Auswahl (erst beim Aufklappen gesucht)
        self.scan_programm_vorschlag = QPushButton(tr("Vorschläge"))
        self.scan_programm_vorschlag.setToolTip(
            tr("Zeigt die Scanprogramme, die auf diesem Rechner gefunden wurden.\n"
            "Ein laufendes Scanprogramm steht ganz oben.")
        )
        self.scan_programm_vorschlag_menu = QMenu(self.scan_programm_vorschlag)
        self.scan_programm_vorschlag_menu.aboutToShow.connect(self._fuelle_scan_vorschlaege)
        self.scan_programm_vorschlag.setMenu(self.scan_programm_vorschlag_menu)
        scan_row.addWidget(self.scan_programm_vorschlag)
        scan_layout.addRow(tr("Scanprogramm:"), scan_row)
        # Issue #339: Ordner, in dem das Scanprogramm neue Scans ablegt
        eingang_row = QHBoxLayout()
        self.scan_eingang_input = QLineEdit()
        self.scan_eingang_input.setPlaceholderText(tr("Ordner, in dem das Scanprogramm speichert"))
        self.scan_eingang_input.setToolTip(
            tr("Nach „Jetzt scannen“ wechselt die Ansicht in diesen Ordner,\n"
            "und der neue Scan wird gleich ausgewählt.")
        )
        eingang_row.addWidget(self.scan_eingang_input, 1)
        self.scan_eingang_browse = QPushButton(tr("Durchsuchen…"))
        self.scan_eingang_browse.clicked.connect(self._browse_scan_eingang)
        eingang_row.addWidget(self.scan_eingang_browse)
        scan_layout.addRow(tr("Neue Scans landen in:"), eingang_row)
        self.scan_eingang_auto_check = QCheckBox(
            tr("Nach „Jetzt scannen“ immer automatisch in diesen Ordner wechseln")
        )
        self.scan_eingang_auto_check.setToolTip(
            tr("Ausgeschaltet fragt das Programm vor dem Wechsel nach.")
        )
        scan_layout.addRow(self.scan_eingang_auto_check)
        layout.addWidget(scan_group)

        # PDF oeffnen (Issues #74/#76)
        open_group = QGroupBox(tr("PDF öffnen (Doppelklick auf ein Thumbnail)"))
        open_layout = QFormLayout(open_group)

        self.pdf_open_mode_combo = QComboBox()
        for mode_id, label in OPEN_MODES:
            self.pdf_open_mode_combo.addItem(label, mode_id)
        self.pdf_open_mode_combo.setToolTip(
            tr("Integrierte Vorschau: eigenes Fenster in der App, öffnet sofort.\n"
            "Standardprogramm: was Windows/macOS für PDFs eingestellt hat\n"
            "(oft der Browser).\n"
            "Eigenes Programm: z. B. PDF-XChange Editor oder Acrobat.")
        )
        self.pdf_open_mode_combo.currentIndexChanged.connect(self._update_pdf_open_command_enabled)
        open_layout.addRow(tr("Öffnen mit:"), self.pdf_open_mode_combo)

        command_row = QHBoxLayout()
        self.pdf_open_command_input = QLineEdit()
        self.pdf_open_command_input.setPlaceholderText(
            tr("Pfad zum Programm, z. B. C:\\Program Files\\Tracker Software\\PDF Editor\\PDFXEdit.exe")
        )
        command_row.addWidget(self.pdf_open_command_input, 1)
        self.pdf_open_command_browse = QPushButton(tr("Durchsuchen…"))
        self.pdf_open_command_browse.clicked.connect(self._browse_pdf_open_command)
        command_row.addWidget(self.pdf_open_command_browse)
        open_layout.addRow(tr("Programm:"), command_row)

        open_hint = QLabel(
            tr("Die kleine Vorschau unten im mittleren Bereich ist davon unabhängig "
            "und immer aktiv.")
        )
        stil(open_hint, "color: $grau_hinweis;")
        open_hint.setWordWrap(True)
        open_layout.addRow(open_hint)

        layout.addWidget(open_group)

        # Tonwerte beim Entzerren fotografierter Dokumente (Issue #205)
        foto_group = QGroupBox(tr("Fotos entzerren (Rechtsklick auf ein Bild)"))
        foto_layout = QFormLayout(foto_group)
        self.bild_tonwerte_combo = QComboBox()
        for schluessel in TONWERTE:
            self.bild_tonwerte_combo.addItem(TONWERT_NAMEN[schluessel], schluessel)
        self.bild_tonwerte_combo.setToolTip(
            tr("Farbe aufgehellt: Papier weiß, Schrift kräftig, Stempel und Logos bleiben farbig.\n"
            "Graustufen: wie oben, ohne Farbe.\nSchwarzweiß: nur Schwarz und Weiß (kleinste Datei).")
        )
        foto_layout.addRow(tr("Tonwerte:"), self.bild_tonwerte_combo)
        foto_hint = QLabel(
            tr("Gilt für \"In PDF umwandeln und automatisch/von Hand entzerren\". Im Entzerren-Fenster "
            "lässt sich die Wahl für den einzelnen Auftrag ändern.")
        )
        stil(foto_hint, "color: $grau_hinweis;")
        foto_hint.setWordWrap(True)
        foto_layout.addRow(foto_hint)
        layout.addWidget(foto_group)

        # Original nach Umwandeln/Trennen (Issues #184, #187)
        original_group = QGroupBox(tr("Original nach dem Umwandeln und Trennen"))
        original_layout = QFormLayout(original_group)
        self.original_combos = {}
        for aktion, label in AKTIONEN.items():
            combo = QComboBox()
            combo.addItem(tr("Jedes Mal fragen"), None)
            combo.addItem(tr("In den Papierkorb verschieben"), True)
            combo.addItem(tr("Behalten"), False)
            combo.setToolTip(tr("Mit Strg+Z holst du ein weggeräumtes Original zurück."))
            self.original_combos[aktion] = combo
            original_layout.addRow(f"{label}:", combo)
        layout.addWidget(original_group)

        layout.addStretch()

        # Der Reiter ist hoeher als viele Bildschirme (Issue #235): ohne
        # Scrollbereich quetscht Qt die Gruppen zusammen, bis die Texte
        # unleserlich uebereinander liegen. Wie im KI-Reiter scrollen lassen.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(tab)
        from PyQt6.QtWidgets import QAbstractScrollArea
        scroll.setSizeAdjustPolicy(QAbstractScrollArea.SizeAdjustPolicy.AdjustToContents)
        return scroll

    def _create_advanced_tab(self) -> QWidget:
        """Erstellt den Reiter „Erweitert“: selten gebrauchte Gruppen, einklappbar (Issue #317)."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        advanced_hint = QLabel(tr(
            "Selten gebrauchte Einstellungen. Ein Klick auf eine Überschrift klappt die Gruppe auf."
        ))
        stil(advanced_hint, "color: $grau_hinweis;")
        advanced_hint.setWordWrap(True)
        layout.addWidget(advanced_hint)


        # Cache-Einstellungen
        cache_group = QGroupBox(tr("PDF-Analyse-Cache"))
        cache_layout = QVBoxLayout(cache_group)

        self.persist_cache_checkbox = QCheckBox(tr("Cache über Programmende hinaus speichern"))
        self.persist_cache_checkbox.setToolTip(
            tr("Wenn aktiviert, werden PDF-Analysen auf der Festplatte gespeichert.\n"
            "Beim nächsten Start sind bereits analysierte PDFs sofort verfügbar.\n"
            "Dies beschleunigt besonders große Ordner erheblich.")
        )
        cache_layout.addWidget(self.persist_cache_checkbox)

        self.llm_precache_checkbox = QCheckBox(tr("LLM-Vorschläge im Hintergrund vorladen (Pre-Caching)"))
        self.llm_precache_checkbox.setToolTip(
            tr("Wenn aktiviert, werden LLM-Namensvorschläge bereits im Hintergrund\n"
            "abgerufen, bevor Sie den Umbenennen-Dialog öffnen.\n"
            "Dies beschleunigt den Dialog, verursacht aber mehr API-Aufrufe.\n"
            "Deaktivieren für Debugging oder um API-Kosten zu sparen.")
        )
        cache_layout.addWidget(self.llm_precache_checkbox)

        # Cache leeren Button
        cache_buttons_layout = QHBoxLayout()

        self.clear_cache_button = QPushButton(tr("Cache leeren"))
        self.clear_cache_button.setToolTip(tr("Löscht alle gecachten PDF-Analysen"))
        self.clear_cache_button.clicked.connect(self._clear_cache)
        cache_buttons_layout.addWidget(self.clear_cache_button)

        self.cache_stats_label = QLabel("")
        cache_buttons_layout.addWidget(self.cache_stats_label)
        cache_buttons_layout.addStretch()

        cache_layout.addLayout(cache_buttons_layout)

        layout.addWidget(EinklappGruppe(cache_group))

        # Windows-Explorer-Integration (nur unter Windows sinnvoll)
        if sys.platform == "win32":
            explorer_group = QGroupBox(tr("Windows-Explorer-Integration"))
            explorer_layout = QVBoxLayout(explorer_group)

            self.explorer_menu_checkbox = QCheckBox(
                tr("Im Rechtsklick-Menü des Explorers anzeigen "
                "(\"PDF Sortier Meister von hier öffnen\")")
            )
            self.explorer_menu_checkbox.setToolTip(
                tr("Fügt einen Eintrag zum Kontextmenü hinzu für:\n"
                "  - Ordner (Rechtsklick auf Ordner-Icon)\n"
                "  - Ordner-Hintergrund (Rechtsklick in den leeren Bereich)\n"
                "  - PDF-Dateien (Ordner wird gewechselt, PDF selektiert,\n"
                "    Umbenennungs-Dialog mit KI-Vorschlag öffnet sich)\n"
                "Läuft das Programm bereits, wird der Pfad an die offene\n"
                "Instanz übergeben statt eine zweite zu starten.")
            )
            explorer_layout.addWidget(self.explorer_menu_checkbox)

            self.explorer_info_label = QLabel("")
            stil(self.explorer_info_label, "color: $grau_hinweis;")
            self.explorer_info_label.setWordWrap(True)
            explorer_layout.addWidget(self.explorer_info_label)

            layout.addWidget(EinklappGruppe(explorer_group))

        # Update-Pruefung (Issue #73)
        update_group = QGroupBox(tr("Updates"))
        update_layout = QVBoxLayout(update_group)

        self.update_check_checkbox = QCheckBox(tr("Beim Programmstart auf neue Versionen prüfen"))
        self.update_check_checkbox.setToolTip(
            tr("Fragt kurz nach dem Start die Versionsnummer des neuesten Releases\n"
            "auf GitHub ab. Es werden keine Daten über Sie oder Ihre Dokumente\n"
            "gesendet. Manuell jederzeit über Hilfe > Nach Updates suchen.")
        )
        update_layout.addWidget(self.update_check_checkbox)

        update_info = QLabel(
            tr("Es wird nur die Versionsnummer des neuesten Releases abgerufen; "
            "heruntergeladen und installiert wird nichts automatisch.")
        )
        stil(update_info, "color: $grau_hinweis;")
        update_info.setWordWrap(True)
        update_layout.addWidget(update_info)

        layout.addWidget(EinklappGruppe(update_group))

        # Backup-Erinnerung (Issue #14)
        backup_group = QGroupBox(tr("Backup-Erinnerung"))
        backup_layout = QHBoxLayout(backup_group)
        backup_layout.addWidget(QLabel(tr("Alle", "Abstand")))
        self.backup_days_spin = QSpinBox()
        self.backup_days_spin.setRange(0, 365)
        self.backup_days_spin.setSuffix(tr(" Tage"))
        self.backup_days_spin.setToolTip(
            tr("Abstand, in dem gefragt wird, ob ein Backup gemacht wurde.\n"
            "0 = Erinnerung aus. Ein aktuelles Macrium-Reflect-Log ersetzt die Frage.")
        )
        backup_layout.addWidget(self.backup_days_spin)
        backup_layout.addWidget(QLabel(tr("nach einem Backup fragen (0 = aus)")))
        backup_layout.addStretch()
        layout.addWidget(EinklappGruppe(backup_group))

        # Unterstuetzen-Hinweis (Issue #115)
        support_group = QGroupBox(tr("Unterstützen"))
        support_layout = QVBoxLayout(support_group)
        self.support_hint_disabled_checkbox = QCheckBox(tr("Nicht mehr an das Unterstützen erinnern"))
        self.support_hint_disabled_checkbox.setToolTip(
            tr("Blendet den gelegentlichen Hinweis aus. Über Hilfe > Unterstützen ...\n"
            "lässt sich der Dialog jederzeit öffnen.")
        )
        support_layout.addWidget(self.support_hint_disabled_checkbox)
        layout.addWidget(EinklappGruppe(support_group))

        # Debug-Bereich
        debug_group = QGroupBox(tr("Debug / Zurücksetzen"))
        debug_layout = QVBoxLayout(debug_group)

        debug_info = QLabel(
            tr("<i>Achtung: Diese Aktionen können nicht rückgängig gemacht werden!</i>")
        )
        stil(debug_info, "color: $rot_text_kraeftig;")
        debug_layout.addWidget(debug_info)

        debug_buttons_layout = QHBoxLayout()

        self.clear_learning_button = QPushButton(tr("🗑 Gelernte Ordnervorschläge löschen"))
        self.clear_learning_button.setToolTip(
            tr("Löscht alle gelernten Zuordnungen (Sortierhistorie, Ordnerstatistiken).\n"
            "Das Programm startet danach quasi 'neu' ohne Lernfortschritt.")
        )
        self.clear_learning_button.clicked.connect(self._clear_learned_data)
        debug_buttons_layout.addWidget(self.clear_learning_button)

        debug_buttons_layout.addStretch()
        debug_layout.addLayout(debug_buttons_layout)

        # Statistik-Label
        self.learning_stats_label = QLabel("")
        debug_layout.addWidget(self.learning_stats_label)
        self._update_learning_stats()

        tausch = QGroupBox(tr("Zuordnungen zwischen Rechnern austauschen"))
        tausch_layout = QVBoxLayout(tausch)
        hinweis = QLabel(tr("Ordnernamen und gelernte Stichwörter können persönliche Angaben enthalten. Nur in vertrauenswürdigen Ordnern austauschen."))
        hinweis.setWordWrap(True)
        tausch_layout.addWidget(hinweis)
        for text, aus in ((tr("Zuordnungen exportieren…"), True), (tr("Zuordnungen importieren…"), False)):
            knopf = QPushButton(text)
            knopf.clicked.connect(lambda _, export=aus: self._lerntransfer(export))
            tausch_layout.addWidget(knopf)
        layout.addWidget(EinklappGruppe(tausch))
        layout.addWidget(EinklappGruppe(debug_group))

        layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(tab)
        return scroll

    # ------------------------------------------------------------------ Dokumentensuche (Registerkarte „Suche“)

    def _create_search_tab(self) -> QWidget:
        """Registerkarte „Suche“: alle Felder der ``SearchConfig`` (Dokumentensuche, ``src/search``).

        Die Felder liegen in einem Scrollbereich; geladen wird in
        ``_load_search_settings``, gespeichert in ``_save_search_settings``.
        """
        from PyQt6.QtWidgets import QListWidget, QMenu, QScrollArea, QTimeEdit, QToolButton

        inner = QWidget()
        layout = QVBoxLayout(inner)

        self.search_active_check = QCheckBox(
            tr("Dokumentensuche eingeschaltet (Volltextindex über die unten gewählten Ordner)")
        )
        self.search_active_check.setToolTip(
            tr("Durchsucht PDFs (mit Texterkennung), Office-Dateien, Markdown und Mails\n"
            "nach Stichwörtern. Der Index ist eine lokale Datenbank; Dateien werden\n"
            "nur gelesen, nie verändert.")
        )
        layout.addWidget(self.search_active_check)
        search_hint = QLabel(
            tr("Alles bleibt auf diesem Rechner: Index und erkannter Text liegen in einer "
            "lokalen Datenbank, nichts wird gesendet. Ohne Einschalten wird nichts indiziert.")
        )
        stil(search_hint, "color: $grau_hinweis;")
        search_hint.setWordWrap(True)
        layout.addWidget(search_hint)

        # Ordner und Laufwerke
        folders_group = QGroupBox(tr("Ordner und Laufwerke"))
        folders_layout = QVBoxLayout(folders_group)
        folders_layout.addWidget(QLabel(tr("Vollständig durchsuchte Ordner oder Laufwerke:")))
        self.search_roots_list = QListWidget()
        self.search_roots_list.setMaximumHeight(90)
        folders_layout.addWidget(self.search_roots_list)
        roots_buttons = QHBoxLayout()
        self.search_roots_add = QPushButton(tr("Ordner hinzufügen…"))
        self.search_roots_add.clicked.connect(
            lambda: self._search_list_add_folder(self.search_roots_list, tr("Ordner oder Laufwerk hinzufügen"))
        )
        roots_buttons.addWidget(self.search_roots_add)
        netz = QPushButton(tr("Netzordner…"))
        netz.clicked.connect(self._netzordner)
        roots_buttons.addWidget(netz)
        self.search_roots_suggest = QToolButton()
        self.search_roots_suggest.setText(tr("Vorschläge"))
        self.search_roots_suggest.setToolTip(tr("Scan- und Zielordner, Laufwerke bzw. Benutzerordner und Volumes"))
        self.search_roots_suggest.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.search_roots_suggest_menu = QMenu(self.search_roots_suggest)
        self.search_roots_suggest_menu.aboutToShow.connect(self._search_fill_suggestions)
        self.search_roots_suggest.setMenu(self.search_roots_suggest_menu)
        roots_buttons.addWidget(self.search_roots_suggest)
        self.search_roots_remove = QPushButton(tr("Entfernen"))
        self.search_roots_remove.clicked.connect(lambda: self._search_list_remove(self.search_roots_list))
        roots_buttons.addWidget(self.search_roots_remove)
        roots_buttons.addStretch()
        folders_layout.addLayout(roots_buttons)

        folders_layout.addWidget(QLabel(
            tr("Vorrang-Ordner (bei jedem Lauf zuerst; neue Scans im ersten Ordner werden sofort texterkannt):")
        ))
        self.search_priority_list = QListWidget()
        self.search_priority_list.setMaximumHeight(70)
        folders_layout.addWidget(self.search_priority_list)
        prio_buttons = QHBoxLayout()
        self.search_priority_add = QPushButton(tr("Ordner hinzufügen…"))
        self.search_priority_add.clicked.connect(
            lambda: self._search_list_add_folder(self.search_priority_list, tr("Vorrang-Ordner hinzufügen"))
        )
        prio_buttons.addWidget(self.search_priority_add)
        self.search_priority_remove = QPushButton(tr("Entfernen"))
        self.search_priority_remove.clicked.connect(lambda: self._search_list_remove(self.search_priority_list))
        prio_buttons.addWidget(self.search_priority_remove)
        prio_buttons.addStretch()
        folders_layout.addLayout(prio_buttons)

        folders_layout.addWidget(QLabel(tr("Ordnernamen, die überall übersprungen werden (einer je Zeile):")))
        self.search_exclude_names_edit = QPlainTextEdit()
        self.search_exclude_names_edit.setMaximumHeight(70)
        folders_layout.addWidget(self.search_exclude_names_edit)

        folders_layout.addWidget(QLabel(tr("Vollständige Pfade, die übersprungen werden:")))
        self.search_exclude_paths_list = QListWidget()
        self.search_exclude_paths_list.setMaximumHeight(60)
        folders_layout.addWidget(self.search_exclude_paths_list)
        excl_buttons = QHBoxLayout()
        self.search_exclude_paths_add = QPushButton(tr("Pfad hinzufügen…"))
        self.search_exclude_paths_add.clicked.connect(
            lambda: self._search_list_add_folder(self.search_exclude_paths_list, tr("Auszuschließenden Ordner wählen"))
        )
        excl_buttons.addWidget(self.search_exclude_paths_add)
        self.search_exclude_paths_remove = QPushButton(tr("Entfernen"))
        self.search_exclude_paths_remove.clicked.connect(
            lambda: self._search_list_remove(self.search_exclude_paths_list)
        )
        excl_buttons.addWidget(self.search_exclude_paths_remove)
        excl_buttons.addStretch()
        folders_layout.addLayout(excl_buttons)

        ext_row = QFormLayout()
        self.search_extensions_edit = QLineEdit()
        self.search_extensions_edit.setToolTip(tr("Mit Leerzeichen getrennt, z. B.: .pdf .md .docx .xlsx .odt .doc .xls .eml .emlx .msg"))
        ext_row.addRow(tr("Dateiendungen:"), self.search_extensions_edit)
        folders_layout.addLayout(ext_row)
        layout.addWidget(folders_group)

        # Mails
        mail_group = QGroupBox(tr("Mails (Thunderbird, Apple Mail)"))
        mail_layout = QVBoxLayout(mail_group)
        self.search_mails_check = QCheckBox(tr("Mails in den Index aufnehmen (jede Mail einzeln, Anhänge nur mit Namen)"))
        mail_layout.addWidget(self.search_mails_check)
        self.search_thunderbird_label = QLabel("")
        stil(self.search_thunderbird_label, "color: $grau_hinweis;")
        self.search_thunderbird_label.setWordWrap(True)
        mail_layout.addWidget(self.search_thunderbird_label)
        mail_layout.addWidget(QLabel(tr("Postfach-Ordner (leer = von selbst: Thunderbird-Standardprofil, auf dem Mac auch Apple Mail):")))
        self.search_mail_folders_list = QListWidget()
        self.search_mail_folders_list.setMaximumHeight(60)
        mail_layout.addWidget(self.search_mail_folders_list)
        mail_buttons = QHBoxLayout()
        self.search_mail_folders_add = QPushButton(tr("Ordner hinzufügen…"))
        self.search_mail_folders_add.clicked.connect(
            lambda: self._search_list_add_folder(self.search_mail_folders_list, tr("Postfach-Ordner (Mail/, ImapMail/) wählen"))
        )
        mail_buttons.addWidget(self.search_mail_folders_add)
        self.search_mail_folders_remove = QPushButton(tr("Entfernen"))
        self.search_mail_folders_remove.clicked.connect(
            lambda: self._search_list_remove(self.search_mail_folders_list)
        )
        mail_buttons.addWidget(self.search_mail_folders_remove)
        mail_buttons.addStretch()
        self.search_mail_help_button = QPushButton(tr("Outlook und andere Mailprogramme…"))
        self.search_mail_help_button.setToolTip(tr("Wie Mails aus Outlook, Apple Mail und anderen Programmen in die Suche kommen"))
        self.search_mail_help_button.clicked.connect(self._search_mail_help)
        mail_buttons.addWidget(self.search_mail_help_button)
        mail_layout.addLayout(mail_buttons)
        layout.addWidget(mail_group)

        # Texterkennung
        ocr_group = QGroupBox(tr("Texterkennung (OCR) für gescannte PDFs"))
        ocr_layout = QFormLayout(ocr_group)
        self.search_ocr_check = QCheckBox(tr("Bildseiten ohne Text mit Tesseract erkennen"))
        ocr_layout.addRow(self.search_ocr_check)
        self.search_ocr_languages_edit = QLineEdit()
        self.search_ocr_languages_edit.setToolTip(tr("Tesseract-Sprachen, mit + verbunden, z. B. deu+eng"))
        ocr_layout.addRow(tr("Sprachen:"), self.search_ocr_languages_edit)
        self.search_ocr_max_pages_spin = QSpinBox()
        self.search_ocr_max_pages_spin.setRange(0, 100000)
        self.search_ocr_max_pages_spin.setSpecialValueText(tr("keine Grenze"))
        self.search_ocr_max_pages_spin.setToolTip(tr("PDFs mit mehr Bildseiten werden nicht automatisch texterkannt"))
        ocr_layout.addRow(tr("Höchstens Bildseiten je PDF:"), self.search_ocr_max_pages_spin)
        self.search_ocr_status_label = QLabel("")
        stil(self.search_ocr_status_label, "color: $grau_hinweis;")
        self.search_ocr_status_label.setWordWrap(True)
        ocr_layout.addRow(self.search_ocr_status_label)
        layout.addWidget(ocr_group)

        # Bedeutungssuche fuer den Chat (Issue #230)
        layout.addWidget(self._create_meaning_group())

        # Cloud-Dateien und Grenzen
        limits_group = QGroupBox(tr("Cloud-Dateien und Grenzen"))
        limits_layout = QFormLayout(limits_group)
        self.search_cloud_check = QCheckBox(
            tr("Nur in der Cloud liegende Dateien (OneDrive, iCloud Drive) zum Lesen herunterladen")
        )
        self.search_cloud_check.setToolTip(tr("Sonst werden solche Dateien nur mit ihrem Namen aufgenommen."))
        limits_layout.addRow(self.search_cloud_check)
        self.search_max_size_spin = QSpinBox()
        self.search_max_size_spin.setRange(1, 100000)
        self.search_max_size_spin.setSuffix(" MB")
        limits_layout.addRow(tr("Größere Dateien nur mit Namen aufnehmen ab:"), self.search_max_size_spin)
        layout.addWidget(limits_group)

        # Hintergrundindexierung
        bg_group = QGroupBox(tr("Hintergrundindexierung"))
        bg_layout = QFormLayout(bg_group)
        self.search_background_check = QCheckBox(tr("Einmal täglich im Hintergrund indizieren, sobald der Rechner nicht "
                                                  "benutzt wird"))
        bg_layout.addRow(self.search_background_check)
        self.search_background_time_edit = QTimeEdit()
        self.search_background_time_edit.setDisplayFormat("HH:mm")
        bg_layout.addRow(tr("Frühestens ab:"), self.search_background_time_edit)
        bg_hint = QLabel(
            tr("Der Lauf beginnt erst, wenn der Rechner 10 Minuten nicht benutzt wurde, und hält an, "
            "sobald Sie weiterarbeiten; im nächsten Leerlauf geht er weiter. War der Rechner zur "
            "eingestellten Zeit aus, wird der Lauf nach dem Einschalten nachgeholt – ebenfalls erst "
            "im Leerlauf, nicht direkt nach dem Start. Eingerichtet wird er beim Speichern über die "
            "Aufgabenplanung (Windows) bzw. einen LaunchAgent (macOS), Administratorrechte sind "
            "nicht nötig.")
        )
        if sys.platform.startswith("linux"):
            bg_hint.setText(tr("Unter Linux übernimmt systemd im Benutzerkonto den täglichen Lauf. Ohne Leerlaufmeldung des Desktops beginnt er zur geplanten Zeit."))
        stil(bg_hint, "color: $grau_hinweis;")
        bg_hint.setWordWrap(True)
        from src.search import zeitplan
        self._planbar = zeitplan.backend() is not None
        if not self._planbar:
            self.search_background_check.setEnabled(False)
            self.search_background_time_edit.setEnabled(False)
            bg_hint.setText(tr("Auf diesem System ist kein Zeitplan verfügbar. Bitte starten Sie die Indexierung manuell."))
        bg_layout.addRow(bg_hint)
        layout.addWidget(bg_group)

        # Browser-Oberflaeche
        web_group = QGroupBox(tr("Browser-Oberfläche (nur auf diesem Rechner erreichbar)"))
        web_layout = QFormLayout(web_group)
        self.search_web_check = QCheckBox(tr("Browser-Oberfläche der Suche einschalten"))
        web_layout.addRow(self.search_web_check)
        self.search_web_login_check = QCheckBox(tr("Bei der Anmeldung automatisch starten (nicht nötig)"))
        self.search_web_login_check.setToolTip(
            tr("Legt eine Anmeldeaufgabe an. Manche Virenscanner, z. B. Microsoft Defender, melden das bei "
            "unsignierten Programmen als verdächtig und entfernen den Hintergrunddienst.")
        )
        self.search_web_login_check.setEnabled(self._planbar)
        web_layout.addRow(self.search_web_login_check)
        self.search_web_port_spin = QSpinBox()
        self.search_web_port_spin.setRange(1024, 65535)
        web_layout.addRow(tr("Port:"), self.search_web_port_spin)
        web_hint = QLabel(
            tr("Geöffnet wird sie im Reiter „Suche“ mit „Im Browser öffnen“; dabei startet sie bei Bedarf "
            "von selbst. Beim automatischen Start läuft sie ab der Anmeldung im Hintergrund – das "
            "melden manche Virenscanner (z. B. Microsoft Defender) als verdächtig.")
        )
        stil(web_hint, "color: $grau_hinweis;")
        web_hint.setWordWrap(True)
        web_layout.addRow(web_hint)
        layout.addWidget(web_group)

        # KI-Assistenten (MCP), Baustein 3 aus docs/CHAT_MCP_PLAN.md
        layout.addWidget(self._create_mcp_group())

        # Leistung
        perf_group = QGroupBox(tr("Leistung"))
        perf_layout = QFormLayout(perf_group)
        self.search_processes_spin = QSpinBox()
        self.search_processes_spin.setRange(0, 64)
        self.search_processes_spin.setSpecialValueText(tr("automatisch (halbe Kernzahl, höchstens 8)"))
        perf_layout.addRow(tr("Arbeitsprozesse:"), self.search_processes_spin)
        layout.addWidget(perf_group)

        # Textebene (Phase 5b)
        text_group = QGroupBox(tr("Gescannte PDFs verbessern (Textebene, Drehung, Schräglage)"))
        text_layout = QFormLayout(text_group)
        self.search_textlayer_combo = QComboBox()
        for label, stufe in (
            (tr("Nur neue Scans im ersten Vorrang-Ordner (Standard)"), "neue_scans"),
            (tr("Aus – keine PDF wird verändert"), "aus"),
            (tr("Alle texterkannten PDFs (auch Altbestand, nur auf ausdrücklichen Wunsch)"), "alle"),
        ):
            self.search_textlayer_combo.addItem(label, stufe)
        self._search_textlayer_previous = "aus"
        self.search_textlayer_combo.currentIndexChanged.connect(self._on_search_textlayer_changed)
        text_layout.addRow(tr("Textebene schreiben:"), self.search_textlayer_combo)
        self.search_textlayer_backup_days_spin = QSpinBox()
        self.search_textlayer_backup_days_spin.setRange(0, 3650)
        self.search_textlayer_backup_days_spin.setSuffix(tr(" Tage"))
        self.search_textlayer_backup_days_spin.setSpecialValueText(tr("unbegrenzt"))
        text_layout.addRow(tr("Sicherungskopien aufbewahren:"), self.search_textlayer_backup_days_spin)
        self.search_textlayer_protocol_button = QPushButton(tr("Geänderte PDFs anzeigen / rückgängig machen…"))
        self.search_textlayer_protocol_button.setToolTip(
            tr("Protokoll aller PDFs, die eine Textebene bekommen haben; einzelne Änderungen zurücknehmen")
        )
        self.search_textlayer_protocol_button.clicked.connect(self._open_textlayer_protocol)
        text_layout.addRow(self.search_textlayer_protocol_button)
        text_hint = QLabel(
            tr("Der erkannte Text wird als unsichtbare Textebene in die PDF gelegt, damit auch "
            "andere Programme (Explorer-Suche, Acrobat, PaperPort) ihn finden und man ihn "
            "markieren kann. Das Scanbild bleibt unverändert; vor jeder Änderung entsteht "
            "eine Sicherungskopie. Geschrieben wird beim nächsten Indexlauf, auch wenn die "
            "Datei inzwischen einsortiert ist. Signierte, verschlüsselte und PDF/A-Dateien "
            "sowie geöffnete Dateien bleiben unberührt.")
        )
        stil(text_hint, "color: $grau_hinweis;")
        text_hint.setWordWrap(True)
        text_layout.addRow(text_hint)
        # Gedrehte Scans (Issue #151)
        self.search_autorotate_combo = QComboBox()
        for label, stufe in (
            (tr("Nur neue Scans im ersten Vorrang-Ordner (Standard)"), "neue_scans"),
            (tr("Aus – Seiten bleiben, wie sie gescannt wurden"), "aus"),
            (tr("Alle PDFs, deren Texterkennung eine gedrehte Seite findet"), "alle"),
        ):
            self.search_autorotate_combo.addItem(label, stufe)
        self.search_autorotate_combo.setToolTip(
            tr("Liest die Texterkennung eine Seite erst gedreht richtig, wird die PDF so gespeichert")
        )
        text_layout.addRow(tr("Gedrehte Seiten richtig herum speichern:"), self.search_autorotate_combo)
        rotate_hint = QLabel(
            tr("Liest die Texterkennung eine Seite nicht, weil sie auf dem Kopf steht oder quer "
            "liegt, versucht sie die drei anderen Lagen und nimmt die beste. So herum wird die "
            "Seite gespeichert – mit Sicherungskopie, im Protokoll oben, rückgängig wie die "
            "Textebene. Nur die Drehangabe ändert sich, das Scanbild bleibt unverändert.")
        )
        stil(rotate_hint, "color: $grau_hinweis;")
        rotate_hint.setWordWrap(True)
        text_layout.addRow(rotate_hint)
        # Schief gescannte Seiten (Issue #165)
        self.search_deskew_combo = QComboBox()
        for label, stufe in (
            (tr("Nur neue Scans im ersten Vorrang-Ordner (Standard)"), "neue_scans"),
            (tr("Aus – Seiten bleiben, wie sie gescannt wurden"), "aus"),
            (tr("Alle neu eingelesenen gescannten PDFs"), "alle"),
        ):
            self.search_deskew_combo.addItem(label, stufe)
        self.search_deskew_combo.setToolTip(
            tr("Schief eingezogene Seiten werden um den kleinen Winkel gerade gedreht")
        )
        text_layout.addRow(tr("Schief gescannte Seiten gerade ausrichten:"), self.search_deskew_combo)
        deskew_hint = QLabel(
            tr("Beim Einlesen wird gemessen, ob die Zeilen eines Scans schräg stehen (ab 0,3°). Dann "
            "dreht PDFSM den Seiteninhalt um diesen Winkel gerade – mit Sicherungskopie, im Protokoll "
            "oben, rückgängig wie die Textebene. Das Scanbild wird dabei nicht neu berechnet, eine "
            "vorhandene Textebene dreht mit. Einzelne PDFs: Rechtsklick › Drehen › Gerade ausrichten.")
        )
        stil(deskew_hint, "color: $grau_hinweis;")
        deskew_hint.setWordWrap(True)
        text_layout.addRow(deskew_hint)
        layout.addWidget(text_group)

        # Speicherort und Uebernahme
        storage_group = QGroupBox(tr("Speicherort und Übernahme"))
        storage_layout = QFormLayout(storage_group)
        db_row = QHBoxLayout()
        self.search_db_path_edit = QLineEdit()
        self.search_db_path_edit.setToolTip(
            tr("Leer = Standardort im Datenverzeichnis. Bei einer übernommenen PDFsuche\n"
            "zeigt der Wert auf deren bisherige Datenbank.")
        )
        db_row.addWidget(self.search_db_path_edit, 1)
        self.search_db_browse = QPushButton(tr("Durchsuchen…"))
        self.search_db_browse.clicked.connect(self._browse_search_db)
        db_row.addWidget(self.search_db_browse)
        storage_layout.addRow(tr("Datenbank:"), db_row)
        self.search_migrate_button = QPushButton(tr("Vorhandene PDFsuche übernehmen…"))
        self.search_migrate_button.setToolTip(
            tr("Einstellungen und Datenbank des früheren, eigenständigen Programms PDFsuche übernehmen")
        )
        self.search_migrate_button.clicked.connect(self._open_search_migration)
        storage_layout.addRow(self.search_migrate_button)
        layout.addWidget(storage_group)

        layout.addStretch()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(inner)
        return scroll

    # Bedeutungssuche im Reiter „Suche“ (Issue #230)

    def _create_meaning_group(self) -> QGroupBox:
        """Gruppe „Bedeutungssuche für den Chat“: Schalter (Standard aus), Stand, Modell laden.

        Die Logik liegt Qt-frei in ``src/search/bedeutung.py``. Ollama wird nur gefragt,
        wenn der Nutzer den Schalter setzt oder das Modell laedt - nicht beim Oeffnen.
        """
        from src.search import bedeutung

        group = QGroupBox(tr("Bedeutungssuche für den Chat (lokal über Ollama)"))
        box = QVBoxLayout(group)
        self.search_meaning_check = QCheckBox(
            tr("Im Chat auch Dokumente finden, die dasselbe meinen, aber andere Wörter benutzen"))
        self.search_meaning_check.clicked.connect(self._on_search_meaning_clicked)
        box.addWidget(self.search_meaning_check)
        zeile = QHBoxLayout()
        self.search_meaning_status_label = QLabel("")
        self.search_meaning_status_label.setStyleSheet("color: gray;")
        self.search_meaning_status_label.setWordWrap(True)
        zeile.addWidget(self.search_meaning_status_label, 1)
        self.search_meaning_model_button = QPushButton(tr("Modell laden (ca. 620 MB)"))
        self.search_meaning_model_button.setToolTip(
            tr("Lädt das Modell {modell} einmalig über Ollama herunter").format(modell=bedeutung.MODELL_STANDARD))
        self.search_meaning_model_button.clicked.connect(self._search_meaning_model_laden)
        zeile.addWidget(self.search_meaning_model_button)
        box.addLayout(zeile)
        hint = QLabel(
            tr("Beispiel: Die Frage „Was zahle ich für meine Autoversicherung?“ findet auch die Rechnung, in der "
               "nur „Kraftfahrtversicherung“ steht. Dazu berechnet der Indexlauf für jede Seite einmalig "
               "Bedeutungswerte – mit einem kleinen Modell, das über Ollama auf diesem Rechner läuft; kein Text "
               "verlässt den Rechner. Der erste Lauf über ein großes Archiv kann Stunden dauern (ohne Grafikkarte "
               "deutlich länger) und geht in Etappen weiter; neue und geänderte Seiten kommen bei jedem Lauf dazu. "
               "Die Wortsuche und der Reiter „Suche“ bleiben, wie sie sind.")
        )
        hint.setStyleSheet("color: gray;")
        hint.setWordWrap(True)
        box.addWidget(hint)
        self._search_meaning_hintergrund = _Hintergrund(self)
        self._search_meaning_modell = bedeutung.MODELL_STANDARD
        self._search_meaning_url = ""
        return group

    def _search_meaning_stand(self) -> str:
        """„1.234 von 5.678 Seiten vorbereitet“ aus dem Suchindex; leer ohne Datenbank."""
        from src.search.suchindex import Suchindex

        try:
            stand = Suchindex(self.config.get_search_config()).bedeutung_stand()
        except Exception:  # noqa: BLE001 - nur eine Anzeige
            stand = None
        if not stand or not stand["seiten"]:
            return ""
        return tr("{fertig} von {seiten} Seiten vorbereitet").format(
            fertig=f"{stand['fertig']:,}".replace(",", "."), seiten=f"{stand['seiten']:,}".replace(",", "."))

    def _search_meaning_status_setzen(self, vorhanden=...) -> None:
        """Statuszeile; ``vorhanden`` wie ``bedeutung.modell_vorhanden`` (ohne Angabe: Ollama nicht gefragt)."""
        teile = []
        if vorhanden is None:
            teile.append(tr("Ollama läuft nicht – die Bedeutungssuche braucht Ollama auf diesem Rechner."))
        elif vorhanden is False:
            teile.append(tr("Das Modell {modell} fehlt noch – bitte „Modell laden“.").format(
                modell=self._search_meaning_modell))
        elif vorhanden is True:
            teile.append(tr("Modell {modell} ist bereit.").format(modell=self._search_meaning_modell))
        stand = self._search_meaning_stand()
        if stand:
            teile.append(stand)
        elif self.search_meaning_check.isChecked() and vorhanden is not None:
            teile.append(tr("Die Seiten werden beim nächsten Indexlauf vorbereitet."))
        self.search_meaning_status_label.setText(" ".join(teile))
        self.search_meaning_model_button.setEnabled(vorhanden is not True)

    def _on_search_meaning_clicked(self, an: bool) -> None:
        """Einschalten geht nur, wenn Ollama läuft; fehlt das Modell, bietet die Zeile darunter den Download an."""
        from src.search import bedeutung

        if not an:
            self._search_meaning_status_setzen()
            return
        vorhanden = bedeutung.modell_vorhanden(self._search_meaning_url, self._search_meaning_modell)
        if vorhanden is None:
            self.search_meaning_check.setChecked(False)
            QMessageBox.warning(
                self, tr("Bedeutungssuche"),
                tr("Ollama läuft nicht. Die Bedeutungssuche rechnet mit einem lokalen Modell über Ollama.\n\n"
                   "Bitte Ollama starten (oder im Reiter „KI-Assistent (LLM)“ einrichten) und den Schalter noch einmal setzen."))
        self._search_meaning_status_setzen(vorhanden)

    def _search_meaning_model_laden(self) -> None:
        from src.ml.ollama_launcher import pull_model
        from src.search import bedeutung

        url = self._search_meaning_url or bedeutung.URL_STANDARD
        modell = self._search_meaning_modell
        self.search_meaning_model_button.setEnabled(False)
        self.search_meaning_status_label.setText(
            tr("Modell {modell} wird geladen … das kann einige Minuten dauern.").format(modell=modell))
        self._search_meaning_hintergrund.starten(lambda: pull_model(url, modell), self._search_meaning_model_geladen)

    def _search_meaning_model_geladen(self, ergebnis) -> None:
        from src.search import bedeutung

        ok, text = (False, str(ergebnis)) if isinstance(ergebnis, Exception) else ergebnis
        if not ok:
            QMessageBox.warning(self, tr("Bedeutungssuche"),
                                tr("Das Modell konnte nicht geladen werden:\n{text}").format(text=text))
        self._search_meaning_status_setzen(
            bedeutung.modell_vorhanden(self._search_meaning_url, self._search_meaning_modell))

    # KI-Assistenten (MCP) im Reiter „Suche“ (Baustein 3, docs/CHAT_MCP_PLAN.md)

    _MCP_SYMBOL = {
        mcp_einrichtung.EINGERICHTET: "✅",
        mcp_einrichtung.ANDERER_PFAD: "⚠️",
        mcp_einrichtung.FEHLER: "⚠️",
        mcp_einrichtung.INSTALLIERT: "➖",
        mcp_einrichtung.NICHT_GEFUNDEN: "➖",
    }

    def _create_mcp_group(self) -> QGroupBox:
        """Gruppe „KI-Assistenten (MCP)“: Dienst, Werkzeuge, SQL-Schalter, Claude Code, Claude Desktop,
        Hermes Agent (#417).

        Die Logik liegt Qt-frei in ``src/search/mcp_einrichtung.py``. Der Status wird erst
        geprueft, wenn der Reiter sichtbar wird (``_on_tab_changed_mcp``); Claude Code im
        Hintergrund, weil ``claude mcp get`` den Server zur Probe startet. Eine Weiterleitung
        des Chats an Claude Desktop gibt es bewusst nicht (Plan, Abschnitt 1.3).
        """
        from PyQt6.QtWidgets import QApplication

        self._mcp_geprueft = False
        self._mcp_code_status: mcp_einrichtung.Status | None = None
        self._mcp_desktop_status: mcp_einrichtung.Status | None = None
        self._mcp_hermes_status: mcp_einrichtung.Status | None = None
        self._mcp_hintergrund = _Hintergrund(self)

        group = QGroupBox(tr("KI-Assistenten (MCP)"))
        form = QFormLayout(group)

        self.mcp_hint_label = QLabel(
            tr("Claude Desktop, Claude Code und andere MCP-fähige Programme durchsuchen über den "
            "Dienst „pdfsuche“ Ihre Dokumente. Der Assistent fragt vor jeder Aktion. Der Dienst "
            "liest den Index nur.")
        )
        stil(self.mcp_hint_label, "color: $grau_hinweis;")
        self.mcp_hint_label.setWordWrap(True)
        form.addRow(self.mcp_hint_label)

        self.mcp_prompt_copy_button = QPushButton(tr("Einrichtungs-Prompt kopieren – ChatGPT und andere KI-Apps"))
        self.mcp_prompt_copy_button.clicked.connect(self._mcp_prompt_kopieren)
        form.addRow(self.mcp_prompt_copy_button)
        self.mcp_prompt_hint_label = QLabel(
            tr("Fügen Sie den Text in einen neuen Chat ein. Das funktioniert auch mit Claude und Hermes. "
               "Er enthält den lokalen Dienstpfad. Die Einrichtung hängt vom verwendeten Client ab.")
        )
        self.mcp_prompt_hint_label.setWordWrap(True)
        form.addRow(self.mcp_prompt_hint_label)
        self.mcp_meldung_label = QLabel(
            tr("Nach dem Einrichten und nach Änderungen an diesen Einstellungen den Assistenten neu starten.")
        )
        stil(self.mcp_meldung_label, "color: $grau_hinweis;")
        self.mcp_meldung_label.setWordWrap(True)
        form.addRow(self.mcp_meldung_label)

        aufruf = mcp_einrichtung.dienst_aufruf()
        dienst_row = QHBoxLayout()
        self.mcp_dienst_edit = QLineEdit(str(mcp_einrichtung.dienst_pfad()))
        self.mcp_dienst_edit.setReadOnly(True)
        self.mcp_dienst_edit.setCursorPosition(0)
        tipp = tr("So startet ein KI-Assistent den Dienst (stdio).")
        if aufruf.umgebung:
            tipp += tr("\nEntwicklungsmodus, zusätzlich: {0}").format(', '.join((f'{k}={v}' for k, v in aufruf.umgebung.items())))
        self.mcp_dienst_edit.setToolTip(tipp)
        dienst_row.addWidget(self.mcp_dienst_edit, 1)
        self.mcp_dienst_copy_button = QPushButton(tr("Kopieren"))
        self.mcp_dienst_copy_button.clicked.connect(
            lambda: QApplication.clipboard().setText(self.mcp_dienst_edit.text())
        )
        dienst_row.addWidget(self.mcp_dienst_copy_button)
        form.addRow(tr("Dienst:"), dienst_row)

        self.mcp_tools_label = QLabel("")
        self.mcp_tools_label.setWordWrap(True)
        self.mcp_tools_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow(tr("Werkzeuge:"), self.mcp_tools_label)

        self.mcp_sql_check = QCheckBox(tr("SQL-Abfragen auf der Suchdatenbank erlauben (nur lesend)"))
        self.mcp_sql_check.setToolTip(
            tr("Gibt dem Assistenten zusätzlich das Werkzeug sql_abfrage (Summen, Zählungen).\n"
            "Derselbe Schalter wie unter „KI-Assistent (LLM)“ › Chat; er gilt für beide.\n"
            "Der Assistent sieht die Änderung nach seinem nächsten Neustart.")
        )
        form.addRow(self.mcp_sql_check)
        # Ein Wert an zwei Stellen: setChecked mit gleichem Wert sendet kein toggled (keine Schleife)
        self.mcp_sql_check.toggled.connect(self.chat_sql_check.setChecked)
        self.chat_sql_check.toggled.connect(self.mcp_sql_check.setChecked)
        self.mcp_sql_check.toggled.connect(self._update_mcp_tools)

        code_row = QHBoxLayout()
        self.mcp_code_status_label = QLabel("–")
        self.mcp_code_status_label.setWordWrap(True)
        code_row.addWidget(self.mcp_code_status_label, 1)
        self.mcp_code_button = QPushButton(tr("Einrichten"))
        self.mcp_code_button.setEnabled(False)
        self.mcp_code_button.setToolTip(
            mcp_einrichtung.befehlszeile(mcp_einrichtung.claude_code_befehl(aufruf))
        )
        self.mcp_code_button.clicked.connect(self._mcp_code_einrichten)
        code_row.addWidget(self.mcp_code_button)
        form.addRow(tr("Claude Code:"), code_row)

        desktop_row = QHBoxLayout()
        self.mcp_desktop_status_label = QLabel("–")
        self.mcp_desktop_status_label.setWordWrap(True)
        desktop_row.addWidget(self.mcp_desktop_status_label, 1)
        self.mcp_desktop_copy_button = QPushButton(tr("Eintrag kopieren"))
        self.mcp_desktop_copy_button.setToolTip(
            tr("Kopiert den Eintrag für claude_desktop_config.json (JSON) in die Zwischenablage.")
        )
        self.mcp_desktop_copy_button.clicked.connect(self._mcp_desktop_kopieren)
        desktop_row.addWidget(self.mcp_desktop_copy_button)
        self.mcp_desktop_write_button = QPushButton(tr("In Konfiguration eintragen"))
        self.mcp_desktop_write_button.setEnabled(False)
        self.mcp_desktop_write_button.clicked.connect(self._mcp_desktop_eintragen)
        desktop_row.addWidget(self.mcp_desktop_write_button)
        form.addRow(tr("Claude Desktop:"), desktop_row)

        hermes_row = QHBoxLayout()
        self.mcp_hermes_status_label = QLabel("–")
        self.mcp_hermes_status_label.setWordWrap(True)
        hermes_row.addWidget(self.mcp_hermes_status_label, 1)
        self.mcp_hermes_button = QPushButton(tr("Einrichten"))
        self.mcp_hermes_button.setEnabled(False)
        self.mcp_hermes_button.setToolTip(
            mcp_einrichtung.befehlszeile(mcp_einrichtung.hermes_befehl(aufruf))
        )
        self.mcp_hermes_button.clicked.connect(self._mcp_hermes_einrichten)
        hermes_row.addWidget(self.mcp_hermes_button)
        form.addRow(tr("Hermes Agent:"), hermes_row)



        self._update_mcp_tools()
        return group

    def _update_mcp_tools(self, *_):
        self.mcp_tools_label.setText(", ".join(mcp_einrichtung.werkzeug_namen(self.mcp_sql_check.isChecked())))

    def _on_tab_changed_mcp(self, index: int) -> None:
        if self.tab_widget.widget(index) is self._search_tab and not self._mcp_geprueft:
            self._mcp_status_pruefen()

    def _mcp_status_pruefen(self) -> None:
        """Claude Desktop sofort (Datei lesen), Claude Code im Hintergrund (``claude mcp get``)."""
        self._mcp_geprueft = True
        self._mcp_desktop_status_setzen(mcp_einrichtung.claude_desktop_status())
        self.mcp_code_status_label.setText(tr("wird geprüft …"))
        self.mcp_code_button.setEnabled(False)
        self._mcp_hintergrund.starten(lambda: mcp_einrichtung.claude_code_status(),
                                      self._mcp_code_status_setzen)
        self._mcp_hermes_pruefen()

    def _mcp_hermes_pruefen(self) -> None:
        """Hermes im Hintergrund (``hermes config get`` braucht einige Sekunden)."""
        self.mcp_hermes_status_label.setText(tr("wird geprüft …"))
        self.mcp_hermes_button.setEnabled(False)
        self._mcp_hintergrund.starten(lambda: mcp_einrichtung.hermes_status(),
                                      self._mcp_hermes_status_setzen)

    def _mcp_hermes_status_setzen(self, status) -> None:
        if isinstance(status, Exception):
            status = mcp_einrichtung.Status(mcp_einrichtung.FEHLER, tr("Prüfung gescheitert: {status}").format(status=status))
        self._mcp_hermes_status = status
        self.mcp_hermes_status_label.setText(self._mcp_status_text(status))
        vorhanden = status.zustand in (mcp_einrichtung.EINGERICHTET, mcp_einrichtung.ANDERER_PFAD)
        self.mcp_hermes_button.setText(tr("Neu einrichten") if vorhanden else tr("Einrichten"))
        gefunden = status.zustand != mcp_einrichtung.NICHT_GEFUNDEN
        self.mcp_hermes_button.setEnabled(gefunden)
        self.mcp_hermes_button.setToolTip(
            mcp_einrichtung.befehlszeile(mcp_einrichtung.hermes_befehl()) if gefunden
            else tr("Hermes Agent ist auf diesem Rechner nicht installiert.")
        )

    def _mcp_hermes_einrichten(self) -> None:
        status = self._mcp_hermes_status
        ersetzen = status is not None and status.zustand in (
            mcp_einrichtung.EINGERICHTET, mcp_einrichtung.ANDERER_PFAD)
        befehl = mcp_einrichtung.befehlszeile(mcp_einrichtung.hermes_befehl())
        frage = tr("Hermes Agent trägt den Server „pdfsuche“ in seine Konfiguration (config.yaml) ein:\n\n"
                   "{befehl}\n\nAndere Einträge bleiben erhalten; vorher entsteht eine "
                   "Sicherungskopie.\n\n").format(befehl=befehl)
        if ersetzen:
            frage += tr("Der vorhandene Eintrag „pdfsuche“ wird dabei ersetzt.\n\n")
        frage += tr("Fortfahren?")
        antwort = QMessageBox.question(self, tr("Hermes Agent einrichten"), frage)
        if antwort != QMessageBox.StandardButton.Yes:
            return
        self.mcp_hermes_button.setEnabled(False)
        self.mcp_hermes_status_label.setText(tr("wird eingerichtet …"))
        self._mcp_hintergrund.starten(lambda: mcp_einrichtung.hermes_einrichten(ersetzen),
                                      self._mcp_hermes_eingerichtet)

    def _mcp_hermes_eingerichtet(self, text) -> None:
        if isinstance(text, Exception):
            text = tr("Fehler: {text}").format(text=text)
        if str(text).startswith(tr("Fehler")):
            QMessageBox.warning(self, tr("Hermes Agent"), str(text))
        else:
            QMessageBox.information(self, tr("Hermes Agent"), str(text))
        self._mcp_hermes_pruefen()

    def _mcp_status_text(self, status) -> str:
        return f"{self._MCP_SYMBOL.get(status.zustand, '')} {status.text}".strip()

    def _mcp_code_status_setzen(self, status) -> None:
        if isinstance(status, Exception):
            status = mcp_einrichtung.Status(mcp_einrichtung.FEHLER, tr("Prüfung gescheitert: {status}").format(status=status))
        self._mcp_code_status = status
        self.mcp_code_status_label.setText(self._mcp_status_text(status))
        vorhanden = status.zustand in (mcp_einrichtung.EINGERICHTET, mcp_einrichtung.ANDERER_PFAD)
        self.mcp_code_button.setText(tr("Neu einrichten") if vorhanden else tr("Einrichten"))
        self.mcp_code_button.setEnabled(status.zustand != mcp_einrichtung.NICHT_GEFUNDEN)

    def _mcp_code_einrichten(self) -> None:
        status = self._mcp_code_status
        ersetzen = status is not None and status.zustand in (
            mcp_einrichtung.EINGERICHTET, mcp_einrichtung.ANDERER_PFAD)
        befehl = mcp_einrichtung.befehlszeile(mcp_einrichtung.claude_code_befehl())
        frage = (tr("Claude Code richtet den Server „pdfsuche“ für alle Projekte ein:\n\n{befehl}\n\n").format(befehl=befehl))
        if ersetzen:
            frage += tr("Der vorhandene Eintrag „pdfsuche“ wird dabei ersetzt.\n\n")
        frage += tr("Fortfahren?")
        antwort = QMessageBox.question(self, tr("Claude Code einrichten"), frage)
        if antwort != QMessageBox.StandardButton.Yes:
            return
        self.mcp_code_button.setEnabled(False)
        self.mcp_code_status_label.setText(tr("wird eingerichtet …"))
        self._mcp_hintergrund.starten(lambda: mcp_einrichtung.claude_code_einrichten(ersetzen),
                                      self._mcp_code_eingerichtet)

    def _mcp_code_eingerichtet(self, text) -> None:
        if isinstance(text, Exception):
            text = tr("Fehler: {text}").format(text=text)
        if str(text).startswith(tr("Fehler")):
            QMessageBox.warning(self, tr("Claude Code"), str(text))
        else:
            QMessageBox.information(self, tr("Claude Code"), str(text))
        self.mcp_code_status_label.setText(tr("wird geprüft …"))
        self._mcp_hintergrund.starten(lambda: mcp_einrichtung.claude_code_status(),
                                      self._mcp_code_status_setzen)

    def _mcp_desktop_status_setzen(self, status) -> None:
        self._mcp_desktop_status = status
        text = self._mcp_status_text(status)
        self.mcp_desktop_status_label.setText(text)
        self.mcp_desktop_status_label.setToolTip(str(status.pfad) if status.pfad else "")
        schreibbar = status.pfad is not None and status.zustand != mcp_einrichtung.FEHLER
        self.mcp_desktop_write_button.setEnabled(schreibbar)
        self.mcp_desktop_write_button.setToolTip(
            tr("Trägt „pdfsuche“ in {pfad} ein (mit Sicherungskopie).").format(pfad=status.pfad) if schreibbar
            else tr("Keine beschreibbare Konfiguration von Claude Desktop gefunden – "
                 "„Eintrag kopieren“ und von Hand einfügen.")
        )

    def _mcp_desktop_kopieren(self) -> None:
        from PyQt6.QtWidgets import QApplication

        QApplication.clipboard().setText(mcp_einrichtung.claude_desktop_eintrag_json())
        self.mcp_meldung_label.setText(
            tr("Eintrag kopiert. In claude_desktop_config.json unter „mcpServers“ einfügen "
            "(Claude Desktop: Einstellungen › Entwickler › Konfiguration bearbeiten), "
            "dann Claude Desktop neu starten.")
        )

    def _mcp_prompt_kopieren(self) -> None:
        from PyQt6.QtWidgets import QApplication

        QApplication.clipboard().setText(
            mcp_einrichtung.einrichtungs_prompt(sql_erlaubt=self.mcp_sql_check.isChecked())
        )
        self.mcp_meldung_label.setText(
            tr("Einrichtungs-Prompt kopiert. Fügen Sie ihn in einen Chat mit Ihrem Assistenten ein "
               "und senden Sie ihn ab. Die Verbindung ist noch nicht geprüft.")
        )

    def _mcp_desktop_eintragen(self) -> None:
        status = self._mcp_desktop_status
        if status is None or status.pfad is None:
            return
        frage = (tr(
            "Den Server „pdfsuche“ in die Konfiguration von Claude Desktop eintragen?\n\n"
            "{pfad}\n\nAndere Einträge bleiben erhalten; vorher entsteht eine "
            "Sicherungskopie."
        ).format(pfad=status.pfad))
        antwort = QMessageBox.question(self, tr("Claude Desktop einrichten"), frage)
        if antwort != QMessageBox.StandardButton.Yes:
            return
        text = mcp_einrichtung.claude_desktop_eintragen(status.pfad)
        if text.startswith(tr("Fehler")):
            QMessageBox.warning(self, tr("Claude Desktop"), text)
        else:
            QMessageBox.information(self, tr("Claude Desktop"), text)
        self._mcp_desktop_status_setzen(mcp_einrichtung.claude_desktop_status(status.pfad))

    # Listen-Helfer der Registerkarte „Suche“

    def _netzordner(self):
        from PyQt6.QtWidgets import QInputDialog

        titel = tr("Netzordner…")
        eingabe, ok = QInputDialog.getText(self, titel, tr(
            "Absoluter Pfad zur Freigabe, zum eingebundenen Netzlaufwerk oder zum lokalen Nextcloud-Ordner. Der Index bleibt auf diesem Rechner."))
        if not ok:
            return
        pfad = Path(eingabe.strip())
        if not pfad.is_absolute() or "://" in eingabe:
            QMessageBox.warning(self, titel, tr("Bitte einen absoluten Ordnerpfad statt einer Webadresse angeben."))
            return
        self._search_list_add(self.search_roots_list, str(pfad))

    def _lerntransfer(self, export):
        from PyQt6.QtWidgets import QFileDialog
        from src.core import lerntransfer as lt
        from src.utils.database import get_database

        titel = tr("Zuordnungen zwischen Rechnern austauschen")
        alt = self.config.get(lt.KEY, {})
        try:
            if export:
                daten = lt.zusammen(alt, get_database().get_folder_name_to_keywords_mapping())
                if not daten:
                    QMessageBox.information(self, titel, tr("Noch keine gelernten Stichwörter vorhanden."))
                    return
            else:
                datei, _ = QFileDialog.getOpenFileName(self, titel, "", "JSON (*.json)")
                if not datei:
                    return
                daten = lt.importieren(datei)
            frage = QMessageBox(self)
            frage.setWindowTitle(titel)
            frage.setText(tr("Diese Zuordnungen in eine neue Datei exportieren?") if export else
                          tr("Diese Vorschläge sofort zu den lokalen Zuordnungen hinzufügen?"))
            frage.setDetailedText("\n".join(f"{k} – {', '.join(v)}" for k, v in daten.items()))
            frage.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            frage.setDefaultButton(QMessageBox.StandardButton.No)
            if frage.exec() != QMessageBox.StandardButton.Yes:
                return
            if export:
                datei, _ = QFileDialog.getSaveFileName(self, titel, "PDFSM.json", "JSON (*.json)")
                if datei:
                    lt.exportieren(datei, daten)
            else:
                self.config.set(lt.KEY, lt.zusammen(alt, daten))
        except FileExistsError:
            QMessageBox.warning(self, titel, tr("Datei bereits vorhanden. Bitte einen neuen Namen wählen."))
        except (ValueError, OSError, RecursionError):
            QMessageBox.warning(self, titel, tr("Zuordnungen konnten nicht übertragen werden. Datei und Format prüfen."))

    def _search_list_add_folder(self, liste, titel: str) -> None:
        from PyQt6.QtWidgets import QFileDialog

        ordner = QFileDialog.getExistingDirectory(self, titel, "")
        if ordner:
            self._search_list_add(liste, ordner)

    @staticmethod
    def _search_list_add(liste, pfad: str) -> None:
        from src.search.konfig import norm_pfad

        pfad = norm_pfad(pfad)
        vorhanden = {liste.item(i).text().lower() for i in range(liste.count())}
        if pfad.lower() not in vorhanden:
            liste.addItem(pfad)

    @staticmethod
    def _search_list_remove(liste) -> None:
        for item in liste.selectedItems():
            liste.takeItem(liste.row(item))

    def _search_mail_help(self) -> None:
        """Anleitung: Apple Mail (Festplattenvollzugriff), Outlook und andere ueber .eml/.msg (Issue #261)."""
        from src.search import plattform

        QMessageBox.information(self, tr("Mails aus anderen Programmen"), plattform.mail_hilfe_html())

    @staticmethod
    def _search_list_items(liste) -> list[str]:
        return [liste.item(i).text() for i in range(liste.count())]

    @staticmethod
    def _search_list_set(liste, werte) -> None:
        liste.clear()
        liste.addItems([str(w) for w in werte])

    def _search_fill_suggestions(self) -> None:
        """Menue „Vorschläge“: Scan-/Zielordner, dann Laufwerke bzw. Benutzerordner und Volumes."""
        from src.search import plattform
        from src.search.konfig import norm_pfad

        menu = self.search_roots_suggest_menu
        menu.clear()
        kandidaten = [str(self.config.get_scan_folder() or "")]
        kandidaten += [str(t) for t in self.config.get_target_folders()]
        try:
            kandidaten += plattform.wurzel_vorschlaege()
        except Exception:
            pass
        gesehen = set()
        for k in kandidaten:
            if not k.strip():
                continue
            p = norm_pfad(k)
            if p.lower() in gesehen:
                continue
            gesehen.add(p.lower())
            action = menu.addAction(p)
            action.triggered.connect(lambda _=False, pfad=p: self._search_list_add(self.search_roots_list, pfad))
        if menu.isEmpty():
            menu.addAction(tr("Keine Vorschläge")).setEnabled(False)

    def _browse_search_db(self) -> None:
        from PyQt6.QtWidgets import QFileDialog

        pfad, _ = QFileDialog.getSaveFileName(
            self, tr("Datenbank der Dokumentensuche"), self.search_db_path_edit.text(),
            tr("SQLite-Datenbank (*.db);;Alle Dateien (*)"),
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if pfad:
            self.search_db_path_edit.setText(pfad)

    def _open_search_migration(self) -> None:
        """„Vorhandene PDFsuche übernehmen…“: Dialog; danach die Registerkarte neu laden."""
        from src.gui.search_migration_dialog import SearchMigrationDialog

        dlg = SearchMigrationDialog(self, self.config)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._load_search_settings()

    def _load_search_settings(self) -> None:
        """Registerkarte „Suche“ aus ``Config.get_search_config()`` fuellen."""
        from PyQt6.QtCore import QTime

        from src.search import plattform
        from src.search.konfig import SearchConfig

        cfg = self.config.get_search_config()
        self.search_active_check.setChecked(cfg.aktiv)
        self._search_list_set(self.search_roots_list, cfg.wurzeln)
        self._search_list_set(self.search_priority_list, cfg.prioritaet)
        self.search_exclude_names_edit.setPlainText("\n".join(sorted(cfg.ordner_ausschliessen)))
        self._search_list_set(self.search_exclude_paths_list, sorted(cfg.pfade_ausschliessen))
        self.search_extensions_edit.setText(" ".join(sorted(cfg.endungen)))

        self.search_mails_check.setChecked(cfg.mails_aktiv)
        self._search_list_set(self.search_mail_folders_list, cfg.mail_ordner)
        self.search_thunderbird_label.setText(plattform.mail_quellen_hinweis()[1])

        self.search_ocr_check.setChecked(cfg.ocr_aktiv)
        self.search_ocr_languages_edit.setText(cfg.ocr_sprachen)
        self.search_ocr_max_pages_spin.setValue(cfg.ocr_max_seiten)
        ocr = cfg.ocr_einstellungen()
        if ocr["tesseract"]:
            status = tr("Tesseract gefunden: {tesseract}").format(tesseract=ocr['tesseract'])
            if ocr["grund"] and ocr["grund"].startswith(tr("Sprachdaten fehlen: {0}").format("")):
                status += f" – {ocr['grund']}"
        else:
            status = tr("Tesseract nicht gefunden – die Texterkennung bleibt aus, bis Tesseract installiert ist.")
        self.search_ocr_status_label.setText(status)

        self.search_meaning_check.setChecked(cfg.bedeutung_aktiv)
        self._search_meaning_modell = cfg.bedeutung_modell
        self._search_meaning_url = cfg.bedeutung_url
        self._search_meaning_status_setzen()

        self.search_cloud_check.setChecked(cfg.cloud_herunterladen)
        self.search_max_size_spin.setValue(cfg.max_dateigroesse_mb)
        self.search_background_check.setChecked(self._planbar and cfg.hintergrund_aktiv)
        zeit = QTime.fromString(cfg.hintergrund_uhrzeit, "HH:mm")
        self.search_background_time_edit.setTime(zeit if zeit.isValid() else QTime(0, 0))
        self.search_web_check.setChecked(cfg.web_aktiv)
        self.search_web_login_check.setChecked(self._planbar and cfg.web_bei_anmeldung)
        self.search_web_port_spin.setValue(cfg.web_port)
        self.search_processes_spin.setValue(cfg.prozesse)
        self.search_textlayer_combo.blockSignals(True)
        self.search_textlayer_combo.setCurrentIndex(max(self.search_textlayer_combo.findData(cfg.textebene), 0))
        self.search_textlayer_combo.blockSignals(False)
        self._search_textlayer_previous = self.search_textlayer_combo.currentData() or "aus"
        self.search_textlayer_backup_days_spin.setValue(cfg.textebene_sicherung_tage)
        self.search_autorotate_combo.setCurrentIndex(max(self.search_autorotate_combo.findData(cfg.auto_drehen), 0))
        self.search_deskew_combo.setCurrentIndex(max(self.search_deskew_combo.findData(cfg.auto_gerade), 0))
        self.search_db_path_edit.setText(cfg.db_pfad)
        self.search_db_path_edit.setPlaceholderText(str(SearchConfig().db_datei))

    def _save_search_settings(self) -> None:
        """Registerkarte „Suche“ als ``SearchConfig`` in den Block ``"suche"`` schreiben."""
        from src.search.konfig import STANDARD_ENDUNGEN, SearchConfig

        alt = self.config.get_search_config()
        endungen = set(self.search_extensions_edit.text().split()) or set(STANDARD_ENDUNGEN)
        cfg = SearchConfig(
            aktiv=self.search_active_check.isChecked(),
            db_pfad=self.search_db_path_edit.text().strip(),
            wurzeln=self._search_list_items(self.search_roots_list),
            prioritaet=self._search_list_items(self.search_priority_list),
            endungen=endungen,
            ordner_ausschliessen={
                z.strip() for z in self.search_exclude_names_edit.toPlainText().splitlines() if z.strip()
            },
            pfade_ausschliessen=set(self._search_list_items(self.search_exclude_paths_list)),
            cloud_herunterladen=self.search_cloud_check.isChecked(),
            max_dateigroesse_mb=self.search_max_size_spin.value(),
            mails_aktiv=self.search_mails_check.isChecked(),
            mail_ordner=self._search_list_items(self.search_mail_folders_list),
            ocr_aktiv=self.search_ocr_check.isChecked(),
            ocr_tesseract=alt.ocr_tesseract,
            ocr_tessdata=alt.ocr_tessdata,
            ocr_sprachen=self.search_ocr_languages_edit.text().strip() or "deu+eng",
            ocr_dpi=alt.ocr_dpi,
            ocr_min_zeichen=alt.ocr_min_zeichen,
            ocr_max_seiten=self.search_ocr_max_pages_spin.value(),
            prozesse=self.search_processes_spin.value(),
            hintergrund_aktiv=self.search_background_check.isChecked(),
            hintergrund_uhrzeit=self.search_background_time_edit.time().toString("HH:mm"),
            web_aktiv=self.search_web_check.isChecked(),
            web_bei_anmeldung=self.search_web_login_check.isChecked(),
            web_host=alt.web_host,
            web_port=self.search_web_port_spin.value(),
            textebene=self.search_textlayer_combo.currentData() or "aus",
            textebene_sicherung_tage=self.search_textlayer_backup_days_spin.value(),
            textebene_sicherung_ordner=alt.textebene_sicherung_ordner,
            auto_drehen=self.search_autorotate_combo.currentData() or "aus",
            auto_gerade=self.search_deskew_combo.currentData() or "aus",
            bedeutung_aktiv=self.search_meaning_check.isChecked(),
            bedeutung_modell=alt.bedeutung_modell,
            bedeutung_url=alt.bedeutung_url,
        )
        self.config.set_search_config(cfg)
        self._sync_search_schedule(alt, cfg)

    def _sync_search_schedule(self, alt, neu) -> None:
        """Aufgabenplanung bzw. LaunchAgent an Hintergrundindexierung und Web-Oberfläche anpassen.

        Ist etwas eingeschaltet, wird bei jedem Speichern abgeglichen (repariert
        auch eine gelöschte Aufgabe); sonst nur, wenn sich etwas geändert hat.
        """
        import subprocess

        from PyQt6.QtGui import QGuiApplication

        from src.search import zeitplan

        if zeitplan.merkmale(alt) == zeitplan.merkmale(neu) and not zeitplan.etwas_gewuenscht(neu):
            return
        fehler = ""
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            zeitplan.abgleichen(neu)
        except (zeitplan.ZeitplanFehler, OSError, subprocess.SubprocessError) as e:
            fehler = str(e)
        finally:
            QGuiApplication.restoreOverrideCursor()
        if fehler:
            QMessageBox.warning(
                self, tr("Hintergrundindexierung"),
                tr(
                    "Die Einstellungen sind gespeichert, aber der Zeitplan ließ sich nicht "
                    "anpassen:\n\n{fehler}"
                ).format(fehler=fehler))

    def _search_config_for_index(self):
        """Gespeicherte Suche-Einstellungen mit dem Datenbankpfad aus dem Formular (Schätzung, Protokoll)."""
        from dataclasses import replace

        cfg = self.config.get_search_config()
        return replace(cfg, db_pfad=self.search_db_path_edit.text().strip(),
                       prozesse=self.search_processes_spin.value(),
                       textebene_sicherung_tage=self.search_textlayer_backup_days_spin.value())

    def _on_search_textlayer_changed(self, _index: int) -> None:
        """Stufe „alle“ nur nach Rückfrage mit Schätzung (Dauer, OneDrive-Upload, Sicherungskopien)."""
        stufe = self.search_textlayer_combo.currentData() or "aus"
        if stufe == "alle" and self._search_textlayer_previous != "alle":
            if not self._confirm_textlayer_all():
                self.search_textlayer_combo.blockSignals(True)
                self.search_textlayer_combo.setCurrentIndex(
                    max(self.search_textlayer_combo.findData(self._search_textlayer_previous), 0))
                self.search_textlayer_combo.blockSignals(False)
                return
        self._search_textlayer_previous = stufe

    def _confirm_textlayer_all(self) -> bool:
        from PyQt6.QtGui import QGuiApplication

        from src.search import textebene
        from src.search.suchindex import Suchindex

        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            text = textebene.schaetzung_text(Suchindex(self._search_config_for_index()).textebene_schaetzung())
        except Exception as e:  # noqa: BLE001 - Schätzung ist eine Hilfe, kein Muss
            text = tr("Der Aufwand lässt sich gerade nicht schätzen ({e}).").format(e=e)
        finally:
            QGuiApplication.restoreOverrideCursor()
        antwort = QMessageBox.question(
            self, tr("Textebene auch für den Altbestand"),
            tr(
                "{text}\n\nDie Stufe gilt ab dem nächsten Indexlauf; im Reiter „Suche“ lässt "
                "sich der Lauf jederzeit anhalten. Einschalten?"
            ).format(text=text),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        return antwort == QMessageBox.StandardButton.Yes

    def _open_textlayer_protocol(self) -> None:
        from src.gui.textebene_dialog import TextebeneProtokollDialog

        TextebeneProtokollDialog(self._search_config_for_index(), self).exec()

    def _clear_learned_data(self):
        """Löscht alle gelernten Ordnervorschläge aus der Datenbank."""
        try:
            from src.utils.database import get_database

            db = get_database()
            entry_count = db.get_entry_count()
            rename_count = db.get_rename_count()

            reply = QMessageBox.warning(
                self,
                tr("Gelernte Daten löschen"),
                tr(
                    "Möchten Sie wirklich ALLE gelernten Daten löschen?\n\n"
                    "• {entry_count} Sortierhistorie-Einträge\n"
                    "• {rename_count} Umbenennungs-Einträge\n"
                    "• Alle Ordnerstatistiken\n\nDiese Aktion kann NICHT rückgängig gemacht "
                    "werden!"
                ).format(entry_count=entry_count, rename_count=rename_count),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if reply != QMessageBox.StandardButton.Yes:
                return

            # Nochmal bestätigen
            confirm = QMessageBox.question(
                self,
                tr("Wirklich löschen?"),
                tr("Sind Sie SICHER? Alle Lernfortschritte gehen verloren!"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if confirm != QMessageBox.StandardButton.Yes:
                return

            # Datenbank-Tabellen leeren
            session = db.get_session()
            try:
                from src.utils.database import SortingHistory, TargetFolder, RenameHistory

                session.query(SortingHistory).delete()
                session.query(TargetFolder).delete()
                session.query(RenameHistory).delete()
                session.commit()

                from src.core.lerntransfer import KEY
                self.config.set(KEY, {})

                # Classifier-Modell auch löschen
                from src.ml.classifier import get_classifier
                classifier = get_classifier()
                if classifier.model_path.exists():
                    classifier.model_path.unlink()
                classifier._retrain()  # Leeres Modell erstellen

                self._update_learning_stats()

                QMessageBox.information(
                    self,
                    tr("Daten gelöscht"),
                    tr("Alle gelernten Ordnervorschläge wurden gelöscht.\n"
                    "Das Programm startet jetzt ohne Lernfortschritt.")
                )

            finally:
                session.close()

        except Exception as e:
            QMessageBox.critical(
                self,
                tr("Fehler"),
                tr("Fehler beim Löschen der Daten:\n{e}").format(e=e)
            )

    def _update_learning_stats(self):
        """Aktualisiert die Lernstatistik-Anzeige."""
        try:
            from src.utils.database import get_database
            db = get_database()
            entry_count = db.get_entry_count()
            rename_count = db.get_rename_count()
            self.learning_stats_label.setText(
                tr("Aktuell: {entry_count} Sortierungen, {rename_count} Umbenennungen gelernt").format(entry_count=entry_count, rename_count=rename_count)
            )
        except Exception:
            self.learning_stats_label.setText("")

    def _clear_cache(self):
        """Löscht den PDF-Analyse-Cache."""
        try:
            from src.core.pdf_cache import get_pdf_cache

            reply = QMessageBox.question(
                self,
                tr("Cache leeren"),
                tr("Möchten Sie den gesamten PDF-Analyse-Cache löschen?\n\n"
                "Alle PDFs müssen dann erneut analysiert werden."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if reply == QMessageBox.StandardButton.Yes:
                cache = get_pdf_cache()
                cache.clear()
                cache.clear_persistent_cache()
                self._update_cache_stats()
                QMessageBox.information(
                    self, tr("Cache geleert"), tr("Der PDF-Analyse-Cache wurde erfolgreich geleert.")
                )

        except Exception as e:
            QMessageBox.warning(self, tr("Fehler"), tr("Cache konnte nicht geleert werden:\n{e}").format(e=e))

    def _update_cache_stats(self):
        """Aktualisiert die Cache-Statistik-Anzeige."""
        try:
            from src.core.pdf_cache import get_pdf_cache
            cache = get_pdf_cache()
            stats = cache.get_stats()
            llm_count = stats.get('llm_cached_count', 0)
            if llm_count > 0:
                self.cache_stats_label.setText(
                    tr("({cached_count} PDFs, {llm_count} mit LLM-Vorschlägen)").format(cached_count=stats['cached_count'], llm_count=llm_count)
                )
            else:
                self.cache_stats_label.setText(tr("({cached_count} PDFs im Cache)").format(cached_count=stats['cached_count']))
        except Exception:
            self.cache_stats_label.setText("")

    # Vorgegebene Default-Modelle pro Provider (Fallback wenn kein Cache existiert)
    _PROVIDER_DEFAULT_MODELS = {
        "claude": [
            tr("haiku-3.5 (günstig, älter)"),
            tr("haiku-4.5 (schnell & günstig)"),
            tr("sonnet-3.5 (günstig, älter)"),
            tr("sonnet-4 (ausgewogen)"),
            tr("sonnet-4.5 (beste Qualität)"),
            tr("opus-4 (premium)"),
        ],
        "openai": [
            tr("gpt-4o-mini (günstig, älter)"),
            tr("gpt-4.1-nano (schnellstes)"),
            tr("gpt-4.1-mini (schnell & günstig)"),
            tr("gpt-4o (ausgewogen)"),
            tr("gpt-4.1 (beste Qualität)"),
            tr("o3-mini (Reasoning, günstig)"),
            tr("o3 (Reasoning)"),
            tr("o4-mini (Reasoning, neu)"),
        ],
        "ollama": [
            tr("gpt-oss:20b (OpenAI, ab 16 GB Grafikspeicher, empfohlen)"),
            tr("gemma4:12b (Google, ab 10 GB Grafikspeicher)"),
            tr("gemma4:e2b-it-qat (Google, ab 4 GB Grafikspeicher; ohne Grafikkarte langsam)"),
            tr("gemma4:26b (Google, ab 24 GB Grafikspeicher)"),
            tr("llama3.1 (Meta, ausgewogen)"),
            tr("qwen2.5 (Alibaba, gut bei strukturiertem Output)"),
        ],
        "poe": [
            tr("GPT-4o-Mini (schnell & günstig)"),
            tr("GPT-4o (OpenAI)"),
            tr("GPT-4.1-Mini (OpenAI, neu)"),
            tr("GPT-4.1 (OpenAI, neu)"),
            tr("o3-Mini (Reasoning)"),
            tr("o4-Mini (Reasoning, neu)"),
            tr("Claude-3.5-Haiku (schnell)"),
            tr("Claude-3.5-Sonnet (Anthropic)"),
            tr("Claude-Sonnet-4 (Anthropic, neu)"),
            tr("Claude-Sonnet-4.5 (Anthropic, neuestes)"),
            tr("Claude-Opus-4 (Anthropic, premium)"),
            tr("Gemini-2-Flash (Google)"),
            tr("Gemini-2.5-Flash (Google, neu)"),
            tr("Gemini-2.5-Pro (Google, premium)"),
            tr("Llama-3.1-405B (Meta)"),
            tr("Mistral-Large (Mistral)"),
        ],
        "openrouter": [
            tr("openai/gpt-4.1-nano (schnell & günstig)"),
            tr("openai/gpt-4.1-mini (ausgewogen)"),
            tr("openai/gpt-4o-mini (OpenAI, älter)"),
            tr("anthropic/claude-3.5-haiku (Anthropic, schnell)"),
            tr("anthropic/claude-sonnet-4 (Anthropic)"),
            tr("google/gemini-2.5-flash (Google)"),
            tr("meta-llama/llama-3.1-70b-instruct (Meta)"),
            tr("mistralai/mistral-small (Mistral)"),
        ],
        "ollama_cloud": [
            tr("gpt-oss:120b (OpenAI, groß, empfohlen)"),
            tr("gpt-oss:20b (OpenAI, schnell)"),
            tr("gemma4:31b (Google)"),
            tr("deepseek-v4.1-flash (DeepSeek)"),
            tr("kimi-k3 (Moonshot)"),
            tr("glm-5.3 (Zhipu)"),
            tr("minimax-m3 (MiniMax)"),
            tr("mistral-large-4 (Mistral)"),
        ],
    }

    _KEY_PROVIDER_LABELS = {
        "claude": "Anthropic Claude",
        "openai": "OpenAI",
        "poe": "Poe.com",
        "openrouter": "OpenRouter",
        "ollama_cloud": "Ollama Cloud",
        "strata": "Strata",
    }
    # Provider mit eigener Server-URL -> Standard-URL (Platzhalter)
    _URL_PROVIDER_DEFAULTS = {
        "ollama": "http://localhost:11434",
        "strata": "http://127.0.0.1:8080/v1",
        "lmstudio": "http://localhost:1234/v1",
    }
    _API_KEY_PLACEHOLDERS = {
        "strata": tr("sk-strata-... (in Strata unter Connect, Taste k)"),
        "claude": "sk-ant-...",
        "openai": "sk-...",
        "poe": tr("Poe API-Key von poe.com/api_key"),
        "ollama": tr("Nicht nötig für Ollama"),
        "lmstudio": tr("Nicht nötig für LM Studio"),
        "openrouter": tr("sk-or-... von openrouter.ai/keys"),
        "ollama_cloud": tr("API-Key von ollama.com/settings/keys"),
    }

    def _provider_id_at(self, index: int) -> str:
        """Liefert die Provider-ID fuer einen Combo-Index (leer wenn ungueltig)."""
        if 0 <= index < len(self._LLM_PROVIDERS):
            return self._LLM_PROVIDERS[index][0]
        return ""

    def _index_for_provider(self, provider_id: str) -> int:
        """Liefert den Combo-Index fuer eine Provider-ID (Fallback: "none")."""
        return self._LLM_PROVIDER_INDEX.get(provider_id, self._LLM_PROVIDER_INDEX["none"])

    def _stash_api_key(self):
        """Merkt sich den Feldinhalt fuer den Provider, dem er gehoert."""
        if self._key_provider:
            self._api_keys[self._key_provider] = self.api_key_input.text().strip()

    def _stash_base_url(self):
        """Merkt sich die Server-URL fuer den Provider, dem sie gehoert."""
        if self._url_provider:
            self._base_urls[self._url_provider] = self.base_url_input.text().strip()

    def _stash_model(self):
        """Merkt sich das gewaehlte Modell fuer den Provider, dem die Auswahl gehoert."""
        if self._model_provider:
            model = self.model_combo.currentText().split(" ")[0].strip()
            if model:
                self._models[self._model_provider] = model

    def _current_base_url(self, provider_id: str) -> str:
        """Server-URL aus dem Feld, leer -> Standard des Providers."""
        return (self.base_url_input.text().strip()
                or self._URL_PROVIDER_DEFAULTS.get(provider_id, ""))

    def _models_for_provider(self, provider_name: str) -> list[str]:
        """Liefert gecachte Modelle oder Defaults fuer einen Provider."""
        cached = self.config.get_cached_models(provider_name)
        if cached:
            return cached
        return self._PROVIDER_DEFAULT_MODELS.get(provider_name, [])

    def _on_provider_changed(self, index: int):
        """Wird aufgerufen wenn der Provider geändert wird."""
        # Key des bisherigen Providers sichern, Key des neuen laden
        self._stash_api_key()
        new_provider = self._provider_id_at(index)
        key_label = self._KEY_PROVIDER_LABELS.get(new_provider, "")
        self._key_provider = new_provider if key_label else ""
        self.api_key_input.setText(self._api_keys.get(self._key_provider, ""))
        self.api_key_label.setText(
            tr("API-Key ({key_label}):").format(key_label=key_label) if key_label else tr("API-Key:")
        )
        self.cloud_consent_check.setEnabled(is_cloud_provider(new_provider))
        self._update_consent_hint()

        # Modelle je nach Provider aktualisieren; das bisherige Modell merken
        self._stash_model()
        self._model_provider = new_provider if new_provider != "none" else ""
        self.model_combo.clear()

        # Server-URL nur fuer lokale Server (Ollama, Strata), je Provider gemerkt
        self._stash_base_url()
        default_url = self._URL_PROVIDER_DEFAULTS.get(new_provider, "")
        self._url_provider = new_provider if default_url else ""
        self.base_url_input.setText(self._base_urls.get(self._url_provider, ""))
        self.base_url_input.setPlaceholderText(default_url)
        self.base_url_input.setEnabled(bool(default_url))
        no_key = new_provider in ("ollama", "lmstudio")
        self.lmstudio_status_label.setVisible(new_provider == "lmstudio")
        self.ollama_status_label.setVisible(new_provider == "ollama")
        self.ollama_start_button.setVisible(False)  # _detect_ollama zeigt ihn bei Bedarf

        if new_provider == "none":
            self.api_key_input.setEnabled(False)
            self.model_combo.setEnabled(False)
            self.test_button.setEnabled(False)
            return

        # Alle anderen Provider: API-/Modell-Felder freischalten
        # (nur Ollama und LM Studio kommen ohne Key aus).
        self.api_key_input.setEnabled(not no_key)
        self.model_combo.setEnabled(True)
        self.test_button.setEnabled(True)

        if new_provider == "lmstudio":
            self._detect_lmstudio()
        elif new_provider == "ollama":
            self._detect_ollama()
        else:
            self.model_combo.addItems(self._models_for_provider(new_provider))
        # Zuletzt fuer diesen Provider gewaehltes Modell wieder einstellen
        zuletzt = self._models.get(new_provider, "")
        if zuletzt:
            self._select_model_in_combo(self.model_combo, zuletzt)
            if new_provider == "ollama":
                self._ollama_modell_markieren(zuletzt)
        self.api_key_input.setPlaceholderText(
            self._API_KEY_PLACEHOLDERS.get(new_provider, "")
        )

    _LMSTUDIO_START_HINT = (
        tr("LM Studio wurde nicht gefunden. LM Studio starten und den lokalen "
        "Server aktivieren (Developer > Start Server), dann "
        "„Modelle aktualisieren“ klicken.")
    )
    _LMSTUDIO_KEIN_MODELL = (
        tr("LM Studio läuft, bietet aber kein Modell an. In LM Studio "
        "ein Modell herunterladen bzw. laden.")
    )

    def _detect_lmstudio(self) -> list[str] | None:
        """Kurzer Ping auf /v1/models: Modelle eintragen oder Start-Hinweis zeigen.

        Returns:
            Modellliste bei laufendem LM Studio, sonst None.
        """
        from src.ml.lmstudio_provider import detect_lm_studio

        models = detect_lm_studio(self._current_base_url("lmstudio"))
        current = self.model_combo.currentText().strip()
        self.model_combo.clear()
        if models is None:
            self.lmstudio_status_label.setText(self._LMSTUDIO_START_HINT)
            stil(self.lmstudio_status_label, "color: $rot_text_status;")
        else:
            self.model_combo.addItems(models)
            if models:
                text, color = tr("LM Studio erkannt: {anzahl} Modell(e) verfügbar.").format(anzahl=len(models)), "$gruen_status"
            else:
                text, color = self._LMSTUDIO_KEIN_MODELL, "$orange_text"
            self.lmstudio_status_label.setText(text)
            stil(self.lmstudio_status_label, f"color: {color};")
        if current:
            self.model_combo.setCurrentText(current)
        return models

    _OLLAMA_ERSTER_START = tr(
        "Die erste Analyse nach dem Start dauert ein bis zwei Minuten, weil Ollama das Modell "
        "erst in den Speicher lädt; danach geht es schneller.")

    _OLLAMA_SERVER_FEHLER = tr("Ollama-Server nicht erreichbar. Bitte Server-URL und Verbindung prüfen.")
    _OLLAMA_LEER = tr("Ollama läuft, aber es ist noch kein Modell installiert. Auf dem Server ein Modell installieren, z. B. mit ollama pull llama3.1.")

    def _ollama_url_geaendert(self, _url: str) -> None:
        if self._provider_id_at(self.provider_combo.currentIndex()) == "ollama":
            self.ollama_start_button.hide()
            self.ollama_status_label.setText(tr("Bitte „Modelle aktualisieren“ klicken, um den Server zu prüfen."))

    def _detect_ollama(self) -> list[str] | None:
        """Fragt Ollama nach den installierten Modellen (Issue #390).

        Laeuft Ollama, stehen genau die installierten Modelle in der Auswahl,
        sonst die Vorschlaege wie bisher. Die Zeile darunter sagt, ob Ollama
        laeuft, und erinnert an die lange erste Analyse (Issue #343).

        Returns:
            Installierte Modelle bei laufendem Ollama, sonst None.
        """
        from src.ml import ollama_launcher

        from src.ml.ollama_kontext import ist_lokal

        url = self._current_base_url("ollama")
        laeuft, modelle = ollama_launcher.ollama_lage(url)
        current = self.model_combo.currentText().strip()
        self.model_combo.clear()
        if laeuft and modelle:
            self.model_combo.addItems(modelle)
        else:
            self.model_combo.addItems(self._models_for_provider("ollama"))
        self._ollama_modelle = list(modelle) if laeuft else None
        self._ollama_gefunden = not laeuft and ist_lokal(url) and bool(
            ollama_launcher.find_ollama_app() or ollama_launcher.find_ollama_executable())
        if current:
            self.model_combo.setCurrentText(current)
        self._ollama_status_zeigen()
        return self._ollama_modelle

    def _ollama_status_zeigen(self, fehlt: str = "") -> None:
        """Statuszeile unter der Modellauswahl fuer Ollama (``fehlt``: gespeichertes Modell fehlt)."""
        from src.ml.ollama_kontext import ist_lokal

        lokal = ist_lokal(self._current_base_url("ollama"))
        modelle = self._ollama_modelle
        if modelle is None and not lokal:
            text = self._OLLAMA_SERVER_FEHLER
            color = "$rot_text_status"
        elif modelle is None and getattr(self, "_ollama_start_laeuft", False):
            text = tr("Ollama wird gestartet … das kann bis zu einer halben Minute dauern.")
            color = "$orange_text"
        elif modelle is None and self._ollama_gefunden:
            text = tr("Ollama läuft nicht. Mit „Ollama starten“ starten; die Modelle werden "
                      "danach von selbst abgerufen.")
            color = "$rot_text_status"
        elif modelle is None:
            text = tr("Ollama läuft nicht und wurde auf diesem Rechner nicht gefunden. Ollama von "
                      "ollama.com installieren und starten (Windows: Startmenü → Ollama; macOS: "
                      "Programme → Ollama), dann „Modelle aktualisieren“ klicken.")
            color = "$rot_text_status"
        elif fehlt:
            text = tr("Ollama läuft, aber das gespeicherte Modell „{modell}“ ist nicht installiert. "
                      "Bitte eines der installierten Modelle wählen.").format(modell=fehlt)
            color = "$rot_text_status"
        elif modelle:
            text = tr("Ollama läuft: {anzahl} Modell(e) installiert.").format(anzahl=len(modelle))
            color = "$gruen_status"
        else:
            text = self._OLLAMA_LEER
            color = "$orange_text"
        self.ollama_status_label.setText(f"{text}\n{self._OLLAMA_ERSTER_START}")
        stil(self.ollama_status_label, f"color: {color};")
        ist_ollama = self._provider_id_at(self.provider_combo.currentIndex()) == "ollama"
        self.ollama_start_button.setVisible(ist_ollama and lokal and modelle is None and self._ollama_gefunden)
        self.ollama_start_button.setEnabled(not getattr(self, "_ollama_start_laeuft", False))

    def _ollama_starten(self) -> bool:
        """Knopf „Ollama starten“: startet Ollama im Hintergrund (Logik wie im Hauptfenster).

        Nutzt ``ollama_launcher.ensure_running`` (erst die Ollama-App, sonst
        ``ollama serve``; Windows und macOS). Der Dialog bleibt bedienbar.

        Returns:
            True, wenn ein Start angestossen wurde (nicht schon einer laeuft).
        """
        if getattr(self, "_ollama_start_laeuft", False):
            return False
        from src.ml import ollama_launcher

        from src.ml.ollama_kontext import ist_lokal

        base_url = self._current_base_url("ollama")
        if not ist_lokal(base_url):
            return False
        self._ollama_start_laeuft = True
        self._ollama_status_zeigen()
        self._ollama_start_hintergrund.starten(
            lambda: ollama_launcher.ensure_running(base_url), self._ollama_gestartet)
        return True

    def _ollama_gestartet(self, ergebnis) -> None:
        """Ergebnis von ``_ollama_starten`` (GUI-Thread): Modelle neu abrufen oder Fehler zeigen."""
        self._ollama_start_laeuft = False
        ok, meldung = (False, str(ergebnis)) if isinstance(ergebnis, Exception) else ergebnis
        if self._provider_id_at(self.provider_combo.currentIndex()) == "ollama":
            if ok:
                # Wie „Modelle aktualisieren“, aber ohne Erfolgsfenster: Auswahl und
                # Statuszeile neu, der Knopf verschwindet
                gewaehlt = self.model_combo.currentText().split(" ")[0]
                modelle = self._detect_ollama()
                if modelle:
                    self.config.set_cached_models("ollama", modelle)
                self._ollama_modell_markieren(gewaehlt)
            else:
                self._ollama_status_zeigen()
        if not ok:
            QMessageBox.warning(self, tr("Ollama starten"), meldung)
            return
        # Hauptfenster: Verbindung neu pruefen, auch wenn der Dialog abgebrochen wird
        melden = getattr(self.parent(), "_on_ollama_start_ergebnis", None)
        if callable(melden):
            melden(True, "")

    def _ollama_modell_markieren(self, model: str) -> None:
        """Markiert ein gespeichertes Ollama-Modell, das nicht (mehr) installiert ist (Issue #390).

        Es steht dann als erster Eintrag „<Name> (nicht installiert)“ in roter
        Schrift in der Auswahl und bleibt gewaehlt - umgestellt wird nichts, bis
        der Nutzer ein anderes Modell waehlt.
        """
        from src.ml.hybrid_classifier import _ollama_model_installed

        modelle = self._ollama_modelle
        if not model or not modelle or _ollama_model_installed(model, modelle):
            return
        eintrag = tr("{modell} (nicht installiert)").format(modell=model)
        if self.model_combo.findText(eintrag) >= 0:  # schon markiert (Anbieterwechsel)
            self.model_combo.setCurrentIndex(self.model_combo.findText(eintrag))
            self._ollama_status_zeigen(fehlt=model)
            return
        self.model_combo.insertItem(0, eintrag)
        self.model_combo.setItemData(0, farben.qfarbe("rot_text_status"), Qt.ItemDataRole.ForegroundRole)
        self.model_combo.setCurrentIndex(0)
        self._ollama_status_zeigen(fehlt=model)

    def _update_consent_hint(self):
        """Zeigt an, ob der Cloud-Provider ohne Einwilligung blockiert bleibt."""
        provider = self._provider_id_at(self.provider_combo.currentIndex())
        if not is_cloud_provider(provider):
            self.consent_hint_label.setText(
                tr("Nur für Cloud-Anbieter relevant (Ollama läuft lokal).")
            )
            stil(self.consent_hint_label, "color: $grau_hinweis;")
        elif self.cloud_consent_check.isChecked():
            self.consent_hint_label.setText(tr("Einwilligung erteilt."))
            stil(self.consent_hint_label, "color: $gruen_status;")
        else:
            self.consent_hint_label.setText(
                tr("Ohne Einwilligung bleibt der KI-Assistent deaktiviert "
                "(Statusleiste: \"LLM: Aus\").")
            )
            stil(self.consent_hint_label, "color: $rot_text_status;")

    # Chat-Gruppe (Issue #166/#167): eigenes Modell fuer den Chat

    def _chat_provider_id_at(self, index: int) -> str:
        """Provider-ID zum Index der Chat-Provider-Combo (leer wenn ungueltig)."""
        if 0 <= index < len(self._CHAT_PROVIDERS):
            return self._CHAT_PROVIDERS[index][0]
        return ""

    def _chat_index_for_provider(self, provider_id: str) -> int:
        """Combo-Index zur Provider-ID (Fallback: erster Eintrag, Ollama)."""
        return self._CHAT_PROVIDER_INDEX.get(provider_id, 0)

    def _stash_chat_api_key(self):
        """Merkt sich den Chat-Key fuer den Provider, dem er gehoert."""
        if self._chat_key_provider:
            self._chat_api_keys[self._chat_key_provider] = self.chat_api_key_input.text().strip()

    def _stash_chat_base_url(self):
        """Merkt sich die Chat-Server-URL fuer den Provider, dem sie gehoert."""
        if self._chat_url_provider:
            self._chat_base_urls[self._chat_url_provider] = self.chat_base_url_input.text().strip()

    def _main_api_key_for(self, provider_id: str) -> str:
        """API-Key des Anbieters aus der API-Konfiguration oben (Puffer inkl. Feld).

        Rueckfall fuer den Chat, wenn dort kein eigener Key steht - wie
        ``Config.get_chat_llm_config`` nach dem Speichern.
        """
        self._stash_api_key()
        return self._api_keys.get(provider_id, "")

    def _main_base_url_for(self, provider_id: str) -> str:
        """Server-URL des Anbieters von oben, leer -> Standard-URL des Providers."""
        self._stash_base_url()
        return (self._base_urls.get(provider_id, "")
                or self._URL_PROVIDER_DEFAULTS.get(provider_id, ""))

    def _on_chat_own_model_toggled(self, _checked: bool):
        """Checkbox „Eigenes Modell“: Felder frei-/abschalten, Hinweis nachziehen."""
        self._update_chat_fields_enabled()
        self._update_chat_consent_hint()

    def _on_chat_provider_changed(self, index: int):
        """Chat-Provider gewechselt: Key/URL je Provider, Modell-Liste, Hinweis."""
        self._stash_chat_api_key()
        self._stash_chat_base_url()
        provider = self._chat_provider_id_at(index)

        key_label = self._KEY_PROVIDER_LABELS.get(provider, "")
        self._chat_key_provider = provider if key_label else ""
        self.chat_api_key_input.setText(self._chat_api_keys.get(self._chat_key_provider, ""))
        self.chat_api_key_label.setText(
            tr("API-Key ({key_label}):").format(key_label=key_label) if key_label else tr("API-Key:")
        )
        if key_label:
            self.chat_api_key_input.setPlaceholderText(
                tr("Leer = Key des gleichen Anbieters von oben")
            )
        else:
            self.chat_api_key_input.setPlaceholderText(
                self._API_KEY_PLACEHOLDERS.get(provider, "")
            )

        default_url = self._URL_PROVIDER_DEFAULTS.get(provider, "")
        self._chat_url_provider = provider if default_url else ""
        self.chat_base_url_input.setText(self._chat_base_urls.get(self._chat_url_provider, ""))
        self.chat_base_url_input.setPlaceholderText(
            tr("Leer = wie oben bzw. {default_url}").format(default_url=default_url) if default_url else ""
        )

        self.chat_model_combo.clear()
        self.chat_model_combo.addItems(self._models_for_provider(provider))

        self._update_chat_fields_enabled()
        self._update_chat_consent_hint()

    def _update_chat_fields_enabled(self):
        """Felder des eigenen Chat-Modells nur bei gesetzter Checkbox bedienbar."""
        aktiv = self.chat_own_model_check.isChecked()
        provider = self._chat_provider_id_at(self.chat_provider_combo.currentIndex())
        self.chat_provider_combo.setEnabled(aktiv)
        self.chat_model_combo.setEnabled(aktiv)
        self.chat_refresh_models_button.setEnabled(aktiv)
        # Ollama und LM Studio (lokal) kommen ohne Key aus; URL nur fuer lokale Server
        self.chat_api_key_input.setEnabled(aktiv and provider not in ("ollama", "lmstudio"))
        self.chat_base_url_input.setEnabled(aktiv and provider in self._URL_PROVIDER_DEFAULTS)
        self.chat_test_button.setEnabled(aktiv)

    def _update_chat_consent_hint(self):
        """Hinweis: Die Cloud-Einwilligung von oben gilt auch fuer das Chat-Modell."""
        base = tr("Die Einwilligung für Cloud-Anbieter gilt auch hier.")
        provider = self._chat_provider_id_at(self.chat_provider_combo.currentIndex())
        if (self.chat_own_model_check.isChecked()
                and is_cloud_provider(provider)
                and not self.cloud_consent_check.isChecked()):
            self.chat_consent_hint_label.setText(
                tr(
                    "{base} Ohne Einwilligung (oben unter „Datenschutz“) bleibt das "
                    "Chat-Modell aus."
                ).format(base=base)
            )
            stil(self.chat_consent_hint_label, "color: $rot_text_status;")
        else:
            self.chat_consent_hint_label.setText(base)
            stil(self.chat_consent_hint_label, "color: $grau_hinweis;")

    def _test_chat_connection(self):
        """„Verbindung testen“ der Chat-Gruppe: dieselbe Testlogik mit den Chat-Werten.

        Leerer Key bzw. leere URL fallen wie beim Speichern auf die Werte des
        gleichen Anbieters aus der API-Konfiguration oben zurueck.
        """
        provider_id = self._chat_provider_id_at(self.chat_provider_combo.currentIndex())
        api_key = (self.chat_api_key_input.text().strip()
                   or self._main_api_key_for(provider_id))
        base_url = (self.chat_base_url_input.text().strip()
                    or self._main_base_url_for(provider_id))
        model_text = self.chat_model_combo.currentText()
        model = model_text.split(" ")[0] if model_text else ""
        self._run_connection_test(provider_id, api_key, model, base_url, self.chat_test_button)

    def _refresh_chat_models(self):
        """„Modelle aktualisieren“ der Chat-Gruppe (Liste wird je Anbieter gecacht)."""
        provider_id = self._chat_provider_id_at(self.chat_provider_combo.currentIndex())
        api_key = (self.chat_api_key_input.text().strip()
                   or self._main_api_key_for(provider_id))
        base_url = (self.chat_base_url_input.text().strip()
                    or self._main_base_url_for(provider_id))
        self._refresh_models_into(
            provider_id, api_key, base_url,
            self.chat_model_combo, self.chat_refresh_models_button,
        )

    @staticmethod
    def _select_model_in_combo(combo: QComboBox, model: str) -> None:
        """Waehlt das gespeicherte Modell in einer Modell-Combo (sonst als Freitext)."""
        if not model:
            return
        for i in range(combo.count()):  # erst genau dieser Name, dann Teilstueck
            if combo.itemText(i).split(" ")[0] == model:
                combo.setCurrentIndex(i)
                return
        for i in range(combo.count()):
            if model in combo.itemText(i).lower():
                combo.setCurrentIndex(i)
                return
        combo.setCurrentText(model)

    def _toggle_key_visibility(self, checked: bool):
        """Zeigt/versteckt den API-Key."""
        if checked:
            self.api_key_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.show_key_button.setText(tr("Verbergen"))
        else:
            self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.show_key_button.setText(tr("Anzeigen"))

    def _load_settings(self):
        """Lädt die aktuellen Einstellungen."""
        # LLM-Einstellungen
        llm_config = self.config.get_llm_config()
        provider = llm_config.get("provider", "none")

        self._key_provider = ""  # verhindert Stash eines leeren Felds
        self._api_keys = dict(llm_config.get("api_keys", {}))
        legacy_key = llm_config.get("api_key", "")
        if legacy_key and provider in self._KEY_PROVIDER_LABELS:
            self._api_keys.setdefault(provider, legacy_key)

        # Server-URLs je Provider; das alte Einzelfeld "base_url" gehoerte
        # dem aktiven lokalen Provider bzw. (vor Strata) immer Ollama.
        self._url_provider = ""
        self._base_urls = dict(llm_config.get("base_urls", {}))
        legacy_url = llm_config.get("base_url", "")
        if legacy_url:
            owner = provider if provider in self._URL_PROVIDER_DEFAULTS else "ollama"
            self._base_urls.setdefault(owner, legacy_url)

        # Modell je Provider; das Einzelfeld "model" gehoert dem aktiven Provider
        self._model_provider = ""
        self._models = dict(llm_config.get("models", {}))
        if llm_config.get("model", "") and provider != "none":
            self._models[provider] = llm_config["model"]

        self.provider_combo.setCurrentIndex(self._index_for_provider(provider))
        # Explizit aufrufen, falls sich der Index nicht geaendert hat (kein Signal)
        self._on_provider_changed(self.provider_combo.currentIndex())

        self._select_model_in_combo(self.model_combo, llm_config.get("model", ""))
        if provider == "ollama":
            self._ollama_modell_markieren(llm_config.get("model", ""))

        self.max_tokens_spin.setValue(llm_config.get("max_tokens", 2000))
        self.temperature_spin.setValue(llm_config.get("temperature", 0.3))
        self.text_limit_spin.setValue(llm_config.get("text_limit", 1500))
        self.cloud_consent_check.setChecked(llm_config.get("cloud_consent", False))

        # Chat (Issue #166/#167): eigenes Modell und Werkzeuge
        chat = self.config.get_chat_config()
        chat_provider = str(chat.provider or "").strip().lower()
        eigenes_modell = chat_provider in self._CHAT_PROVIDER_INDEX
        self._chat_key_provider = ""  # verhindert Stash eines leeren Felds
        self._chat_url_provider = ""
        self._chat_api_keys = (
            {chat_provider: str(chat.api_key)} if eigenes_modell and chat.api_key else {}
        )
        self._chat_base_urls = (
            {chat_provider: str(chat.base_url)} if eigenes_modell and chat.base_url else {}
        )
        self.chat_provider_combo.setCurrentIndex(
            self._chat_index_for_provider(chat_provider) if eigenes_modell else 0
        )
        # Explizit, falls sich der Index nicht geaendert hat (kein Signal)
        self._on_chat_provider_changed(self.chat_provider_combo.currentIndex())
        self._select_model_in_combo(self.chat_model_combo, str(chat.model or ""))
        self.chat_own_model_check.setChecked(eigenes_modell)
        self._update_chat_fields_enabled()
        self._update_chat_consent_hint()

        werkzeuge = bool(chat.werkzeuge_aktiv)
        self.chat_tools_check.setChecked(werkzeuge)
        try:
            schritte = int(chat.max_werkzeug_schritte)
        except (TypeError, ValueError):
            schritte = self.chat_steps_spin.value()
        self.chat_steps_spin.setValue(schritte)  # QSpinBox begrenzt auf 1-12
        self.chat_sql_check.setChecked(bool(chat.sql_erlaubt))
        self.chat_steps_spin.setEnabled(werkzeuge)
        self.chat_sql_check.setEnabled(werkzeuge)
        # Eigene Schnellfragen; leer = Standard (steht als Platzhalter im Feld)
        self.chat_schnellfragen_edit.setPlainText(
            "\n".join(schnellfragen_aus_text("\n".join(str(f) for f in (chat.schnellfragen or []))))
        )

        # Allgemeine Einstellungen
        schema_index = self.farbschema_combo.findData(farben.schema(self.config.get(farben.KONFIG_SCHLUESSEL)))
        self.farbschema_combo.setCurrentIndex(max(schema_index, 0))
        self.max_suggestions_spin.setValue(self.config.get("max_suggestions", 5))
        sprache_index = self.language_combo.findData(self.config.get("language", AUTO) or AUTO)
        self.language_combo.setCurrentIndex(max(sprache_index, 0))
        ki_sprache_index = self.ki_sprache_combo.findData(
            self.config.get(ki_sprache.KONFIG_SCHLUESSEL, ki_sprache.WIE_OBERFLAECHE))
        self.ki_sprache_combo.setCurrentIndex(max(ki_sprache_index, 0))
        self.suggest_new_folders_check.setChecked(bool(self.config.get("suggest_new_folders", True)))
        self.scan_ordner_beobachten_check.setChecked(bool(self.config.get("scan_ordner_beobachten", True)))
        self.doppelte_hinweis_check.setChecked(bool(self.config.get("doppelte_hinweis", True)))
        self.fristen_erkennen_check.setChecked(bool(self.config.get("fristen_erkennen", False)))
        self.scan_programm_input.setText(self.config.get("scan_programm", "") or "")
        self.scan_eingang_input.setText(self.config.get(scan_eingang.KONFIG_ORDNER, "") or "")
        self.scan_eingang_auto_check.setChecked(bool(self.config.get(scan_eingang.KONFIG_AUTOMATISCH, False)))

        # Persönliche Daten
        self.owner_name_input.setText(self.config.get("owner_name", ""))
        self.owner_variants_input.setText(self.config.get("owner_name_variants", ""))
        self.owner_company_input.setText(self.config.get("owner_company", ""))
        self.owner_emails_input.setText(self.config.get("owner_emails", ""))
        self.owner_initials_input.setText(self.config.get("owner_initials", ""))
        self._on_owner_name_changed(self.owner_name_input.text())

        # Dateinamen-Muster (alte Grosswort-Schreibweise wird beim Anzeigen migriert)
        from src.core.filename_placeholders import migrate_legacy_pattern
        self.pattern_input.setText(
            migrate_legacy_pattern(self.config.get("filename_pattern", "") or "")
        )

        # Bei leerem Muster löst setText kein textChanged aus.
        self._update_custom_pattern_buttons()

        self.kontoauszug_check.setChecked(bool(self.config.get("kontoauszug_namen", True)))
        self.kontoauszug_vorschau_label.setVisible(self.kontoauszug_check.isChecked())

        # Cache-Einstellungen
        self.persist_cache_checkbox.setChecked(self.config.get("persist_pdf_cache", True))
        self.llm_precache_checkbox.setChecked(self.config.get("llm_precache_enabled", True))
        self._update_cache_stats()

        # Original nach Umwandeln/Trennen (Issues #184, #187)
        for aktion, combo in self.original_combos.items():
            combo.setCurrentIndex(max(combo.findData(gespeicherte_antwort(self.config, aktion)), 0))

        # Update-Pruefung (Issue #73)
        self.update_check_checkbox.setChecked(self.config.get("update_check_enabled", True))

        # Backup-Erinnerung (Issue #14)
        self.backup_days_spin.setValue(int(self.config.get("backup_check_days", 7)))
        self.support_hint_disabled_checkbox.setChecked(
            bool(self.config.get("support_hint_disabled", False))
        )

        # PDF oeffnen (Issues #74/#76)
        mode = normalize_open_mode(self.config.get("pdf_open_mode"))
        self.pdf_open_mode_combo.setCurrentIndex(max(self.pdf_open_mode_combo.findData(mode), 0))
        self.pdf_open_command_input.setText(self.config.get("pdf_open_command", "") or "")
        self._update_pdf_open_command_enabled()

        # Tonwerte beim Entzerren (Issue #205)
        tonwerte = self.config.get("bild_tonwerte", TONWERT_STANDARD)
        self.bild_tonwerte_combo.setCurrentIndex(max(self.bild_tonwerte_combo.findData(tonwerte), 0))

        # Explorer-Integration: aktuellen Stand aus der Registry lesen.
        if sys.platform == "win32":
            try:
                from src.utils.explorer_integration import is_context_menu_registered
                registered = is_context_menu_registered()
            except Exception:
                registered = False
            self.explorer_menu_checkbox.setChecked(registered)
            self._explorer_initial_state = registered
            self.explorer_info_label.setText(
                tr("Aktuell aktiviert.") if registered else
                tr("Aktuell nicht eingerichtet.")
            )

        # Dokumentensuche (Registerkarte „Suche“)
        self._load_search_settings()

    def _save_settings(self):
        """Speichert die Einstellungen und schliesst das Fenster."""
        self._apply_settings()
        self.accept()

    def _apply_settings(self):
        """Speichert die Einstellungen; das Fenster bleibt offen („Anwenden“, Issue #255)."""
        # LLM-Einstellungen
        provider_index = self.provider_combo.currentIndex()
        provider = self._provider_id_at(provider_index) or "none"

        # Modellname extrahieren (vor dem Klammerteil)
        model_text = self.model_combo.currentText()
        model = model_text.split(" ")[0] if model_text else ""

        self._stash_api_key()
        api_keys = {k: v for k, v in self._api_keys.items() if v}
        self._stash_base_url()
        base_urls = {k: v for k, v in self._base_urls.items() if v}
        self._stash_model()
        models = {k: v for k, v in self._models.items() if v}
        if model and provider != "none":
            models[provider] = model

        # Bestehende Werte (cloud_consent, cached_models, ...) erhalten,
        # nur die Dialog-Felder ueberschreiben.
        llm_config = {
            **self.config.get_llm_config(),
            "provider": provider,
            "api_key": api_keys.get(provider, ""),
            "api_keys": api_keys,
            "model": model,
            "models": models,
            "max_tokens": self.max_tokens_spin.value(),
            "temperature": self.temperature_spin.value(),
            "text_limit": self.text_limit_spin.value(),
            "base_url": base_urls.get(provider, ""),
            "base_urls": base_urls,
            "cloud_consent": self.cloud_consent_check.isChecked(),
        }
        self.config.set("llm", llm_config)

        # Allgemeine Einstellungen
        farbschema = self.farbschema_combo.currentData() or farben.SYSTEM
        if farbschema != farben.schema(self.config.get(farben.KONFIG_SCHLUESSEL)):
            self.config.set(farben.KONFIG_SCHLUESSEL, farbschema)
            farben.anwenden(farbschema)  # gilt sofort, ohne Neustart
        self.config.set("max_suggestions", self.max_suggestions_spin.value())
        self.config.set("language", self.language_combo.currentData() or AUTO)
        self.config.set(ki_sprache.KONFIG_SCHLUESSEL,
                        self.ki_sprache_combo.currentData() or ki_sprache.WIE_OBERFLAECHE)
        self.config.set("suggest_new_folders", self.suggest_new_folders_check.isChecked())
        self.config.set("scan_ordner_beobachten", self.scan_ordner_beobachten_check.isChecked())
        self.config.set("doppelte_hinweis", self.doppelte_hinweis_check.isChecked())
        self.config.set("fristen_erkennen", self.fristen_erkennen_check.isChecked())
        self.config.set("scan_programm", scan_programm.bereinigt(self.scan_programm_input.text()))
        self.config.set(scan_eingang.KONFIG_ORDNER, scan_programm.bereinigt(self.scan_eingang_input.text()))
        self.config.set(scan_eingang.KONFIG_AUTOMATISCH, self.scan_eingang_auto_check.isChecked())

        # Cache-Einstellungen
        persist_cache = self.persist_cache_checkbox.isChecked()
        self.config.set("persist_pdf_cache", persist_cache)

        llm_precache = self.llm_precache_checkbox.isChecked()
        self.config.set("llm_precache_enabled", llm_precache)

        # Original nach Umwandeln/Trennen (Issues #184, #187)
        for aktion, combo in self.original_combos.items():
            antwort_speichern(self.config, aktion, combo.currentData())

        # Update-Pruefung (Issue #73)
        self.config.set("update_check_enabled", self.update_check_checkbox.isChecked())

        # Backup-Erinnerung (Issue #14)
        self.config.set("backup_check_days", self.backup_days_spin.value())
        self.config.set(
            "support_hint_disabled", self.support_hint_disabled_checkbox.isChecked()
        )

        # PDF oeffnen (Issues #74/#76)
        self.config.set("pdf_open_mode", self.pdf_open_mode_combo.currentData())
        self.config.set("pdf_open_command", self.pdf_open_command_input.text().strip())

        # Tonwerte beim Entzerren (Issue #205)
        self.config.set("bild_tonwerte", self.bild_tonwerte_combo.currentData() or TONWERT_STANDARD)

        # Cache-Modul über Änderung informieren
        try:
            from src.core.pdf_cache import get_pdf_cache
            cache = get_pdf_cache()
            cache.set_persist_cache(persist_cache)
            cache.set_llm_precache_enabled(llm_precache)
        except Exception:
            pass

        # Persönliche Daten speichern
        self.config.set("owner_name", self.owner_name_input.text().strip())
        self.config.set("owner_name_variants", self.owner_variants_input.text().strip())
        self.config.set("owner_company", self.owner_company_input.text().strip())
        self.config.set("owner_emails", self.owner_emails_input.text().strip())
        self.config.set("owner_initials", self.owner_initials_input.text().strip().upper())

        # Dateinamen-Muster speichern
        self.config.set("filename_pattern", self.pattern_input.text().strip())

        self.config.set("kontoauszug_namen", self.kontoauszug_check.isChecked())

        # Explorer-Integration nur bei Aenderung anwenden.
        if sys.platform == "win32":
            self._apply_explorer_integration_change()

        # Dokumentensuche (Registerkarte „Suche“)
        self._save_search_settings()

        # Chat (Issue #166/#167): Checkbox aus -> nur provider "" (Modell der
        # Sortierung); Modell/Key/URL werden dann NICHT angefasst, damit ein
        # frueher gespeicherter Key nicht bei jedem Speichern verloren geht
        # (Review-Befund: der Dialog kennt bei abgeschalteter Checkbox keinen
        # Provider, zu dem er den Key puffern koennte).
        self._stash_chat_api_key()
        self._stash_chat_base_url()
        fragen = schnellfragen_aus_text(self.chat_schnellfragen_edit.toPlainText())
        chat_felder = dict(
            werkzeuge_aktiv=self.chat_tools_check.isChecked(),
            max_werkzeug_schritte=self.chat_steps_spin.value(),
            sql_erlaubt=self.chat_sql_check.isChecked(),
            # Standardfragen nicht festschreiben: leer, wenn sie dem Standard entsprechen
            schnellfragen=[] if fragen == list(SCHNELLFRAGEN) else fragen,
        )
        if self.chat_own_model_check.isChecked():
            chat_provider = self._chat_provider_id_at(self.chat_provider_combo.currentIndex())
            chat_model_text = self.chat_model_combo.currentText()
            chat_felder.update(
                provider=chat_provider,
                model=chat_model_text.split(" ")[0] if chat_model_text else "",
                api_key=self._chat_api_keys.get(chat_provider, ""),
                base_url=self._chat_base_urls.get(chat_provider, ""),
            )
        else:
            chat_felder["provider"] = ""
        self.config.update_chat_config(**chat_felder)

        self.settings_changed.emit()

    def _update_pdf_open_command_enabled(self, *_):
        """Programm-Feld nur bei "Eigenes Programm" aktiv (Issue #76)."""
        is_custom = self.pdf_open_mode_combo.currentData() == OPEN_MODE_CUSTOM
        self.pdf_open_command_input.setEnabled(is_custom)
        self.pdf_open_command_browse.setEnabled(is_custom)

    def _browse_pdf_open_command(self):
        """Dateiauswahl fuer das eigene PDF-Programm."""
        from PyQt6.QtWidgets import QFileDialog

        if sys.platform == "win32":
            file_filter = tr("Programme (*.exe);;Alle Dateien (*)")
        elif sys.platform == "darwin":
            file_filter = tr("Programme (*.app);;Alle Dateien (*)")
        else:
            file_filter = tr("Alle Dateien (*)")
        path, _ = QFileDialog.getOpenFileName(
            self, tr("PDF-Programm auswählen"), self.pdf_open_command_input.text(), file_filter
        )
        if path:
            self.pdf_open_command_input.setText(path)

    def _browse_scan_programm(self):
        """Dateiauswahl fuer das Scanprogramm (Issue #270)."""
        from PyQt6.QtWidgets import QFileDialog

        start = scan_programm.bereinigt(self.scan_programm_input.text())
        if sys.platform == "win32":
            # Issue #338: auch Verknuepfungen; ohne Eintrag im Startmenue beginnen
            file_filter = tr("Programme und Verknüpfungen (*.exe *.lnk);;Alle Dateien (*)")
            if not start:
                ordner = scan_programm.startmenue_ordner()
                start = str(ordner[-1] if ordner else "")
        elif sys.platform == "darwin":
            file_filter = tr("Programme (*.app);;Alle Dateien (*)")
        else:
            file_filter = tr("Alle Dateien (*)")
        # Verknuepfungen selbst aufloesen: Ziel nur, wenn keine Startparameter verloren gehen
        path, _ = QFileDialog.getOpenFileName(
            self, tr("Scanprogramm auswählen"), start, file_filter,
            options=QFileDialog.Option.DontResolveSymlinks,
        )
        if path:
            self.scan_programm_input.setText(scan_programm.eintragbarer_pfad(path))

    def _browse_scan_eingang(self):
        """Ordnerauswahl fuer „Neue Scans landen in:“ (Issue #339)."""
        from PyQt6.QtWidgets import QFileDialog

        start = scan_programm.bereinigt(self.scan_eingang_input.text())
        ordner = QFileDialog.getExistingDirectory(self, tr("Wo speichert Ihr Scanprogramm neue Scans?"), start)
        if ordner:
            self.scan_eingang_input.setText(str(Path(ordner)))

    def _fuelle_scan_vorschlaege(self):
        """Fuellt das Menue „Vorschläge“ mit den gefundenen Scanprogrammen (Issue #338)."""
        from PyQt6.QtWidgets import QApplication

        menu = self.scan_programm_vorschlag_menu
        menu.clear()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            gefunden = scan_programm.vorschlaege()
        finally:
            QApplication.restoreOverrideCursor()
        if not gefunden:
            leer = menu.addAction(tr("Kein Scanprogramm gefunden – bitte „Durchsuchen…“ verwenden"))
            leer.setEnabled(False)
            return
        for vorschlag in gefunden:
            text = vorschlag.name
            if vorschlag.laeuft:
                text = tr("{name} (läuft gerade)").format(name=vorschlag.name)
            aktion = menu.addAction(text)
            aktion.setToolTip(vorschlag.pfad)
            aktion.triggered.connect(
                lambda _=False, p=vorschlag.pfad: self.scan_programm_input.setText(p)
            )
        menu.setToolTipsVisible(True)

    def _apply_explorer_integration_change(self):
        """Setzt oder entfernt den Explorer-Kontextmenue-Eintrag."""
        desired = self.explorer_menu_checkbox.isChecked()
        current = getattr(self, "_explorer_initial_state", False)
        if desired == current:
            return

        try:
            from src.utils.explorer_integration import (
                register_context_menu,
                unregister_context_menu,
            )
            if desired:
                register_context_menu()
            else:
                unregister_context_menu()
            self._explorer_initial_state = desired
        except Exception as e:
            QMessageBox.warning(
                self,
                tr("Explorer-Integration"),
                tr("Die Änderung konnte nicht angewendet werden:\n{e}").format(e=e)
            )

    def _test_connection(self):
        """Testet die Verbindung zum LLM-Provider (Sortier-Modell)."""
        provider_id = self._provider_id_at(self.provider_combo.currentIndex())
        api_key = self.api_key_input.text().strip()
        base_url = self._current_base_url(provider_id)

        # Modellname extrahieren
        model_text = self.model_combo.currentText()
        model = model_text.split(" ")[0] if model_text else ""

        self._run_connection_test(provider_id, api_key, model, base_url, self.test_button)

    def _run_connection_test(self, provider_id: str, api_key: str, model: str,
                             base_url: str, button: QPushButton):
        """Verbindungstest fuer Sortier- und Chat-Modell (Issue #166/#167).

        ``button`` ist der ausloesende Knopf; er ist waehrend des Tests gesperrt.
        """
        # Ollama und LM Studio brauchen keinen API-Key, aber eine URL.
        if provider_id not in ("ollama", "lmstudio") and not api_key:
            QMessageBox.warning(
                self, tr("Fehler"),
                tr("Bitte geben Sie einen API-Key ein.")
            )
            return

        button.setEnabled(False)
        button.setText(tr("Teste..."))

        try:
            if provider_id == "claude":
                self._test_claude(api_key, model)
            elif provider_id == "openai":
                self._test_openai(api_key, model)
            elif provider_id == "poe":
                self._test_poe(api_key, model)
            elif provider_id == "ollama":
                self._test_ollama(base_url, model)
            elif provider_id == "openrouter":
                self._test_openrouter(api_key, model)
            elif provider_id == "ollama_cloud":
                self._test_ollama_cloud(api_key, model)
            elif provider_id == "strata":
                self._test_strata(api_key, model, base_url)
            elif provider_id == "lmstudio":
                self._test_lmstudio(model, base_url)
        finally:
            button.setEnabled(True)
            button.setText(tr("Verbindung testen"))

    def _test_claude(self, api_key: str, model: str):
        """Testet die Claude API."""
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)

            # Kurzer Test-Request
            from src.ml.claude_provider import ClaudeProvider
            model_id = ClaudeProvider.MODELS.get(model, model)

            # Issue #380: Neuere Modelle denken zuerst und verbrauchen dafuer
            # einen Teil von max_tokens - mit 10 Tokens kaeme kein Text mehr.
            message = client.messages.create(
                model=model_id,
                max_tokens=200,
                messages=[
                    {"role": "user", "content": "Sage 'OK'"}
                ]
            )
            # Nur Textbloecke lesen; ein vorangestellter Denk-Block hat kein .text
            text = ClaudeProvider.antworttext(message).strip() or "-"

            QMessageBox.information(
                self, tr("Erfolg"),
                tr("Verbindung zu Claude erfolgreich!\nModell: {model_id}\nAntwort: {text}").format(model_id=model_id, text=text)
            )
        except ImportError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Das 'anthropic' Paket ist nicht installiert.\n"
                "Installieren mit: pip install anthropic")
            )
        except anthropic.AuthenticationError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Ungültiger API-Key. Bitte überprüfen Sie Ihren Key.")
            )
        except Exception as e:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Verbindungsfehler: {0}").format(str(e))
            )

    def _test_openai(self, api_key: str, model: str):
        """Testet die OpenAI API."""
        try:
            import openai
            client = openai.OpenAI(api_key=api_key)

            # Modell-ID ermitteln
            from src.ml.openai_provider import OpenAIProvider
            model_id = OpenAIProvider.MODELS.get(model, model)

            response = client.chat.completions.create(
                **OpenAIProvider._werkzeug_body_anpassen({"model": model_id, "max_tokens": 64}),
                messages=[
                    {"role": "user", "content": "Sage 'OK'"}
                ]
            )

            QMessageBox.information(
                self, tr("Erfolg"),
                tr("Verbindung zu OpenAI erfolgreich!\nModell: {model_id}\nAntwort: {content}").format(model_id=model_id, content=response.choices[0].message.content)
            )
        except ImportError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Das 'openai' Paket ist nicht installiert.\n"
                "Installieren mit: pip install openai")
            )
        except openai.AuthenticationError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Ungültiger API-Key. Bitte überprüfen Sie Ihren Key.")
            )
        except Exception as e:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Verbindungsfehler: {0}").format(str(e))
            )

    def _test_poe(self, api_key: str, model: str):
        """Testet die Poe API (OpenAI-kompatibel)."""
        try:
            import openai
            from src.ml.poe_provider import PoeProvider
            client = openai.OpenAI(
                api_key=api_key,
                base_url=PoeProvider.BASE_URL,
            )
            model_id = model or PoeProvider.DEFAULT_MODEL

            # Claude-Modelle via Poe aktivieren Thinking automatisch. max_tokens
            # muss deshalb hoch genug sein (>=2048), damit Poe's abgeleitetes
            # budget_tokens nach Abzug der Response-Reserve >= 1024 bleibt.
            max_tokens = 2048 if "claude" in model_id.lower() else 20

            response = client.chat.completions.create(
                model=model_id,
                max_tokens=max_tokens,
                messages=[
                    {"role": "user", "content": "Sage 'OK'"}
                ]
            )

            QMessageBox.information(
                self, tr("Erfolg"),
                tr("Verbindung zu Poe erfolgreich!\nModell: {model_id}\nAntwort: {content}").format(model_id=model_id, content=response.choices[0].message.content)
            )
        except ImportError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Das 'openai' Paket ist nicht installiert.\n"
                "Installieren mit: pip install openai")
            )
        except openai.AuthenticationError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Ungültiger Poe API-Key.\n"
                "Holen Sie Ihren Key von: poe.com/api_key")
            )
        except Exception as e:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Verbindungsfehler: {0}").format(str(e))
            )

    def _test_ollama_cloud(self, api_key: str, model: str):
        """Testet Ollama Cloud (ollama.com) mit einem Mini-Request."""
        try:
            from src.ml.ollama_provider import OllamaCloudProvider
            from src.ml.llm_provider import LLMConfig

            provider = OllamaCloudProvider(LLMConfig(
                api_key=api_key,
                model=model or OllamaCloudProvider.DEFAULT_MODEL,
                max_tokens=5,
            ))
            answer, error = provider._do_chat("Antworte nur mit OK.", "Test")
            if error:
                QMessageBox.critical(
                    self, tr("Fehler"),
                    tr(
                        "Ollama Cloud antwortet nicht:\n{error}\n\n"
                        "Prüfen Sie den API-Key (ollama.com/settings/keys) und den "
                        "Modellnamen."
                    ).format(error=error)
                )
                return
            QMessageBox.information(
                self, tr("Erfolg"),
                tr("Verbindung zu Ollama Cloud erfolgreich!\nModell: {0}\nAntwort: {1}").format(model or OllamaCloudProvider.DEFAULT_MODEL, answer.strip()[:60])
            )
        except Exception as e:
            QMessageBox.critical(self, tr("Fehler"), tr("Verbindungsfehler: {e}").format(e=e))

    def _test_ollama(self, base_url: str, model: str):
        """Testet die Verbindung zu einem lokalen Ollama-Server."""
        try:
            from src.ml.ollama_provider import OllamaProvider
            from src.ml.llm_provider import LLMConfig

            provider = OllamaProvider(LLMConfig(
                api_key="",
                model=model or OllamaProvider.DEFAULT_MODEL,
                base_url=base_url,
            ))

            ok, msg = provider.ping()
            if not ok:
                QMessageBox.critical(
                    self, tr("Fehler"),
                    tr(
                        "Ollama-Server nicht erreichbar:\n{msg}\n\n"
                        "Prüfen Sie ob Ollama läuft (z.B. 'ollama serve')\n"
                        "und die URL stimmt: {base_url}"
                    ).format(msg=msg, base_url=base_url)
                )
                return

            available = provider.list_models()
            chosen = model or OllamaProvider.DEFAULT_MODEL
            # Issue #291: Der Server antwortet auch ohne das gewaehlte Modell, dann scheitert
            # aber jede Anfrage. Erfolg gibt es deshalb nur, wenn das Modell installiert ist
            # (":latest" ist dabei optional, wie bei der Pruefung der Statusleiste).
            from src.ml.hybrid_classifier import _ollama_model_installed
            if not _ollama_model_installed(chosen, available):
                if available:
                    vorhanden = tr(
                        "Installiert sind:\n{liste}\n\n"
                        "Wählen Sie eines davon aus („Modelle aktualisieren“ füllt die Liste) "
                        "oder installieren Sie das gewählte Modell mit:\nollama pull {chosen}"
                    ).format(liste="\n".join(f"  - {m}" for m in available[:10]), chosen=chosen)
                else:
                    vorhanden = tr(
                        "Auf dem Server ist noch kein Modell installiert.\n\n"
                        "Installieren Sie das gewählte Modell mit:\nollama pull {chosen}"
                    ).format(chosen=chosen)
                QMessageBox.warning(
                    self, tr("Modell fehlt"),
                    tr(
                        "Der Ollama-Server antwortet, aber das gewählte Modell ist dort nicht "
                        "installiert. Die KI kann so nicht arbeiten.\n\n"
                        "Server: {base_url}\nVersion: {msg}\nGewähltes Modell: {chosen}\n\n"
                        "{vorhanden}"
                    ).format(base_url=base_url, msg=msg, chosen=chosen, vorhanden=vorhanden)
                )
                return

            QMessageBox.information(
                self, tr("Erfolg"),
                tr(
                    "Verbindung zu Ollama erfolgreich!\nServer: {base_url}\n"
                    "Version: {msg}\nGewähltes Modell: {chosen}{extra}"
                ).format(base_url=base_url, msg=msg, chosen=chosen, extra="")
            )
        except Exception as e:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Verbindungsfehler: {0}").format(str(e))
            )

    def _test_openrouter(self, api_key: str, model: str):
        """Testet die OpenRouter API (OpenAI-kompatibel)."""
        try:
            import openai
            from src.ml.openrouter_provider import OpenRouterProvider
            client = openai.OpenAI(
                api_key=api_key,
                base_url=OpenRouterProvider.BASE_URL,
            )
            model_id = model or OpenRouterProvider.DEFAULT_MODEL

            response = client.chat.completions.create(
                model=model_id,
                max_tokens=10,
                messages=[
                    {"role": "user", "content": "Sage 'OK'"}
                ]
            )

            QMessageBox.information(
                self, tr("Erfolg"),
                tr(
                    "Verbindung zu OpenRouter erfolgreich!\n"
                    "Modell: {model_id}\nAntwort: {content}"
                ).format(model_id=model_id, content=response.choices[0].message.content)
            )
        except ImportError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Das 'openai' Paket ist nicht installiert.\n"
                "Installieren mit: pip install openai")
            )
        except openai.AuthenticationError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Ungültiger OpenRouter API-Key.\n"
                "Holen Sie Ihren Key von: openrouter.ai/keys")
            )
        except Exception as e:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Verbindungsfehler: {0}").format(str(e))
            )

    def _test_strata(self, api_key: str, model: str, base_url: str):
        """Testet einen lokalen Strata-Server (OpenAI-kompatibel)."""
        try:
            import openai
            from src.ml.llm_provider import LLMConfig
            from src.ml.strata_provider import StrataProvider

            provider = StrataProvider(LLMConfig(
                api_key=api_key, model=model, base_url=base_url,
            ))
            if provider._client is None:
                raise RuntimeError(tr("OpenAI-kompatibler Client nicht verfügbar."))
            model_id = provider._get_model_id()
            if not model_id:
                raise RuntimeError(
                    tr("Kein Modell gefunden. Läuft Strata unter {base_url}?").format(base_url=provider.base_url)
                )
            response = provider._create_chat_completion(
                model=model_id,
                max_tokens=200,
                messages=[{"role": "user", "content": "Sage 'OK'"}],
            )
            QMessageBox.information(
                self, tr("Erfolg"),
                tr(
                    "Verbindung zu Strata erfolgreich!\nServer: {base_url}\n"
                    "Modell: {model_id}\nAntwort: {content}"
                ).format(base_url=provider.base_url, model_id=model_id, content=response.choices[0].message.content)
            )
        except ImportError:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Das 'openai' Paket ist nicht installiert.\n"
                "Installieren mit: pip install openai")
            )
        except Exception as e:
            if type(e).__name__ == "AuthenticationError":
                text = (tr("Ungültiger Strata API-Key.\n"
                        "Den Key zeigt Strata unter Connect (Taste k)."))
            elif type(e).__name__ == "APIConnectionError":
                text = (tr("Keine Verbindung zu Strata unter {base_url}.\nLäuft der Strata-Server?").format(base_url=base_url))
            else:
                text = tr("Verbindungsfehler: {0}").format(str(e))
            QMessageBox.critical(self, tr("Fehler"), text)

    def _test_lmstudio(self, model: str, base_url: str):
        """Testet ein lokales LM Studio (OpenAI-kompatibel, ohne Key).

        Prueft die uebergebene URL, damit der Test auch fuer ein eigenes
        Chat-Modell (Issue #166/#167) mit abweichender URL stimmt.
        """
        from src.ml.lmstudio_provider import detect_lm_studio

        if detect_lm_studio(base_url) is None:
            QMessageBox.warning(self, tr("LM Studio"), self._LMSTUDIO_START_HINT)
            return
        try:
            from src.ml.llm_provider import LLMConfig
            from src.ml.lmstudio_provider import LMStudioProvider

            provider = LMStudioProvider(LLMConfig(
                api_key="", model=model, base_url=base_url,
            ))
            if provider._client is None:
                raise RuntimeError(tr("OpenAI-kompatibler Client nicht verfügbar."))
            model_id = provider._get_model_id()
            if not model_id:
                raise RuntimeError(
                    tr("LM Studio bietet kein Modell an. Bitte in LM Studio "
                    "ein Modell herunterladen bzw. laden.")
                )
            response = provider._create_chat_completion(
                model=model_id,
                max_tokens=200,
                messages=[{"role": "user", "content": "Sage 'OK'"}],
            )
            QMessageBox.information(
                self, tr("Erfolg"),
                tr(
                    "Verbindung zu LM Studio erfolgreich!\n"
                    "Server: {base_url}\nModell: {model_id}\n"
                    "Antwort: {content}"
                ).format(base_url=provider.base_url, model_id=model_id, content=response.choices[0].message.content)
            )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, tr("Fehler"), tr("Verbindungsfehler: {0}").format(str(e)))

    def _refresh_models(self):
        """Ruft die verfügbaren Modelle vom API-Provider ab (Sortier-Modell)."""
        provider_id = self._provider_id_at(self.provider_combo.currentIndex())
        api_key = self.api_key_input.text().strip()
        if provider_id == "lmstudio":
            # Erkennungsstatus unter dem Provider aktualisieren (Issue #45)
            self._detect_lmstudio()
        gewaehlt = self.model_combo.currentText().split(" ")[0]
        if provider_id == "ollama":
            modelle = self._detect_ollama()
            if modelle:
                self.config.set_cached_models("ollama", modelle)
            self._ollama_modell_markieren(gewaehlt)
            return
        self._refresh_models_into(
            provider_id, api_key, self._current_base_url(provider_id),
            self.model_combo, self.refresh_models_button,
        )

    def _fetch_models_for(self, provider_id: str, api_key: str, base_url: str) -> list[str]:
        """Modell-Liste eines Anbieters abrufen (wirft bei Fehlern; leer = unbekannter Anbieter)."""
        if provider_id == "claude":
            return self._fetch_claude_models(api_key)
        if provider_id == "openai":
            return self._fetch_openai_models(api_key)
        if provider_id == "poe":
            return self._fetch_poe_models(api_key)
        if provider_id == "ollama":
            return self._fetch_ollama_models(base_url)
        if provider_id == "strata":
            from src.ml.strata_provider import StrataProvider
            from src.ml.llm_provider import LLMConfig
            strata = StrataProvider(LLMConfig(
                api_key=api_key, model="", base_url=base_url,
            ))
            models = strata.list_models()
            if not models:
                raise RuntimeError(
                    tr(
                        "Keine Modelle gefunden. Läuft Strata unter {base_url} und stimmt "
                        "der API-Key?"
                    ).format(base_url=strata.base_url)
                )
            return models
        if provider_id == "lmstudio":
            from src.ml.lmstudio_provider import detect_lm_studio
            models = detect_lm_studio(base_url)
            if models is None:
                raise RuntimeError(self._LMSTUDIO_START_HINT)
            if not models:
                raise RuntimeError(self._LMSTUDIO_KEIN_MODELL)
            return models
        if provider_id == "openrouter":
            return self._fetch_openrouter_models(api_key)
        if provider_id == "ollama_cloud":
            from src.ml.ollama_provider import OllamaCloudProvider
            from src.ml.llm_provider import LLMConfig
            return OllamaCloudProvider(LLMConfig(api_key=api_key, model="")).list_models()
        return []

    def _openai_laden(self, chat: bool, manuell: bool = False):
        """Beim ersten Öffnen je Auswahl im Hintergrund laden, ohne Dokumentdaten."""
        combo = self.chat_model_combo if chat else self.model_combo
        button = self.chat_refresh_models_button if chat else self.refresh_models_button

        def schluessel():
            if chat:
                if self._chat_provider_id_at(self.chat_provider_combo.currentIndex()) != "openai":
                    return ""
                return self.chat_api_key_input.text().strip() or self._main_api_key_for("openai")
            if self._provider_id_at(self.provider_combo.currentIndex()) != "openai":
                return ""
            return self.api_key_input.text().strip()

        key = schluessel()
        if not key or combo.laedt:
            return
        if not manuell and combo.geladen:
            return

        def fertig(modelle):
            combo.laedt = False
            button.setText(tr("Modelle aktualisieren"))
            button.setEnabled(not chat or self.chat_own_model_check.isChecked())
            if key != schluessel():
                return
            if isinstance(modelle, Exception) or not modelle:
                if manuell:
                    QMessageBox.warning(self, tr("Fehler"), tr("Keine passenden Modelle verfügbar. Die bisherige Liste bleibt erhalten."))
                return
            aktuell = combo.currentText().split(" ")[0]
            combo.clear()
            combo.addItems(modelle)
            if aktuell:
                combo.setCurrentText(aktuell)
            combo.geladen = True
            self.config.set_cached_models("openai", modelle)

        combo.laedt = True
        button.setEnabled(False)
        button.setText(tr("Lade..."))
        self._modellabruf.starten(lambda: self._fetch_openai_models(key), fertig)

    def _refresh_models_into(self, provider_id: str, api_key: str, base_url: str,
                             combo: QComboBox, button: QPushButton):
        """„Modelle aktualisieren“ fuer Sortier- und Chat-Modell (Issue #166/#167).

        Fuellt ``combo`` mit der abgerufenen Liste, waehlt das bisherige Modell
        wieder aus und cacht die Liste je Anbieter in der Konfiguration.
        """
        if provider_id == "none" or not provider_id:
            QMessageBox.information(
                self, tr("Hinweis"),
                tr("Bitte wählen Sie zuerst einen LLM-Provider aus.")
            )
            return

        # Ollama und LM Studio brauchen keinen API-Key, alle anderen schon.
        if provider_id not in ("ollama", "lmstudio") and not api_key:
            QMessageBox.warning(
                self, tr("Fehler"),
                tr("Bitte geben Sie einen API-Key ein, um die Modelle abzurufen.")
            )
            return

        if provider_id == "openai":
            self._openai_laden(combo is self.chat_model_combo, manuell=True)
            return

        # Aktuell gewähltes Modell merken
        current_model = combo.currentText().split(" ")[0]

        button.setEnabled(False)
        button.setText(tr("Lade..."))

        try:
            models = self._fetch_models_for(provider_id, api_key, base_url)

            if models:
                combo.clear()
                combo.addItems(models)

                # Vorheriges Modell wieder auswählen wenn möglich
                for i in range(combo.count()):
                    if combo.itemText(i).startswith(current_model):
                        combo.setCurrentIndex(i)
                        break

                # Liste persistieren, damit sie nach Neustart erhalten bleibt
                self.config.set_cached_models(provider_id, models)

                QMessageBox.information(
                    self, tr("Erfolg"),
                    tr("{anzahl} Modelle gefunden und aktualisiert.").format(anzahl=len(models))
                )
        except Exception as e:
            QMessageBox.critical(
                self, tr("Fehler"),
                tr("Modelle konnten nicht abgerufen werden:\n{0}").format(str(e))
            )
        finally:
            button.setEnabled(True)
            button.setText(tr("Modelle aktualisieren"))

    def _fetch_claude_models(self, api_key: str) -> list[str]:
        """Ruft verfügbare Claude-Modelle von der Anthropic API ab."""
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)

        models_response = client.models.list(limit=100)
        models = []
        for model in models_response.data:
            model_id = model.id
            if not model_id.startswith("claude"):
                continue
            display = model.display_name if hasattr(model, 'display_name') and model.display_name else model_id
            models.append(f"{model_id} ({display})")

        models.sort(reverse=True)
        return models

    def _fetch_openai_models(self, api_key: str) -> list[str]:
        """Ruft verfügbare OpenAI-Modelle von der API ab."""
        import openai
        client = openai.OpenAI(api_key=api_key, timeout=10, max_retries=0)
        # Keine feste Generationsliste. Spezialisierte Endpunkte aussparen.
        spezial = {"audio", "realtime", "transcribe", "tts", "image", "embedding",
                   "moderation", "search", "instruct", "codex", "research", "computer"}
        return sorted({
            m.id for m in client.models.list().data
            if re.match(r"^(?:gpt-|chatgpt-|o[0-9])", m.id)
            and not spezial.intersection(m.id.lower().split("-"))
        }, reverse=True)

    def _fetch_poe_models(self, api_key: str) -> list[str]:
        """Ruft verfügbare Modelle von der Poe API ab."""
        import openai
        from src.ml.poe_provider import PoeProvider
        client = openai.OpenAI(
            api_key=api_key,
            base_url=PoeProvider.BASE_URL,
        )

        models_response = client.models.list()
        models = [model.id for model in models_response.data]
        models.sort()
        return models

    def _fetch_openrouter_models(self, api_key: str) -> list[str]:
        """Ruft verfügbare Modelle von der OpenRouter API ab."""
        import openai
        from src.ml.openrouter_provider import OpenRouterProvider
        client = openai.OpenAI(
            api_key=api_key,
            base_url=OpenRouterProvider.BASE_URL,
        )

        models_response = client.models.list()
        models = [model.id for model in models_response.data]
        models.sort()
        return models

    def _fetch_ollama_models(self, base_url: str) -> list[str]:
        """Ruft die lokal installierten Modelle vom Ollama-Server ab."""
        from src.ml import ollama_launcher

        laeuft, models = ollama_launcher.ollama_lage(base_url)
        if not laeuft:
            raise RuntimeError(self._OLLAMA_SERVER_FEHLER)
        if not models:
            raise RuntimeError(self._OLLAMA_LEER)
        return sorted(models)
