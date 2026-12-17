"""Issue #632: Bild ohne Text - kein KI-Hinweis als Dateiname, Namensvorlage ohne KI.

Erfundene Beispiele, keine echten Dokumente.
"""
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.core.kein_inhalt import hat_lesbaren_text, ist_kein_inhalt_antwort
from src.core.pdf_analyzer import keywords_in_text
from src.utils.filename_sanitizer import sanitize_filename


# --- Erkennen ----------------------------------------------------------------

@pytest.mark.parametrize("text, erwartet", [
    ("", False),
    (None, False),
    ("  \n . , ~ ", False),
    ("- 1", True),
    ("Quittung Musterladen 12,00 EUR", True),
])
def test_hat_lesbaren_text(text, erwartet):
    assert hat_lesbaren_text(text) is erwartet


@pytest.mark.parametrize("name, beschreibung", [
    ("2026-12-16_Sonstiges_Kein-Dokumentinhalt-vorhanden;-Dokument.pdf", ""),
    ("2026-12-16_Sonstiges_Das-Dokument-ist-nicht.pdf", ""),
    ("Dokument_nicht_lesbar.pdf", ""),
    ("2026-12-16_Sonstiges.pdf", "Kein Dokumentinhalt vorhanden; Dokument kann nicht inhaltlich analysiert werden."),
    ("2026-12-16_Other.pdf", "The document is not readable."),
    ("No_readable_content.pdf", ""),
])
def test_kein_inhalt_antwort_wird_erkannt(name, beschreibung):
    assert ist_kein_inhalt_antwort(name, beschreibung)


@pytest.mark.parametrize("name, beschreibung", [
    ("2026-12-09_Quittung_Sanitaetshaus-Muster.pdf", "Quittung über 149,00 EUR"),
    ("2024-03-12_Inhaltsverzeichnis_Ordner.pdf", ""),
    ("2024-03-12_Mahnung_Muster.pdf",
     "Mahnung zur Rechnung 4711. Der Absender schreibt, die Kopie der Überweisung sei nicht lesbar "
     "gewesen und bittet um eine neue Kopie, damit die Zahlung zugeordnet werden kann."),
])
def test_echte_namen_bleiben(name, beschreibung):
    assert not ist_kein_inhalt_antwort(name, beschreibung)


# --- KI wird ohne Text nicht gefragt, Hinweis-Antworten verworfen ----------

class _Provider:
    def __init__(self, filename, beschreibung=""):
        self.aufrufe = 0
        self._antwort = SimpleNamespace(
            success=True, filename_suggestion=filename, filename_reason="KI",
            confidence=0.9, tokens_used=0, error_message="",
            metadata={"description": beschreibung},
        )

    def suggest_filename(self, **_kw):
        self.aufrufe += 1
        return self._antwort


def _classifier(provider, monkeypatch):
    from src.ml.hybrid_classifier import HybridClassifier
    hc = HybridClassifier.__new__(HybridClassifier)
    hc.llm_provider = provider
    hc.total_tokens_used = 0
    hc.last_llm_error = None
    monkeypatch.setattr(hc, "_rename_examples", lambda *_a: [], raising=False)
    monkeypatch.setattr(hc, "_similar_documents_info", lambda *_a: "", raising=False)
    return hc


def test_ohne_text_wird_die_ki_nicht_gefragt(monkeypatch):
    provider = _Provider("2026-12-16_Sonstiges_Kein-Dokumentinhalt")
    hc = _classifier(provider, monkeypatch)
    assert hc._get_llm_filename_suggestion("", "foto.jpg", [], None, None) is None
    assert provider.aufrufe == 0
    from src.ml.llm_hinweis import betrifft_nur_dokument
    assert betrifft_nur_dokument(hc.last_llm_error)  # kein Anbieterfehler, die Anzeige bleibt gruen


def test_hinweis_der_ki_wird_kein_dateiname(monkeypatch):
    provider = _Provider("2026-12-16_Sonstiges_Kein-Dokumentinhalt-vorhanden;-Dokument",
                         "Kein Dokumentinhalt vorhanden; Dokument kann nicht inhaltlich analysiert werden.")
    hc = _classifier(provider, monkeypatch)
    text = "Rueckseite Umschlag, kaum Text, Musterstrasse 1"
    assert hc._get_llm_filename_suggestion(text, "scan.pdf", [], None, None) is None
    assert provider.aufrufe == 1
    from src.ml.llm_hinweis import betrifft_nur_dokument
    assert betrifft_nur_dokument(hc.last_llm_error)


def test_semikolon_kommt_nicht_in_den_namen(monkeypatch):
    provider = _Provider("2026-12-09_Quittung;Sanitaetshaus-Muster.pdf", "Quittung über 149,00 EUR")
    hc = _classifier(provider, monkeypatch)
    vorschlag = hc._get_llm_filename_suggestion("Quittung Sanitaetshaus Muster 149,00 EUR", "scan.pdf",
                                                 [], None, None)
    assert vorschlag is not None and ";" not in vorschlag.filename


def test_vorabfrage_ohne_text_gilt_als_erledigt(tmp_path):
    from src.core.pdf_cache import PDFAnalysisResult, PDFCache
    cache = PDFCache.__new__(PDFCache)
    import threading
    cache._lock = threading.RLock()
    cache._cache = {}
    cache._llm_queued = set()
    gestartet = []
    cache.start_llm_worker = lambda: gestartet.append(True)
    bild = tmp_path / "foto.jpg"
    ergebnis = PDFAnalysisResult(pdf_path=bild)
    ergebnis.extracted_text = ""
    cache._cache[bild] = ergebnis
    assert cache._request_llm_suggestions(bild, ergebnis, dringend=True) is False
    assert gestartet == []
    assert ergebnis.llm_fetched and ergebnis.llm_suggestions == []
    assert bild not in cache._llm_queued


# --- Regelbasierter Vorschlag -------------------------------------------------

def test_schluesselwort_nur_als_ganzes_wort_oder_wortende():
    assert "vertrag" not in keywords_in_text("Sanitaetshaus Muster - Vertragslieferant aller Krankenkassen")
    assert "vertrag" in keywords_in_text("Ihr Mietvertrag vom 01.02.2026")
    assert "vertrag" in keywords_in_text("Der Vertrag beginnt am 01.02.2026")
    assert "energie" in keywords_in_text("Zählerstand 12345")  # zerlegter Umlaut


def test_zerlegte_umlaute_bleiben_als_ae_erhalten():
    assert sanitize_filename("Sanitätshaus Muster") == "Sanitaetshaus Muster.pdf"


def test_regelbasierter_vorschlag_folgt_der_namensvorlage(fresh_config, tmp_path):
    from src.gui.rename_dialog import generate_rename_suggestions
    from datetime import datetime
    fresh_config.set("filename_pattern", "{datum}_{kategorie}_{kontakt}_{betreff}", auto_save=False)
    text = "Beleg:\nMusterladen GmbH\nDatum 09.12.26\nRechnungsbetrag 149,00 EUR"
    vorschlaege = generate_rename_suggestions(
        Path(tmp_path / "scan.pdf"), extracted_text=text, keywords=["rechnung"],
        dates=[datetime(2026, 12, 9)])
    erkannt = next(s for s in vorschlaege if s.reason == "Automatisch erkannt")
    assert erkannt.name == "2026-12-09_Rechnung_Musterladen.pdf"


def test_ohne_muster_bleibt_der_regelbasierte_vorschlag(fresh_config, tmp_path):
    from src.gui.rename_dialog import generate_rename_suggestions
    from datetime import datetime
    vorschlaege = generate_rename_suggestions(
        Path(tmp_path / "scan.pdf"), extracted_text="Musterladen GmbH", keywords=["rechnung"],
        dates=[datetime(2026, 12, 9)])
    erkannt = next(s for s in vorschlaege if s.reason == "Automatisch erkannt")
    assert erkannt.name == "Rechnung Musterladen 2026-12.pdf"


# --- Hinweis im Detail-Panel -------------------------------------------------

def test_panel_zeigt_hinweis_und_knopf_bei_bild_ohne_text(qtbot, monkeypatch, tmp_path):
    from tests.test_detail_panel_pattern_suggestions_gui import _panel
    panel, _cfg = _panel(qtbot, monkeypatch, tmp_path)
    bild = tmp_path / "foto.jpg"
    bild.write_bytes(b"")
    panel._kein_text_zeigen(bild, "")
    assert not panel.kein_text_widget.isHidden()
    assert not panel.kein_text_btn.isHidden()
    assert "Kein Text gefunden" in panel.kein_text_label.text()
    panel._current_pdf = bild
    with qtbot.waitSignal(panel.bild_umwandeln_requested) as signal:
        panel.kein_text_btn.click()
    assert signal.args == [bild]

    pdf = tmp_path / "leer.pdf"
    panel._kein_text_zeigen(pdf, " ")
    assert not panel.kein_text_widget.isHidden() and panel.kein_text_btn.isHidden()
    panel._kein_text_zeigen(pdf, "Quittung Musterladen 12,00 EUR")
    assert panel.kein_text_widget.isHidden()
    panel._kein_text_zeigen(tmp_path / "brief.docx", "")
    assert panel.kein_text_widget.isHidden()
