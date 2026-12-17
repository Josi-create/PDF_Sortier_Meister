"""Issue #599: eine Namensvorlage statt zwei.

Die fruehere zweite Vorlage "Beim Verschieben" ist aufgeloest: Ordner-Bausteine
stehen im einen Muster, ``{datum}`` ist ueberall JJJJ-MM-TT, und bestehende
Vorlagen werden beim Laden der Konfiguration einmalig umgeschrieben.
"""
import json
from datetime import date
from pathlib import PurePath

import pytest

from src.core.filename_placeholders import (
    ai_pattern,
    describe_for_prompt,
    pattern_choices,
    render_with_values,
    without_keys,
)
from src.core.folder_naming import (
    DEFAULT_TEMPLATE,
    LEGACY_DEFAULT_TEMPLATE,
    NAME_ALTE_VERSCHIEBE_VORLAGE,
    NAME_ALTES_MUSTER,
    build_folder_based_name,
    convert_legacy_folder_template,
    merge_legacy_templates,
    move_template,
)

ZIEL = PurePath("Projekte/JK 069-03-05-Rohbau")
REL = "Projekte/JK 069-03-05-Rohbau"


# --- {datum} ist ueberall JJJJ-MM-TT ---------------------------------------

def test_datum_ist_beim_ablegen_iso_und_kompakt_hat_eigenen_baustein():
    name = build_folder_based_name(
        "Rechnung.pdf", ZIEL, REL, template="{ordnernummern}_{datum}_{datum_kompakt}_{text}",
        fallback_date=date(2024, 3, 12),
    )
    assert name == "069-03-05_2024-03-12_20240312_Rechnung.pdf"


def test_ohne_ordner_baustein_keine_ersatzvorlage_mehr():
    # Issue #638: das Muster allein entscheidet, ohne Ordner-Baustein aendert das Ablegen nichts
    assert move_template("") == ""
    assert move_template("{datum}_{kontakt}_{betreff}") == ""
    name = build_folder_based_name(
        "2026-05-12_Rechnung_Elektro-Beispiel.pdf", ZIEL, REL,
        template=DEFAULT_TEMPLATE, initials="JK",
    )
    assert name == "JK 069-03-05-20260512-Rechnung_Elektro-Beispiel.pdf"


# --- ai_pattern: was die KI und die Vorschlaege vor dem Ablegen sehen -------

@pytest.mark.parametrize("muster, erwartet", [
    ("{datum}_{kontakt}", "{datum}_{kontakt}"),
    ("{initialen} {ordnernummern}-{datum_kompakt}-{betreff}", "{initialen} {datum_kompakt}-{betreff}"),
    ("{ordnernummern}-{datum}_{betreff}", "{datum}_{betreff}"),
    ("{datum}_{betreff}_{ordnerpfad}", "{datum}_{betreff}"),
    ("{datum}_{ordnernummern}_{ordnerpfad}_{betreff}", "{datum}_{betreff}"),
    ("{ordnernummern}-{text}", ""),          # freier Name: KI entscheidet selbst
    ("", ""),
])
def test_ai_pattern_ohne_ordner_bausteine(muster, erwartet):
    assert ai_pattern(muster) == erwartet


def test_without_keys_laesst_fremde_platzhalter_und_text_stehen():
    assert without_keys("Akte {ordnernummern} {lieferant}", {"ordnernummern"}) == "Akte {lieferant}"


def test_ki_prompt_nennt_keine_ordner_bausteine():
    text = describe_for_prompt("{initialen} {ordnernummern}-{datum}-{betreff}", initials="JK")
    assert "ordnernummern" not in text
    assert "{initialen} {datum}-{betreff}" in text
    assert describe_for_prompt("{ordnernummern}-{text}") == ""


def test_vorschlag_vor_dem_ablegen_laesst_ordner_bausteine_weg():
    werte = {"datum": "2024-03-12", "betreff": "Rechnung", "initialen": "JK"}
    muster = ai_pattern("{initialen} {ordnernummern}-{datum}-{betreff}")
    assert render_with_values(muster, werte) == "JK 2024-03-12-Rechnung.pdf"
    # auch ohne den Umweg bleibt kein Ordner-Baustein und kein doppeltes Trennzeichen stehen
    assert render_with_values("{ordnernummern}_{datum}_{betreff}", werte) == "2024-03-12_Rechnung.pdf"


def test_pattern_choices_ohne_ordner_bausteine_und_ohne_freien_namen():
    # ergibt ohne Ordnernummern die eingebaute Vorlage -> kein zweiter Eintrag
    eingebaut = [p for _n, p in pattern_choices("")]
    assert [p for _n, p in pattern_choices("{ordnernummern}_{datum}_{kategorie}_{kontakt}_{betreff}")] \
        == eingebaut
    assert [p for _n, p in pattern_choices("{ordnernummern}-{text}")] == eingebaut
    eigene = pattern_choices("", [("Akte", "{ordnernummern} {jahr}_{betreff}"), ("Frei", "{text}")])
    assert ("Akte", "{jahr}_{betreff}") in eigene
    assert all(name != "Frei" for name, _p in eigene)


# --- move_template: die eine Vorlage beim Ablegen --------------------------

@pytest.mark.parametrize("muster, erwartet", [
    ("{initialen} {ordnernummern}-{datum_kompakt}-{betreff}_{kontakt}",
     "{initialen} {ordnernummern}-{datum_kompakt}-{text}"),
    ("{ordnernummern}_{datum}_{kontakt}_{betreff}", "{ordnernummern}_{datum}_{text}"),
    ("{datum}_{betreff}_{ordnerpfad}", "{datum}_{text}_{ordnerpfad}"),
    ("{ordnernummern}-{text}", "{ordnernummern}-{text}"),
    ("{kontakt}_{ordnernummern}_{betreff}", "{text}_{ordnernummern}"),
    ("{ordnernummern}-{kontakt}_{datum}_{betreff}", "{ordnernummern}-{text}"),
    ("{initialen} {ordnernummern}-{datum}", "{initialen} {ordnernummern}-{datum}"),
    ("{jahr}_{ordnernummern}_{betreff}", "{jahr}_{ordnernummern}_{text}"),
])
def test_move_template(muster, erwartet):
    assert move_template(muster) == erwartet


@pytest.mark.parametrize("muster, name_vorher, erwartet", [
    # Name vorher = Muster ohne Ordner-Bausteine; beim Ablegen kommen sie an ihre Stelle
    ("{initialen} {ordnernummern}-{datum_kompakt}-{betreff}",
     "JK 20260512-Rechnung.pdf", "JK 069-03-05-20260512-Rechnung.pdf"),
    ("{ordnernummern}_{datum}_{kontakt}_{betreff}",
     "2026-05-12_Elektro-Beispiel_Rechnung.pdf", "069-03-05_2026-05-12_Elektro-Beispiel_Rechnung.pdf"),
    ("{datum}_{betreff}_{ordnerpfad}",
     "2026-05-12_Rechnung.pdf", "2026-05-12_Rechnung_Projekte-JK 069-03-05-Rohbau.pdf"),
    # Vorlage ohne Datum und ohne Initialen: beides bleibt im Namen stehen (nichts geht verloren)
    ("{ordnernummern}-{kontakt}_{betreff}",
     "JK 2026-05-12 Brief.pdf", "069-03-05-JK 2026-05-12 Brief.pdf"),
    # festes Wort am Anfang wird nicht verdoppelt
    ("Akte {ordnernummern} {betreff}", "Akte Rechnung.pdf", "Akte 069-03-05 Rechnung.pdf"),
    # {jahr} am Anfang bleibt das Jahr aus dem Namen (kann das Steuerjahr sein)
    ("{jahr}_{ordnernummern}_{betreff}", "2025_Spendenquittung.pdf", "2025_069-03-05_Spendenquittung.pdf"),
])
def test_ablegen_setzt_ordner_bausteine_in_den_vorhandenen_namen(muster, name_vorher, erwartet):
    name = build_folder_based_name(
        name_vorher, ZIEL, REL, template=move_template(muster), initials="JK",
        fallback_date=date(2026, 5, 12),
    )
    assert name == erwartet


def test_fuehrendes_datum_wird_nicht_als_jahr_zerrissen():
    """Vorlage mit {jahr} vorn, im Feld steht noch ein Name mit vollem Datum: nichts geht verloren."""
    name = build_folder_based_name(
        "2026-05-12_Brief.pdf", ZIEL, REL, template=move_template("{jahr}_{ordnernummern}_{betreff}"),
        fallback_date=date(2026, 5, 12),
    )
    assert name == "2026_069-03-05_2026-05-12_Brief.pdf"


# --- Zusammenlegen der alten Vorlagen --------------------------------------

def test_alte_verschiebe_vorlage_wird_auf_die_gemeinsamen_bausteine_umgeschrieben():
    assert convert_legacy_folder_template("{initialen} {ordnernummern}-{datum}-{text}") == \
        "{initialen} {ordnernummern}-{datum_kompakt}-{text}"
    assert convert_legacy_folder_template("{datum_iso}_{ordnerpfad}_{text}") == "{datum}_{ordnerpfad}_{text}"
    # beide in einer Vorlage: nicht nacheinander ersetzen
    assert convert_legacy_folder_template("{datum}-{datum_iso}") == "{datum_kompakt}-{datum}"


@pytest.mark.parametrize("muster, vorlage, an, erwartet, gemerkt", [
    # Vorgabe: nichts zu tun, egal ob an oder aus
    ("{datum}_{kontakt}", LEGACY_DEFAULT_TEMPLATE, True, "{datum}_{kontakt}", []),
    ("", LEGACY_DEFAULT_TEMPLATE, False, "", []),
    ("{datum}_{kontakt}", "", True, "{datum}_{kontakt}", []),
    # eigene Vorlage, eingeschaltet: wird die Namensvorlage, das alte Muster bleibt gemerkt
    ("{datum}_{kontakt}_{betreff}", "{ordnernummern}_{datum_iso}_{text}", True,
     "{ordnernummern}_{datum}_{kontakt}_{betreff}",
     [(NAME_ALTES_MUSTER, "{datum}_{kontakt}_{betreff}")]),
    ("{initialen}_{datum}_{betreff}", "{initialen} {ordnernummern} {datum} {text}", True,
     "{initialen} {ordnernummern} {datum_kompakt} {betreff}",
     [(NAME_ALTES_MUSTER, "{initialen}_{datum}_{betreff}")]),
    # {jahr} hat die alte Vorlage nie abgeschnitten: es bleibt im Namen
    ("{jahr}_{kontakt}", "{ordnernummern}_{text}", True, "{ordnernummern}_{jahr}_{kontakt}",
     [(NAME_ALTES_MUSTER, "{jahr}_{kontakt}")]),
    # nur Initialen und Datum im KI-Muster: nichts Inhaltliches, {text} bleibt
    ("{initialen} {datum}", "{ordnernummern}-{text}", True, "{ordnernummern}-{text}",
     [(NAME_ALTES_MUSTER, "{initialen} {datum}")]),
    # kein KI-Muster: {text} bleibt, die KI entscheidet weiter frei
    ("", "{ordnernummern}-{text}", True, "{ordnernummern}-{text}", []),
    # ausgeschaltet: Muster bleibt, die eigene Vorlage wird aufgehoben
    ("{datum}_{kontakt}", "{ordnerpfad}_{datum}_{text}", False, "{datum}_{kontakt}",
     [(NAME_ALTE_VERSCHIEBE_VORLAGE, "{ordnerpfad}_{datum_kompakt}_{kontakt}")]),
    # Vorlage ohne {text}: nicht verbindbar, nur aufheben
    ("{datum}_{kontakt}", "{initialen} {ordnernummern}-{datum}", True, "{datum}_{kontakt}",
     [(NAME_ALTE_VERSCHIEBE_VORLAGE, "{initialen} {ordnernummern}-{datum_kompakt}")]),
])
def test_merge_legacy_templates(muster, vorlage, an, erwartet, gemerkt):
    assert merge_legacy_templates(muster, vorlage, an) == (erwartet, gemerkt)


@pytest.mark.parametrize("muster, vorlage, ki_name", [
    ("{datum}_{kontakt}_{betreff}", "{ordnernummern}_{datum_iso}_{text}", "2026-05-12_Elektro-Beispiel_Rechnung"),
    ("{datum}_{kontakt}_{betreff}", "{initialen} {ordnernummern}-{datum}-{text}-{ordnerpfad}",
     "2026-05-12_Elektro-Beispiel_Rechnung"),
    ("", "{ordnernummern}-{datum_iso}-{text}", "2026-05-12_Rechnung_Elektro-Beispiel"),
])
def test_zusammengelegte_vorlage_legt_alte_dateien_gleich_ab(muster, vorlage, ki_name):
    """Derselbe Name aus dem Feld ergibt nach dem Zusammenlegen denselben abgelegten Namen."""
    # so hat die alte Verschiebe-Vorlage gerechnet: {datum} kompakt, {datum_iso} ISO
    tag = date(2026, 5, 12)
    text = ki_name[len("2026-05-12_"):]
    frueher = vorlage.format(
        initialen="JK", ordnernummern="069-03-05", ordnerpfad="Projekte-JK 069-03-05-Rohbau",
        datum=tag.strftime("%Y%m%d"), datum_iso=tag.isoformat(), text=text,
    ) + ".pdf"
    neu, _gemerkt = merge_legacy_templates(muster, vorlage, True)
    heute = build_folder_based_name(ki_name + ".pdf", ZIEL, REL, template=move_template(neu), initials="JK")
    assert heute == frueher


# --- Konfiguration: einmalig, nichts verloren, kein zweites Mal -------------

def _load(tmp_path, data):
    from src.utils.config import Config
    path = tmp_path / "config.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    cfg = Config.__new__(Config)
    cfg.config_path = path
    cfg._config = {}
    cfg.load()
    return cfg, path


def test_config_legt_die_vorlagen_einmalig_zusammen(tmp_path):
    cfg, path = _load(tmp_path, {
        "filename_pattern": "{datum}_{kontakt}_{betreff}",
        "folder_naming_enabled": True,
        "folder_naming_template": "{ordnernummern}_{datum}_{text}",
        "custom_patterns": [{"name": "Mieter", "pattern": "{jahr}_{kontakt}_Miete"}],
    })
    assert cfg.get("filename_pattern") == "{ordnernummern}_{datum_kompakt}_{kontakt}_{betreff}"
    assert "folder_naming_enabled" not in cfg._config  # Issue #638: Schalter aufgeloest
    assert "folder_naming_template" not in cfg._config
    # nichts verloren: gespeichertes Muster bleibt, das bisherige KI-Muster kommt dazu
    assert cfg.get("custom_patterns") == [
        {"name": "Mieter", "pattern": "{jahr}_{kontakt}_Miete"},
        {"name": NAME_ALTES_MUSTER, "pattern": "{datum}_{kontakt}_{betreff}"},
    ]
    gespeichert = json.loads(path.read_text(encoding="utf-8"))
    assert "folder_naming_template" not in gespeichert
    assert gespeichert["filename_pattern"] == "{ordnernummern}_{datum_kompakt}_{kontakt}_{betreff}"

    # zweites Laden derselben Datei: nichts aendert sich mehr, {datum_kompakt} bleibt
    from src.utils.config import Config
    nochmal = Config.__new__(Config)
    nochmal.config_path = path
    nochmal._config = {}
    nochmal.load()
    assert nochmal._config == cfg._config
    assert json.loads(path.read_text(encoding="utf-8")) == gespeichert


def test_config_mit_vorgabe_bleibt_bis_auf_den_alten_schluessel_gleich(tmp_path):
    cfg, path = _load(tmp_path, {
        "filename_pattern": "{datum}_{kontakt}",
        "folder_naming_enabled": True,
        "folder_naming_template": LEGACY_DEFAULT_TEMPLATE,
    })
    # Issue #638: Das Ergaenzen war an, das Muster hat keinen Ordner-Baustein - die
    # bisherige Ersatzvorlage steht jetzt im Muster
    assert cfg.get("filename_pattern") == "{initialen} {ordnernummern}-{datum_kompakt}-{kontakt}"
    assert [g["pattern"] for g in cfg.get("custom_patterns")] == ["{datum}_{kontakt}"]
    assert "folder_naming_template" not in json.loads(path.read_text(encoding="utf-8"))


def test_config_ausgeschaltet_hebt_eigene_vorlage_als_muster_auf(tmp_path):
    cfg, _ = _load(tmp_path, {
        "filename_pattern": "",
        "folder_naming_enabled": False,
        "folder_naming_template": "{ordnerpfad} {datum_iso} {text}",
        "custom_patterns": [{"name": NAME_ALTE_VERSCHIEBE_VORLAGE, "pattern": "{jahr}"}],
    })
    assert cfg.get("filename_pattern") == ""
    assert "folder_naming_enabled" not in cfg._config
    # der Name war schon vergeben: die aufgehobene Vorlage bekommt eine Nummer
    assert cfg.get("custom_patterns")[-1] == {
        "name": NAME_ALTE_VERSCHIEBE_VORLAGE + " 2", "pattern": "{ordnerpfad} {datum} {text}",
    }


def test_neue_config_ohne_alten_schluessel_wird_nicht_angefasst(tmp_path):
    from src.utils.config import Config
    assert "folder_naming_template" not in Config.DEFAULTS
    daten = {"filename_pattern": "{ordnernummern}_{datum}_{betreff}", "kontoauszug_namen": False}
    cfg, path = _load(tmp_path, daten)
    assert cfg.get("filename_pattern") == "{ordnernummern}_{datum}_{betreff}"
    assert json.loads(path.read_text(encoding="utf-8")) == daten
