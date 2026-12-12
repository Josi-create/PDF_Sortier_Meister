"""Hinweis, wenn die lokale KI ohne Grafikkarte rechnet (Issue #596).

Ohne passende Grafikkarte braucht ein lokales Ollama-Modell je Dokument eine
halbe bis mehrere Minuten. Wer das nicht weiss, haelt das Programm fuer
haengend. Beim ersten Analysieren einer Sitzung zeigt das Hauptfenster deshalb
ein Band mit der zu erwartenden Dauer, einem Knopf zum Wechsel des Anbieters
und „Ausblenden“ (dauerhaft).
"""

from __future__ import annotations

import threading
from typing import Callable, Optional

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from src.gui.farben import stil
from src.i18n import tr

# Konfigurationsschluessel: True = Hinweis nie mehr zeigen
KONFIG_AUS = "hinweis_ohne_grafikkarte_aus"

_sperre = threading.Lock()
_ohne_karte: Optional[bool] = None


def _ohne_passende_karte() -> bool:
    """Grafikkarten einmal je Programmlauf pruefen (nvidia-smi, Registry)."""
    global _ohne_karte
    with _sperre:
        if _ohne_karte is None:
            from src.utils import hardware

            try:
                _ohne_karte = not hardware.hat_passende_grafikkarte(hardware.detect_gpus())
            except Exception:  # noqa: BLE001 - ohne Erkennung lieber kein Hinweis
                _ohne_karte = False
        return _ohne_karte


def rechnet_lokal_ohne_grafikkarte(
    hybrid_classifier, ohne_karte: Callable[[], bool] = _ohne_passende_karte
) -> bool:
    """True, wenn die KI ein lokales Ollama ist und keine passende Grafikkarte da ist."""
    if hybrid_classifier.get_llm_provider_name() != "Ollama":
        return False  # Ollama Cloud und andere Anbieter rechnen nicht hier
    from src.ml.ollama_kontext import ist_lokal

    base_url = ""
    getter = getattr(hybrid_classifier.llm_provider, "_get_base_url", None)
    if callable(getter):
        try:
            base_url = getter()
        except Exception:  # noqa: BLE001 - dann Standard
            base_url = ""
    if not ist_lokal(base_url or "http://localhost:11434"):
        return False  # Ollama auf einem anderen Rechner: dessen Karte zaehlt
    return ohne_karte()


class HinweisOhneGrafikkarte(QFrame):
    """Gelbes Band ueber dem Arbeitsbereich."""

    anbieter_waehlen = pyqtSignal()
    ausgeblendet = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("hinweis_ohne_grafikkarte")
        stil(
            self,
            "#hinweis_ohne_grafikkarte { background-color: $gelb_flaeche; "
            "border-bottom: 1px solid $gelb_rand; }"
            " QLabel { color: $gelb_banner_text; }",
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        self.text_label = QLabel()
        self.text_label.setWordWrap(True)
        layout.addWidget(self.text_label, 1)
        self.anbieter_btn = QPushButton(tr("Ollama Cloud oder anderen Anbieter wählen"))
        self.anbieter_btn.clicked.connect(self._anbieter)
        layout.addWidget(self.anbieter_btn)
        self.ausblenden_btn = QPushButton(tr("Ausblenden"))
        self.ausblenden_btn.setToolTip(tr("Diesen Hinweis nicht mehr zeigen"))
        self.ausblenden_btn.clicked.connect(self._ausblenden)
        layout.addWidget(self.ausblenden_btn)
        self.hide()

    def zeigen(self, anzahl: int) -> None:
        from src.utils.hardware import dauer_ohne_grafikkarte

        von, bis = dauer_ohne_grafikkarte(anzahl)
        self.text_label.setText(tr(
            "Die lokale KI (Ollama) rechnet auf diesem Rechner ohne passende Grafikkarte, "
            "also auf dem Prozessor. Je Dokument dauert das eine halbe bis mehrere Minuten; "
            "für {anzahl} Dokumente rechnen Sie mit etwa {von} bis {bis} Minuten. "
            "Das Programm hängt nicht, der Zähler unten rechts zeigt den Fortschritt."
        ).format(anzahl=anzahl, von=von, bis=bis))
        self.show()

    def _anbieter(self) -> None:
        self.hide()
        self.anbieter_waehlen.emit()

    def _ausblenden(self) -> None:
        self.hide()
        self.ausgeblendet.emit()
