"""Issue #638: Das Muster allein entscheidet ueber den Namen beim Ablegen.

Der Schalter "Beim Verschieben in einen Ordner" (``folder_naming_enabled``) ist
aufgeloest; bestehende Einstellungen werden beim Laden einmalig so umgeschrieben,
dass beim Ablegen dieselben Namen entstehen wie vorher. ``{text}`` (freier Name)
laesst sich mit anderen Bausteinen kombinieren, und "Kontoauszuege so benennen"
ist bei einer Neuinstallation ab Werk an.
"""
import json
from datetime import date
from pathlib import PurePath

import pytest

from src.core.filename_placeholders import (
    ai_pattern,
    describe_for_prompt,
    pattern_choices,
    placeholder_values_from_metadata,
    render_with_values,
)
from src.core.folder_naming import (
    NAME_MUSTER_VOR_638,
    build_folder_based_name,
    migrate_folder_naming_switch,
    move_template,
)

ZIEL = PurePath("Behoerden/JW 069-03-05 Arbeitsamt")
REL = "Behoerden/JW 069-03-05 Arbeitsamt"


def _load(tmp_path, data):
    from src.utils.config import Config
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return Config(config_path=path), path


def _ablegen(name_vorher: str, muster: str) -> str:
    """Was das Ablegen heute aus dem Namen macht (siehe hierhin_kopieren._ablage_namen)."""
    vorlage = move_template(muster)
    if not vorlage:
        return name_vorher
    return build_folder_based_name(
        name_vorher, ZIEL, REL, template=vorlage, initials="JW", fallback_date=date(2024, 3, 12))


# --- Migration: vier Faelle --------------------------------------------------

def test_an_ohne_ordner_bausteine_schreibt_die_ersatzvorlage_ins_muster(tmp_path):
    cfg, path = _load(tmp_path, {
        "filename_pattern": "{datum}_{kontakt}_{betreff}",
        "folder_naming_enabled": True,
    })
    assert cfg.get("filename_pattern") == "{initialen} {ordnernummern}-{datum_kompakt}-{kontakt}_{betreff}"
    assert "folder_naming_enabled" not in cfg._config
    assert cfg.get("custom_patterns") == [
        {"name": NAME_MUSTER_VOR_638, "pattern": "{datum}_{kontakt}_{betreff}"}]
    gespeichert = json.loads(path.read_text(encoding="utf-8"))
    assert "folder_naming_enabled" not in gespeichert
    # zweites Laden: nichts aendert sich mehr
    from src.utils.config import Config
    assert Config(config_path=path)._config == cfg._config


def test_an_ohne_muster_gibt_freien_namen_mit_kopf(tmp_path):
    cfg, _ = _load(tmp_path, {"filename_pattern": "", "folder_naming_enabled": True})
    assert cfg.get("filename_pattern") == "{initialen} {ordnernummern}-{datum_kompakt}-{text}"
    assert cfg.get("custom_patterns") == []  # leeres Muster wird nicht aufgehoben


def test_aus_mit_ordner_bausteinen_nimmt_sie_heraus(tmp_path):
    cfg, _ = _load(tmp_path, {
        "filename_pattern": "{initialen} {ordnernummern}-{datum}-{betreff}",
        "folder_naming_enabled": False,
    })
    assert cfg.get("filename_pattern") == "{initialen} {datum}-{betreff}"
    assert cfg.get("custom_patterns") == [
        {"name": NAME_MUSTER_VOR_638, "pattern": "{initialen} {ordnernummern}-{datum}-{betreff}"}]


@pytest.mark.parametrize("muster, an", [
    ("{ordnernummern}_{datum}_{betreff}", True),
    ("{datum}_{betreff}", False),
    ("", False),
])
def test_nichts_zu_tun(tmp_path, muster, an):
    cfg, _ = _load(tmp_path, {"filename_pattern": muster, "folder_naming_enabled": an})
    assert cfg.get("filename_pattern") == muster
    assert cfg.get("custom_patterns") == []
    assert "folder_naming_enabled" not in cfg._config


@pytest.mark.parametrize("muster", [
    "",
    "{datum}_{kontakt}_{betreff}",
    "{initialen} {datum}-{betreff}",
    "{jahr}_{kontakt}",
    "{datum_kompakt}_{text}",
])
def test_an_ohne_ordner_bausteine_ergibt_beim_ablegen_denselben_namen(muster):
    """Vorher: Name vor dem Ablegen + unsichtbare Ersatzvorlage. Jetzt: nur das Muster."""
    werte = {"datum": "2024-03-12", "kontakt": "Agentur", "betreff": "Meldung", "initialen": "JW",
             "text": "Meldung"}
    from src.core.folder_naming import DEFAULT_TEMPLATE
    vorher_name = (render_with_values(ai_pattern(muster), werte) if ai_pattern(muster)
                   else "2024-03-12_Meldung.pdf")
    vorher = build_folder_based_name(vorher_name, ZIEL, REL, template=DEFAULT_TEMPLATE,
                                     initials="JW", fallback_date=date(2024, 3, 12))
    neu, _ = migrate_folder_naming_switch(muster, True)
    neu_ki = ai_pattern(neu)
    jetzt_name = render_with_values(neu_ki, werte) if neu_ki else "2024-03-12_Meldung.pdf"
    assert _ablegen(jetzt_name, neu) == vorher


def test_muster_ohne_ordner_bausteine_aendert_beim_ablegen_nichts():
    assert _ablegen("2024-03-12_Agentur_Meldung.pdf", "{datum}_{kontakt}_{betreff}") \
        == "2024-03-12_Agentur_Meldung.pdf"


def test_abnahme_muster_mit_ordner_bausteinen():
    muster = "{initialen} {ordnernummern}-{datum_kompakt}-{betreff}"
    vorher = render_with_values(ai_pattern(muster), {"initialen": "JW", "datum": "2024-03-12",
                                                     "betreff": "Meldung"})
    assert _ablegen(vorher, muster) == "JW 069-03-05-20240312-Meldung.pdf"


# --- Freier Name kombinierbar ------------------------------------------------

@pytest.mark.parametrize("muster, erwartet", [
    ("{datum}_{text}", "{datum}_{text}"),
    ("{ordnernummern}_{datum}_{text}", "{datum}_{text}"),
    ("{text}", ""),
    ("{ordnernummern}-{text}", ""),
    (" {text} ", ""),
    ("Akte_{text}", "Akte_{text}"),
])
def test_freier_name_ist_ein_baustein_wie_die_anderen(muster, erwartet):
    assert ai_pattern(muster) == erwartet


def test_ki_prompt_erklaert_den_freien_teil():
    text = describe_for_prompt("{datum}_{text}")
    assert "{datum}_{text}" in text
    assert "- {text}:" in text
    assert "frei formuliert" in text


def test_freier_name_wird_ohne_ki_aus_der_beschreibung_gefuellt():
    werte = placeholder_values_from_metadata({"description": "Meldung zur Arbeitsuche heute"}, "2024-03-12")
    assert render_with_values("{datum}_{text}", werte) == "2024-03-12_Meldung-zur-Arbeitsuche-heute.pdf"


def test_muster_mit_freiem_namen_ergibt_eigenen_vorschlag():
    assert ("Eigenes Muster (aus Einstellungen)", "{datum}_{text}") in pattern_choices("{datum}_{text}")


# --- Kontoauszuege ab Werk an, Bestand behaelt "aus" -----------------------

def test_kontoauszuege_neuinstallation_an(tmp_path):
    from src.utils.config import Config
    assert Config(config_path=tmp_path / "neu" / "config.json").get("kontoauszug_namen") is True


def test_kontoauszuege_bestand_ohne_schluessel_bleibt_aus(tmp_path):
    cfg, path = _load(tmp_path, {"filename_pattern": "{datum}_{kontakt}"})
    assert cfg.get("kontoauszug_namen") is False
    # gespeichert, damit es auch nach dem naechsten Update so bleibt
    assert json.loads(path.read_text(encoding="utf-8"))["kontoauszug_namen"] is False


def test_kontoauszuege_bestand_mit_schluessel_behaelt_seinen_wert(tmp_path):
    cfg, _ = _load(tmp_path, {"kontoauszug_namen": True})
    assert cfg.get("kontoauszug_namen") is True
