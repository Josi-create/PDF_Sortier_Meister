"""
Lernfähiger Klassifikator für PDF Sortier Meister

Verwendet TF-IDF und Kosinus-Ähnlichkeit um PDFs basierend auf
ihrem Textinhalt einem Zielordner zuzuordnen.

Unterstützt hierarchische Ordnerstrukturen und Jahres-Muster-Erkennung.
"""

import logging
import pickle
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional, Any
from dataclasses import dataclass

# numpy/scikit-learn werden erst bei Bedarf importiert (Issue #28):
# der Import kostet ~1,3 s und wuerde sonst den Programmstart blockieren.

from src.utils.config import get_config
from src.utils.database import get_database, SortingHistory
from src.i18n import tr
from src.core.systemordner import ist_system_ordner, liegt_in_systemordner

logger = logging.getLogger("pdf_sortier_meister.classifier")


@dataclass
class Suggestion:
    """Ein Sortiervorschlag."""
    folder_path: Path
    folder_name: str
    confidence: float  # 0.0 - 1.0
    reason: str  # Begründung für den Vorschlag
    relative_path: str = ""  # NEU: Relativer Pfad (z.B. "Steuer 2026/Banken")
    # Issue #116: "" = bestehender Ordner; "jahr"/"ki" = neuer Ordner (noch nicht angelegt)
    new_source: str = ""


class PDFClassifier:
    """
    Klassifikator für PDF-Dokumente.

    Lernt aus Benutzerentscheidungen und schlägt Zielordner vor.
    """

    def __init__(self, sofort_laden: bool = True):
        """Initialisiert den Klassifikator.

        Args:
            sofort_laden: Modell gleich im Hintergrund laden. Mit False wartet das Laden
                auf ``laden_starten()`` (oder den ersten Bedarf); so laedt das Hauptfenster
                sklearn, NumPy und SciPy beim ersten Start erst nach dem Assistenten (Issue #628).
        """
        self.config = get_config()
        self.db = get_database()

        # TF-IDF-Modell als ein Tupel (vectorizer, matrix, entries), damit ein
        # Hintergrund-Retraining es atomar austauschen kann (Issue #28).
        self._model: tuple[Optional[Any], Any, list[SortingHistory]] = (None, None, [])
        self._model_ready = threading.Event()
        self._retrain_timer: Optional[threading.Timer] = None
        self._retrain_lock = threading.Lock()      # haelt ein laufendes Training (kann dauern)
        # Eigene, nur kurz gehaltene Sperre fuer Vormerkung und Timer: learn() darf nicht auf ein
        # gerade laufendes Hintergrund-Training warten (sonst blockiert das Verschieben doch wieder).
        self._plan_lock = threading.Lock()
        self._retrain_pending = False
        self._folder_cache_lock = threading.Lock()
        self._folder_cache_building = False

        # Modell-Pfad
        self.model_path = self.config.model_dir / "classifier.pkl"

        # Cache für Ordner-Suche in den Zielordnern
        self._folder_cache: dict[str, Path] = {}
        self._folder_cache_roots: list[Path] = []

        # Modell im Hintergrund laden (sklearn-Import + Pickle), damit das
        # Fenster sofort erscheint. suggest()/learn() warten bei Bedarf darauf.
        self._laden_lock = threading.Lock()
        self._laden_gestartet = False
        if sofort_laden:
            self.laden_starten()

    def laden_starten(self):
        """Startet das Laden des Modells im Hintergrund; weitere Aufrufe tun nichts."""
        with self._laden_lock:
            if self._laden_gestartet:
                return
            self._laden_gestartet = True
        threading.Thread(
            target=self._load_or_create_model, name="classifier-load", daemon=True
        ).start()

    # --- Modellzustand ---------------------------------------------------

    @property
    def vectorizer(self):
        return self._model[0]

    @vectorizer.setter
    def vectorizer(self, value):
        self._model = (value, self._model[1], self._model[2])

    @property
    def tfidf_matrix(self):
        return self._model[1]

    @tfidf_matrix.setter
    def tfidf_matrix(self, value):
        self._model = (self._model[0], value, self._model[2])

    @property
    def training_entries(self) -> list[SortingHistory]:
        return self._model[2]

    @training_entries.setter
    def training_entries(self, value):
        self._model = (self._model[0], self._model[1], value)

    def is_model_ready(self) -> bool:
        """True, sobald das Hintergrund-Laden des Modells abgeschlossen ist.

        Wer fragt, wartet auf das Modell: Lief das Laden noch nicht an, startet es jetzt.
        """
        if self._model_ready.is_set():
            return True
        self.laden_starten()
        return False

    def _ensure_model(self):
        """Wartet, bis das Hintergrund-Laden des Modells abgeschlossen ist."""
        if not self._model_ready.is_set():
            self.laden_starten()
            self._model_ready.wait()

    @staticmethod
    def _new_vectorizer():
        from sklearn.feature_extraction.text import TfidfVectorizer
        return TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 2),  # Uni- und Bigrams
            min_df=1,
            stop_words=None,  # Deutsche Stopwords werden manuell behandelt
        )

    def _find_folder_by_name(self, folder_name: str) -> Optional[Path]:
        """
        Sucht einen Ordner nach Namen in allen Zielordnern.

        Diese Methode ermöglicht das Matching von gelernten Ordnernamen
        auf einen neuen Zielordner - die Lerninhalte bleiben erhalten.

        Args:
            folder_name: Name des gesuchten Ordners

        Returns:
            Pfad zum gefundenen Ordner oder None
        """
        # Aktuelle Zielordner holen
        target_folders = self.config.get_target_folders()

        if not target_folders:
            return None

        # Cache veraltet (Zielordner geaendert)? Dann im Hintergrund neu aufbauen.
        # Der rglob ueber alle Zielordner kann auf OneDrive viele Sekunden dauern
        # (Issue #28: 16,8 s beim ersten Klick) - hier wird nie blockiert.
        if self._folder_cache_roots != target_folders:
            self._start_folder_cache_build(target_folders)
            return None

        return self._folder_cache.get(folder_name.lower())

    def _start_folder_cache_build(self, target_folders: list[Path]):
        with self._folder_cache_lock:
            if self._folder_cache_building:
                return
            self._folder_cache_building = True
        roots = [Path(f) for f in target_folders]

        def _run():
            try:
                cache = self._scan_folder_cache(roots)
                self._folder_cache = cache
                self._folder_cache_roots = roots.copy()
            except Exception as e:
                logger.error(f"Ordner-Cache konnte nicht aufgebaut werden: {e}")
            finally:
                with self._folder_cache_lock:
                    self._folder_cache_building = False

        threading.Thread(target=_run, name="folder-cache", daemon=True).start()

    def warm_folder_cache(self):
        """Baut den Ordner-Cache synchron auf (fuer den Warm-up-Thread nach dem Start)."""
        roots = [Path(f) for f in self.config.get_target_folders()]
        with self._folder_cache_lock:
            if self._folder_cache_building:
                return
            self._folder_cache_building = True
        try:
            self._folder_cache = self._scan_folder_cache(roots)
            self._folder_cache_roots = roots.copy()
        finally:
            with self._folder_cache_lock:
                self._folder_cache_building = False

    @staticmethod
    def _scan_folder_cache(root_folders: list[Path]) -> dict[str, Path]:
        """Sammelt alle Ordnernamen (lowercase) unterhalb der Zielordner."""
        cache: dict[str, Path] = {}
        for root_folder in root_folders:
            if not root_folder.exists():
                continue
            try:
                cache[root_folder.name.lower()] = root_folder
                for folder in root_folder.rglob("*"):
                    # Papierkorb und Systemordner nie als Ziel (Issue #633)
                    if folder.is_dir() and not liegt_in_systemordner(folder.relative_to(root_folder)):
                        cache[folder.name.lower()] = folder
            except (PermissionError, OSError):
                pass
        return cache

    def _build_folder_cache(self, root_folders: list[Path]):
        """Synchroner Aufbau (Tests/Kompatibilitaet)."""
        self._folder_cache = self._scan_folder_cache([Path(f) for f in root_folders])
        self._folder_cache_roots = [Path(f) for f in root_folders]

    def _resolve_folder_path(self, learned_folder: str, learned_name: str) -> Optional[Path]:
        """
        Löst einen gelernten Ordnerpfad auf - entweder direkt oder per Namen.

        Args:
            learned_folder: Der gelernte absolute Pfad
            learned_name: Der gelernte Ordnername

        Returns:
            Pfad zum existierenden Ordner oder None
        """
        # 1. Versuche den originalen Pfad
        original_path = Path(learned_folder)
        if original_path.exists():
            return original_path

        # 2. Suche nach Ordnernamen im aktuellen Zielordner
        found_path = self._find_folder_by_name(learned_name)
        if found_path:
            return found_path

        return None

    def _load_or_create_model(self):
        """Lädt ein bestehendes Modell oder erstellt ein neues."""
        try:
            if self.model_path.exists():
                try:
                    self._load_model()
                    logger.info(f"Klassifikator geladen mit {len(self.training_entries)} Einträgen")
                except Exception as e:
                    logger.error(f"Fehler beim Laden des Modells: {e}")
                    self._create_new_model()
            else:
                self._create_new_model()
        except Exception as e:
            logger.error(f"Klassifikator konnte nicht initialisiert werden: {e}")
        finally:
            self._model_ready.set()

    def _create_new_model(self):
        """Erstellt ein neues Modell basierend auf der Datenbank."""
        self.vectorizer = self._new_vectorizer()

        # Trainiere mit bestehenden Daten
        self._retrain()

    def _load_model(self):
        """Lädt das Modell von der Festplatte."""
        with open(self.model_path, "rb") as f:
            data = pickle.load(f)
            self._model = (data["vectorizer"], data["tfidf_matrix"], data["training_entries"])

    def _save_model(self):
        """Speichert das Modell auf der Festplatte."""
        data = {
            "vectorizer": self.vectorizer,
            "tfidf_matrix": self.tfidf_matrix,
            "training_entries": self.training_entries,
        }
        with open(self.model_path, "wb") as f:
            pickle.dump(data, f)

    def _retrain(self):
        """Trainiert das Modell synchron mit allen Daten aus der Datenbank.

        Es wird ein NEUER Vectorizer gefittet und das Modell danach atomar
        getauscht, damit ein gleichzeitig laufendes suggest() nie einen halb
        trainierten Zustand sieht.
        """
        with self._retrain_lock:
            with self._plan_lock:
                self._retrain_pending = False
            entries = self.db.get_entries_with_text()

            if not entries:
                self._model = (self.vectorizer or self._new_vectorizer(), None, [])
                return

            texts = [self._preprocess_text(e.extracted_text) for e in entries]
            if texts and any(texts):
                vectorizer = self._new_vectorizer()
                matrix = vectorizer.fit_transform(texts)
                self._model = (vectorizer, matrix, entries)
                self._save_model()
            else:
                self._model = (self.vectorizer or self._new_vectorizer(), None, entries)

    # Wartezeit nach dem letzten learn(), bevor im Hintergrund trainiert wird.
    RETRAIN_DELAY_S = 1.5

    def _schedule_retrain(self):
        """Entprellt: mehrere Verschiebungen kurz nacheinander -> ein Training."""
        with self._plan_lock:
            self._retrain_pending = True
            if self._retrain_timer is not None:
                self._retrain_timer.cancel()
            self._retrain_timer = threading.Timer(self.RETRAIN_DELAY_S, self._retrain_in_background)
            self._retrain_timer.daemon = True
            self._retrain_timer.start()

    def _retrain_in_background(self):
        try:
            self._retrain()
            logger.debug("Klassifikator im Hintergrund neu trainiert (%d Eintraege)", len(self.training_entries))
        except Exception as e:
            logger.error(f"Hintergrund-Training fehlgeschlagen: {e}")

    def flush_training(self, timeout: float = 30.0):
        """Fuehrt ein ausstehendes Training sofort aus (z.B. beim Beenden, in Tests)."""
        timer = self._retrain_timer
        if timer is not None:
            timer.cancel()
        if not self._laden_gestartet:
            return  # Modell nie gebraucht (z. B. Beenden im Assistenten): nichts zu trainieren
        self._ensure_model()
        if self._retrain_pending:
            self._retrain()

    def _preprocess_text(self, text: str) -> str:
        """
        Bereitet Text für die Vektorisierung vor.

        Args:
            text: Der zu verarbeitende Text

        Returns:
            Vorverarbeiteter Text
        """
        if not text:
            return ""

        # Kleinschreibung
        text = text.lower()

        # Deutsche Stopwords entfernen (einfache Liste)
        stopwords = {
            "der", "die", "das", "und", "in", "zu", "den", "von", "ist", "mit",
            "sich", "des", "auf", "für", "nicht", "ein", "eine", "als", "auch",
            "es", "an", "werden", "aus", "er", "hat", "dass", "sie", "nach",
            "wird", "bei", "einer", "um", "am", "sind", "noch", "wie", "einem",
            "über", "so", "zum", "kann", "nur", "ihr", "seine", "ich", "oder",
            "aber", "vor", "zur", "bis", "mehr", "durch", "man", "sehr", "diese",
            "wenn", "war", "haben", "wurde", "alle", "können", "diesem", "dieser",
        }

        words = text.split()
        words = [w for w in words if w not in stopwords and len(w) > 2]

        return " ".join(words)

    def learn(
        self,
        pdf_path: Path,
        target_folder: Path,
        extracted_text: str,
        keywords: list[str] = None,
        detected_date: str = None,
        new_filename: str = None,
        relative_path: str = None,
        metadata: dict = None,
    ):
        """
        Lernt aus einer Benutzerentscheidung.

        Args:
            pdf_path: Pfad zur sortierten PDF
            target_folder: Gewählter Zielordner
            extracted_text: Extrahierter Text aus der PDF
            keywords: Erkannte Schlüsselwörter
            detected_date: Erkanntes Datum
            new_filename: Neuer Dateiname
            relative_path: Relativer Pfad (z.B. "Steuer 2026/Banken")
            metadata: Angaben des Detailbereichs (Steuerjahr, Betrag, Absetzbar ...) fuer
                die Steuerauswertung (Issue #511)
        """
        # In Datenbank speichern
        self.db.add_sorting_entry(
            original_filename=pdf_path.name,
            original_path=str(pdf_path),
            target_folder=str(target_folder),
            target_folder_name=target_folder.name,
            extracted_text=extracted_text,
            keywords=keywords,
            detected_date=detected_date,
            new_filename=new_filename,
            confidence=1.0,
            target_relative_path=relative_path,
            metadata=metadata,
        )

        # Modell im Hintergrund neu trainieren (entprellt) - das Verschieben
        # selbst wartet nicht mehr auf das TF-IDF-Fitting (Issue #28).
        self._ensure_model()
        self._schedule_retrain()

    def suggest(
        self,
        text: str,
        keywords: list[str] = None,
        max_suggestions: int = 5,
    ) -> list[Suggestion]:
        """
        Schlägt Zielordner für eine PDF vor.

        Args:
            text: Extrahierter Text aus der PDF
            keywords: Erkannte Schlüsselwörter
            max_suggestions: Maximale Anzahl Vorschläge

        Returns:
            Liste von Sortiervorschlägen, sortiert nach Konfidenz
        """
        self._ensure_model()
        suggestions = []

        # 1. Textbasierte Ähnlichkeit (wenn Trainingsdaten vorhanden)
        if self.tfidf_matrix is not None and text:
            text_suggestions = self._suggest_by_text_similarity(text, max_suggestions)
            suggestions.extend(text_suggestions)

        # 2. Schlüsselwort-basierte Vorschläge
        if keywords:
            keyword_suggestions = self._suggest_by_keywords(keywords, max_suggestions)
            for suggestion in keyword_suggestions:
                # Nur hinzufügen wenn noch nicht vorhanden
                if not any(s.folder_path == suggestion.folder_path for s in suggestions):
                    suggestions.append(suggestion)

            from src.core.lerntransfer import KEY
            gesucht = {k.casefold() for k in keywords}
            for name, woerter in self.config.get(KEY, {}).items():
                if gesucht.intersection(woerter):
                    pfad = self._find_folder_by_name(name)
                    if pfad and not any(s.folder_path == pfad for s in suggestions):
                        suggestions.append(Suggestion(folder_path=pfad, folder_name=pfad.name, confidence=0.45,
                                                      reason=tr("Importierte Zuordnung")))

        # 3. Häufig verwendete Ordner als Fallback
        if len(suggestions) < max_suggestions:
            frequent_suggestions = self._suggest_by_frequency(
                max_suggestions - len(suggestions)
            )
            for suggestion in frequent_suggestions:
                if not any(s.folder_path == suggestion.folder_path for s in suggestions):
                    suggestions.append(suggestion)

        # Gelernte Ordner, die inzwischen im Papierkorb liegen, nie vorschlagen (Issue #633)
        suggestions = [s for s in suggestions if not liegt_in_systemordner(s.folder_path)]

        # Nach Konfidenz sortieren
        suggestions.sort(key=lambda s: s.confidence, reverse=True)

        return suggestions[:max_suggestions]

    def _suggest_by_text_similarity(
        self, text: str, max_suggestions: int
    ) -> list[Suggestion]:
        """Schlägt Ordner basierend auf Textähnlichkeit vor."""
        # Modell einmal lesen -> konsistent, auch wenn im Hintergrund getauscht wird
        vectorizer, tfidf_matrix, training_entries = self._model
        if tfidf_matrix is None or not training_entries:
            return []

        # Text vektorisieren
        processed_text = self._preprocess_text(text)
        if not processed_text:
            return []

        try:
            query_vector = vectorizer.transform([processed_text])
        except Exception:
            return []

        # Ähnlichkeiten berechnen
        from sklearn.metrics.pairwise import cosine_similarity
        similarities = cosine_similarity(query_vector, tfidf_matrix)[0]

        # Beste Übereinstimmungen finden - gruppiert nach Ordnernamen
        # (nicht nach absolutem Pfad, damit Wechsel des Zielordners funktioniert)
        folder_scores: dict[str, tuple[str, list[float]]] = {}  # name -> (learned_path, scores)
        for idx, similarity in enumerate(similarities):
            if similarity > 0.1:  # Mindest-Ähnlichkeit
                entry = training_entries[idx]
                folder_name = entry.target_folder_name
                if folder_name not in folder_scores:
                    folder_scores[folder_name] = (entry.target_folder, [])
                folder_scores[folder_name][1].append(similarity)

        # Durchschnittliche Ähnlichkeit pro Ordner
        suggestions = []
        for folder_name, (learned_path, scores) in folder_scores.items():
            avg_score = sum(scores) / len(scores)
            max_score = max(scores)
            # Gewichteter Score: 70% max, 30% avg
            combined_score = 0.7 * max_score + 0.3 * avg_score

            # Ordner im aktuellen Zielordner finden (oder Original wenn noch da)
            folder_path = self._resolve_folder_path(learned_path, folder_name)
            if folder_path:
                suggestions.append(Suggestion(
                    folder_path=folder_path,
                    folder_name=folder_path.name,
                    confidence=min(combined_score, 0.95),  # Max 95%
                    reason=tr("Ähnlicher Inhalt ({0}%)").format(int(combined_score * 100)),
                ))

        suggestions.sort(key=lambda s: s.confidence, reverse=True)
        return suggestions[:max_suggestions]

    def _suggest_by_keywords(
        self, keywords: list[str], max_suggestions: int
    ) -> list[Suggestion]:
        """Schlägt Ordner basierend auf Schlüsselwörtern vor."""
        entries = self.db.search_similar_keywords(keywords)

        if not entries:
            return []

        # Ordner nach Häufigkeit mit passenden Keywords - gruppiert nach Namen
        folder_counts: dict[str, tuple[str, int]] = {}  # name -> (learned_path, count)
        for entry in entries:
            folder_name = entry.target_folder_name
            if folder_name not in folder_counts:
                folder_counts[folder_name] = (entry.target_folder, 0)
            folder_counts[folder_name] = (
                folder_counts[folder_name][0],
                folder_counts[folder_name][1] + 1
            )

        suggestions = []
        total = sum(count for _, count in folder_counts.values())

        for folder_name, (learned_path, count) in folder_counts.items():
            # Ordner im aktuellen Zielordner finden
            folder_path = self._resolve_folder_path(learned_path, folder_name)
            if folder_path:
                confidence = min(count / total * 0.8, 0.8)  # Max 80%
                suggestions.append(Suggestion(
                    folder_path=folder_path,
                    folder_name=folder_path.name,
                    confidence=confidence,
                    reason=tr("Ähnliche Schlüsselwörter"),
                ))

        suggestions.sort(key=lambda s: s.confidence, reverse=True)
        return suggestions[:max_suggestions]

    def _suggest_by_frequency(self, max_suggestions: int) -> list[Suggestion]:
        """Schlägt häufig verwendete Ordner vor."""
        folders = self.db.get_most_used_folders(max_suggestions * 2)  # Mehr holen für Fallbacks

        suggestions = []
        for folder in folders:
            # Ordner im aktuellen Zielordner finden
            folder_path = self._resolve_folder_path(folder.path, folder.name)
            if folder_path:
                # Niedrige Konfidenz für Frequenz-basierte Vorschläge
                confidence = min(folder.usage_count / 100, 0.3)  # Max 30%
                suggestions.append(Suggestion(
                    folder_path=folder_path,
                    folder_name=folder_path.name,
                    confidence=confidence,
                    reason=tr("Häufig verwendet ({usage_count}x)").format(usage_count=folder.usage_count),
                ))
                if len(suggestions) >= max_suggestions:
                    break

        return suggestions

    def get_training_count(self) -> int:
        """Gibt die Anzahl der Trainingseinträge zurück."""
        return self.db.get_entry_count()

    def suggest_with_subfolders(
        self,
        text: str,
        keywords: list[str] = None,
        detected_date: str = None,
        root_folders: list[Path] = None,
        max_suggestions: int = 5,
    ) -> list[Suggestion]:
        """
        Schlägt Zielordner inkl. Unterordner vor.

        Berücksichtigt hierarchische Strukturen und aktualisiert Jahreszahlen.

        Args:
            text: Extrahierter Text aus der PDF
            keywords: Erkannte Schlüsselwörter
            detected_date: Erkanntes Datum (für Jahres-Erkennung)
            root_folders: Liste der Root-Ordner
            max_suggestions: Maximale Anzahl Vorschläge

        Returns:
            Liste von Sortiervorschlägen mit relativen Pfaden
        """
        # Basis-Vorschläge holen
        base_suggestions = self.suggest(text, keywords, max_suggestions * 2)

        # Aktuelles Jahr für Muster-Erkennung
        current_year = datetime.now().year
        # Issue #254: Ein Bescheid "fuer 2020" gehoert in den Ordner fuer 2020,
        # auch wenn der Brief von 2022 ist
        from src.core.document_date import bezugsjahr
        bezug = bezugsjahr(text)
        datum_jahr = self._extract_year_from_date(detected_date)
        detected_year = bezug or datum_jahr

        target_year = detected_year or current_year

        suggestions = []

        def _add(candidate: Suggestion):
            if not any(e.folder_path == candidate.folder_path for e in suggestions):
                suggestions.append(candidate)

        for s in base_suggestions:
            relative_path = self._get_relative_path(s.folder_path, root_folders)
            original = Suggestion(
                folder_path=s.folder_path,
                folder_name=s.folder_path.name,
                confidence=s.confidence,
                reason=s.reason,
                relative_path=relative_path,
            )

            # Jahres-Variante (Issue #30): "Steuer 2025/Medikamente" -> "Steuer 2026/Medikamente",
            # nur wenn der Ordner existiert. Der gelernte Vorschlag bleibt erhalten, wenn sein Jahr passt;
            # die Variante steht vorn, wenn das im Dokument erkannte Jahr zu ihr passt.
            # Issue #308: "Steuer 2010" bei einem Bescheid fuer 2020 nicht mehr anbieten -
            # der Ordner kam nur ueber aehnlichen Text eines alten Bescheids dazu
            original_passt = self._ordnerjahr_passt(relative_path, bezug, datum_jahr)
            variant = self._year_variant(s.folder_path, relative_path, target_year,
                                         root_folders=root_folders)
            if variant is None:
                if original_passt:
                    _add(original)
                continue

            variant_path, variant_relative = variant
            year_matches = detected_year is not None
            if not original_passt:
                original = None
            if year_matches:
                reason = tr("Jahr {target_year} im Dokument erkannt - Variante von \"{relative_path}\"").format(target_year=target_year, relative_path=relative_path)
                confidence = min(1.0, s.confidence + 0.05)
            else:
                reason = tr("Aktuelles Jahr {target_year} - Variante von \"{relative_path}\"").format(target_year=target_year, relative_path=relative_path)
                confidence = max(0.0, s.confidence - 0.05)
            variant_suggestion = Suggestion(
                folder_path=variant_path,
                folder_name=variant_path.name,
                confidence=confidence,
                reason=reason,
                relative_path=variant_relative,
            )
            if year_matches:
                _add(variant_suggestion)
                if original is not None:
                    _add(original)
            else:
                _add(original)
                _add(variant_suggestion)

        return suggestions[:max_suggestions]

    @staticmethod
    def _ordnerjahr_passt(
        relative_path: str, bezug: Optional[int], datum_jahr: Optional[int]
    ) -> bool:
        """
        Passt die Jahreszahl im Ordnerpfad zum Dokument? (Issue #308)

        Ein gelernter Ordner mit Jahr im Namen bleibt Vorschlag, wenn sein Jahr
        zum Bezugsjahr im Text passt (+/- 1, die erste Jahresnennung kann eine
        Vorauszahlung sein) oder zum Briefdatum (bis 3 Jahre aelter, Bescheide
        kommen spaet; 1 Jahr juenger). Ohne erkanntes Jahr oder ohne Jahr im
        Ordnernamen passt er immer. Gezaehlt werden nur die Jahre unterhalb des
        Zielordners ("Ablage/Steuer 2010" -> 2010), damit ein Zielordner wie
        "Archiv 2015" nicht alle seine Unterordner ausschliesst.
        """
        if bezug is None and datum_jahr is None:
            return True
        year_re = re.compile(r"(?<!\d)20\d{2}(?!\d)")
        teile = (relative_path or "").split("/")
        if len(teile) > 1:
            teile = teile[1:]  # erster Teil ist der Name des Zielordners
        jahre = [int(j) for teil in teile for j in year_re.findall(teil)]
        if not jahre:
            return True
        for jahr in jahre:
            if bezug is not None and abs(jahr - bezug) <= 1:
                return True
            if datum_jahr is not None and datum_jahr - 3 <= jahr <= datum_jahr + 1:
                return True
        return False

    def _get_relative_path(
        self,
        folder_path: Path,
        root_folders: list[Path] = None
    ) -> str:
        """Berechnet den relativen Pfad eines Ordners."""
        if not root_folders:
            return folder_path.name

        for root in root_folders:
            try:
                relative = folder_path.relative_to(root)
                if str(relative) == '.':
                    return root.name
                return f"{root.name}/{relative.as_posix()}"
            except ValueError:
                continue

        return folder_path.name

    def _extract_year_from_date(self, date_str: str) -> Optional[int]:
        """Extrahiert das Jahr aus einem Datum-String."""
        if not date_str:
            return None

        # Verschiedene Formate unterstützen
        year_match = re.search(r'20\d{2}', date_str)
        if year_match:
            return int(year_match.group())
        return None

    @staticmethod
    def _year_variant(
        folder_path: Path,
        relative_path: str,
        target_year: int,
        must_exist: bool = True,
        root_folders: Optional[list[Path]] = None,
    ) -> Optional[tuple[Path, str]]:
        """
        Liefert die Jahres-Variante eines Ordners, falls sie existiert (Issue #30).

        Jahreszahlen (20xx) unterhalb des Zielordners werden durch
        ``target_year`` ersetzt, der Zielordner selbst nur nach
        :func:`src.core.similar_documents.jahr_umschreiben` (Issue #513).
        Es wird NICHT automatisch umgeschrieben - der Aufrufer bietet die
        Variante zusaetzlich zum gelernten Ordner an, denn ein Dokument mit
        Datum 2026 kann trotzdem zu "Steuer 2025" gehoeren (z.B. Lohnsteuerbescheinigung 2025 im Januar 2026).

        Args:
            must_exist: False liefert die Variante auch, wenn es den Ordner noch
                nicht gibt (Vorschlag "neuer Ordner", Issue #116).
            root_folders: Zielordner; ist er angegeben, kommt eine bestehende
                Variante mit anderem Zielordnernamen nur, wenn auch dieser
                Zielordner ist.

        Returns:
            (variant_path, variant_relative_path) oder None, wenn der Pfad keine
            andere Jahreszahl enthaelt oder der Variantenordner nicht existiert.
        """
        from src.core.similar_documents import jahr_umschreiben

        # Issue #513: nur ab dem Zielordner umschreiben; was darueber liegt
        # (Benutzername, "Archiv 2015", Temp-Ordner), bleibt, wie es ist
        rel_teile = (relative_path or folder_path.name).replace("\\", "/").rstrip("/").split("/")
        parts = list(folder_path.parts)
        wurzel = len(parts) - len(rel_teile)  # Index des Zielordners in parts
        if wurzel < 1:
            wurzel = len(parts) - 1
            rel_teile = [folder_path.name]
        neu = jahr_umschreiben(parts[wurzel:], target_year)
        if neu == parts[wurzel:]:
            return None

        variant_path = Path(*parts[:wurzel], *neu)
        if variant_path == folder_path or (must_exist and not variant_path.is_dir()):
            return None
        # Ein umbenannter Zielordner muss selbst Zielordner sein; nur "neu"
        # (must_exist=False) darf einen neuen Zielordner daneben vorschlagen
        if (must_exist and root_folders is not None and neu[0] != parts[wurzel]
                and Path(*parts[:wurzel], neu[0]) not in [Path(r) for r in root_folders]):
            return None

        variant_relative = (
            "/".join(jahr_umschreiben(rel_teile, target_year)) if relative_path else variant_path.name
        )
        return variant_path, variant_relative

    def suggest_subfolder_for_parent(
        self,
        parent_folder: Path,
        text: str,
        keywords: list[str] = None,
        max_suggestions: int = 3,
    ) -> list[Suggestion]:
        """
        Schlägt Unterordner für einen bereits gewählten Parent-Ordner vor.

        Args:
            parent_folder: Der übergeordnete Ordner
            text: Extrahierter Text aus der PDF
            keywords: Erkannte Schlüsselwörter
            max_suggestions: Maximale Anzahl

        Returns:
            Liste von Unterordner-Vorschlägen
        """
        suggestions = []

        # 1. Gelernte Unterordner aus der Datenbank
        learned_subfolders = self.db.get_subfolders_for_parent(str(parent_folder))

        for folder_entry in learned_subfolders[:max_suggestions * 2]:
            # Ordner im aktuellen Zielordner finden
            folder_path = self._resolve_folder_path(folder_entry.path, folder_entry.name)
            if folder_path:
                confidence = min(folder_entry.usage_count / 50, 0.8)
                suggestions.append(Suggestion(
                    folder_path=folder_path,
                    folder_name=folder_path.name,
                    confidence=confidence,
                    reason=tr("Gelernt ({usage_count}x verwendet)").format(usage_count=folder_entry.usage_count),
                    relative_path=folder_entry.relative_path or folder_entry.name,
                ))
                if len(suggestions) >= max_suggestions:
                    break

        # 2. Existierende Unterordner als Fallback
        if len(suggestions) < max_suggestions:
            try:
                existing_subfolders = [
                    p for p in parent_folder.iterdir()
                    if p.is_dir() and not ist_system_ordner(p)
                ]

                for subfolder in existing_subfolders[:max_suggestions - len(suggestions)]:
                    if not any(s.folder_path == subfolder for s in suggestions):
                        suggestions.append(Suggestion(
                            folder_path=subfolder,
                            folder_name=subfolder.name,
                            confidence=0.2,
                            reason=tr("Existierender Unterordner"),
                            relative_path=subfolder.name,
                        ))
            except PermissionError:
                pass

        return suggestions[:max_suggestions]


# Globale Klassifikator-Instanz
_classifier_instance: Optional[PDFClassifier] = None


def get_classifier(sofort_laden: bool = True) -> PDFClassifier:
    """Gibt die globale Klassifikator-Instanz zurück.

    ``sofort_laden`` gilt nur beim Anlegen der Instanz (siehe ``PDFClassifier``).
    """
    global _classifier_instance
    if _classifier_instance is None:
        _classifier_instance = PDFClassifier(sofort_laden=sofort_laden)
    return _classifier_instance
