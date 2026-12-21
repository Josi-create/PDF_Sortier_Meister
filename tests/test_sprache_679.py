"""Sprachwechsel für den Ersatznamen und die Seiten der Fundstellen (#679)."""
import pytest

from src.core.pdf_analyzer import PDFAnalyzer
from src.gui.chat_view import ChatView
from src.gui.search_view import stellen_beschriftung
from src.i18n import current_language, set_language
from src.rag.retrieval import RetrievedDoc


@pytest.mark.parametrize("sprache, name, seite", [
    ("de", "Dokument", "S. 3"),
    ("en", "Document", "p. 3"),
])
def test_ersatzname_und_seiten(tmp_path, sprache, name, seite):
    vorher = current_language()
    try:
        set_language(sprache)
        pdf = PDFAnalyzer(tmp_path / "scan.pdf")
        assert pdf.suggest_filename(text="", keywords=[], dates=[]) == name + ".pdf"
        assert stellen_beschriftung({"typ": "pdf"}, 3) == seite
        quelle = RetrievedDoc(index=1, file_path="scan.pdf", filename="scan.pdf",
                              text_snippet="", rank=1, seite=3, kategorie="Rechnung")
        eintrag = ChatView._quellen_eintrag(None, quelle)
        assert eintrag.text() == f"D1: scan.pdf  ({seite})  (Rechnung)"
    finally:
        set_language(vorher)
