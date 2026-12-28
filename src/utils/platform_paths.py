"""
Zentrale Plattform-Abstraktion fuer Pfade und Shell-Integration.

Alle plattformabhaengigen Basisfunktionen (Datenverzeichnis, Datei/Ordner
mit der Standard-Anwendung oeffnen, Name des Dateimanagers) liegen hier,
damit der Rest der Codebasis ohne verstreute sys.platform-Abfragen
auskommt. sys.platform wird bewusst erst zur Aufrufzeit gelesen, damit
Tests die Plattform per monkeypatch simulieren koennen.

Windows-Verhalten ist byte-identisch zum bisherigen Code: Das
Datenverzeichnis bleibt %APPDATA%\\PDF_Sortier_Meister (Fallback: ~).
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from src.i18n import tr

APP_DIR_NAME = "PDF_Sortier_Meister"


def get_app_data_dir(create: bool = True) -> Path:
    """
    Liefert das Datenverzeichnis der Anwendung (Config, Datenbanken, Logs).

    - Windows: %APPDATA%\\PDF_Sortier_Meister (Fallback: ~\\PDF_Sortier_Meister)
    - macOS:   ~/Library/Application Support/PDF_Sortier_Meister
    - sonst:   $XDG_DATA_HOME/PDF_Sortier_Meister (Fallback: ~/.local/share/...)

    Die Umgebungsvariable ``PDFSM_DATA_DIR`` nennt stattdessen einen eigenen Ordner.
    Die Tests setzen sie, damit kein Testlauf die Daten des Nutzers anfasst (Issue #408).
    """
    eigener = os.environ.get("PDFSM_DATA_DIR")
    if eigener:
        path = Path(eigener)
        if create:
            path.mkdir(parents=True, exist_ok=True)
        return path
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", os.path.expanduser("~")))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    path = base / APP_DIR_NAME
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def neutraler_startordner() -> str | None:
    """Arbeitsordner fuer Programme, die PDF Sortier Meister startet (Issue #466).

    Ein gestartetes Programm erbt sonst unseren Arbeitsordner, also meist den
    Programmordner. Windows sperrt einen Ordner, solange ein Prozess ihn als
    Arbeitsordner hat: Ollama, das Mail-Programm oder der Browser laufen oft
    noch Stunden weiter und verhindern so Update und Deinstallation.

    Benutzerordner, ersatzweise der Temp-Ordner; ``None`` (= erben), wenn es
    keinen von beiden gibt.
    """
    kandidaten = []
    try:
        kandidaten.append(str(Path.home()))
    except (RuntimeError, OSError):
        pass
    kandidaten.append(tempfile.gettempdir())
    for ordner in kandidaten:
        if os.path.isdir(ordner):
            return ordner
    return None


def _desktop_umgebung() -> dict[str, str]:
    """PyInstaller liefert eigenes Qt mit. Dolphin braucht die Systembibliotheken."""
    env = os.environ.copy()
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if original:
            env["LD_LIBRARY_PATH"] = original
        else:
            env.pop("LD_LIBRARY_PATH", None)
        for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH", "QML_IMPORT_PATH"):
            if key in env:
                pfade = [p for p in env[key].split(":") if p and not Path(p).is_relative_to(bundle)]
                if pfade:
                    env[key] = ":".join(pfade)
                else:
                    del env[key]
    return env


def open_with_default_app(path: Path | str) -> None:
    """Oeffnet eine Datei oder einen Ordner mit der Standard-Anwendung des Systems."""
    ordner = neutraler_startordner()
    if sys.platform == "win32":
        if ordner:
            os.startfile(str(path), cwd=ordner)  # noqa: S606 - gewollter Shell-Aufruf
        else:
            os.startfile(str(path))  # noqa: S606 - gewollter Shell-Aufruf
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], cwd=ordner)
    else:
        env = _desktop_umgebung()
        if not Path(path).is_dir():
            subprocess.run(["xdg-open", str(path)], cwd=ordner, env=env)
            return
        try:
            subprocess.run(["xdg-open", str(path)], cwd=ordner, env=env, check=True)
        except (OSError, subprocess.CalledProcessError):
            try:
                subprocess.run(["gio", "open", str(path)], cwd=ordner, env=env, check=True)
            except subprocess.CalledProcessError as fehler:
                raise OSError(str(fehler)) from fehler


def adresse_oeffnen(url: str) -> bool:
    """Oeffnet eine Web-Adresse im Standardbrowser, mit neutralem Arbeitsordner (Issue #466).

    Ersetzt ``QDesktopServices.openUrl`` und ``webbrowser.open``: Beide lassen
    einen neu gestarteten Browser unseren Arbeitsordner erben. ``False``, wenn
    der Aufruf scheitert.
    """
    if sys.platform == "win32":
        try:
            open_with_default_app(url)
        except OSError:
            return False
        return True
    if sys.platform.startswith("linux") and getattr(sys, "_MEIPASS", None):
        # Externe Programme mit den Bibliotheken des Desktops starten.
        env = os.environ.copy()
        env.pop("LD_LIBRARY_PATH", None)
        if env.get("LD_LIBRARY_PATH_ORIG"):
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH", "QML_IMPORT_PATH"):
            env.pop(key, None)
        for args in (["xdg-open", url], ["gio", "open", url]):
            try:
                subprocess.Popen(args, cwd=neutraler_startordner(), env=env)
                return True
            except OSError:
                continue
        return False
    import webbrowser
    return bool(webbrowser.open(url))


def file_manager_name() -> str:
    """Name des System-Dateimanagers fuer UI-Texte."""
    if sys.platform == "win32":
        return "Explorer"
    if sys.platform == "darwin":
        return "Finder"
    return tr("Dateimanager")
