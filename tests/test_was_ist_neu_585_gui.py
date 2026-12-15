"""„Was ist neu“ nach einem Update (Issue #585)."""

from pathlib import Path

import pytest

from src.core import was_ist_neu as kern
from src.core.was_ist_neu import SEIT, ZULETZT, abschnitte_lesen, abschnitte_seit, versionswechsel_merken
from src.gui import was_ist_neu as gui
from src.utils.config import Config
from tests.test_main_window_gui import fresh_singletons, main_window  # noqa: F401 - Fixtures

ROOT = Path(__file__).resolve().parent.parent

CHANGELOG = """# Changelog

## [Unreleased]

### Neu
- Noch in Arbeit

## [0.38.0] - 2027-02-01

### Neu
- **Zukunft**

## [0.37.1] - 2027-01-10

### Behoben
- Nur ein Fehler

## [0.37.0] - 2027-01-05

### Neu
- **Früchte** zählen (#1)

### Behoben
- Absturz weg

### Geändert
- Knopf heißt jetzt anders

### Intern
- Aufgeräumt

## [0.36.0] - 2026-12-20

### Neu
- Älteres <Absender>

## [0.35.0] - 2026-12-08

### Neu
- Schon bekannt
"""


@pytest.fixture
def changelog(tmp_path):
    datei = tmp_path / "Änderungen" / "CHANGELOG.md"
    datei.parent.mkdir()
    datei.write_text(CHANGELOG, encoding="utf-8")
    return datei


def _config(tmp_path, **werte):
    config = Config(config_path=tmp_path / "config.json")
    for name, wert in werte.items():
        config.set(name, wert)
    return config


# -- Versionswechsel --------------------------------------------------------------------------


def test_erstinstallation_zeigt_nichts_und_merkt_sich_die_version(tmp_path):
    config = _config(tmp_path)
    assert versionswechsel_merken(config, "0.36.0") is False
    # Danach setzt der Assistent den Scan-Ordner: auch der zweite Start bleibt ohne Hinweis
    config.set_scan_folder(tmp_path)
    neu_geladen = Config(config_path=tmp_path / "config.json")
    assert neu_geladen.get(ZULETZT) == "0.36.0"
    assert versionswechsel_merken(neu_geladen, "0.36.0") is False


def test_bestandsnutzer_ohne_gemerkte_version_gilt_als_update(tmp_path):
    (tmp_path / "config.json").write_text('{"scan_folder": "C:/Beispiel/Scans"}', encoding="utf-8")
    config = Config(config_path=tmp_path / "config.json")
    assert versionswechsel_merken(config, "0.36.0") is True
    assert config.get(SEIT) == "0.35.0"
    # nur einmal, auch nach dem Neuladen
    assert versionswechsel_merken(Config(config_path=tmp_path / "config.json"), "0.36.0") is False


def test_update_rueckschritt_und_gleiche_version(tmp_path):
    config = _config(tmp_path, **{ZULETZT: "0.36.0"})
    assert versionswechsel_merken(config, "0.36.0") is False
    assert versionswechsel_merken(config, "0.38.0") is True
    assert config.get(SEIT) == "0.36.0"
    assert versionswechsel_merken(config, "0.37.0") is False
    assert config.get(ZULETZT) == "0.37.0"
    assert config.get(SEIT) == "0.36.0"


def test_main_prueft_vor_assistent_und_pfad_argument():
    quelle = (ROOT / "src" / "main.py").read_text(encoding="utf-8")
    stelle = quelle.index("versionswechsel_merken(config, __version__)")
    assert stelle < quelle.index("window = MainWindow()")
    assert stelle < quelle.index("config.set_scan_folder(str(scan_target))")
    assert stelle < quelle.index("wizard = SetupWizard(window)")


# -- CHANGELOG --------------------------------------------------------------------------------


def test_alle_uebersprungenen_versionen_nur_neu_und_geaendert(changelog):
    liste = abschnitte_seit("0.35.0", "0.37.1", changelog)
    assert [a.version for a in liste] == ["0.37.1", "0.37.0", "0.36.0"]
    assert liste[0].text == ""
    assert "Früchte" in liste[1].text and "Knopf heißt" in liste[1].text
    assert "Absturz" not in liste[1].text and "Aufgeräumt" not in liste[1].text


@pytest.mark.parametrize("seit", ["", "0.36.0", "0.37.0"])
def test_ohne_neuere_version_steht_die_laufende_da(changelog, seit):
    assert [a.version for a in abschnitte_seit(seit, "0.36.0", changelog)] == ["0.36.0"]


def test_fehlende_datei(tmp_path):
    assert abschnitte_lesen(tmp_path / "fehlt.md") == []


def test_echter_changelog_nennt_die_laufende_version():
    from src.main import __version__

    assert kern.CHANGELOG_DATEI == ROOT / "CHANGELOG.md"
    assert abschnitte_seit("", __version__)[0].version == __version__
    assert abschnitte_seit("", "0.35.0")[0].text.startswith("### Neu")


def test_changelog_liegt_im_paket():
    spec = (ROOT / "pdf_sortier_meister.spec").read_text(encoding="utf-8")
    assert 'datas.append((str(ROOT_DIR / "CHANGELOG.md"), "."))' in spec


# -- Oberfläche -------------------------------------------------------------------------------


def test_dialog_zeigt_versionen_und_platzhalter_in_spitzen_klammern(qtbot, changelog):
    dialog = gui.WasIstNeuDialog(abschnitte_seit("0.35.0", "0.37.1", changelog))
    qtbot.addWidget(dialog)
    text = dialog.text.toPlainText()
    assert "Version 0.37.1" in text and "Diese Version behebt nur Fehler." in text
    assert "Älteres <Absender>" in text
    assert "Schon bekannt" not in text


def test_dialog_beginnt_oben_bei_der_neuesten_version(qtbot):
    lang = "### Neu\n" + "\n".join(f"- Punkt {i}" for i in range(200))
    dialog = gui.WasIstNeuDialog([kern.VersionsAbschnitt("0.36.0", lang)])
    qtbot.addWidget(dialog)
    dialog.show()
    leiste = dialog.text.verticalScrollBar()
    qtbot.waitUntil(lambda: leiste.maximum() > 0)
    assert leiste.value() == 0


def test_dialog_ohne_changelog(qtbot):
    dialog = gui.WasIstNeuDialog([])
    qtbot.addWidget(dialog)
    assert "nicht gefunden" in dialog.text.toPlainText()


def test_hinweis_klick_kreuz_und_menue(main_window, monkeypatch, changelog):  # noqa: F811
    monkeypatch.setattr(kern, "CHANGELOG_DATEI", changelog)
    monkeypatch.setattr("src.main.__version__", "0.37.0")
    main_window.config.set(SEIT, "0.35.0")
    hinweis, kreuz = main_window.neu_hinweis, main_window.neu_hinweis_zu
    assert hinweis.isHidden() and kreuz.isHidden()

    main_window.neu_hinweis_zeigen("0.37.0")
    assert hinweis.text() == "Neu in v0.37.0"
    assert not hinweis.isHidden() and not kreuz.isHidden()
    assert getattr(main_window, "_was_ist_neu_dialog", None) is None  # nichts öffnet sich von selbst
    kreuz.click()
    assert hinweis.isHidden() and kreuz.isHidden()
    assert getattr(main_window, "_was_ist_neu_dialog", None) is None

    main_window.neu_hinweis_zeigen("0.37.0")
    hinweis.click()
    assert hinweis.isHidden()
    dialog = main_window._was_ist_neu_dialog
    assert dialog.isVisible()
    assert "Version 0.36.0" in dialog.text.toPlainText()
    dialog.close()

    hilfe = next(a.menu() for a in main_window.menuBar().actions() if a.text() == "Hilfe")
    next(a for a in hilfe.actions() if a.text() == "Was ist neu").trigger()
    assert dialog.isVisible()
    dialog.close()


def test_englische_oberflaeche_oeffnet_die_release_seite(main_window, monkeypatch):  # noqa: F811
    geoeffnet = []
    monkeypatch.setattr(gui, "current_language", lambda: "en")
    monkeypatch.setattr(gui, "adresse_oeffnen", geoeffnet.append)
    main_window.neu_hinweis_zeigen("0.36.0")
    main_window.neu_hinweis.click()
    assert geoeffnet == ["https://github.com/Josi-create/PDF_Sortier_Meister/releases"]
    assert main_window.neu_hinweis.isHidden()
    assert getattr(main_window, "_was_ist_neu_dialog", None) is None
