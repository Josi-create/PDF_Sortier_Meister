"""
ChatView fuer das RAG-Chat-Feature (Phase 19 / M2).

Stellt den Inhalt des Chat-Tabs bereit: Nachrichten-Historie als
Bubbles, ein collapsible Quellen-Panel, eine Eingabezeile und einen
Status-/Banner-Bereich. Der eigentliche RAG-Aufruf laeuft asynchron
ueber :class:`~src.gui.chat_worker.ChatWorker` in einem ``QThread``,
damit die GUI nicht einfriert.

Issue #166/#167 (Werkzeuge im Chat, Phase 2): Die Werkzeugaufrufe des
Modells (``RAGResponse.schritte``) stehen als aufklappbarer Block
"🔧 Arbeitsschritte (n)" vor der Antwort, das Quellen-Panel gruppiert
Dokumente nach ``extra["status"]`` (Zitiert / Gelesen / Gefunden), und
ein eigenes Chat-Modell kommt ueber ``chat_provider_quelle`` vom
MainWindow (``provider_geaendert()`` nach geaenderten Einstellungen).

Baustein 2 (``docs/CHAT_MCP_PLAN.md``): Vorschlaege des Modells
(``RAGResponse.vorschlaege``) erscheinen als Knoepfe unter der Antwort -
verschieben, umbenennen, Metadaten uebernehmen. Erst der Klick loest ein
Signal aus; das MainWindow fuehrt ueber die vorhandenen Ablaeufe aus und
meldet mit :meth:`ChatView.vorschlag_erledigt` zurueck.

GPL-3.0-or-later - Copyright (c) 2026
"""

import re
from html import escape
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Optional

import time

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QKeyEvent, QTextDocument
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QTextEdit,
    QPushButton,
    QScrollArea,
    QListWidget,
    QListWidgetItem,
    QSplitter,
    QFrame,
    QSizePolicy,
    QToolButton,
    QMenu,
)

from src.core import agent_uebergabe
from src.gui.chat_worker import ChatWorker
from src.gui.farben import farbe, stil
from src.rag.bezug import Bezug, schnellfragen_liste
from src.rag.citation import CitationParser
from src.rag.einstellung_finden import einstellung_finden, koennte_einstellung_sein
from src.rag.handbuch_frage import HandbuchAntwort, HandbuchController
from src.rag.rag_controller import ABGEBROCHEN_TEXT, RAGController
from src.i18n import tr


# Stylesheet-Schnipsel fuer die verschiedenen Bubble-Rollen.
_BUBBLE_STYLES = {
    "user": "background-color: $chat_frage_flaeche; border-radius: 8px; padding: 8px;",
    "assistant": "background-color: $grau_ec; border-radius: 8px; padding: 8px; color: $grau_20;",
    "error": "background-color: $rot_flaeche_chat; border-radius: 8px; padding: 8px; color: $rot_text_dunkel;",
    "system": "background-color: $grau_f0; border-radius: 8px; padding: 6px; color: $grau_55;",
}

# Arbeitsschritte der Werkzeug-Schleife (Issue #166/#167): eine kompakte Zeile
# je Werkzeugaufruf, Fehler-Schritte in der Fehlerfarbe der Fehler-Bubble.
_SCHRITT_STYLES = {
    "schritt": "background-color: $grau_f0; border-radius: 6px; padding: 3px 6px; color: $grau_55;",
    "fehler": "background-color: $rot_flaeche_chat; border-radius: 6px; padding: 3px 6px; color: $rot_text_dunkel;",
}

# Symbol je Werkzeug (Namen wie in src/rag/werkzeuge.py); unbekannt -> 🔧
_WERKZEUG_SYMBOLE = {
    "suche": "🔎",
    "dokument_lesen": "📖",
    "ordner_vorschlag": "📁",
    "korrespondent_info": "👤",
    "sql_abfrage": "🗄",
}
_SCHRITT_SYMBOL_STANDARD = "🔧"

# Vorschlags-Knoepfe (Baustein 2): Text hoechstens so lang - die kompakte Spalte
# ist schmal; der volle Text steht im Tooltip
_VORSCHLAG_TEXT_MAX = 60
_VORSCHLAG_ERLEDIGT = "✓ "

# Quellen-Panel: Gruppen nach extra["status"] der Dokumente (Issue #166/#167),
# in dieser Reihenfolge; Dokumente ohne bekannten Status zaehlen als "gefunden".
_STATUS_GRUPPEN = (
    ("zitiert", tr("Zitiert"), tr("In der Antwort zitiert")),
    ("gelesen", tr("Gelesen"), tr("Von der KI ganz gelesen, aber nicht zitiert")),
    ("gefunden", tr("Gefunden"), tr("Bei der Suche gefunden, nicht gelesen")),
)
_STATUS_STANDARD = "gefunden"
# Rolle, die eine Kopfzeile im Quellen-Panel markiert (Klick oeffnet nichts)
_ROLLE_KOPFZEILE = Qt.ItemDataRole.UserRole + 3

# Chip "Bezug: <Datei>  ✕" ueber dem Eingabefeld (Issue #148)
_BEZUG_CHIP_STYLE = (
    "QFrame#bezugChip { background-color: $bezug_flaeche; border: 1px solid $bezug_rand; "
    "border-radius: 10px; }"
)

_BANNER_TEXT = (
    tr("Kein LLM verfügbar. Du bekommst nur Dokument-Treffer, "
    "keine synthetisierte Antwort.")
)


class _ChatInput(QTextEdit):
    """Mehrzeiliges Eingabefeld mit Chat-typischer Tastenbelegung.

    * ``Return`` / ``Enter`` (ohne Modifier) sendet die Frage ab
      (emittiert :attr:`submit`).
    * ``Shift+Return`` fuegt einen Zeilenumbruch ein (Standard-Verhalten).

    Damit verhaelt sich das Feld wie gaengige Chat-Eingaben (z.B. Slack,
    WhatsApp Web) statt wie ein normales Textfeld.
    """

    submit = pyqtSignal()
    letzte_frage = ""

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 (Qt-API)
        if (event.key() == Qt.Key.Key_Up and not event.modifiers()
                and self.document().isEmpty() and self.letzte_frage):
            from PyQt6.QtGui import QTextCursor
            self.setPlainText(self.letzte_frage)
            self.moveCursor(QTextCursor.MoveOperation.End)
            event.accept()
            return
        is_return = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        shift_held = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if is_return and not shift_held:
            # Return ohne Shift -> absenden, Event nicht weiterreichen
            event.accept()
            self.submit.emit()
            return
        # Shift+Return (oder jede andere Taste) -> normales Verhalten
        super().keyPressEvent(event)


class ChatView(QWidget):
    """Chat-Tab-Inhalt: Bubbles, Quellen-Panel, Eingabe, Status.

    Signale:
        open_pdf_requested(str): Wird mit dem ``file_path`` emittiert,
            wenn eine Citation oder ein Quellen-Eintrag angeklickt wird.
            Das MainWindow verbindet dies mit dem PDF-Oeffnen.
    """

    open_pdf_requested = pyqtSignal(str)
    # Phase 5 (PDFsuche-Integration): PDF direkt auf der Seite der Fundstelle oeffnen
    open_pdf_page_requested = pyqtSignal(str, int)
    # Phase 3 (Issue #166/#167): "Nach … verschieben" unter einer Antwort, deren
    # Belege in einem Zielordner liegen; seit Baustein 2 mit dem Quellpfad
    # (absoluter Ordner, Datei - der Bezug oder ein anderes Dokument). Dazu
    # derselbe Ordner als Vorschlag fuer das Detail-Panel (Pfad, Begruendung)
    verschieben_requested = pyqtSignal(str, str)
    ordner_belegt = pyqtSignal(str, str)
    # Baustein 2: weitere Vorschlaege des Modells, ausgeloest erst per Klick
    umbenennen_requested = pyqtSignal(str, str)   # Quelle, neuer Dateiname
    metadaten_requested = pyqtSignal(str, dict)   # Quelle, Felder (korrespondent, kategorie, ...)
    # Issue #540: Termin in den Kalender bzw. als .ics speichern (frist, titel, beschreibung, kennung)
    termin_requested = pyqtSignal(dict)
    termin_speichern_requested = pyqtSignal(dict)
    # „Im Ordner anzeigen“ fuer eine Quelle - wie im Reiter Suche
    im_ordner_anzeigen_requested = pyqtSignal(Path)
    quellen_verschieben = pyqtSignal(list)
    # Issue #297: die Quelle, auf die sich die Antwort hauptsaechlich stuetzt
    # (Pfad, Seite 1-basiert oder 0) - das MainWindow zeigt sie in der Vorschau
    beste_quelle = pyqtSignal(str, int)
    # Issue #365: Stelle im Handbuch zeigen (Kapitel-Datei, Abschnitt); beides leer = nur öffnen
    handbuch_requested = pyqtSignal(str, str)
    # Issue #336: Einstellung zeigen und markieren (Reiter, Gruppe, Beschriftung des Felds)
    einstellung_requested = pyqtSignal(str, str, str)

    def __init__(self, db, hybrid_classifier, chat_config, parent=None, kompakt: bool = False):
        """
        Args:
            db: :class:`~src.utils.database.Database`-Instanz.
            hybrid_classifier: :class:`~src.ml.hybrid_classifier.HybridClassifier`
                mit ``.llm_provider`` (ggf. ``None``) und
                ``.is_llm_available()``.
            chat_config: :class:`~src.utils.config.ChatConfig`.
            parent: Optionales Eltern-Widget.
        """
        super().__init__(parent)
        self.db = db
        self.hybrid_classifier = hybrid_classifier
        self.chat_config = chat_config

        # Der RAGController wird lazy erzeugt (beim ersten Senden), weil
        # sich der llm_provider zur Laufzeit aendern kann.
        self._controller: Optional[RAGController] = None
        # Eigenes Chat-Modell (Issue #166/#167): liefert einen LLMProvider oder
        # None (dann gilt das Modell der Sortierung); setzt das MainWindow.
        self.chat_provider_quelle: Optional[Callable[[], Any]] = None
        # ChatSession eines verworfenen Controllers (provider_geaendert), die der
        # naechste Controller uebernimmt, damit der Gespraechsverlauf bleibt.
        self._session_uebernahme = None

        # Referenzen auf Thread + Worker, damit sie nicht vom GC
        # eingesammelt werden, solange der Aufruf laeuft (Architektur R3).
        self._chat_thread: Optional[QThread] = None
        # Laufende Uhr in der Statuszeile waehrend eines KI-Aufrufs (Issue #68)
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(1000)
        self._status_timer.timeout.connect(self._tick_status)
        self._status_base = ""
        self._request_started = None
        self._chat_worker: Optional[ChatWorker] = None
        # Nach einem Abbruch noch laufende Threads samt Worker, bis sie fertig
        # sind (siehe _teardown_thread, Issue #166/#167)
        self._alte_threads: list = []

        # Bezugsdokument (Issue #148): ausgewaehltes PDF beim Wechsel in den Chat
        self._bezug: Optional[Path] = None
        # Liefert Text, KI-Metadaten und Ordnervorschlaege zum Bezug; setzt das
        # MainWindow (gebundene Methode). Ohne Quelle nur der Pfad.
        self.bezug_daten: Optional[Callable[[Path], Bezug]] = None
        # „Frage zum Programm“ (Issue #365): Antworten aus dem Handbuch statt aus den Dokumenten
        self._handbuch_modus = False
        # Issue #336: Reiter, Gruppen und Felder des Einstellungsfensters (setzt das MainWindow);
        # damit bekommt die Antwort auf eine Frage zum Programm den Verweis „In den
        # Einstellungen zeigen“. Ohne Quelle gibt es den Verweis nicht.
        self.einstellungs_orte: Optional[Callable[[], list]] = None
        self._handbuch_frage = ""
        self._laufend_handbuch = False
        # Issue #634: Gespraech fuer die Uebergabe an einen KI-Agenten (Claude, Hermes)
        self._letzte_frage = ""
        self._uebergabe_verlauf: list[agent_uebergabe.Schritt] = []
        self._uebergabe_dokumente: list[str] = []

        # Phase 3 (Issue #166/#167): kompakt = schmale linke Spalte des
        # Vorschau-Reiters (Quellen unter dem Verlauf, Schnellfragen als Menue)
        self.kompakt = bool(kompakt)

        self._build_ui()
        self.refresh_llm_status()

    # ------------------------------------------------------------------ #
    # UI-Aufbau                                                          #
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        """Baut das Layout gemaess ARCHITECTURE.md Abschnitt 8 auf."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        # Banner (oben, standardmaessig versteckt)
        self.banner = QLabel(_BANNER_TEXT)
        self.banner.setWordWrap(True)
        stil(self.banner,
            "background-color: $gelb_flaeche; color: $warnung_text; "
            "border: 1px solid $warnung_rand; border-radius: 6px; padding: 6px;"
        )
        self.banner.setVisible(False)
        layout.addWidget(self.banner)

        # Im Hauptreiter setzt ChatSeite diese Leiste direkt ueber die rechte Vorschau.
        # Bei separat verwendeter ChatView bleibt sie ueber dem Verlauf.
        self.angezeigt_leiste = QFrame()
        self.angezeigt_leiste.setObjectName("angezeigtLeiste")
        stil(self.angezeigt_leiste,
            "#angezeigtLeiste { background-color: $grau_f5; border-radius: 3px; }"
        )
        angezeigt_layout = QHBoxLayout(self.angezeigt_leiste)
        angezeigt_layout.setContentsMargins(6, 3, 3, 3)
        angezeigt_layout.setSpacing(4)
        self.angezeigt_label = QLabel()
        self.angezeigt_label.setTextFormat(Qt.TextFormat.PlainText)
        self.angezeigt_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        # Lange Pfade werden abgeschnitten statt die Spalte zu verbreitern (Tooltip: ganzer Pfad)
        self.angezeigt_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        stil(self.angezeigt_label, "font-size: 11px; color: $grau_55;")
        angezeigt_layout.addWidget(self.angezeigt_label, 1)
        from src.gui.pfad_aktionen import zeigen_text
        self.angezeigt_ordner_btn = QToolButton()
        self.angezeigt_ordner_btn.setText("📂")
        self.angezeigt_ordner_btn.setAutoRaise(True)
        self.angezeigt_ordner_btn.setToolTip(tr("Ordner des Dokuments öffnen"))
        self.angezeigt_ordner_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        ordner_menue = QMenu(self.angezeigt_ordner_btn)
        # Ordner links in "PDFs" oeffnen und die Datei auswaehlen (wie im Reiter Suche)
        ordner_menue.addAction(
            tr("📂 Im Ordner anzeigen"),
            lambda: self._angezeigt and self.im_ordner_anzeigen_requested.emit(self._angezeigt),
        )
        ordner_menue.addAction(zeigen_text(), self._angezeigt_im_ordner_zeigen)
        self.angezeigt_ordner_btn.setMenu(ordner_menue)
        angezeigt_layout.addWidget(self.angezeigt_ordner_btn)
        self._angezeigt: Optional[Path] = None
        self.angezeigt_leiste.setVisible(False)
        layout.addWidget(self.angezeigt_leiste)

        # Split: links Verlauf, rechts Quellen - in der schmalen linken Spalte
        # des Vorschau-Reiters (kompakt, Phase 3) Verlauf oben, Quellen darunter
        self.split = QSplitter(Qt.Orientation.Vertical if self.kompakt else Qt.Orientation.Horizontal)
        layout.addWidget(self.split, 1)

        # Linke Seite: Nachrichten-Historie in einer QScrollArea
        self.history_scroll = QScrollArea()
        self.history_scroll.setWidgetResizable(True)
        self.history_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._history_container = QWidget()
        self.history_layout = QVBoxLayout(self._history_container)
        self.history_layout.setContentsMargins(4, 4, 4, 4)
        self.history_layout.setSpacing(8)
        self.history_layout.addStretch(1)  # Bubbles oben halten
        self.history_scroll.setWidget(self._history_container)
        self._scroll_ausstehend = False
        self.history_scroll.verticalScrollBar().rangeChanged.connect(self._on_history_range_changed)
        self.split.addWidget(self.history_scroll)

        # Rechte Seite: Quellen-Panel (collapsible -> startet sichtbar)
        self.sources_panel = QWidget()
        sources_layout = QVBoxLayout(self.sources_panel)
        sources_layout.setContentsMargins(2, 2, 2, 2)
        sources_layout.setSpacing(4)

        sources_header = QHBoxLayout()
        self.sources_title = QLabel(tr("Quellen"))
        self.sources_title.setStyleSheet("font-weight: bold;")
        self.toggle_sources_btn = QPushButton("▸")
        self.toggle_sources_btn.setFixedWidth(28)
        self.toggle_sources_btn.setToolTip(tr("Quellen-Panel ein-/ausblenden"))
        self.toggle_sources_btn.clicked.connect(self._toggle_sources)
        sources_header.addWidget(self.sources_title)
        sources_header.addStretch(1)
        if self.kompakt:
            self.alle_quellen = QPushButton(tr("Alle markieren"))
            self.alle_quellen.clicked.connect(self._alle_quellen)
            sources_header.addWidget(self.alle_quellen)
            self.quellen_aktion = QPushButton(tr("PDFs verschieben…"))
            self.quellen_aktion.setEnabled(False)
            self.quellen_aktion.clicked.connect(self._markierte_verschieben)
            sources_header.addWidget(self.quellen_aktion)
        sources_header.addWidget(self.toggle_sources_btn)
        sources_layout.addLayout(sources_header)

        self.sources_list = QListWidget()
        self.sources_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        if self.kompakt:
            self.sources_list.itemSelectionChanged.connect(
                lambda: self.quellen_aktion.setEnabled(bool(self.sources_list.selectedItems()))
            )
        self.sources_list.itemClicked.connect(self._on_source_clicked)
        self.sources_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.sources_list.customContextMenuRequested.connect(self._quellen_menue_zeigen)
        sources_layout.addWidget(self.sources_list, 1)

        self.split.addWidget(self.sources_panel)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 1)
        self.split.setSizes([600, 250])
        if self.kompakt:
            # Quellen eingeklappt starten; der Knopf klappt sie unter dem Verlauf auf
            self.sources_list.setVisible(False)
            self._quellen_hoehe_anpassen()

        # Bezug-Chip und Schnellfragen (Issue #148), nur mit Bezugsdokument sichtbar
        self.bezug_box = QWidget()
        bezug_layout = QVBoxLayout(self.bezug_box)
        bezug_layout.setContentsMargins(0, 0, 0, 0)
        bezug_layout.setSpacing(4)

        chip_row = QHBoxLayout()
        chip_row.setContentsMargins(0, 0, 0, 0)
        self.bezug_chip = QFrame()
        self.bezug_chip.setObjectName("bezugChip")
        stil(self.bezug_chip, _BEZUG_CHIP_STYLE)
        chip_layout = QHBoxLayout(self.bezug_chip)
        chip_layout.setContentsMargins(8, 2, 2, 2)
        chip_layout.setSpacing(4)
        self.bezug_label = QLabel()
        self.bezug_label.setTextFormat(Qt.TextFormat.PlainText)
        chip_layout.addWidget(self.bezug_label)
        self.bezug_entfernen_btn = QToolButton()
        self.bezug_entfernen_btn.setText("✕")
        self.bezug_entfernen_btn.setAutoRaise(True)
        self.bezug_entfernen_btn.setToolTip(tr("Bezug entfernen: Fragen gelten wieder der ganzen Sammlung"))
        self.bezug_entfernen_btn.clicked.connect(self._on_bezug_entfernen)
        chip_layout.addWidget(self.bezug_entfernen_btn)
        chip_row.addWidget(self.bezug_chip)
        chip_row.addStretch(1)
        bezug_layout.addLayout(chip_row)

        self.schnellfragen_btns: list[QPushButton] = []
        # Schmale Spalte (Phase 3): Dreieck zum Ein-/Ausklappen der Schnellfragen;
        # None = breiter Reiter. _schnellfragen_manuell: None = automatisch nach
        # der Hoehe (kleiner Monitor -> eingeklappt), sonst die Wahl des Nutzers.
        self.schnellfragen_toggle: Optional[QToolButton] = None
        self.schnellfragen_box: Optional[QWidget] = None
        self._schnellfragen_manuell: Optional[bool] = None
        if self.kompakt:
            self.schnellfragen_toggle = QToolButton()
            self.schnellfragen_toggle.setCheckable(True)
            self.schnellfragen_toggle.setAutoRaise(True)
            self.schnellfragen_toggle.setToolTip(tr("Schnellfragen ein-/ausklappen"))
            stil(self.schnellfragen_toggle, "QToolButton { color: $grau_55; padding: 2px 4px; }")
            self.schnellfragen_toggle.toggled.connect(self._on_schnellfragen_toggle)
            bezug_layout.addWidget(self.schnellfragen_toggle, 0, Qt.AlignmentFlag.AlignLeft)
            self.schnellfragen_box = QWidget()
            self._schnellfragen_layout = QVBoxLayout(self.schnellfragen_box)
            self._schnellfragen_layout.setContentsMargins(0, 0, 0, 0)
            self._schnellfragen_layout.setSpacing(2)
            bezug_layout.addWidget(self.schnellfragen_box)
            self._schnellfragen_bauen()
            self._schnellfragen_zeigen(True)
        else:
            self._schnellfragen_layout = QGridLayout()
            self._schnellfragen_layout.setContentsMargins(0, 0, 0, 0)
            self._schnellfragen_layout.setHorizontalSpacing(4)
            self._schnellfragen_layout.setVerticalSpacing(4)
            self._schnellfragen_bauen()
            bezug_layout.addLayout(self._schnellfragen_layout)
        self.bezug_box.setVisible(False)
        layout.addWidget(self.bezug_box)

        # „Frage zum Programm“ (Issue #365): Zeile über dem Eingabefeld, solange die Antworten
        # aus dem Handbuch kommen statt aus den Dokumenten; ✕ stellt wieder um
        self.handbuch_leiste = QFrame()
        self.handbuch_leiste.setObjectName("bezugChip")
        stil(self.handbuch_leiste, _BEZUG_CHIP_STYLE)
        handbuch_layout = QHBoxLayout(self.handbuch_leiste)
        handbuch_layout.setContentsMargins(8, 2, 2, 2)
        handbuch_layout.setSpacing(4)
        self.handbuch_label = QLabel(tr("Frage zum Programm: Die Antwort kommt aus dem Handbuch."))
        self.handbuch_label.setWordWrap(True)
        handbuch_layout.addWidget(self.handbuch_label, 1)
        self.handbuch_beenden_btn = QToolButton()
        self.handbuch_beenden_btn.setText("✕")
        self.handbuch_beenden_btn.setAutoRaise(True)
        self.handbuch_beenden_btn.setToolTip(tr("Beenden: Fragen gelten wieder den eigenen Dokumenten"))
        self.handbuch_beenden_btn.clicked.connect(lambda: self.set_handbuch_modus(False))
        handbuch_layout.addWidget(self.handbuch_beenden_btn)
        self.handbuch_leiste.setVisible(False)
        layout.addWidget(self.handbuch_leiste)

        # Untere Zeile: Eingabe + Buttons
        input_row = QHBoxLayout()
        self.input_edit = _ChatInput()
        self.input_edit.setPlaceholderText(
            tr("Frage eingeben…  (Return = senden, Shift+Return = neue Zeile)")
        )
        self.input_edit.setMaximumHeight(80)
        self.input_edit.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.input_edit.submit.connect(self._on_send)
        input_row.addWidget(self.input_edit, 1)

        button_col = QVBoxLayout()
        self.send_btn = QPushButton(tr("Senden"))
        self.send_btn.clicked.connect(self._on_send)
        self.reset_btn = QPushButton(tr("Zurücksetzen"))
        self.reset_btn.clicked.connect(self._on_reset)
        button_col.addWidget(self.send_btn)
        self.direkt_btn = QPushButton()
        self.direkt_btn.clicked.connect(self._direkt_uebergeben)
        self.input_edit.textChanged.connect(self._direkt_status)
        self._direkt_status()
        button_col.addWidget(self.direkt_btn)
        button_col.addWidget(self.reset_btn)
        input_row.addLayout(button_col)
        layout.addLayout(input_row)

        # Status-Zeile
        self.status_label = QLabel("")
        stil(self.status_label, "color: $grau_66;")
        layout.addWidget(self.status_label)

    # ------------------------------------------------------------------ #
    # Bubbles & Rendering                                                #
    # ------------------------------------------------------------------ #

    def _add_bubble(self, text: str, role: str, citations=None) -> QWidget:
        """Fuegt eine Nachrichten-Bubble in die Historie ein.

        Args:
            text: Anzuzeigender Text.
            role: ``"user"`` (rechts, blau), ``"assistant"`` (links,
                grau), ``"error"`` (links, rot) oder ``"system"``
                (zentriert, grau).
            citations: Optionale Liste von :class:`Citation`. Sind sie
                gesetzt, werden ``[N]``-Marker im Text in klickbare
                Links umgewandelt (assistant-Rolle).

        Returns:
            Das erzeugte Bubble-QLabel.
        """
        bubble = QLabel()
        bubble.setWordWrap(True)
        # Der Text ist immer HTML-maskiert; ohne RichText zeigt QLabel Entities
        # wie &quot; woertlich, sobald kein Tag im Text steht (Live-Test)
        bubble.setTextFormat(Qt.TextFormat.RichText)
        bubble.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextBrowserInteraction
        )
        stil(bubble,
            _BUBBLE_STYLES.get(role, _BUBBLE_STYLES["system"])
        )
        self._bubble_breite(bubble)

        if role == "assistant":
            # Issue #199: KI-Antworten sind Markdown; user/system/error bleiben Text
            bubble.setText(_markdown_zu_html(text, citations or ()))
        if citations:
            if role != "assistant":
                bubble.setText(self._render_citations(text, citations))
            # Phase 3 (Issue #25): Mapping index -> {"file_path", "pdf_id"}.
            # Aelterer Aufrufer (nur file_path als String) wird in
            # ``_on_citation_link`` defensiv gehandhabt.
            cite_map = {
                str(c.index): {
                    "file_path": c.file_path,
                    "pdf_id": getattr(c, "pdf_id", "") or "",
                }
                for c in citations
            }
            bubble.linkActivated.connect(
                lambda href, m=cite_map: self._on_citation_link(href, m)
            )
        elif role != "assistant":
            bubble.setText(escape(text).replace("\n", "<br>"))

        # Ausrichtung ueber eine Zeile mit Stretch
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        if role == "user":
            # Issue #350: rechts, waechst bis zur Textbreite, hoechstens ~5/6 der Spalte
            self._bis_zur_textbreite(bubble)
            row.addStretch(1)
            row.addWidget(bubble, 5)
        elif role == "system":
            row.addStretch(1)
            row.addWidget(bubble)
            row.addStretch(1)
        else:  # assistant, error -> links, ganze Breite der Spalte (Issue #350)
            row.addWidget(bubble, 1)

        wrapper = QWidget()
        wrapper.setLayout(row)
        # Vor dem abschliessenden Stretch einfuegen
        self.history_layout.insertWidget(
            self.history_layout.count() - 1, wrapper
        )
        self._scroll_to_bottom()
        return bubble

    def _render_citations(self, text: str, citations) -> str:
        """Wandelt ``[N]``-Marker in klickbare HTML-Links um."""
        valid_indices = {str(c.index) for c in citations if c.valid}
        escaped = escape(text)

        # Marker [N] ersetzen. Nur gueltige Indizes werden verlinkt.
        import re

        def repl(match):
            idx = match.group(1)
            if idx in valid_indices:
                return (
                    f'<a href="{idx}" style="text-decoration:none;'
                    f'color:{farbe("blau_text")};font-weight:bold;">{match.group(0)}</a>'
                )
            return match.group(0)

        # ``[7]`` wie ``[D7]`` (Issue #166/#167: Modelle zitieren die D-Nummern)
        rendered = re.sub(r"\[[Dd]?(\d+)\]", repl, escaped)
        return rendered.replace("\n", "<br>")

    def _scroll_to_bottom(self) -> None:
        """Scrollt die Historie ans Ende - auch dann, wenn das Layout erst noch waechst.

        Direkt nach dem Einfuegen einer Bubble kennt die Scrollleiste die neue
        Hoehe noch nicht (``maximum()`` ist alt). Deshalb wird nach dem naechsten
        Ereignisdurchlauf gescrollt und zusaetzlich kurz auf ``rangeChanged``
        reagiert, bis der Umbruch der Texte gerechnet ist (Live-Test: die
        Antwort stand sonst unterhalb des sichtbaren Bereichs).
        """
        self._scroll_ausstehend = True
        bar = self.history_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        QTimer.singleShot(0, self._scroll_jetzt)
        QTimer.singleShot(400, self._scroll_abschliessen)

    def _scroll_jetzt(self) -> None:
        bar = self.history_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _scroll_abschliessen(self) -> None:
        self._scroll_jetzt()
        self._scroll_ausstehend = False

    def _on_history_range_changed(self, _min: int, _max: int) -> None:
        """Die Historie ist gewachsen: ans Ende, solange ein Scrollen aussteht."""
        if getattr(self, "_scroll_ausstehend", False):
            self._scroll_jetzt()

    # ------------------------------------------------------------------ #
    # Senden / Worker-Lifecycle                                          #
    # ------------------------------------------------------------------ #

    def _on_send(self) -> None:
        """Startet einen RAG-Aufruf fuer die eingegebene Frage."""
        # Laeuft bereits ein Aufruf? Dann fungiert der Button als Abbrechen.
        if self._chat_thread is not None:
            self._cancel_current()
            return

        question = self.input_edit.toPlainText().strip()
        if not question:
            return
        self._request_started = time.monotonic()
        self.input_edit.letzte_frage = question
        self.input_edit.clear()

        self._add_bubble(question, "user")

        handbuch = self._handbuch_modus
        self._laufend_handbuch = handbuch
        if handbuch:
            self._handbuch_frage = question
            # Issue #365: eigener Controller je Frage (kein Verlauf), der Dokumenten-Chat
            # behält seinen Controller und seinen Gesprächsverlauf
            controller = self._handbuch_controller_bauen()
        else:
            # RAGController lazy erzeugen (llm_provider kann sich aendern)
            if self._controller is None:
                self._controller = self._controller_bauen()
            controller = self._controller
            self._letzte_frage = question

        # UI in den Lade-Zustand versetzen.
        # Busy: Cancel-Button enabled (Label "Abbrechen"), Senden-Logik
        # deaktiviert (input_edit disabled, reset disabled). Der
        # send_btn bleibt klickbar, loest dann aber ``_cancel_current`` aus.
        self.input_edit.setEnabled(False)
        self.send_btn.setEnabled(True)
        self.send_btn.setText(tr("Abbrechen"))
        self.reset_btn.setEnabled(False)
        self._status_base = tr("Suche läuft…")
        self._tick_status()
        self._status_timer.start()

        self._schnellfragen_freigeben(False)

        # Thread + Worker aufsetzen (moveToThread-Pattern)
        self._chat_thread = QThread()
        self._chat_worker = ChatWorker(
            controller, question, bezug=None if handbuch else self._bezug_fuer_frage()
        )
        self._chat_worker.messung.start = self._request_started
        self._chat_worker.moveToThread(self._chat_thread)

        self._chat_thread.started.connect(self._chat_worker.run)
        self._chat_worker.progress.connect(self._on_worker_progress)
        self._chat_worker.finished.connect(self._on_worker_finished)
        self._chat_worker.failed.connect(self._on_worker_failed)

        self._direkt_status()
        self._chat_thread.start()

    def _on_worker_progress(self, message: str) -> None:
        """Aktualisiert die Status-Zeile waehrend des Aufrufs.

        Meldungen eines abgebrochenen Workers (er laeuft bis zum Ende seines
        Schritts weiter) werden ignoriert, wie bei ``finished``/``failed``.
        """
        sender = self.sender()  # None bei direktem Aufruf (Tests), sonst der Worker
        if sender is not None and sender is not self._chat_worker:
            return
        self._status_base = message
        self._tick_status()

    def _tick_status(self) -> None:
        """Statuszeile mit laufender Uhr und Schaetzung (Issue #68)."""
        if self._request_started is None:
            return
        from src.core.llm_activity import KIND_CHAT, format_elapsed, get_llm_activity
        elapsed = time.monotonic() - self._request_started
        text = tr("{schritt} seit {zeit}").format(schritt=self._status_base, zeit=format_elapsed(elapsed))
        # Issue #343: beim ersten Aufruf eines lokalen Modells der Lade-Hinweis
        estimate = get_llm_activity().schaetzung_text(KIND_CHAT)
        if estimate:
            text += f" · {estimate}"
        self.status_label.setText(text)

    def _on_worker_finished(self, response) -> None:
        """Rendert die Antwort und raeumt den Thread auf."""
        # Signal-Safety (M3-Hardening): Wenn der Sender nicht mehr der
        # aktuelle Worker ist, wurde der Aufruf bereits abgebrochen.
        # Das Signal ist dann stale und darf das Rendering nicht
        # ueberschreiben.
        if self._chat_worker is None or self.sender() is not self._chat_worker:
            return
        messung = self._chat_worker.messung
        self._teardown_thread()
        self._reset_input_state()
        self._zeige_antwort(response)
        self._laufzeit_anzeigen(messung.bilanz())

    def _laufzeit_anzeigen(self, werte, status=""):
        from src.gui.chat_laufzeit import LaufzeitZeile

        zeile = LaufzeitZeile(werte, status)
        self.history_layout.insertWidget(self.history_layout.count() - 1, zeile)
        self._scroll_to_bottom()

    def _zeige_antwort(self, response) -> None:
        """Rendert eine ``RAGResponse``: Arbeitsschritte, Antwort-Bubble(s), Quellen.

        Issue #166/#167: Die Werkzeugaufrufe des Modells (``response.schritte``)
        stehen VOR der Antwort - in der Reihenfolge des Gespraechs. Auch bei
        "Abgebrochen." oder einem Werkzeugfehler (``werkzeuge_benutzt`` ohne
        ``used_llm``) werden die bis dahin gelaufenen Schritte gezeigt.
        """
        schritte = list(getattr(response, "schritte", None) or [])
        if schritte:
            self._add_schritte(schritte)

        # Issue #356: Ist die KI unterwegs gescheitert (z.B. lokales Modell
        # abgestuerzt), steht der Grund als eigene, vollstaendige Zeile im Verlauf
        ki_hinweis = (getattr(response, "ki_hinweis", "") or "").strip()
        if ki_hinweis:
            zeile = self._add_bubble(f"⚠ {ki_hinweis}", "error")
            zeile.setProperty("ki_hinweis", True)
            roh = (getattr(response, "ki_fehler_roh", "") or "").strip()
            if roh:
                zeile.setToolTip(tr("Meldung des Anbieters:\n{roh}").format(roh=roh))

        if isinstance(response, HandbuchAntwort):
            self._zeige_handbuch_antwort(response)
            text = response.answer_text
            if not response.used_llm and response.stellen:
                text = response.stellen[0].text
            self._fortfuehren_knopf([agent_uebergabe.Schritt(self._handbuch_frage, text)], [])
            return

        if getattr(response, "lokal_berechnet", False):
            self._add_bubble(response.answer_text, "assistant", citations=response.citations)
        elif getattr(response, "used_llm", False):
            self._add_bubble(
                response.answer_text,
                "assistant",
                citations=response.citations,
            )
            if getattr(response, "ohne_suche", False):
                self._add_bubble(
                    tr("Diese Antwort ist ohne eigene Suche der KI in den Dokumenten entstanden; "
                       "sie stützt sich nur auf die vorab gefundenen Treffer."),
                    "system",
                ).setProperty("ohne_suche", True)
            self._zeige_vorschlaege(response)
            self._beste_quelle_melden(response)
            if getattr(response, "has_hallucinated_citations", False):
                self._add_bubble(
                    tr("⚠ Einige Quellenangaben konnten nicht verifiziert "
                    "werden."),
                    "system",
                )
        elif getattr(response, "werkzeuge_benutzt", False):
            # Werkzeug-Weg ohne Endantwort: Abbruch (System-Bubble) oder
            # "Werkzeugaufruf fehlgeschlagen: ..." (Fehler-Bubble). Kein
            # Offline-Hinweis - ein LLM war ja da.
            text = (getattr(response, "answer_text", "") or "").strip()
            if text == ABGEBROCHEN_TEXT:
                self._add_bubble(text, "system")
            else:
                self._add_bubble(text or tr("Keine Antwort erhalten."), "error")
        else:
            # Offline-Modus: Treffer-Liste als klickbare Bubbles rendern
            docs = response.retrieved_docs or []
            hinweis = getattr(response, "hinweis", "") or ""
            if hinweis:
                # z.B. Vorschlag der Sortierlogik zum Bezugsdokument (Issue #148)
                self._add_bubble(hinweis, "system")
            if not docs:
                self._add_bubble(
                    tr("Keine passenden Dokumente gefunden."), "system"
                )
            else:
                self._add_bubble(
                    tr("Kein LLM verfügbar – hier sind die passenden "
                    "Dokument-Treffer:"),
                    "system",
                )
                for doc in docs:
                    self._add_doc_bubble(doc)

        self._uebergabe_anbieten(response)
        self._populate_sources(response.retrieved_docs or [])

    # ------------------------------------------------------------------ #
    # Frage zum Programm (Issue #365)                                    #
    # ------------------------------------------------------------------ #

    @property
    def handbuch_modus(self) -> bool:
        """True, solange Fragen aus dem Handbuch beantwortet werden."""
        return self._handbuch_modus

    def set_handbuch_modus(self, an: bool) -> None:
        """„Frage zum Programm“ ein- oder ausschalten; gilt ab der nächsten Frage.

        Eingeschaltet tritt das Bezugsdokument zurück (Chip und Schnellfragen sind
        ausgeblendet); nach dem Ausschalten gilt es wieder.
        """
        self._handbuch_modus = bool(an)
        self.handbuch_leiste.setVisible(self._handbuch_modus)
        self.bezug_box.setVisible(self._bezug is not None and not self._handbuch_modus)
        self.input_edit.setPlaceholderText(
            tr("Frage zum Programm eingeben…  (Return = senden, Shift+Return = neue Zeile)")
            if self._handbuch_modus
            else tr("Frage eingeben…  (Return = senden, Shift+Return = neue Zeile)")
        )
        self.input_edit.setFocus()

    def _handbuch_controller_bauen(self) -> HandbuchController:
        return HandbuchController(self._llm_provider_fuer_chat(), self.chat_config)

    def _zeige_handbuch_antwort(self, antwort) -> None:
        """Antwort auf eine Frage zum Programm: Text, darunter die Stellen im Handbuch als Links.

        Mit KI steht ihre Antwort da (``[N]`` springt ins Handbuch), ohne KI die am besten
        passende Stelle des Handbuchs als Text.
        """
        stellen = list(antwort.stellen or [])
        # Die Quellenliste gehört zu den Dokumenten; eine alte Liste würde hier irreführen
        self._populate_sources([])
        if not stellen:
            self._add_handbuch_bubble(
                tr("Dazu steht nichts im Handbuch. Bitte anders fragen oder im Handbuch nachsehen:")
                + f' <a href="handbuch:">{escape(tr("Handbuch öffnen"))}</a>',
                "system",
                stellen,
            )
            self._einstellung_anbieten("")
            return

        zitate = [SimpleNamespace(index=n, valid=True) for n in range(1, len(stellen) + 1)]
        if antwort.used_llm:
            html = _markdown_zu_html(antwort.answer_text, zitate)
        else:
            erste = stellen[0]
            kopf = tr("Die passende Stelle im Handbuch:")
            html = (
                f"<p>{escape(kopf)}</p>"
                + _markdown_zu_html(f"**{erste.titel}**\n\n{erste.text}", ())
            )
        self._add_handbuch_bubble(html, "assistant", stellen).setProperty("handbuch_antwort", True)

        # Quelle: Kapitel und Abschnitt, als Link an die Stelle im Handbuch
        zeilen = [
            f'<a href="{n}" style="color:{farbe("blau_text")};">'
            + escape(f"[{n}] {s.titel}" if antwort.used_llm else s.titel)
            + "</a>"
            for n, s in enumerate(stellen, start=1)
        ]
        self._add_handbuch_bubble(
            escape(tr("Im Handbuch:")) + "<br>" + "<br>".join(zeilen), "system", stellen
        ).setProperty("handbuch_quellen", True)
        if antwort.used_llm:
            quelle = [antwort.answer_text] + [s.titel for s in stellen]
        else:
            quelle = [stellen[0].titel, stellen[0].text]
        self._einstellung_anbieten("\n".join(quelle))

    def _einstellung_anbieten(self, quelle: str) -> None:
        """Verweis „In den Einstellungen zeigen: …“ unter der Antwort (Issue #336).

        Nur wenn die Frage nach einer Einstellung fragt oder die Antwort auf die Stelle in den
        Einstellungen verweist, und nur wenn dort eine passende Gruppe oder ein Feld steht.
        """
        frage = self._handbuch_frage
        if self.einstellungs_orte is None or not koennte_einstellung_sein(frage, quelle):
            return
        try:
            fund = einstellung_finden(frage, self.einstellungs_orte() or [], quelle)
        except Exception:  # noqa: BLE001 - der Verweis ist Zugabe, die Antwort steht schon da
            return
        if fund is None:
            return
        html = (
            escape(tr("In den Einstellungen zeigen:"))
            + f' <a href="einstellung:" style="color:{farbe("blau_text")};">{escape(fund.pfad)}</a>'
        )
        bubble = self._add_bubble("", "system")
        bubble.setText(html)
        bubble.setToolTip(tr("Öffnet die Einstellungen und markiert die Stelle rot"))
        bubble.setProperty("einstellung_zeigen", True)
        bubble.linkActivated.connect(
            lambda _href, f=fund: self.einstellung_requested.emit(f.reiter, f.gruppe, f.feld)
        )

    def _add_handbuch_bubble(self, html: str, role: str, stellen) -> QLabel:
        """Blase mit fertigem HTML; Links (``N`` = Nummer der Stelle) öffnen das Handbuch dort."""
        bubble = self._add_bubble("", role)
        bubble.setText(html)
        bubble.linkActivated.connect(lambda href, s=list(stellen): self._on_handbuch_link(href, s))
        return bubble

    def _on_handbuch_link(self, href: str, stellen) -> None:
        if href.isdigit() and 1 <= int(href) <= len(stellen):
            stelle = stellen[int(href) - 1]
            self.handbuch_requested.emit(str(stelle.datei), stelle.abschnitt)
        else:
            self.handbuch_requested.emit("", "")

    # ------------------------------------------------------------------ #
    # Arbeitsschritte der Werkzeug-Schleife (Issue #166/#167)            #
    # ------------------------------------------------------------------ #

    def _add_schritte(self, schritte) -> QWidget:
        """Block "🔧 Arbeitsschritte (n)" mit einer Zeile je Werkzeugaufruf.

        Der Knopf ist checkable (Pfeil ▾ = aufgeklappt, ▸ = zugeklappt) und
        blendet die Schritt-Bubbles aus und ein; Standard: sichtbar.

        Args:
            schritte: Liste von :class:`~src.rag.werkzeuge.Schritt` (oder
                Objekten mit ``werkzeug``, ``zusammenfassung``, ``fehler``).

        Returns:
            Das Wrapper-Widget in der Historie (Knopf + Schritt-Box).
        """
        schritte = list(schritte)
        wrapper = QWidget()
        aussen = QVBoxLayout(wrapper)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.setSpacing(2)

        knopf = QToolButton()
        knopf.setCheckable(True)
        knopf.setAutoRaise(True)
        knopf.setToolTip(tr("Werkzeugaufrufe der KI ein-/ausblenden"))
        knopf.setProperty("arbeitsschritte", True)
        stil(knopf, "QToolButton { color: $grau_55; padding: 2px 4px; }")
        aussen.addWidget(knopf, 0, Qt.AlignmentFlag.AlignLeft)

        box = QWidget()
        box.setProperty("schritte_box", True)
        box_layout = QVBoxLayout(box)
        box_layout.setContentsMargins(16, 0, 0, 0)
        box_layout.setSpacing(2)
        for schritt in schritte:
            zeile = QHBoxLayout()
            zeile.setContentsMargins(0, 0, 0, 0)
            # Issue #350: Schritt waechst bis zur Textbreite, bricht erst am Spaltenrand um
            zeile.addWidget(self._schritt_bubble(schritt), 1)
            zeile.addStretch(0)
            box_layout.addLayout(zeile)
        aussen.addWidget(box)

        anzahl = len(schritte)

        def umschalten(sichtbar: bool) -> None:
            box.setVisible(sichtbar)
            pfeil = "▾" if sichtbar else "▸"
            knopf.setText(tr("{pfeil} 🔧 Arbeitsschritte ({anzahl})").format(pfeil=pfeil, anzahl=anzahl))

        knopf.toggled.connect(umschalten)
        knopf.setChecked(True)
        umschalten(True)

        self.history_layout.insertWidget(
            self.history_layout.count() - 1, wrapper
        )
        self._scroll_to_bottom()
        return wrapper

    def _schritt_bubble(self, schritt) -> QLabel:
        """Kompakte System-Bubble fuer einen Schritt: Symbol + Zusammenfassung.

        Fehler-Schritte (``schritt.fehler`` gesetzt) erscheinen in der
        Fehlerfarbe; der Tooltip zeigt Werkzeug und Argumente.
        """
        werkzeug = str(getattr(schritt, "werkzeug", "") or "")
        fehler = str(getattr(schritt, "fehler", "") or "")
        text = str(getattr(schritt, "zusammenfassung", "") or "").strip()
        if not text:
            text = fehler or werkzeug or tr("Werkzeugaufruf")
        symbol = _WERKZEUG_SYMBOLE.get(werkzeug, _SCHRITT_SYMBOL_STANDARD)

        bubble = QLabel()
        bubble.setWordWrap(True)
        # Der Text ist immer HTML-maskiert; ohne RichText zeigt QLabel Entities
        # wie &quot; woertlich, sobald kein Tag im Text steht (Live-Test)
        bubble.setTextFormat(Qt.TextFormat.RichText)
        bubble.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        stil(bubble, _SCHRITT_STYLES["fehler" if fehler else "schritt"])
        self._bubble_breite(bubble)
        bubble.setText(f"{symbol} {escape(text)}")
        bubble.setProperty("schritt", True)
        bubble.setProperty("fehler", bool(fehler))
        bubble.setToolTip(_schritt_tooltip(werkzeug, getattr(schritt, "argumente", None), fehler))
        self._bis_zur_textbreite(bubble)
        return bubble

    def _add_doc_bubble(self, doc) -> None:
        """Rendert einen ``RetrievedDoc`` als klickbare Treffer-Bubble."""
        meta_parts = [
            p
            for p in (doc.kategorie, doc.steuerjahr, doc.betrag)
            if p
        ]
        meta = " | ".join(meta_parts)
        header = f"📄 {escape(doc.filename)}"
        if meta:
            header += f" — {escape(meta)}"
        snippet = escape((doc.text_snippet or "")[:300])

        html = (
            f'<a href="{escape(doc.file_path)}" '
            f'style="text-decoration:none;color:{farbe("blau_text")};font-weight:bold;">'
            f"{header}</a>"
        )
        if snippet:
            html += f'<br><span style="color:{farbe("grau_55")};">{snippet}</span>'

        bubble = QLabel()
        bubble.setWordWrap(True)
        # Der Text ist immer HTML-maskiert; ohne RichText zeigt QLabel Entities
        # wie &quot; woertlich, sobald kein Tag im Text steht (Live-Test)
        bubble.setTextFormat(Qt.TextFormat.RichText)
        bubble.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextBrowserInteraction
        )
        stil(bubble, _BUBBLE_STYLES["assistant"])
        self._bubble_breite(bubble)
        bubble.setText(html)
        bubble.linkActivated.connect(
            lambda href: self.open_pdf_requested.emit(href)
        )

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(bubble, 1)  # ganze Breite wie die Antwort (Issue #350)
        wrapper = QWidget()
        wrapper.setLayout(row)
        self.history_layout.insertWidget(
            self.history_layout.count() - 1, wrapper
        )
        self._scroll_to_bottom()

    def _on_worker_failed(self, error: str) -> None:
        """Zeigt eine Fehler-Bubble und raeumt den Thread auf."""
        # Signal-Safety (M3-Hardening): Stale-Signal-Schutz (siehe finished).
        if self._chat_worker is None or self.sender() is not self._chat_worker:
            return
        messung = self._chat_worker.messung
        self._teardown_thread()
        self._reset_input_state()
        self._add_bubble(tr("Fehler: {error}").format(error=error), "error")
        self._laufzeit_anzeigen(messung.bilanz(), tr("Fehler"))

    def _cancel_current(self) -> None:
        """Bricht den laufenden Aufruf ab (verwirft das Ergebnis).

        M3-Hardening:
        * send_btn wird sofort deaktiviert, damit kein Doppel-Klick
          einen zweiten Cancel-Vorgang startet.
        * Erst nach einem kurzen Cooldown (500ms) wird der Button
          wieder aktiviert, sodass der User Zeit hat, die Aktion
          visuell zu verarbeiten.

        Wichtig: Hier wird bewusst NICHT ``_reset_input_state`` gerufen,
        weil dieses den send_btn sofort wieder aktiviert und damit den
        Cooldown aushebelt. Stattdessen nur das noetige Mindest-Reset
        (input_edit freigeben, Status-Label setzen, Button-Text
        zuruecksetzen). Das Aktivieren des send_btn uebernimmt dann
        ``_re_enable_send_btn`` nach Ablauf des Cooldowns.
        """
        if self._chat_worker is not None:
            self._chat_worker.cancel()
            self._laufzeit_anzeigen(self._chat_worker.messung.bilanz(), tr("Abgebrochen"))
        self.status_label.setText(tr("Abgebrochen."))
        # Cancel-Button sofort deaktivieren (Cooldown startet)
        self.send_btn.setEnabled(False)
        # Minimal-Reset: input_edit freigeben, Button-Text zurueck,
        # reset_btn wieder aktivieren. send_btn bleibt disabled.
        self.input_edit.setEnabled(True)
        self.input_edit.setFocus()
        self.send_btn.setText(tr("Senden"))
        self.reset_btn.setEnabled(True)
        self._schnellfragen_freigeben(True)
        self._teardown_thread(abbruch=True)
        # Cooldown: nach 500ms den Button wieder aktivieren
        QTimer.singleShot(500, self._re_enable_send_btn)

    def _re_enable_send_btn(self) -> None:
        """Weckt den send_btn nach dem Cancel-Cooldown wieder auf."""
        self.send_btn.setEnabled(True)

    def _teardown_thread(self, abbruch: bool = False) -> None:
        """Stoppt den QThread und gibt die Referenzen frei."""
        self._status_timer.stop()
        self._request_started = None
        thread = self._chat_thread
        worker = self._chat_worker
        self._chat_thread = None
        self._chat_worker = None
        self._direkt_status()
        if abbruch and thread is not None and thread.isRunning():
            # Beim Wechsel nicht auf den HTTP-Aufruf warten. Vor quit verbinden,
            # damit auch ein sofortiges Ende die Referenzen wieder freigibt.
            self._alte_threads.append((thread, worker))
            thread.finished.connect(
                lambda: self._alten_thread_freigeben(thread, worker),
                Qt.ConnectionType.QueuedConnection,
            )
            thread.quit()
            return
        if thread is not None:
            thread.quit()
            if not thread.wait(2000):
                # Der Worker steckt noch in einem Modell- oder Werkzeugaufruf
                # (Abbrechen waehrend eines langen Schritts, Issue #166/#167):
                # deleteLater auf einem laufenden QThread beendet das Programm
                # (qFatal). Thread und Worker bleiben referenziert und werden
                # erst freigegeben, wenn der Thread wirklich zu Ende ist.
                self._alte_threads.append((thread, worker))
                thread.finished.connect(
                    lambda t=thread, w=worker: self._alten_thread_freigeben(t, w)
                )
                return
            thread.deleteLater()
        if worker is not None:
            worker.deleteLater()

    def _alten_thread_freigeben(self, thread, worker) -> None:
        """Ein nach dem Abbruch weitergelaufener Thread ist fertig: jetzt freigeben."""
        self._alte_threads = [(t, w) for t, w in self._alte_threads if t is not thread]
        thread.deleteLater()
        if worker is not None:
            worker.deleteLater()

    def _reset_input_state(self) -> None:
        """Setzt Eingabe + Buttons in den Ruhezustand.

        M3-Hardening: ``input_edit`` wird immer reaktiviert (auch wenn
        ``_reset_input_state`` aus dem Cancel-Pfad aufgerufen wurde) und
        der send_btn wird aktiviert, damit der User sofort eine neue
        Frage stellen kann.
        """
        self.input_edit.setEnabled(True)
        self.send_btn.setEnabled(True)
        self.send_btn.setText(tr("Senden"))
        self.reset_btn.setEnabled(True)
        self._schnellfragen_freigeben(True)
        self.status_label.setText("")
        self.input_edit.setFocus()

    # ------------------------------------------------------------------ #
    # Bezugsdokument (Issue #148)                                        #
    # ------------------------------------------------------------------ #

    @property
    def bezug(self) -> Optional[Path]:
        """Das aktuelle Bezugsdokument (oder None)."""
        return self._bezug

    def set_bezug(self, path) -> None:
        """Setzt das Bezugsdokument; ``None`` entfernt Chip und Schnellfragen.

        Der Bezug gilt fuer alle folgenden Fragen, bis ✕ geklickt oder beim
        naechsten Wechsel in den Chat ein anderes PDF uebergeben wird.
        """
        self._bezug = Path(path) if path else None
        if self._bezug is None:
            self.bezug_label.clear()
            self.bezug_chip.setToolTip("")
            self.bezug_box.setVisible(False)
            return
        self.bezug_label.setText(tr("Bezug: {name}").format(name=self._bezug.name))
        self.bezug_chip.setToolTip(
            tr(
                "{bezug}\nFragen beziehen sich auf dieses PDF; ähnliche Dokumente kommen aus "
                "der Sammlung dazu."
            ).format(bezug=self._bezug)
        )
        # Bei „Frage zum Programm“ (Issue #365) bleibt der Bezug gemerkt, aber ausgeblendet
        self.bezug_box.setVisible(not self._handbuch_modus)

    @property
    def angezeigt(self) -> Optional[Path]:
        """Das Dokument, das die Vorschau in der Mitte gerade zeigt (oder None)."""
        return self._angezeigt

    def set_angezeigt(self, path) -> None:
        """Leiste oben: Name und Ordner des Dokuments in der Vorschau; None blendet sie aus."""
        self._angezeigt = Path(path) if path else None
        if self._angezeigt is None:
            self.angezeigt_label.clear()
            self.angezeigt_leiste.setToolTip("")
            self.angezeigt_leiste.setVisible(False)
            return
        self.angezeigt_label.setText(
            tr("In der Vorschau: {name}").format(name=self._angezeigt.name)
            + "\n" + tr("Ordner: {ordner}").format(ordner=self._angezeigt.parent)
        )
        self.angezeigt_leiste.setToolTip(str(self._angezeigt))
        self.angezeigt_leiste.setVisible(True)

    def _angezeigt_im_ordner_zeigen(self) -> None:
        if self._angezeigt is not None:
            from src.gui.pfad_aktionen import im_dateimanager_zeigen
            im_dateimanager_zeigen(self._angezeigt)

    def _on_bezug_entfernen(self) -> None:
        """✕ am Chip: Fragen gelten wieder der ganzen Sammlung."""
        self.set_bezug(None)
        self.input_edit.setFocus()

    def _on_schnellfrage(self) -> None:
        """Schnellfrage-Knopf: Frage eintragen und sofort senden."""
        btn = self.sender()
        frage = btn.property("frage") if btn is not None else None
        self._on_schnellfrage_text(frage)

    def _on_schnellfrage_text(self, frage) -> None:
        """Schnellfrage (Knopf oder Menueeintrag) eintragen und sofort senden."""
        if not frage or self._chat_thread is not None:
            return
        self.input_edit.setPlainText(str(frage))
        self._on_send()

    def frage_uebernehmen(self, frage: str, senden: bool = False) -> None:
        """Text aus dem Reiter „Suche“ ins Eingabefeld setzen, auf Wunsch gleich fragen (Issue #351).

        Laeuft noch eine Antwort, wird nur eingetragen; abgeschickt wird dann von Hand.
        """
        frage = (frage or "").strip()
        if frage:
            self.input_edit.setPlainText(frage)
        if senden and frage and self._chat_thread is None:
            self._on_send()
            return
        self.input_edit.setFocus()
        cursor = self.input_edit.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input_edit.setTextCursor(cursor)

    def _schnellfragen_freigeben(self, aktiv: bool) -> None:
        """Schnellfragen waehrend eines Aufrufs sperren."""
        for btn in self.schnellfragen_btns:
            btn.setEnabled(aktiv)

    def _schnellfragen_bauen(self) -> None:
        """Knoepfe aus den Schnellfragen der Konfiguration (Phase 3, Issue #166) neu aufbauen.

        Kompakt untereinander, im breiten Reiter als Raster mit zwei Spalten.
        Eigene Fragen kommen aus ``ChatConfig.schnellfragen``, sonst gelten die
        Standardfragen (:func:`~src.rag.bezug.schnellfragen_liste`).
        """
        for btn in self.schnellfragen_btns:
            self._schnellfragen_layout.removeWidget(btn)
            btn.deleteLater()
        self.schnellfragen_btns = []
        for i, frage in enumerate(schnellfragen_liste(self.chat_config)):
            btn = QPushButton(frage)
            btn.setProperty("frage", frage)
            btn.setToolTip(tr("Frage zum Bezugsdokument stellen"))
            btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            btn.clicked.connect(self._on_schnellfrage)
            if isinstance(self._schnellfragen_layout, QGridLayout):
                self._schnellfragen_layout.addWidget(btn, i // 2, i % 2)
            else:
                self._schnellfragen_layout.addWidget(btn)
            self.schnellfragen_btns.append(btn)

    def konfig_geaendert(self, chat_config) -> None:
        """Einstellungen gespeichert: neue ChatConfig uebernehmen (Schnellfragen, Werkzeuge, Modell).

        Baut die Schnellfragen neu und verwirft den Controller wie
        :meth:`provider_geaendert`, damit auch Werkzeug-Einstellungen und das
        Chat-Modell ab der naechsten Frage gelten.
        """
        if chat_config is not None:
            self.chat_config = chat_config
        self._schnellfragen_bauen()
        self.provider_geaendert()

    # Ab dieser Hoehe der Chat-Spalte bleiben die Schnellfragen von selbst
    # ausgeklappt (kompakt); darunter, etwa auf einem kleinen Monitor, klappen
    # sie ein, bis der Nutzer das Dreieck anklickt
    SCHNELLFRAGEN_MIN_HOEHE = 560

    def _on_schnellfragen_toggle(self, sichtbar: bool) -> None:
        """Dreieck geklickt: die Wahl des Nutzers gilt ab jetzt vor der Automatik."""
        self._schnellfragen_manuell = sichtbar
        self._schnellfragen_zeigen(sichtbar)

    def _schnellfragen_zeigen(self, sichtbar: bool) -> None:
        """Schnellfragen ein- oder ausklappen (nur kompakt); Dreieck und Haekchen nachziehen."""
        if self.schnellfragen_box is None or self.schnellfragen_toggle is None:
            return
        self.schnellfragen_box.setVisible(sichtbar)
        self.schnellfragen_toggle.setText(tr("{0}Schnellfragen").format('▾ ' if sichtbar else '▸ '))
        if self.schnellfragen_toggle.isChecked() != sichtbar:
            self.schnellfragen_toggle.blockSignals(True)
            self.schnellfragen_toggle.setChecked(sichtbar)
            self.schnellfragen_toggle.blockSignals(False)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt-API)
        super().resizeEvent(event)
        if self.kompakt and self.schnellfragen_box is not None and self._schnellfragen_manuell is None:
            self._schnellfragen_zeigen(event.size().height() >= self.SCHNELLFRAGEN_MIN_HOEHE)

    def _bubble_breite(self, bubble: QLabel) -> None:
        """Bubbles im breiten Reiter begrenzen; in der schmalen Spalte (kompakt) volle Breite."""
        if not self.kompakt:
            bubble.setMaximumWidth(720)

    @staticmethod
    def _bis_zur_textbreite(bubble: QLabel) -> None:
        """Bubble hoechstens so breit wie ihr Text in einer Zeile (Issue #350).

        Mit Stretch-Faktor waechst die Bubble so bis zur Textbreite und bricht
        erst am Rand der Spalte um; kurze Texte bleiben kleine Blasen. Ohne
        diese Grenze haelt QLabel mit Zeilenumbruch eine feste Schaetzbreite
        (rund 570 px) und laesst den Rest der Spalte leer. Nach ``setText``
        aufrufen.
        """
        bubble.ensurePolished()
        bubble.setWordWrap(False)
        breite = bubble.sizeHint().width() + 2  # Rundung: letztes Wort nicht umbrechen
        bubble.setWordWrap(True)
        bubble.setMaximumWidth(min(breite, bubble.maximumWidth()))

    # ------------------------------------------------------------------ #
    # Vorschlaege unter der Antwort (Phase 3, Baustein 2)                #
    # ------------------------------------------------------------------ #

    def _zeige_vorschlaege(self, response) -> None:
        """Knoepfe fuer die Vorschlaege einer Antwort; erst der Klick loest etwas aus.

        * Bezugsdokument verschieben (Phase 3): „📁 Nach <Ordner> verschieben“
          aus ``ordner_vorschlag`` - dem Verschiebe-Vorschlag des Modells oder
          dem Ordner der Belege. Dazu geht ``ordner_belegt`` ans Hauptfenster
          (Vorschlag im Detail-Panel). Nur mit Bezugsdokument.
        * Je weiterem Vorschlag aus ``response.vorschlaege`` ein Knopf:
          verschieben (anderes Dokument), „✏️ Umbenennen in <Name>“,
          „🏷️ Metadaten übernehmen: <Felder>“, je Termin „📅 In den Kalender:
          <Tag> <Titel>“ (Issue #540; Rechtsklick: „Speichern unter…“). Bei einem
          anderen Dokument als dem Bezug steht dessen Name davor.

        Tooltip: voller Pfad und Begruendung. Die Knoepfe tragen Art und
        Quelle als Property; :meth:`vorschlag_erledigt` sperrt sie danach.
        """
        knoepfe: list[QPushButton] = []
        ordner = str(getattr(response, "ordner_vorschlag", "") or "")
        if ordner and self._bezug is not None:
            anzeige = str(getattr(response, "ordner_anzeige", "") or "") or Path(ordner).name
            begruendung = str(getattr(response, "ordner_begruendung", "") or "")
            self.ordner_belegt.emit(ordner, begruendung)
            knopf = self._vorschlag_knopf(
                tr("📁 Nach {anzeige} verschieben").format(anzeige=anzeige), tr("{name} nach {ordner} verschieben").format(name=self._bezug.name, ordner=ordner),
                begruendung, art="verschieben", quelle=str(self._bezug),
            )
            knopf.setProperty("ordner_pfad", ordner)
            knoepfe.append(knopf)
        for vorschlag in list(getattr(response, "vorschlaege", None) or []):
            knopf = self._knopf_fuer_vorschlag(vorschlag, bezug_ordner=ordner)
            if knopf is not None:
                knoepfe.append(knopf)
        if not knoepfe:
            return
        spalte = QVBoxLayout()
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(4)
        for knopf in knoepfe:
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(knopf)
            row.addStretch(1)
            spalte.addLayout(row)
        wrapper = QWidget()
        wrapper.setProperty("vorschlaege", True)
        wrapper.setProperty("ordner_vorschlag", bool(ordner and self._bezug is not None))
        wrapper.setLayout(spalte)
        self.history_layout.insertWidget(self.history_layout.count() - 1, wrapper)
        self._scroll_to_bottom()

    # ------------------------------------------------------------------ #
    # Uebergabe an einen KI-Agenten (Issue #634)                         #
    # ------------------------------------------------------------------ #

    def _direkt_status(self) -> None:
        laeuft = self._chat_worker is not None
        self.direkt_btn.setText(tr("Abbrechen und wechseln …") if laeuft else tr("Direkt an andere KI …"))
        self.direkt_btn.setEnabled(laeuft or bool(self.input_edit.toPlainText().strip()))

    def _direkt_uebergeben(self) -> None:
        """Entwurf ohne Modellaufruf oder die gerade laufende Frage uebergeben."""
        worker = self._chat_worker
        if worker is not None:
            frage = worker.question
            handbuch = self._laufend_handbuch
            bezug = worker.bezug.pfad if worker.bezug else None
            self._cancel_current()
            self.input_edit.setPlainText(frage)
        else:
            frage = self.input_edit.toPlainText().strip()
            handbuch = self._handbuch_modus
            bezug = self._bezug
        if not frage:
            return
        # Fragen zum Programm sind vom privaten Dokumentverlauf getrennt.
        verlauf = [] if handbuch else self._uebergabe_verlauf.copy()
        pfade = [] if handbuch else self._uebergabe_dokumente.copy()
        if bezug and not handbuch:
            pfade.append(str(bezug))
        verlauf.append(agent_uebergabe.Schritt(frage, ""))
        self._uebergabe_kopieren(agent_uebergabe.uebergabe_prompt(verlauf, pfade))

    def _uebergabe_anbieten(self, response) -> None:
        """Merkt sich die Dokumentrunde und bietet die Uebergabe immer an."""
        antwort = str(getattr(response, "answer_text", "") or "")
        frage = self._letzte_frage
        self._uebergabe_verlauf.append(agent_uebergabe.Schritt(frage, antwort))
        pfade = [str(self._bezug)] if self._bezug is not None else []
        for zitat in list(getattr(response, "citations", None) or []):
            if getattr(zitat, "valid", False):
                pfade.append(self._resolve_file_path(getattr(zitat, "file_path", "") or "",
                                                     getattr(zitat, "pdf_id", "") or ""))
        for pfad in pfade:
            if pfad and pfad not in self._uebergabe_dokumente:
                self._uebergabe_dokumente.append(pfad)
        self._fortfuehren_knopf(self._uebergabe_verlauf, self._uebergabe_dokumente)

    def _fortfuehren_knopf(self, verlauf: list[agent_uebergabe.Schritt], pfade: list[str]) -> None:
        # Nur die Grenzen merken. Erst beim Klick den Text bis zu dieser Antwort bauen.
        runden, dokumente = len(verlauf), len(pfade)
        knopf = QPushButton(tr("↗ In anderer KI fortführen …"))
        stil(knopf,
             "QPushButton { background-color: $knopf_gruen; color: $weiss_schrift; "
             "font-weight: bold; padding: 7px 14px; border: 2px solid transparent; border-radius: 5px; }"
             "QPushButton:hover { background-color: $knopf_gruen_hover; }"
             "QPushButton:focus { border-color: $gruen_rand; }"
             "QPushButton:pressed { background-color: $knopf_gruen; border-color: $weiss_schrift; }")
        knopf.setProperty("agent_uebergabe", True)
        knopf.clicked.connect(lambda: self._uebergabe_kopieren(
            agent_uebergabe.uebergabe_prompt(verlauf[:runden], pfade[:dokumente])))
        self.history_layout.insertWidget(self.history_layout.count() - 1, knopf, 0, Qt.AlignmentFlag.AlignLeft)
        self._scroll_to_bottom()

    def uebergabe_knoepfe(self) -> list[QPushButton]:
        """Alle Uebergabeknoepfe im Verlauf (fuer Tests)."""
        return [k for i in range(self.history_layout.count())
                if (k := self.history_layout.itemAt(i).widget()) is not None and k.property("agent_uebergabe")]

    def _uebergabe_kopieren(self, prompt: str) -> None:
        from PyQt6.QtWidgets import QApplication
        from src.gui.agent_dialog import AgentDialog

        QApplication.clipboard().setText(prompt)
        self.status_label.setText(tr("Auftrag kopiert. Im KI-Agenten einfügen und abschicken."))
        dialog = AgentDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()

    def _ist_bezug(self, pfad) -> bool:
        from src.rag.bezug import gleicher_pfad
        return self._bezug is not None and gleicher_pfad(pfad, self._bezug)

    def _knopf_fuer_vorschlag(self, vorschlag, bezug_ordner: str = "") -> Optional[QPushButton]:
        """Knopf fuer einen :class:`~src.rag.werkzeug_kern.Vorschlag`; None fuer bereits gezeigte oder unbekannte."""
        from src.rag.bezug import gleicher_pfad

        art = str(getattr(vorschlag, "art", "") or "")
        quelle = str(getattr(vorschlag, "quelle", "") or "")
        if not quelle:
            return None
        begruendung = str(getattr(vorschlag, "begruendung", "") or "")
        ist_bezug = self._ist_bezug(quelle)
        datei = Path(quelle).name
        vor = "" if ist_bezug else f"{datei}: "
        if art == "verschieben":
            ziel = str(getattr(vorschlag, "ziel", "") or "")
            if not ziel or (ist_bezug and bezug_ordner and gleicher_pfad(ziel, bezug_ordner)):
                return None  # der Bezug-Knopf oben zeigt ihn schon
            anzeige = str(getattr(vorschlag, "anzeige", "") or "") or Path(ziel).name
            knopf = self._vorschlag_knopf(tr("📁 {vor}Nach {anzeige} verschieben").format(vor=vor, anzeige=anzeige), tr("{quelle} nach {ziel} verschieben").format(quelle=quelle, ziel=ziel),
                                          begruendung,
                                          art=art, quelle=quelle)
            knopf.setProperty("ordner_pfad", ziel)
            return knopf
        if art == "umbenennen":
            name = str(getattr(vorschlag, "name", "") or "")
            if not name:
                return None
            knopf = self._vorschlag_knopf(tr("✏️ {vor}Umbenennen in {name}").format(vor=vor, name=name), tr("{quelle} umbenennen in {name}").format(quelle=quelle, name=name),
                                          begruendung, art=art, quelle=quelle)
            knopf.setProperty("neuer_name", name)
            return knopf
        if art == "metadaten":
            felder = dict(getattr(vorschlag, "felder", None) or {})
            if not felder:
                return None
            felder_text = vorschlag.felder_text() if hasattr(vorschlag, "felder_text") else ", ".join(
                f"{k} {v}" for k, v in felder.items())
            knopf = self._vorschlag_knopf(tr("🏷️ {vor}Metadaten übernehmen: {felder_text}").format(vor=vor, felder_text=felder_text),
                                          tr("In {quelle} speichern:\n{felder_text}").format(quelle=quelle, felder_text=felder_text), begruendung,
                                          art=art, quelle=quelle)
            knopf.setProperty("felder", felder)
            return knopf
        if art == "termin":
            return self._termin_knopf(vorschlag, quelle, vor, begruendung)
        return None

    def _termin_knopf(self, vorschlag, quelle: str, vor: str, begruendung: str) -> Optional[QPushButton]:
        """Issue #540: „📅 In den Kalender: 31.12.2026 <Titel>“; Rechtsklick bietet „Speichern unter…“."""
        from src.core import fristen

        datum = str(getattr(vorschlag, "datum", "") or "")
        titel = str(getattr(vorschlag, "titel", "") or "")
        tag = fristen.als_datum(datum)
        if tag is None or not titel:
            return None
        errechnet = str(getattr(vorschlag, "errechnet", "") or "")
        tag_text = tag.strftime("%d.%m.%Y")
        was = tr("Termin am {tag} im Kalenderprogramm öffnen:\n{titel}").format(tag=tag_text, titel=titel)
        if errechnet:
            was += "\n" + tr("Errechnet aus: {quelle}").format(quelle=errechnet)
        knopf = self._vorschlag_knopf(tr("📅 {vor}In den Kalender: {tag} {titel}").format(
                                          vor=vor, tag=tag_text, titel=titel),
                                      was, begruendung, art="termin", quelle=quelle)
        # Die Angaben einzeln: nach Umbenennen/Verschieben zieht vorschlag_erledigt die Quelle nach
        knopf.setProperty("termin_angaben", {"datum": datum, "titel": titel, "begruendung": begruendung,
                                              "errechnet": errechnet})
        knopf.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        knopf.customContextMenuRequested.connect(lambda pos, k=knopf: self._termin_menue(k).exec(k.mapToGlobal(pos)))
        return knopf

    def _termin_menue(self, knopf: QPushButton) -> QMenu:
        """Rechtsklick auf einen Termin-Knopf: in den Kalender oder als .ics-Datei speichern."""
        menue = QMenu(knopf)
        termin = self.termin_aus_knopf(knopf)
        menue.addAction(tr("In den Kalender übernehmen"), lambda: self.termin_requested.emit(dict(termin)))
        menue.addAction(tr("Speichern unter…"), lambda: self.termin_speichern_requested.emit(dict(termin)))
        return menue

    @staticmethod
    def termin_aus_knopf(knopf: QPushButton) -> dict:
        """Angaben fuer den Kalendertermin eines Termin-Knopfs, mit dem aktuellen Pfad des Dokuments."""
        from src.core import fristen

        angaben = dict(knopf.property("termin_angaben") or {})
        return fristen.chat_termin(angaben.get("datum", ""), angaben.get("titel", ""),
                                   str(knopf.property("vorschlag_quelle") or ""),
                                   angaben.get("begruendung", ""), angaben.get("errechnet", ""))

    def _vorschlag_knopf(self, text: str, was: str, begruendung: str, *, art: str, quelle: str) -> QPushButton:
        kurz = text if len(text) <= _VORSCHLAG_TEXT_MAX else text[:_VORSCHLAG_TEXT_MAX - 1] + "…"
        knopf = QPushButton(kurz)
        knopf.setToolTip(was + (f"\n{begruendung}" if begruendung else ""))
        knopf.setStyleSheet("QPushButton { padding: 4px 10px; }")
        knopf.setProperty("vorschlag_art", art)
        knopf.setProperty("vorschlag_quelle", quelle)
        knopf.clicked.connect(lambda _checked=False, k=knopf: self._vorschlag_ausloesen(k))
        return knopf

    def _vorschlag_ausloesen(self, knopf: QPushButton) -> None:
        """Klick auf einen Vorschlag: das passende Signal mit den aktuellen Werten des Knopfs."""
        art = knopf.property("vorschlag_art")
        quelle = str(knopf.property("vorschlag_quelle") or "")
        if art == "verschieben":
            self.verschieben_requested.emit(str(knopf.property("ordner_pfad") or ""), quelle)
        elif art == "umbenennen":
            self.umbenennen_requested.emit(quelle, str(knopf.property("neuer_name") or ""))
        elif art == "metadaten":
            self.metadaten_requested.emit(quelle, dict(knopf.property("felder") or {}))
        elif art == "termin":
            self.termin_requested.emit(self.termin_aus_knopf(knopf))

    def vorschlag_knoepfe(self) -> list[QPushButton]:
        """Alle Vorschlags-Knoepfe im Verlauf (fuer MainWindow und Tests)."""
        return [k for k in self.findChildren(QPushButton) if k.property("vorschlag_art")]

    def vorschlag_erledigt(self, art: str, quelle: str, neuer_pfad: str = "") -> None:
        """Nach der Ausfuehrung: passende Knoepfe sperren; nach Umbenennen/Verschieben die Quelle nachziehen.

        Die anderen Vorschlaege fuer dieselbe Datei zeigen danach auf ``neuer_pfad``.
        """
        from src.rag.bezug import gleicher_pfad

        for knopf in self.vorschlag_knoepfe():
            if not gleicher_pfad(knopf.property("vorschlag_quelle"), quelle):
                continue
            if knopf.property("vorschlag_art") == art:
                knopf.setEnabled(False)
                if not knopf.text().startswith(_VORSCHLAG_ERLEDIGT):
                    knopf.setText(_VORSCHLAG_ERLEDIGT + knopf.text())
                knopf.setToolTip(tr("{0}\n(erledigt)").format(knopf.toolTip()))
            elif neuer_pfad:
                knopf.setProperty("vorschlag_quelle", str(neuer_pfad))

    def _bezug_fuer_frage(self) -> Optional[Bezug]:
        """Bezug fuer den naechsten Aufruf, mit den Daten aus der GUI (falls bekannt)."""
        if self._bezug is None:
            return None
        if self.bezug_daten is not None:
            try:
                daten = self.bezug_daten(self._bezug)
                if daten is not None:
                    return daten
            except Exception:  # noqa: BLE001 - Zusatzdaten sind optional
                pass
        return Bezug(pfad=self._bezug)

    # ------------------------------------------------------------------ #
    # Quellen-Panel                                                      #
    # ------------------------------------------------------------------ #

    def _beste_quelle_melden(self, response) -> None:
        """Meldet die am haeufigsten zitierte Quelle der Antwort (Issue #297).

        Ohne gueltiges Zitat oder ohne auffindbaren Pfad wird nichts gemeldet.
        """
        zitat = beste_zitierte_quelle(
            getattr(response, "answer_text", "") or "",
            getattr(response, "citations", None) or [],
        )
        if zitat is None:
            return
        pfad = self._resolve_file_path(zitat.file_path or "", zitat.pdf_id or "")
        if pfad:
            self.beste_quelle.emit(pfad, int(zitat.seite or 0))

    def _populate_sources(self, docs) -> None:
        """Fuellt das rechte Quellen-Panel mit allen retrieved docs.

        Issue #166/#167: Tragen die Dokumente ``extra["status"]`` (Werkzeug-Weg),
        stehen sie unter den Kopfzeilen "Zitiert", "Gelesen", "Gefunden" (nur
        nicht-leere Gruppen, in dieser Reihenfolge); sonst wie bisher flach.
        """
        self.sources_list.clear()
        anzahl = len(list(docs or []))
        self.sources_title.setText(tr("Quellen ({anzahl})").format(anzahl=anzahl) if anzahl else tr("Quellen"))
        docs = list(docs or [])
        if not any(_doc_status(doc) for doc in docs):
            for doc in docs:
                self.sources_list.addItem(self._quellen_eintrag(doc))
            return
        for status, titel, tooltip in _STATUS_GRUPPEN:
            gruppe = [doc for doc in docs if (_doc_status(doc) or _STATUS_STANDARD) == status]
            if not gruppe:
                continue
            self.sources_list.addItem(_kopfzeile(titel, tooltip))
            for doc in gruppe:
                self.sources_list.addItem(self._quellen_eintrag(doc))

    def _quellen_eintrag(self, doc) -> QListWidgetItem:
        """Ein Quellen-Eintrag "D<n>: <Datei>  (S. x)  (Meta)  [#id…]" mit Pfad-Daten."""
        meta_parts = [
            p for p in (doc.kategorie, doc.steuerjahr, doc.betrag) if p
        ]
        label = f"D{doc.index}: {doc.filename}"
        seite = int(getattr(doc, "seite", 0) or 0)
        if seite > 0:
            label += "  (" + tr("S. {0}").format(seite) + ")"
        if meta_parts:
            label += f"  ({' | '.join(meta_parts)})"
        # Phase 3 (Issue #25): gekuerzte pdf_id im Label, sofern vorhanden.
        pdf_id = getattr(doc, "pdf_id", "") or ""
        if pdf_id:
            short_id = pdf_id[:8] if len(pdf_id) >= 8 else pdf_id
            label += f"  [#{short_id}…]"
        item = QListWidgetItem(label)
        item.setData(Qt.ItemDataRole.UserRole, doc.file_path)
        # Phase 3 (Issue #25): pdf_id in einer zusaetzlichen Rolle
        # speichern, damit _on_source_clicked sie bevorzugt
        # auswerten kann.
        if pdf_id:
            item.setData(Qt.ItemDataRole.UserRole + 1, pdf_id)
        item.setData(Qt.ItemDataRole.UserRole + 2, seite)
        # toolTip enthaelt Pfad + pdf_id (falls vorhanden)
        tooltip = doc.file_path
        if pdf_id:
            tooltip = (
                f"{tooltip}\npdf_id: {pdf_id}" if tooltip
                else f"pdf_id: {pdf_id}"
            )
        item.setToolTip(tooltip)
        return item

    def quellen_menue(self, item: Optional[QListWidgetItem]) -> Optional[QMenu]:
        """Kontextmenue einer Quelle (ohne exec, auch fuer Tests); None fuer Kopfzeilen.

        „Öffnen“ wie ein Klick; „📂 Im Ordner anzeigen“ (Ordner in „PDFs“
        oeffnen, Datei auswaehlen) fuer vorhandene PDFs, Word-, Excel- und
        Bilddateien - wie im Reiter Suche.
        """
        if item is None or item.data(_ROLLE_KOPFZEILE):
            return None
        pfad = self._resolve_file_path(item.data(Qt.ItemDataRole.UserRole) or "",
                                       item.data(Qt.ItemDataRole.UserRole + 1) or "")
        menue = QMenu(self)
        menue.addAction(tr("Öffnen"), lambda: self._on_source_clicked(item))
        try:
            from src.core.office_convert import ist_sortierbar
            sortierbar = bool(pfad) and ist_sortierbar(pfad) and Path(pfad).is_file()
        except Exception:  # noqa: BLE001 - nur ein Menuepunkt weniger
            sortierbar = False
        if sortierbar:
            menue.addAction(tr("📂 Im Ordner anzeigen"), lambda: self.im_ordner_anzeigen_requested.emit(Path(pfad)))
        return menue

    def _quellen_menue_zeigen(self, pos) -> None:
        item = self.sources_list.itemAt(pos)
        menue = self.quellen_menue(item)
        if menue:
            menue.addAction(tr("Alle markieren"), self._alle_quellen)
        if menue and item.isSelected():
            menue.addAction(tr("PDFs verschieben…"), self._markierte_verschieben)
        if menue is not None:
            menue.exec(self.sources_list.viewport().mapToGlobal(pos))

    def _on_source_clicked(self, item: QListWidgetItem) -> None:
        """Oeffnet die zum Quellen-Eintrag gehoerende PDF.

        Phase 3 (Issue #25): Wenn der Eintrag eine ``pdf_id`` hat,
        wird diese bevorzugt (DB-Lookup holt den aktuellen Pfad),
        damit z.B. nach einem Move die korrekte Datei geoeffnet wird.
        Fallback: ``file_path`` (alter Pfad) wird verwendet.
        Kopfzeilen der Gruppen (Issue #166/#167) oeffnen nichts.
        """
        if item is None or item.data(_ROLLE_KOPFZEILE):
            return
        file_path = item.data(Qt.ItemDataRole.UserRole)
        pdf_id = item.data(Qt.ItemDataRole.UserRole + 1)
        seite = item.data(Qt.ItemDataRole.UserRole + 2) or 0
        resolved = self._resolve_file_path(file_path, pdf_id)
        if resolved:
            self._oeffnen(resolved, int(seite))

    def _oeffnen(self, pfad: str, seite: int = 0) -> None:
        """PDF oeffnen; mit bekannter Seite direkt auf der Fundstelle (Phase 5)."""
        if seite and seite > 0:
            self.open_pdf_page_requested.emit(pfad, int(seite))
        else:
            self.open_pdf_requested.emit(pfad)

    def _on_citation_link(self, href: str, cite_map: dict) -> None:
        """Mappt einen geklickten Citation-Link auf eine PDF.

        Phase 3 (Issue #25): ``cite_map`` enthaelt jetzt optional die
        ``pdf_id`` als Value (siehe ``_add_bubble``). Wenn vorhanden,
        wird die pdf_id bevorzugt (DB-Lookup), sonst der alte
        ``file_path``-Wert. So funktionieren alte Aufrufer weiterhin.
        """
        if not cite_map:
            return
        entry = cite_map.get(href)
        if not entry:
            return
        # Rueckwaertskompatibel: alter Aufrufer uebergibt einen
        # reinen ``file_path``-String, neue Aufrufer ein Dict mit
        # ``file_path`` und ``pdf_id``.
        if isinstance(entry, dict):
            file_path = entry.get("file_path", "")
            pdf_id = entry.get("pdf_id", "")
            seite = int(entry.get("seite", 0) or 0)
        else:
            file_path = entry
            pdf_id = ""
            seite = 0
        resolved = self._resolve_file_path(file_path, pdf_id)
        if resolved:
            self._oeffnen(resolved, seite)

    def _resolve_file_path(
        self, file_path: str = "", pdf_id: str = ""
    ) -> str:
        """Loest einen zu oeffnenden Dateipfad auf.

        Reihenfolge:
        1. ``pdf_id`` (falls gesetzt) -> DB-Lookup via
           ``db.search_documents(pdf_id=...)`` -> nimmt den
           ``file_path`` des ersten Treffers.
        2. ``file_path`` (Fallback) -> direkt verwenden.

        Defensiv: DB-Fehler werden geschluckt, damit der Fallback
        greift. Liefert einen leeren String, wenn beides fehlschlaegt.
        """
        if pdf_id:
            try:
                if self.db is not None and hasattr(self.db, "search_documents"):
                    results = self.db.search_documents("", pdf_id=pdf_id) or []
                    if results:
                        rp = results[0].get("file_path", "")
                        if rp:
                            return rp
            except Exception:  # noqa: BLE001 - defensiv
                pass
        return file_path or ""

    def _alle_quellen(self):
        if self.sources_list.isHidden():
            self._toggle_sources()
        self.sources_list.selectAll()

    def _markierte_verschieben(self):
        from PyQt6.QtWidgets import QMessageBox
        pfade = []
        for item in self.sources_list.selectedItems():
            if item.data(_ROLLE_KOPFZEILE):
                continue
            pfad = Path(self._resolve_file_path(item.data(Qt.ItemDataRole.UserRole) or "",
                                                item.data(Qt.ItemDataRole.UserRole + 1) or ""))
            if not (pfad.is_absolute() and pfad.suffix.lower() == ".pdf"
                    and pfad.is_file() and not pfad.is_symlink()):
                continue
            pfade.append(pfad)
        if not pfade:
            QMessageBox.information(self, tr("Quellen"), tr("Keine verfügbaren PDF-Dateien markiert."))
            return
        self.quellen_verschieben.emit(list(dict.fromkeys(pfade)))

    def _toggle_sources(self) -> None:
        """Blendet die Quellen-Liste ein/aus (collapsible)."""
        visible = self.sources_list.isVisible()
        self.sources_list.setVisible(not visible)
        self.toggle_sources_btn.setText("▸" if visible else "▾")
        self._quellen_hoehe_anpassen()

    # Hoehe des Quellen-Bereichs im eingeklappten Zustand (kompakt): nur die Kopfzeile
    QUELLEN_KOPF_HOEHE = 30

    def _quellen_hoehe_anpassen(self) -> None:
        """Kompakt: eingeklappte Quellen brauchen nur eine Zeile, ausgeklappte den Splitter-Anteil (Live-Test)."""
        if not self.kompakt:
            return
        if self.sources_list.isHidden():
            self.sources_panel.setMaximumHeight(self.QUELLEN_KOPF_HOEHE)
        else:
            self.sources_panel.setMaximumHeight(16777215)
            gesamt = sum(self.split.sizes()) or 700
            self.split.setSizes([max(200, gesamt - 180), 180])

    # ------------------------------------------------------------------ #
    # Reset & Status                                                     #
    # ------------------------------------------------------------------ #

    def _on_reset(self) -> None:
        """Loescht Historie + Quellen und setzt die Session zurueck."""
        self.input_edit.letzte_frage = ""
        # Alle Bubbles entfernen (der abschliessende Stretch bleibt)
        while self.history_layout.count() > 1:
            item = self.history_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.sources_list.clear()
        if self._controller is not None:
            self._controller.reset()
        # Ein verworfener Controller hinterlaesst keinen Verlauf mehr
        self._session_uebernahme = None
        self._letzte_frage = ""
        self._uebergabe_verlauf = []
        self._uebergabe_dokumente = []
        self.status_label.setText("")

    def refresh_llm_status(self) -> None:
        """Zeigt/versteckt das Banner je nach LLM-Verfuegbarkeit.

        Sollte aufgerufen werden, sobald der Chat-Tab sichtbar wird.
        Issue #166/#167: Das Banner erscheint nur, wenn weder das eigene
        Chat-Modell (``chat_provider_quelle``, ``is_available()``) noch das
        Modell der Sortierung (``hybrid_classifier``) verfuegbar ist.
        """
        available = self._chat_provider_verfuegbar()
        if not available:
            try:
                available = bool(self.hybrid_classifier.is_llm_available())
            except Exception:  # noqa: BLE001 - defensiv
                available = False
        self.banner.setVisible(not available)

    # ------------------------------------------------------------------ #
    # Chat-Provider (Issue #166/#167)                                     #
    # ------------------------------------------------------------------ #

    def provider_geaendert(self) -> None:
        """Einstellungen geaendert: Controller verwerfen, Banner nachziehen.

        Die naechste Frage baut den Controller mit dem aktuellen Provider
        neu; die :class:`~src.rag.chat_session.ChatSession` des alten
        Controllers wird dabei uebernommen, damit der Verlauf bleibt. Ein
        gerade laufender Aufruf behaelt seinen Controller.
        """
        alt = self._controller
        self._controller = None
        if alt is not None:
            session = getattr(alt, "chat_session", None)
            if session is not None:
                self._session_uebernahme = session
        self.refresh_llm_status()

    def _chat_provider(self):
        """Provider des eigenen Chat-Modells aus ``chat_provider_quelle``; None, wenn keiner."""
        quelle = self.chat_provider_quelle
        if quelle is None:
            return None
        try:
            return quelle()
        except Exception:  # noqa: BLE001 - defensiv, Rueckfall auf die Sortierung
            return None

    def _chat_provider_verfuegbar(self) -> bool:
        """True, wenn ein eigener Chat-Provider da ist und ``is_available()`` sagt."""
        return self._verfuegbar(self._chat_provider())

    @staticmethod
    def _verfuegbar(provider) -> bool:
        if provider is None:
            return False
        try:
            return bool(provider.is_available())
        except Exception:  # noqa: BLE001 - defensiv
            return False

    def _llm_provider_fuer_chat(self):
        """Provider fuer den RAGController: Chat-Modell, sonst das der Sortierung.

        Ein Chat-Provider, der ``is_available()`` verneint (z.B. Paket fehlt,
        Key leer), wird uebergangen - sonst liefe jede Frage im Offline-Pfad,
        waehrend das Banner wegen des Sortier-Modells aus bleibt (Review-Befund).
        """
        provider = self._chat_provider()
        if provider is not None and self._verfuegbar(provider):
            return provider
        return getattr(self.hybrid_classifier, "llm_provider", None)

    def _controller_bauen(self) -> RAGController:
        """Neuer RAGController; uebernimmt ggf. die Session des verworfenen Controllers."""
        controller = RAGController(
            self.db, self._llm_provider_fuer_chat(), self.chat_config
        )
        session = self._session_uebernahme
        self._session_uebernahme = None
        if session is not None:
            controller.chat_session = session
        return controller


# ---------------------------------------------------------------------- #
# Modul-Helfer (Issue #166/#167)                                         #
# ---------------------------------------------------------------------- #


_CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+?\1")
_FENCE = re.compile(r"^\s{0,3}(```|~~~)")
_LINK_HTML = re.compile(r'<a href="([^"]*)">(.*?)</a>', re.S)
_UEBERSCHRIFT = re.compile(r"(<h[1-6][^>]*>)(.*?)(</h[1-6]>)", re.S)


def _ausserhalb_code(text: str, func) -> str:
    """Wendet ``func`` auf Text an, der nicht in Codebloecken oder Inline-Code steht."""
    zeilen = []
    im_block = False
    for zeile in text.split("\n"):
        if _FENCE.match(zeile):
            im_block = not im_block
            zeilen.append(zeile)
        elif im_block:
            zeilen.append(zeile)
        else:
            teile, pos = [], 0
            for m in _CODE_SPAN.finditer(zeile):
                teile.append(func(zeile[pos:m.start()]))
                teile.append(m.group(0))
                pos = m.end()
            teile.append(func(zeile[pos:]))
            zeilen.append("".join(teile))
    return "\n".join(zeilen)


def _markdown_zu_html(text: str, citations) -> str:
    """Wandelt eine Markdown-Antwort der KI in HTML fuer die Chat-Blase (Issue #199).

    Nur Qt-Bordmittel (``QTextDocument.setMarkdown``). Roh-HTML wird maskiert
    (``<`` ausserhalb von Code), sonst uebernimmt Qt es als Formatierung.
    Gueltige Quellenmarker ``[N]``/``[DN]`` werden zu Links ``href="N"``; alle
    anderen Links verlieren ihr Ziel (keine fremden URLs). Ueberschriften
    bleiben in Textgroesse.
    """
    gueltig = {str(c.index) for c in citations if c.valid}

    def marker(m):
        return f"[\\[{m.group(0)[1:-1]}\\]]({m.group(1)})" if m.group(1) in gueltig else m.group(0)

    def vorbereiten(stueck: str) -> str:
        stueck = stueck.replace("<", "&lt;")
        return re.sub(r"\[[Dd]?(\d+)\]", marker, stueck)

    dok = QTextDocument()
    dok.setMarkdown(_ausserhalb_code(text, vorbereiten))
    html = dok.toHtml()
    html = html[html.find("<body"):]
    html = re.sub(r"^<body[^>]*>", "<div>", html).replace("</body></html>", "</div>")

    def link(m):
        href, inhalt = m.group(1), m.group(2)
        inhalt = inhalt.replace("color:#0000ff;", "")
        if href in gueltig:
            return (
                f'<a href="{href}" style="text-decoration:none;color:{farbe("blau_text")};'
                f'font-weight:bold;">{inhalt}</a>'
            )
        return inhalt

    html = _LINK_HTML.sub(link, html)
    # Codezeilen am Spaltenrand umbrechen statt die Blase zu verbreitern: Eine
    # lange <pre>-Zeile (z. B. ICS-Daten) machte sonst den ganzen Verlauf breiter
    # als die Spalte, Fliesstext und Frage liefen ueber den Rand. Zeilenumbrueche
    # und Schreibmaschinenschrift bleiben erhalten.
    html = html.replace('<pre style="', '<pre style="white-space:pre-wrap;')
    # Ueberschriften nur fett, in Textgroesse
    html = _UEBERSCHRIFT.sub(
        lambda m: m.group(1) + re.sub(r"font-size:[^;\"]+;", "", m.group(2)) + m.group(3),
        html,
    )
    return html


def beste_zitierte_quelle(antwort: str, citations):
    """Die Quelle, auf die sich ``antwort`` hauptsaechlich stuetzt (Issue #297).

    Am haeufigsten zitiert gewinnt; bei Gleichstand die zuerst zitierte.
    Nur gueltige Zitate (``valid``) zaehlen. Liefert die :class:`Citation`
    oder ``None``.
    """
    gueltig = {int(c.index): c for c in citations or [] if getattr(c, "valid", False)}
    if not gueltig:
        return None
    anzahl: dict[int, int] = {}
    erste: dict[int, int] = {}
    for m in CitationParser.INLINE_PATTERN.finditer(antwort or ""):
        idx = int(m.group(1))
        if idx in gueltig:
            anzahl[idx] = anzahl.get(idx, 0) + 1
            erste.setdefault(idx, m.start())
    if not anzahl:
        # Kein Marker im Text (nur Quellenliste): die erste gueltige Quelle
        return gueltig[min(gueltig)]
    beste = min(anzahl, key=lambda idx: (-anzahl[idx], erste[idx]))
    return gueltig[beste]


def _doc_status(doc) -> str:
    """``extra["status"]`` eines Dokuments (zitiert/gelesen/gefunden), sonst leer."""
    extra = getattr(doc, "extra", None)
    if not isinstance(extra, dict):
        return ""
    status = str(extra.get("status") or "").strip().lower()
    if status and status not in {s for s, _t, _tip in _STATUS_GRUPPEN}:
        return _STATUS_STANDARD
    return status


def _kopfzeile(titel: str, tooltip: str = "") -> QListWidgetItem:
    """Nicht waehlbare, fette Kopfzeile fuer das Quellen-Panel (ohne Pfad-Daten)."""
    item = QListWidgetItem(titel)
    item.setFlags(Qt.ItemFlag.ItemIsEnabled)
    font = QFont(item.font())
    font.setBold(True)
    item.setFont(font)
    item.setData(_ROLLE_KOPFZEILE, True)
    if tooltip:
        item.setToolTip(tooltip)
    return item


def _schritt_tooltip(werkzeug: str, argumente, fehler: str = "") -> str:
    """Tooltip eines Schritts: ``suche(abfrage=226541, typ=office)`` plus Fehlerzeile."""
    teile = []
    if isinstance(argumente, dict) and argumente:
        for schluessel, wert in argumente.items():
            wert_text = " ".join(str(wert).split())
            if len(wert_text) > 80:
                wert_text = wert_text[:77] + "…"
            teile.append(f"{schluessel}={wert_text}")
    text = f"{werkzeug or 'Werkzeug'}({', '.join(teile)})"
    if fehler:
        text += f"\n{fehler}"
    return text
