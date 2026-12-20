"""Issue #466: Von PDF Sortier Meister gestartete Programme erben nicht den Programmordner.

Windows sperrt einen Ordner, solange ein Prozess ihn als Arbeitsordner hat.
Ollama, das Mail-Programm oder der Browser laufen nach dem Start aus dem
Programm oft stundenlang weiter; mit dem Programmordner als Arbeitsordner
verhindern sie Update und Deinstallation. Geprueft wird das ``cwd`` der
Startaufrufe; gestartet wird nichts.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from src.ml import ollama_launcher
from src.search import plattform
from src.utils import pdf_open, platform_paths

SRC = Path(__file__).resolve().parents[1] / "src"


@pytest.fixture
def programmordner(tmp_path, monkeypatch):
    """Der Prozess steht im "Programmordner", der Benutzerordner liegt woanders."""
    programm = tmp_path / "Programm"
    benutzer = tmp_path / "Benutzer Müller"
    programm.mkdir()
    benutzer.mkdir()
    monkeypatch.chdir(programm)
    monkeypatch.setattr(platform_paths.Path, "home", classmethod(lambda cls: benutzer))
    return programm, benutzer


def test_neutraler_startordner_ist_der_benutzerordner(programmordner):
    programm, benutzer = programmordner
    assert platform_paths.neutraler_startordner() == str(benutzer)
    assert Path(platform_paths.neutraler_startordner()) != Path.cwd()


def test_neutraler_startordner_weicht_auf_temp_aus(tmp_path, monkeypatch):
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(platform_paths.Path, "home", classmethod(lambda cls: tmp_path / "gibt es nicht"))
    monkeypatch.setattr(platform_paths.tempfile, "gettempdir", lambda: str(temp))
    assert platform_paths.neutraler_startordner() == str(temp)

    def ohne_benutzer(cls):
        raise RuntimeError("kein Benutzerordner")

    monkeypatch.setattr(platform_paths.Path, "home", classmethod(ohne_benutzer))
    assert platform_paths.neutraler_startordner() == str(temp)
    monkeypatch.setattr(platform_paths.tempfile, "gettempdir", lambda: str(tmp_path / "auch nicht"))
    assert platform_paths.neutraler_startordner() is None


def test_standardprogramm_startet_im_benutzerordner(programmordner, monkeypatch):
    """Der Weg zum Mail-Programm: eine .eml geht an das Standardprogramm."""
    _, benutzer = programmordner
    aufrufe = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(platform_paths.os, "startfile", lambda pfad, **kw: aufrufe.append((pfad, kw)), raising=False)
    platform_paths.open_with_default_app(Path("C:/Belege/Mail.eml"))
    assert aufrufe == [(str(Path("C:/Belege/Mail.eml")), {"cwd": str(benutzer)})]

    laeufe = []
    monkeypatch.setattr(platform_paths.subprocess, "run", lambda befehl, **kw: laeufe.append((befehl[0], kw)))
    monkeypatch.setattr(sys, "platform", "darwin")
    platform_paths.open_with_default_app("/tmp/Mail.eml")
    monkeypatch.setattr(sys, "platform", "linux")
    platform_paths.open_with_default_app("/tmp/Mail.eml")
    assert laeufe == [
        ("open", {"cwd": str(benutzer)}),
        ("xdg-open", {"cwd": str(benutzer), "env": os.environ.copy()}),
    ]


def test_standardprogramm_ohne_neutralen_ordner(monkeypatch):
    aufrufe = []
    monkeypatch.setattr(platform_paths, "neutraler_startordner", lambda: None)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(platform_paths.os, "startfile", lambda pfad, **kw: aufrufe.append((pfad, kw)), raising=False)
    platform_paths.open_with_default_app("C:/Belege/Mail.eml")
    assert aufrufe == [("C:/Belege/Mail.eml", {})]


def test_adresse_oeffnen_unter_windows(programmordner, monkeypatch):
    _, benutzer = programmordner
    aufrufe = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(platform_paths.os, "startfile", lambda pfad, **kw: aufrufe.append((pfad, kw)), raising=False)
    assert platform_paths.adresse_oeffnen("https://example.org/seite") is True
    assert aufrufe == [("https://example.org/seite", {"cwd": str(benutzer)})]

    def scheitert(pfad, **kw):
        raise OSError("kein Browser")

    monkeypatch.setattr(platform_paths.os, "startfile", scheitert, raising=False)
    assert platform_paths.adresse_oeffnen("https://example.org/seite") is False


def test_adresse_oeffnen_sonst_ueber_webbrowser(monkeypatch):
    import webbrowser
    aufrufe = []
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(webbrowser, "open", lambda url: aufrufe.append(url) or True)
    assert platform_paths.adresse_oeffnen("https://example.org/") is True
    assert aufrufe == ["https://example.org/"]


@pytest.mark.parametrize("system", ["win32", "darwin"])
@pytest.mark.parametrize("starter, programm, befehl_ende", [
    ("_start_server_process", "ollama.exe", "serve"),
    ("_start_app_process", "ollama app.exe", "ollama app.exe"),
])
def test_ollama_startet_im_benutzerordner(programmordner, monkeypatch, system, starter, programm, befehl_ende):
    _, benutzer = programmordner
    import src.utils.logging_config as lc
    monkeypatch.setattr(lc, "get_log_directory", lambda: benutzer)
    gesehen = []
    monkeypatch.setattr(sys, "platform", system)
    monkeypatch.setattr(subprocess, "Popen", lambda befehl, **kw: gesehen.append((befehl, kw)))
    assert getattr(ollama_launcher, starter)(programm) is True
    assert len(gesehen) == 1
    befehl, kw = gesehen[0]
    assert befehl[-1] == befehl_ende
    assert kw["cwd"] == str(benutzer)


def test_eigenes_pdf_programm_startet_im_benutzerordner(programmordner, monkeypatch, tmp_path):
    _, benutzer = programmordner
    pdf = tmp_path / "Brief.pdf"
    pdf.write_bytes(b"%PDF")
    exe = tmp_path / "anzeiger.exe"
    exe.write_bytes(b"MZ")
    gesehen = []
    monkeypatch.setattr(pdf_open.subprocess, "Popen", lambda befehl, **kw: gesehen.append(kw))
    assert pdf_open.open_pdf_externally(pdf, "custom", str(exe)) == (True, "")
    assert gesehen == [{"cwd": str(benutzer)}]


@pytest.mark.parametrize("system", ["win32", "darwin"])
def test_dateimanager_startet_im_benutzerordner(programmordner, monkeypatch, system):
    _, benutzer = programmordner
    gesehen = []
    monkeypatch.setattr(sys, "platform", system)
    monkeypatch.setattr(plattform.subprocess, "Popen", lambda befehl, **kw: gesehen.append(kw))
    plattform.im_dateimanager_zeigen(os.path.join("C:", "Belege", "Brief.pdf"))
    assert gesehen == [{"cwd": str(benutzer)}]


def test_kein_start_am_neutralen_ordner_vorbei():
    """Waechter: Browser und Standardprogramm nur ueber ``platform_paths`` starten.

    ``QDesktopServices.openUrl``, ``webbrowser.open`` und ``os.startfile`` ohne
    ``cwd`` vererben den Arbeitsordner an das gestartete Programm.
    """
    muster = re.compile(r"QDesktopServices\.openUrl|webbrowser\.open\(|os\.startfile\((?![^\n]*cwd=)")
    erlaubt = {SRC / "utils" / "platform_paths.py"}
    treffer = []
    for datei in SRC.rglob("*.py"):
        if datei in erlaubt:
            continue
        for nr, zeile in enumerate(datei.read_text(encoding="utf-8").splitlines(), 1):
            if muster.search(zeile):
                treffer.append(f"{datei.relative_to(SRC)}:{nr}: {zeile.strip()}")
    assert treffer == []


def test_abgekoppelte_starts_haben_einen_arbeitsordner():
    """Waechter: Jeder ``subprocess.Popen`` in ``src`` nennt sein ``cwd``.

    ``Popen`` wird fuer Programme benutzt, die weiterlaufen sollen; ohne
    ``cwd`` halten sie den Programmordner fest. Der eigene Dienst (Suchindex)
    ist ausgenommen: Er ist das Programm selbst und endet mit ihm.
    """
    ausgenommen = {SRC / "search" / "suchindex.py"}
    treffer = []
    for datei in SRC.rglob("*.py"):
        if datei in ausgenommen:
            continue
        text = datei.read_text(encoding="utf-8")
        for m in re.finditer(r"subprocess\.Popen\(", text):
            tiefe, i = 1, m.end()
            while tiefe and i < len(text):
                tiefe += {"(": 1, ")": -1}.get(text[i], 0)
                i += 1
            if "cwd=" not in text[m.end():i]:
                treffer.append(f"{datei.relative_to(SRC)}:{text.count(chr(10), 0, m.start()) + 1}")
    assert treffer == []


@pytest.mark.skipif(sys.platform != "win32", reason="nur Windows sperrt den Arbeitsordner laufender Prozesse")
def test_ordner_bleibt_frei_wenn_das_kind_woanders_startet(tmp_path, monkeypatch):
    """Echte Prozesse (ohne Fenster): Der geerbte Arbeitsordner sperrt, der neutrale nicht."""
    python = getattr(sys, "_base_executable", None) or sys.executable
    programm = tmp_path / "Programm Müller"
    programm.mkdir()
    monkeypatch.chdir(programm)
    schlafen = [python, "-I", "-c", "import sys, time; print('da', flush=True); time.sleep(60)"]
    extra = {"stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE, "stderr": subprocess.DEVNULL,
             "creationflags": 0x08000000}  # CREATE_NO_WINDOW
    geerbt = subprocess.Popen(schlafen, **extra)
    neutral = subprocess.Popen(schlafen, cwd=platform_paths.neutraler_startordner(), **extra)
    try:
        assert geerbt.stdout.readline().strip() == b"da" and neutral.stdout.readline().strip() == b"da"
        monkeypatch.chdir(tmp_path)          # "PDF Sortier Meister ist beendet"
        with pytest.raises(OSError):
            programm.rename(tmp_path / "umbenannt")
        geerbt.kill()
        geerbt.wait(10)
        programm.rename(tmp_path / "umbenannt")      # das neutral gestartete Kind laeuft noch
        assert neutral.poll() is None
    finally:
        for kind in (geerbt, neutral):
            kind.kill()
            kind.wait(10)
            kind.stdout.close()


@pytest.mark.parametrize("original", [None, "/opt/lib"])
def test_linux_dateimanager_appimage(monkeypatch, tmp_path, original):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sys, "_MEIPASS", "/bundle", raising=False)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/bundle")
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)
    if original:
        monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", original)
    monkeypatch.setenv("QT_PLUGIN_PATH", "/bundle/qt/plugins:/system")
    monkeypatch.setenv("QML2_IMPORT_PATH", "/bundle/qml")
    ziel = tmp_path / "Briefe für März"
    ziel.mkdir()
    aufrufe = []

    def starten(args, *, cwd, env, check):
        assert env.get("LD_LIBRARY_PATH") == original
        assert env["QT_PLUGIN_PATH"] == "/system"
        assert "QML2_IMPORT_PATH" not in env
        assert check
        aufrufe.append(args)
        if args[0] == "xdg-open":
            raise subprocess.CalledProcessError(4, args)

    monkeypatch.setattr(subprocess, "run", starten)
    platform_paths.open_with_default_app(ziel)
    assert aufrufe == [["xdg-open", str(ziel)], ["gio", "open", str(ziel)]]
    assert os.environ["LD_LIBRARY_PATH"] == "/bundle"
