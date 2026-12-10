"""Issues #109/#110: Korrespondenten im Text wiederfinden, Kategorie-Auswahl."""
from src.core.korrespondent_match import bekannter_statt_ki, find_known_korrespondent
from src.core.metadata_choices import DEFAULT_CATEGORIES, category_choices, normalize_for_field, remember_category

TEXT = (
    "Commerzbank AG - Depotauszug per 31.12.2024\n"
    "Kunde: Jonas Weber\nIhre Ansprechpartnerin: Frau Müller, Stadtwerke-Kundencenter"
)


def test_known_name_is_found_case_insensitive_as_whole_phrase():
    entries = [{"name": "Stadtwerke München", "aliases": ["SWM"]},
               {"name": "commerzbank", "aliases": []}]
    assert find_known_korrespondent(TEXT, entries) == "commerzbank"
    # "Stadtwerke" allein ist kein Alias, "Stadtwerke-Kundencenter" kein Wortgrenzen-Treffer
    assert find_known_korrespondent("Stadtwerke-Kundencenter", entries) is None
    assert find_known_korrespondent("SWM Rechnung", entries) == "Stadtwerke München"


def test_longest_match_wins_then_list_order():
    entries = [{"name": "Bank", "aliases": []},                      # zu kurz/generisch, aber 4 Zeichen
               {"name": "Commerzbank AG", "aliases": []},
               {"name": "Commerzbank", "aliases": []}]
    assert find_known_korrespondent(TEXT, entries) == "Commerzbank AG"
    # Gleich lange Treffer: der zuerst gelistete (nach Haeufigkeit) gewinnt
    entries = [{"name": "Weber", "aliases": []}, {"name": "Frau", "aliases": []}]
    assert find_known_korrespondent(TEXT, entries) == "Weber"


def test_no_text_or_short_names_give_none():
    assert find_known_korrespondent("", [{"name": "Commerzbank"}]) is None
    assert find_known_korrespondent(TEXT, [{"name": "AG"}, {"name": ""}]) is None
    assert find_known_korrespondent(TEXT, []) is None


RECHNUNG_1UND1 = (
    "Übersicht\nIhre Sammelrechnung\n1&1 Telecom GmbH\nElgendorfer Str. 57\n56410 Montabaur\n"
    "Rechnungsnummer: 151191641352\nBei Fragen: 1&1 Kundenservice 0721 96 00\n"
    "1&1 Telecom GmbH · Hauptsitz Montabaur · Amtsgericht Montabaur · HRB 22331\n"
    "Commerzbank AG · BLZ 500 400 00 · Konto 589 011 600 · IBAN DE97 5004 0000 0589 0116 00 · BIC COBADEFFXXX\n"
)


def test_bank_in_bankdaten_zeile_ist_kein_korrespondent():
    """Die Hausbank des Absenders im Rechnungsfuss wurde als Korrespondent gesetzt (1&1-Rechnung -> "Commerzbank")."""
    entries = [{"name": "Commerzbank", "aliases": []}]
    assert find_known_korrespondent(RECHNUNG_1UND1, entries) is None
    assert bekannter_statt_ki(RECHNUNG_1UND1, "1&1 Telecom GmbH", entries) is None
    assert find_known_korrespondent("Bankverbindung: Commerzbank Münster\nKonto 123", entries) is None
    # Ein Schreiben der Bank selbst nennt sie auch ausserhalb der Bankdaten
    brief = "Commerzbank AG\nFiliale Münster\nIhr Depotauszug\nCommerzbank AG · BLZ 500 400 00 · IBAN DE97 5004"
    assert find_known_korrespondent(brief, entries) == "Commerzbank"


def test_ki_absender_im_text_schlaegt_blosse_erwaehnung():
    text = "Elektro Meier GmbH\nRechnung 4711\n1 Stück Bosch Akkuschrauber 99,00 EUR\nZahlbar an die Commerzbank Münster"
    entries = [{"name": "Commerzbank", "aliases": []}, {"name": "Bosch", "aliases": []}]
    # ohne KI bleibt es beim Treffer aus dem Text
    assert bekannter_statt_ki(text, None, entries) == "Commerzbank"
    # die KI nennt den Absender, der im Dokument steht (auch ohne Rechtsform geschrieben)
    assert bekannter_statt_ki(text, "Elektro Meier GmbH", entries) is None
    assert bekannter_statt_ki(text, "Elektro  Meier", entries) is None
    # der Name der KI steht nicht im Dokument: der bekannte Korrespondent gewinnt wie bisher
    assert bekannter_statt_ki(text, "Testfirma GmbH", entries) == "Commerzbank"


def test_schreibweise_des_nutzers_schlaegt_ki_schreibweise():
    entries = [{"name": "1&1", "aliases": []}, {"name": "Stadtwerke München", "aliases": ["SWM"]}]
    assert bekannter_statt_ki(RECHNUNG_1UND1, "1&1 Telecom GmbH", entries) == "1&1"
    assert bekannter_statt_ki("SWM Rechnung der SWM Versorgungs GmbH", "SWM Versorgungs GmbH", entries) == "Stadtwerke München"
    assert bekannter_statt_ki("", "1&1", entries) is None


def test_category_choices_recent_first_then_db_then_defaults():
    assert category_choices([], []) == list(DEFAULT_CATEGORIES)[:10]
    choices = category_choices(["Liste", "Rechnung"], ["Rechnung", "Mietvertrag", "rechnung", "", "Notar"])
    assert choices[:4] == ["Liste", "Rechnung", "Mietvertrag", "Notar"]
    assert "Vertrag" in choices and len(choices) == 10
    assert choices.count("Rechnung") == 1
    assert category_choices(["A"], ["B"], limit=3) == ["A", "B", "Rechnung"]


def test_category_choices_drop_long_index_junk_but_keep_recent():
    junk = "Nebenkosten Schmutzwassergebühr"
    assert junk not in category_choices([], [junk, "Steuer"])
    assert "Drei Wort Kategorie" not in category_choices([], ["Drei Wort Kategorie"])
    # Was der Nutzer selbst verwendet hat, bleibt - egal wie lang
    assert category_choices([junk], [])[0] == junk


def test_remember_category_is_mru_and_capped():
    recent = remember_category(["Rechnung", "Vertrag"], "Liste")
    assert recent == ["Liste", "Rechnung", "Vertrag"]
    assert remember_category(recent, "vertrag") == ["vertrag", "Liste", "Rechnung"]
    assert remember_category(recent, "  ") == recent
    many = remember_category([f"K{i}" for i in range(20)], "Neu")
    assert len(many) == 15 and many[0] == "Neu"


def test_normalize_for_field_cleans_amounts_iban_year():
    assert normalize_for_field("iban", "DE89 3704 0044 0532 0130 00") == "DE89370400440532013000"
    assert normalize_for_field("betrag_brutto", "Gesamt: 1.234,56 €") == "Gesamt: 1.234,56"
    assert normalize_for_field("betrag_netto", "EUR 99,00") == "99,00"
    assert normalize_for_field("mwst_satz", "19 %") == "19"
    assert normalize_for_field("steuerjahr", "Abrechnung 2024/2025") == "2024"
    assert normalize_for_field("steuerjahr", "kein Jahr") == "kein Jahr"
    assert normalize_for_field("waehrung", "€") == "EUR"
    assert normalize_for_field("korrespondent", "  Commerzbank 	 AG ") == "Commerzbank AG"

