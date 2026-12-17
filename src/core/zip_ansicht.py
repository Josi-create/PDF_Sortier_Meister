"""ZIP-Dateien im Scan-Bereich (Issue #629) - Qt-frei.

Eine ZIP-Datei (z. B. ein Download „iCloud Fotos.zip“) erscheint links bei den
Ordnern. Doppelklick oeffnet sie wie einen Ordner: Die PDFs, Bilder und anderen
Dateien, die PDFSM als Kachel zeigt, werden in einen Arbeitsordner unter dem
Temp-Verzeichnis entpackt (``ansicht_oeffnen``) und dort wie in jedem Ordner
gezeigt. Wegsortieren verschiebt die entpackte Datei an ihr Ziel; das ZIP selbst
wird nie veraendert. Der Arbeitsordner gilt fuer die laufende Sitzung (bereits
Wegsortiertes erscheint beim zweiten Oeffnen nicht wieder) und wird beim Beenden
und beim naechsten Start geloescht (``aufraeumen``).

``alles_entpacken`` entpackt dagegen auf Wunsch alles in einen Ordner neben dem ZIP.

Sicherheit
----------
- Zielpfade bildet das Programm selbst aus bereinigten Namensteilen: keine
  ``..``, keine absoluten Pfade oder Laufwerksbuchstaben, keine symbolischen
  Verknuepfungen; jeder Zielpfad wird geprueft, ob er im Zielordner liegt (ZIP-Slip).
- Grenzen gegen ZIP-Bomben: Zahl der Eintraege, Groesse je Datei, Gesamtgroesse
  und Verhaeltnis entpackt/gepackt. Gezaehlt wird beim Lesen, nicht nach den
  Angaben im ZIP-Verzeichnis.
- ZIPs im ZIP werden nicht geoeffnet, verschluesselte Eintraege uebersprungen und gezaehlt.
- Namen ohne UTF-8-Kennzeichen, die in Wahrheit UTF-8 sind (macOS), werden
  richtig gelesen; alle Namen werden NFC-normalisiert. ``__MACOSX/``,
  ``._*``-Dateien und ``.DS_Store`` bleiben weg.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import hashlib
import os
import shutil
import stat
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Callable, Optional

from src.i18n import tr

ZIP_ENDUNGEN = (".zip",)

MAX_EINTRAEGE = 20_000                 # mehr Eintraege: Abbruch vor dem Entpacken
MAX_DATEI = 2 * 1024 ** 3              # 2 GB je entpackter Datei
MAX_GESAMT = 8 * 1024 ** 3             # 8 GB entpackt insgesamt
MAX_VERHAELTNIS = 200                  # entpackt hoechstens 200-mal so gross wie gepackt ...
VERHAELTNIS_SOCKEL = 10 * 1024 ** 2    # ... sobald mehr als 10 MB entpackt sind
_BLOCK = 1024 * 1024

_WEG_ORDNER = {"__macosx"}
_WEG_DATEIEN = {".ds_store", "thumbs.db", "desktop.ini"}
_VERBOTEN = '<>:"/\\|?*'
_RESERVIERT = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}

_HERKUNFT = "herkunft.txt"   # im Arbeitsordner einer ZIP-Datei: deren Pfad
_FERTIG = "fertig"           # Merker: vollstaendig entpackt

Fortschritt = Callable[[int, int], bool]  # (erledigt, gesamt) -> weitermachen?


class ZipFehler(Exception):
    """ZIP nicht lesbar oder Grenze ueberschritten (Grund im Text, fuer den Nutzer)."""


class ZipAbgebrochen(ZipFehler):
    """Der Nutzer hat das Entpacken abgebrochen."""


@dataclass
class ZipInhalt:
    """Was in einer ZIP-Datei steckt (nach dem Verzeichnis des ZIPs)."""
    dateien: list[str] = field(default_factory=list)   # bereinigte relative Pfade, die gezeigt werden
    nicht_unterstuetzt: int = 0                        # andere Dateitypen (bleiben weg)
    zips: int = 0                                      # ZIP im ZIP (wird nicht geoeffnet)
    verschluesselt: int = 0                            # passwortgeschuetzte Eintraege
    unsicher: int = 0                                  # Namen mit .., absolutem Pfad, Verknuepfungen


@dataclass
class EntpackErgebnis:
    ordner: Path
    dateien: list[Path] = field(default_factory=list)
    inhalt: ZipInhalt = field(default_factory=ZipInhalt)
    schon_offen: bool = False  # Arbeitsordner aus dieser Sitzung wiederverwendet


# --------------------------------------------------------------- Erkennen

def ist_zip(pfad: Path | str) -> bool:
    return Path(pfad).suffix.lower() in ZIP_ENDUNGEN


def zip_dateien(ordner: Path | str) -> list[Path]:
    """ZIP-Dateien direkt in ``ordner``, nach Name sortiert (ohne versteckte)."""
    try:
        with os.scandir(ordner) as eintraege:
            treffer = [
                Path(e.path) for e in eintraege
                if ist_zip(e.name) and not e.name.startswith((".", "~$")) and e.is_file()
            ]
    except OSError:
        return []
    treffer.sort(key=lambda p: p.name.lower())
    return treffer


def unterstuetzt(name: str) -> bool:
    """Datei, die PDFSM als Kachel zeigt (PDF, Office, Bilder, XRechnung ...)."""
    from src.core.office_convert import sortierbare_endungen

    endung = PurePosixPath(name).suffix.lower()
    return endung == ".pdf" or endung in sortierbare_endungen()


# --------------------------------------------------------------- Namen

def _rohname(info: zipfile.ZipInfo) -> str:
    """Name des Eintrags; UTF-8 ohne Kennzeichen (macOS, iCloud) wird erkannt."""
    name = info.filename
    if not info.flag_bits & 0x800:
        try:
            neu = name.encode("cp437").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            neu = None
        if neu:
            name = neu
    return unicodedata.normalize("NFC", name)


def _teil_bereinigen(teil: str) -> str:
    teil = "".join("_" if (z in _VERBOTEN or ord(z) < 32) else z for z in teil)
    teil = teil.rstrip(" .")
    if not teil:
        return "_"
    if teil.split(".")[0].lower() in _RESERVIERT:
        teil = "_" + teil
    return teil


def _ist_verknuepfung(info: zipfile.ZipInfo) -> bool:
    return stat.S_ISLNK(info.external_attr >> 16)


def sicherer_name(info: zipfile.ZipInfo) -> Optional[str]:
    """Bereinigter relativer Pfad (mit ``/``) oder None, wenn der Eintrag wegbleibt.

    None bei: Ordnereintraegen, macOS-Beiwerk, absoluten Pfaden, Laufwerksbuchstaben,
    ``..`` und symbolischen Verknuepfungen.
    """
    if info.is_dir() or _ist_verknuepfung(info):
        return None
    roh = _rohname(info).replace("\\", "/")
    if roh.startswith("/") or (len(roh) >= 2 and roh[1] == ":"):
        return None
    teile = [t for t in roh.split("/") if t not in ("", ".")]
    if not teile or any(t == ".." for t in teile):
        return None
    if any(t.lower() in _WEG_ORDNER for t in teile[:-1]):
        return None
    name = teile[-1]
    if name.startswith("._") or name.lower() in _WEG_DATEIEN:
        return None
    return "/".join(_teil_bereinigen(t) for t in teile)


def _ist_unsicher(info: zipfile.ZipInfo) -> bool:
    """Absichtlich gefaehrlicher Name (nicht nur macOS-Beiwerk oder Ordner)."""
    if info.is_dir():
        return False
    if _ist_verknuepfung(info):
        return True
    roh = _rohname(info).replace("\\", "/")
    return roh.startswith("/") or (len(roh) >= 2 and roh[1] == ":") or ".." in roh.split("/")


# --------------------------------------------------------------- Lesen

def _oeffnen(zip_pfad: Path) -> zipfile.ZipFile:
    try:
        return zipfile.ZipFile(zip_pfad)
    except zipfile.BadZipFile as e:
        raise ZipFehler(tr("Die ZIP-Datei ist beschädigt oder keine ZIP-Datei.")) from e
    except OSError as e:
        raise ZipFehler(tr("Die ZIP-Datei lässt sich nicht lesen: {fehler}").format(fehler=e)) from e


def _eintraege(z: zipfile.ZipFile, alle: bool) -> tuple[list[tuple[zipfile.ZipInfo, str]], ZipInhalt]:
    infos = z.infolist()
    if len(infos) > MAX_EINTRAEGE:
        raise ZipFehler(tr("Die ZIP-Datei enthält zu viele Einträge ({anzahl}, höchstens {grenze}).").format(
            anzahl=len(infos), grenze=MAX_EINTRAEGE))
    inhalt = ZipInhalt()
    liste: list[tuple[zipfile.ZipInfo, str]] = []
    gesehen: set[str] = set()
    for info in infos:
        name = sicherer_name(info)
        if name is None:
            if _ist_unsicher(info):
                inhalt.unsicher += 1
            continue
        if info.flag_bits & 0x1:
            inhalt.verschluesselt += 1
            continue
        if not alle:
            if ist_zip(name):
                inhalt.zips += 1
                continue
            if not unterstuetzt(name):
                inhalt.nicht_unterstuetzt += 1
                continue
        schluessel = name.lower()
        if schluessel in gesehen:  # derselbe Name zweimal (z. B. nur Gross/klein verschieden)
            stamm = PurePosixPath(name)
            n = 1
            while f"{stamm.with_name(f'{stamm.stem} ({n}){stamm.suffix}')}".lower() in gesehen:
                n += 1
            name = str(stamm.with_name(f"{stamm.stem} ({n}){stamm.suffix}"))
            schluessel = name.lower()
        gesehen.add(schluessel)
        liste.append((info, name))
        inhalt.dateien.append(name)
    return liste, inhalt


def inhalt_lesen(zip_pfad: Path | str) -> ZipInhalt:
    """Was zeigt die ZIP-Datei beim Oeffnen? Liest nur das Verzeichnis des ZIPs."""
    with _oeffnen(Path(zip_pfad)) as z:
        return _eintraege(z, alle=False)[1]


def _im_ordner(ziel: Path, ordner: Path) -> bool:
    try:
        ziel.resolve().relative_to(ordner.resolve())
        return True
    except ValueError:
        return False


def _freie_datei(pfad: Path) -> Path:
    if not pfad.exists():
        return pfad
    n = 1
    while True:
        kandidat = pfad.with_name(f"{pfad.stem} ({n}){pfad.suffix}")
        if not kandidat.exists():
            return kandidat
        n += 1


def _zu_gross(text: str) -> ZipFehler:
    return ZipFehler(tr("Entpacken abgebrochen: {grund} Das sieht nach einer beschädigten oder "
                        "absichtlich aufgeblähten ZIP-Datei aus.").format(grund=text))


def entpacken(zip_pfad: Path | str, ziel_ordner: Path | str, alle: bool = False,
              fortschritt: Optional[Fortschritt] = None) -> EntpackErgebnis:
    """Entpackt die Eintraege sicher nach ``ziel_ordner``.

    ``alle=False``: nur Dateien, die PDFSM zeigt (keine ZIPs im ZIP). Vorhandene
    Dateien werden nie ueberschrieben (``Name (1).pdf``). Bei einer ueberschrittenen
    Grenze wird die angefangene Datei entfernt und ``ZipFehler`` geworfen.

    Raises:
        ZipFehler, ZipAbgebrochen
    """
    zip_pfad, ziel_ordner = Path(zip_pfad), Path(ziel_ordner)
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    ergebnis = EntpackErgebnis(ordner=ziel_ordner)
    gesamt = 0
    gepackt = 0
    with _oeffnen(zip_pfad) as z:
        liste, ergebnis.inhalt = _eintraege(z, alle)
        for nr, (info, name) in enumerate(liste):
            if fortschritt is not None and not fortschritt(nr, len(liste)):
                raise ZipAbgebrochen(tr("Entpacken abgebrochen."))
            ziel = ziel_ordner.joinpath(*name.split("/"))
            if not _im_ordner(ziel, ziel_ordner):  # doppelte Sicherung gegen ZIP-Slip
                ergebnis.inhalt.unsicher += 1
                continue
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel = _freie_datei(ziel)
            teil = ziel.with_name(ziel.name + ".pdfsm-teil")
            gepackt += max(info.compress_size, 0)
            datei = 0
            try:
                with z.open(info) as quelle, open(teil, "wb") as aus:
                    while True:
                        block = quelle.read(_BLOCK)
                        if not block:
                            break
                        datei += len(block)
                        gesamt += len(block)
                        if datei > MAX_DATEI:
                            raise _zu_gross(tr("Eine Datei wäre größer als {gb} GB.").format(gb=MAX_DATEI // 1024 ** 3))
                        if gesamt > MAX_GESAMT:
                            raise _zu_gross(tr("Zusammen wären es mehr als {gb} GB.").format(gb=MAX_GESAMT // 1024 ** 3))
                        if gesamt > VERHAELTNIS_SOCKEL and gesamt > MAX_VERHAELTNIS * max(gepackt, 1):
                            raise _zu_gross(tr("Der Inhalt ist ungewöhnlich stark gepackt."))
                        aus.write(block)
                os.replace(teil, ziel)
            except ZipFehler:
                teil.unlink(missing_ok=True)
                raise
            except (RuntimeError, NotImplementedError, zipfile.BadZipFile, OSError, EOFError) as e:
                # z. B. unbekanntes Packverfahren oder kaputter Eintrag: diese Datei auslassen
                teil.unlink(missing_ok=True)
                if isinstance(e, OSError) and not isinstance(e, zipfile.BadZipFile) and e.errno == 28:
                    raise ZipFehler(tr("Nicht genug Platz auf dem Laufwerk zum Entpacken.")) from e
                ergebnis.inhalt.nicht_unterstuetzt += 1
                ergebnis.inhalt.dateien.remove(name)
                continue
            try:  # Datum aus dem ZIP, damit die Sortierung nach Datum stimmt
                zeit = datetime(*info.date_time).timestamp()
                os.utime(ziel, (zeit, zeit))
            except (ValueError, OSError, OverflowError):
                pass
            ergebnis.dateien.append(ziel)
    if fortschritt is not None:
        fortschritt(len(ergebnis.dateien), len(ergebnis.dateien))
    return ergebnis


# --------------------------------------------------------------- Arbeitsordner der Ansicht

def wurzel() -> Path:
    """Ordner aller Arbeitsordner (Temp; in Tests im eigenen Datenordner)."""
    eigener = os.environ.get("PDFSM_DATA_DIR")
    if eigener:
        return Path(eigener) / "zip_ansicht"
    return Path(tempfile.gettempdir()) / "pdfsm-zip-ansicht"


def _schluessel(zip_pfad: Path) -> str:
    st = zip_pfad.stat()
    roh = f"{os.path.normcase(str(zip_pfad.resolve()))}|{st.st_mtime_ns}|{st.st_size}"
    return hashlib.sha1(roh.encode("utf-8")).hexdigest()[:16]


def ansicht_ordner(zip_pfad: Path | str) -> Path:
    """Arbeitsordner dieser ZIP-Datei; er heisst wie die ZIP-Datei (fuer Kopfzeile und Pfad)."""
    zip_pfad = Path(zip_pfad)
    return wurzel() / _schluessel(zip_pfad) / zip_pfad.name


def ansicht_oeffnen(zip_pfad: Path | str, fortschritt: Optional[Fortschritt] = None) -> EntpackErgebnis:
    """Entpackt die gezeigten Dateien in den Arbeitsordner (einmal je Sitzung) und gibt ihn zurueck."""
    zip_pfad = Path(zip_pfad)
    ordner = ansicht_ordner(zip_pfad)
    basis = ordner.parent
    if (basis / _FERTIG).is_file() and ordner.is_dir():
        return EntpackErgebnis(ordner=ordner, schon_offen=True)
    shutil.rmtree(basis, ignore_errors=True)  # halb entpackt (Abbruch, Absturz): neu
    basis.mkdir(parents=True, exist_ok=True)
    (basis / _HERKUNFT).write_text(str(zip_pfad.resolve()), encoding="utf-8")
    try:
        ergebnis = entpacken(zip_pfad, ordner, alle=False, fortschritt=fortschritt)
    except ZipFehler:
        shutil.rmtree(basis, ignore_errors=True)
        raise
    (basis / _FERTIG).write_text("1", encoding="utf-8")
    return ergebnis


def herkunft(ordner: Path | str | None) -> Optional[tuple[Path, tuple[str, ...]]]:
    """Liegt ``ordner`` in einer ZIP-Ansicht? Dann (ZIP-Datei, Teile des Pfads im ZIP), sonst None."""
    if not ordner:
        return None
    try:
        rel = Path(os.path.abspath(ordner)).relative_to(os.path.abspath(wurzel()))
    except ValueError:
        return None
    teile = rel.parts
    if len(teile) < 2:
        return None
    try:
        zip_pfad = Path((wurzel() / teile[0] / _HERKUNFT).read_text(encoding="utf-8").strip())
    except OSError:
        return None
    return zip_pfad, tuple(teile[2:])


def echter_ordner(ordner: Path | str | None) -> Optional[Path]:
    """Ordner ausserhalb der ZIP-Ansicht: bei einer Ansicht der Ordner der ZIP-Datei."""
    if not ordner:
        return None
    h = herkunft(ordner)
    return h[0].parent if h else Path(ordner)


def aufraeumen() -> None:
    """Loescht alle Arbeitsordner (beim Beenden und beim Start)."""
    shutil.rmtree(wurzel(), ignore_errors=True)


def entpack_ziel(zip_pfad: Path | str) -> Path:
    """Freier Ordner neben der ZIP-Datei: ``iCloud Fotos``, sonst ``iCloud Fotos (1)``."""
    zip_pfad = Path(zip_pfad)
    stamm = _teil_bereinigen(zip_pfad.stem)
    ziel = zip_pfad.with_name(stamm)
    n = 1
    while ziel.exists():
        ziel = zip_pfad.with_name(f"{stamm} ({n})")
        n += 1
    return ziel


def alles_entpacken(zip_pfad: Path | str, fortschritt: Optional[Fortschritt] = None) -> EntpackErgebnis:
    """Entpackt alle Dateien (mit denselben Schutzregeln) in einen neuen Ordner neben dem ZIP."""
    ziel = entpack_ziel(zip_pfad)
    try:
        return entpacken(zip_pfad, ziel, alle=True, fortschritt=fortschritt)
    except ZipFehler:
        shutil.rmtree(ziel, ignore_errors=True)  # der Ordner ist neu: nichts Fremdes darin
        raise
