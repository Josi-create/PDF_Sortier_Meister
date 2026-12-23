"""Regression #696: Die Summe ist unabhängig vom Kontextfenster des Modells."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.rag.rag_controller import RAGController
from src.rag.rechnungssumme import summenfrage
from src.utils.config import ChatConfig


FRAGE = "Wie viel habe ich insgesamt laut meinen Rechnungen für Kfz-Versicherung bezahlt?"


def beleg(n, betrag):
    return f"Beitragsmitteilung Kfz\nBelegnummer R-{n}\nTeilkasko 10,00 EUR\nGesamtbetrag\n{betrag} EUR"


def controller(texte, **felder):
    treffer = [{"id": n, "name": f"{n}.pdf", "pfad": f"/demo/{n}.pdf"} for n in range(len(texte))]
    index = Mock()
    index.suche.return_value = {"treffer": treffer, "gesamt": len(texte), **felder}
    index.volltext.side_effect = lambda n, limit: texte[n][:limit]
    return RAGController(SimpleNamespace(suchindex=index), Mock(), ChatConfig(max_context_docs=6))


def test_sechs_aus_61_nur_teilsumme():
    texte = [beleg(n, b) for n, b in enumerate(("55,20", "49,20", "51,20", "49,20", "55,20", "55,20"))]
    chat = controller(texte, gesamt=61)
    antwort = chat.ask(FRAGE)
    assert "Teilsumme: 315,20 €" in antwort.answer_text
    assert "6 von 61" in antwort.answer_text
    assert len(antwort.citations) == 6
    assert antwort.lokal_berechnet and not antwort.used_llm
    assert not chat.llm_provider.mock_calls
    texte[0] = beleg(0, "55,21")
    assert "315,21 €" in chat.ask(FRAGE).answer_text


def test_vollstaendig_mit_kopie_und_gleichen_monatsbetraegen():
    texte = [beleg(i, f"{47 + 2 * (i // 12)},20") for i in range(60)]
    texte.append(" ".join(texte[-1].split()))
    chat = controller(texte)
    antwort = chat.ask(FRAGE)
    chat.db.suchindex.suche.assert_called_once_with("Kfz Versicherung", anzahl=200)
    assert "3.072,00 €" in antwort.answer_text
    assert "60 Belege gezählt" in antwort.answer_text
    assert "nicht erneut gezählt: [61]" in antwort.answer_text
    assert len(antwort.retrieved_docs) == len(antwort.citations) == 61
    assert antwort.citations[-1].file_path == "/demo/60.pdf"
    assert not chat.llm_provider.mock_calls


def test_fehlende_mehrdeutige_betraege_und_widersprueche():
    chat = controller([
        beleg(1, "1.200,10"), beleg(2, "-11,05"), "Belegnummer R-3",
        beleg(4, "22,00") + "\nEndbetrag 33,00 EUR", beleg(5, "21,50"), beleg(5, "22,00"),
        "Gesamtbetrag 50,00 EUR", beleg(7, "9,999"),
    ])
    text = chat.ask(FRAGE).answer_text
    assert "Teilsumme: 1.189,05 €" in text
    assert "nicht gezählt: [3] [4] [5] [6] [7] [8]" in text


@pytest.mark.parametrize("flag", ["mehr", "ersatz"])
def test_begrenzte_suche_bleibt_teilsumme(flag):
    assert "Teilsumme" in controller([beleg(1, "0,10")], **{flag: True}).ask(FRAGE).answer_text


@pytest.mark.parametrize("frage", ["Wie viel habe ich für Strom im Mai bezahlt?",
                                   "Wie viel habe ich für Strom und Gas bezahlt?",
                                   "Wie viel habe ich 2025 für Strom bezahlt?", "Was ist eine Versicherung?"])
def test_andere_fragen_nicht_umleiten(frage):
    assert not summenfrage(frage)


def test_suchfehler_keine_geschaetzte_summe():
    chat = controller([])
    chat.db.suchindex.suche.side_effect = OSError("Index fehlt")
    assert "Index fehlt" in chat.ask(FRAGE).answer_text
    assert not chat.llm_provider.mock_calls


def test_lokale_antwort_mit_quellenlink(qtbot, tmp_path, fresh_config):
    from PyQt6.QtWidgets import QLabel
    from src.gui.chat_view import ChatView
    from src.utils.database import Database

    view = ChatView(db=Database(db_path=str(tmp_path / "chat.db")),
                    hybrid_classifier=SimpleNamespace(is_llm_available=lambda: False),
                    chat_config=ChatConfig())
    qtbot.addWidget(view)
    view._zeige_antwort(controller([beleg(1, "55,20")]).ask(FRAGE))
    assert any("55,20" in label.text() and 'href="1"' in label.text() for label in view.findChildren(QLabel))
