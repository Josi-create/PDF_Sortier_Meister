"""
PDF-Analyse-Cache für PDF Sortier Meister

Cached PDF-Analysen für schnellere Interaktion:
- Bereits analysierte PDFs werden nicht erneut analysiert
- Hintergrund-Analyse mit niedriger Priorität
- Pre-Caching für noch nicht analysierte PDFs
- Persistente Speicherung (optional) für schnellen Neustart
"""

import itertools
import json
import logging
import queue
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from threading import Event, Lock
from typing import Optional, Callable

from PyQt6.QtCore import QThread, pyqtSignal, QObject

from src.core.llm_activity import KIND_SUGGEST, get_llm_activity
from src.i18n import tr

logger = logging.getLogger("pdf_sortier_meister.cache")


@dataclass
class LLMSuggestion:
    """Ein LLM-Namensvorschlag."""
    filename: str
    confidence: float = 0.0
    source: str = "llm"
    metadata: Optional[dict] = None  # Extrahierte Metadaten (Phase 16)


@dataclass
class PDFAnalysisResult:
    """Ergebnis einer PDF-Analyse."""
    pdf_path: Path
    extracted_text: str = ""
    keywords: list[str] = field(default_factory=list)
    dates: list = field(default_factory=list)
    analyzed_at: datetime = field(default_factory=datetime.now)
    file_modified: float = 0.0  # mtime der Datei bei Analyse
    # LLM-Vorschläge (optional, werden im Hintergrund nachgeladen)
    llm_suggestions: list[LLMSuggestion] = field(default_factory=list)
    llm_fetched: bool = False  # True wenn LLM-Vorschläge abgerufen wurden
    # Lesbarkeit der OCR (alle, gut) fuer die Markierung "Text schlecht erkannt" (Issue #47); None = unbekannt
    ocr_lesbarkeit: Optional[tuple[int, int]] = None
    # Seiten, deren Texterkennung wegen der Zeitgrenze fehlt (Issue #415); nur fuer diesen Programmlauf
    ocr_ohne_seiten: tuple[int, ...] = ()


class PDFAnalysisWorker(QThread):
    """Worker-Thread für Hintergrund-PDF-Analyse."""

    # Zeitgrenze fuer die Texterkennung einer Datei (Issue #415). Danach geht es mit dem bis dahin
    # erkannten Text weiter, damit eine schwierige Datei nicht die Vorschlaege aller anderen aufhaelt.
    OCR_FRIST_S = 180.0

    # Signale
    analysis_complete = pyqtSignal(Path, object)  # (pdf_path, PDFAnalysisResult)
    analysis_error = pyqtSignal(Path, str)  # (pdf_path, error_message)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue: queue.PriorityQueue = queue.PriorityQueue()
        self._running = True
        self._current_pdf: Optional[Path] = None
        self._lock = Lock()
        # Eingereihte PDFs mit ihrer besten Prioritaet (Issue #108): dieselbe
        # PDF landete vorher mehrfach in der Queue (Pre-Cache + Klick + Klick),
        # jede Kopie lief die volle OCR erneut.
        self._queued: dict[Path, int] = {}
        # Issue #415: Ein Klick ueberholt eine laufende Vorab-Analyse
        self._current_priority = 0
        self._ueberholen = Event()

    def add_task(self, pdf_path: Path, priority: int = 5):
        """
        Fügt eine Analyse-Aufgabe zur Queue hinzu.

        Bereits eingereihte PDFs werden nicht doppelt analysiert; eine
        dringendere Anfrage (kleinere Zahl) ueberholt eine wartende.

        Args:
            pdf_path: Pfad zur PDF
            priority: 1 = höchste Priorität (User-Interaktion), 10 = niedrigste (Pre-Cache)
        """
        with self._lock:
            known = self._queued.get(pdf_path)
            if known is not None and known <= priority:
                return
            self._queued[pdf_path] = priority
            # Angeklickte Datei (Prioritaet 1): eine gerade laufende Vorab-Analyse einer anderen
            # Datei bricht ab und stellt sich wieder an (Issue #415)
            if (priority <= 1 and self._current_pdf is not None and self._current_pdf != pdf_path
                    and self._current_priority > priority):
                self._ueberholen.set()
        self._queue.put((priority, time.time(), pdf_path))

    def queued_count(self) -> int:
        """Anzahl unterschiedlicher PDFs, die noch auf Analyse warten."""
        with self._lock:
            return len(self._queued)

    def _dequeue(self, timeout: float = 1.0) -> Optional[Path]:
        """Naechste PDF aus der Queue; veraltete Duplikate werden uebersprungen.

        Returns:
            Pfad, oder None bei Timeout/Stop-Dummy/uebersprungenem Duplikat.
        """
        priority, _timestamp, pdf_path = self._queue.get(timeout=timeout)
        if pdf_path is None:
            return None
        with self._lock:
            if self._queued.get(pdf_path) != priority:
                return None  # ueberholt oder schon analysiert
            del self._queued[pdf_path]
            self._current_priority = priority
        return pdf_path

    def add_urgent(self, pdf_path: Path):
        """Fügt eine dringende Analyse hinzu (User hat geklickt)."""
        self.add_task(pdf_path, priority=1)

    def add_background(self, pdf_path: Path):
        """Fügt eine Hintergrund-Analyse hinzu."""
        self.add_task(pdf_path, priority=10)

    def get_current_pdf(self) -> Optional[Path]:
        """Gibt die aktuell analysierte PDF zurück."""
        with self._lock:
            return self._current_pdf

    def stop(self):
        """Stoppt den Worker."""
        self._running = False
        # Dummy-Task um Queue zu unblockieren
        self._queue.put((0, 0, None))

    def run(self):
        """Worker-Loop."""
        from src.core.office_analyse import analysiere as office_analysiere
        from src.core.office_convert import ist_office_datei
        from src.core.pdf_analyzer import AnalyseAbgebrochen, PDFAnalyzer

        while self._running:
            try:
                # Warte auf nächste Aufgabe (mit Timeout für sauberes Beenden)
                try:
                    pdf_path = self._dequeue(timeout=1.0)
                except queue.Empty:
                    continue

                if pdf_path is None:
                    continue

                with self._lock:
                    self._current_pdf = pdf_path
                    prioritaet = self._current_priority
                    self._ueberholen.clear()

                # PDF analysieren
                try:
                    if not pdf_path.exists():
                        continue

                    t0 = time.perf_counter()
                    if ist_office_datei(pdf_path):  # .docx/.xlsx (Issue #9): Text aus dem Suchmodul
                        text, keywords, dates = office_analysiere(pdf_path)
                        result = PDFAnalysisResult(
                            pdf_path=pdf_path,
                            extracted_text=text,
                            keywords=keywords,
                            dates=dates,
                            file_modified=pdf_path.stat().st_mtime
                        )
                        pages, ocr_used = 1, False
                    else:
                        with PDFAnalyzer(pdf_path) as analyzer:
                            analyzer.ocr_frist_s = self.OCR_FRIST_S
                            analyzer.ocr_abbrechen = self._ueberholen.is_set
                            result = PDFAnalysisResult(
                                pdf_path=pdf_path,
                                extracted_text=analyzer.extract_text(),
                                keywords=analyzer.extract_keywords(),
                                dates=analyzer.extract_dates(),
                                file_modified=pdf_path.stat().st_mtime,
                                ocr_lesbarkeit=analyzer.ocr_lesbarkeit,
                                ocr_ohne_seiten=tuple(analyzer.ocr_ohne_seiten),
                            )
                            pages = analyzer.page_count
                            ocr_used = analyzer.ocr_used
                    ms = (time.perf_counter() - t0) * 1000.0
                    # Gegenstueck zur "Klick ..."-Zeile des StepTimers: der
                    # asynchrone Teil war im Log bisher unsichtbar (Issue #108)
                    line = (f"Analyse {pdf_path.name} {ms:.0f} ms: seiten {pages} | "
                            f"ocr {'ja' if ocr_used else 'nein'} | "
                            f"zeichen {len(result.extracted_text)}")
                    if result.ocr_ohne_seiten:
                        line += f" | zeitgrenze {self.OCR_FRIST_S:.0f} s, ohne seiten {len(result.ocr_ohne_seiten)}"
                    (logger.info if ms >= 100 else logger.debug)(line)

                    self.analysis_complete.emit(pdf_path, result)

                except AnalyseAbgebrochen:
                    # Ein Klick hat die Vorab-Analyse ueberholt: wieder anstellen, kein Ergebnis melden
                    logger.debug("Vorab-Analyse unterbrochen, eine angeklickte Datei geht vor")
                    self.add_task(pdf_path, prioritaet)

                except Exception as e:
                    self.analysis_error.emit(pdf_path, str(e))

                finally:
                    with self._lock:
                        self._current_pdf = None

            except Exception:
                # Worker soll nicht abstürzen, aber Fehler nicht verschlucken
                logger.exception("PDFAnalysisWorker: unerwarteter Fehler")


class LLMSuggestionWorker(QThread):
    """Worker-Thread für Hintergrund-LLM-Abruf."""

    # Signale
    suggestions_complete = pyqtSignal(Path, list)  # (pdf_path, list[LLMSuggestion])
    suggestions_error = pyqtSignal(Path, str)  # (pdf_path, error_message)
    suggestions_skipped = pyqtSignal(Path)  # LLM nicht verfuegbar -> nicht abgerufen

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue: queue.PriorityQueue = queue.PriorityQueue()
        self._running = True
        self._current_pdf: Optional[Path] = None
        self._lock = Lock()
        self._hybrid_classifier = None
        # Eingereihte PDFs mit ihrer besten Prioritaet (wie bei der Analyse, Issue #108):
        # eine dringende Anfrage (Issue #218) ueberholt eine wartende Vorab-Anfrage,
        # ohne dass die KI dieselbe PDF danach ein zweites Mal gefragt wird
        self._queued: dict[Path, int] = {}
        # Juengste Analyse je wartender PDF: aendert sich der Inhalt, waehrend die PDF noch
        # wartet (Zusammenfuehren, Drehen), fragt der Worker mit dem neuen Text - nicht mit dem,
        # der beim ersten Einreihen galt
        self._analysen: dict[Path, PDFAnalysisResult] = {}
        self._current_analyse: Optional[PDFAnalysisResult] = None  # womit die KI gerade gefragt wird
        # Laufende Nummer statt Uhrzeit als zweites Sortiermerkmal: bei gleicher Prioritaet und
        # gleicher Uhrzeit (Windows-Uhr: ~16 ms) verglich die Warteschlange sonst die Analysen
        self._reihenfolge = itertools.count(1)

    def add_task(self, pdf_path: Path, analysis_result: PDFAnalysisResult, priority: int = 5):
        """Fügt eine LLM-Abruf-Aufgabe zur Queue hinzu (dringendere ueberholt wartende)."""
        with self._lock:
            known = self._queued.get(pdf_path)
            self._analysen[pdf_path] = analysis_result
            if known is not None and known <= priority:
                return
            self._queued[pdf_path] = priority
        self._queue.put((priority, next(self._reihenfolge), pdf_path, analysis_result))

    def get_current_pdf(self) -> Optional[Path]:
        """Die PDF, fuer die gerade die KI gefragt wird."""
        with self._lock:
            return self._current_pdf

    def analyse_nachreichen(self, pdf_path: Path, analysis_result: PDFAnalysisResult) -> bool:
        """Meldet dem Worker die juengste Analyse einer schon eingereihten PDF.

        Wartet die PDF noch, wird sie spaeter mit dieser Analyse gefragt. Returns True, wenn
        die KI gerade mit einer ANDEREN (aelteren) Analyse an genau dieser PDF arbeitet - die
        Antwort dieses laufenden Aufrufs gilt dann dem alten Inhalt.
        """
        with self._lock:
            if pdf_path in self._queued:
                self._analysen[pdf_path] = analysis_result
            return self._current_pdf == pdf_path and self._current_analyse is not analysis_result

    def zuruecknehmen(self, pdf_path: Path) -> bool:
        """Streicht eine noch wartende Anfrage. False, wenn sie schon laeuft oder nicht da ist."""
        with self._lock:
            self._analysen.pop(pdf_path, None)
            return self._queued.pop(pdf_path, None) is not None

    def stop(self):
        """Stoppt den Worker."""
        self._running = False
        self._queue.put((0, 0, None, None))

    def run(self):
        """Worker-Loop für LLM-Abruf."""
        while self._running:
            try:
                try:
                    priority, timestamp, pdf_path, analysis_result = self._queue.get(timeout=1.0)
                except queue.Empty:
                    continue

                if pdf_path is None:
                    continue

                with self._lock:
                    if self._queued.get(pdf_path) != priority:
                        continue  # ueberholt (dringend erneut eingereiht) oder schon erledigt
                    del self._queued[pdf_path]
                    analysis_result = self._analysen.pop(pdf_path, analysis_result)
                    self._current_pdf = pdf_path
                    self._current_analyse = analysis_result

                try:
                    if not pdf_path.exists():
                        self.suggestions_skipped.emit(pdf_path)  # sonst bliebe sie "angefragt"
                        continue

                    # Hybrid-Classifier lazy laden
                    if self._hybrid_classifier is None:
                        try:
                            from src.ml.hybrid_classifier import get_hybrid_classifier
                            self._hybrid_classifier = get_hybrid_classifier()
                        except Exception as e:
                            logger.warning(f"LLM-Pre-Cache: Konnte Hybrid-Classifier nicht laden: {e}")
                            continue

                    # Prüfen ob LLM überhaupt verfügbar ist
                    if not self._hybrid_classifier.is_llm_available():
                        logger.debug(f"LLM-Pre-Cache: LLM nicht verfügbar, überspringe {pdf_path.name}")
                        self.suggestions_skipped.emit(pdf_path)
                        continue

                    # LLM-Vorschläge abrufen
                    from datetime import datetime as dt
                    from src.ml.hybrid_classifier import source_folder_hint
                    file_mtime = pdf_path.stat().st_mtime
                    file_date = dt.fromtimestamp(file_mtime).strftime("%Y-%m-%d")

                    detected_date = None
                    if analysis_result.dates:
                        detected_date = str(analysis_result.dates[0])

                    logger.debug(f"LLM-Pre-Cache: Rufe LLM ab für {pdf_path.name}...")
                    # Aktivitaetsanzeige (Issue #68): laufenden Aufruf melden,
                    # Dauer fliesst in die Schaetzung fuer die Statusleiste.
                    activity = get_llm_activity()
                    activity_token = activity.begin(KIND_SUGGEST, pdf_path.name)
                    llm_ok = False
                    try:
                        suggestions = self._hybrid_classifier.suggest_filename(
                            text=analysis_result.extracted_text or "",
                            current_filename=pdf_path.name,
                            keywords=analysis_result.keywords,
                            detected_date=detected_date,
                            use_llm=True,
                            file_date=file_date,
                            source_folder=source_folder_hint(pdf_path),
                        )
                        # Issue #436: nur eine echte Antwort des Modells zaehlt (als
                        # „geladen“ und fuer die Schaetzung), nicht der Rueckfall auf
                        # die lokalen Regeln
                        llm_ok = any(getattr(s, "source", "") == "llm" for s in suggestions or [])
                    finally:
                        activity.end(activity_token, success=llm_ok)

                    # Nur LLM-Vorschläge behalten (nicht lokale)
                    llm_suggestions = []
                    for s in suggestions:
                        if s.source == "llm":
                            llm_suggestions.append(LLMSuggestion(
                                filename=s.filename,
                                confidence=s.confidence,
                                source=s.source,
                                metadata=getattr(s, 'metadata', None),
                            ))

                    if not llm_suggestions:
                        # Kein KI-Vorschlag: als Fehler melden statt still als
                        # "abgerufen" zu cachen (sonst nie wieder ein Versuch)
                        err = getattr(self._hybrid_classifier, "last_llm_error", None)
                        self.suggestions_error.emit(
                            pdf_path, err or tr("KI hat keinen Vorschlag geliefert.")
                        )
                        continue

                    self.suggestions_complete.emit(pdf_path, llm_suggestions)

                except Exception as e:
                    self.suggestions_error.emit(pdf_path, str(e))

                finally:
                    with self._lock:
                        self._current_pdf = None
                        self._current_analyse = None

            except Exception:
                # Worker soll nicht abstürzen, aber Fehler nicht verschlucken
                logger.exception("LLMSuggestionWorker: unerwarteter Fehler")


class PDFCache(QObject):
    """
    Zentraler Cache für PDF-Analysen.

    Features:
    - Cached Analyse-Ergebnisse
    - Automatische Invalidierung bei Dateiänderung
    - Hintergrund-Worker für Analyse
    - Pre-Caching Unterstützung
    - Persistente Speicherung (SQLite) für schnellen Neustart
    """

    # Signale
    pdf_analyzed = pyqtSignal(Path)  # PDF wurde analysiert (aus Cache oder neu)
    llm_suggestions_ready = pyqtSignal(Path)  # LLM-Vorschläge wurden abgerufen
    llm_suggestions_failed = pyqtSignal(Path, str)  # LLM-Abruf fehlgeschlagen
    cache_ready = pyqtSignal()  # Alle PDFs im Pre-Cache analysiert

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        super().__init__()
        self._cache: dict[Path, PDFAnalysisResult] = {}
        self._lock = Lock()
        self._worker: Optional[PDFAnalysisWorker] = None
        self._llm_worker: Optional[LLMSuggestionWorker] = None
        # Worker, die nach stop_worker() noch laufen (z.B. mitten in einer
        # Analyse). Die Referenz muss erhalten bleiben: gibt der GC das
        # Python-Objekt eines laufenden QThread frei, loescht Qt den Thread im
        # Betrieb -> Absturz (Access Violation).
        self._stopping_workers: list[QThread] = []
        self._llm_queued: set[Path] = set()  # PDFs, die in der LLM-Queue stehen
        # Gescheiterte LLM-Abrufe: werden einmalig neu eingereiht, sobald
        # danach ein Abruf gelingt (Provider hat sich z.B. per Rueckfall
        # "gefangen"). _llm_retried verhindert Endlosschleifen.
        self._llm_failed: set[Path] = set()
        self._llm_retried: set[Path] = set()
        # PDFs, deren KI-Vorschlag gleich nach der Analyse dringend gebraucht wird
        # (Stapel-Ablage, Issue #218) - auch wenn die Vorabfrage ausgeschaltet ist
        self._llm_dringend: set[Path] = set()
        # PDFs, die neu analysiert wurden, waehrend die KI noch mit der alten Analyse an ihnen
        # arbeitet: die Antwort gilt dem alten Inhalt und wird verworfen, danach wird neu gefragt
        self._llm_veraltet: set[Path] = set()
        self._pending_callbacks: dict[Path, list[Callable]] = {}
        self._persist_cache = True  # Standardmäßig persistenten Cache nutzen
        self._db_path: Optional[Path] = None
        self._llm_precache_enabled = True  # LLM-Pre-Caching aktivieren (Default)
        # Schreibauftraege an die Cache-Datenbank aus dem GUI-Thread (siehe _save_spaeter)
        self._db_auftraege: queue.Queue = queue.Queue()
        self._db_schreiber: Optional[threading.Thread] = None
        self._initialized = True

        # Persistenten Cache initialisieren
        self._init_persistent_cache()

        # LLM-Pre-Cache Einstellung aus Config laden
        self._load_llm_precache_setting()

    def _init_persistent_cache(self):
        """Initialisiert die SQLite-Datenbank für persistenten Cache."""
        try:
            from src.utils.config import get_config
            config = get_config()

            # Cache-Pfad aus Config oder Standard
            data_dir = config.database_path.parent
            self._db_path = data_dir / "pdf_cache.db"

            # Persistenz-Einstellung aus Config
            self._persist_cache = config.get("persist_pdf_cache", True)

            if not self._persist_cache:
                return

            # Datenbank erstellen/öffnen
            conn = sqlite3.connect(str(self._db_path))
            cursor = conn.cursor()

            # Tabelle erstellen
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS pdf_cache (
                    pdf_path TEXT PRIMARY KEY,
                    extracted_text TEXT,
                    keywords TEXT,
                    dates TEXT,
                    analyzed_at TEXT,
                    file_modified REAL,
                    llm_suggestions TEXT,
                    llm_fetched INTEGER DEFAULT 0,
                    ocr_alle INTEGER,
                    ocr_gut INTEGER
                )
            """)

            # Spalten hinzufügen falls sie noch nicht existieren (Migration)
            try:
                cursor.execute("ALTER TABLE pdf_cache ADD COLUMN llm_suggestions TEXT")
            except sqlite3.OperationalError:
                pass  # Spalte existiert bereits
            try:
                cursor.execute("ALTER TABLE pdf_cache ADD COLUMN llm_fetched INTEGER DEFAULT 0")
            except sqlite3.OperationalError:
                pass  # Spalte existiert bereits

            for spalte in ("ocr_alle", "ocr_gut"):  # Issue #47: Lesbarkeit der OCR
                try:
                    cursor.execute(f"ALTER TABLE pdf_cache ADD COLUMN {spalte} INTEGER")
                except sqlite3.OperationalError:
                    pass  # Spalte existiert bereits

            conn.commit()
            conn.close()

            # Cache aus Datenbank laden
            self._load_from_db()

        except Exception as e:
            logger.error(f"Cache-Initialisierung fehlgeschlagen: {e}")
            self._persist_cache = False

    def _load_from_db(self):
        """Lädt den Cache aus der SQLite-Datenbank."""
        if not self._persist_cache or not self._db_path:
            return

        try:
            conn = sqlite3.connect(str(self._db_path))
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM pdf_cache")
            rows = cursor.fetchall()

            loaded_count = 0
            llm_count = 0
            for row in rows:
                pdf_path = Path(row[0])

                # Prüfe ob Datei noch existiert
                if not pdf_path.exists():
                    continue

                # Prüfe ob Datei geändert wurde
                current_mtime = pdf_path.stat().st_mtime
                cached_mtime = row[5]

                if current_mtime != cached_mtime:
                    # Datei geändert, Cache-Eintrag ungültig
                    continue

                # Keywords und Dates aus JSON parsen
                keywords = json.loads(row[2]) if row[2] else []
                dates_str = json.loads(row[3]) if row[3] else []

                # Dates zurück konvertieren (vereinfacht - nur Strings)
                dates = dates_str

                # LLM-Vorschläge laden (falls vorhanden)
                llm_suggestions = []
                llm_fetched = False
                if len(row) > 6 and row[6]:
                    try:
                        # Lazy-Import wie die uebrigen src-Abhaengigkeiten hier
                        from src.ml.llm_provider import normalize_llm_metadata

                        llm_data = json.loads(row[6])
                        for s in llm_data:
                            llm_suggestions.append(LLMSuggestion(
                                filename=s.get("filename", ""),
                                confidence=s.get("confidence", 0.0),
                                source=s.get("source", "llm"),
                                # Aeltere Cache-Eintraege tragen noch die
                                # Roh-Schluessel des Modells (category, beschreibung)
                                metadata=normalize_llm_metadata(s.get("metadata")) or None,
                            ))
                        # Aeltere Versionen haben leere KI-Ergebnisse (z.B. bei
                        # zu kleinem Token-Limit) als "abgerufen" gespeichert.
                        # Solche Eintraege gelten als offen, damit die
                        # Vorabfrage sie erneut versucht.
                        llm_fetched = bool(len(row) > 7 and row[7]) and bool(llm_suggestions)
                        if llm_suggestions:
                            llm_count += 1
                    except Exception:
                        pass

                result = PDFAnalysisResult(
                    pdf_path=pdf_path,
                    extracted_text=row[1] or "",
                    keywords=keywords,
                    dates=dates,
                    analyzed_at=datetime.fromisoformat(row[4]) if row[4] else datetime.now(),
                    file_modified=cached_mtime,
                    llm_suggestions=llm_suggestions,
                    llm_fetched=llm_fetched,
                    ocr_lesbarkeit=(row[8], row[9]) if len(row) > 9 and row[8] is not None and row[9] is not None else None,
                )

                with self._lock:
                    self._cache[pdf_path] = result
                loaded_count += 1

            conn.close()
            logger.info(f"PDF-Cache: {loaded_count} Einträge geladen ({llm_count} mit LLM-Vorschlägen)")

        except Exception as e:
            logger.error(f"Cache-Laden fehlgeschlagen: {e}")

    @staticmethod
    def _db_zeile(result: PDFAnalysisResult) -> tuple:
        """Die Spaltenwerte eines Eintrags fuer ``pdf_cache``."""
        # LLM-Vorschläge als JSON speichern (inkl. Metadaten)
        llm_json = json.dumps([
            {"filename": s.filename, "confidence": s.confidence, "source": s.source,
             "metadata": s.metadata}
            for s in result.llm_suggestions
        ]) if result.llm_suggestions else None
        return (
            str(result.pdf_path),
            result.extracted_text,
            json.dumps(result.keywords),
            json.dumps([str(d) for d in result.dates]),  # Dates als JSON-Strings
            result.analyzed_at.isoformat(),
            result.file_modified,
            llm_json,
            1 if result.llm_fetched else 0,
            result.ocr_lesbarkeit[0] if result.ocr_lesbarkeit else None,
            result.ocr_lesbarkeit[1] if result.ocr_lesbarkeit else None,
        )

    def _save_to_db(self, result: PDFAnalysisResult):
        """Speichert einen Eintrag in die SQLite-Datenbank."""
        self._save_all_to_db([result])

    def _save_all_to_db(self, results: list):
        """Speichert mehrere Eintraege in einem Zug (ein einziges Durchschreiben auf die Platte)."""
        if not self._persist_cache or not self._db_path or not results:
            return

        try:
            conn = sqlite3.connect(str(self._db_path))
            try:
                conn.executemany("""
                    INSERT OR REPLACE INTO pdf_cache
                    (pdf_path, extracted_text, keywords, dates, analyzed_at, file_modified, llm_suggestions,
                     llm_fetched, ocr_alle, ocr_gut)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, [self._db_zeile(r) for r in results])
                conn.commit()
            finally:
                conn.close()

        except Exception as e:
            logger.error(f"Cache-Speichern fehlgeschlagen: {e}")

    def _save_spaeter(self, result: PDFAnalysisResult):
        """Wie :meth:`_save_to_db`, aber ohne den Aufrufer warten zu lassen.

        Analyse- und KI-Ergebnisse treffen im GUI-Thread ein. Das Speichern (Datenbank
        oeffnen, schreiben, auf die Platte durchschreiben) kostete dort je PDF 10-40 ms; bei
        einem Ordner mit Hunderten PDFs kam das Fenster waehrend der Analyse kaum noch zum
        Zeichnen (Befund 13.11.2026). Ein einzelner Hintergrund-Thread schreibt der Reihe nach
        und fasst zusammen, was sich inzwischen angesammelt hat.
        """
        if not self._persist_cache or not self._db_path:
            return
        self._db_auftraege.put(result)
        if self._db_schreiber is None or not self._db_schreiber.is_alive():
            self._db_schreiber = threading.Thread(
                target=self._db_schreiben, args=(self._db_auftraege,), name="pdf-cache-db", daemon=True)
            self._db_schreiber.start()

    def _db_schreiben(self, auftraege: queue.Queue):
        while True:
            results = [auftraege.get()]
            try:
                while len(results) < 200:
                    results.append(auftraege.get_nowait())
            except queue.Empty:
                pass
            try:
                self._save_all_to_db(results)
            except Exception:
                logger.exception("Cache-Speichern im Hintergrund fehlgeschlagen")
            finally:
                for _ in results:
                    auftraege.task_done()

    def db_schreiben_abwarten(self, timeout: float = 5.0) -> bool:
        """Wartet, bis alle Schreibauftraege aus :meth:`_save_spaeter` in der Datenbank stehen.

        Vor jedem direkten Zugriff auf die Datenbank (Loeschen, Umziehen) und beim Beenden,
        damit die Reihenfolge stimmt und nichts verloren geht. False bei Zeitueberschreitung.
        """
        auftraege = self._db_auftraege
        ende = time.monotonic() + timeout
        with auftraege.all_tasks_done:
            while auftraege.unfinished_tasks:
                rest = ende - time.monotonic()
                if rest <= 0:
                    return False
                auftraege.all_tasks_done.wait(rest)
        return True

    def set_persist_cache(self, enabled: bool):
        """Aktiviert/deaktiviert die persistente Cache-Speicherung."""
        self._persist_cache = enabled

        # Config aktualisieren
        try:
            from src.utils.config import get_config
            config = get_config()
            config.set("persist_pdf_cache", enabled)
        except Exception:
            pass

    def clear_persistent_cache(self):
        """Löscht die persistente Cache-Datenbank."""
        self.db_schreiben_abwarten()
        if self._db_path and self._db_path.exists():
            try:
                conn = sqlite3.connect(str(self._db_path))
                cursor = conn.cursor()
                cursor.execute("DELETE FROM pdf_cache")
                conn.commit()
                conn.close()
                logger.info("Persistenter PDF-Cache gelöscht")
            except Exception as e:
                logger.error(f"Cache-Löschen fehlgeschlagen: {e}")

    def start_worker(self):
        """Startet den Hintergrund-Worker."""
        if self._worker is None or not self._worker.isRunning():
            self._worker = PDFAnalysisWorker()
            self._worker.analysis_complete.connect(self._on_analysis_complete)
            self._worker.analysis_error.connect(self._on_analysis_error)
            self._worker.start()

    def start_llm_worker(self):
        """Startet den LLM-Hintergrund-Worker."""
        if self._llm_worker is None or not self._llm_worker.isRunning():
            self._llm_worker = LLMSuggestionWorker()
            self._llm_worker.suggestions_complete.connect(self._on_llm_suggestions_complete)
            self._llm_worker.suggestions_error.connect(self._on_llm_suggestions_error)
            self._llm_worker.suggestions_skipped.connect(self._on_llm_suggestions_skipped)
            self._llm_worker.start()

    def stop_worker(self):
        """Stoppt den Hintergrund-Worker."""
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            if not self._worker.wait(2000):
                self._keep_until_finished(self._worker)
            self._worker = None
        self.db_schreiben_abwarten()

    def stop_llm_worker(self):
        """Stoppt den LLM-Hintergrund-Worker."""
        if self._llm_worker and self._llm_worker.isRunning():
            self._llm_worker.stop()
            if not self._llm_worker.wait(2000):
                self._keep_until_finished(self._llm_worker)
            self._llm_worker = None
        self.db_schreiben_abwarten()

    def _keep_until_finished(self, worker: QThread):
        """Haelt einen nach dem Stop noch laufenden Thread referenziert (siehe __init__)."""
        logger.warning(
            f"{type(worker).__name__} laeuft nach Stop noch - wird im Hintergrund beendet"
        )
        self._stopping_workers.append(worker)

    def get(self, pdf_path: Path) -> Optional[PDFAnalysisResult]:
        """
        Holt ein gecachtes Analyse-Ergebnis.

        Args:
            pdf_path: Pfad zur PDF

        Returns:
            PDFAnalysisResult oder None wenn nicht im Cache
        """
        pdf_path = Path(pdf_path)
        with self._lock:
            result = self._cache.get(pdf_path)

            # Prüfe ob Cache noch gültig (Datei nicht geändert)
            if result and pdf_path.exists():
                current_mtime = pdf_path.stat().st_mtime
                if current_mtime != result.file_modified:
                    # Datei wurde geändert, Cache ungültig
                    del self._cache[pdf_path]
                    return None

            return result

    def fortschritt(self, pdf_paths) -> tuple[int, int]:
        """(analysiert, mit KI-Vorschlag) fuer diese Pfade - fuer die Fortschrittsanzeige.

        Fasst das Dateisystem bewusst NICHT an (anders als :meth:`get`, das je Aufruf prueft,
        ob die Datei noch unveraendert ist): Die Statusleiste fragt bei jeder fertigen Analyse
        und jedem KI-Aufruf fuer ALLE Kacheln. Mit ``get`` waren das bei 400 PDFs 800
        Dateizugriffe je Ereignis im GUI-Thread - das Fenster stand minutenlang (Befund
        13.11.2026, Scan-Ordner in OneDrive).
        """
        analysiert = ki = 0
        with self._lock:
            for pdf_path in pdf_paths:
                result = self._cache.get(pdf_path)
                if result is not None:
                    analysiert += 1
                    if result.llm_fetched:
                        ki += 1
        return analysiert, ki

    def is_cached(self, pdf_path: Path) -> bool:
        """Prüft ob eine PDF im Cache ist."""
        return self.get(pdf_path) is not None

    def is_analyzing(self, pdf_path: Path) -> bool:
        """Prüft ob eine PDF gerade analysiert wird."""
        if self._worker:
            return self._worker.get_current_pdf() == pdf_path
        return False

    def request_analysis(
        self,
        pdf_path: Path,
        callback: Callable[[PDFAnalysisResult], None] = None,
        urgent: bool = False
    ) -> Optional[PDFAnalysisResult]:
        """
        Fordert eine Analyse an.

        Wenn im Cache: Gibt sofort Ergebnis zurück
        Wenn nicht: Startet Hintergrund-Analyse, ruft Callback wenn fertig

        Args:
            pdf_path: Pfad zur PDF
            callback: Wird aufgerufen wenn Analyse fertig (optional)
            urgent: True = höchste Priorität (User-Interaktion)

        Returns:
            PDFAnalysisResult wenn im Cache, sonst None
        """
        pdf_path = Path(pdf_path)

        # Prüfe Cache
        cached = self.get(pdf_path)
        if cached:
            if callback:
                callback(cached)
            return cached

        # Callback registrieren
        if callback:
            with self._lock:
                if pdf_path not in self._pending_callbacks:
                    self._pending_callbacks[pdf_path] = []
                self._pending_callbacks[pdf_path].append(callback)

        # Worker starten falls nötig
        self.start_worker()

        # Analyse anfordern
        if urgent:
            self._worker.add_urgent(pdf_path)
        else:
            self._worker.add_background(pdf_path)

        return None

    def pre_cache(self, pdf_paths: list[Path]) -> tuple[int, int]:
        """
        Startet Pre-Caching für eine Liste von PDFs.

        Args:
            pdf_paths: Liste von PDF-Pfaden

        Returns:
            (Anzahl zur Analyse eingereiht, Anzahl zur LLM-Queue eingereiht)
        """
        self.start_worker()

        analysis_queue_count = 0
        llm_queue_count = 0
        for pdf_path in pdf_paths:
            pdf_path = Path(pdf_path)
            cached = self.get(pdf_path)

            if not cached:
                # Noch nicht analysiert - zur Analyse-Queue
                self._worker.add_background(pdf_path)
                analysis_queue_count += 1
            elif self._llm_precache_enabled and not cached.llm_fetched:
                # Bereits analysiert, aber LLM noch nicht abgerufen
                if self._request_llm_suggestions(pdf_path, cached):
                    llm_queue_count += 1

        if llm_queue_count > 0:
            logger.info(f"LLM-Pre-Cache: {llm_queue_count} PDFs zur LLM-Queue hinzugefügt")
        return analysis_queue_count, llm_queue_count

    def _on_analysis_complete(self, pdf_path: Path, result: PDFAnalysisResult):
        """Wird aufgerufen wenn eine Analyse abgeschlossen ist."""
        # In Memory-Cache speichern
        with self._lock:
            self._cache[pdf_path] = result

            # Callbacks aufrufen
            callbacks = self._pending_callbacks.pop(pdf_path, [])

        # In persistenten Cache speichern (im Hintergrund: wir sind im GUI-Thread)
        self._save_spaeter(result)

        for callback in callbacks:
            try:
                callback(result)
            except Exception:
                pass

        # Signal emittieren
        self.pdf_analyzed.emit(pdf_path)

        # LLM-Pre-Caching auslösen (falls aktiviert und noch nicht abgerufen);
        # dringend angeforderte PDFs (Issue #218) immer und vorneweg
        with self._lock:
            dringend = pdf_path in self._llm_dringend
            self._llm_dringend.discard(pdf_path)
        if not result.llm_fetched and (dringend or self._llm_precache_enabled):
            self._request_llm_suggestions(pdf_path, result, dringend=dringend)

    def _request_llm_suggestions(
        self, pdf_path: Path, analysis_result: PDFAnalysisResult, dringend: bool = False
    ) -> bool:
        """Fordert LLM-Vorschläge im Hintergrund an. False, wenn bereits eingereiht.

        ``dringend`` (Issue #218) reiht mit hoechster Prioritaet ein und ueberholt
        dabei eine schon wartende Vorab-Anfrage derselben PDF.
        """
        from src.core.kein_inhalt import hat_lesbaren_text
        if not hat_lesbaren_text(getattr(analysis_result, "extracted_text", "")):
            # Issue #632: Bild ohne Textebene, leere Seite - die KI hat nichts zu lesen. Als
            # erledigt (ohne Vorschlag) vermerken, damit die Vorabfrage nicht wartet oder
            # es immer wieder versucht; aendert sich der Inhalt, gibt es eine neue Analyse.
            with self._lock:
                for eintrag in {id(e): e for e in (self._cache.get(pdf_path), analysis_result)
                                if e is not None}.values():
                    eintrag.llm_fetched = True
                    eintrag.llm_suggestions = []
            logger.info(f"LLM-Pre-Cache: {pdf_path.name} ohne lesbaren Text, KI nicht gefragt")
            return False
        with self._lock:
            schon = pdf_path in self._llm_queued
            self._llm_queued.add(pdf_path)
        if schon and self._llm_worker is not None:
            # Die PDF ist schon eingereiht, womoeglich mit einer aelteren Analyse (Inhalt seither
            # geaendert: Zusammenfuehren, Drehen). Wartet sie noch, gilt ab jetzt diese Analyse;
            # laeuft der Aufruf schon, wird seine Antwort verworfen und danach neu gefragt.
            if self._llm_worker.analyse_nachreichen(pdf_path, analysis_result):
                with self._lock:
                    self._llm_veraltet.add(pdf_path)
                return False
        if schon and not dringend:
            return False
        if schon and self._llm_worker is not None and self._llm_worker.get_current_pdf() == pdf_path:
            return False  # die KI arbeitet gerade an genau dieser PDF
        logger.debug(f"LLM-Pre-Cache: Starte Abruf für {pdf_path.name}{' (dringend)' if dringend else ''}")
        self.start_llm_worker()
        self._llm_worker.add_task(pdf_path, analysis_result, priority=1 if dringend else 10)
        return not schon

    def vorziehen(
        self,
        pdf_path: Path,
        mit_ki: bool,
        analysiert: Optional[Callable[[PDFAnalysisResult], None]] = None,
    ) -> None:
        """Analyse und (``mit_ki``) KI-Vorschlag dieser PDF vor allen anderen erledigen (Issue #218).

        ``analysiert`` wird gerufen, sobald die Analyse vorliegt: sofort, wenn sie
        schon im Cache ist, bei einem Fehler mit leerem Ergebnis. Solange danach
        der KI-Vorschlag noch aussteht, meldet :meth:`ki_offen` True.
        """
        pdf_path = Path(pdf_path)
        if mit_ki:
            with self._lock:
                self._llm_dringend.add(pdf_path)
        cached = self.request_analysis(pdf_path, callback=analysiert, urgent=True)
        if cached is None:
            return  # _on_analysis_complete reiht die KI danach dringend ein
        with self._lock:
            self._llm_dringend.discard(pdf_path)
        if mit_ki and not cached.llm_fetched:
            self._request_llm_suggestions(pdf_path, cached, dringend=True)

    def anfrage_zuruecknehmen(self, pdf_path: Path) -> None:
        """Nimmt eine mit :meth:`vorziehen` gestellte KI-Anfrage zurueck, solange sie noch wartet (Issue #579).

        Ist der Vorabruf eingeschaltet, bleibt sie stehen: Er holt den Vorschlag ohnehin.
        """
        pdf_path = Path(pdf_path)
        with self._lock:
            self._llm_dringend.discard(pdf_path)
        if self._llm_precache_enabled or self._llm_worker is None:
            return
        if self._llm_worker.zuruecknehmen(pdf_path):
            with self._lock:
                self._llm_queued.discard(pdf_path)

    def ki_offen(self, pdf_path: Path) -> bool:
        """True, solange fuer diese PDF ein KI-Vorschlag angefragt, aber noch nicht da ist."""
        with self._lock:
            return Path(pdf_path) in self._llm_queued

    def llm_pending_count(self) -> int:
        """Anzahl PDFs, die noch in der LLM-Queue stehen (0 = Lauf beendet)."""
        with self._lock:
            return len(self._llm_queued)

    def _on_llm_suggestions_complete(self, pdf_path: Path, suggestions: list):
        """Wird aufgerufen wenn LLM-Vorschläge abgerufen wurden."""
        logger.debug(f"LLM-Pre-Cache: {len(suggestions)} Vorschläge für {pdf_path.name}")
        if self._veraltete_antwort(pdf_path):
            return
        with self._lock:
            self._llm_queued.discard(pdf_path)
            if not suggestions:
                # Leeres Ergebnis nicht als "abgerufen" persistieren - die PDF
                # darf beim naechsten Mal erneut angefragt werden
                logger.info(f"LLM-Pre-Cache: kein Vorschlag für {pdf_path.name}, nicht gecacht")
                return
            if pdf_path in self._cache:
                self._cache[pdf_path].llm_suggestions = suggestions
                self._cache[pdf_path].llm_fetched = True

                # Aktualisiert in persistentem Cache speichern (im Hintergrund)
                self._save_spaeter(self._cache[pdf_path])
            self._llm_failed.discard(pdf_path)
            retry = [p for p in self._llm_failed if p not in self._llm_retried]
            self._llm_failed.clear()
            self._llm_retried.update(retry)

        # Signal emittieren
        self.llm_suggestions_ready.emit(pdf_path)
        self._retry_failed_llm(retry)

    def _veraltete_antwort(self, pdf_path: Path) -> bool:
        """True, wenn die eben eingetroffene KI-Antwort einem inzwischen geaenderten Inhalt gilt.

        Die Antwort wird dann nicht gespeichert; liegt die neue Analyse schon vor, wird sofort
        neu gefragt (sonst reiht :meth:`_on_analysis_complete` die PDF ein, sobald sie fertig ist).
        """
        with self._lock:
            if pdf_path not in self._llm_veraltet:
                return False
            self._llm_veraltet.discard(pdf_path)
            self._llm_queued.discard(pdf_path)
        logger.info(f"LLM-Pre-Cache: Antwort für {pdf_path.name} verworfen (Inhalt inzwischen geändert)")
        cached = self.get(pdf_path)
        if cached is not None and not cached.llm_fetched and self._llm_precache_enabled:
            self._request_llm_suggestions(pdf_path, cached, dringend=True)
        return True

    def _retry_failed_llm(self, pdf_paths: list[Path]):
        """Reiht zuvor gescheiterte PDFs erneut ein (niedrige Prioritaet = ans Ende)."""
        for failed in pdf_paths:
            cached = self.get(failed)
            if not cached or cached.llm_fetched:
                continue
            with self._lock:
                if failed in self._llm_queued:
                    continue
                self._llm_queued.add(failed)
            logger.info(f"LLM-Pre-Cache: {failed.name} nach Fehler erneut eingereiht")
            self.start_llm_worker()
            self._llm_worker.add_task(failed, cached, priority=20)

    def retry_one_failed_llm(self) -> Optional[Path]:
        """Fragt EINE zuvor gescheiterte PDF erneut an (Probe nach einem Fehler).

        Gelingt die Probe, reiht der Erfolgs-Handler die uebrigen gescheiterten
        PDFs von selbst neu ein. So erholt sich die Vorabfrage, sobald der
        Anbieter wieder funktioniert (z.B. Ollama neu installiert), ohne bei
        jedem Takt alle PDFs erneut scheitern zu lassen.
        """
        with self._lock:
            if self._llm_queued:
                return None  # es laeuft ohnehin noch etwas
            kandidaten = sorted(self._llm_failed, key=str)
        for kandidat in kandidaten:
            cached = self.get(kandidat)
            if cached and not cached.llm_fetched and kandidat.exists():
                self._retry_failed_llm([kandidat])
                return kandidat
        return None

    def _on_llm_suggestions_error(self, pdf_path: Path, error: str):
        """Wird aufgerufen wenn LLM-Abruf fehlschlägt."""
        logger.warning(f"LLM-Pre-Cache Fehler für {pdf_path.name}: {error}")
        if self._veraltete_antwort(pdf_path):
            return
        with self._lock:
            self._llm_queued.discard(pdf_path)
            self._llm_failed.add(pdf_path)
        self.llm_suggestions_failed.emit(pdf_path, error)

    def _on_llm_suggestions_skipped(self, pdf_path: Path):
        """LLM war nicht verfügbar - Eintrag kann später erneut eingereiht werden."""
        with self._lock:
            self._llm_queued.discard(pdf_path)
            self._llm_veraltet.discard(pdf_path)

    def _on_analysis_error(self, pdf_path: Path, error: str):
        """Wird aufgerufen wenn eine Analyse fehlschlägt."""
        logger.warning(f"PDF-Analyse fehlgeschlagen für {pdf_path.name}: {error}")
        with self._lock:
            # Callbacks mit leerem Ergebnis aufrufen
            callbacks = self._pending_callbacks.pop(pdf_path, [])
            self._llm_dringend.discard(pdf_path)

        # Leeres Ergebnis für Fehlerfall
        empty_result = PDFAnalysisResult(pdf_path=pdf_path)

        for callback in callbacks:
            try:
                callback(empty_result)
            except Exception:
                pass

    def clear(self):
        """Leert den gesamten Cache."""
        with self._lock:
            self._cache.clear()

    def clear_for_pdf(self, pdf_path: Path):
        """Entfernt einen Eintrag aus dem Cache (auch den gespeicherten, sonst kaeme er beim Neustart zurueck)."""
        pdf_path = Path(pdf_path)
        with self._lock:
            self._cache.pop(pdf_path, None)
        self.db_schreiben_abwarten()  # ein noch wartender Eintrag kaeme sonst nach dem Loeschen zurueck
        if self._persist_cache and self._db_path and self._db_path.exists():
            try:
                conn = sqlite3.connect(str(self._db_path))
                conn.execute("DELETE FROM pdf_cache WHERE pdf_path = ?", (str(pdf_path),))
                conn.commit()
                conn.close()
            except Exception as e:
                logger.error(f"Cache-Eintrag nicht geloescht: {e}")

    def migrate_cache_entry(self, old_path: Path, new_path: Path):
        """
        Migriert einen Cache-Eintrag von einem Pfad zu einem neuen.

        Wird verwendet wenn eine PDF umbenannt oder verschoben wird,
        um den LLM-Cache (llm_fetched) zu erhalten.

        Args:
            old_path: Alter Pfad
            new_path: Neuer Pfad
        """
        old_path = Path(old_path)
        new_path = Path(new_path)

        with self._lock:
            if old_path not in self._cache:
                return

            # Eintrag kopieren und Pfad aktualisieren
            old_entry = self._cache.pop(old_path)
            old_entry.pdf_path = new_path

            # mtime aktualisieren (falls Datei existiert)
            if new_path.exists():
                old_entry.file_modified = new_path.stat().st_mtime

            self._cache[new_path] = old_entry
            logger.debug(f"Cache migriert: {old_path.name} -> {new_path.name}")

        # Alten DB-Eintrag löschen und neuen speichern
        self.db_schreiben_abwarten()
        if self._persist_cache and self._db_path:
            try:
                conn = sqlite3.connect(str(self._db_path))
                cursor = conn.cursor()
                cursor.execute("DELETE FROM pdf_cache WHERE pdf_path = ?", (str(old_path),))
                conn.commit()
                conn.close()
            except Exception:
                pass

            # Neuen Eintrag speichern
            self._save_to_db(old_entry)

    def pfade_umziehen(self, paare) -> int:
        """Zieht die Eintraege mehrerer Dateien auf neue Pfade um (Ordner verschoben, Issue #196).

        ``paare``: ``[(alt, neu)]``. Text, Schluesselwoerter und KI-Vorschlaege bleiben
        erhalten; der gespeicherte Cache bekommt die neuen Pfade in einem Zug.
        Gibt die Anzahl umgezogener Eintraege zurueck.
        """
        bewegt = []
        with self._lock:
            for alt, neu in paare:
                alt, neu = Path(alt), Path(neu)
                eintrag = self._cache.pop(alt, None)
                if eintrag is None:
                    continue
                eintrag.pdf_path = neu
                self._cache[neu] = eintrag
                bewegt.append((alt, neu, eintrag))
        self.db_schreiben_abwarten()
        if bewegt and self._persist_cache and self._db_path:
            try:
                conn = sqlite3.connect(str(self._db_path))
                try:
                    conn.executemany(
                        "DELETE FROM pdf_cache WHERE pdf_path = ?", [(str(a),) for a, _n, _e in bewegt]
                    )
                    conn.commit()
                finally:
                    conn.close()
            except Exception as e:
                logger.error(f"Cache-Umzug fehlgeschlagen: {e}")
            for _a, _n, eintrag in bewegt:
                self._save_to_db(eintrag)
        return len(bewegt)

    def get_stats(self) -> dict:
        """Gibt Cache-Statistiken zurück."""
        with self._lock:
            llm_count = sum(1 for r in self._cache.values() if r.llm_fetched)
            return {
                "cached_count": len(self._cache),
                "pending_count": len(self._pending_callbacks),
                "llm_cached_count": llm_count,
            }

    def get_llm_suggestions(self, pdf_path: Path) -> list[LLMSuggestion]:
        """
        Gibt gecachte LLM-Vorschläge für eine PDF zurück.

        Args:
            pdf_path: Pfad zur PDF

        Returns:
            Liste von LLMSuggestion oder leere Liste wenn nicht gecacht
        """
        pdf_path = Path(pdf_path)
        with self._lock:
            result = self._cache.get(pdf_path)
            if result and result.llm_fetched:
                return result.llm_suggestions
        return []

    def update_llm_suggestions(self, pdf_path: Path, suggestions: list):
        """Schreibt LLM-Vorschläge in den Cache und persistiert sie.

        Meldet das Ergebnis wie ein Hintergrund-Abruf per
        ``llm_suggestions_ready`` - so wird z.B. die Thumbnail-Markierung
        (Issue #81) auch nach einem manuellen KI-Aufruf im Detail-Panel gesetzt.
        """
        pdf_path = Path(pdf_path)
        with self._lock:
            if pdf_path not in self._cache:
                return
            self._cache[pdf_path].llm_suggestions = suggestions
            self._cache[pdf_path].llm_fetched = True
            result = self._cache[pdf_path]
        self._save_to_db(result)
        if suggestions:
            self.llm_suggestions_ready.emit(pdf_path)

    def has_llm_suggestions(self, pdf_path: Path) -> bool:
        """Prüft ob LLM-Vorschläge für eine PDF gecacht sind."""
        pdf_path = Path(pdf_path)
        with self._lock:
            result = self._cache.get(pdf_path)
            return result is not None and result.llm_fetched and len(result.llm_suggestions) > 0

    def ocr_schlecht(self, pdf_path: Path) -> bool:
        """Ist der OCR-Text dieser PDF laut Analyse schlecht erkannt (Markierung der Kachel, Issue #47)?"""
        pdf_path = Path(pdf_path)
        with self._lock:
            result = self._cache.get(pdf_path)
            lesbarkeit = result.ocr_lesbarkeit if result is not None else None
        if not lesbarkeit:
            return False
        from src.search.extract import schlecht_erkannt
        return schlecht_erkannt(lesbarkeit[0], lesbarkeit[1])

    def set_llm_precache_enabled(self, enabled: bool):
        """Aktiviert/deaktiviert LLM-Pre-Caching."""
        self._llm_precache_enabled = enabled
        logger.info(f"LLM-Pre-Cache: {'aktiviert' if enabled else 'deaktiviert'}")

    def _load_llm_precache_setting(self):
        """Lädt die LLM-Pre-Cache Einstellung aus der Config."""
        try:
            from src.utils.config import get_config
            config = get_config()
            self._llm_precache_enabled = config.get("llm_precache_enabled", True)
            logger.debug(f"LLM-Pre-Cache: {'aktiviert' if self._llm_precache_enabled else 'deaktiviert'}")
        except Exception:
            pass  # Bei Fehler bleibt Default (True)


# Singleton-Instanz
_pdf_cache: Optional[PDFCache] = None


def get_pdf_cache() -> PDFCache:
    """Gibt die Singleton-Instanz des PDF-Cache zurück."""
    global _pdf_cache
    if _pdf_cache is None:
        _pdf_cache = PDFCache()
    return _pdf_cache
