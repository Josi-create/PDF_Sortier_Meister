"""Gemeinsame Test-Helfer.

Die Module unter ``src`` importieren ihre Singleton-Fabriken (``get_config``,
``get_database``, ...) auf Modulebene (``from src.utils.config import get_config``).
Ein Patch nur im Ursprungsmodul greift daher nicht - jedes importierende Modul
haelt seine eigene Referenz, und zwar die, die beim *ersten* Import gebunden
wurde. Ohne diesen Helfer laufen GUI-Tests je nach Import-Reihenfolge gegen die
echte Nutzer-Config in %APPDATA% oder gegen die Temp-Config eines frueheren Tests.
"""
from __future__ import annotations

import importlib
import itertools
import os
import sys

_ZAEHLER = itertools.count(1)

# Die Tests pruefen deutsche Texte. Die Sprache der Oberflaeche (src/i18n) wird
# deshalb fest auf Deutsch gestellt, unabhaengig von der Systemsprache des
# Rechners (CI laeuft englisch) und von der Konfiguration des Nutzers. Muss vor
# dem ersten Import eines src-Moduls stehen.
os.environ["PDFSM_LANGUAGE"] = "de"

# Tests laufen ohne sichtbare Fenster, auch lokal: Qt zeichnet in einen
# Speicherpuffer statt auf den Bildschirm. Sonst oeffnen und schliessen die
# GUI-Tests hunderte Fenster und stehlen beim Tippen den Fokus. Die CI setzt
# dasselbe in test.yml. Unterprozesse erben die Einstellung ueber os.environ.
# Wer die Fenster sehen will, setzt vor dem Lauf PDFSM_TESTS_SICHTBAR=1.
_SICHTBAR = os.environ.get("PDFSM_TESTS_SICHTBAR") == "1"
if not _SICHTBAR:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"

# Programmdaten (Konfiguration, Datenbanken, Protokoll, launcher.cmd, ...) liegen in Tests nie im
# echten Datenverzeichnis des Nutzers (Issue #408). Muss vor dem ersten Import eines src-Moduls
# stehen: Schon der Import haengt das Protokoll an eine Datei. Unterprozesse erben die Variable.
# Je Test stellt ``programmdaten_im_temp`` (unten) zusaetzlich einen eigenen, leeren Ordner ein.
import atexit
import logging
import shutil
import tempfile
from pathlib import Path

from src.utils import platform_paths as _platform_paths

# Diese Datei wird zweimal ausgefuehrt: von pytest als ``conftest`` und ueber
# ``from tests.conftest import ...`` als ``tests.conftest``. Ordner, Umgebungsvariable und
# Waechter gibt es trotzdem nur einmal je Prozess; der Stand haengt deshalb an ``sys``.
_ABSCHOTTUNG = getattr(sys, "_pdfsm_test_abschottung", None)
_ERSTER_DURCHLAUF = _ABSCHOTTUNG is None
if _ERSTER_DURCHLAUF:
    os.environ.pop("PDFSM_DATA_DIR", None)
    _ABSCHOTTUNG = sys._pdfsm_test_abschottung = {
        "echt": _platform_paths.get_app_data_dir(create=False),
        "temp": Path(tempfile.mkdtemp(prefix="pdfsm-tests-")),
        "verstoesse": [],
    }
    os.environ["PDFSM_DATA_DIR"] = str(_ABSCHOTTUNG["temp"] / "sitzung")

    def _test_daten_wegraeumen():
        logging.shutdown()  # gibt die Protokolldatei frei (Windows)
        shutil.rmtree(_ABSCHOTTUNG["temp"], ignore_errors=True)

    atexit.register(_test_daten_wegraeumen)

ECHTER_DATENORDNER: Path = _ABSCHOTTUNG["echt"]
waechter_verstoesse: list[str] = _ABSCHOTTUNG["verstoesse"]

# Waechter (Issue #408): Jeder Zugriff auf das echte Datenverzeichnis und jeder schreibende
# Zugriff auf die Registry schlaegt fehl - auch aus Hintergrund-Threads. Weil Programmcode
# Ausnahmen oft abfaengt, merkt sich der Waechter den Verstoss zusaetzlich;
# ``programmdaten_im_temp`` laesst den Test dann am Ende scheitern.
_ECHT_TEXT = os.path.normcase(os.path.abspath(str(ECHTER_DATENORDNER)))
_PFAD_EREIGNISSE = frozenset({
    "open", "sqlite3.connect", "os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.listdir",
    "os.scandir", "shutil.copyfile", "shutil.move", "shutil.rmtree",
})
_ZWEI_PFADE = frozenset({"os.rename", "shutil.copyfile", "shutil.move"})
_REGISTRY_EREIGNISSE = frozenset({
    "winreg.CreateKey", "winreg.DeleteKey", "winreg.DeleteValue", "winreg.SetValue",
})


def _im_echten_ordner(pfad) -> bool:
    if isinstance(pfad, bytes):
        pfad = os.fsdecode(pfad)
    elif isinstance(pfad, os.PathLike):
        pfad = os.fspath(pfad)
    if not isinstance(pfad, str) or not pfad:
        return False
    text = os.path.normcase(os.path.abspath(pfad))
    return text == _ECHT_TEXT or text.startswith(_ECHT_TEXT + os.sep)


def _waechter(ereignis, args):
    if ereignis in _PFAD_EREIGNISSE:
        # shutil.copyfile/move und os.rename nennen Quelle und Ziel
        for pfad in args[:2] if ereignis in _ZWEI_PFADE else args[:1]:
            if _im_echten_ordner(pfad):
                meldung = f"Test greift auf die echten Programmdaten zu ({ereignis}): {pfad}"
                waechter_verstoesse.append(meldung)
                raise AssertionError(meldung)
    elif ereignis in _REGISTRY_EREIGNISSE:
        meldung = f"Test schreibt in die Registry ({ereignis}): {args[1] if len(args) > 1 else args}"
        waechter_verstoesse.append(meldung)
        raise AssertionError(meldung)


if _ERSTER_DURCHLAUF:
    sys.addaudithook(_waechter)

import pytest


def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "echtes_fenster: braucht ein sichtbares Fenster auf dem Bildschirm; laeuft nur in der CI "
        "oder mit PDFSM_TESTS_SICHTBAR=1",
    )
    # Eigener Temp-Ordner je Lauf statt ``pytest-of-<Benutzer>/pytest-<Nummer>``:
    # (1) Die laufende Nummer sah zwischen 2000 und 2099 wie eine Jahreszahl aus; die
    #     Ordnervorschlaege lesen Jahre aus dem Pfad, und rund 24 Tests zu Jahresordnern fielen.
    # (2) Laufen mehrere Testlaeufe gleichzeitig, raeumt pytest sonst die Ordner der anderen ab.
    # Ein ausdruecklich angegebenes ``--basetemp`` gilt weiter. Der Ordner liegt im Temp-Ordner
    # dieses Laufs (oben) und verschwindet mit ihm am Ende.
    if not config.option.basetemp:
        config.option.basetemp = str(_ABSCHOTTUNG["temp"] / "tmp")


def pytest_collection_modifyitems(config, items):
    if _SICHTBAR or os.environ.get("CI"):
        return
    ueberspringen = pytest.mark.skip(
        reason="oeffnet ein echtes Fenster; lokal nur mit PDFSM_TESTS_SICHTBAR=1, sonst in der CI"
    )
    for item in items:
        if "echtes_fenster" in item.keywords:
            item.add_marker(ueberspringen)

# Module, die Singleton-Fabriken auf Modulebene importieren. Werden vor dem
# Patchen importiert, damit ihre Referenzen sicher ersetzt werden.
_MODULES_WITH_FACTORY_IMPORTS = (
    "src.utils.database",
    "src.ml.classifier",
    "src.ml.hybrid_classifier",
    "src.core.pdf_cache",
    "src.gui.setup_wizard",
    "src.gui.settings_dialog",
    "src.gui.main_window",
)


def patch_singletons(monkeypatch: pytest.MonkeyPatch, factories: dict[str, object]) -> None:
    """Ersetzt Fabrik-Funktionen (z.B. ``get_config``) in *allen* src-Modulen.

    Args:
        monkeypatch: pytest-MonkeyPatch (macht die Patches nach dem Test rueckgaengig)
        factories: {"get_config": lambda: cfg, "get_database": lambda: db, ...}
    """
    for name in _MODULES_WITH_FACTORY_IMPORTS:
        importlib.import_module(name)

    # Hintergrund-Threads (Warmup, Modell-Laden, Pre-Cache) importieren evtl.
    # gerade ein Modul -> sys.modules aendert sich waehrend list(): kurz erneut
    # versuchen statt den Test mit "dictionary changed size" abzubrechen.
    for _ in range(50):
        try:
            modules = list(sys.modules.items())
            break
        except RuntimeError:
            continue
    else:
        modules = list(sys.modules.items())
    for mod_name, mod in modules:
        if mod is None or not mod_name.startswith("src"):
            continue
        for attr, factory in factories.items():
            if hasattr(mod, attr):
                monkeypatch.setattr(mod, attr, factory)


@pytest.fixture
def fresh_config(monkeypatch, tmp_path):
    """Frische Config in tmp_path, in allen Modulen als ``get_config`` verdrahtet."""
    from src.utils import config as cfg_mod

    cfg = cfg_mod.Config(config_path=tmp_path / "config.json")
    patch_singletons(monkeypatch, {"get_config": lambda: cfg})
    return cfg


@pytest.fixture(autouse=True)
def programmdaten_im_temp(monkeypatch, tmp_path_factory):
    """Jeder Test bekommt ein eigenes, leeres Datenverzeichnis (Issue #408).

    Konfiguration, Datenbanken und Zwischenspeicher, die ein Test ueber die Fabriken
    (``get_config``, ``get_database``, ...) anlegt, liegen dort und gelten nur fuer diesen
    Test: kein Test sieht die Daten des Nutzers oder die eines frueheren Tests. Das Protokoll
    bleibt im Ordner der ganzen Sitzung (ein Datei-Handler je Prozess).
    Greift ein Test doch auf das echte Verzeichnis oder schreibend auf die Registry zu,
    scheitert er (Waechter oben), auch wenn der Programmcode die Ausnahme abfaengt.
    """
    from src.core import pdf_cache
    from src.ml import classifier, hybrid_classifier
    from src.utils import config, database

    ordner = tmp_path_factory.getbasetemp() / "programmdaten" / f"{next(_ZAEHLER):05d}"
    monkeypatch.setenv("PDFSM_DATA_DIR", str(ordner))
    for modul, name in (
        (config, "_config_instance"),
        (database, "_db_instance"),
        (pdf_cache, "_pdf_cache"),
        (pdf_cache.PDFCache, "_instance"),
        (classifier, "_classifier_instance"),
        (hybrid_classifier, "_hybrid_classifier"),
    ):
        monkeypatch.setattr(modul, name, None)
    yield ordner
    verstoesse_melden()


def verstoesse_melden() -> None:
    """Laesst den laufenden Test scheitern, wenn der Waechter seit dem letzten Aufruf anschlug."""
    if waechter_verstoesse:
        verstoesse = sorted(set(waechter_verstoesse))
        del waechter_verstoesse[:]
        pytest.fail("\n".join(verstoesse), pytrace=False)


@pytest.fixture(autouse=True)
def kein_echtes_explorer_menue(monkeypatch):
    """Kein Test liest oder setzt den Explorer-Eintrag in der Registry des Nutzers (Issue #408).

    Der Einrichtungs-Assistent traegt das Kontextmenue bei „Fertig“ ein, die Einstellungen lesen
    den Stand beim Oeffnen. Hier merkt sich ein Ersatz nur, was verlangt wurde (Rueckgabe:
    ``{"registriert": bool}``); Tests der echten Funktionen ersetzen ``_ensure_winreg`` selbst."""
    from src.utils import explorer_integration

    stand = {"registriert": False}
    monkeypatch.setattr(explorer_integration, "is_context_menu_registered", lambda: stand["registriert"])
    monkeypatch.setattr(explorer_integration, "register_context_menu",
                        lambda: stand.update(registriert=True))
    monkeypatch.setattr(explorer_integration, "unregister_context_menu",
                        lambda: stand.update(registriert=False))
    return stand


@pytest.fixture(autouse=True)
def ki_aktivitaet_je_test(monkeypatch):
    """Die Anzeige „KI arbeitet … seit“ haengt nach keinem Test mehr an Auftraegen eines
    frueheren (Issue #399): Blieb dort ein Auftrag offen, hing die Statuszeile spaeterer Tests
    den Zusatz an, je nach Reihenfolge und Laufzeit. Jeder Test beginnt ohne Instanz; die erste
    Abfrage legt eine frische an."""
    from src.core import llm_activity

    monkeypatch.setattr(llm_activity, "_activity", None)


@pytest.fixture(autouse=True)
def _index_meldungen_aus():
    """Schreibmeldungen an den Suchindex (FileManager, Hauptfenster) sind in Tests abgeschaltet:
    Die Standardquelle liest die Konfiguration des Nutzers. Tests, die die Meldungen brauchen,
    rufen ``meldungen.konfigurieren(lambda: Suchindex(konfig))`` selbst auf."""
    from src.search.meldungen import meldungen

    alt = meldungen._quelle
    meldungen.konfigurieren(None)
    meldungen.fehler = 0  # gemeinsamer Zaehler: ein frueherer Test darf spaetere nicht rot machen (#399)
    yield
    meldungen.warten(5.0)
    meldungen.konfigurieren(alt)


@pytest.fixture(autouse=True)
def suchprotokoll_im_temp(monkeypatch, tmp_path_factory):
    """Protokoll (``suche.log``) und Standardorte der Dokumentensuche nie im echten Datenverzeichnis.

    ``indexer.logging_einrichten`` haengt den Datei-Handler einmal je Prozess an;
    ohne diese Umleitung schrieben danach alle Indextests in das Protokoll des Nutzers.
    """
    from src.search import konfig as konfig_modul

    ordner = tmp_path_factory.getbasetemp() / "appdata-suche"
    monkeypatch.setattr(konfig_modul, "get_app_data_dir", lambda create=True: ordner)


@pytest.fixture(autouse=True)
def kein_echtes_mac_office(monkeypatch):
    """Kein Test steuert ein echtes Word/Excel auf dem Mac (AppleScript).

    Sonst wuerden Tests, die nur LibreOffice simulieren, auf einem Mac mit
    Office dessen echtes Word starten. Tests des Mac-Wegs patchen gezielt.
    """
    from src.core import office_convert

    monkeypatch.setattr(office_convert, "mac_office_verfuegbar", lambda art: False)


@pytest.fixture(autouse=True)
def kein_echtes_apple_mail(monkeypatch):
    """Kein Test findet von sich aus den Apple-Mail-Ordner des Rechners (Issue #261): Auf einem
    Mac gehoerte ``~/Library/Mail`` sonst zu den Postfach-Ordnern jeder Konfiguration. Tests der
    Erkennung setzen die echte Funktion wieder ein."""
    from src.search import plattform

    monkeypatch.setattr(plattform, "apple_mail_ordner", lambda: [])


@pytest.fixture(autouse=True)
def ordner_beobachtung_ohne_takt(monkeypatch):
    """Kein Hauptfenster eines Tests liest von sich aus alle zwei Sekunden den Scan-Ordner
    (Issue #232): Kacheln entstehen und verschwinden in Tests nur durch den Test selbst.
    Tests der Beobachtung rufen deren Schritte auf oder stellen ``AUTOMATISCH`` wieder an."""
    from src.gui import ordner_beobachtung

    monkeypatch.setattr(ordner_beobachtung, "AUTOMATISCH", False)


@pytest.fixture(autouse=True)
def keine_auswahl_nach_ordnerwechsel(monkeypatch):
    """Ein Ordnerwechsel waehlt in Tests keine Kachel von selbst aus (Issue #340): Viele
    Tests setzen nach ``_navigate_to_folder`` eine leere Auswahl voraus, und die Analyse
    der ersten Kachel liefe sonst im Hintergrund mit. Die Tests zu #340 stellen
    ``AUSWAHL_NACH_ORDNERWECHSEL`` wieder an."""
    from src.gui import main_window

    monkeypatch.setattr(main_window, "AUSWAHL_NACH_ORDNERWECHSEL", False)


@pytest.fixture(autouse=True)
def keine_fragen_nach_dem_scan_ordner(monkeypatch):
    """„Jetzt scannen“ oeffnet in Tests keinen Ordner-Dialog und keine Rueckfrage (Issue #339):
    Abbruch bzw. „Nein“. Die Tests zu #339 ersetzen beide Fragen selbst."""
    from src.gui import scan_eingang

    monkeypatch.setattr(scan_eingang, "ordner_erfragen", lambda fenster, start: "")
    monkeypatch.setattr(scan_eingang, "wechsel_erfragen", lambda fenster, ordner: (False, False))


@pytest.fixture(autouse=True)
def doppelte_hinweis_aus(monkeypatch):
    """Kein Test bekommt von sich aus Hinweise oder Rueckfragen zu doppelten Dateien
    (Issue #245): Viele Tests legen mehrere Dateien mit demselben Inhalt an. Die Tests
    des Hinweises stellen ``AUTOMATISCH`` wieder an."""
    from src.gui import doppelte

    monkeypatch.setattr(doppelte, "AUTOMATISCH", False)


@pytest.fixture(autouse=True)
def kein_echtes_ollama_fuer_die_bedeutungssuche(monkeypatch):
    """Kein Test fragt ein echtes Ollama nach Bedeutungsvektoren oder Modellen (Issue #230).

    Tests der Bedeutungssuche ersetzen ``bedeutung._anfrage`` selbst und gewinnen damit."""
    from src.search import bedeutung

    def gesperrt(url, pfad, daten, zeitlimit):
        raise bedeutung.BedeutungFehler("Ollama ist in Tests abgeschaltet")

    monkeypatch.setattr(bedeutung, "_anfrage", gesperrt)


@pytest.fixture(autouse=True)
def kein_echtes_ollama_fuer_meldungen(monkeypatch):
    """Kein Test fragt das Ollama des Rechners, ob es laeuft und welche Modelle es hat (Issue #390).

    Einstellungen und das Fenster „Hintergrund-Analyse“ rufen ``ollama_lage``; Tests dazu
    ersetzen die Funktion selbst und gewinnen damit."""
    from src.ml import ollama_launcher

    monkeypatch.setattr(ollama_launcher, "ollama_lage", lambda base_url: (False, []))
    # Issue #436: welche Modelle geladen sind - None heisst „Abfrage geht nicht“
    monkeypatch.setattr(ollama_launcher, "loaded_models", lambda base_url, timeout=1.0: None)


@pytest.fixture(autouse=True)
def keine_echte_ollama_app(monkeypatch):
    """Kein Test startet die Ollama-App des Rechners (Issue #440).

    ``ensure_running`` startet sie, wenn Ollama nicht antwortet; Tests dazu ersetzen
    ``find_ollama_app`` selbst und gewinnen damit."""
    from src.ml import ollama_launcher

    monkeypatch.setattr(ollama_launcher, "find_ollama_app", lambda: None)


@pytest.fixture(autouse=True)
def fenster_aus(monkeypatch):
    """Kein Test sucht oder aktiviert echte Fenster (``src.search.fenster``, nur Windows)."""
    from src.search import fenster

    monkeypatch.setattr(fenster, "AKTIV", False)


@pytest.fixture(autouse=True)
def kein_echter_papierkorb(monkeypatch, tmp_path_factory):
    """Kein Test legt Dateien in den echten System-Papierkorb (Issue #124).

    ``QFile.moveToTrash`` verschiebt stattdessen in einen Test-Ordner. Tests,
    die den Papierkorb gezielt ersetzen (z. B. Fehlschlag), patchen danach
    selbst und gewinnen damit.
    """
    import os
    import shutil

    from PyQt6.QtCore import QFile

    trash = tmp_path_factory.mktemp("papierkorb")

    def move_to_trash(pfad):
        ziel = trash / os.path.basename(str(pfad))
        shutil.move(str(pfad), str(ziel))
        return True, str(ziel)

    monkeypatch.setattr(QFile, "moveToTrash", staticmethod(move_to_trash))


@pytest.fixture(autouse=True)
def zeitplan_speicher(monkeypatch):
    """Kein Test richtet echte Aufgaben ein (Windows-Aufgabenplanung, macOS-LaunchAgent).

    ``zeitplan.backend()`` liefert in Tests einen ``Speicher``, der die
    Eintraege nur merkt; ein Aufruf von ``schtasks``/``launchctl`` ueber
    ``zeitplan._ausfuehren`` schlaegt fehl. Tests der echten Backends geben
    ihren Ersatz fuer ``ausfuehren`` ausdruecklich mit.
    """
    from src.search import zeitplan

    def gesperrt(args):
        raise AssertionError(f"Test wollte das Betriebssystem aufrufen: {args}")

    speicher = zeitplan.Speicher()
    monkeypatch.setattr(zeitplan, "_backend_fuer_tests", speicher)
    monkeypatch.setattr(zeitplan, "_ausfuehren", gesperrt)
    return speicher


@pytest.fixture(autouse=True)
def original_dialog_und_ocr_aus(monkeypatch):
    """Kein Test blockiert in der Frage "Original in den Papierkorb?" (Issues #184/#187) oder liest
    die Tesseract-Einstellungen des Nutzers: Standard ist "Nein, behalten" und "keine Texterkennung".
    Tests dazu patchen ``_frage`` bzw. ``bild_convert.ocr_einstellungen`` selbst und gewinnen damit."""
    from src.core import bild_convert
    from src.gui import original_wegraeumen

    monkeypatch.setattr(original_wegraeumen, "_frage", lambda parent, text: (False, False))
    monkeypatch.setattr(original_wegraeumen, "_frage_ohne_merken", lambda parent, text: False)
    monkeypatch.setattr(bild_convert, "ocr_einstellungen", lambda: None)


@pytest.fixture(autouse=True)
def stapel_rueckfrage_ja(monkeypatch):
    """Kein Test blockiert in der Rueckfrage "Mehrere Dateien verschieben/umbenennen" (Issue #218):
    Standard ist der erste Knopf ("Verschieben und umbenennen" bzw. "Umbenennen und speichern").
    Tests dazu patchen ``stapel_rueckfrage.frage`` selbst und gewinnen damit."""
    from src.gui import stapel_rueckfrage

    monkeypatch.setattr(stapel_rueckfrage, "frage", lambda *args, **kwargs: stapel_rueckfrage.UMBENENNEN)
    # Issue #591: Uebersicht "Sichere Vorschläge ablegen" - alle Zeilen angehakt
    monkeypatch.setattr(stapel_rueckfrage, "auswahl", lambda parent, titel, text, zeilen, ja_text: list(range(len(zeilen))))


@pytest.fixture(autouse=True)
def keine_echten_ki_assistenten(monkeypatch):
    """Kein Test fragt das echte Claude Code (``claude mcp ...``) oder liest bzw. schreibt die echte
    Konfiguration von Claude Desktop (Einstellungen › Suche › KI-Assistenten, Baustein 3 aus
    docs/CHAT_MCP_PLAN.md). Beide gelten als nicht gefunden; Tests dazu patchen
    ``claude_programm`` bzw. ``claude_desktop_konfig`` selbst und gewinnen damit."""
    from src.search import mcp_einrichtung

    monkeypatch.setattr(mcp_einrichtung, "claude_programm", lambda: None)
    monkeypatch.setattr(mcp_einrichtung, "claude_desktop_konfig", lambda *args, **kwargs: None)
    monkeypatch.setattr(mcp_einrichtung, "hermes_programm", lambda: None)   # Hermes Agent (#417)


@pytest.fixture(autouse=True)
def schlagwort_quelle_aus():
    """Die Liste der schon benutzten Schlagwoerter (Issue #231) haengt nach keinem Test mehr am Index
    eines frueheren Hauptfensters: ohne Quelle gibt es keine Vorschlaege und keinen Abschnitt im KI-Prompt."""
    from src.core import schlagwoerter

    schlagwoerter.quelle_setzen(None)
    yield
    schlagwoerter.quelle_setzen(None)


@pytest.fixture(autouse=True)
def einheiten_quelle_aus():
    """Die gelernten Einheiten (Issue #257) haengen nach keinem Test mehr an der Datenbank eines
    frueheren Hauptfensters: ohne Quelle nennt der KI-Prompt keine Einheiten."""
    from src.core import einheiten

    einheiten.quelle_setzen(None)
    yield
    einheiten.quelle_setzen(None)


@pytest.fixture(autouse=True)
def hintergrund_worker_beenden(monkeypatch):
    """Kein Analyse- oder KI-Worker laeuft ueber das Ende seines Tests hinaus.

    Ein Hauptfenster startet ueber den PDFCache echte Worker-Threads. Blieb so ein Thread nach
    dem Test am Leben und raeumte Python sein Objekt spaeter weg, brach Qt den ganzen Testlauf
    ab ("QThread: Destroyed while thread is still running", unter Windows Fehlercode
    0xC0000409 ohne jede Meldung) - zufaellig, meist erst einige Tests spaeter.
    """
    from src.core import pdf_cache as pc

    gestartet = []

    def merken(klasse):
        original = klasse.start

        def start(self, *args, **kwargs):
            gestartet.append(self)
            return original(self, *args, **kwargs)

        monkeypatch.setattr(klasse, "start", start)

    merken(pc.PDFAnalysisWorker)
    merken(pc.LLMSuggestionWorker)
    yield
    for worker in gestartet:
        try:
            if worker.isRunning():
                worker.stop()
                worker.wait(5000)
        except RuntimeError:
            pass  # Qt-Objekt schon geloescht


@pytest.fixture(autouse=True)
def ollama_kontext_ohne_rechner(monkeypatch):
    """Die Kontextgroesse fuer Ollama haengt in Tests nicht am Rechner (Issue #489).

    Keine Hardware-Erkennung (feste Grenzen: Basis 8192, Kappe 16384), keine Abfrage,
    womit ein Modell gerade geladen ist, und kein ``OLLAMA_CONTEXT_LENGTH`` aus der
    Umgebung des Entwicklers. Tests dazu ersetzen die Funktionen selbst und gewinnen damit."""
    from src.ml import ollama_kontext

    ollama_kontext.zuruecksetzen()
    monkeypatch.delenv("OLLAMA_CONTEXT_LENGTH", raising=False)
    monkeypatch.setattr(ollama_kontext, "grenzen", lambda: (8192, 16384))
    monkeypatch.setattr(ollama_kontext, "geladener_kontext", lambda *a, **k: 0)
    yield
    ollama_kontext.zuruecksetzen()


@pytest.fixture(autouse=True)
def openrouter_ohne_modellliste(monkeypatch):
    """Kein Test fragt die Modellliste von OpenRouter im Netz ab: Bildfaehigkeit folgt in
    Tests der Namensregel. Tests der Metadaten setzen ``_EINGABEARTEN`` selbst zurueck."""
    from src.ml import openrouter_provider

    monkeypatch.setattr(openrouter_provider, "_EINGABEARTEN", {})
