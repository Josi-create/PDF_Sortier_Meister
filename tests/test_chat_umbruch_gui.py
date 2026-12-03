"""Chat: Fliesstext und Fragen brechen am Spaltenrand um, auch neben langen Codebloecken.

Vorher machte eine lange Codezeile (z. B. ICS-Kalenderdaten) die ganze
Antwort-Blase breiter als die Spalte. Dadurch wurde der Verlauf breiter als das
Fenster, und Fliesstext sowie die eigene Frage liefen ueber den Rand
(horizontales Scrollen noetig).
"""
from __future__ import annotations

from src.gui.chat_view import ChatView
from src.utils.config import ChatConfig


class _StubLLM:
    llm_provider = None

    def is_llm_available(self) -> bool:
        return False


ANTWORT = (
    "Einen Kalendereintrag kann ich nicht direkt anlegen, weil ich keinen Zugriff "
    "auf deinen Kalender habe. Hier sind die Termine aus dem Schreiben als Datei "
    "zum Importieren, die Erinnerung kommt jeweils einen Tag vorher.\n\n"
    "- **31.12.2026:** Dein Gasliefervertrag endet, bitte den Zaehlerstand melden "
    "und die Schlussrechnung abwarten, die innerhalb von sechs Wochen kommt.\n\n"
    "```\n"
    "BEGIN:VCALENDAR\n"
    "DESCRIPTION:Kundennummer 568.291.898-1\\, Lieferstelle Langemarckstr. 39\\, "
    "48147 Muenster. Zaehlerstand zum Vertragsende melden und Schlussrechnung pruefen\n"
    "END:VCALENDAR\n"
    "```\n\n"
    "Laut deiner Kuendigungs-Mail wird die Lieferstelle ab dem 01.01.2027 ueber einen "
    "anderen Lieferanten versorgt, das solltest du im Blick behalten."
)


def _view(qtbot, breite: int, kompakt: bool) -> ChatView:
    view = ChatView(db=None, hybrid_classifier=_StubLLM(), chat_config=ChatConfig(), kompakt=kompakt)
    qtbot.addWidget(view)
    view.resize(breite, 700)
    view.show()
    return view


def _pruefen(qtbot, view) -> None:
    frage = view._add_bubble("Bitte erstelle eine Erinnerung fuer alle Termine aus diesem Schreiben " * 3, "user")
    antwort = view._add_bubble(ANTWORT, "assistant")
    qtbot.wait(50)
    platz = view.history_scroll.viewport().width()
    # Kein horizontales Scrollen: der Verlauf passt in die Spalte
    assert view.history_scroll.horizontalScrollBar().maximum() == 0
    for bubble in (frage, antwort):
        rechts = bubble.mapTo(view.history_scroll.viewport(), bubble.rect().topRight()).x()
        assert rechts <= platz + 1
    # Der Codeblock bleibt Code (Schreibmaschinenschrift)
    assert "<pre" in antwort.text()


def test_schmale_spalte_kein_horizontales_scrollen(qtbot):
    _pruefen(qtbot, _view(qtbot, 450, kompakt=True))


def test_breiter_reiter_kein_horizontales_scrollen(qtbot):
    _pruefen(qtbot, _view(qtbot, 500, kompakt=False))
