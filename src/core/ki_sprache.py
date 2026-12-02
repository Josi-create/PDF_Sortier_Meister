"""
Sprache der KI-Vorschlaege (Issue #454).

Dateiname, Kategorie, Zusammenfassung und Begruendung kommen in der Sprache,
die unter Einstellungen > Allgemein > "Sprache der KI-Vorschlaege" steht:
"wie Oberflaeche" (Standard), Deutsch oder Englisch. Die Prompts bleiben
deutsch; fuer Englisch kommt eine Sprachanweisung dazu, und die Kategorien
werden englisch vorgegeben. Mit Deutsch aendert sich am Prompt nichts.

Ordnernamen, Schlagwoerter und Korrespondenten des Nutzers bleiben, wie sie
sind - die KI muss sie genau so zurueckgeben.

Ohne Qt, damit das Modul auch im Hintergrund und in Tests ohne GUI laeuft.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

KONFIG_SCHLUESSEL = "llm_output_language"
WIE_OBERFLAECHE = "auto"
DEUTSCH = "de"
ENGLISCH = "en"
SPRACHEN = (DEUTSCH, ENGLISCH)

# Kategorien des KI-Antwortschemas, in beiden Sprachen in derselben Reihenfolge
KATEGORIEN: dict[str, tuple[str, ...]] = {
    DEUTSCH: (
        "Rechnung", "Vertrag", "Steuer", "Versicherung", "Bank",
        "Gehalt", "Arzt", "Energie", "Sonstiges",
    ),
    ENGLISCH: (
        "Invoice", "Contract", "Tax", "Insurance", "Bank",
        "Salary", "Medical", "Energy", "Other",
    ),
}

# Nichtssagende Woerter: als Kategorie erlaubt, im Dateinamen nicht
PLATZHALTER_KATEGORIEN = ("Sonstiges", "Unbekannt", "Other", "Unknown")

ALLE_KATEGORIEN_KLEIN = frozenset(k.lower() for liste in KATEGORIEN.values() for k in liste)


def sprache_aufloesen(einstellung: str | None, oberflaeche: str | None) -> str:
    """Einstellung ("auto", "de", "en") und Sprache der Oberflaeche -> "de" oder "en".

    "auto" folgt der Oberflaeche: deutsch bleibt deutsch, jede andere Sprache
    ergibt Englisch (fuer weitere Sprachen gibt es keine Kategorienliste).
    """
    wert = str(einstellung or "").strip().lower()
    if wert in SPRACHEN:
        return wert
    return DEUTSCH if str(oberflaeche or DEUTSCH).strip().lower().startswith(DEUTSCH) else ENGLISCH


def ki_sprache() -> str:
    """Sprache, in der die KI ihre Vorschlaege schreiben soll: "de" oder "en"."""
    einstellung = WIE_OBERFLAECHE
    try:
        from src.utils.config import get_config
        einstellung = get_config().get(KONFIG_SCHLUESSEL, WIE_OBERFLAECHE)
    except Exception:  # noqa: BLE001 - ohne Konfiguration gilt die Oberflaeche
        pass
    try:
        from src.i18n import current_language
        oberflaeche = current_language()
    except Exception:  # noqa: BLE001
        oberflaeche = DEUTSCH
    return sprache_aufloesen(einstellung, oberflaeche)


def kategorien(sprache: str | None = None) -> tuple[str, ...]:
    """Standardkategorien in der Sprache der KI-Vorschlaege."""
    return KATEGORIEN.get(sprache or ki_sprache(), KATEGORIEN[DEUTSCH])


def kategorien_text(sprache: str | None = None) -> str:
    """'Rechnung, Vertrag, ...' fuer das Antwortschema im Prompt."""
    return ", ".join(kategorien(sprache))


def sonstiges(sprache: str | None = None) -> str:
    """Die Auffang-Kategorie ("Sonstiges" bzw. "Other")."""
    return kategorien(sprache)[-1]


def sprachanweisung(felder: str, sprache: str | None = None) -> str:
    """Absatz fuer den Prompt: in welcher Sprache die genannten Felder stehen sollen.

    Fuer Deutsch leer - der deutsche Prompt bleibt, wie er war.

    Args:
        felder: Aufzaehlung der betroffenen Angaben, z.B. '"filename", "reason"'.
    """
    if (sprache or ki_sprache()) != ENGLISCH:
        return ""
    return (
        "\nSPRACHE DER ANTWORT (OUTPUT LANGUAGE): ENGLISCH / ENGLISH.\n"
        f"Schreibe {felder} auf Englisch (write these in English), auch wenn das Dokument "
        "oder die Beispiele deutsch sind. Beispiele und Muster geben nur Aufbau, Reihenfolge "
        "und Trennzeichen vor, nicht die Sprache. Unverändert bleiben: Eigennamen (Firmen, "
        "Personen, Orte), vorhandene Ordnernamen, Schlagwörter und Korrespondenten des Nutzers "
        "in genau ihrer Schreibweise sowie die Schlüssel des JSON-Objekts.\n"
    )
