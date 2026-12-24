"""
Verbesserter Umbenennungsdialog für PDF Sortier Meister

Features:
- Vorschau des neuen Namens
- Mehrere Namensvorschläge basierend auf PDF-Inhalt
- Lernen aus Benutzerentscheidungen
"""

from pathlib import Path
from typing import Optional
from dataclasses import dataclass

from PyQt6.QtCore import Qt, pyqtSignal, QThread
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDialog,
    QScrollArea,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QListWidget,
    QListWidgetItem,
    QGroupBox,
    QFrame,
    QMessageBox,
)
from src.gui.farben import qfarbe, stil
from src.i18n import tr
from src.utils.logging_config import get_logger
from src.core.suggestion_order import reason_display


@dataclass
class RenameSuggestion:
    """Ein Umbenennungsvorschlag."""
    name: str
    reason: str
    confidence: float  # 0.0 - 1.0
    metadata: Optional[dict] = None  # LLM-extrahierte Metadaten


class RenameDialog(QDialog):
    """Dialog zum Umbenennen von PDF-Dateien mit intelligenten Vorschlägen."""

    # Signal wenn eine Umbenennung gelernt werden soll
    rename_learned = pyqtSignal(str, str, str, list)  # original, new, text, keywords

    def __init__(
        self,
        pdf_path: Path,
        suggestions: list[RenameSuggestion] = None,
        extracted_text: str = None,
        keywords: list[str] = None,
        detected_date: str = None,
        parent=None
    ):
        super().__init__(parent)
        self.pdf_path = pdf_path
        self.suggestions = suggestions or []
        self.extracted_text = extracted_text or ""
        self.keywords = keywords or []
        self.new_name: Optional[str] = None
        self._metadata: dict = {}  # Gesammelte Metadaten
        self._has_learned_overrides: bool = False

        # 1. Basis-Vorbelegung aus Analyse-Daten (immer verfügbar)
        if keywords:
            self._metadata["subject"] = keywords[0].capitalize()
        if detected_date:
            # Datum ins Feld, Steuerjahr aus Datum ableiten (Issue #132)
            try:
                self._metadata["buchungsdatum"] = str(detected_date)[:10]
                year = detected_date[:4]
                if year.isdigit():
                    self._metadata["steuerjahr"] = year
            except Exception:
                pass

        # 2. LLM-Metadaten überschreiben (falls vorhanden, detaillierter)
        for s in self.suggestions:
            if s.metadata:
                self._metadata.update(s.metadata)
                break

        # 3. Gelernte Korrespondent-Zuordnungen anwenden (höchste Priorität)
        korrespondent = self._metadata.get("korrespondent")
        if korrespondent:
            try:
                from src.utils.database import get_database
                db = get_database()
                learned = db.get_korrespondent_metadata(korrespondent)
                if learned:
                    self._metadata.update(learned)
                    self._has_learned_overrides = True
            except Exception:
                pass

        self.setWindowTitle(tr("PDF umbenennen"))
        self.setMinimumWidth(550)
        self.setMinimumHeight(500)

        self.setup_ui()
        self.populate_suggestions()
        available = self.screen().availableGeometry()
        self.resize(600, min(1050, int(available.height() * 0.9)))

    def setup_ui(self):
        """Initialisiert die UI-Komponenten."""
        outer = QVBoxLayout(self)
        # Bei wenig Platz nur den Inhalt scrollen, die Aktionen bleiben sichtbar.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout.setSpacing(15)

        # Originaldateiname
        original_group = QGroupBox(tr("Aktueller Dateiname"))
        original_layout = QVBoxLayout(original_group)

        self.original_label = QLabel(self.pdf_path.name)
        stil(self.original_label,
            "font-family: monospace; padding: 8px; background-color: $grau_f5; "
            "border-radius: 3px;"
        )
        self.original_label.setWordWrap(True)
        original_layout.addWidget(self.original_label)

        layout.addWidget(original_group)

        # Vorschläge
        suggestions_group = QGroupBox(tr("Vorschläge (zum Auswählen klicken)"))
        suggestions_layout = QVBoxLayout(suggestions_group)

        self.suggestions_list = QListWidget()
        self.suggestions_list.setMaximumHeight(150)
        self.suggestions_list.itemClicked.connect(self.on_suggestion_clicked)
        self.suggestions_list.itemDoubleClicked.connect(self.on_suggestion_double_clicked)
        suggestions_layout.addWidget(self.suggestions_list)

        layout.addWidget(suggestions_group)

        # Neuer Name Eingabe
        new_name_group = QGroupBox(tr("Neuer Dateiname"))
        new_name_layout = QVBoxLayout(new_name_group)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(tr("Neuen Dateinamen eingeben..."))
        self.name_input.textChanged.connect(self.update_preview)
        font = QFont()
        font.setPointSize(11)
        self.name_input.setFont(font)
        new_name_layout.addWidget(self.name_input)

        # Hinweis zur .pdf Endung
        hint_label = QLabel(tr("Die .pdf Endung wird automatisch hinzugefügt"))
        stil(hint_label, "color: $grau_66; font-size: 10px;")
        new_name_layout.addWidget(hint_label)

        layout.addWidget(new_name_group)

        # Vorschau
        preview_group = QGroupBox(tr("Vorschau"))
        preview_layout = QVBoxLayout(preview_group)

        self.preview_label = QLabel()
        stil(self.preview_label,
            "font-family: monospace; padding: 10px; background-color: $gruen_flaeche; "
            "border: 1px solid $gruen_rand; border-radius: 3px; font-weight: bold;"
        )
        self.preview_label.setWordWrap(True)
        preview_layout.addWidget(self.preview_label)

        # Warnung bei ungültigen Zeichen
        self.warning_label = QLabel()
        stil(self.warning_label, "color: $rot; font-size: 11px;")
        self.warning_label.hide()
        preview_layout.addWidget(self.warning_label)

        layout.addWidget(preview_group)

        # Metadaten-Panel (Phase 16)
        if self._has_learned_overrides:
            metadata_title = tr("Metadaten (gelernt + am Dokument notiert)")
        else:
            metadata_title = tr("Metadaten (werden am Dokument notiert)")
        metadata_group = QGroupBox(metadata_title)
        metadata_layout = QVBoxLayout(metadata_group)
        metadata_layout.setSpacing(4)

        # Metadaten-Felder als editierbare Eingabefelder
        self._metadata_inputs = {}
        metadata_field_labels = [
            ("buchungsdatum", tr("Datum")),
            ("subject", tr("Kategorie")),
            ("korrespondent", tr("Korrespondent")),
            ("betrag", tr("Betrag")),
            ("waehrung", tr("Währung")),
            ("mwst_satz", tr("MwSt-Satz")),
            ("steuerjahr", tr("Steuerjahr")),
            ("description", tr("Zusammenfassung")),
        ]

        for field_key, field_label in metadata_field_labels:
            row = QHBoxLayout()
            label = QLabel(f"{field_label}:")
            label.setFixedWidth(110)
            stil(label, "color: $grau_55; font-size: 11px;")
            if field_key == "description":
                label.setAlignment(Qt.AlignmentFlag.AlignTop)
            row.addWidget(label)

            if field_key == "description":
                # Zusammenfassung als mehrzeiliges Textfeld (3 Zeilen)
                from PyQt6.QtWidgets import QPlainTextEdit
                input_field = QPlainTextEdit()
                input_field.setPlaceholderText(f"{field_label}...")
                input_field.setStyleSheet("font-size: 12px; padding: 4px;")
                input_field.setFixedHeight(90)
                if self._metadata.get(field_key):
                    input_field.setPlainText(str(self._metadata[field_key]))
            else:
                input_field = QLineEdit()
                input_field.setPlaceholderText(f"{field_label}...")
                input_field.setStyleSheet("font-size: 11px; padding: 2px 4px;")
                if self._metadata.get(field_key):
                    input_field.setText(str(self._metadata[field_key]))
            row.addWidget(input_field)

            self._metadata_inputs[field_key] = input_field
            metadata_layout.addLayout(row)

        # Button: KI-Metadaten neu generieren
        llm_btn_row = QHBoxLayout()
        llm_btn_row.addStretch()
        self.llm_metadata_btn = QPushButton(tr("KI-Metadaten neu generieren"))
        self.llm_metadata_btn.setToolTip(tr("LLM erneut aufrufen um Metadaten zu extrahieren"))
        stil(self.llm_metadata_btn,
            "QPushButton { background-color: $knopf_lila; color: $weiss_schrift; "
            "padding: 4px 12px; border: none; border-radius: 3px; font-size: 11px; }"
            "QPushButton:hover { background-color: $knopf_lila_hover; }"
            "QPushButton:disabled { background-color: $grau_bd; }"
        )
        self.llm_metadata_btn.clicked.connect(self._request_llm_metadata)
        llm_btn_row.addWidget(self.llm_metadata_btn)
        metadata_layout.addLayout(llm_btn_row)

        layout.addWidget(metadata_group)

        # Erkannte Informationen
        if self.keywords:
            info_group = QGroupBox(tr("Erkannte Informationen"))
            info_layout = QVBoxLayout(info_group)

            keywords_text = ", ".join(self.keywords) if self.keywords else tr("Keine erkannt")
            keywords_label = QLabel(tr("Schlüsselwörter: {keywords_text}").format(keywords_text=keywords_text))
            stil(keywords_label, "color: $grau_66;")
            keywords_label.setWordWrap(True)
            info_layout.addWidget(keywords_label)

            layout.addWidget(info_group)

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.cancel_button = QPushButton(tr("Abbrechen"))
        self.cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_button)

        self.rename_button = QPushButton(tr("Umbenennen"))
        self.rename_button.setDefault(True)
        self.rename_button.clicked.connect(self.accept_rename)
        stil(self.rename_button,
            "QPushButton { background-color: $knopf_blau_hell; color: $weiss_schrift; "
            "padding: 8px 20px; border: none; border-radius: 4px; }"
            "QPushButton:hover { background-color: $knopf_blau_hell_hover; }"
            "QPushButton:disabled { background-color: $grau_bd; }"
        )
        button_layout.addWidget(self.rename_button)

        outer.addLayout(button_layout)

        # Initial: Ersten Vorschlag in Input setzen
        if self.suggestions:
            self.name_input.setText(self.suggestions[0].name.replace('.pdf', ''))

    def populate_suggestions(self):
        """Füllt die Vorschlagsliste."""
        self.suggestions_list.clear()

        if not self.suggestions:
            item = QListWidgetItem(tr("Keine Vorschläge verfügbar"))
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            self.suggestions_list.addItem(item)
            return

        for suggestion in self.suggestions:
            # Formatierung: Name (Grund - Konfidenz%)
            confidence_pct = int(suggestion.confidence * 100)
            display_text = f"{suggestion.name}"
            if suggestion.reason:
                display_text += f"  [{reason_display(suggestion.reason)}]"

            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, suggestion.name)
            item.setToolTip(tr("Konfidenz: {confidence_pct}%\n{reason}").format(confidence_pct=confidence_pct, reason=reason_display(suggestion.reason)))

            # Farbcodierung nach Konfidenz
            if confidence_pct >= 70:
                item.setBackground(qfarbe("liste_ok_flaeche"))
                item.setForeground(qfarbe("liste_ok_text"))
            elif confidence_pct >= 40:
                item.setBackground(qfarbe("liste_warn_flaeche"))

            self.suggestions_list.addItem(item)

    def on_suggestion_clicked(self, item: QListWidgetItem):
        """Übernimmt einen Vorschlag in das Eingabefeld."""
        name = item.data(Qt.ItemDataRole.UserRole)
        if name:
            # .pdf Endung entfernen für die Eingabe
            name = name.replace('.pdf', '')
            self.name_input.setText(name)

            # Metadaten des Vorschlags übernehmen (falls vorhanden)
            idx = self.suggestions_list.row(item)
            if idx < len(self.suggestions) and self.suggestions[idx].metadata:
                for key, value in self.suggestions[idx].metadata.items():
                    widget = self._metadata_inputs.get(key)
                    if widget:
                        from PyQt6.QtWidgets import QPlainTextEdit
                        if isinstance(widget, QPlainTextEdit):
                            widget.setPlainText(str(value))
                        else:
                            widget.setText(str(value))

    def on_suggestion_double_clicked(self, item: QListWidgetItem):
        """Doppelklick übernimmt und bestätigt sofort."""
        self.on_suggestion_clicked(item)
        self.accept_rename()

    def update_preview(self, text: str):
        """Aktualisiert die Vorschau."""
        if not text.strip():
            self.preview_label.setText(tr("(Bitte Namen eingeben)"))
            stil(self.preview_label,
                "font-family: monospace; padding: 10px; background-color: $stapel_flaeche; "
                "border: 1px solid $orange_rand; border-radius: 3px;"
            )
            self.rename_button.setEnabled(False)
            return

        from src.utils.filename_sanitizer import (
            contains_email, find_problem_chars, sanitize_filename,
        )

        # Bereinigten Namen zeigen (verbotene Zeichen, Punkt, @ -> "_")
        preview_name = sanitize_filename(text)
        found_invalid = find_problem_chars(text)
        has_email = contains_email(text)

        if not preview_name:
            self.warning_label.setText(tr("Name besteht nur aus ungültigen Zeichen"))
            self.warning_label.show()
            stil(self.preview_label,
                "font-family: monospace; padding: 10px; background-color: $rot_flaeche; "
                "border: 1px solid $rot_rand; border-radius: 3px;"
            )
            self.rename_button.setEnabled(False)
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
                "font-family: monospace; padding: 10px; background-color: $hinweis_flaeche; "
                "border: 1px solid $hinweis_rand_kraeftig; border-radius: 3px; font-weight: bold;"
            )
            self.rename_button.setEnabled(True)
        else:
            self.warning_label.hide()
            stil(self.preview_label,
                "font-family: monospace; padding: 10px; background-color: $gruen_flaeche; "
                "border: 1px solid $gruen_rand; border-radius: 3px; font-weight: bold;"
            )
            self.rename_button.setEnabled(True)

        self.preview_label.setText(preview_name)

    def accept_rename(self):
        """Bestätigt die Umbenennung."""
        text = self.name_input.text().strip()

        if not text:
            QMessageBox.warning(
                self,
                tr("Fehler"),
                tr("Bitte geben Sie einen Dateinamen ein.")
            )
            return

        # Verbotene/unguenstige Zeichen ersetzen, .pdf sicherstellen
        from src.utils.filename_sanitizer import sanitize_filename
        text = sanitize_filename(text)
        if not text:
            QMessageBox.warning(
                self,
                tr("Fehler"),
                tr("Der Dateiname besteht nur aus ungültigen Zeichen.")
            )
            return

        self.new_name = text
        self.accept()

    def _request_llm_metadata(self):
        """Ruft das LLM erneut auf um Metadaten zu extrahieren."""
        from PyQt6.QtWidgets import QPlainTextEdit, QApplication

        try:
            from src.ml.hybrid_classifier import get_hybrid_classifier

            classifier = get_hybrid_classifier()
            if not classifier.is_llm_available():
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.information(
                    self, tr("KI nicht verfügbar"),
                    tr("Kein LLM konfiguriert. Bitte unter Extras → Einstellungen einen API-Key hinterlegen.")
                )
                return

            # Button deaktivieren während der Anfrage
            self.llm_metadata_btn.setEnabled(False)
            self.llm_metadata_btn.setText(tr("KI arbeitet..."))
            QApplication.processEvents()

            # Datum ermitteln - Feld "Datum" vor dem Analyse-Wert (Issue #132)
            detected_date = self.get_metadata().get("buchungsdatum") or self._metadata.get("buchungsdatum")

            # Datei-Änderungsdatum als Fallback
            from datetime import datetime
            file_date = None
            try:
                file_mtime = self.pdf_path.stat().st_mtime
                file_date = datetime.fromtimestamp(file_mtime).strftime("%Y-%m-%d")
            except Exception:
                pass

            # LLM aufrufen
            from src.ml.hybrid_classifier import source_folder_hint
            llm_suggestions = classifier.suggest_filename(
                text=self.extracted_text or "",
                current_filename=self.pdf_path.name,
                keywords=self.keywords,
                detected_date=detected_date,
                use_llm=True,
                file_date=file_date,
                source_folder=source_folder_hint(self.pdf_path),
            )

            # Metadaten aus LLM-Antwort übernehmen
            metadata_found = False
            for s in llm_suggestions:
                if s.source == "llm" and s.metadata:
                    for key, value in s.metadata.items():
                        widget = self._metadata_inputs.get(key)
                        if widget:
                            if isinstance(widget, QPlainTextEdit):
                                widget.setPlainText(str(value))
                            else:
                                widget.setText(str(value))
                    metadata_found = True

                    # Gelernte Korrekturen anwenden (überschreibt LLM-Vorschläge)
                    korrespondent = s.metadata.get("korrespondent", "")
                    if korrespondent:
                        try:
                            from src.utils.database import get_database
                            learned = get_database().get_korrespondent_metadata(korrespondent)
                            if learned:
                                for lkey, lvalue in learned.items():
                                    w = self._metadata_inputs.get(lkey)
                                    if w:
                                        if isinstance(w, QPlainTextEdit):
                                            w.setPlainText(str(lvalue))
                                        else:
                                            w.setText(str(lvalue))
                        except Exception:
                            pass
                    break

            if not metadata_found:
                from PyQt6.QtWidgets import QMessageBox
                QMessageBox.information(
                    self, tr("Keine Metadaten"),
                    tr("Das LLM konnte keine Metadaten aus dem Dokument extrahieren.")
                )

        except Exception as e:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(self, tr("Fehler"), tr("LLM-Aufruf fehlgeschlagen:\n{e}").format(e=e))
        finally:
            self.llm_metadata_btn.setEnabled(True)
            self.llm_metadata_btn.setText(tr("KI-Metadaten neu generieren"))

    def get_new_name(self) -> Optional[str]:
        """Gibt den neuen Dateinamen zurück."""
        return self.new_name

    def get_metadata(self) -> dict:
        """Gibt die eingegebenen/bestätigten Metadaten zurück."""
        from PyQt6.QtWidgets import QPlainTextEdit
        metadata = {}
        from src.core.document_date import parse_user_date
        for field_key, input_field in self._metadata_inputs.items():
            if isinstance(input_field, QPlainTextEdit):
                value = input_field.toPlainText().strip()
            else:
                value = input_field.text().strip()
            if field_key == "buchungsdatum":
                value = parse_user_date(value) or ""  # nur ein echtes Datum wird gespeichert
            if value:
                metadata[field_key] = value
        return metadata


logger = get_logger(__name__)


def _nach_namensvorlage(suggested: str, analyzer, text, keywords, dates) -> str:
    """Bringt den regelbasierten Vorschlag in die Form der Namensvorlage (Issue #632).

    Ohne KI-Antwort (noch nicht da, nicht eingerichtet) hiess das Dokument sonst
    "Vertrag Firma Muster" - ohne Datum vorne und ohne die Trennzeichen des Musters.
    Gefuellt wird, was die Regeln selbst finden: Datum, Dokumentart (Schluesselwort),
    Absender (Firmenname) und Initialen; ``{text}`` bekommt Dokumentart und Absender.
    Bleibt kein Wert, gilt der bisherige Vorschlag.
    """
    try:
        from src.core.filename_placeholders import ai_pattern, render_with_values
        from src.ml.llm_provider import derive_initials
        from src.utils.config import get_config

        config = get_config()
        pattern = ai_pattern(config.get("filename_pattern", "") or "")
        if not pattern:
            return suggested
        werte: dict[str, str] = {}
        if dates and hasattr(dates[0], "strftime"):
            werte["datum"] = dates[0].strftime("%Y-%m-%d")
        teile = []
        if keywords:
            werte["kategorie"] = keywords[0].capitalize()
            teile.append(werte["kategorie"])
        firma = analyzer._extract_company_name(text or "")
        if firma:
            werte["kontakt"] = firma
            teile.append(firma)
        if teile:
            werte["text"] = " ".join(teile)
        initialen = (config.get("owner_initials", "") or "").strip() or derive_initials(
            config.get("owner_name", "") or "")
        if initialen:
            werte["initialen"] = initialen
        # Initialen allein machen noch keinen Namen
        if not any(k in werte for k in ("datum", "kategorie", "kontakt")):
            return suggested
        return render_with_values(pattern, werte) or suggested
    except Exception as e:  # noqa: BLE001 - lieber der bisherige Vorschlag als keiner
        logger.debug(f"Namensvorlage fuer den regelbasierten Vorschlag nicht angewendet: {e}")
        return suggested


def generate_rename_suggestions(
    pdf_path: Path,
    extracted_text: str = None,
    keywords: list[str] = None,
    dates: list = None,
    learned_patterns: list = None
) -> list[RenameSuggestion]:
    """
    Generiert Umbenennungsvorschläge für eine PDF.

    Args:
        pdf_path: Pfad zur PDF
        extracted_text: Bereits extrahierter Text
        keywords: Bereits extrahierte Schlüsselwörter
        dates: Bereits extrahierte Datumsangaben
        learned_patterns: Gelernte Muster aus der Datenbank

    Returns:
        Liste von RenameSuggestion Objekten
    """
    suggestions = []

    # 1. Vorschlag aus PDF-Analyzer.
    # Issue #108: Liegen Text, Stichwoerter und Datumsangaben schon vor (aus
    # dem PDF-Cache), wird die PDF NICHT geoeffnet - vorher lief hier bei
    # jedem Klick auf eine Scan-PDF die komplette OCR noch einmal im
    # GUI-Thread (7 s Freeze). Nur fehlende Teile werden nachgeladen.
    try:
        from src.core.pdf_analyzer import PDFAnalyzer, coerce_dates

        if dates is not None:
            dates = coerce_dates(dates)

        analyzer = PDFAnalyzer(pdf_path)
        needs_pdf = extracted_text is None or keywords is None or dates is None
        try:
            if needs_pdf:
                analyzer.open()
                if extracted_text is None:
                    extracted_text = analyzer.extract_text()
                if keywords is None:
                    keywords = analyzer.extract_keywords()
                if dates is None:
                    dates = analyzer.extract_dates()

            # Standard-Vorschlag - rein aus den vorliegenden Werten
            suggested = analyzer.suggest_filename(
                text=extracted_text, keywords=keywords, dates=dates
            )
            # Issue #632: auch ohne KI nach der Namensvorlage aus den Einstellungen
            suggested = _nach_namensvorlage(suggested, analyzer, extracted_text, keywords, dates)
        finally:
            analyzer.close()

        if suggested and suggested != pdf_path.name:
            suggestions.append(RenameSuggestion(
                name=suggested,
                reason="Automatisch erkannt",
                confidence=0.6
            ))

    except Exception as e:
        print(f"Fehler bei PDF-Analyse für Vorschläge: {e}")

    # 2. Datum-basierte Vorschläge
    if dates and len(dates) > 0:
        try:
            # Prüfen ob es ein datetime-Objekt ist oder ein String
            first_date = dates[0]
            if hasattr(first_date, 'strftime'):
                date_str = first_date.strftime("%Y-%m-%d")
            else:
                # Falls es bereits ein String ist
                date_str = str(first_date)[:10]

            # Nur Datum
            suggestions.append(RenameSuggestion(
                name=f"{date_str}.pdf",
                reason="Nur Datum",
                confidence=0.3
            ))

            # Datum + Kategorie
            if keywords:
                category = keywords[0].capitalize()
                suggestions.append(RenameSuggestion(
                    name=f"{date_str} {category}.pdf",
                    reason=f"Datum + Kategorie ({category})",
                    confidence=0.5
                ))
        except Exception as e:
            print(f"Fehler bei Datum-Vorschlag: {e}")

    # 3. Kategorie-basierte Vorschläge
    if keywords:
        category = keywords[0].capitalize()

        # Nur Kategorie + Original-Dateinamen-Teil
        original_stem = pdf_path.stem
        # Extrahiere mögliche Nummer aus Original
        import re
        number_match = re.search(r'(\d{3,})', original_stem)
        if number_match:
            number = number_match.group(1)
            suggestions.append(RenameSuggestion(
                name=f"{category} Nr{number}.pdf",
                reason=f"Kategorie + Nummer",
                confidence=0.4
            ))

    # 4. Gelernte Muster anwenden
    if learned_patterns:
        for pattern in learned_patterns[:3]:  # Max 3 gelernte Vorschläge
            # Pattern kann RenameSuggestion oder ein anderes Objekt sein
            if isinstance(pattern, RenameSuggestion):
                suggestions.append(pattern)
            elif hasattr(pattern, 'name'):
                suggestions.append(RenameSuggestion(
                    name=pattern.name,
                    reason=getattr(pattern, 'reason', 'Gelernt'),
                    confidence=getattr(pattern, 'confidence', 0.7)
                ))
            elif hasattr(pattern, 'suggested_name'):
                suggestions.append(RenameSuggestion(
                    name=pattern.suggested_name,
                    reason=f"Gelernt: ähnlich zu {getattr(pattern, 'original_name', 'unbekannt')}",
                    confidence=getattr(pattern, 'confidence', 0.7)
                ))

    # Duplikate entfernen (nach Name)
    seen_names = set()
    unique_suggestions = []
    for s in suggestions:
        if s.name.lower() not in seen_names:
            seen_names.add(s.name.lower())
            unique_suggestions.append(s)

    # Nach Konfidenz sortieren
    unique_suggestions.sort(key=lambda s: s.confidence, reverse=True)

    return unique_suggestions[:6]  # Max 6 Vorschläge
