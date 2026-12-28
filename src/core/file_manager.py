"""
Dateimanager für PDF Sortier Meister

Funktionen:
- PDFs im Scan-Ordner finden
- Dateien verschieben und umbenennen
- Ordnerstruktur verwalten

Jede Dateiaenderung wird an den Suchindex gemeldet (``src.search.meldungen``,
Phase 5 der PDFsuche-Integration): Verschieben und Umbenennen behalten Text,
OCR und Metadaten im Index, Loeschen entfernt den Eintrag, neue bzw. veraenderte
Dateien (Kopie, Stapel, Teilen, Zusammenfuegen) werden gelesen. Die Meldungen
laufen in einem eigenen Thread und sind ohne eingerichtete Suche wirkungslos.
"""

import errno
import logging
import os
import shutil
import time
from pathlib import Path
from typing import Optional, Generator
from datetime import datetime

import fitz  # PyMuPDF
from PyQt6.QtCore import QFile

from src.search.meldungen import melden as index_melden
from src.core.ordner_beobachter import ist_zwischendatei, ordner_lesen
from src.core.systemordner import ist_system_eintrag, ist_system_ordner
from src.i18n import tr
from src.utils.netzpfad import erreichbar, existiert


class PapierkorbNichtVerfuegbar(OSError):
    """Die Datei konnte nicht in den System-Papierkorb verschoben werden."""


class StapelFehler(OSError):
    """Stapeln fehlgeschlagen; die Meldung ist fuer Anwender verstaendlich (Issue #346)."""


# Ist die Ziel-PDF beim Einsetzen des Stapels noch belegt (z. B. von der Analyse),
# wird so oft und so lange gewartet, bevor das Stapeln aufgibt
STAPEL_VERSUCHE = 6
STAPEL_WARTEZEIT = 0.25  # Sekunden zwischen zwei Versuchen


class FileManager:
    """Verwaltet Dateioperationen für PDFs."""

    def __init__(self, scan_folder: Path | str = None):
        """
        Initialisiert den FileManager.

        Args:
            scan_folder: Der Ordner, der nach PDFs durchsucht wird
        """
        self._scan_folder: Optional[Path] = None
        self._fehlversuche: set[tuple[Path, Path]] = set()
        if scan_folder:
            self.set_scan_folder(scan_folder)

    @property
    def scan_folder(self) -> Optional[Path]:
        """Gibt den aktuellen Scan-Ordner zurück."""
        return self._scan_folder

    def set_scan_folder(self, folder: Path | str) -> None:
        """
        Setzt den Scan-Ordner.

        Args:
            folder: Pfad zum Scan-Ordner

        Raises:
            ValueError: Wenn der Ordner nicht existiert
        """
        folder = Path(folder)
        # Issue #488: Antwortet das Netzlaufwerk nicht, wird der Ordner ungeprueft uebernommen
        # (die Oberflaeche zeigt ihn als nicht erreichbar, statt auf die Freigabe zu warten)
        if erreichbar(folder):
            if not folder.exists():
                raise ValueError(tr("Ordner existiert nicht: {folder}").format(folder=folder))
            if not folder.is_dir():
                raise ValueError(tr("Pfad ist kein Ordner: {folder}").format(folder=folder))
        self._scan_folder = folder

    def get_pdf_files(self) -> list[Path]:
        """
        Findet alle PDF-Dateien im Scan-Ordner.

        Returns:
            Liste von Pfaden zu PDF-Dateien, sortiert nach Änderungsdatum (neueste zuerst)
        """
        if self._scan_folder is None:
            return []

        # Alle Dateien mit .pdf Endung (case-insensitive). Art und Aenderungszeit kommen aus
        # dem Verzeichnis selbst, ohne Abfrage je Datei: In einem Ordner mit Hunderten PDFs
        # kosteten zwei Abfragen je Datei spuerbar Zeit (Issue #435)
        dateien = ordner_lesen(self._scan_folder, (".pdf",))
        pdf_files = [self._scan_folder / name for name in dateien]

        # Nach Änderungsdatum sortieren (neueste zuerst)
        pdf_files.sort(key=lambda p: dateien[p.name].mtime_ns, reverse=True)

        return pdf_files

    @staticmethod
    def _mit_endung(source: Path, new_name: str) -> str:
        """Neuer Name mit der passenden Endung: ".pdf", bei .docx/.xlsx deren eigene (Issue #9)."""
        from src.core.office_convert import endung_tauschen, ist_office_datei

        if ist_office_datei(source):
            return endung_tauschen(new_name, source.suffix.lower())
        return new_name if new_name.lower().endswith('.pdf') else new_name + '.pdf'

    def get_office_files(self) -> list[Path]:
        """Findet .docx/.xlsx, Bilder und XRechnungen im Scan-Ordner (Issues #9, #184, #606), nach Name sortiert.

        Word legt waehrend des Bearbeitens Sperrdateien ``~$name.docx`` an;
        die werden ausgelassen.
        """
        if self._scan_folder is None:
            return []
        from src.core.office_convert import XRECHNUNG_ENDUNGEN, ist_xrechnung, sortierbare_endungen

        endungen = sortierbare_endungen()
        dateien = [
            f for f in self._scan_folder.iterdir()
            if f.suffix.lower() in endungen and not f.name.startswith("~$") and f.is_file()
            # .xml nur, wenn es eine XRechnung ist (Issue #606)
            and (f.suffix.lower() not in XRECHNUNG_ENDUNGEN or ist_xrechnung(f))
        ]
        dateien.sort(key=lambda p: p.name.lower())
        return dateien

    def get_pdf_count(self) -> int:
        """Gibt die Anzahl der PDFs im Scan-Ordner zurück."""
        return len(self.get_pdf_files())

    def move_file(
        self,
        source: Path | str,
        target_folder: Path | str,
        new_name: Optional[str] = None
    ) -> Path:
        """
        Verschiebt eine Datei in einen Zielordner.

        Args:
            source: Quelldatei
            target_folder: Zielordner
            new_name: Optionaler neuer Dateiname

        Returns:
            Pfad zur verschobenen Datei

        Raises:
            FileNotFoundError: Wenn Quelldatei nicht existiert
            ValueError: Wenn Zielordner nicht existiert
        """
        source = Path(source)
        target_folder = Path(target_folder)

        if not source.exists():
            raise FileNotFoundError(tr("Quelldatei nicht gefunden: {source}").format(source=source))

        if not target_folder.exists():
            raise ValueError(tr("Zielordner existiert nicht: {target_folder}").format(target_folder=target_folder))

        # Zieldateiname bestimmen
        if new_name:
            # Sicherstellen, dass die Endung stimmt (.pdf; bei Office-Dateien deren eigene)
            target_name = self._mit_endung(source, new_name)
        else:
            target_name = source.name

        target_path = target_folder / target_name

        # Beim erneuten Versuch keine zusätzliche nummerierte Kopie anlegen,
        # wenn seit der Sperre das vorgesehene Ziel belegt wurde (#693).
        versuch = (source, target_path)
        if versuch in self._fehlversuche and target_path.exists():
            raise FileExistsError(tr("Quelle {quelle} bleibt erhalten. Ziel {ziel} ist inzwischen belegt.")
                                  .format(quelle=source, ziel=target_path))
        target_path = self._get_unique_path(target_path)
        try:
            self._move_with_retry(source, target_path)
        except OSError:
            self._fehlversuche.add(versuch)
            raise
        self._fehlversuche.discard(versuch)
        index_melden("datei_verschoben", str(source), str(target_path))

        return target_path

    # Kurzzeitige Sperren (Vorschau-/Metadaten-Reader, Virenscanner, OneDrive)
    # loesen sich meist binnen Millisekunden - deshalb mehrere Versuche, bevor
    # "Verschieben fehlgeschlagen" gemeldet wird.
    MOVE_RETRY_DELAYS = (0.1, 0.2, 0.3, 0.5, 0.8)

    @staticmethod
    def _move_once(source: Path, target_path: Path) -> None:
        # shutil.move kopiert auch nach WinError 32 und scheitert erst beim
        # Löschen. Windows-rename überschreibt kein vorhandenes Ziel.
        if os.name != "nt" or source.is_symlink():
            shutil.move(str(source), str(target_path))
            return
        try:
            source.rename(target_path)
            return
        except OSError as e:
            if e.errno != errno.EXDEV and getattr(e, "winerror", None) != 17:
                raise

        # Nur bei einem Laufwerkswechsel kopieren. Ein inzwischen von
        # jemand anderem angelegtes Ziel darf nie überschrieben werden.
        stand = None
        try:
            with source.open("rb") as src, target_path.open("xb") as dst:
                original = os.fstat(src.fileno())
                try:
                    shutil.copyfileobj(src, dst)
                    dst.flush()
                finally:
                    stand = os.fstat(dst.fileno())
            shutil.copystat(source, target_path)
            jetzt = target_path.stat()
            if not os.path.samestat(jetzt, stand) or jetzt.st_size != original.st_size:
                raise OSError
            stand = jetzt
            neu = source.stat()
            if not os.path.samestat(neu, original) or neu.st_size != original.st_size or neu.st_mtime_ns != original.st_mtime_ns:
                raise OSError(tr("Die Quelldatei wurde beim Kopieren geändert."))
            source.unlink()
        except OSError as fehler:
            if stand is None:
                raise
            try:
                if target_path.stat() != stand:
                    raise OSError
                target_path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                index_melden("datei_aufnehmen", str(target_path))
                raise OSError(tr("Verschieben unvollständig. Bitte Quelle {quelle} und Ziel {ziel} prüfen.")
                              .format(quelle=source, ziel=target_path)) from fehler
            raise

    @classmethod
    def _move_with_retry(cls, source: Path, target_path: Path) -> None:
        """Bei kurzzeitigen Dateisperren erneut versuchen."""
        for delay in cls.MOVE_RETRY_DELAYS:
            try:
                cls._move_once(source, target_path)
                return
            except PermissionError:
                time.sleep(delay)
        cls._move_once(source, target_path)

    def copy_file(
        self,
        source: Path | str,
        target_folder: Path | str,
        new_name: Optional[str] = None
    ) -> Path:
        """
        Kopiert eine Datei in einen Zielordner.

        Args:
            source: Quelldatei
            target_folder: Zielordner
            new_name: Optionaler neuer Dateiname

        Returns:
            Pfad zur kopierten Datei
        """
        source = Path(source)
        target_folder = Path(target_folder)

        if not source.exists():
            raise FileNotFoundError(tr("Quelldatei nicht gefunden: {source}").format(source=source))

        if not target_folder.exists():
            raise ValueError(tr("Zielordner existiert nicht: {target_folder}").format(target_folder=target_folder))

        # Zieldateiname bestimmen
        if new_name:
            # Endung wie beim Verschieben (.pdf; bei Office-Dateien deren eigene)
            target_name = self._mit_endung(source, new_name)
        else:
            target_name = source.name

        target_path = target_folder / target_name
        target_path = self._get_unique_path(target_path)

        try:
            shutil.copy2(str(source), str(target_path))
        except BaseException:
            # Halbfertige Kopie nicht liegen lassen; das Original wird nie angefasst
            try:
                target_path.unlink()
            except OSError:
                pass
            raise
        index_melden("datei_aufnehmen", str(target_path))

        return target_path

    def rename_file(self, source: Path | str, new_name: str) -> Path:
        """
        Benennt eine Datei um.

        Args:
            source: Quelldatei
            new_name: Neuer Dateiname

        Returns:
            Pfad zur umbenannten Datei
        """
        source = Path(source)

        if not source.exists():
            raise FileNotFoundError(tr("Datei nicht gefunden: {source}").format(source=source))

        new_name = self._mit_endung(source, new_name)

        target_path = source.parent / new_name
        target_path = self._get_unique_path(target_path)

        source.rename(target_path)
        index_melden("datei_verschoben", str(source), str(target_path))

        return target_path

    def delete_file(self, file_path: Path | str, endgueltig: bool = False) -> Optional[Path]:
        """
        Verschiebt eine Datei in den System-Papierkorb.

        Args:
            file_path: Zu löschende Datei
            endgueltig: True löscht ohne Papierkorb (nur nach ausdrücklicher Rückfrage)

        Returns:
            Pfad der Datei im Papierkorb (None bei endgültigem Löschen oder
            wenn das System keinen Pfad liefert)

        Raises:
            PapierkorbNichtVerfuegbar: Papierkorb geht nicht (z. B. Netzlaufwerk);
                es wird dann NICHT still endgültig gelöscht.
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(tr("Datei nicht gefunden: {file_path}").format(file_path=file_path))

        papierkorb_pfad: Optional[Path] = None
        if endgueltig:
            file_path.unlink()
        else:
            ok, pfad = QFile.moveToTrash(str(file_path))
            if not ok:
                raise PapierkorbNichtVerfuegbar(
                    tr("Papierkorb nicht verfügbar: {file_path}").format(file_path=file_path)
                )
            papierkorb_pfad = Path(pfad) if pfad else None
            from src.core.papierkorb_verlauf import vermerken
            vermerken(file_path, papierkorb_pfad)
        index_melden("datei_geloescht", str(file_path))
        return papierkorb_pfad

    def merge_pdfs(
        self,
        sources: list[Path | str],
        target_folder: Path | str,
        output_name: str,
    ) -> Path:
        """
        Führt mehrere PDFs zu einer einzigen Datei zusammen.

        Args:
            sources: Liste der zu verbindenden PDF-Dateien
            target_folder: Ordner für das Ergebnis
            output_name: Name der Ziel-PDF-Datei

        Returns:
            Pfad zur zusammengeführten PDF
        """
        if not sources:
            raise ValueError(tr("Es müssen mindestens zwei PDF-Quelldateien angegeben werden."))

        target_folder = Path(target_folder)
        if not target_folder.exists():
            raise ValueError(tr("Zielordner existiert nicht: {target_folder}").format(target_folder=target_folder))

        output_name = str(output_name)
        if not output_name.lower().endswith('.pdf'):
            output_name += '.pdf'

        output_path = target_folder / output_name
        output_path = self._get_unique_path(output_path)

        merged_doc = fitz.open()
        try:
            for source in sources:
                source_path = Path(source)
                if not source_path.exists():
                    merged_doc.close()
                    raise FileNotFoundError(tr("Quelldatei nicht gefunden: {source_path}").format(source_path=source_path))
                with fitz.open(str(source_path)) as src_doc:
                    merged_doc.insert_pdf(src_doc)
            merged_doc.save(str(output_path))
        finally:
            merged_doc.close()
        index_melden("datei_aufnehmen", str(output_path))

        return output_path

    def duplex_zusammensetzen(
        self,
        vorder: Path | str,
        rueck: Path | str,
        target_folder: Path | str,
        output_name: str,
        umgekehrt: bool = True,
    ) -> Path:
        """
        Setzt zwei einseitige Scans (Vorderseiten, Rückseiten) zu einer neuen PDF
        mit abwechselnden Seiten zusammen (Issue #492). Die Quellen bleiben liegen.

        Returns:
            Pfad der neuen PDF (bei Namensgleichheit mit Nummer)
        """
        from src.core import pdf_seiten

        target_folder = Path(target_folder)
        if not target_folder.exists():
            raise ValueError(tr("Zielordner existiert nicht: {target_folder}").format(target_folder=target_folder))
        output_name = str(output_name)
        if not output_name.lower().endswith('.pdf'):
            output_name += '.pdf'
        output_path = self._get_unique_path(target_folder / output_name)
        pdf_seiten.duplex_schreiben(vorder, rueck, output_path, umgekehrt)
        index_melden("datei_aufnehmen", str(output_path))
        return output_path

    def stack_pdfs(
        self,
        target: Path | str,
        sources: list[Path | str],
        backup_dir: Path | str,
    ) -> list[tuple[Path, Path]]:
        """
        Legt die Quell-PDFs vor die Ziel-PDF ("Stapeln" wie bei Papier: was man
        auf ein anderes Blatt legt, liegt oben und ist Seite 1; PDF auf eine
        andere PDF ziehen).

        Die Ziel-PDF behaelt Namen und Metadaten (XMP). Quellen aus dem
        Ordner der Ziel-PDF gehen im Stapel auf und verschwinden dort;
        Quellen aus anderen Ordnern (z. B. aus dem Explorer gezogen) werden
        nur gelesen und bleiben, wo sie sind. Alles, was ueberschrieben oder
        entfernt wird, landet vorher in backup_dir - restore_stack() macht
        den Vorgang damit rueckgaengig.

        Args:
            target: PDF, an die angehaengt wird
            sources: PDFs, deren Seiten vor die Ziel-PDF kommen (in dieser Reihenfolge)
            backup_dir: Ordner fuer die Sicherung der Originale (wird angelegt)

        Returns:
            Liste (Originalpfad, Sicherungspfad); der erste Eintrag ist die
            Ziel-PDF, danach die aufgegangenen Quellen
        """
        target = Path(target)
        source_paths = [Path(s) for s in sources]
        if not source_paths:
            raise ValueError(tr("Es muss mindestens eine PDF zum Anhängen angegeben werden."))
        if not target.exists():
            raise FileNotFoundError(tr("Ziel-PDF nicht gefunden: {target}").format(target=target))
        for source in source_paths:
            if source == target:
                raise ValueError(tr("Eine PDF kann nicht auf sich selbst gestapelt werden."))
            if not source.exists():
                raise FileNotFoundError(tr("Quelldatei nicht gefunden: {source}").format(source=source))

        # Zwischendatei neben dem Ziel (gleiches Laufwerk: os.replace bleibt atomar). Ihr Name
        # wird von Kacheln und Ordner-Beobachtung uebersprungen (ist_zwischendatei, Issue #346).
        # Liegt von einem frueheren Fehlschlag noch eine da, bleibt sie unangetastet.
        temp_path = target.with_name(f"{target.stem}.stapel-tmp.pdf")
        nummer = 2
        while temp_path.exists():
            temp_path = target.with_name(f"{target.stem}.{nummer}.stapel-tmp.pdf")
            nummer += 1
        backup_dir = Path(backup_dir)
        target_backup = backup_dir / f"0_{target.name}"
        try:
            with fitz.open(str(target)) as doc:
                position = 0
                for source in source_paths:
                    with fitz.open(str(source)) as src_doc:
                        doc.insert_pdf(src_doc, start_at=position)
                        position += len(src_doc)
                doc.save(str(temp_path), garbage=3, deflate=True)
            backup_dir.mkdir(parents=True, exist_ok=True)
            self._stapel_einsetzen(temp_path, target, target_backup)
        except Exception as e:
            self._nach_stapel_fehler(e, temp_path, target)
        backups = [(target, target_backup)]

        for i, source in enumerate(source_paths, start=1):
            if source.parent != target.parent:
                continue
            source_backup = backup_dir / f"{i}_{source.name}"
            shutil.move(str(source), str(source_backup))
            backups.append((source, source_backup))
            index_melden("datei_geloescht", str(source))
        # Die Ziel-PDF hat neuen Inhalt (Textebene neu, OCR-Seiten aus dem Cache)
        index_melden("datei_geaendert", str(target))

        return backups

    @staticmethod
    def _stapel_einsetzen(temp_path: Path, target: Path, target_backup: Path) -> None:
        """Sichert die Ziel-PDF und setzt den fertigen Stapel an ihre Stelle.

        Haelt gerade ein anderer Vorgang die Ziel-PDF offen (unter Windows z. B. die
        Analyse, Issue #346), wird kurz gewartet und erneut versucht.
        """
        for versuch in range(STAPEL_VERSUCHE):
            try:
                shutil.copy2(str(target), str(target_backup))
                os.replace(str(temp_path), str(target))
                return
            except PermissionError:
                if versuch == STAPEL_VERSUCHE - 1:
                    raise
                time.sleep(STAPEL_WARTEZEIT)

    @staticmethod
    def _nach_stapel_fehler(fehler: Exception, temp_path: Path, target: Path) -> None:
        """Raeumt nach einem Fehlschlag des Stapelns auf und meldet ihn (Issue #346).

        Die Zwischendatei wird nur geloescht, wenn die Ziel-PDF noch an ihrem Platz
        liegt. Ist sie weg (verschoben, im Papierkorb), ist die Zwischendatei die
        einzige Fassung mit diesen Seiten: Sie bleibt, und die Meldung nennt sie.

        Raises:
            immer: ``StapelFehler`` mit verstaendlichem Text oder den urspruenglichen Fehler
        """
        if not target.is_file():
            if temp_path.is_file():
                raise StapelFehler(
                    tr(
                        "Die Ziel-PDF „{name}“ liegt nicht mehr an ihrem Platz. Der fertige "
                        "Stapel wurde deshalb nicht gelöscht, sondern liegt hier:\n{pfad}"
                    ).format(name=target.name, pfad=temp_path)
                ) from fehler
            raise fehler
        try:
            temp_path.unlink(missing_ok=True)
        except OSError as e:
            logging.getLogger(f"pdf_sortier_meister.{__name__}").warning(
                "Zwischendatei des Stapelns nicht entfernt: %s (%s)", temp_path, e
            )
        if isinstance(fehler, PermissionError):
            raise StapelFehler(
                tr(
                    "Die Ziel-PDF „{name}“ ist gerade geöffnet, zum Beispiel von der Analyse "
                    "oder einem anderen Programm. Es wurde nichts verändert. Bitte in ein "
                    "paar Sekunden noch einmal versuchen."
                ).format(name=target.name)
            ) from fehler
        raise fehler

    @staticmethod
    def _ersetzen_ueber_laufwerke(quelle: Path, ziel: Path) -> None:
        """``quelle`` an die Stelle von ``ziel`` legen, auch ueber Laufwerksgrenzen.

        Erst ``os.replace`` (atomar, gleiches Laufwerk). Scheitert das mit
        "anderes Laufwerk" (EXDEV bzw. WinError 17), wird neben ``ziel`` kopiert,
        die Kopie atomar eingesetzt und erst danach ``quelle`` geloescht.
        Bei Fehlern bleibt ``quelle`` erhalten und ``ziel`` unveraendert.
        """
        try:
            os.replace(str(quelle), str(ziel))
            return
        except OSError as e:
            if e.errno != errno.EXDEV and getattr(e, "winerror", None) != 17:
                raise
        tmp = ziel.with_name(f"{ziel.stem}.rueckgaengig-tmp{ziel.suffix}")
        try:
            shutil.copy2(str(quelle), str(tmp))
            os.replace(str(tmp), str(ziel))
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        try:
            quelle.unlink()
        except OSError:
            pass  # Kopie liegt am Platz; ein Rest in der Sicherung ist harmlos

    def restore_stack(self, backups: list[tuple[Path, Path]]) -> list[Path]:
        """
        Macht stack_pdfs() rueckgaengig: Die Ziel-PDF bekommt ihren alten
        Inhalt zurueck, aufgegangene Quellen kehren an ihren Platz zurueck.
        Ist ein Name inzwischen neu vergeben, erhaelt die Quelle einen
        freien Namen ("datei (1).pdf").

        Args:
            backups: Rueckgabe von stack_pdfs()

        Returns:
            Die wiederhergestellten Pfade (Ziel zuerst)
        """
        restored = []
        for i, (original, backup) in enumerate(backups):
            original, backup = Path(original), Path(backup)
            if not backup.exists():
                raise FileNotFoundError(tr("Sicherung nicht gefunden: {backup}").format(backup=backup))
            if i == 0:
                self._ersetzen_ueber_laufwerke(backup, original)
                restored.append(original)
                index_melden("datei_geaendert", str(original))
            else:
                dest = self._get_unique_path(original)
                shutil.move(str(backup), str(dest))
                restored.append(dest)
                index_melden("datei_aufnehmen", str(dest))
        return restored

    def split_pdf(
        self,
        source: Path | str,
        target_folder: Path | str,
        pages: Optional[list[int]] = None,
    ) -> list[Path]:
        """
        Teilt ein PDF in einzelne Seiten auf oder extrahiert ausgewählte Seiten.

        Args:
            source: Quelldatei
            target_folder: Ordner für die geteilten PDFs
            pages: Optional Liste von 1-basierten Seitenzahlen. Wenn None, werden alle Seiten einzeln gespeichert.

        Returns:
            Liste der erzeugten PDF-Dateien
        """
        source = Path(source)
        target_folder = Path(target_folder)

        if not source.exists():
            raise FileNotFoundError(tr("Quelldatei nicht gefunden: {source}").format(source=source))

        if not target_folder.exists():
            raise ValueError(tr("Zielordner existiert nicht: {target_folder}").format(target_folder=target_folder))

        with fitz.open(str(source)) as doc:
            page_count = len(doc)
            if page_count == 0:
                return []

            if pages is None:
                pages = list(range(1, page_count + 1))
            else:
                invalid_pages = [p for p in pages if p < 1 or p > page_count]
                if invalid_pages:
                    raise ValueError(tr("Ungültige Seitenzahlen: {invalid_pages}").format(invalid_pages=invalid_pages))

            output_paths: list[Path] = []
            for page_number in pages:
                page_index = page_number - 1
                output_name = f"{source.stem}_Seite_{page_number}.pdf"
                output_path = target_folder / output_name
                output_path = self._get_unique_path(output_path)

                new_doc = fitz.open()
                try:
                    new_doc.insert_pdf(doc, from_page=page_index, to_page=page_index)
                    new_doc.save(str(output_path))
                finally:
                    new_doc.close()

                output_paths.append(output_path)
                index_melden("datei_aufnehmen", str(output_path))

        return output_paths

    def split_pdf_teile(
        self,
        source: Path | str,
        target_folder: Path | str,
        teile: list[tuple[list[int], str]],
    ) -> list[Path]:
        """
        Teilt ein PDF in mehrseitige Dokumente auf (KI-unterstütztes Trennen).

        Args:
            source: Quelldatei
            target_folder: Ordner für die erzeugten PDFs
            teile: je Dokument (1-basierte Seitenzahlen, Dateiname mit oder ohne .pdf)

        Returns:
            Liste der erzeugten PDF-Dateien
        """
        source = Path(source)
        target_folder = Path(target_folder)

        if not source.exists():
            raise FileNotFoundError(tr("Quelldatei nicht gefunden: {source}").format(source=source))
        if not target_folder.exists():
            raise ValueError(tr("Zielordner existiert nicht: {target_folder}").format(target_folder=target_folder))

        with fitz.open(str(source)) as doc:
            page_count = len(doc)
        for seiten, _name in teile:
            invalid_pages = [p for p in seiten if p < 1 or p > page_count]
            if invalid_pages or not seiten:
                raise ValueError(tr("Ungültige Seitenzahlen: {0}").format(invalid_pages or seiten))

        output_paths: list[Path] = []
        for seiten, name in teile:
            if not name.lower().endswith(".pdf"):
                name += ".pdf"
            output_path = self._get_unique_path(target_folder / name)
            # Kopie des Originals auf die Seiten des Dokuments beschraenken: behaelt
            # Textebene und Metadaten, ohne gemeinsame Objekte je Seite zu verdoppeln
            teil_doc = fitz.open(str(source))
            try:
                teil_doc.select([p - 1 for p in seiten])
                teil_doc.save(str(output_path), garbage=3, deflate=True)
            finally:
                teil_doc.close()
            output_paths.append(output_path)
            index_melden("datei_aufnehmen", str(output_path))

        return output_paths

    def _get_unique_path(self, path: Path) -> Path:
        """
        Gibt einen einzigartigen Pfad zurück (fügt Nummer hinzu wenn nötig).

        Args:
            path: Gewünschter Pfad

        Returns:
            Einzigartiger Pfad
        """
        if not path.exists():
            return path

        stem = path.stem
        suffix = path.suffix
        parent = path.parent

        counter = 1
        while True:
            new_path = parent / f"{stem} ({counter}){suffix}"
            if not new_path.exists():
                return new_path
            counter += 1

    def get_file_info(self, file_path: Path | str) -> dict:
        """
        Gibt Informationen über eine Datei zurück.

        Args:
            file_path: Pfad zur Datei

        Returns:
            Dictionary mit Dateiinformationen
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(tr("Datei nicht gefunden: {file_path}").format(file_path=file_path))

        stat = file_path.stat()

        return {
            "path": str(file_path),
            "name": file_path.name,
            "stem": file_path.stem,
            "suffix": file_path.suffix,
            "size": stat.st_size,
            "size_human": self._format_size(stat.st_size),
            "created": datetime.fromtimestamp(stat.st_ctime),
            "modified": datetime.fromtimestamp(stat.st_mtime),
            "parent": str(file_path.parent),
        }

    @staticmethod
    def _format_size(size_bytes: int) -> str:
        """Formatiert eine Dateigröße menschenlesbar."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.1f} TB"


class FolderManager:
    """Verwaltet Zielordner für die Sortierung."""

    def __init__(self):
        """Initialisiert den FolderManager."""
        self._target_folders: list[Path] = []
        self._nicht_erreichbar: list[Path] = []

    @property
    def target_folders(self) -> list[Path]:
        """Gibt die Liste der Zielordner zurück."""
        return self._target_folders.copy()

    @property
    def nicht_erreichbar(self) -> list[Path]:
        """Zielordner auf einem Netzlaufwerk, das beim Laden nicht geantwortet hat (Issue #488)."""
        return self._nicht_erreichbar.copy()

    def add_folder(self, folder: Path | str) -> None:
        """
        Fügt einen Zielordner hinzu.

        Args:
            folder: Pfad zum Ordner
        """
        folder = Path(folder)

        if not existiert(folder):
            raise ValueError(tr("Ordner existiert nicht: {folder}").format(folder=folder))

        if folder not in self._target_folders:
            self._target_folders.append(folder)

    def remove_folder(self, folder: Path | str) -> None:
        """
        Entfernt einen Zielordner.

        Args:
            folder: Pfad zum Ordner
        """
        folder = Path(folder)

        if folder in self._target_folders:
            self._target_folders.remove(folder)

    def load_folders(self, folders: list[str | Path]) -> None:
        """
        Lädt eine Liste von Ordnern.

        Args:
            folders: Liste von Ordnerpfaden
        """
        self._target_folders.clear()
        self._nicht_erreichbar.clear()
        for folder in folders:
            try:
                self.add_folder(folder)
            except ValueError:
                # Ordner existiert nicht mehr: ueberspringen. Antwortet nur das
                # Netzlaufwerk nicht, merken (Issue #488)
                if not erreichbar(folder) and Path(folder) not in self._nicht_erreichbar:
                    self._nicht_erreichbar.append(Path(folder))

    def get_folder_info(self, folder: Path | str) -> dict:
        """
        Gibt Informationen über einen Ordner zurück.

        Args:
            folder: Pfad zum Ordner

        Returns:
            Dictionary mit Ordnerinformationen
        """
        folder = Path(folder)

        if not folder.exists():
            raise ValueError(tr("Ordner existiert nicht: {folder}").format(folder=folder))

        # PDFs im Ordner zählen
        pdf_count = len(list(folder.glob("*.pdf"))) + len(list(folder.glob("*.PDF")))

        return {
            "path": str(folder),
            "name": folder.name,
            "pdf_count": pdf_count,
            "parent": str(folder.parent),
        }

    def count_pdfs(self, folder: Path | str) -> int:
        """Anzahl der PDFs direkt in einem Ordner (ohne Unterordner)."""
        folder = Path(folder)
        try:
            return sum(
                1 for p in folder.iterdir()
                if p.is_file() and p.suffix.lower() == ".pdf"
            )
        except (PermissionError, OSError):
            return 0

    def get_subfolders(self, parent: Path | str) -> list[Path]:
        """
        Gibt alle Unterordner eines Ordners zurück.

        Args:
            parent: Übergeordneter Ordner

        Returns:
            Liste von Unterordnern
        """
        parent = Path(parent)

        if not parent.exists():
            return []

        try:
            # scandir kennt die Art des Eintrags schon aus dem Verzeichnis: keine Abfrage
            # je Datei (Issue #435; ein Ordner mit 400 PDFs kostete hier 400 Abfragen)
            with os.scandir(parent) as eintraege:
                folders = [
                    Path(e.path) for e in eintraege
                    if not e.name.startswith("~") and e.is_dir() and not ist_system_eintrag(e)
                ]
        except (PermissionError, OSError):
            return []
        folders.sort(key=lambda p: p.name.lower())
        return folders

    def get_all_subfolders_recursive(
        self,
        parent: Path | str,
        max_depth: int = 5
    ) -> list[Path]:
        """
        Gibt alle Unterordner rekursiv zurück.

        Args:
            parent: Übergeordneter Ordner
            max_depth: Maximale Tiefe

        Returns:
            Liste aller Unterordner (flach)
        """
        parent = Path(parent)
        result = []

        def recurse(folder: Path, depth: int):
            if depth > max_depth:
                return
            try:
                for p in folder.iterdir():
                    if p.is_dir() and not ist_system_ordner(p):
                        result.append(p)
                        recurse(p, depth + 1)
            except PermissionError:
                pass

        if parent.exists():
            recurse(parent, 0)

        return result

    def get_folder_tree(
        self,
        parent: Path | str,
        max_depth: int = 3
    ) -> dict:
        """
        Gibt eine hierarchische Ordnerstruktur zurück.

        Args:
            parent: Übergeordneter Ordner
            max_depth: Maximale Tiefe

        Returns:
            Dictionary mit Ordnerstruktur:
            {
                'path': Path,
                'name': str,
                'pdf_count': int,
                'children': [...]
            }
        """
        parent = Path(parent)

        def build_tree(folder: Path, depth: int) -> dict:
            pdf_count = len([
                f for f in folder.iterdir()
                if f.is_file() and f.suffix.lower() == '.pdf'
            ]) if folder.exists() else 0

            node = {
                'path': folder,
                'name': folder.name,
                'pdf_count': pdf_count,
                'children': []
            }

            if depth < max_depth:
                try:
                    subfolders = sorted([
                        p for p in folder.iterdir()
                        if p.is_dir() and not ist_system_ordner(p)
                    ])
                    for subfolder in subfolders:
                        node['children'].append(build_tree(subfolder, depth + 1))
                except PermissionError:
                    pass

            return node

        if not parent.exists():
            return {'path': parent, 'name': parent.name, 'pdf_count': 0, 'children': []}

        return build_tree(parent, 0)

    def get_relative_path_from_root(
        self,
        folder: Path | str,
        root_folders: list[Path]
    ) -> str:
        """
        Gibt den relativen Pfad eines Ordners zu seinem Root zurück.

        Args:
            folder: Der Ordner
            root_folders: Liste der Root-Ordner

        Returns:
            Relativer Pfad (z.B. "Steuer 2026/Banken")
        """
        folder = Path(folder)

        for root in root_folders:
            try:
                # Prüfen ob folder unter root liegt
                relative = folder.relative_to(root)
                # Root-Name + relativer Pfad
                return str(root.name / relative) if str(relative) != '.' else root.name
            except ValueError:
                continue

        return folder.name

    def create_folder(self, parent: Path | str, name: str) -> Path:
        """
        Erstellt einen neuen Unterordner.

        Args:
            parent: Übergeordneter Ordner
            name: Name des neuen Ordners

        Returns:
            Pfad zum neuen Ordner
        """
        parent = Path(parent)
        new_folder = parent / name

        new_folder.mkdir(parents=True, exist_ok=True)

        return new_folder

    def ensure_folder_exists(self, folder_path: Path | str) -> Path:
        """
        Stellt sicher, dass ein Ordner existiert (erstellt ihn ggf.).

        Args:
            folder_path: Pfad zum Ordner

        Returns:
            Der Ordner-Pfad
        """
        folder_path = Path(folder_path)
        folder_path.mkdir(parents=True, exist_ok=True)
        return folder_path
