"""
Standort des Papier-Originals (Issue #593): wo das gescannte Papier aufbewahrt wird,
z. B. "Ordner 7, Keller".

Der Wert steht in der PDF (Info-Dictionary ``/StandortOriginal``, siehe
:mod:`src.core.pdf_metadata`) und im Suchindex (Spalte ``standort``). Hier liegt
nur die Liste der zuletzt benutzten Standorte in der Konfiguration: Sie fuellt die
Vorschlagsliste im Detail-Panel, und der zuletzt benutzte wird beim Ablegen
mehrerer Dateien vorgeschlagen.

GPL-3.0-or-later - Copyright (c) 2026
"""

CONFIG_SCHLUESSEL = "standorte_original"
MAX_EINTRAEGE = 20


def saeubern(wert) -> str:
    """Ein Standort ohne doppelte Leerzeichen und Zeilenumbrueche ("" fuer leer)."""
    return " ".join(str(wert or "").split())


def liste(config) -> list[str]:
    """Die zuletzt benutzten Standorte, neuester zuerst."""
    try:
        roh = config.get(CONFIG_SCHLUESSEL, []) or []
    except Exception:  # noqa: BLE001 - Komfort, kein Muss
        return []
    if not isinstance(roh, list):
        return []
    return [s for s in (saeubern(w) for w in roh) if s]


def zuletzt(config) -> str:
    """Der zuletzt benutzte Standort ("" wenn noch keiner)."""
    eintraege = liste(config)
    return eintraege[0] if eintraege else ""


def merken(config, wert) -> None:
    """Einen benutzten Standort nach vorn in die Liste (gleiche Schreibweise ohne Gross/klein zaehlt einmal)."""
    wert = saeubern(wert)
    if not wert:
        return
    rest = [s for s in liste(config) if s.casefold() != wert.casefold()]
    try:
        config.set(CONFIG_SCHLUESSEL, [wert, *rest][:MAX_EINTRAEGE])
    except Exception:  # noqa: BLE001 - Komfort, kein Muss
        pass
