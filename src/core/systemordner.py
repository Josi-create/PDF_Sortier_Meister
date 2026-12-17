"""
Papierkorb- und Systemordner erkennen (Issue #633)

Eine gemeinsame Pruefung fuer alle Stellen, die Ordner auflisten, vorschlagen
oder indizieren: Ordnerbaum, Ordnerkacheln, Ordnersuche, "Neuer Ordner",
Lern- und Aehnlichkeitsvorschlaege, Suchindex. Ohne Qt-Abhaengigkeit.

Als Papierkorb- oder Systemordner gilt ein Ordner, wenn

- sein Name mit ``$`` beginnt (Windows: ``$RECYCLE.BIN``, ``$WinREAgent`` …),
- sein Name mit ``.`` beginnt (macOS: ``.Trash``, ``.Trashes``,
  ``.Spotlight-V100``, ``.fseventsd`` …; Linux: ``.Trash-1000``),
- er ``System Volume Information`` oder ``lost+found`` heisst
  (Gross-/Kleinschreibung egal), oder
- (nur fuer Verzeichniseintraege unter Windows) das Attribut *versteckt* oder
  *System* traegt.

``liegt_in_systemordner`` prueft jeden Teil eines Pfads, nicht nur den letzten
Namen: ``I:\\$RECYCLE.BIN\\S-1-5-…\\$R1A2B3C\\Steuer`` ist ein Papierkorb-Ordner,
obwohl "Steuer" harmlos aussieht. Die Laufwerkswurzel selbst zaehlt nicht mit.
Diese Pfadpruefung liest nur Namen, keine Attribute: Sie laeuft auch fuer
alte Eintraege aus Index und Sortierhistorie, deren Ordner es nicht mehr
gibt oder deren Laufwerk nicht verbunden ist.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import os
import re
from pathlib import Path

# FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM (nur unter Windows gesetzt)
ATTR_VERSTECKT_SYSTEM = 0x2 | 0x4

# Ordnernamen ohne "$"/"."-Anfang, die immer Systemordner sind (kleingeschrieben)
SYSTEM_NAMEN = frozenset({"system volume information", "lost+found"})


def ist_systemname(name: str) -> bool:
    """Ist ``name`` der Name eines Papierkorb- oder Systemordners?"""
    name = str(name or "").strip()
    if not name:
        return False
    return name.startswith(("$", ".")) or name.casefold() in SYSTEM_NAMEN


def _attribute(st: os.stat_result) -> int:
    return int(getattr(st, "st_file_attributes", 0) or 0)


def ist_system_eintrag(eintrag: os.DirEntry) -> bool:
    """Verzeichniseintrag eines Papierkorb- oder Systemordners (Name oder Attribut).

    Die Attribute stehen unter Windows schon im Ergebnis von ``os.scandir``,
    das Lesen kostet also keinen weiteren Zugriff. Ein Lesefehler zaehlt nicht
    als Systemordner (der Ordner bleibt sichtbar wie bisher).
    """
    if ist_systemname(eintrag.name):
        return True
    if os.name != "nt":  # Attribute gibt es nur unter Windows; spart unter macOS ein lstat
        return False
    try:
        return bool(_attribute(eintrag.stat(follow_symlinks=False)) & ATTR_VERSTECKT_SYSTEM)
    except OSError:
        return False


def ist_system_ordner(pfad: Path | str) -> bool:
    """Wie :func:`ist_system_eintrag`, fuer einen Pfad (liest die Attribute einmal)."""
    p = Path(pfad)
    if ist_systemname(p.name):
        return True
    if not p.name or os.name != "nt":  # Laufwerkswurzel ist unter Windows immer versteckt+System
        return False
    try:
        return bool(_attribute(os.stat(p, follow_symlinks=False)) & ATTR_VERSTECKT_SYSTEM)
    except (OSError, ValueError):
        return False


def liegt_in_systemordner(pfad: Path | str | None) -> bool:
    """Liegt ``pfad`` in einem Papierkorb- oder Systemordner (oder ist selbst einer)?

    Prueft jeden Pfadteil nach dem Namen (ohne Laufwerk bzw. Wurzel), ohne auf
    die Platte zuzugreifen. Beide Trenner (``\\`` und ``/``) werden erkannt,
    damit auch Pfade aus Datenbank und Historie der jeweils anderen Plattform
    erkannt werden.
    """
    if not pfad:
        return False
    teile = [t for t in re.split(r"[\\/]+", str(pfad)) if t and t not in (".", "..")]
    if teile and len(teile[0]) == 2 and teile[0][1] == ":":
        teile = teile[1:]  # Laufwerksbuchstabe
    return any(ist_systemname(t) for t in teile)
