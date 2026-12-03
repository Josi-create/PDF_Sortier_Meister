"""KI-Felder gegen den Dokumenttext pruefen (Issue #542).

Befund aus dem Vergleichstest #491: Mit einem kleinen lokalen Modell kam bei der
Demo-Stromabrechnung als Netto die Zeile "Verbrauch" und als Einheit die Anschrift
der Stadtwerke aus dem Briefkopf heraus.
"""
import pytest

from src.ml.llm_provider import LLMProvider, drop_implausible_netto, fix_einheit

from tests.test_document_date import STROMABRECHNUNG


# --- Netto ---------------------------------------------------------------------

def test_netto_aus_einzelposten_faellt_weg():
    md = {"betrag_netto": "1116.63", "betrag_brutto": "1259.43", "korrespondent": "Stadtwerke"}
    assert drop_implausible_netto(md, STROMABRECHNUNG) == {"betrag_brutto": "1259.43", "korrespondent": "Stadtwerke"}


@pytest.mark.parametrize("netto, brutto, text", [
    ("100.00", "119.00", "Zwischensumme 100,00\nMwSt 19 % 19,00\nGesamt 119,00"),  # Satz passt
    ("100.00", "107.00", "Bücher 100,00 EUR, Gesamt 107,00 EUR"),                    # 7 % passt
    ("1.234,50", "1.469,06", "Gesamt 1.469,06 EUR"),                                # deutsche Schreibweise
    ("80.00", "100.00", "Nettobetrag 80,00 EUR, gemischte Sätze"),                  # Wort netto
    ("80.00", "100.00", "Summe zzgl. MwSt."),
    ("80.00", "100.00", "Subtotal 80.00 USD"),
    ("50.00", "50.00", "Kleinunternehmer nach § 19 UStG, Betrag 50,00 EUR"),        # ein Betrag fuer beides
    (100, 119, "Gesamt 119"),                                                       # Zahlen statt Text
])
def test_plausibles_netto_bleibt(netto, brutto, text):
    md = {"betrag_netto": netto, "betrag_brutto": brutto}
    assert drop_implausible_netto(md, text) == md


def test_netto_groesser_als_brutto_faellt_weg():
    md = {"betrag_netto": "200", "betrag_brutto": "119"}
    assert "betrag_netto" not in drop_implausible_netto(md, "Nettobetrag 200")


def test_netto_ohne_brutto_braucht_das_wort():
    assert "betrag_netto" in drop_implausible_netto({"betrag_netto": "80"}, "Netto 80,00")
    assert "betrag_netto" not in drop_implausible_netto({"betrag_netto": "80"}, "Verbrauch 80,00")


def test_netto_ohne_text_unveraendert():
    md = {"betrag_netto": "1116.63", "betrag_brutto": "1259.43"}
    assert drop_implausible_netto(md, None) == md
    assert drop_implausible_netto({"subject": "Rechnung"}, "x") == {"subject": "Rechnung"}
    assert drop_implausible_netto("kein dict", "x") == "kein dict"


# --- Einheit -------------------------------------------------------------------

def test_einheit_aus_briefkopf_wird_durch_verbrauchsstelle_ersetzt():
    md = {"einheit": "Am Wasserturm 3", "korrespondent": "Stadtwerke Musterstadt GmbH"}
    assert fix_einheit(md, STROMABRECHNUNG)["einheit"] == "Lindenstraße 8"


@pytest.mark.parametrize("ki", ["Lindenstraße 8", "Lindenstr. 8", "Lindenstraße 8 Whg 2"])
def test_einheit_mit_genannter_verbrauchsstelle_bleibt(ki):
    md = {"einheit": ki}
    assert fix_einheit(md, STROMABRECHNUNG) == md


def test_fehlende_einheit_wird_aus_dem_text_ergaenzt():
    assert fix_einheit({}, STROMABRECHNUNG) == {"einheit": "Lindenstraße 8"}


@pytest.mark.parametrize("zeile, strasse", [
    ("Lieferanschrift: Gartenweg 12 · 12345 Musterstadt", "Gartenweg 12"),
    ("Abnahmestelle: Musterweg 5 Whg 2 12345 Musterstadt", "Musterweg 5 Whg 2"),
    ("Mietobjekt: Beispielallee 7, EG links", "Beispielallee 7"),
])
def test_andere_beschriftungen(zeile, strasse):
    text = f"Firma GmbH\nIrgendwo 1\n\nRechnung\n{zeile}\nBetrag 10,00"
    assert fix_einheit({"einheit": "Irgendwo 1"}, text)["einheit"] == strasse


def test_einheit_nur_im_briefkopf_faellt_weg():
    text = ("Stadtwerke Musterstadt GmbH\nAm Wasserturm 3 - 12345 Musterstadt\n\nHerrn\nMax Mustermann\n"
            "Beispielallee 7\n\nRechnung Strom\nBetrag 100,00 EUR\n"
            "Stadtwerke Musterstadt GmbH - Am Wasserturm 3 - IBAN DE00")
    md = {"einheit": "Am Wasserturm 3", "korrespondent": "Stadtwerke Musterstadt GmbH"}
    assert "einheit" not in fix_einheit(md, text)


def test_einheit_im_fliesstext_bleibt():
    text = "Hausverwaltung Beispiel\nPostfach 1\n\nSehr geehrte Damen und Herren,\nfür das Haus Musterweg 5 rechnen wir ab."
    md = {"einheit": "Musterweg 5", "korrespondent": "Hausverwaltung Beispiel"}
    assert fix_einheit(md, text) == md


def test_einheit_ohne_text_unveraendert():
    md = {"einheit": "Am Wasserturm 3"}
    assert fix_einheit(md, None) == md
    assert fix_einheit("kein dict", "x") == "kein dict"


# --- Zusammenspiel in der Antwortverarbeitung ------------------------------------

def test_antwort_der_demo_wird_bereinigt():
    antwort = """{"filename": "2026-01-31_Stromrechnung_Mustermann.pdf", "confidence": 0.95,
      "metadata": {"category": "Rechnung", "korrespondent": "Stadtwerke Musterstadt GmbH",
        "betrag_netto": "1116.63", "betrag_brutto": "1259.43", "waehrung": "EUR",
        "steuerjahr": "2025", "einheit": "Am Wasserturm 3", "einheit_kennung": "400 123 456"}}"""
    data, fehler = LLMProvider._parse_json_response(None, antwort, STROMABRECHNUNG)
    assert fehler is None
    md = data["metadata"]
    assert "betrag_netto" not in md
    assert md["betrag_brutto"] == "1259.43"
    assert md["einheit"] == "Lindenstraße 8"
    assert md["einheit_kennung"] == "400 123 456"
