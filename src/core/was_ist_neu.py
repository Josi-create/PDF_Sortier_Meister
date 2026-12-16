"""„Was ist neu“ nach einem Update (Issue #585), Teil ohne Oberfläche.

Das Programm merkt sich die zuletzt gestartete Version. Ist die laufende neuer, zeigt die
Statusleiste einmal einen Hinweis; die Liste kommt aus dem mitgelieferten ``CHANGELOG.md``.
Im gebauten Programm liegt die Datei neben ``src`` (siehe ``pdf_sortier_meister.spec``),
deshalb wird sie wie das Handbuch relativ zu diesem Modul gesucht.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from src.utils.update_check import is_newer

CHANGELOG_DATEI = Path(__file__).resolve().parents[2] / "CHANGELOG.md"

# Die letzte veröffentlichte Version, die sich noch keine Version merkte. Wer von dort (oder von
# noch früher) kommt, sieht alles, was danach erschienen ist.
LETZTE_OHNE_MERKER = "0.35.0"

# Config-Schlüssel: zuletzt gestartete Version, und die Version, ab der die Liste zählt
ZULETZT = "zuletzt_gestartete_version"
SEIT = "was_ist_neu_seit"

GEZEIGT = ("Neu", "Geändert")

_VERSION = re.compile(r"^## \[v?(\d+(?:\.\d+)*)\]")


@dataclass
class VersionsAbschnitt:
    """Eine Version aus dem CHANGELOG; ``text`` enthält nur die Teile aus ``GEZEIGT``."""

    version: str
    text: str


def versionswechsel_merken(config, laufend: str) -> bool:
    """Merkt sich die laufende Version. True, wenn es seit dem letzten Start ein Update gab.

    Ohne gemerkte Version entscheidet der Scan-Ordner: Ihn setzt erst der Einrichtungs-Assistent,
    er fehlt also nur vor der ersten Einrichtung. Deshalb gleich nach dem Laden der Konfiguration
    aufrufen, vor dem Assistenten und vor einem Ordner aus der Befehlszeile.
    """
    zuletzt = str(config.get(ZULETZT, "") or "")
    if zuletzt == laufend:
        return False
    if zuletzt:
        update = is_newer(laufend, zuletzt)
        seit = zuletzt
    else:
        update = bool(config.get_scan_folder())
        seit = LETZTE_OHNE_MERKER
    if update:
        config.set(SEIT, seit, auto_save=False)
    config.set(ZULETZT, laufend)
    return update


def abschnitte_lesen(datei: Path | None = None) -> list[VersionsAbschnitt]:
    """Alle veröffentlichten Versionen aus dem CHANGELOG, neueste zuerst; leer, wenn es fehlt."""
    try:
        zeilen = (datei or CHANGELOG_DATEI).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    ergebnis: list[VersionsAbschnitt] = []
    gesammelt: list[str] = []
    aktuell: VersionsAbschnitt | None = None
    zeigen = False
    for zeile in [*zeilen, "## "]:  # die letzte Zeile schließt den letzten Abschnitt ab
        if zeile.startswith("## "):
            if aktuell is not None:
                aktuell.text = "\n".join(gesammelt).strip()
                ergebnis.append(aktuell)
            treffer = _VERSION.match(zeile)
            aktuell = VersionsAbschnitt(treffer.group(1), "") if treffer else None
            gesammelt, zeigen = [], False
            continue
        if zeile.startswith("### "):
            zeigen = zeile[4:].strip() in GEZEIGT
        if zeigen:
            gesammelt.append(zeile)
    return ergebnis


def abschnitte_seit(seit: str, laufend: str, datei: Path | None = None) -> list[VersionsAbschnitt]:
    """Die Versionen nach ``seit`` bis einschließlich ``laufend``, mindestens die laufende."""
    alle = [a for a in abschnitte_lesen(datei) if not is_newer(a.version, laufend)]
    neuere = [a for a in alle if is_newer(a.version, seit)] if seit else []
    return neuere or [a for a in alle if not is_newer(laufend, a.version)]
