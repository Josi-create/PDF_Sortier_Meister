"""Issue #597: Kontoauszüge erkennen, Bausteine {monat} und {konto}, nie eine ganze Nummer im Namen.

Alle Namen und Nummern sind erfunden bzw. die üblichen Beispielnummern.
"""
from __future__ import annotations

import pytest

from src.core import kontoauszug as ka
from src.core.filename_placeholders import (
    describe_for_prompt, placeholder_values_from_metadata, render_example, render_with_values,
)

IBAN = "DE89 3704 0044 0532 0130 00"      # Beispiel-IBAN, gueltige Pruefziffer
FREMDE = "DE02 1203 0000 0000 2020 51"    # ebenso

GIRO = f"""Musterbank eG
Max Mustermann
Musterweg 5, 12345 Musterstadt
Kontoauszug 11/2026
Kontoinhaber: Max Mustermann   IBAN {IBAN}
Zeitraum 01.11.2026 - 30.11.2026
Alter Kontostand 1.000,00 EUR
Buchungstag  Valuta  Vorgang  Betrag
02.11. 02.11. Lastschrift Stadtwerke IBAN {FREMDE} 45,00-
15.11. 16.11. Gutschrift Gehalt 2.000,00+
Neuer Kontostand 2.955,00 EUR
"""


def test_giroauszug():
    auszug = ka.erkennen(GIRO)
    assert (auszug.monat, auszug.konto) == ("2026-11", "3000")


@pytest.mark.parametrize("zeitraum, monat", [
    ("Zeitraum 01.11.2026 – 30.11.2026", "2026-11"),
    ("vom 31.10.2026 bis 30.11.2026", "2026-11"),
    ("Zeitraum 01.11. - 30.11.2026", "2026-11"),
    ("Zeitraum 15.10.2026 bis zum 14.11.2026", "2026-11"),
    ("Zeitraum 02.11.2026 - 01.12.2026", "2026-11"),
    ("Zeitraum 01.10.2026 - 31.12.2026", "2026-Q4"),
    ("Zeitraum 30.06.2026 - 30.09.2026", "2026-Q3"),
    ("Zeitraum 01.01.2026 - 31.12.2026", "2026"),
    ("Zeitraum 31.12.2025 - 31.01.2026", "2026-01"),
    ("Zeitraum 15.12. - 14.01.2027", "2027-01"),
])
def test_zeitraum(zeitraum, monat):
    assert ka.erkennen(GIRO.replace("Zeitraum 01.11.2026 - 30.11.2026", zeitraum)).monat == monat


def test_ohne_zeitraum_zaehlen_die_buchungen_dann_das_auszugsdatum():
    ohne = GIRO.replace("Zeitraum 01.11.2026 - 30.11.2026", "Auszugsdatum: 02.12.2026")
    assert ka.erkennen(ohne).monat == "2026-11"
    leer = "\n".join(z for z in ohne.splitlines() if not z.startswith(("02.11.", "15.11.")))
    assert ka.erkennen(leer).monat == "2026-11"  # Auszug aus den ersten Tagen: Vormonat
    assert ka.erkennen(leer.replace("02.12.2026", "28.11.2026")).monat == "2026-11"
    assert ka.erkennen(leer.replace("Auszugsdatum: 02.12.2026", "")).monat == ""


def test_jahreswechsel_bei_buchungen_ohne_jahr():
    text = (GIRO.replace("Zeitraum 01.11.2026 - 30.11.2026", "Auszugsdatum: 04.01.2027")
            .replace("02.11. 02.11.", "02.12. 02.12.").replace("15.11. 16.11.", "15.12. 16.12."))
    assert ka.erkennen(text).monat == "2026-12"


def test_zeitraum_in_einer_buchung_zaehlt_nicht():
    text = GIRO.replace("Zeitraum 01.11.2026 - 30.11.2026\n", "").replace(
        "Gutschrift Gehalt", "Miete Zeitraum 01.01.2025 - 31.12.2025")
    assert ka.erkennen(text).monat != "2025"


def test_nie_die_iban_aus_einer_buchungszeile():
    ohne = GIRO.replace(f"   IBAN {IBAN}", "")
    assert ka.erkennen(ohne).konto == ""
    mit_nummer = ohne.replace("Kontoinhaber: Max Mustermann", "Kontonummer: 12 3456 7890")
    assert ka.erkennen(mit_nummer).konto == "7890"


def test_iban_mit_lesefehler_gilt_nicht():
    assert ka.erkennen(GIRO.replace("0130 00", "0130 01")).konto == ""
    assert ka.iban_gueltig(IBAN) and not ka.iban_gueltig("DE89 3704") and not ka.iban_gueltig("")


def test_kreditkarte_nimmt_die_karte_nicht_das_abrechnungskonto():
    text = f"""Musterbank Kreditkartenabrechnung
Kartennummer: 4111 11XX XXXX 1111
Abrechnungszeitraum 15.10.2026 - 14.11.2026
Wir buchen den Saldo von Ihrem Konto IBAN {IBAN} ab.
Belegdatum Buchungsdatum Betrag
"""
    auszug = ka.erkennen(text)
    assert (auszug.monat, auszug.konto) == ("2026-11", "1111")
    assert ka.erkennen(text.replace("11XX XXXX", "1111 1111")).konto == "1111"
    assert ka.erkennen(text.replace("Kartennummer: 4111 11XX XXXX 1111\n", "")).konto == ""


@pytest.mark.parametrize("text", [
    "", None,
    "Rechnung 4711 vom 02.11.2026, bitte auf IBAN " + IBAN + " überweisen",
    "Bitte reichen Sie einen Kontoauszug vom 30.11.2026 ein. Ihr Finanzamt",
    "Saldo und Buchungstag, aber keine Überschrift",
])
def test_kein_kontoauszug(text):
    assert ka.erkennen(text) is None


def test_name_nur_mit_schalter_und_nur_wenn_beides_sicher_ist(fresh_config):
    assert fresh_config.get("kontoauszug_namen") is True  # Issue #638: bei Neuinstallation ab Werk an
    fresh_config.set("kontoauszug_namen", False)
    assert ka.dateiname(GIRO, "Musterbank eG") == ""
    fresh_config.set("kontoauszug_namen", True)
    assert ka.dateiname(GIRO, "Musterbank eG") == "2026-11_Musterbank-eG_Konto-3000.pdf"
    assert ka.dateiname(GIRO, None) == "2026-11_Konto-3000.pdf"
    assert ka.dateiname(GIRO.replace(IBAN, ""), "Musterbank") == ""
    assert ka.dateiname("Rechnung", "Musterbank") == ""


@pytest.mark.parametrize("name, erwartet", [
    ("2026-11_Musterbank_DE89370400440532013000.pdf", "2026-11_Musterbank_3000.pdf"),
    ("DE89 3704 0044 0532 0130 00_Musterbank.pdf", "3000_Musterbank.pdf"),
    ("DE89-3704-0044-0532-0130-00.pdf", "3000.pdf"),
    ("Karte_4111-1111-1111-1111.pdf", "Karte_1111.pdf"),
    ("2026-11_Konto-532013000.pdf", "2026-11_Konto-3000.pdf"),
    ("2026-11-30_Rechnung_RE-20261130-0815.pdf", "2026-11-30_Rechnung_RE-20261130-0815.pdf"),
    ("2026-11_Musterbank_Konto-3000.pdf", "2026-11_Musterbank_Konto-3000.pdf"),
])
def test_nur_endziffern(name, erwartet):
    assert ka.nur_endziffern(name) == erwartet


def test_blosse_kontonummer_eines_auszugs():
    assert ka.nur_endziffern("2026-11_Musterbank_0532013000.pdf", GIRO) == "2026-11_Musterbank_3000.pdf"
    assert ka.nur_endziffern("2026-11_Musterbank_0532013000.pdf", "Rechnung") == "2026-11_Musterbank_0532013000.pdf"


def test_bausteine_monat_und_konto():
    muster = "{monat}_{kontakt}_{konto}"
    werte = placeholder_values_from_metadata(
        {"korrespondent": "Musterbank"}, "2026-12-02", auszug=ka.erkennen(GIRO))
    assert render_with_values(muster, werte) == "2026-11_Musterbank_3000.pdf"
    # andere Dokumente: Monat aus dem Datum, Konto aus dem Feld IBAN (nur die Endung)
    werte = placeholder_values_from_metadata({"korrespondent": "Muster GmbH", "iban": IBAN}, "2026-12-02")
    assert render_with_values(muster, werte) == "2026-12_Muster-GmbH_3000.pdf"
    werte = placeholder_values_from_metadata({"korrespondent": "Muster GmbH"}, "2026-12-02")
    assert render_with_values(muster, werte) == "2026-12_Muster-GmbH.pdf"
    assert render_example(muster) == "2024-03_Agentur-fuer-Arbeit_1234.pdf"
    prompt = describe_for_prompt(muster)
    assert "{monat}" in prompt and "letzten vier Ziffern" in prompt


def test_ganze_nummer_kommt_auch_ueber_andere_bausteine_nicht_in_den_namen():
    assert render_with_values("{datum}_{aktenzeichen}", {"datum": "2026-12-02", "aktenzeichen": IBAN}) \
        == "2026-12-02_3000.pdf"
