"""Rauchtest der gebauten Oberflaeche: startet sie und beendet sie wieder (Issue #421).

Aufruf nach dem PyInstaller-Build, z. B. im Linux-Probebau (``build_linux.sh``):

  python scripts/rauchtest_oberflaeche.py dist/PDF_Sortier_Meister/PDF_Sortier_Meister
  python scripts/rauchtest_oberflaeche.py dist/installer/PDF_Sortier_Meister-x86_64.AppImage

Das Programm laeuft mit einem eigenen Datenordner (``PDFSM_DATA_DIR``) und eigenem
``HOME`` im Temp-Ordner, bekommt einen Scan-Ordner mit einer erfundenen PDF als
Argument (dann kommt kein Einrichtungs-Assistent) und gilt als gestartet, wenn
sein Protokoll ``Start: Hauptfenster sichtbar`` meldet und es danach noch einige
Sekunden laeuft. Danach wird es beendet.

Ohne gesetztes ``QT_QPA_PLATFORM`` laeuft es unsichtbar (``offscreen``). Mit virtuellem
Bildschirm (``xvfb-run``, ``QT_QPA_PLATFORM=xcb``) legt es auf Wunsch ein Bildschirmfoto
unter ``RAUCHTEST_BILDSCHIRMFOTO`` ab (braucht ImageMagick ``import``).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ZEILE = "Start: Hauptfenster sichtbar"
WARTEN_START = 180.0
WARTEN_DANACH = 8.0


def beispiel_pdf(ziel: Path) -> None:
    import pymupdf  # liegt in requirements.txt

    doc = pymupdf.open()
    seite = doc.new_page()
    seite.insert_text((72, 72), "Rechnung Nr. 4711 - Max Mustermann - Musterstadt")
    doc.save(str(ziel))
    doc.close()


def bildschirmfoto(env: dict) -> None:
    """Mit virtuellem Bildschirm (xvfb-run, QT_QPA_PLATFORM=xcb) ein Bild fuer die CI ablegen."""
    ziel = os.environ.get("RAUCHTEST_BILDSCHIRMFOTO")
    if not ziel or env.get("QT_QPA_PLATFORM") == "offscreen" or not shutil.which("import"):
        return
    r = subprocess.run(["import", "-window", "root", ziel], capture_output=True, timeout=30)
    print(f"OK  Bildschirmfoto {ziel}" if r.returncode == 0 else f"HINWEIS  kein Bildschirmfoto ({r.returncode})")


def beenden(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    # Das AppImage startet das Programm als Kindprozess: unter Linux/macOS die ganze
    # Prozessgruppe beenden (start_new_session unten), sonst bliebe es liegen.
    gruppe = sys.platform != "win32"
    try:
        if gruppe:
            os.killpg(proc.pid, 15)
        else:
            proc.terminate()
        proc.wait(timeout=10)
    except (subprocess.TimeoutExpired, OSError):
        if gruppe:
            os.killpg(proc.pid, 9)
        else:
            proc.kill()
        proc.wait(timeout=10)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    programm = Path(sys.argv[1]).resolve()
    if not programm.is_file():
        print(f"FEHLER  {programm} fehlt")
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="pdfsm-rauchtest-gui-"))
    daten, home, scans = tmp / "daten", tmp / "home", tmp / "Scans"
    for d in (daten, home, scans):
        d.mkdir()
    beispiel_pdf(scans / "Beispiel.pdf")
    protokoll = daten / "logs" / "pdf_sortier_meister.log"

    env = dict(os.environ)
    env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env["PDFSM_DATA_DIR"] = str(daten)
    env["HOME"] = str(home)
    env["XDG_DATA_HOME"] = str(home / ".local" / "share")
    env["XDG_CONFIG_HOME"] = str(home / ".config")
    env["PDFSM_LANGUAGE"] = "de"
    # AppImage ohne FUSE (CI-Rechner): Inhalt auspacken und von dort starten
    env.setdefault("APPIMAGE_EXTRACT_AND_RUN", "1")

    ausgabe = tmp / "ausgabe.txt"
    ergebnis = 1
    with open(ausgabe, "wb") as aus:
        proc = subprocess.Popen([str(programm), str(scans)], cwd=tmp, env=env, stdout=aus, stderr=subprocess.STDOUT,
                                start_new_session=sys.platform != "win32")
        try:
            ende = time.monotonic() + WARTEN_START
            text = ""
            while time.monotonic() < ende:
                if proc.poll() is not None:
                    break
                if protokoll.is_file():
                    text = protokoll.read_text(encoding="utf-8", errors="replace")
                    if ZEILE in text:
                        break
                time.sleep(1)
            if proc.poll() is not None:
                print(f"FEHLER  Programm hat sich beim Start beendet (Rueckgabewert {proc.returncode})")
            elif ZEILE not in text:
                print(f"FEHLER  nach {WARTEN_START:.0f} s kein '{ZEILE}' im Protokoll")
            else:
                time.sleep(WARTEN_DANACH)
                if proc.poll() is not None:
                    print(f"FEHLER  Programm hat sich nach dem Start beendet (Rueckgabewert {proc.returncode})")
                else:
                    bildschirmfoto(env)
                    for zeile in text.splitlines():
                        if "Start:" in zeile:
                            print(f"OK  {zeile.strip()}")
                    print(f"OK  laeuft {WARTEN_DANACH:.0f} s nach dem Start weiter")
                    ergebnis = 0
        finally:
            beenden(proc)

    if ergebnis != 0:
        print("---- Ausgabe des Programms ----")
        print(ausgabe.read_text(encoding="utf-8", errors="replace")[-6000:])
        if protokoll.is_file():
            print("---- Protokoll ----")
            print(protokoll.read_text(encoding="utf-8", errors="replace")[-6000:])
    else:
        print("Rauchtest der Oberflaeche bestanden.")
    shutil.rmtree(tmp, ignore_errors=True)
    return ergebnis


if __name__ == "__main__":
    sys.exit(main())
