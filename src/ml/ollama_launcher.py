"""
Auto-Start fuer einen lokalen Ollama-Server.

Wird vom OllamaProvider lazy aufgerufen, wenn der erste API-Call mit
einem Verbindungsfehler scheitert. So bleibt der Programmstart schnell:
Die Probe und der Start passieren erst beim ersten LLM-Bedarf.

Strategie:
1. Quick-Ping (1s Timeout) - laeuft Ollama schon? -> ok.
2. Unter Windows und macOS die Ollama-App starten, wenn sie installiert ist
   (Issue #440): Sie bringt ihre Einstellungen mit, etwa einen verlegten
   Modellordner.
3. Sonst ollama.exe an Standardpfaden suchen, dann im PATH, und
   `ollama serve` als detached Hintergrundprozess starten.
4. Auf Bereitschaft warten (max. ~30s, Polling alle 500ms; Issue #432).
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable, Optional
from src.i18n import tr
from src.utils.platform_paths import neutraler_startordner

logger = logging.getLogger("pdf_sortier_meister.ollama_launcher")

# Relative Pfade unter %LOCALAPPDATA%, in denen der Standard-Installer die
# ollama.exe ablegt.
_WINDOWS_RELATIVE_PATHS = [
    "Programs/Ollama/ollama.exe",
]

# Standard-Installationsorte unter macOS (Ollama.app bzw. Homebrew).
# Aus dem Finder gestartete Apps haben Homebrew nicht im PATH.
_MACOS_PATHS = [
    "/Applications/Ollama.app/Contents/Resources/ollama",
    "/opt/homebrew/bin/ollama",
    "/usr/local/bin/ollama",
]


# Die Ollama-App (Issue #440). Unter Windows liegt sie neben der ollama.exe.
_WINDOWS_APP_RELATIVE_PATHS = [
    "Programs/Ollama/ollama app.exe",
]
_MACOS_APP_PATHS = [
    "/Applications/Ollama.app",
    "~/Applications/Ollama.app",
]

# So lange wartet ensure_running nach dem Start auf eine Antwort. Die App
# braucht laenger als `ollama serve`; 10 Sekunden reichten im Live-Test nicht
# (Issue #432).
START_WARTEZEIT_S = 30.0


def find_ollama_app() -> Optional[str]:
    """Pfad zur Ollama-App (Windows: ``ollama app.exe``, macOS: ``Ollama.app``) oder None."""
    if sys.platform == "win32":
        local_appdata = os.environ.get("LOCALAPPDATA", "")
        if local_appdata:
            for rel in _WINDOWS_APP_RELATIVE_PATHS:
                p = Path(local_appdata) / rel
                if p.exists():
                    return str(p)
    elif sys.platform == "darwin":
        for candidate in _MACOS_APP_PATHS:
            p = Path(candidate).expanduser()
            if p.exists():
                return str(p)
    return None


def find_ollama_executable() -> Optional[str]:
    """Liefert den Pfad zur Ollama-Binary oder None, wenn nicht gefunden."""
    if sys.platform == "win32":
        local_appdata = os.environ.get("LOCALAPPDATA", "")
        if local_appdata:
            for rel in _WINDOWS_RELATIVE_PATHS:
                p = Path(local_appdata) / rel
                if p.exists():
                    return str(p)
    elif sys.platform == "darwin":
        for candidate in _MACOS_PATHS:
            if Path(candidate).exists():
                return candidate

    # Fallback: ollama im PATH
    found = shutil.which("ollama")
    if found:
        return found
    return None


def quick_ping(base_url: str, timeout: float = 1.0) -> bool:
    """Schneller Erreichbarkeits-Check ohne Logging."""
    url = f"{base_url.rstrip('/')}/api/version"
    try:
        with urllib.request.urlopen(url, timeout=timeout):
            return True
    except Exception:
        return False


def list_models(base_url: str, timeout: float = 5.0) -> list[str]:
    """Namen der lokal installierten Modelle (leer bei Fehler)."""
    return _modellliste(base_url, timeout) or []


def _modellliste(base_url: str, timeout: float) -> Optional[list[str]]:
    """Nur eine gültige leere Liste bedeutet, dass Modelle fehlen."""
    url = f"{base_url.rstrip('/')}/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            models = json.loads(resp.read().decode("utf-8"))["models"]
        if not isinstance(models, list):
            return None
        names = [m["name"] for m in models]
        return names if all(isinstance(n, str) and n for n in names) else None
    except Exception:
        return None


def loaded_models(base_url: str, timeout: float = 1.0) -> Optional[list[str]]:
    """Modelle, die Ollama gerade im Speicher hat (``/api/ps``, Issue #436).

    None, wenn die Abfrage nicht geht (Ollama laeuft nicht, alte Version);
    eine leere Liste heisst: Ollama antwortet, hat aber kein Modell geladen.
    Tests ersetzen diese Funktion (tests/conftest.py).
    """
    url = f"{base_url.rstrip('/')}/api/ps"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    namen: list[str] = []
    for m in data.get("models") or []:
        if isinstance(m, dict):
            namen.extend(str(n) for n in (m.get("name"), m.get("model")) if n)
    return namen


def ollama_lage(base_url: str) -> tuple[bool, list[str]]:
    """Laeuft Ollama, und welche Modelle sind installiert? (Issue #390)

    Kurz genug fuer den GUI-Thread: Laeuft Ollama nicht, lehnt localhost die
    Verbindung sofort ab; laeuft es, antwortet /api/tags in Millisekunden.
    Tests ersetzen diese Funktion (tests/conftest.py), damit kein Test das
    Ollama des Rechners fragt.
    """
    models = _modellliste(base_url, timeout=3.0)
    return models is not None, models or []


def pull_model(
    base_url: str,
    model: str,
    progress_cb: Optional[Callable[[int, str], None]] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
) -> tuple[bool, str]:
    """
    Laedt ein Modell ueber ``POST /api/pull`` (Streaming) herunter.

    Args:
        progress_cb: wird mit (Prozent 0-100, Statustext) aufgerufen
        should_cancel: liefert True, wenn der Download abgebrochen werden soll

    Returns:
        (ok, message)
    """
    url = f"{base_url.rstrip('/')}/api/pull"
    body = json.dumps({"name": model, "stream": True}).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return _consume_pull_stream(resp, progress_cb, should_cancel)
    except urllib.error.HTTPError as e:
        return False, http_error_text(e)
    except urllib.error.URLError as e:
        return False, tr("Keine Verbindung zu Ollama ({base_url}): {reason}").format(base_url=base_url, reason=e.reason)
    except Exception as e:
        return False, tr("Download-Fehler: {e}").format(e=e)


def http_error_text(error: urllib.error.HTTPError, limit: int = 300) -> str:
    """Lesbarer Fehlertext fuer eine HTTP-Fehlerantwort von Ollama.

    Ollama antwortet bei 4xx/5xx mit ``{"error": "..."}``, und dieser Text
    nennt den eigentlichen Grund - etwa ``llama runner process has
    terminated: exit status 0xc0000409``, wenn das Modell beim Laden
    abstuerzt. Nur ``Ollama HTTP 500`` zu loggen zwang bisher zum Blick in
    den Ollama-Server-Log. Ohne JSON wird der rohe Body genommen; leer bleibt
    es beim Statuscode.
    """
    try:
        raw = error.read().decode("utf-8", errors="replace").strip()
    except Exception:
        raw = ""
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, dict) and data.get("error"):
                raw = str(data["error"]).strip()
        except ValueError:
            pass
        raw = " ".join(raw.split())
        if len(raw) > limit:
            raw = raw[:limit] + "…"
    return tr("Ollama HTTP {code}: {raw}").format(code=error.code, raw=raw) if raw else tr("Ollama HTTP {code}").format(code=error.code)


def _consume_pull_stream(stream, progress_cb, should_cancel) -> tuple[bool, str]:
    """Verarbeitet die NDJSON-Zeilen von /api/pull (auch fuer Tests nutzbar)."""
    last_status = ""
    for raw in stream:
        if should_cancel and should_cancel():
            return False, tr("Download abgebrochen.")
        line = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("error"):
            return False, str(event["error"])
        status = event.get("status", "")
        total = event.get("total") or 0
        completed = event.get("completed") or 0
        percent = int(completed * 100 / total) if total else (100 if status == "success" else 0)
        if progress_cb and (status != last_status or total):
            progress_cb(percent, status)
        last_status = status
        if status == "success":
            return True, tr("Modell installiert.")
    return False, tr("Download unvollständig (Verbindung beendet).")


# Ab dieser Groesse wird das Protokoll des selbst gestarteten Servers beim
# naechsten Start neu begonnen.
_SERVER_LOG_MAX = 5 * 1024 * 1024


def _server_log():
    """Datei fuer die Ausgabe des selbst gestarteten Servers, sonst DEVNULL.

    Ohne sie ist nach einem Absturz des Modells nicht nachzulesen, warum
    (Live-Test 19.11.2026): `ollama serve` schreibt sein Protokoll nur auf die
    Standardausgabe; die Datei server.log legt allein die Ollama-App an.
    """
    try:
        from src.utils.logging_config import get_log_directory
        pfad = get_log_directory() / "ollama_server.log"
        zu_gross = pfad.exists() and pfad.stat().st_size > _SERVER_LOG_MAX
        return open(pfad, "wb" if zu_gross else "ab")
    except Exception as e:  # noqa: BLE001 - das Protokoll darf den Start nie verhindern
        logger.warning(f"Ollama-Protokoll nicht anlegbar: {e}")
        return subprocess.DEVNULL


def _start_server_process(exe_path: str) -> bool:
    """Startet `ollama serve` als losgeloesten Hintergrundprozess."""
    ausgabe = _server_log()
    try:
        if sys.platform == "win32":
            # CREATE_NO_WINDOW gibt dem Server eine eigene, unsichtbare Konsole;
            # CREATE_NEW_PROCESS_GROUP - er ueberlebt das Beenden von PDF
            # Sortier Meister. Kein DETACHED_PROCESS: damit haette der Server
            # gar keine Konsole (CREATE_NO_WINDOW wird dann ignoriert), und
            # jeder llama-server, den er je Modell startet, oeffnete ein
            # eigenes sichtbares Konsolenfenster (flackert, stiehlt den Fokus).
            CREATE_NEW_PROCESS_GROUP = 0x00000200
            CREATE_NO_WINDOW = 0x08000000
            flags = CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
            subprocess.Popen(
                [exe_path, "serve"],
                creationflags=flags,
                stdout=ausgabe,
                stderr=ausgabe,
                stdin=subprocess.DEVNULL,
                close_fds=True,
                cwd=neutraler_startordner(),
            )
        else:
            subprocess.Popen(
                [exe_path, "serve"],
                stdout=ausgabe,
                stderr=ausgabe,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
                cwd=neutraler_startordner(),
            )
        return True
    except OSError as e:
        logger.warning(f"Konnte Ollama nicht starten: {e}")
        return False
    finally:
        # Der Server hat sein eigenes Handle geerbt; unseres wird nicht mehr gebraucht.
        if ausgabe is not subprocess.DEVNULL:
            ausgabe.close()


def _start_app_process(app_path: str) -> bool:
    """Startet die Ollama-App (Issue #440); sie startet ihren Server selbst.

    Gestartet wird wie ueber das Startmenue bzw. den Finder, ohne Argumente;
    unter macOS mit ``open -g``, damit die App nicht in den Vordergrund kommt.
    """
    try:
        if sys.platform == "win32":
            DETACHED_PROCESS = 0x00000008
            CREATE_NEW_PROCESS_GROUP = 0x00000200
            subprocess.Popen(
                [app_path],
                creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                close_fds=True,
                cwd=neutraler_startordner(),
            )
        else:
            subprocess.Popen(
                ["open", "-g", app_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
                cwd=neutraler_startordner(),
            )
        return True
    except OSError as e:
        logger.warning(f"Konnte die Ollama-App nicht starten: {e}")
        return False


def ensure_running(base_url: str, max_wait: Optional[float] = None) -> tuple[bool, str]:
    """
    Stellt sicher, dass der Ollama-Server unter ``base_url`` erreichbar
    ist. Falls nicht, startet sie die Ollama-App (Windows/macOS, wenn
    installiert, Issue #440) und sonst ``ollama serve``.

    Blockiert bis zu ``max_wait`` Sekunden - nur im Hintergrund aufrufen.

    Args:
        base_url: z.B. "http://localhost:11434"
        max_wait: maximale Wartezeit nach dem Start in Sekunden
            (Standard ``START_WARTEZEIT_S``).

    Returns:
        (ok, message). Bei Erfolg enthaelt message den Pfad zur
        gestarteten Executable bzw. einen Hinweis, dass schon lief.
    """
    if max_wait is None:
        max_wait = START_WARTEZEIT_S
    if quick_ping(base_url, timeout=1.0):
        return True, tr("Ollama war bereits erreichbar.")

    # Issue #440: erst die App. Ein direkt gestartetes `ollama serve` kennt
    # einen in der App verlegten Modellordner nicht und zeigt dann nur einen
    # Teil der Modelle.
    app = find_ollama_app()
    if app and _start_app_process(app):
        exe = app
        logger.info(f"Ollama-App gestartet: {exe}")
    else:
        exe = find_ollama_executable()
        if not exe:
            return False, (
                tr("Ollama wurde nicht gefunden. Bitte Ollama installieren "
                "(https://ollama.com) oder das Programm in den PATH legen.")
            )

        if not _start_server_process(exe):
            return False, tr("Ollama ({exe}) konnte nicht gestartet werden.").format(exe=exe)

        logger.info(f"Ollama-Server gestartet: {exe}")

    # Auf Bereitschaft warten - der Server braucht einen Moment.
    deadline = time.monotonic() + max_wait
    while time.monotonic() < deadline:
        time.sleep(0.5)
        if quick_ping(base_url, timeout=1.0):
            return True, tr("Ollama-Server gestartet ({exe}).").format(exe=exe)

    return False, (
        tr(
            "Ollama-Server wurde gestartet, antwortet aber nicht innerhalb von "
            "{max_wait:.0f} Sekunden. Bitte erneut versuchen."
        ).format(max_wait=max_wait)
    )
