"""Issue #454: KI-Vorschläge (Dateiname, Kategorie, Zusammenfassung) in der Sprache der Oberfläche."""
from pathlib import Path

import pytest

from src import i18n
from src.core import ki_sprache
from src.core.llm_name_adapt import adapt_llm_filename
from src.core.metadata_choices import category_choices, clean_category
from tests.test_llm_metadata_extraction import provider  # noqa: F401 - Fixture

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def sprache():
    yield i18n.set_language
    i18n.set_language("de")


@pytest.mark.parametrize("einstellung, oberflaeche, erwartet", [
    ("auto", "de", "de"),
    ("auto", "en", "en"),
    ("auto", "fr", "en"),   # jede andere Sprache der Oberfläche: Englisch
    (None, "de", "de"),
    ("", "en", "en"),
    ("de", "en", "de"),
    ("en", "de", "en"),
    ("EN", "de", "en"),
    ("xx", "de", "de"),     # unbekannter Wert wie "auto"
])
def test_sprache_aus_einstellung_und_oberflaeche(einstellung, oberflaeche, erwartet):
    assert ki_sprache.sprache_aufloesen(einstellung, oberflaeche) == erwartet


def test_standard_folgt_der_oberflaeche(fresh_config, sprache):
    assert fresh_config.get(ki_sprache.KONFIG_SCHLUESSEL) == "auto"
    assert ki_sprache.ki_sprache() == "de"
    sprache("en")
    assert ki_sprache.ki_sprache() == "en"
    fresh_config.set(ki_sprache.KONFIG_SCHLUESSEL, "de")
    assert ki_sprache.ki_sprache() == "de"


def test_kategorien_in_beiden_sprachen_gleich_lang():
    de, en = ki_sprache.KATEGORIEN["de"], ki_sprache.KATEGORIEN["en"]
    assert len(de) == len(en) == 9
    assert de[0] == "Rechnung" and en[0] == "Invoice"
    assert de[-1] == "Sonstiges" and en[-1] == "Other"


# --- Prompts ----------------------------------------------------------------------

def test_deutscher_prompt_bleibt_wie_er_war(provider, fresh_config):  # noqa: F811
    name = provider._build_filename_prompt(text="text", current_filename="scan.pdf")
    assert "genau EINE von: Rechnung, Vertrag, Steuer, Versicherung, Bank, Gehalt, Arzt, Energie, Sonstiges" in name
    assert "YYYY-MM-DD_Kategorie_Beschreibung.pdf" in name
    assert '"filename": "Vorgeschlagener_Dateiname.pdf"' in name
    assert '"Sonstiges" ist nur als Kategorie' in name
    assert "ENGLISH" not in name and "Invoice" not in name
    ordner = provider._build_classification_prompt("text", ["Steuer 2026"])
    assert "Kurze Begründung (max 2 Sätze)" in ordner
    assert "ENGLISH" not in ordner and "Invoice" not in ordner


def test_englischer_dateinamen_prompt(provider, fresh_config, sprache):  # noqa: F811
    sprache("en")
    prompt = provider._build_filename_prompt(text="text", current_filename="scan.pdf")
    assert "OUTPUT LANGUAGE): ENGLISCH / ENGLISH" in prompt
    assert "genau EINE von: Invoice, Contract, Tax, Insurance, Bank, Salary, Medical, Energy, Other" in prompt
    assert "Rechnung, Vertrag" not in prompt
    assert "YYYY-MM-DD_Category_Description.pdf" in prompt
    assert '"filename": "Suggested_File_Name.pdf"' in prompt
    assert '"reason": "Short reason for the file name, in English"' in prompt
    assert '"beschreibung": "One-sentence summary, in English"' in prompt
    assert '"Other" ist nur als Kategorie in den Metadaten erlaubt, nie im Dateinamen' in prompt
    # Die Regeln für den Namen bleiben
    assert "Keine Umlaute" in prompt
    # Namen des Nutzers bleiben, wie sie sind
    assert "vorhandene Ordnernamen, Schlagwörter und Korrespondenten des Nutzers" in prompt
    # Die Anweisung steht vor dem Antwortschema
    assert prompt.index("OUTPUT LANGUAGE") < prompt.index("Antworte AUSSCHLIESSLICH")


def test_englischer_ordner_prompt_laesst_ordnernamen_stehen(provider, fresh_config, sprache):  # noqa: F811
    sprache("en")
    prompt = provider._build_classification_prompt("text", ["Steuer 2026", "Verträge"])
    assert "- Steuer 2026" in prompt and "- Verträge" in prompt
    assert "ENGLISH" in prompt
    assert "genau EINE von: Invoice, Contract" in prompt
    assert '"reason": "Short reason in English (max 2 sentences)"' in prompt
    assert '"beschreibung": "One-sentence summary of the document, in English"' in prompt


def test_einstellung_geht_vor_der_oberflaeche(provider, fresh_config, sprache):  # noqa: F811
    fresh_config.set(ki_sprache.KONFIG_SCHLUESSEL, "en")
    assert "Invoice, Contract" in provider._build_filename_prompt(text="t", current_filename="a.pdf")
    sprache("en")
    fresh_config.set(ki_sprache.KONFIG_SCHLUESSEL, "de")
    prompt = provider._build_filename_prompt(text="t", current_filename="a.pdf")
    assert "Rechnung, Vertrag" in prompt and "ENGLISH" not in prompt


def test_nebenprompts_folgen_der_sprache(fresh_config, sprache, tmp_path):
    from src.core import ki_trennen, namen_unterscheiden, ordner_vorschlaege

    ordner = tmp_path / "Belege"
    ordner.mkdir()
    assert "deutsch" in namen_unterscheiden.ki_prompt("Brief", ["a", "b"])
    assert "English" not in ki_trennen.ki_prompt(["Seite eins", "Seite zwei"])
    assert '"begruendung": "ein Satz"' in ordner_vorschlaege.ki_prompt(ordner, [tmp_path])
    sprache("en")
    assert "in English" in namen_unterscheiden.ki_prompt("Brief", ["a", "b"])
    assert "deutsch" not in namen_unterscheiden.ki_prompt("Brief", ["a", "b"])
    trennen = ki_trennen.ki_prompt(["Seite eins", "Seite zwei"])
    assert "Dokumentart im Dateinamen auf Englisch" in trennen
    assert trennen.index("auf Englisch") < trennen.index("Antworte nur mit JSON")
    assert '"begruendung": "one sentence in English"' in ordner_vorschlaege.ki_prompt(ordner, [tmp_path])


# --- Kategorien im Programm --------------------------------------------------------

def test_abgeschriebene_englische_auswahlliste_ist_keine_kategorie():
    assert clean_category("Invoice/Contract/Tax/Insurance/Bank/Salary/Medical/Energy/Other") == ""
    assert clean_category("Invoice, Contract, Tax") == ""
    assert clean_category("Invoice or Contract") == ""
    assert clean_category("Invoice") == "Invoice"
    assert clean_category("{'Other'}") == "Other"
    # Bei mehreren gewinnt eine Standardkategorie, deutsch wie englisch
    assert clean_category(["Letter", "Invoice"]) == "Invoice"
    assert clean_category(["Brief", "Rechnung"]) == "Rechnung"
    assert clean_category("Unknown") == ""


def test_auswahlliste_nimmt_die_kategorien_der_ki_sprache(fresh_config, sprache):
    assert category_choices([], [])[:2] == ["Rechnung", "Vertrag"]
    sprache("en")
    assert category_choices([], [], limit=20) == list(ki_sprache.KATEGORIEN["en"])
    # Schon vergebene deutsche Kategorien bleiben stehen, nichts wird umbenannt
    liste = category_choices(["Handwerker"], ["Rechnung", "Steuer"], limit=20)
    assert liste[:3] == ["Handwerker", "Rechnung", "Steuer"]
    assert "Invoice" in liste and "Other" in liste
    assert liste.count("Bank") == 1


def test_other_im_namen_weicht_der_eingetragenen_kategorie():
    assert adapt_llm_filename(
        "2026-03-15_Other_Sheet_Music.pdf", {"subject": "Other"}, {"subject": "Music"}
    ) == "2026-03-15_Music_Sheet_Music.pdf"
    assert adapt_llm_filename(
        "2026-03-15_Unknown_Bach.pdf", {}, {"subject": "Music"}
    ) == "2026-03-15_Music_Bach.pdf"
    # Wer "Other" selbst einträgt, behält es
    assert adapt_llm_filename(
        "2026-03-15_Other_Bach.pdf", {"subject": "Other"}, {"subject": "Other"}
    ) == "2026-03-15_Other_Bach.pdf"


# --- Einstellungen -----------------------------------------------------------------

def test_einstellungen_zeigen_und_speichern_die_ki_sprache(qtbot, fresh_config):
    from src.gui.settings_dialog import SettingsDialog

    dlg = SettingsDialog()
    qtbot.addWidget(dlg)
    combo = dlg.ki_sprache_combo
    assert [combo.itemData(i) for i in range(combo.count())] == ["auto", "de", "en"]
    assert [combo.itemText(i) for i in range(combo.count())] == ["Wie die Oberfläche", "Deutsch", "English"]
    assert combo.currentData() == "auto"
    combo.setCurrentIndex(combo.findData("en"))
    dlg._save_settings()
    assert fresh_config.get(ki_sprache.KONFIG_SCHLUESSEL) == "en"
    assert ki_sprache.ki_sprache() == "en"  # gilt sofort, ohne Neustart

    dlg2 = SettingsDialog()
    qtbot.addWidget(dlg2)
    assert dlg2.ki_sprache_combo.currentData() == "en"


def test_readme_nennt_ki_vorschlaege_nicht_mehr_als_deutsch():
    text = (ROOT / "README.en.md").read_text(encoding="utf-8")
    assert "file names, categories and summaries suggested by" not in text
    assert "Language of AI suggestions" in text
