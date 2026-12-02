"""Issue #485: deutsche Reste in der englischen Oberfläche und die Währung aus dem Dokument."""
from pathlib import Path

import pytest

from src import i18n
from src.core import llm_activity as la
from src.gui import setup_wizard as wiz
from src.utils.hardware import GpuInfo, recommend
from tests.test_detail_panel_pattern_suggestions_gui import _panel  # noqa: F401
from tests.test_llm_metadata_extraction import provider  # noqa: F401 - Fixture

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def sprache():
    yield i18n.set_language
    i18n.set_language("de")


def _dokumente(monkeypatch, ordner):
    monkeypatch.setattr(wiz.QStandardPaths, "writableLocation", lambda loc: str(ordner))


def test_vorschlag_fuer_den_zielordner_folgt_der_sprache(monkeypatch, tmp_path, sprache):
    _dokumente(monkeypatch, tmp_path)
    assert wiz.default_target_folder() == tmp_path / "PDF-Sammlung"
    sprache("en")
    assert wiz.default_target_folder() == tmp_path / "PDF Collection"
    assert wiz.default_scan_folder() == tmp_path / "Scans"


def test_assistent_schlaegt_englischen_zielordner_vor(qtbot, fresh_config, monkeypatch, tmp_path, sprache):
    _dokumente(monkeypatch, tmp_path)
    sprache("en")
    assistent = wiz.SetupWizard()
    qtbot.addWidget(assistent)
    assert assistent.page(wiz.PAGE_TARGET_FOLDER).get_folder() == str(tmp_path / "PDF Collection")


def test_hardware_hinweis_ohne_deutsches_unbekannt(monkeypatch, sprache):
    monkeypatch.setattr("src.utils.hardware.is_apple_silicon", lambda: False, raising=False)
    karte = [GpuInfo(name="NVIDIA Beispielkarte", vram_mb=0, dedicated=True, vendor="nvidia")]
    assert "unbekannt" in recommend(karte).reason
    sprache("en")
    grund = recommend(karte).reason
    assert "unknown" in grund and "unbekannt" not in grund


def test_statuszeile_zaehlt_englisch(tmp_path, sprache):
    aktivitaet = la.LLMActivity(la.LLMTimingStore(tmp_path / "zeiten.json"))
    aktivitaet.begin(la.KIND_SUGGEST, "a.pdf", key="k")
    assert aktivitaet.describe().startswith("seit 0:0")
    sprache("en")
    text = aktivitaet.describe()
    assert text.startswith("for 0:0") and "seit" not in text


def test_platzhalter_im_datumsfeld_ist_uebersetzt(qtbot, monkeypatch, tmp_path, sprache):
    panel, _ = _panel(qtbot, monkeypatch, tmp_path)
    assert panel._metadata_inputs["buchungsdatum"].placeholderText() == "z. B. 3.5.24"
    sprache("en")
    panel_en, _ = _panel(qtbot, monkeypatch, tmp_path)
    assert panel_en._metadata_inputs["buchungsdatum"].placeholderText() == "e.g. 3.5.24"


# --- Währung -----------------------------------------------------------------------

def test_prompt_verlangt_die_waehrung_des_dokuments(provider):  # noqa: F811
    for prompt in (
        provider._build_filename_prompt(text="Total $ 120.00", current_filename="scan.pdf"),
        provider._build_classification_prompt("Total $ 120.00", ["Invoices"]),
    ):
        assert "EUR/USD oder UNBEKANNT" not in prompt
        assert "wie sie im Dokument steht" in prompt
        assert "$ = USD" in prompt and "£ = GBP" in prompt and "€ = EUR" in prompt


def test_trefferzeile_zeigt_die_waehrung_des_dokuments(qtbot, monkeypatch, tmp_path):
    panel, _ = _panel(qtbot, monkeypatch, tmp_path)
    panel.show_search_results([
        {"filename": "a.pdf", "betrag": "120.00", "waehrung": "USD"},
        {"filename": "b.pdf", "betrag": "35.50", "waehrung": "EUR"},
        {"filename": "c.pdf", "betrag": "9.99"},
    ])
    zeilen = [panel.search_results_list.item(i).text() for i in range(3)]
    assert "120.00 USD" in zeilen[0] and "EUR" not in zeilen[0]
    assert "35.50 EUR" in zeilen[1]
    # Ohne bekannte Währung steht keine erfundene da
    assert zeilen[2].splitlines()[1].strip() == "9.99"


# --- Programmname ------------------------------------------------------------------

def test_englisches_readme_nennt_den_englischen_namen():
    zeilen = (ROOT / "README.en.md").read_text(encoding="utf-8").splitlines()
    assert zeilen[0] == "# PDF Sortmeister"
    # Der deutsche Name steht nur noch dort, wo er wirklich so heißt: Erklärung oben, App im DMG
    deutsch = [z for z in zeilen if "PDF Sortier Meister" in z]
    assert len(deutsch) == 2
    assert "English name" in deutsch[0] and "DMG" in deutsch[1]
