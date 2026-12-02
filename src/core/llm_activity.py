"""
Aktivitaetsanzeige fuer KI-Aufrufe (Issue #68).

Beta-Feedback: Auf langsamen Rechnern oder bei haengender Cloud-Verbindung
muss sichtbar sein, dass der Computer arbeitet - eine Sanduhr reicht nicht.
Gewuenscht: eine vorwaerts laufende Uhr ("KI denkt seit 0:42") und, wenn
moeglich, eine Schaetzung aus frueheren Anfragen mit demselben Setting.

Zwei Bausteine:

* ``LLMTimingStore`` merkt sich die Dauer abgeschlossener Aufrufe je
  Schluessel ``provider|modell|art`` (die letzten 20) in einer JSON-Datei im
  Datenverzeichnis und liefert daraus den Median als Schaetzung.
* ``LLMActivity`` ist der prozessweite Zaehler laufender Aufrufe. Worker
  melden ``begin()``/``end()``; die GUI haengt sich an ``changed`` und tickt
  waehrenddessen einmal pro Sekunde ihre Anzeige.

Aufrufe kommen aus Worker-Threads - alle Zugriffe sind per Lock geschuetzt,
das Signal wird von Qt in den GUI-Thread gequeued.
"""
from __future__ import annotations

import json
import logging
import statistics
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal
from src.i18n import tr

logger = logging.getLogger("pdf_sortier_meister.llm_activity")

MAX_SAMPLES = 20
MIN_SAMPLES_FOR_ESTIMATE = 2
TIMING_FILENAME = "llm_timing.json"

# Arten von Aufrufen (Teil des Schluessels, weil ein Chat mit Kontext
# deutlich laenger dauert als ein Namensvorschlag)
KIND_SUGGEST = "suggest"
KIND_CHAT = "chat"


def format_elapsed(seconds: float) -> str:
    """0:07, 0:42, 1:05, 12:30 - Minuten:Sekunden, vorwaerts zaehlend."""
    total = max(0, int(seconds))
    minutes, secs = divmod(total, 60)
    return f"{minutes}:{secs:02d}"


def format_estimate(seconds: float | None) -> str:
    """'ca. 30 s' bzw. 'ca. 1:30 min'; leer, wenn keine Schaetzung vorliegt."""
    if seconds is None or seconds <= 0:
        return ""
    if seconds < 60:
        return tr("ca. {0} s").format(max(1, int(round(seconds))))
    return tr("ca. {0} min").format(format_elapsed(seconds))


def timing_key(provider: str, model: str, kind: str) -> str:
    return f"{provider or 'none'}|{model or '-'}|{kind}"


def _modell_teil(key: str) -> str:
    """'ollama|gemma3:4b|suggest' -> 'ollama|gemma3:4b' (geladen ist das Modell, nicht die Art)."""
    return key.rsplit("|", 1)[0]


# Anbieter, die das Modell beim ersten Aufruf erst in den Speicher laden (Issue #343)
LOKALE_ANBIETER = frozenset({"ollama", "lmstudio", "strata"})


def ist_lokal(key: str) -> bool:
    """True, wenn der Schluessel zu einem lokalen Anbieter gehoert (Ollama, LM Studio, Strata)."""
    return key.split("|", 1)[0].lower() in LOKALE_ANBIETER


def modell_laedt_text(kurz: bool = False) -> str:
    """Hinweis statt Schaetzung beim ersten Aufruf eines lokalen Modells (Issue #343)."""
    if kurz:
        return tr("Modell wird geladen, 1–2 Min.")
    # Issue #436: nicht nur nach dem Start - Ollama entlaedt das Modell auch nach einer Pause
    return tr("Modell wird geladen – das dauert ein bis zwei Minuten, danach geht es schneller")


def ollama_geladene_modelle() -> list[str] | None:
    """Modelle, die das eingestellte Ollama gerade im Speicher hat (Issue #436).

    None, wenn die Abfrage nicht geht; dann bleibt es beim gemerkten Stand.
    """
    try:
        from src.ml import ollama_launcher
        from src.utils.config import get_config

        base_url = get_config().get_llm_config().get("base_url") or "http://localhost:11434"
        return ollama_launcher.loaded_models(base_url)
    except Exception:  # noqa: BLE001 - die Anzeige darf nie an der Abfrage scheitern
        return None


def current_timing_key(kind: str) -> str:
    """Schluessel fuer das aktuell konfigurierte Provider/Modell-Setting."""
    try:
        from src.utils.config import get_config

        llm = get_config().get_llm_config()
        return timing_key(llm.get("provider", "none"), llm.get("model", ""), kind)
    except Exception:  # noqa: BLE001 - Anzeige darf nie am Config-Zugriff scheitern
        return timing_key("none", "", kind)


class LLMTimingStore:
    """Dauern abgeschlossener Aufrufe je Setting, persistent als JSON."""

    def __init__(self, path: Path | None = None):
        self._path = Path(path) if path else None
        self._lock = threading.Lock()
        self._data: dict[str, list[float]] = {}
        self._load()

    def _load(self) -> None:
        if not self._path or not self._path.exists():
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._data = {
                    str(k): [float(x) for x in v][-MAX_SAMPLES:]
                    for k, v in raw.items()
                    if isinstance(v, list)
                }
        except (OSError, ValueError) as e:
            logger.warning("KI-Zeitstatistik konnte nicht gelesen werden: %s", e)

    def _save(self) -> None:
        if not self._path:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(self._data), encoding="utf-8")
        except OSError as e:
            logger.warning("KI-Zeitstatistik konnte nicht gespeichert werden: %s", e)

    def record(self, key: str, seconds: float) -> None:
        if seconds <= 0:
            return
        with self._lock:
            samples = self._data.setdefault(key, [])
            samples.append(round(float(seconds), 3))
            del samples[:-MAX_SAMPLES]
            self._save()

    def samples(self, key: str) -> list[float]:
        with self._lock:
            return list(self._data.get(key, []))

    def estimate(self, key: str) -> float | None:
        """Median der letzten Dauern - robust gegen einzelne Ausreisser."""
        samples = self.samples(key)
        if len(samples) < MIN_SAMPLES_FOR_ESTIMATE:
            return None
        return float(statistics.median(samples))


@dataclass
class LLMJob:
    token: int
    kind: str
    label: str
    key: str
    # perf_counter statt monotonic: Letzteres hat unter Windows nur ~16 ms
    # Aufloesung, sehr kurze Aufrufe kaemen als 0 s in die Statistik.
    started: float = field(default_factory=time.perf_counter)

    @property
    def elapsed(self) -> float:
        return time.perf_counter() - self.started


class LLMActivity(QObject):
    """Prozessweiter Zaehler laufender KI-Aufrufe.

    Signals:
        changed(): ein Aufruf hat begonnen oder geendet (auch aus Worker-Threads)
    """

    changed = pyqtSignal()

    def __init__(self, store: LLMTimingStore | None = None, parent=None):
        super().__init__(parent)
        self._store = store or LLMTimingStore()
        self._lock = threading.Lock()
        self._jobs: dict[int, LLMJob] = {}
        self._next_token = 1
        # Issue #343: Modelle ("provider|modell"), die seit dem Start schon
        # einmal geantwortet haben - ein lokales Modell ist dann geladen.
        # Bei Ollama prueft begin() das nach (Issue #436).
        self._geladen: set[str] = set()

    @property
    def store(self) -> LLMTimingStore:
        return self._store

    def begin(self, kind: str, label: str = "", key: str | None = None) -> int:
        """Meldet einen startenden Aufruf; Rueckgabe ist das Token fuer ``end``."""
        job_key = key or current_timing_key(kind)
        self._noch_geladen_pruefen(job_key)
        with self._lock:
            token = self._next_token
            self._next_token += 1
            self._jobs[token] = LLMJob(token=token, kind=kind, label=label, key=job_key)
        self.changed.emit()
        return token

    def end(self, token: int, success: bool = True) -> float | None:
        """Beendet einen Aufruf; erfolgreiche Dauern fliessen in die Schaetzung."""
        with self._lock:
            job = self._jobs.pop(token, None)
        if job is None:
            return None
        elapsed = job.elapsed
        if success:
            self._store.record(job.key, elapsed)
            with self._lock:
                self._geladen.add(_modell_teil(job.key))
        self.changed.emit()
        return elapsed

    def _noch_geladen_pruefen(self, job_key: str) -> None:
        """Fragt Ollama, ob ein als geladen gemerktes Modell noch im Speicher ist (Issue #436).

        Ollama nimmt ein Modell nach 5 Minuten ohne Anfrage wieder aus dem
        Speicher; der naechste Aufruf laedt es neu. Laeuft im Thread des Aufrufs
        (``begin`` kommt aus den Worker-Threads); ``/api/ps`` antwortet sofort.
        Geht die Abfrage nicht, bleibt es beim gemerkten Stand.
        """
        if job_key.split("|", 1)[0].lower() != "ollama":
            return
        teil = _modell_teil(job_key)
        if teil.split("|", 1)[-1] in ("", "-"):
            return  # Modell unbekannt: nichts zu vergleichen
        with self._lock:
            if teil not in self._geladen:
                return
        geladen = ollama_geladene_modelle()
        if geladen is None:
            return
        def norm(name: str) -> str:  # wie hybrid_classifier._ollama_model_installed
            name = (name or "").strip().lower()
            return name[:-len(":latest")] if name.endswith(":latest") else name

        if norm(teil.split("|", 1)[1]) not in {norm(n) for n in geladen}:
            with self._lock:
                self._geladen.discard(teil)

    def modell_laedt(self, kind: str, key: str | None = None) -> bool:
        """True beim ersten Aufruf eines lokalen Modells seit dem Start (Issue #343).

        Ollama & Co. laden das Modell erst bei der ersten Anfrage in den Speicher;
        das dauert ein bis zwei Minuten, die Schaetzung aus frueheren Laeufen
        ("ca. 7 s") passt dann nicht.
        """
        job_key = key or current_timing_key(kind)
        if not ist_lokal(job_key):
            return False
        with self._lock:
            return _modell_teil(job_key) not in self._geladen

    def schaetzung_text(self, kind: str, key: str | None = None, kurz: bool = False) -> str:
        """'ca. 30 s' oder - beim ersten Aufruf eines lokalen Modells - der Lade-Hinweis."""
        if self.modell_laedt(kind, key):
            return modell_laedt_text(kurz)
        return format_estimate(self.estimate(kind, key))

    def jobs(self) -> list[LLMJob]:
        with self._lock:
            return sorted(self._jobs.values(), key=lambda j: j.started)

    def is_busy(self) -> bool:
        with self._lock:
            return bool(self._jobs)

    def estimate(self, kind: str, key: str | None = None) -> float | None:
        return self._store.estimate(key or current_timing_key(kind))

    def describe(self, kind: str | None = None) -> str:
        """Kurztext fuer die Statusleiste, z.B. 'seit 0:42 · ca. 30 s'.

        Bei mehreren laufenden Aufrufen zaehlt der aelteste.
        """
        jobs = [j for j in self.jobs() if kind is None or j.kind == kind]
        if not jobs:
            return ""
        job = jobs[0]
        text = tr("seit {0}").format(format_elapsed(job.elapsed))
        estimate = self.schaetzung_text(job.kind, job.key)
        if estimate:
            text += f" · {estimate}"
        return text


_activity: LLMActivity | None = None
_activity_lock = threading.Lock()


def _default_store() -> LLMTimingStore:
    try:
        from src.utils.platform_paths import get_app_data_dir

        return LLMTimingStore(get_app_data_dir() / TIMING_FILENAME)
    except Exception as e:  # noqa: BLE001 - dann eben ohne Persistenz
        logger.warning("KI-Zeitstatistik ohne Datei (Datenverzeichnis nicht erreichbar): %s", e)
        return LLMTimingStore(None)


def _bind_to_main_thread(activity: LLMActivity) -> None:
    """QObject in den GUI-Thread verschieben, egal welcher Thread es anlegt.

    Der erste Aufruf kommt oft aus einem Worker-Thread (Pre-Cache); ein
    QObject mit Affinitaet zu einem spaeter beendeten Thread darf weder
    Signale queuen noch aus dem Hauptthread geloescht werden (Abort auf macOS).
    """
    try:
        from PyQt6.QtCore import QCoreApplication

        app = QCoreApplication.instance()
        if app is not None and activity.thread() is not app.thread():
            activity.moveToThread(app.thread())
    except Exception:  # noqa: BLE001 - ohne QApplication (reine Unit-Tests) egal
        pass


def get_llm_activity() -> LLMActivity:
    """Prozessweite Instanz (lazy)."""
    global _activity
    with _activity_lock:
        if _activity is None:
            _activity = LLMActivity(_default_store())
            _bind_to_main_thread(_activity)
        return _activity


def reset_llm_activity(store: LLMTimingStore | None = None) -> LLMActivity:
    """Fuer Tests: neue Instanz mit eigenem (z.B. temporaerem) Store."""
    global _activity
    with _activity_lock:
        _activity = LLMActivity(store or LLMTimingStore(None))
        _bind_to_main_thread(_activity)
        return _activity
