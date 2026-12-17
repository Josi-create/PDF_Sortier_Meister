"""
Dateinamen beim Ablegen um Teile der Ordnerstruktur ergaenzen (Issues #42, #599).

Seit #599 gibt es nur noch EINE Namensvorlage (Einstellungen > Dateinamen,
``filename_pattern``). Sie darf Ordner-Bausteine enthalten, z.B.
"{initialen} {ordnernummern}-{datum_kompakt}-{betreff}". Vor dem Ablegen fallen
die Ordner-Bausteine weg (der Zielordner ist noch nicht bekannt); beim Ablegen
setzt :func:`build_folder_based_name` sie in den vorhandenen Namen ein, z.B.
"JK 069-03-05-20260512-Rechnung.pdf" fuer die Struktur
"JK 069-Umbau/JK 069-03-Firmen/JK 069-03-05-Rohbau".

Bausteine beim Ablegen:
    {initialen}      Initialen aus den Einstellungen (z.B. "JK")
    {ordnernummern}  Nummernkette aus dem Zielordner-Namen (z.B. "069-03-05")
    {ordnerpfad}     Ordnernamen des relativen Pfads, mit "-" verbunden
    {datum}          Dokumentdatum als YYYY-MM-DD (wie ueberall, seit #599)
    {datum_kompakt}  Dokumentdatum als YYYYMMDD (z.B. "20260512")
    {text}           Bisheriger Dateiname ohne das, was die Vorlage davor selbst setzt

GPL-3.0-or-later - Copyright (c) 2026
"""

import re
from datetime import date, datetime
from pathlib import PurePath
from typing import Any, Optional

# Frueher (bis #638) die unsichtbare Anordnung beim Ablegen, wenn die Namensvorlage keinen
# Ordner-Baustein enthielt und "Ordner-Bausteine ergaenzen" an war. Heute nur noch fuer die
# einmalige Umstellung (migrate_folder_naming_switch) und als Vorgabe von build_folder_based_name.
DEFAULT_TEMPLATE = "{initialen} {ordnernummern}-{datum_kompakt}-{text}"
# Vorgabe der frueheren zweiten Vorlage (bis #599); dort hiess {datum} noch JJJJMMTT
LEGACY_DEFAULT_TEMPLATE = "{initialen} {ordnernummern}-{datum}-{text}"

_PLACEHOLDER = re.compile(r"\{([^{}]+)\}")
_FOLDER_KEYS = ("ordnernummern", "ordnerpfad")
_DATE_KEYS = ("datum", "datum_kompakt", "datum_iso")
# Bausteine, die die Vorlage vor dem eigentlichen Text selbst setzt
_HEAD_KEYS = _FOLDER_KEYS + _DATE_KEYS + ("initialen", "jahr")
_LEADING_YEAR = re.compile(r"^(\d{4})(?=[-_ ]|$)[-_ ]*")

# Windows-verbotene Zeichen in Dateinamen
_FORBIDDEN_CHARS = re.compile(r'[<>:"/\\|?*]')

# Fuehrende Datumsangabe im Dateinamen: "2026-05-12_..." oder "20260512-..."
_LEADING_DATE = re.compile(
    r"^(?P<date>(?P<y1>\d{4})-(?P<m1>\d{2})-(?P<d1>\d{2})|(?P<y2>\d{4})(?P<m2>\d{2})(?P<d2>\d{2}))[-_ ]*"
)

# Nummernkette in einem Ordnernamen: erste Folge von Zahlengruppen mit "-",
# z.B. "JK 069-03-05-Rohbau" -> "069-03-05"
_NUMBER_CHAIN = re.compile(r"\d+(?:-\d+)*")


def extract_folder_numbers(folder_name: str) -> str:
    """Extrahiert die Nummernkette aus einem Ordnernamen.

    "JK 069-03-05-Rohbau" -> "069-03-05"; "" wenn keine Zahlen vorkommen.
    """
    match = _NUMBER_CHAIN.search(folder_name)
    return match.group(0) if match else ""


def coerce_date(value: Any) -> Optional[date]:
    """Wandelt datetime/date in ein date um; alles andere ergibt None."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def split_leading_date(name_stem: str) -> tuple[Optional[date], str]:
    """Trennt ein fuehrendes Datum vom restlichen Dateinamen.

    "2026-05-12_Rechnung Meier" -> (date(2026,5,12), "Rechnung Meier")
    """
    match = _LEADING_DATE.match(name_stem)
    if not match:
        return None, name_stem
    y = match.group("y1") or match.group("y2")
    m = match.group("m1") or match.group("m2")
    d = match.group("d1") or match.group("d2")
    try:
        parsed = date(int(y), int(m), int(d))
    except ValueError:
        return None, name_stem
    return parsed, name_stem[match.end():]


def strip_leading_initials(name_stem: str, initials: str) -> str:
    """Entfernt fuehrende Initialen samt Trenner: "JK 2026-05-12-Rechnung" -> "2026-05-12-Rechnung".

    Die Vorlage setzt {initialen} selbst wieder davor; steht das Kuerzel schon
    im KI-Namen (Muster "{initialen} {datum}-{betreff}"), wuerde es sonst
    doppelt erscheinen.
    """
    initials = (initials or "").strip()
    if not initials:
        return name_stem
    prefix = re.match(
        rf"^{re.escape(initials)}(?=[-_ ]|$)[-_ ]*", name_stem, flags=re.IGNORECASE
    )
    return name_stem[prefix.end():] if prefix else name_stem


def _collapse_separators(name: str) -> str:
    """Entfernt doppelte/haengende Trenner, die durch leere Platzhalter entstehen."""
    name = re.sub(r"-{2,}", "-", name)
    name = re.sub(r"_{2,}", "_", name)
    name = re.sub(r" {2,}", " ", name)
    name = re.sub(r"[-_ ]*-[-_ ]*", "-", name)
    return name.strip(" -_")


def _tokens(pattern: str) -> list[tuple[str, str]]:
    teile: list[tuple[str, str]] = []
    for i, part in enumerate(_PLACEHOLDER.split(pattern or "")):
        if i % 2 == 1:
            teile.append(("key", part.strip().lower()))
        elif part:
            teile.append(("text", part))
    return teile


def has_folder_placeholder(pattern: str) -> bool:
    return any(art == "key" and wert in _FOLDER_KEYS for art, wert in _tokens(pattern))


def move_template(pattern: str) -> str:
    """Leitet aus der einen Namensvorlage die Anordnung beim Ablegen ab (Issue #599).

    Der Name im Feld "Neuer Dateiname" ist schon nach der Vorlage gebildet, nur
    ohne die Ordner-Bausteine. Beim Ablegen kommen diese an ihre Stelle:

    - Alles vor dem ersten inhaltlichen Baustein (``{kontakt}``, ``{betreff}``,
      ``{text}`` ...) bleibt, wie es in der Vorlage steht: Initialen, Datum,
      Ordner-Bausteine und die Zeichen dazwischen.
    - Ab dem ersten inhaltlichen Baustein steht der vorhandene Name (``{text}``).
    - Ordner-Bausteine dahinter werden mit dem Zeichen davor angehaengt.

    Ohne Ordner-Baustein in der Vorlage kommt ``""`` zurueck: Seit #638 aendert
    das Ablegen den Namen dann nicht (keine unsichtbare Ersatzvorlage mehr).
    """
    teile = _tokens(pattern)
    if not any(art == "key" and wert in _FOLDER_KEYS for art, wert in teile):
        return ""
    erster_inhalt = next(
        (i for i, (art, wert) in enumerate(teile) if art == "key" and wert not in _HEAD_KEYS),
        None,
    )
    if erster_inhalt is None:
        return "".join("{" + w + "}" if a == "key" else w for a, w in teile)
    out = ["{" + w + "}" if a == "key" else w for a, w in teile[:erster_inhalt]]
    out.append("{text}")
    rest = teile[erster_inhalt + 1:]
    for i, (art, wert) in enumerate(rest):
        if art == "key" and wert in _FOLDER_KEYS:
            if i > 0 and rest[i - 1][0] == "text":
                out.append(rest[i - 1][1])
            out.append("{" + wert + "}")
    # Zeichen ganz am Ende gehoeren nur dann zur Vorlage, wenn davor ein Ordner-Baustein steht
    if len(rest) >= 2 and rest[-1][0] == "text" and rest[-2] in [("key", k) for k in _FOLDER_KEYS]:
        out.append(rest[-1][1])
    return "".join(out)


def _strip_head(stem: str, template: str, initials: str) -> tuple[Optional[date], str, str]:
    """Nimmt vom Namen weg, was die Vorlage vor ``{text}`` selbst wieder setzt.

    Initialen und fuehrendes Datum nur, wenn die Vorlage sie enthaelt - sonst
    blieben sie beim Ablegen auf der Strecke. Feste Woerter am Anfang der Vorlage
    ("Akte {ordnernummern} {betreff}") werden ebenfalls nicht verdoppelt. Ein
    fuehrendes Jahr (``{jahr}``) wird so zurueckgegeben, wie es im Namen steht:
    Es kann das Steuerjahr sein und weicht dann vom Dokumentdatum ab.
    """
    doc_date: Optional[date] = None
    jahr = ""
    kopf = template.split("{text}", 1)[0] if "{text}" in template else template
    for art, wert in _tokens(kopf):
        if art == "key":
            if wert == "initialen":
                stem = strip_leading_initials(stem, initials)
            elif wert in _DATE_KEYS and doc_date is None:
                doc_date, stem = split_leading_date(stem)
            elif wert == "jahr" and not jahr:
                # "2026-05-12_..." ist ein Datum, kein Jahr: nicht zerreissen
                treffer = None if _LEADING_DATE.match(stem) else _LEADING_YEAR.match(stem)
                if treffer:
                    jahr, stem = treffer.group(1), stem[treffer.end():]
            continue
        wort = wert.strip(" -_")
        if wort and stem.lower().startswith(wort.lower()):
            rest = stem[len(wort):]
            if not rest or rest[0] in " -_":
                stem = rest.lstrip(" -_")
    return doc_date, stem, jahr


def build_folder_based_name(
    current_name: str,
    target_folder: PurePath,
    relative_path: str,
    template: str = DEFAULT_TEMPLATE,
    initials: str = "",
    fallback_date: Optional[date] = None,
) -> str:
    """Baut den Dateinamen nach der Vorlage aus der Ordnerstruktur auf.

    Args:
        current_name: Bisheriger Dateiname (mit oder ohne ".pdf"), liefert
            {text} und - falls vorhanden - das Datum.
        target_folder: Zielordner (der tiefste Ordner liefert {ordnernummern}).
        relative_path: Relativer Pfad des Zielordners (fuer {ordnerpfad}).
        template: Anordnung beim Ablegen, siehe :func:`move_template`.
        initials: Wert fuer {initialen}.
        fallback_date: Datum falls der Dateiname keins enthaelt (z.B. aus dem
            Dokument erkannt). Ohne jedes Datum bleibt {datum} leer.

    Returns:
        Der neue Dateiname mit ".pdf"-Endung.
    """
    stem = current_name[:-4] if current_name.lower().endswith(".pdf") else current_name
    doc_date, text, jahr = _strip_head(stem, template, initials)
    if doc_date is None:
        doc_date = fallback_date

    folder_numbers = extract_folder_numbers(PurePath(target_folder).name)
    path_parts = [p for p in PurePath(relative_path).parts if p not in (".", "")]
    folder_path_text = "-".join(path_parts)

    values = {
        "initialen": initials.strip(),
        "ordnernummern": folder_numbers,
        "ordnerpfad": folder_path_text,
        "datum": doc_date.isoformat() if doc_date else "",
        "datum_kompakt": doc_date.strftime("%Y%m%d") if doc_date else "",
        "datum_iso": doc_date.isoformat() if doc_date else "",  # alter Name, bleibt lesbar
        "jahr": jahr or (str(doc_date.year) if doc_date else ""),
        "text": text.strip(),
    }

    try:
        name = template.format(**values)
    except (KeyError, IndexError, ValueError):
        # Unbekannter Platzhalter / kaputte Vorlage: Namen unveraendert lassen
        return stem + ".pdf" if stem else current_name

    name = _FORBIDDEN_CHARS.sub("", name)
    name = _collapse_separators(name)
    if not name:
        return stem + ".pdf" if stem else current_name
    return name + ".pdf"


# --------------------------------------------------------------------------- #
# Einmaliges Zusammenlegen der frueheren zwei Vorlagen (Issue #599)
# --------------------------------------------------------------------------- #

NAME_ALTES_MUSTER = "Bisheriges Muster (vor dem Zusammenlegen)"
NAME_ALTE_VERSCHIEBE_VORLAGE = "Bisherige Vorlage „Beim Verschieben“"


def convert_legacy_folder_template(template: str) -> str:
    """Schreibt die alte Verschiebe-Vorlage auf die gemeinsamen Bausteine um.

    Dort hiess ``{datum}`` JJJJMMTT und ``{datum_iso}`` JJJJ-MM-TT; jetzt ist
    ``{datum}`` ueberall JJJJ-MM-TT und die kurze Form ``{datum_kompakt}``.
    """
    neu = {"datum": "datum_kompakt", "datum_iso": "datum"}

    def _sub(m: re.Match) -> str:
        key = m.group(1).strip().lower()
        return "{" + neu.get(key, key) + "}"

    return _PLACEHOLDER.sub(_sub, (template or "").strip())


def merge_legacy_templates(
    filename_pattern: str, folder_template: str, enabled: bool
) -> tuple[str, list[tuple[str, str]]]:
    """Legt KI-Muster und Verschiebe-Vorlage zu einer Namensvorlage zusammen.

    Returns:
        ``(neue Namensvorlage, zusaetzlich zu merkende Muster als (Name, Muster))``.
        Nichts geht verloren: Was nicht mehr die aktive Vorlage ist, wird als
        gespeichertes Muster aufgehoben und laesst sich in den Einstellungen
        wieder auswaehlen.

    - Verschiebe-Vorlage leer oder die alte Vorgabe: nichts zu tun, die neue
      Vorgabe beim Ablegen (:data:`DEFAULT_TEMPLATE`) ergibt dieselben Namen.
    - Eigene Verschiebe-Vorlage: ``{text}`` darin wird durch den inhaltlichen
      Teil des KI-Musters ersetzt (ohne dessen Initialen/Datum am Anfang, die
      die Verschiebe-Vorlage selbst setzt). War das Ergaenzen eingeschaltet,
      wird das die Namensvorlage; sonst bleibt das KI-Muster, und die
      zusammengelegte Vorlage wird nur aufgehoben.
    """
    pattern = (filename_pattern or "").strip()
    template = (folder_template or "").strip()
    if not template or template == LEGACY_DEFAULT_TEMPLATE:
        return pattern, []

    umgeschrieben = convert_legacy_folder_template(template)
    # Was die alte Verschiebe-Vorlage vom Namen abschnitt, bevor sie ihn als {text}
    # einsetzte: fuehrende Initialen, dann ein fuehrendes Datum. Genau das faellt
    # auch aus dem KI-Muster heraus; alles andere (auch {jahr}) bleibt.
    teile = _tokens(pattern)
    start = 0
    for erlaubt in (("initialen",), ("datum", "datum_kompakt")):
        i = start
        if i < len(teile) and teile[i][0] == "text" and not any(c.isalnum() for c in teile[i][1]):
            i += 1
        if i < len(teile) and teile[i][0] == "key" and teile[i][1] in erlaubt:
            start = i + 1
    if start < len(teile) and teile[start][0] == "text" and not any(c.isalnum() for c in teile[start][1]):
        start += 1
    erster_inhalt = start if any(art == "key" for art, _w in teile[start:]) else None
    hat_text = any(t == ("key", "text") for t in _tokens(umgeschrieben))
    if not hat_text:
        # Vorlage ohne {text}: laesst sich nicht mit dem KI-Muster verbinden, ohne
        # die KI-Namen zu aendern - nur aufheben
        return pattern, [(NAME_ALTE_VERSCHIEBE_VORLAGE, umgeschrieben)]
    if erster_inhalt is None:
        zusammen = umgeschrieben  # kein KI-Muster: {text} bleibt (KI entscheidet frei)
    else:
        inhalt = "".join("{" + w + "}" if a == "key" else w for a, w in teile[erster_inhalt:])
        zusammen = umgeschrieben.replace("{text}", inhalt)

    if not enabled:
        return pattern, [(NAME_ALTE_VERSCHIEBE_VORLAGE, zusammen)]
    merken = [(NAME_ALTES_MUSTER, pattern)] if pattern and pattern != zusammen else []
    return zusammen, merken


# --------------------------------------------------------------------------- #
# Einmalige Umstellung: das Muster allein entscheidet (Issue #638)
# --------------------------------------------------------------------------- #

NAME_MUSTER_VOR_638 = "Bisheriges Muster (vor der Umstellung)"


def _inhaltlicher_teil(pattern: str) -> str:
    """Das Muster ohne fuehrende Initialen und fuehrendes Datum samt Trennzeichen.

    Genau das schnitt die fruehere Ersatzvorlage vom Namen ab (siehe :func:`_strip_head`),
    bevor sie Initialen, Ordnernummern und Datum selbst davorsetzte.
    """
    teile = _tokens(pattern)
    start = 0
    for erlaubt in (("initialen",), _DATE_KEYS):
        i = start
        if i < len(teile) and teile[i][0] == "text" and not any(c.isalnum() for c in teile[i][1]):
            i += 1
        if i < len(teile) and teile[i][0] == "key" and teile[i][1] in erlaubt:
            start = i + 1
    if start < len(teile) and teile[start][0] == "text" and not any(c.isalnum() for c in teile[start][1]):
        start += 1
    rest = teile[start:]
    if not any(art == "key" for art, _w in rest):
        return "{text}"
    return "".join("{" + w + "}" if a == "key" else w for a, w in rest)


def migrate_folder_naming_switch(pattern: str, enabled: bool) -> tuple[str, list[tuple[str, str]]]:
    """Loest den frueheren Schalter "Beim Verschieben in einen Ordner" auf (Issue #638).

    Seitdem gilt: Was im Muster steht, gilt. Damit niemand nach dem Update andere
    Namen beim Ablegen bekommt, wird das Muster einmalig so umgeschrieben, dass es
    das bisherige Ergebnis selbst ausdrueckt.

    Returns:
        ``(neues Muster, aufzuhebende Muster als (Name, Muster))``.

    - an, Muster ohne Ordner-Bausteine: Bisher setzte eine unsichtbare Ersatzvorlage
      Initialen, Ordnernummern und Datum voran. Das steht jetzt im Muster:
      ``{initialen} {ordnernummern}-{datum_kompakt}-`` + inhaltlicher Teil.
    - aus, Muster mit Ordner-Bausteinen: Sie wirkten nicht und fallen heraus.
    - an mit Ordner-Bausteinen, aus ohne: nichts zu tun.

    Das alte Muster wird in den beiden ersten Faellen als gespeichertes Muster aufgehoben.
    """
    from src.core.filename_placeholders import FOLDER_KEYS, without_keys

    pattern = (pattern or "").strip()
    hat_ordner = has_folder_placeholder(pattern)
    if enabled and not hat_ordner:
        neu = DEFAULT_TEMPLATE.replace("{text}", _inhaltlicher_teil(pattern))
    elif not enabled and hat_ordner:
        neu = without_keys(pattern, FOLDER_KEYS)
    else:
        return pattern, []
    merken = [(NAME_MUSTER_VOR_638, pattern)] if pattern and pattern != neu else []
    return neu, merken
