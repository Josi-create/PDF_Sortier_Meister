"""Platzhalter fuer das Dateinamen-Muster (Einstellungen > Dateinamen).

Eine Syntax fuer alles: ``{datum}``, ``{kontakt}``, ``{betreff}`` ... Das
Muster ist ein Hinweis an die KI; die Beschreibungen hier werden in den
Prompt uebernommen, damit jeder Platzhalter fuer das Modell dieselbe
Bedeutung hat wie fuer den Nutzer. Unbekannte Platzhalter (``{lieferant}``)
gehen als Freitext-Bezeichnung an die KI.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from src.i18n import tr


@dataclass(frozen=True)
class Placeholder:
    key: str
    label: str        # Kurzbedeutung fuer die Legende
    example: str      # Beispielwert (Vorschau)
    prompt_hint: str  # Erklaerung fuer die KI


PLACEHOLDERS: list[Placeholder] = [
    Placeholder(
        "datum", "Datum des Dokuments (JJJJ-MM-TT)", "2024-03-12",
        "Datum des Dokuments im Format YYYY-MM-DD; steht keins im Dokument, das Scandatum",
    ),
    Placeholder(
        "datum_kompakt", "Datum als JJJJMMTT", "20240312",
        "Datum des Dokuments als JJJJMMTT ohne Trennzeichen; steht keins im Dokument, das Scandatum",
    ),
    Placeholder(
        "jahr", "Jahr des Dokuments", "2024",
        "vierstelliges Jahr des Dokuments (bzw. Steuerjahr)",
    ),
    Placeholder(
        "monat", "Monat des Dokuments, bei Kontoauszügen der Auszugsmonat (JJJJ-MM)", "2024-03",
        "Monat des Dokuments als YYYY-MM; bei einem Kontoauszug der Monat, den er abdeckt "
        "(nicht das Ausstellungsdatum), bei einem Quartalsauszug YYYY-Q1 bis YYYY-Q4",
    ),
    Placeholder(
        "kategorie", "Dokumentart", "Behoerde",
        "Dokumentart in einem Wort: Rechnung, Vertrag, Bescheid, Versicherung, Bank, Arzt, Steuer ...",
    ),
    Placeholder(
        "kontakt", "Absender / andere Partei", "Agentur-fuer-Arbeit",
        "NAME der anderen Partei (Firma, Behoerde, Person) - nie der Dokumentbesitzer, "
        "nie eine E-Mail-Adresse, Telefonnummer oder Web-Adresse",
    ),
    Placeholder(
        "betreff", "Worum es geht (1-4 Wörter)", "Arbeitsuchendmeldung",
        "worum es geht, in 1-4 Woertern",
    ),
    Placeholder(
        "initialen", "Ihre Initialen", "JW",
        "Initialen des Dokumentbesitzers: 2-3 Grossbuchstaben, NIE ein ausgeschriebener Name",
    ),
    Placeholder(
        "projekt", "Projektname", "Umbau-Praxis",
        "Projektname oder -bezeichnung aus dem Dokument",
    ),
    Placeholder(
        "aktenzeichen", "Akten-/Kunden-/Rechnungsnummer", "AZ-4711",
        "Aktenzeichen, Kunden-, Vertrags- oder Rechnungsnummer aus dem Dokument",
    ),
    Placeholder(
        "einheit", "Wohnung / Verbrauchsstelle", "Musterweg-5-Whg-2",
        "Einheit des Dokuments: Verbrauchsstelle bzw. Lieferanschrift kurz (Strasse, Hausnummer, "
        "Wohnung), ohne PLZ und Ort; nennt das Dokument keine, weglassen",
    ),
    Placeholder(
        "betrag", "Rechnungsbetrag", "123-45-EUR",
        "Bruttobetrag mit Waehrung, Komma/Punkt durch - ersetzt (123-45-EUR)",
    ),
    Placeholder(
        "konto", "Konto oder Karte, nur die letzten vier Ziffern", "1234",
        "NUR die letzten vier Ziffern der IBAN, Konto- oder Kartennummer, um die es im Dokument "
        "geht - nie die ganze Nummer; sonst weglassen",
    ),
]

# Bausteine, die erst beim Ablegen in einen Ordner einen Wert bekommen (Issue #599:
# frueher eine eigene zweite Vorlage "Beim Verschieben"). Die KI bekommt sie nie zu
# sehen (siehe ai_pattern); vor dem Ablegen fallen sie samt Trennzeichen weg.
FOLDER_PLACEHOLDERS: list[Placeholder] = [
    Placeholder(
        "ordnernummern", "Nummern aus dem Namen des Zielordners (kommt beim Ablegen dazu)",
        "069-03-05", "",
    ),
    Placeholder(
        "ordnerpfad", "Ordnernamen des Zielordners, mit - verbunden (kommt beim Ablegen dazu)",
        "Behoerden-Arbeitsamt", "",
    ),
]
# {text}: der Teil des Namens, den die KI frei formuliert (Issue #638: mit anderen
# Bausteinen kombinierbar, "{datum}_{text}"). Steht er allein, entscheidet die KI
# wie ohne Muster.
TEXT_PLACEHOLDER = Placeholder(
    "text", "Name, wie ihn die KI frei vorschlägt oder Sie ihn eingeben",
    "Arbeitsuchendmeldung",
    "frei formulierter, aussagekraeftiger Name fuer das Dokument (wie ohne Muster), "
    "aber ohne die Angaben, die die anderen Platzhalter des Musters schon setzen "
    "(z.B. kein Datum, wenn {datum} im Muster steht)",
)
FOLDER_KEYS: frozenset[str] = frozenset(p.key for p in FOLDER_PLACEHOLDERS)
TEXT_KEY = TEXT_PLACEHOLDER.key
# Alle Bausteine der einen Namensvorlage, in der Reihenfolge der Knoepfe
ALL_PLACEHOLDERS: list[Placeholder] = PLACEHOLDERS + FOLDER_PLACEHOLDERS + [TEXT_PLACEHOLDER]

PLACEHOLDER_BY_KEY: dict[str, Placeholder] = {p.key: p for p in ALL_PLACEHOLDERS}
EXAMPLE_VALUES: dict[str, str] = {p.key: p.example for p in ALL_PLACEHOLDERS}

# Vorlagen fuer die Combo. Muster None = "Eigenes" (Feld frei editierbar).
PRESET_STANDARD = "Standard – KI entscheidet selbst"
PRESET_CUSTOM = "Eigenes Muster"
PRESETS: list[tuple[str, str | None]] = [
    (PRESET_STANDARD, ""),
    ("Rechnungen & Belege", "{datum}_{kategorie}_{kontakt}_{betreff}"),
    ("Akten & Projekte", "{initialen}_{aktenzeichen}_{datum}_{betreff}_{kontakt}"),
    ("Büro-Kürzel voran (JK 2024-03-12-Betreff)", "{initialen} {datum}-{betreff}"),
    (PRESET_CUSTOM, None),
]

_PLACEHOLDER_RE = re.compile(r"\{([^{}]+)\}")

# Vom Nutzer gespeicherte Muster (Einstellungen > Dateinamen > "Muster
# speichern"): Config-Liste von {"name": ..., "pattern": ...}
CUSTOM_PATTERNS_KEY = "custom_patterns"


def load_custom_patterns(raw) -> list[tuple[str, str]]:
    """Gespeicherte Muster aus der Config als ``(Name, Muster)``, bereinigt."""
    result: list[tuple[str, str]] = []
    seen: set[str] = set()
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        pattern = str(item.get("pattern") or "").strip()
        if not name or not pattern or name.lower() in seen:
            continue
        seen.add(name.lower())
        result.append((name, pattern))
    return result


def builtin_pattern_names() -> set[str]:
    return {name for name, _p in PRESETS}


def preset_display_name(name: str) -> str:
    """Name einer eingebauten Vorlage in der Sprache der Oberflaeche (Issue #479).

    Der deutsche Name bleibt intern der Schluessel (Vergleiche, gespeicherte
    Rangfolge); nur die Anzeige wechselt. Selbst gespeicherte Muster behalten
    ihren Namen.
    """
    anzeige = {
        PRESET_STANDARD: tr("Standard – KI entscheidet selbst"),
        "Rechnungen & Belege": tr("Rechnungen & Belege"),
        "Akten & Projekte": tr("Akten & Projekte"),
        "Büro-Kürzel voran (JK 2024-03-12-Betreff)": tr("Büro-Kürzel voran (JK 2024-03-12-Betreff)"),
        PRESET_CUSTOM: tr("Eigenes Muster"),
    }
    if name in anzeige:
        return anzeige[name]
    # Kurzform im Detailbereich: Name ohne den Zusatz in Klammern
    for deutsch, uebersetzt in anzeige.items():
        if name == deutsch.split(" (")[0]:
            return uebersetzt.split(" (")[0]
    return name


def all_presets(custom_patterns=None) -> list[tuple[str, str | None]]:
    """Vorlagen fuer die Combo: eingebaute, dann gespeicherte, zuletzt "Eigenes"."""
    builtin = [(n, p) for n, p in PRESETS if p is not None]
    return builtin + list(custom_patterns or []) + [(PRESET_CUSTOM, None)]

# Alte Presets (bis 0.21) und Grosswort-Schreibweise -> neue Syntax
_LEGACY_PRESETS = {
    "YYYY-MM-DD_Rechnung_Kontakt_Betreff": "{datum}_{kategorie}_{kontakt}_{betreff}",
    "PROJEKTNUMMER_INITIALIEN/AKTENZEICHEN_YYYY-MM-DD_Betreff_Kontakt":
        "{initialen}_{aktenzeichen}_{datum}_{betreff}_{kontakt}",
}
_LEGACY_TOKENS: list[tuple[str, str]] = [
    (r"YYYY-MM-DD|JJJJ-MM-TT|DATUM", "datum"),
    (r"YYYY|JJJJ", "jahr"),
    (r"KONTAKT|ABSENDER|KORRESPONDENT|LIEFERANT|FIRMA", "kontakt"),
    (r"BETREFF|KURZBESCHREIBUNG|BESCHREIBUNG", "betreff"),
    (r"KATEGORIE|DOKUMENTTYP|DOKUMENTART", "kategorie"),
    (r"INITIALIEN|INITIALEN", "initialen"),
    (r"AKTENZEICHEN|AUFTRAGSNUMMER|RECHNUNGSNUMMER|KUNDENNUMMER", "aktenzeichen"),
    (r"PROJEKTNUMMER|PROJEKT", "projekt"),
    (r"BETRAG", "betrag"),
]


def placeholder_name(key: str) -> str:
    """Kurzer Klartext-Name eines Bausteins fuer die farbigen Knoepfe (Issue #599).

    Eigene Platzhalter (``{lieferant}``) heissen wie ihr Schluessel.
    """
    namen = {
        "datum": tr("Datum"),
        "datum_kompakt": tr("Datum kompakt"),
        "jahr": tr("Jahr"),
        "monat": tr("Monat"),
        "kategorie": tr("Dokumentart"),
        "kontakt": tr("Korrespondent"),
        "betreff": tr("Betreff"),
        "initialen": tr("Initialen"),
        "projekt": tr("Projekt"),
        "aktenzeichen": tr("Aktenzeichen"),
        "einheit": tr("Einheit"),
        "betrag": tr("Betrag"),
        "konto": tr("Konto"),
        "ordnernummern": tr("Ordnernummern"),
        "ordnerpfad": tr("Ordnerpfad"),
        "text": tr("Freier Name"),
    }
    key = (key or "").strip().lower()
    return namen.get(key) or key.capitalize()


def split_pattern(pattern: str) -> list[tuple[str, str]]:
    """Zerlegt ein Muster in ``("text", Zeichen)`` und ``("key", Schluessel)``.

    Leere Textstuecke fallen weg; ``join_pattern`` setzt die Liste wieder zusammen.
    """
    teile: list[tuple[str, str]] = []
    for i, part in enumerate(_PLACEHOLDER_RE.split(pattern or "")):
        if i % 2 == 1:
            teile.append(("key", part.strip().lower()))
        elif part:
            teile.append(("text", part))
    return teile


def join_pattern(teile) -> str:
    return "".join("{" + wert + "}" if art == "key" else wert for art, wert in teile)


def without_keys(pattern: str, keys) -> str:
    """Nimmt Platzhalter samt einem angrenzenden Trennzeichen aus dem Muster.

    Das Trennzeichen dahinter faellt mit weg, am Ende das davor:
    ``{initialen} {ordnernummern}-{datum}`` -> ``{initialen} {datum}``,
    ``{datum}_{betreff}_{ordnerpfad}`` -> ``{datum}_{betreff}``.
    """
    teile = split_pattern(pattern)
    out: list[tuple[str, str]] = []
    i = 0
    while i < len(teile):
        art, wert = teile[i]
        if art != "key" or wert not in keys:
            out.append((art, wert))
            i += 1
            continue
        danach = teile[i + 1] if i + 1 < len(teile) else None
        if danach is not None and danach[0] == "text" and not _has_word_chars(danach[1]):
            i += 2  # Platzhalter und das Trennzeichen dahinter
            continue
        if out and out[-1][0] == "text" and not _has_word_chars(out[-1][1]):
            out.pop()
        i += 1
    return join_pattern(out).strip()


def ai_pattern(pattern: str) -> str:
    """Der Teil der Namensvorlage, den die KI als Muster bekommt (Issue #599).

    Ordner-Bausteine kennt erst das Ablegen, sie fallen heraus. ``{text}`` (freier
    Name) ist seit #638 ein Baustein wie die anderen: ``{datum}_{text}`` bleibt
    stehen, die KI formuliert nur den Teil an der Stelle von ``{text}`` frei. Bleibt
    ausser ``{text}`` nichts uebrig, entscheidet die KI wie ohne Muster: ``""``.
    """
    pattern = (pattern or "").strip()
    keys = find_placeholders(pattern)
    if FOLDER_KEYS.intersection(keys):
        pattern = without_keys(pattern, FOLDER_KEYS)
    if _nur_freier_name(pattern):
        return ""
    return pattern


def _nur_freier_name(pattern: str) -> bool:
    """True fuer ``{text}`` allein (auch mit Trennzeichen drumherum)."""
    teile = split_pattern(pattern)
    return (
        any(t == ("key", TEXT_KEY) for t in teile)
        and all(t == ("key", TEXT_KEY) or (t[0] == "text" and not _has_word_chars(t[1])) for t in teile)
    )


def find_placeholders(pattern: str) -> list[str]:
    """Alle ``{...}``-Schluessel im Muster, in Reihenfolge, ohne Duplikate."""
    seen: list[str] = []
    for key in _PLACEHOLDER_RE.findall(pattern or ""):
        key = key.strip().lower()
        if key and key not in seen:
            seen.append(key)
    return seen


def migrate_legacy_pattern(pattern: str) -> str:
    """Wandelt ein altes Muster (Grosswoerter, alte Presets) in ``{}``-Syntax um.

    Muster, die bereits ``{`` enthalten, bleiben unveraendert.
    """
    pattern = (pattern or "").strip()
    if not pattern or "{" in pattern:
        return pattern
    if pattern in _LEGACY_PRESETS:
        return _LEGACY_PRESETS[pattern]
    result = pattern
    for regex, key in _LEGACY_TOKENS:
        result = re.sub(
            rf"(?<![A-Za-z{{]){regex}(?![A-Za-z}}])",
            "{" + key + "}",
            result,
            flags=re.IGNORECASE,
        )
    # "INITIALIEN/AKTENZEICHEN" (oder) -> "/" ist im Dateinamen verboten
    result = result.replace("}/{", "}_{")
    return result


def render_example(pattern: str, values: dict[str, str] | None = None) -> str:
    """Rendert das Muster mit Beispiel- oder echten Werten zu einem Dateinamen.

    Unbekannte Platzhalter werden als Bezeichnung (``{lieferant}`` ->
    ``Lieferant``) eingesetzt. Mehrere Woerter innerhalb eines Werts werden
    mit "-" verbunden, damit "_" das Trennzeichen zwischen Platzhaltern bleibt.
    """
    from src.utils.filename_sanitizer import sanitize_filename

    merged = dict(EXAMPLE_VALUES)
    if values:
        merged.update({k: v for k, v in values.items() if v})
        # Abgeleitete Datumsformen, wenn nur {datum} (ISO) geliefert wurde
        iso = str(values.get("datum") or "")
        if iso:
            if not values.get("datum_kompakt"):
                merged["datum_kompakt"] = iso.replace("-", "")
            if not values.get("jahr"):
                merged["jahr"] = iso[:4]
            if not values.get("monat"):
                merged["monat"] = iso[:7]

    def _sub(m: re.Match) -> str:
        key = m.group(1).strip().lower()
        if key in merged:
            return "-".join(str(merged[key]).split())
        return key.capitalize()

    name = _PLACEHOLDER_RE.sub(_sub, pattern or "")
    return sanitize_filename(name)


def _with_derived_dates(values: dict[str, str]) -> dict[str, str]:
    """Ergaenzt {datum_kompakt}, {jahr} und {monat}, wenn nur {datum} (ISO) da ist."""
    merged = {k: v for k, v in values.items() if v}
    iso = str(merged.get("datum") or "")
    if iso:
        merged.setdefault("datum_kompakt", iso.replace("-", ""))
        merged.setdefault("jahr", iso[:4])
        merged.setdefault("monat", iso[:7])
        # alter Name aus der frueheren Verschiebe-Vorlage (bis #599)
        merged.setdefault("datum_iso", iso)
    return merged


def render_with_values(
    pattern: str, values: dict[str, str] | None, min_values: int = 1
) -> str:
    """Rendert das Muster nur mit *echten* Werten - fuer Vorschlaege zu einem
    konkreten Dokument (Issue #99).

    Anders als :func:`render_example` werden keine Beispielwerte eingesetzt:
    Platzhalter ohne Wert fallen samt dem angrenzenden Trennzeichen weg
    (``{datum}_{kontakt}_{betreff}`` ohne Betreff -> ``2024-03-12_Firma``),
    genau wie es der KI-Prompt verlangt. Ergibt sich kein einziger echter
    Wert (bzw. weniger als ``min_values``), kommt ``""`` zurueck
    (= kein Vorschlag).
    """
    from src.utils.filename_sanitizer import sanitize_filename

    pattern = (pattern or "").strip()
    if not pattern or not values:
        return ""
    merged = _with_derived_dates(values)

    parts = _PLACEHOLDER_RE.split(pattern)  # literal, key, literal, key, ...
    out: list[str] = []
    filled = 0
    drop_next_separator = False
    for i, part in enumerate(parts):
        is_key = i % 2 == 1
        if is_key:
            value = merged.get(part.strip().lower())
            if value:
                out.append("-".join(str(value).split()))
                filled += 1
                drop_next_separator = False
                continue
            # Kein Wert: vorangehendes Trennzeichen entfernen, sofern davor
            # schon Inhalt steht - sonst das folgende Trennzeichen ueberspringen
            if len(out) >= 2 and not _has_word_chars(out[-1]):
                out.pop()
            else:
                drop_next_separator = True
            continue
        if drop_next_separator and part and not _has_word_chars(part):
            drop_next_separator = False
            continue
        drop_next_separator = False
        if part:
            out.append(part)

    if not filled or filled < min_values:
        return ""
    from src.core.kontoauszug import nur_endziffern
    return nur_endziffern(sanitize_filename("".join(out)))  # Issue #597: nie eine ganze IBAN im Namen


def _has_word_chars(text: str) -> bool:
    return any(ch.isalnum() for ch in text)


def placeholder_values_from_metadata(
    metadata: dict | None,
    doc_date: str | None = None,
    initials: str = "",
    auszug=None,
) -> dict[str, str]:
    """Bildet Dokument-Metadaten (Detail-Panel/KI) auf Platzhalter-Werte ab.

    Wird von der Muster-Vorschau in den Einstellungen („Mit aktueller PDF“)
    und den Muster-Vorschlaegen im Detail-Panel benutzt, damit beide dieselbe
    Zuordnung verwenden: ``korrespondent`` -> {kontakt}, ``subject`` ->
    {kategorie}, ``description`` (erste 4 Woerter) -> {betreff},
    ``betrag_brutto`` + ``waehrung`` -> {betrag}, ``steuerjahr`` -> {jahr}.

    Args:
        metadata: Kanonische Metadaten-Schluessel (siehe normalize_llm_metadata)
        doc_date: Dokumentdatum als ``YYYY-MM-DD`` (oder None)
        initials: Initialen des Dokumentbesitzers
        auszug: Erkannter Kontoauszug (:func:`src.core.kontoauszug.erkennen`) oder None;
            liefert {monat} und {konto} (Issue #597)
    """
    from src.core.kontoauszug import endziffern

    md = metadata or {}
    values: dict[str, str] = {}
    if doc_date:
        values["datum"] = str(doc_date)[:10]
    if md.get("steuerjahr"):
        values["jahr"] = str(md["steuerjahr"]).strip()
    if md.get("korrespondent"):
        values["kontakt"] = str(md["korrespondent"]).strip()
    from src.core.metadata_choices import clean_category
    category = clean_category(md.get("subject") or md.get("category") or md.get("kategorie"))
    if category:
        values["kategorie"] = category
    summary = md.get("description") or md.get("beschreibung")
    if summary:
        values["betreff"] = " ".join(str(summary).split()[:4])
        # {text} (freier Name, Issue #638): ohne KI-Namen dieselben Woerter wie {betreff}
        values["text"] = values["betreff"]
    for key in ("aktenzeichen", "projekt", "einheit"):
        if md.get(key):
            values[key] = str(md[key]).strip()
    amount = md.get("betrag_brutto") or md.get("betrag")
    if amount:
        values["betrag"] = f"{amount} {md.get('waehrung') or 'EUR'}"
    if auszug is not None and auszug.monat:
        values["monat"] = auszug.monat
    # Nie die ganze Nummer: in den Namen kommen hoechstens die letzten vier Ziffern
    values["konto"] = (auszug.konto if auszug is not None else "") or endziffern(md.get("iban"))
    if initials:
        values["initialen"] = initials
    return {k: v for k, v in values.items() if v}


PATTERN_CHOICE_SETTINGS = "Eigenes Muster (aus Einstellungen)"


def pattern_choices(config_pattern: str, custom_patterns=None) -> list[tuple[str, str]]:
    """Muster-Vorschlaege im Detail-Panel (Issues #99/#106).

    Liefert ``(Bezeichnung, Muster)``: zuerst „Standard“ (Muster ``""`` =
    kein Muster-Vorschlag), dann die eingebauten Vorlagen, dann die vom
    Nutzer gespeicherten Muster; ein Muster aus den Einstellungen, das keinem
    davon entspricht, steht als eigener Eintrag direkt hinter „Standard“.
    """
    config_pattern = migrate_legacy_pattern(config_pattern or "")
    choices: list[tuple[str, str]] = []
    for name, pattern in PRESETS:
        if pattern is None:
            continue
        choices.append((name, pattern))
    # Ordner-Bausteine fallen vor dem Ablegen weg; eine Vorlage mit {text}
    # (freier Name) ergibt keinen eigenen Vorschlag (Issue #599)
    config_pattern = ai_pattern(config_pattern)
    for name, pattern in custom_patterns or []:
        pattern = ai_pattern(pattern)
        if pattern and all(p != pattern for _n, p in choices):
            choices.append((name, pattern))
    if config_pattern and all(p != config_pattern for _n, p in choices):
        choices.insert(1, (PATTERN_CHOICE_SETTINGS, config_pattern))
    return choices


def describe_for_prompt(pattern: str, initials: str = "") -> str:
    """Erklaert das Muster fuer den KI-Prompt (Platzhalterliste + Beispiel).

    Ordner-Bausteine gehen nie an die KI, und eine Vorlage mit ``{text}`` gilt
    fuer sie als "kein Muster" (Issue #599, siehe :func:`ai_pattern`).
    """
    pattern = ai_pattern(pattern)
    if not pattern:
        return ""
    keys = find_placeholders(pattern)
    lines = [
        "\nBENUTZERDEFINIERTES DATEINAMEN-MUSTER:",
        f"    {pattern}",
    ]
    if not keys:
        # Freitext ohne Platzhalter: wie bisher als Strukturvorlage
        lines.append("Nutze dieses Muster als Strukturvorlage für den Dateinamen.")
        return "\n".join(lines) + "\n"

    lines.append(
        "Ersetze jeden Platzhalter durch den Wert aus dem Dokument und behalte die "
        "Trennzeichen des Musters bei. Mehrere Wörter innerhalb eines Platzhalters "
        'mit "-" verbinden. Fehlt ein Wert, den Platzhalter samt Trennzeichen weglassen.'
    )
    lines.append("Platzhalter:")
    for key in keys:
        ph = PLACEHOLDER_BY_KEY.get(key)
        if ph is None:
            lines.append(f'- {{{key}}}: frei nach der Bezeichnung "{key}" aus dem Dokument füllen')
            continue
        hint = ph.prompt_hint
        if key == "initialen" and initials:
            hint += f". Verwende genau: {initials}"
        lines.append(f"- {{{key}}}: {hint}")
    example_values = {"initialen": initials} if initials else None
    lines.append(f"Beispiel-Ergebnis: {render_example(pattern, example_values)}")
    return "\n".join(lines) + "\n"
