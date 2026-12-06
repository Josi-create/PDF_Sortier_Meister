"""
Fristen aus Dokumenten (Issue #393).

Viele Briefe verlangen bis zu einem Tag etwas: Zahlung bis zum Zahlungsziel,
Einspruch gegen einen Bescheid, Kuendigung bis zu einem Stichtag. Ist der
Schalter in den Einstellungen an (Standard: aus), fragt die normale KI-Analyse
dieses Datum mit ab, das Detail-Panel zeigt das Feld "Frist" (Datum plus kurzer
Text wie "Einspruch bis"), und der Knopf "In den Kalender" erzeugt daraus einen
Termin als ``.ics``-Datei fuer den Standard-Kalender des Rechners.

Dieses Modul kennt nur die Regeln (Schalter, Text saeubern, Termin-Datei
schreiben), keine Oberflaeche. Bewusst nicht dabei: Fristen nach Gesetz
nachrechnen, eigene Erinnerungen des Programms. Mehrere Termine je Dokument
schlaegt der Chat vor (Issue #540, :func:`chat_termin`).

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import hashlib
import re
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

KONFIG_SCHLUESSEL = "fristen_erkennen"  # Schalter in den Einstellungen, Standard aus

# Laenge des kurzen Textes zur Frist ("Einspruch bis"); mehr ist eine Zusammenfassung
TEXT_MAX_ZEICHEN = 60
# Filter im Reiter "Suche": Fristen von heute bis in so vielen Tagen
FILTER_TAGE = 30
# Erinnerung des Termins: am Vortag um 9 Uhr (der Termin ist ganztaegig und beginnt um 0 Uhr)
ERINNERUNG = "-PT15H"

# Regel und Antwortfelder fuer den Prompt der KI-Analyse (nur bei eingeschaltetem Schalter)
PROMPT_REGEL = """9. Frist: Verlangt das Dokument vom Empfänger etwas bis zu einem bestimmten Tag
   (Zahlungsziel, Einspruchs- oder Widerspruchsfrist, Kündigung, Rückmeldung, Abgabe), ist "frist"
   dieser Tag und "frist_text" in zwei bis vier Wörtern, was bis dahin zu tun ist (z.B.
   "Zahlung bis", "Einspruch bis", "Kündigung bis"). Nur ein Tag, der als Datum im Dokument steht:
   nichts ausrechnen (z.B. nicht aus "innerhalb eines Monats"), nichts raten. Bei mehreren Fristen
   die früheste. Nennt das Dokument keinen solchen Tag: beide UNBEKANNT.
"""
PROMPT_FELDER = (
    '\n    "frist": "JJJJ-MM-TT (Tag, bis zu dem der Empfänger etwas tun muss, Regel 9) oder UNBEKANNT",'
    '\n    "frist_text": "was bis dahin zu tun ist, z.B. Zahlung bis, Einspruch bis, oder UNBEKANNT",'
)


def aktiv(config=None) -> bool:
    """Ist die Fristen-Erkennung in den Einstellungen eingeschaltet? (Standard: aus)

    ``config``: die Konfiguration des Aufrufers, sonst die des Programms.
    """
    try:
        if config is None:
            from src.utils.config import get_config
            config = get_config()
        return bool(config.get(KONFIG_SCHLUESSEL, False))
    except Exception:
        return False


def text_saeubern(wert) -> str:
    """Kurzer Text zur Frist: einzeilig, ohne Doppelpunkt am Ende, hoechstens ``TEXT_MAX_ZEICHEN``."""
    text = " ".join(str(wert or "").split()).rstrip(":").strip()
    if len(text) > TEXT_MAX_ZEICHEN:
        text = text[:TEXT_MAX_ZEICHEN].rstrip()
    return text


def als_datum(wert) -> Optional[date]:
    """``JJJJ-MM-TT`` als Datum; None, wenn der Wert kein solcher Tag ist."""
    try:
        return date.fromisoformat(str(wert or "").strip()[:10])
    except ValueError:
        return None


def anzeige(frist, frist_text: str = "") -> str:
    """``"15.12.2026 (Einspruch bis)"`` fuer Trefferliste und Meldungen; leer ohne gueltige Frist."""
    tag = als_datum(frist)
    if tag is None:
        return ""
    text = text_saeubern(frist_text)
    return tag.strftime("%d.%m.%Y") + (f" ({text})" if text else "")


def filter_grenzen(tage: int = FILTER_TAGE, heute: Optional[date] = None) -> tuple[str, str]:
    """Erster und letzter Tag (ISO) fuer "Frist in den naechsten ``tage`` Tagen", heute eingeschlossen."""
    heute = heute or date.today()
    return heute.isoformat(), (heute + timedelta(days=max(0, int(tage)))).isoformat()


# ----------------------------------------------------------------------- Kalendertermin (.ics)

def _ics_text(wert: str) -> str:
    """Text fuer ein iCalendar-Feld maskieren (RFC 5545, 3.3.11)."""
    wert = str(wert or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return wert.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")


def _ics_zeile(zeile: str) -> list[str]:
    """Eine Inhaltszeile auf hoechstens 75 Bytes je Zeile umbrechen (RFC 5545, 3.1)."""
    teile: list[str] = []
    aktuell = ""
    grenze = 75
    for zeichen in zeile:
        if len((aktuell + zeichen).encode("utf-8")) > grenze:
            teile.append(aktuell)
            aktuell = " " + zeichen  # Fortsetzungszeilen beginnen mit einem Leerzeichen
        else:
            aktuell += zeichen
    teile.append(aktuell)
    return teile


def termin_titel(frist_text: str = "", korrespondent: str = "", dateiname: str = "") -> str:
    """Titel des Termins: ``"Einspruch bis: Finanzamt Musterstadt"``; ohne Text ``"Frist: ..."``."""
    from src.i18n import tr

    kopf = text_saeubern(frist_text) or tr("Frist")
    wem = " ".join(str(korrespondent or "").split()) or Path(str(dateiname or "")).stem
    return f"{kopf}: {wem}" if wem else kopf


def chat_termin(datum: str, titel: str, quelle: str, begruendung: str = "", errechnet: str = "") -> dict:
    """Angaben fuer einen Termin aus dem Chat (Issue #540), wie ``DetailPanel.frist_termin``.

    Die Beschreibung nennt, was zu tun ist (Begruendung des Modells), bei einem
    errechneten Tag woraus er folgt, und Name und Ordner des Dokuments, damit man
    vom Termin zum Schreiben findet. ``kennung`` enthaelt den Titel: Zwei Termine
    am selben Tag zum selben Dokument bleiben im Kalender getrennt.
    """
    from src.i18n import tr

    pfad = Path(str(quelle or ""))
    teile = []
    if begruendung:
        teile.append(" ".join(str(begruendung).split()))
    if errechnet:
        teile.append(tr("Errechnet aus: {quelle}").format(quelle=" ".join(str(errechnet).split())))
    teile.append(tr("Dokument: {name}\nOrdner: {ordner}").format(name=pfad.name, ordner=pfad.parent))
    return {
        "frist": str(datum or "")[:10],
        "titel": " ".join(str(titel or "").split()),
        "beschreibung": "\n".join(teile),
        "kennung": f"{pfad.name}|{titel}",
    }


def ics_inhalt(frist, titel: str, beschreibung: str = "", kennung: str = "",
               jetzt: Optional[datetime] = None) -> str:
    """Ein ganztaegiger Termin am Tag der Frist mit Erinnerung am Vortag, als iCalendar-Text.

    ``kennung`` macht den Termin wiedererkennbar: Dieselbe Datei mit derselben Frist
    ergibt dieselbe UID, ein zweites Uebernehmen legt im Kalender also keinen
    zweiten Termin an (soweit das Kalenderprogramm UIDs beachtet).
    Wirft ``ValueError``, wenn ``frist`` kein Tag ``JJJJ-MM-TT`` ist.
    """
    tag = als_datum(frist)
    if tag is None:
        raise ValueError(f"Keine gueltige Frist: {frist!r}")
    jetzt = jetzt or datetime.now(timezone.utc)
    uid = hashlib.blake2b(f"{kennung}|{tag.isoformat()}".encode("utf-8"), digest_size=12).hexdigest()
    titel = " ".join(str(titel or "").split())
    zeilen = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//PDF Sortier Meister//Frist//DE",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{uid}@pdfsortiermeister",
        "DTSTAMP:" + jetzt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        "DTSTART;VALUE=DATE:" + tag.strftime("%Y%m%d"),
        "DTEND;VALUE=DATE:" + (tag + timedelta(days=1)).strftime("%Y%m%d"),
        "SUMMARY:" + _ics_text(titel),
    ]
    if beschreibung:
        zeilen.append("DESCRIPTION:" + _ics_text(beschreibung))
    zeilen += [
        "TRANSP:TRANSPARENT",  # ganztaegiger Merker, blockiert den Tag nicht
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        "DESCRIPTION:" + _ics_text(titel),
        f"TRIGGER:{ERINNERUNG}",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(teil for zeile in zeilen for teil in _ics_zeile(zeile)) + "\r\n"


_DATEINAME_UNERLAUBT = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def ics_dateiname(frist, titel: str) -> str:
    """``"2026-12-31 Vertrag endet.ics"``: Tag und Titel ohne Zeichen, die Windows im Dateinamen verbietet."""
    name = " ".join(_DATEINAME_UNERLAUBT.sub(" ", str(titel or "")).split()).strip(" .")[:80].rstrip(" .")
    return f"{als_datum(frist).isoformat()} {name or 'Frist'}.ics"


def ics_datei(frist, titel: str, beschreibung: str = "", kennung: str = "",
              ordner: Optional[Path] = None) -> Path:
    """Den Termin als ``.ics``-Datei schreiben und ihren Pfad liefern.

    Ohne ``ordner`` liegt sie im Temp-Ordner des Rechners (Unterordner des Programms);
    das Kalenderprogramm uebernimmt den Termin beim Oeffnen, die Datei selbst wird
    danach nicht mehr gebraucht.
    """
    inhalt = ics_inhalt(frist, titel, beschreibung, kennung)
    ordner = Path(ordner) if ordner else Path(tempfile.gettempdir()) / "PDF Sortier Meister" / "Fristen"
    ordner.mkdir(parents=True, exist_ok=True)
    datei = ordner / ics_dateiname(frist, titel)
    datei.write_bytes(inhalt.encode("utf-8"))
    return datei
