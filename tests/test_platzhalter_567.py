"""Issue #567: verschriebene Platzhalter wie "UNBEKNANT" gelten als leer.

Befund vom 07.12.2026: ein lokales Modell schrieb in MwSt-Satz und IBAN
"UNBEKNANT" bzw. "UNBEKNUNNT"; v0.34.0 kannte nur exakt geschriebene Platzhalter.
"""
from __future__ import annotations

import pytest

from src.core.einheiten import saeubern
from src.core.metadata_choices import clean_category
from src.core.platzhalter import ist_platzhalter
from src.gui.main_window import _bezug_metadaten
from src.ml.llm_provider import normalize_llm_metadata


@pytest.mark.parametrize("wert", [
    None, "", "   ", "-", "--", "?", "–",
    "UNBEKANNT", "Unbekannt", "UNBEKNANT", "UNBEKNUNNT", "Unbek.", "unbekant", " unbekannt. ",
    "(unbekannt)", "unknown", "Unkown", "UNKNOWN",
    "n/a", "N/A", "na", "n.a.", "k.a.", "k. A.", "keine Angabe", "Keine Angaben",
    "none", "None", "null", "NULL",
])
def test_platzhalter_wird_erkannt(wert):
    assert ist_platzhalter(wert)


@pytest.mark.parametrize("wert", [
    "Unbekannt GmbH", "Max Mustermann", "19", "7 %", "DE89 3704 0044 0532 0130 00",
    "KA", "Nanny-Service", "Energie", "Nullpunkt AG", 0, 19.0,
])
def test_echte_werte_bleiben(wert):
    assert not ist_platzhalter(wert)


def test_ki_metadaten_ohne_verschriebene_platzhalter():
    meta = normalize_llm_metadata({
        "mwst_satz": "UNBEKNANT",
        "iban": "UNBEKNUNNT",
        "korrespondent": "Unbekannt GmbH",
        "betrag_brutto": "n.a.",
        "steuerjahr": "2026",
    })
    assert "mwst_satz" not in meta
    assert "iban" not in meta
    assert "betrag_brutto" not in meta
    assert meta["korrespondent"] == "Unbekannt GmbH"
    assert meta["steuerjahr"] == "2026"


def test_chat_bezug_filtert_gleich():
    bezug = _bezug_metadaten({
        "korrespondent": "UNBEKNANT",
        "kategorie": "Rechnung",
        "steuerjahr": "k.a.",
        "betrag": "unkown",
        "betrag_brutto": "12,50",
    })
    assert bezug == {"kategorie": "Rechnung", "betrag": "12,50"}


def test_kategorie_und_einheit_filtern_gleich():
    assert clean_category("Unbek.") == ""
    assert saeubern("UNBEKNANT") == ""
    assert saeubern("Musterweg 5, Whg. 2") == "Musterweg 5, Whg. 2"
