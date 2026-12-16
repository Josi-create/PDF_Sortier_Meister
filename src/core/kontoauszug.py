"""Kontoauszuege erkennen und nach Monat und Kontoendung benennen (Issue #597). Qt-frei.

Auszugsmonat und Kontoendung stehen fast immer lesbar im Text, darum entscheiden Regeln und
nicht die KI. :func:`erkennen` liefert beides fuer die Bausteine ``{monat}`` und ``{konto}``.
Mit dem Schalter "Kontoauszüge so benennen" (ab Werk aus) heisst ein sicher erkannter Auszug
``2026-11_Musterbank_Konto-1234.pdf``; fehlt Monat oder Kontoendung, bleibt der uebliche Name.

In Dateinamen stehen hoechstens die letzten vier Ziffern: :func:`nur_endziffern` kuerzt ganze
IBANs, Karten- und Kontonummern auch dann, wenn die KI sie in einen Namen geschrieben hat.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Optional

from src.core.document_date import find_dates

CONFIG_KEY = "kontoauszug_namen"
VORLAGE = "{monat}_{kontakt}_Konto-{konto}"
GRUND = "Kontoauszug"  # Begruendung der Vorschlagszeile (Anzeige: suggestion_order.reason_display)

_MAX_TEXT = 60_000  # mehr Text braucht die Erkennung nicht
_KOPF_ZEICHEN = 2_000


@dataclass(frozen=True)
class Kontoauszug:
    """Ein erkannter Auszug; ``monat`` (JJJJ-MM, JJJJ-Qn oder JJJJ) und ``konto`` koennen leer sein."""

    monat: str = ""
    konto: str = ""


# --- Ist es ein Kontoauszug? -------------------------------------------------

_TITEL_KARTE = re.compile(
    r"kreditkarten[- ]?(?:konto[- ]?)?(?:auszug|abrechnung)|kartenabrechnung", re.IGNORECASE)
_TITEL_KONTO = re.compile(r"konto-?auszug(?!s)|rechnungsabschluss", re.IGNORECASE)
# Ein Brief, der Kontoauszuege nur erwaehnt, hat hoechstens eines dieser Merkmale
_MERKMALE = (
    re.compile(r"kontostand|saldo", re.IGNORECASE),
    re.compile(r"buchungstag|buchungsdatum|valuta|wertstellung|bu-tag|belegdatum", re.IGNORECASE),
    re.compile(r"auszug(?:s?-?\s?(?:nr|nummer)|\s+\d{1,3}\s?/\s?\d{2,4})|blatt\s*(?:nr\.?\s*)?\d", re.IGNORECASE),
    re.compile(r"\bsoll\b\s*/?\s*\bhaben\b|lastschrift|gutschrift|[üu]berweisung", re.IGNORECASE),
)
_TABELLENKOPF = re.compile(r"buchungstag|buchungsdatum|bu-tag|valuta|wertstellung|belegdatum", re.IGNORECASE)
# "02.11. 03.11. Lastschrift ... 45,00-" bzw. mit Jahr
_BUCHUNGSZEILE = re.compile(
    r"^[ \t]*\d{1,2}\.\d{1,2}\.(?:\d{2,4})?[ \t]+[^\n]*\d,\d{2}[ \t]*[-+SH]?[ \t]*$", re.MULTILINE)


def _kopf(text: str) -> str:
    """Der Teil vor den Buchungen: dort stehen Zeitraum und eigenes Konto."""
    grenzen = [_KOPF_ZEICHEN]
    for muster in (_TABELLENKOPF, _BUCHUNGSZEILE):
        m = muster.search(text)
        if m:
            grenzen.append(m.start())
    return text[:min(grenzen)]


@lru_cache(maxsize=64)
def _erkennen(text: str) -> Optional[Kontoauszug]:
    kopf = _kopf(text)
    karte = bool(_TITEL_KARTE.search(kopf))
    if not karte and not _TITEL_KONTO.search(text[:_KOPF_ZEICHEN]):
        return None
    if sum(1 for m in _MERKMALE if m.search(text)) < 2:
        return None
    konto = _karte(text[:_KOPF_ZEICHEN * 2]) if karte else _konto(text, kopf)
    return Kontoauszug(monat=_monat(text, kopf), konto=konto)


def erkennen(text: Optional[str]) -> Optional[Kontoauszug]:
    """Monat und Kontoendung, wenn der Text ein Kontoauszug (oder eine Kartenabrechnung) ist, sonst None."""
    return _erkennen((text or "")[:_MAX_TEXT])


# --- Auszugsmonat ------------------------------------------------------------

_BEZEICHNUNG_ZEITRAUM = re.compile(
    r"zeitraum|auszug|abrechnung|ums[äa]tze|periode", re.IGNORECASE)
_BIS = r"\s*(?:-|–|—|bis(?:\s+zum)?)\s*$"
_ZWISCHEN = re.compile(r"^" + _BIS, re.IGNORECASE)
_ANFANG_OHNE_JAHR = re.compile(r"(?<!\d)(\d{1,2})\.(\d{1,2})\." + _BIS, re.IGNORECASE)
_KURZDATUM = re.compile(r"^[ \t]*(\d{1,2})\.(\d{1,2})\.(?!\d|\s?\d{4}(?!\d))", re.MULTILINE)
_BEZEICHNUNG_DATUM = re.compile(
    r"(?:auszug(?:sdatum)?|datum|erstellt|stand|saldo|abrechnung)\s*(?:vom|am|per|zum)?\s*:?\s*$", re.IGNORECASE)


def _jahr_monat(d: datetime) -> str:
    return f"{d.year}-{d.month:02d}"


def _mit_vormonat(d: datetime) -> str:
    """Ein Auszug aus den ersten Tagen eines Monats gehoert zum Vormonat."""
    return _jahr_monat(d - timedelta(days=d.day)) if d.day <= 5 else _jahr_monat(d)


def _zeitraum_name(von: datetime, bis: datetime) -> str:
    if (von + timedelta(days=1)).day == 1:  # "31.10. bis 30.11.": der alte Saldo zaehlt nicht mit
        von += timedelta(days=1)
    if von.year == bis.year and von.day == 1 and bis.day >= 28:
        if (von.month, bis.month) == (1, 12):
            return str(bis.year)
        if bis.month - von.month == 2 and bis.month % 3 == 0:
            return f"{bis.year}-Q{bis.month // 3}"
    if (von.year, von.month) == (bis.year, bis.month):
        return _jahr_monat(bis)
    return _mit_vormonat(bis)


def _zeitraum(kopf: str) -> str:
    """Zeitraum im Kopf; einer mit Bezeichnung ("Zeitraum", "Kontoauszug vom") geht vor."""
    funde = find_dates(kopf)
    ohne_bezeichnung = ""
    for i, ende in enumerate(funde):
        anfang = None
        davor = kopf[max(0, ende.pos - 30):ende.pos]
        if i and _ZWISCHEN.match(kopf[funde[i - 1].end:ende.pos]):
            anfang, pos = funde[i - 1].value, funde[i - 1].pos
        elif m := _ANFANG_OHNE_JAHR.search(davor):
            tag, monat = int(m.group(1)), int(m.group(2))
            jahr = ende.value.year - (1 if monat > ende.value.month else 0)
            try:
                anfang, pos = datetime(jahr, monat, tag), ende.pos - len(davor) + m.start()
            except ValueError:
                continue
        if anfang is None or not timedelta(0) <= ende.value - anfang <= timedelta(days=370):
            continue
        name = _zeitraum_name(anfang, ende.value)
        if _BEZEICHNUNG_ZEITRAUM.search(kopf[max(0, pos - 60):pos]):
            return name
        ohne_bezeichnung = ohne_bezeichnung or name
    return ohne_bezeichnung


def _auszugsdatum(kopf: str) -> Optional[datetime]:
    funde = find_dates(kopf)
    benannt = [f.value for f in funde if _BEZEICHNUNG_DATUM.search(kopf[max(0, f.pos - 30):f.pos])]
    return max(benannt or [f.value for f in funde], default=None)


def _monat(text: str, kopf: str) -> str:
    if name := _zeitraum(kopf):
        return name
    datum = _auszugsdatum(kopf)
    rest = text[len(kopf):]
    monate = Counter(_jahr_monat(f.value) for f in find_dates(rest))
    if datum is not None:
        for tag, monat in ((int(a), int(b)) for a, b in _KURZDATUM.findall(rest)):
            if 1 <= monat <= 12 and 1 <= tag <= 31:
                jahr = datum.year - (1 if (monat, tag) > (datum.month, datum.day) else 0)
                monate[f"{jahr}-{monat:02d}"] += 1
    if monate:
        bester, anzahl = max(monate.items(), key=lambda kv: (kv[1], kv[0]))
        if anzahl >= 2 and anzahl * 2 >= sum(monate.values()):
            return bester
    return _mit_vormonat(datum) if datum is not None else ""


# --- Kontoendung -------------------------------------------------------------

# Laenge der IBAN je Land (Nachbarlaender und SEPA-Raum, soweit hier ueblich)
_IBAN_LAENGE = {
    "AT": 20, "BE": 16, "BG": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22, "DK": 18, "EE": 20,
    "ES": 24, "FI": 18, "FR": 27, "GB": 22, "GR": 27, "HR": 21, "HU": 28, "IE": 22, "IS": 26,
    "IT": 27, "LI": 21, "LT": 20, "LU": 20, "LV": 21, "MC": 27, "MT": 31, "NL": 18, "NO": 15,
    "PL": 28, "PT": 25, "RO": 24, "SE": 24, "SI": 19, "SK": 24, "SM": 27,
}
_IBAN_ANFANG = re.compile(r"(?<![A-Za-z0-9])([A-Z]{2})\d{2}")


def _ibans(text: str) -> list[tuple[int, int, str]]:
    """Alle Folgen in Form und Laenge einer IBAN als ``(Anfang, Ende, ohne Trennzeichen)``."""
    funde = []
    for m in _IBAN_ANFANG.finditer(text):
        laenge = _IBAN_LAENGE.get(m.group(1))
        if laenge is None:
            continue
        zeichen, pos = list(m.group(0)), m.end()
        while len(zeichen) < laenge and pos < len(text):
            if text[pos] in "  -_" and pos + 1 < len(text):
                pos += 1
            if not (text[pos].isascii() and (text[pos].isdigit() or text[pos].isupper())):
                break
            zeichen.append(text[pos])
            pos += 1
        if len(zeichen) == laenge and not (pos < len(text) and text[pos].isalnum()):
            funde.append((m.start(), pos, "".join(zeichen)))
    return funde


def iban_gueltig(iban: str) -> bool:
    """Pruefziffer nach ISO 13616 (Modulo 97)."""
    iban = re.sub(r"[\s-]", "", iban or "").upper()
    if len(iban) != _IBAN_LAENGE.get(iban[:2]) or not (iban.isascii() and iban.isalnum()):
        return False
    return int("".join(str(int(z, 36)) for z in iban[4:] + iban[:4])) % 97 == 1


def endziffern(nummer) -> str:
    """Die letzten vier Ziffern einer IBAN, Konto- oder Kartennummer; leer bei weniger als vier."""
    ziffern = re.sub(r"\D", "", str(nummer or ""))
    return ziffern[-4:] if len(ziffern) >= 4 else ""


_EIGENES_KONTO = re.compile(
    r"kontoinhaber|ihr(?:e|em|es)?\s+(?:konto|iban|girokonto)|konto-?(?:nummer|nr)", re.IGNORECASE)
_KONTONUMMER = re.compile(
    r"(?:konto-?\s?(?:nummer|nr\.?)|\bkonto)\s*:?\s*(\d{5,12}|\d{1,4}(?:[ ]\d{2,4}){1,4})(?![\d.,])", re.IGNORECASE)


def _konto(text: str, kopf: str) -> str:
    """Endung des eigenen Kontos - nie eine IBAN, die nur in einer Buchungszeile steht."""
    gueltig = [(a, iban) for a, _e, iban in _ibans(text) if iban_gueltig(iban)]
    im_kopf = [(a, iban) for a, iban in gueltig if a < len(kopf)]
    for funde in (im_kopf, gueltig):
        for a, iban in funde:
            if _EIGENES_KONTO.search(text[max(0, a - 60):a]):
                return endziffern(iban)
    if im_kopf:
        return endziffern(im_kopf[0][1])
    m = _KONTONUMMER.search(kopf)
    return endziffern(m.group(1)) if m else ""


_KARTE = re.compile(
    r"(?<![\dXx*•])(?:(?:[\dXx*•]{4}[ -]?){3}\d{4}|[Xx*•]{2,}[ -]?\d{4})(?!\d)")
_KARTE_BEZEICHNUNG = re.compile(r"karte", re.IGNORECASE)


def _luhn(ziffern: str) -> bool:
    summe = 0
    for i, z in enumerate(reversed(ziffern)):
        n = int(z) * (2 if i % 2 else 1)
        summe += n - 9 if n > 9 else n
    return summe % 10 == 0


def _karte(text: str) -> str:
    """Endung der Kartennummer. Die IBAN einer Kartenabrechnung ist meist das Abrechnungskonto."""
    ibans = [(a, e) for a, e, _iban in _ibans(text)]
    for m in _KARTE.finditer(text):
        if any(a < m.end() and m.start() < e for a, e in ibans):
            continue
        ziffern = re.sub(r"\D", "", m.group(0))
        maskiert = len(ziffern) < 16
        if (maskiert or _luhn(ziffern)) and _KARTE_BEZEICHNUNG.search(text[max(0, m.start() - 60):m.start()]):
            return endziffern(ziffern)
    return ""


# --- Dateinamen --------------------------------------------------------------

_NAME_KARTE = re.compile(r"(?<!\d)\d{4}(?:[ _-]?\d{4}){3}(?!\d)")
_NAME_KONTO = re.compile(r"(?<![A-Za-z])(Konto(?:nummer|nr)?[ _-]*)(\d{5,})(?!\d)", re.IGNORECASE)


def nur_endziffern(name: str, text: Optional[str] = None) -> str:
    """Kuerzt ganze IBANs, Karten- und Kontonummern in einem Dateinamen auf die letzten vier Ziffern.

    Mit ``text`` auch die blosse Kontonummer eines erkannten Auszugs, vor der nicht "Konto" steht.
    """
    name = name or ""
    for anfang, ende, iban in reversed(_ibans(name)):
        name = name[:anfang] + endziffern(iban) + name[ende:]
    name = _NAME_KARTE.sub(
        lambda m: endziffern(m.group(0)) if _luhn(re.sub(r"\D", "", m.group(0))) else m.group(0), name)
    name = _NAME_KONTO.sub(lambda m: m.group(1) + m.group(2)[-4:], name)
    auszug = erkennen(text) if text else None
    if auszug is not None and auszug.konto:
        name = re.sub(rf"(?<!\d)(?!\d{{8}}(?!\d))\d{{3,}}{auszug.konto}(?!\d)", auszug.konto, name)
    return name


def aktiv() -> bool:
    """Ist "Kontoauszüge so benennen" eingeschaltet?"""
    from src.utils.config import get_config
    try:
        return bool(get_config().get(CONFIG_KEY, False))
    except Exception:  # noqa: BLE001 - ohne Konfiguration gilt die Vorgabe
        return False


def dateiname(text: Optional[str], korrespondent: Optional[str]) -> str:
    """Name nach :data:`VORLAGE`, wenn der Schalter an und der Auszug sicher erkannt ist, sonst ``""``."""
    if not aktiv():
        return ""
    auszug = erkennen(text)
    if auszug is None or not auszug.monat or not auszug.konto:
        return ""
    from src.core.filename_placeholders import render_with_values
    return render_with_values(VORLAGE, {
        "monat": auszug.monat, "konto": auszug.konto, "kontakt": str(korrespondent or "").strip()})
