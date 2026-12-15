"""
PDF Sortier Meister - Haupteinstiegspunkt

Ein intelligentes Programm zum Sortieren und Umbenennen von gescannten PDFs.
"""

import sys
import time
from pathlib import Path

# Issue #546: Startzeiten ins Protokoll (der erste Start auf frischem Windows dauerte
# rund 50 s). Gemessen ab hier, also nach dem PyInstaller-Bootloader.
_START = time.monotonic()

# Nativer PyInstaller-Splash: wird bereits vom Bootloader angezeigt,
# BEVOR diese Datei ausgefuehrt wird. Wir importieren das Modul nur,
# um den Splash spaeter schliessen zu koennen. In der Dev-Umgebung
# (python main.py) existiert es nicht -> stillschweigend ignorieren.
try:
    import pyi_splash  # type: ignore
    _HAS_PYI_SPLASH = True
except ImportError:
    _HAS_PYI_SPLASH = False

# Füge src zum Pfad hinzu für relative Imports
src_path = Path(__file__).parent.parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))


def _erststart_hinweis_planen():
    """Plant den Hinweis zum langsamen ersten Start im Bootloader-Startbild (Issue #546).

    Auf frischem Windows prueft Defender beim ersten Start jede Programmdatei,
    und die Imports unten brauchen dann rund 40 s. Schon jetzt laeuft Python,
    aber noch keine Qt-Oberflaeche; nur das Startbild des PyInstaller-Bootloaders
    ist zu sehen. Ein Zeitgeber-Thread schreibt den Satz nach 5 s hinein, wenn
    das Startbild dann noch steht. Nur im gebauten Programm mit Startbild
    (Windows), sonst ``None``. Die Sprache liest ``src.i18n`` ohne Qt aus der
    Konfiguration.
    """
    if not _HAS_PYI_SPLASH:
        return None
    try:
        from src.i18n import tr
        from src.utils.startbild import erststart_hinweis_planen

        text = tr("Erster Start: Windows prüft das Programm, das kann bis zu einer Minute dauern.")

        def anzeigen(t):
            if pyi_splash.is_alive():
                pyi_splash.update_text(t)

        return erststart_hinweis_planen(anzeigen, text)
    except Exception:
        return None


_ERSTSTART_HINWEIS = _erststart_hinweis_planen()

from PyQt6.QtWidgets import QApplication, QSplashScreen
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon

# Issue #546: Zwischenzeit nach Qt, damit das Protokoll zeigt, ob die Zeit beim
# Laden von Qt oder beim Laden der eigenen Programmteile vergeht.
_QT_GELADEN = time.monotonic() - _START

from src.gui.main_window import MainWindow
from src.gui.setup_wizard import SetupWizard
from src.core.was_ist_neu import versionswechsel_merken
from src.utils.config import get_config
from src.utils.logging_config import setup_logging, get_logger
from src.utils.single_instance import (
    SingleInstanceServer,
    try_send_to_running_instance,
)
from src.utils.explorer_integration import refresh_context_menu_label, update_launcher_script

# Versionsnummer zentral definiert
__version__ = "0.35.0"


def _schedule_startup_hints(window, delay_ms: int = 300) -> None:
    """Zeigt Erste-Schritte- und Backup-Hinweis kurz nach dem Start.

    Reihenfolge: Erste Schritte (Issue #51) vor dem Backup-Hinweis, weil der
    Workflow wichtiger ist als die Backup-Erinnerung. Beim Erststart wird die
    Funktion erst NACH dem Einrichtungsassistenten aufgerufen, damit die
    Dialoge nicht ueber dem offenen Assistenten erscheinen.

    Pro Start erscheint hoechstens EIN Fenster: der erste faellige Hinweis in
    der Reihenfolge Erste Schritte, Backup-Hinweis, Backup-Frage (#14),
    Unterstuetzen (#115). Die uebrigen kommen bei einem spaeteren Start dran.
    """

    def show_startup_hints():
        for hinweis in (
            window.show_first_steps_hint,
            window.show_backup_hint,
            window.check_backup_reminder,
            window.show_support_hint,
        ):
            if hinweis():
                break

    QTimer.singleShot(delay_ms, show_startup_hints)


def _startzeit(logger, abschnitt: str) -> None:
    """Protokolliert, wie lange der Start bis ``abschnitt`` gedauert hat (Issue #546)."""
    logger.info(f"Start: {abschnitt} nach {time.monotonic() - _START:.1f} s")


def _apply_wizard_result(window, config):
    """Aktualisiert das Hauptfenster nach dem Einrichtungs-Assistenten.

    Laedt die PDFs aus dem neu gesetzten Scan-Ordner und initialisiert den
    LLM-Provider neu, damit die Statusleiste den tatsaechlichen Zustand zeigt.
    Ohne diesen Aufruf bleibt der HybridClassifier des Hauptfensters auf dem
    Provider "none" haengen, mit dem er VOR dem Wizard gebaut wurde, und die
    Statusleiste zeigt "LLM: Aus" bis zum naechsten Neustart (Issue #65).
    Spiegelt den Ablauf von MainWindow.open_setup_wizard() fuer den
    nachtraeglichen Aufruf ueber das Menue.

    Geladen wird wie beim normalen Start (``_start_laden``): Scan- und Zielordner
    neu lesen und die erste PDF gleich auswaehlen (Issue #292, #543).
    """
    scan_folder = config.get_scan_folder()
    if scan_folder:
        window._start_laden()
        get_logger("main").info(
            f"Nach dem Assistenten: Scan-Ordner {scan_folder}, "
            f"{len(getattr(window, 'pdf_widgets', None) or [])} Datei(en) geladen"
        )
    window._on_settings_changed()


def _extract_path_arg(argv: list[str]) -> str:
    """
    Liefert das erste Argument, das auf einen existierenden Ordner ODER
    eine .pdf-Datei zeigt, oder einen leeren String. Damit kann der
    Explorer entweder einen geklickten Ordner oder eine geklickte PDF
    als positionales Argument uebergeben (siehe launcher.cmd).
    """
    for arg in argv[1:]:
        if not arg or arg.startswith("-"):
            continue
        try:
            p = Path(arg)
        except OSError:
            continue
        if not p.exists():
            continue
        if p.is_dir():
            return str(p.resolve())
        if p.is_file() and p.suffix.lower() == ".pdf":
            return str(p.resolve())
    return ""


def main():
    """Hauptfunktion - startet die Anwendung."""
    # Logging initialisieren (vor allem anderen!)
    setup_logging()
    logger = get_logger("main")
    logger.info(f"Version {__version__}")
    logger.info(f"Start: Qt geladen nach {_QT_GELADEN:.1f} s")
    _startzeit(logger, "Programmteile geladen")

    # Zertifikate ueber das Betriebssystem pruefen (Issue #551): Auf frischem
    # Windows fehlen sonst Stammzertifikate, und die Update-Pruefung scheitert.
    # Vor jedem Netzaufruf; scheitert es, bleibt alles wie bisher.
    from src.utils.zertifikate import systemzertifikate_nutzen
    systemzertifikate_nutzen()

    # Ggf. uebergebener Pfad aus Kommandozeile (Explorer-Kontextmenue):
    # entweder ein Ordner ODER eine .pdf-Datei.
    path_arg = _extract_path_arg(sys.argv)

    # Falls bereits eine Instanz laeuft, den Pfad dorthin schicken und
    # ohne UI beenden. Wenn kein Pfad uebergeben wurde, trotzdem
    # versuchen, die laufende Instanz nach vorne zu holen (leerer Pfad
    # signalisiert "nur aktivieren").
    if try_send_to_running_instance(path_arg):
        logger.info("Laufende Instanz benachrichtigt, beende Zweitstart.")
        sys.exit(0)

    # Vorgemerkte Wiederherstellung (Extras > Daten wiederherstellen, Issue #98)
    # einspielen, BEVOR Config und Datenbanken geoeffnet werden.
    try:
        from src.utils.backup import apply_pending_restore
        from src.utils.platform_paths import get_app_data_dir
        restored = apply_pending_restore(get_app_data_dir())
        if restored:
            logger.info(f"Sicherung eingespielt: {', '.join(restored)}")
    except Exception as e:
        logger.error(f"Wiederherstellung der Sicherung fehlgeschlagen: {e}")

    # Launcher-Skript fuer das Explorer-Kontextmenue aktualisieren.
    # Das passiert bei jedem Start, damit der Registry-Eintrag stets auf
    # die aktuell verwendete .exe bzw. python-Installation zeigt.
    try:
        update_launcher_script()
    except Exception as e:
        logger.debug(f"Launcher-Skript konnte nicht aktualisiert werden: {e}")

    # Beschriftung eines schon vorhandenen Explorer-Eintrags nachziehen (#480).
    try:
        refresh_context_menu_label()
    except Exception as e:
        logger.debug(f"Explorer-Eintrag konnte nicht neu beschriftet werden: {e}")

    # High-DPI Skalierung aktivieren
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    # Anwendung erstellen
    app = QApplication(sys.argv)

    # Single-Instance-Server sofort starten (Issue #543): Ein zweiter Start waehrend
    # eines langsamen ersten (Erstpruefung durch Windows Defender) holt dann nur dieses
    # Programm nach vorn, statt ein zweites mit eigenem Assistenten zu oeffnen.
    # Spaetere Aufrufe (Explorer-Kontextmenue) kommen als folder_received-Signal an.
    instance_server = SingleInstanceServer()
    instance_server_laeuft = instance_server.start()

    # Standardknoepfe ("Ja"/"Nein"/"Abbrechen") in der Sprache der Oberflaeche (Issue #410)
    try:
        from src.gui.qt_sprache import qt_texte_einrichten
        qt_texte_einrichten(app)
    except Exception as e:
        logger.debug(f"Qt-Uebersetzung konnte nicht geladen werden: {e}")

    # App-Icon (Fenster + Taskleiste). Unter Windows zusaetzlich eine eigene
    # AppUserModelID setzen, sonst zeigt die Taskleiste im Dev-Modus das
    # Python-Icon statt unseres.
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "JosiCreate.PDFSortierMeister"
            )
        except Exception:
            pass
    icon_candidates = [
        Path(getattr(sys, "_MEIPASS", src_path)) / "icon.png",
        src_path / "icon.png",
    ]
    icon_path = next((p for p in icon_candidates if p.exists()), None)
    if icon_path is not None:
        app.setWindowIcon(QIcon(str(icon_path)))
    app.setApplicationName("PDF Sortier Meister")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("PDF Sortier Meister")

    # Farbschema (Issue #238): Fusion-Stil mit eigener heller oder dunkler
    # Palette nach Einstellung (Hell / Dunkel / wie das System). Dazu eigene,
    # kontrastreiche Checkboxen mit Haekchen (siehe checkbox_style); Widgets
    # mit eigenem Indikator-Stylesheet behalten ihres.
    from src.gui import farben
    from src.gui.checkbox_style import checkbox_stylesheet, write_check_icon
    from src.utils.platform_paths import get_app_data_dir
    haekchen = write_check_icon(get_app_data_dir())
    farben.einrichten(app, get_config(), lambda: checkbox_stylesheet(haekchen))

    # SplashScreen: im gefrorenen Build zeigt PyInstaller den Splash bereits
    # vom Bootloader aus an (siehe .spec). Der Qt-Splash dient nur als
    # Fallback fuer die Dev-Umgebung (python main.py).
    splash = None
    if not _HAS_PYI_SPLASH:
        # Splashbild neben der .exe oder im Projekt-Root suchen, in der
        # Sprache der Oberflaeche, wenn es dafuer eine Fassung gibt (#359)
        from src.i18n import current_language
        from src.utils.startbild import bild_fuer_sprache
        splash_path = bild_fuer_sprache(
            [Path(getattr(sys, "_MEIPASS", src_path)), src_path], current_language()
        )
        scaled_pixmap = None
        if splash_path is not None:
            # Version rechts unten einblenden (aus dem Quelltext mit "dev" und
            # Kurz-Hash), in echten Pixeln fuer die Bildschirmskalierung gerechnet
            from src.utils.startbild import qt_startbild, versionstext
            screen = app.primaryScreen()
            scaled_pixmap = qt_startbild(
                splash_path,
                versionstext(__version__),
                screen.devicePixelRatio() if screen is not None else 1.0,
            )
        if scaled_pixmap is not None:
            splash = QSplashScreen(scaled_pixmap)
            splash.setWindowFlags(
                splash.windowFlags() | Qt.WindowType.WindowStaysOnTopHint
            )
            splash.show()
            app.processEvents()

    # Konfiguration laden
    config = get_config()

    # Erster Start nach einem Update? (Issue #585) Hier, weil danach der Assistent oder ein
    # uebergebener Ordner den Scan-Ordner setzt, an dem eine Erstinstallation erkannt wird.
    aktualisiert = versionswechsel_merken(config, __version__)

    # Hauptfenster erstellen
    window = MainWindow()
    _startzeit(logger, "Hauptfenster gebaut")
    if aktualisiert:
        window.neu_hinweis_zeigen(__version__)

    # Haenger sichtbar machen (Issue #407): steht die Oberflaeche laenger als 10 s still,
    # kommt der Aufrufstapel ins Protokoll. Erst ab hier, damit der Programmstart nicht zaehlt.
    try:
        from src.utils import haenger_waechter
        from src.utils.logging_config import get_log_directory
        haenger_waechter.starten(app, get_log_directory())
    except Exception as e:
        logger.debug(f"Haenger-Waechter nicht gestartet: {e}")

    # Pfade, die waehrend des Starts ankamen, jetzt nachreichen (Issue #543)
    if instance_server_laeuft:
        instance_server.verbinden(window.handle_external_path)

    # Wurde ein Pfad als Argument uebergeben (Erststart aus dem
    # Explorer), den Scan-Ordner setzen. Ist das Argument eine PDF,
    # wird der enthaltende Ordner verwendet; die Auto-Selektion der
    # Datei passiert nach window.show() weiter unten.
    if path_arg:
        config = get_config()
        arg_path = Path(path_arg)
        scan_target = arg_path if arg_path.is_dir() else arg_path.parent
        config.set_scan_folder(str(scan_target))

    # Beim ersten Start (kein Scan-Ordner) wartet das Vorladen, bis der
    # Einrichtungs-Assistent geschlossen ist (Issue #550). Vor window.show(),
    # dessen processEvents() die Start-Zeitgeber sonst schon ausloesen koennte.
    if not config.get_scan_folder():
        window.einrichtung_beginnt()

    # Hauptfenster anzeigen (unter dem SplashScreen)
    window.show()
    app.processEvents()
    _startzeit(logger, "Hauptfenster sichtbar")

    # SplashScreen schliessen wenn Thumbnails geladen sind.
    # Safety-Fallback: spaetestens nach 15s schliessen, falls z.B. kein
    # Scan-Ordner konfiguriert ist und thumbnails_loaded nicht feuert.
    _splash_closed = {"done": False}

    def close_splash(show_hints: bool = True):
        if _splash_closed["done"]:
            return
        _splash_closed["done"] = True
        if _ERSTSTART_HINWEIS is not None:
            _ERSTSTART_HINWEIS.cancel()
        if splash is not None:
            splash.close()
        if _HAS_PYI_SPLASH:
            try:
                pyi_splash.close()
            except Exception:
                pass
        window.raise_()
        window.activateWindow()
        # Hinweise erst zeigen, wenn der Splash weg ist. Beim Erststart
        # uebernimmt das der Wizard-Zweig unten, sonst laegen die Dialoge
        # ueber dem offenen Assistenten.
        if show_hints:
            _schedule_startup_hints(window)

    window.thumbnails_loaded.connect(close_splash)
    QTimer.singleShot(15000, close_splash)

    # Beim ersten Start: Einrichtungs-Wizard anzeigen
    if not config.get_scan_folder():
        # Splash sofort schliessen: ohne Scan-Ordner feuert thumbnails_loaded
        # nie und der Splash laege 15s ueber dem Wizard (Issue #50)
        close_splash(show_hints=False)
        wizard = SetupWizard(window)
        wizard.exec()
        # Nach dem Wizard: Hauptfenster mit neuem Scan-Ordner und LLM-Status
        # aktualisieren (Closes #65)
        _apply_wizard_result(window, config)
        # Laden und Vorladen nachholen, die waehrend des Assistenten warteten (#550)
        window.einrichtung_beendet()
        # Erst jetzt die Erste-Schritte-/Backup-Hinweise, nicht waehrend
        # der Assistent offen ist
        _schedule_startup_hints(window)
    # Hat ein Zweitstart den Scan-Ordner inzwischen gesetzt, kam kein Assistent:
    # Vorladen trotzdem freigeben (ohne Wirkung, wenn nichts wartet)
    window.einrichtung_beendet()

    # Update-Pruefung im Hintergrund, kurz nach dem Start (Issue #73).
    # Bewusst hier und nicht im MainWindow-Konstruktor, damit Tests und
    # Dialoge, die ein MainWindow erzeugen, keine Netzwerkzugriffe ausloesen.
    window.schedule_update_check()

    # Falls als Argument eine PDF-Datei uebergeben wurde, diese nach dem
    # initialen Laden auswaehlen und den Rename-Dialog oeffnen. Kurze
    # Verzoegerung, damit load_pdfs() die Widgets erstellt hat.
    if path_arg:
        arg_path = Path(path_arg)
        if arg_path.is_file() and arg_path.suffix.lower() == ".pdf":
            QTimer.singleShot(
                300,
                lambda p=arg_path: window.handle_external_path(str(p)),
            )

    # Anwendungsschleife starten
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
