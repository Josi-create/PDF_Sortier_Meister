"""Issue #408: Tests fassen weder die Programmdaten des Nutzers noch seine Registry an.

``conftest.py`` lenkt das Datenverzeichnis fuer alle Tests in einen Temp-Ordner und haengt
einen Waechter ein, der jeden Zugriff auf das echte Verzeichnis scheitern laesst. Hier steht,
dass beides wirkt - sonst fiele ein Rueckfall erst im Protokoll des Nutzers auf.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import sys
from pathlib import Path

import pytest

from tests import conftest


def _unter(pfad, ordner) -> bool:
    pfad = os.path.normcase(os.path.abspath(str(pfad)))
    ordner = os.path.normcase(os.path.abspath(str(ordner)))
    return pfad == ordner or pfad.startswith(ordner + os.sep)


@pytest.fixture
def verstoesse_erwartet():
    """Die Tests hier loesen den Waechter mit Absicht aus; danach gilt die Liste wieder als leer."""
    yield conftest.waechter_verstoesse
    del conftest.waechter_verstoesse[:]


def test_datenverzeichnis_liegt_im_temp_und_ist_leer(programmdaten_im_temp):
    from src.utils.platform_paths import get_app_data_dir

    assert not programmdaten_im_temp.exists()          # eigener Ordner, noch nicht angelegt
    ordner = get_app_data_dir()
    assert ordner == programmdaten_im_temp and list(ordner.iterdir()) == []
    assert not _unter(ordner, conftest.ECHTER_DATENORDNER)


def test_fabriken_legen_ihre_dateien_im_testordner_an(programmdaten_im_temp):
    from src.utils.config import get_config
    from src.utils.database import get_database
    from src.utils.explorer_integration import _launcher_cmd_path

    cfg = get_config()
    cfg.set("scan_folder", "irgendwo")
    assert cfg.config_path == programmdaten_im_temp / "config.json" and cfg.config_path.is_file()
    assert _unter(cfg.database_path, programmdaten_im_temp)
    get_database()
    assert cfg.database_path.is_file()
    assert _launcher_cmd_path() == programmdaten_im_temp / "launcher.cmd"


def test_jeder_test_beginnt_mit_frischer_konfiguration():
    """Was der vorige Test gesetzt hat, ist weg: neue Instanz, neuer Ordner."""
    from src.utils.config import get_config

    assert get_config().get("scan_folder") != "irgendwo"


def test_protokoll_schreibt_nicht_ins_echte_verzeichnis():
    from src.utils.logging_config import get_logger

    get_logger("test_408").info("Zeile aus einem Test")
    dateien = [
        Path(h.baseFilename)
        for h in logging.getLogger("pdf_sortier_meister").handlers
        if isinstance(h, logging.FileHandler)
    ]
    assert dateien, "das Protokoll hat in Tests einen Datei-Handler (im Temp-Ordner)"
    for datei in dateien:
        assert not _unter(datei, conftest.ECHTER_DATENORDNER)


@pytest.mark.parametrize("name", ["config.json", "logs/pdf_sortier_meister.log", "history.db"])
def test_waechter_laesst_zugriffe_auf_das_echte_verzeichnis_scheitern(name, verstoesse_erwartet):
    echt = conftest.ECHTER_DATENORDNER / name
    with pytest.raises(AssertionError, match="echten Programmdaten"):
        open(echt, encoding="utf-8")                   # auch nur Lesen
    with pytest.raises(AssertionError, match="echten Programmdaten"):
        open(echt, "a", encoding="utf-8")
    with pytest.raises(AssertionError, match="echten Programmdaten"):
        sqlite3.connect(str(echt))
    with pytest.raises(AssertionError, match="echten Programmdaten"):
        os.mkdir(conftest.ECHTER_DATENORDNER / "neu")
    assert len(verstoesse_erwartet) == 4


def test_waechter_laesst_andere_ordner_in_ruhe(tmp_path, verstoesse_erwartet):
    nachbar = tmp_path / (conftest.ECHTER_DATENORDNER.name + "_Kopie äöü")
    nachbar.mkdir()
    (nachbar / "config.json").write_text("{}", encoding="utf-8")
    assert (nachbar / "config.json").read_text(encoding="utf-8") == "{}"
    assert verstoesse_erwartet == []


@pytest.mark.skipif(sys.platform != "win32", reason="Die Registry gibt es nur unter Windows")
def test_waechter_laesst_schreiben_in_die_registry_scheitern(verstoesse_erwartet):
    import winreg

    schluessel = r"Software\Classes\PDFSM_Test_408"
    with pytest.raises(AssertionError, match="Registry"):
        winreg.CreateKey(winreg.HKEY_CURRENT_USER, schluessel)
    with pytest.raises(AssertionError, match="Registry"):
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, schluessel)
    with pytest.raises(FileNotFoundError):             # nichts angelegt; Lesen bleibt erlaubt
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, schluessel)
    assert len(verstoesse_erwartet) == 2


def test_verstoss_laesst_den_test_scheitern_auch_wenn_der_code_ihn_schluckt(verstoesse_erwartet):
    """Programmcode faengt Ausnahmen oft ab (``except Exception``); der Test scheitert trotzdem:
    ``programmdaten_im_temp`` ruft am Ende jedes Tests ``verstoesse_melden``."""
    try:
        open(conftest.ECHTER_DATENORDNER / "config.json", encoding="utf-8")
    except AssertionError:
        pass                                           # wie ein ``except Exception`` im Programm

    with pytest.raises(pytest.fail.Exception, match=r"echten Programmdaten zu \(open\)"):
        conftest.verstoesse_melden()
    assert verstoesse_erwartet == []                   # gemeldet ist gemeldet
    conftest.verstoesse_melden()                       # ohne Verstoss: nichts


def test_explorer_eintrag_ist_in_tests_eine_attrappe(kein_echtes_explorer_menue):
    """Einstellungen und Assistent sehen in Tests nie den Stand der echten Registry."""
    from src.utils import explorer_integration

    assert explorer_integration.is_context_menu_registered() is False
    explorer_integration.register_context_menu()       # der Waechter schlaegt nicht an
    assert kein_echtes_explorer_menue == {"registriert": True}
    assert explorer_integration.is_context_menu_registered() is True
    explorer_integration.unregister_context_menu()
    assert kein_echtes_explorer_menue == {"registriert": False}
