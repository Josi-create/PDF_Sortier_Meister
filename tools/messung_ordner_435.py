"""Messung zu Issue #435: Wie lange steht die Oberflaeche beim Wechsel in einen grossen Ordner?

Baut einen Ordner mit erfundenen PDFs, oeffnet das echte Hauptfenster unsichtbar (eigene
Konfiguration im Temp-Ordner, KI aus) und wechselt zweimal in den Ordner: erster Besuch
(Kachelbilder werden gerendert) und zweiter Besuch (Kachelbilder kommen aus dem Cache).

Gemessen wird je Besuch:
- ``Aufruf``: Dauer des Ordnerwechsels selbst (``_navigate_to_folder``)
- ``laengste Pause``: laengste Zeit, in der die Ereignisschleife nicht zum Zug kam (ein 5-ms-Timer
  tickt mit); so lange reagiert das Fenster am Stueck nicht
- ``erste Bilder`` / ``alle Bilder``: Zeit, bis die ersten 20 bzw. alle Kachelbilder da sind
- ``Threads``: hoechste Zahl gleichzeitig laufender Lade-Threads (Stichprobe alle 5 ms)

Aufruf im Worktree (nichts wird sichtbar)::

    set PYTHONPATH=.
    venv\\Scripts\\python.exe tools\\messung_ordner_435.py --anzahl 400
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PDFSM_LANGUAGE", "de")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def pdfs_erzeugen(ordner: Path, anzahl: int) -> None:
    import fitz

    ordner.mkdir(parents=True, exist_ok=True)
    for i in range(anzahl):
        doc = fitz.open()
        seite = doc.new_page()
        seite.insert_text((72, 90), f"Musterfirma GmbH - Rechnung {i:04d}", fontsize=16)
        for z in range(12):
            seite.insert_text((72, 140 + 22 * z), f"Position {z + 1}: erfundene Zeile für die Messung", fontsize=11)
        doc.save(str(ordner / f"Rechnung Musterfirma {i:04d}.pdf"))
        doc.close()


def fenster_bauen(tmp: Path, start_ordner: Path):
    """Echtes Hauptfenster mit eigener Konfiguration und Datenbank unter ``tmp``."""
    import pytest

    from tests.conftest import patch_singletons
    from src.utils import config as cfg_mod
    from src.utils import database as db_mod
    from src.ml import classifier as cl_mod
    from src.ml import hybrid_classifier as hc_mod
    from src.core import pdf_cache as pc_mod

    mp = pytest.MonkeyPatch()
    konfig = cfg_mod.Config(config_path=tmp / "daten" / "config.json")
    konfig.set("persist_pdf_cache", False)
    konfig.set_scan_folder(str(start_ordner))
    mp.setattr(pc_mod.PDFCache, "_instance", None)
    datenbank = db_mod.Database(db_path=str(tmp / "daten" / "messung.db"))
    patch_singletons(mp, {
        "get_config": lambda: konfig,
        "get_database": lambda: datenbank,
        "get_classifier": cl_mod.PDFClassifier,
        "get_hybrid_classifier": hc_mod.HybridClassifier,
        "get_pdf_cache": pc_mod.PDFCache,
    })
    from PyQt6.QtCore import QSettings
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp / "qsettings"))

    from src.gui import main_window as mw_mod
    mp.setattr(mw_mod.QMainWindow, "showMaximized", lambda self: self.resize(1600, 900))
    mp.setattr(mw_mod, "index_melden", lambda *a, **k: None)
    fenster = mw_mod.MainWindow()
    fenster.resize(1600, 900)
    fenster.show()  # offscreen: kein sichtbares Fenster
    return fenster, mp


def besuch_messen(app, fenster, ordner: Path, anzahl: int, zeitlimit: float) -> dict:
    from PyQt6.QtCore import QTimer

    from src.gui.kachelbild_warteschlange import kachelbild_warteschlange

    letzter = [time.perf_counter()]
    pause = [0.0]
    threads_max = [0]

    def tick():
        jetzt = time.perf_counter()
        pause[0] = max(pause[0], jetzt - letzter[0])
        letzter[0] = jetzt
        threads_max[0] = max(threads_max[0], kachelbild_warteschlange().laufend())

    takt = QTimer()
    takt.setInterval(5)
    takt.timeout.connect(tick)
    takt.start()
    app.processEvents()
    letzter[0] = time.perf_counter()
    pause[0] = 0.0

    start = time.perf_counter()
    fenster._navigate_to_folder(ordner)
    aufruf = time.perf_counter() - start

    def mit_bild() -> int:
        return sum(1 for w in fenster.pdf_widgets if getattr(w, "_original_pixmap", None) is not None)

    erste = None
    while time.perf_counter() - start < zeitlimit:
        app.processEvents()
        n = mit_bild()
        if erste is None and n >= min(20, anzahl):
            erste = time.perf_counter() - start
        if n >= anzahl and not fenster.kacheln_im_aufbau():
            break
        time.sleep(0.001)
    alle = time.perf_counter() - start
    takt.stop()
    return {
        "aufruf": aufruf, "pause": pause[0], "erste": erste, "alle": alle,
        "kacheln": len(fenster.pdf_widgets), "bilder": mit_bild(), "threads": threads_max[0],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--anzahl", type=int, default=400)
    parser.add_argument("--zeitlimit", type=float, default=120.0, help="Sekunden je Besuch")
    args = parser.parse_args()

    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    with tempfile.TemporaryDirectory(prefix="pdfsm-messung-435-", ignore_cleanup_errors=True) as tmp_name:
        tmp = Path(tmp_name)
        gross = tmp / "Archiv" / "Rechnungen"
        klein = tmp / "Archiv" / "Eingang"
        pdfs_erzeugen(gross, args.anzahl)
        pdfs_erzeugen(klein, 3)
        fenster, mp = fenster_bauen(tmp, klein)
        try:
            ende = time.perf_counter() + 3.0  # Start-Timer und Hintergrundarbeit des Starts abwarten
            while time.perf_counter() < ende:
                app.processEvents()
                time.sleep(0.005)
            print(f"{args.anzahl} PDFs, Plattform {os.environ.get('QT_QPA_PLATFORM')}")
            print(f"{'Besuch':<8}{'Aufruf':>9}{'längste Pause':>16}{'erste Bilder':>14}{'alle Bilder':>13}{'Bilder':>9}{'Threads':>9}")
            ergebnisse = []
            for name in ("erster", "zweiter"):
                if name == "zweiter":
                    fenster._navigate_to_folder(klein)
                    ende = time.perf_counter() + 1.0
                    while time.perf_counter() < ende:
                        app.processEvents()
                        time.sleep(0.005)
                m = besuch_messen(app, fenster, gross, args.anzahl, args.zeitlimit)
                ergebnisse.append(m)
                erste = f"{m['erste']:.2f} s" if m["erste"] is not None else "-"
                print(
                    f"{name:<8}{m['aufruf']:>7.2f} s{m['pause']:>14.2f} s{erste:>14}{m['alle']:>11.2f} s"
                    f"{m['bilder']:>5}/{m['kacheln']:<4}{m['threads']:>8}"
                )
        finally:
            fenster.close()
            mp.undo()
        return 0 if all(m["bilder"] >= args.anzahl for m in ergebnisse) else 1


if __name__ == "__main__":
    raise SystemExit(main())
