"""E-Mails als Datei (.eml und .msg) im Scan-Bereich (Issue #630) - Qt-frei.

Eine aus dem Mailprogramm gezogene ``.eml`` bekommt eine Kachel wie eine
Office-Datei: Das Kachelbild zeigt Absender, Betreff, Datum und den Anfang des
Textes (``erste_zeilen``), die Vorschau rechts eine lesbare Fassung samt Liste
der Anhaenge (``ansicht_pdf``, ueber ``office_convert.umwandeln``).

Gelesen wird mit email und fuer Outlook-Container mit extract-msg. Bevorzugt wird der reine Textteil, HTML wird zu Text
umgewandelt (keine Web-Engine, keine Bilder oder Verweise aus dem Netz).
Die Ansicht listet Anhaenge auf, ohne sie auszufuehren; PDF-Anhaenge lassen
sich unveraendert neben die Mail legen (``pdf_anhaenge_herauslegen``, Issue #642). Grenzen gegen
riesige oder kaputte Dateien: Dateigroesse, Zahl der Teile, Verschachtelung.
Die Originaldatei wird nie veraendert.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path
from typing import Optional

from src.i18n import tr

MAIL_ENDUNGEN = (".eml", ".msg")
MAX_BYTES = 50 * 1024 * 1024   # groessere Mail-Dateien werden nicht gelesen
MAX_TEILE = 500                # MIME-Teile, die hoechstens angesehen werden
MAX_TIEFE = 20                 # Verschachtelung von multipart-Teilen
MAX_TEXT = 200_000             # Zeichen des Mailtextes in der Ansicht
WERKZEUG = "PDF Sortier Meister"


class MailFehler(Exception):
    """Mail-Datei nicht lesbar (Grund im Text, fuer den Nutzer)."""


@dataclass
class Anhang:
    name: str
    typ: str
    groesse: Optional[int]


@dataclass
class Mail:
    von: str = ""
    an: str = ""
    cc: str = ""
    betreff: str = ""
    datum: Optional[datetime] = None
    text: str = ""
    anhaenge: list[Anhang] = field(default_factory=list)
    unvollstaendig: bool = False  # Grenze fuer Teile oder Verschachtelung erreicht


def ist_mail(pfad: Path | str) -> bool:
    return Path(pfad).suffix.lower() in MAIL_ENDUNGEN


def _kopf(msg: EmailMessage, name: str) -> str:
    try:
        wert = msg.get(name)
        return " ".join(str(wert).split()) if wert is not None else ""
    except Exception:  # noqa: BLE001 - kaputte Kopfzeile: leer lassen
        return ""


def _inhalt(teil: EmailMessage) -> str:
    from src.search.extract import _dekodiere

    try:
        inhalt = teil.get_content()
        if isinstance(inhalt, bytes):
            inhalt = _dekodiere(inhalt)
        return str(inhalt)
    except Exception:  # noqa: BLE001 - unbekannter Zeichensatz u. ae.: Bytes selbst dekodieren
        try:
            return _dekodiere(teil.get_payload(decode=True) or b"")
        except Exception:  # noqa: BLE001
            return ""


def _groesse(teil: EmailMessage) -> int:
    try:
        nutzlast = teil.get_payload(decode=True)
        if isinstance(nutzlast, (bytes, bytearray)):
            return len(nutzlast)
        return len(teil.as_bytes())
    except Exception:  # noqa: BLE001
        return 0


def _ist_anhang(teil: EmailMessage) -> bool:
    try:
        if teil.get_content_disposition() == "attachment":
            return True
        return bool(teil.get_filename())
    except Exception:  # noqa: BLE001
        return False


def _durchgehen(msg: EmailMessage, mail: Mail) -> tuple[Optional[EmailMessage], Optional[EmailMessage]]:
    """Teile ohne Rekursion ablaufen; liefert (erster Textteil, erster HTML-Teil), fuellt die Anhaenge."""
    plain = html = None
    stapel = [(msg, 0)]
    gesehen = 0
    while stapel:
        teil, tiefe = stapel.pop()
        gesehen += 1
        if gesehen > MAX_TEILE or tiefe > MAX_TIEFE:
            mail.unvollstaendig = True
            break
        typ = teil.get_content_type()
        if teil.is_multipart() and typ != "message/rfc822":
            try:
                kinder = list(teil.iter_parts())
            except Exception:  # noqa: BLE001
                kinder = []
            stapel.extend((k, tiefe + 1) for k in reversed(kinder))
            continue
        if teil is not msg and (_ist_anhang(teil) or typ == "message/rfc822"):
            name = ""
            try:
                name = str(teil.get_filename() or "")
            except Exception:  # noqa: BLE001
                pass
            if not name and typ == "message/rfc822":
                name = tr("Weitergeleitete Nachricht")
            mail.anhaenge.append(Anhang(name=name or tr("(ohne Namen)"), typ=typ, groesse=_groesse(teil)))
            continue
        if typ == "text/plain" and plain is None:
            plain = teil
        elif typ == "text/html" and html is None:
            html = teil
    return plain, html


def _outlook(pfad: Path) -> Mail:
    from src.search.extract import outlook_daten

    try:
        daten = outlook_daten(str(pfad))
        teile = daten["teile"]
        return Mail(von=daten["von"], an=daten["empfaenger"], cc=daten["cc"],
                    betreff=daten["betreff"], datum=daten["datum"],
                    text=daten["body"].strip()[:MAX_TEXT],
                    anhaenge=[Anhang(name or tr("(ohne Namen)"), typ, None)
                              for name, typ in teile[:MAX_TEILE]],
                    unvollstaendig=len(teile) > MAX_TEILE)
    except Exception as e:
        raise MailFehler(tr("Die Mail-Datei ist beschädigt.")) from e


def lesen(pfad: Path | str) -> Mail:
    """Liest Kopf, Text und Anhangsliste einer EML- oder MSG-Datei.

    Raises:
        MailFehler: Datei fehlt, ist zu gross oder leer
    """
    from src.search.extract import _HtmlZuText, _received_daten, mail_datum

    pfad = Path(pfad)
    try:
        groesse = pfad.stat().st_size
    except OSError as e:
        raise MailFehler(tr("Die Mail-Datei lässt sich nicht lesen: {fehler}").format(fehler=e)) from e
    if groesse > MAX_BYTES:
        raise MailFehler(tr("Die Mail-Datei ist zu groß für die Vorschau (über {mb} MB).").format(
            mb=MAX_BYTES // (1024 * 1024)))
    try:
        if pfad.suffix.lower() == ".msg":
            from src.search.extract import mail_format

            with pfad.open("rb") as stream:
                art = mail_format(stream.read(8192))
            if art == "ole":
                return _outlook(pfad)
            if art != "rfc822":
                raise MailFehler(tr("Die Mail-Datei ist beschädigt."))
        roh = pfad.read_bytes()
    except OSError as e:
        raise MailFehler(tr("Die Mail-Datei lässt sich nicht lesen: {fehler}").format(fehler=e)) from e
    if not roh.strip():
        raise MailFehler(tr("Die Mail-Datei ist leer."))
    try:
        msg = BytesParser(policy=policy.default).parsebytes(roh)
    except Exception as e:  # noqa: BLE001 - der Parser ist nachsichtig; das hier ist wirklich kaputt
        raise MailFehler(tr("Die Mail-Datei ist beschädigt.")) from e

    mail = Mail(von=_kopf(msg, "From"), an=_kopf(msg, "To"), cc=_kopf(msg, "Cc"), betreff=_kopf(msg, "Subject"))
    try:
        mail.datum = mail_datum(_kopf(msg, "Date"), _received_daten(msg))
    except Exception:  # noqa: BLE001
        mail.datum = None
    try:
        plain, html = _durchgehen(msg, mail)
    except RecursionError:
        plain = html = None
        mail.unvollstaendig = True
    if plain is not None:
        text = _inhalt(plain)
    elif html is not None:
        text = _HtmlZuText.wandle(_inhalt(html))
    else:
        text = ""
    mail.text = text.replace("\r\n", "\n").strip()[:MAX_TEXT]
    return mail


def datum_text(datum: Optional[datetime]) -> str:
    if datum is None:
        return ""
    return (datum.astimezone() if datum.tzinfo else datum).strftime("%d.%m.%Y %H:%M")


def _groesse_text(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.1f} MB".replace(".", ",")
    if n >= 1024:
        return f"{max(1, round(n / 1024))} KB"
    return f"{n} B"


def kopfzeilen(mail: Mail) -> list[str]:
    zeilen = [tr("Von: {wert}").format(wert=mail.von or "-"), tr("Betreff: {wert}").format(wert=mail.betreff or "-")]
    if mail.datum:
        zeilen.append(tr("Datum: {wert}").format(wert=datum_text(mail.datum)))
    return zeilen


def erste_zeilen(pfad: Path | str, anzahl: int = 14, breite: int = 60) -> list[str]:
    """Fuer das Kachelbild: Absender, Betreff, Datum, Leerzeile, Anfang des Textes."""
    try:
        mail = lesen(pfad)
    except MailFehler:
        return []
    zeilen = kopfzeilen(mail)
    if mail.anhaenge:
        n = len(mail.anhaenge)
        zeilen.append((tr("📎 {anzahl} Anhang") if n == 1 else tr("📎 {anzahl} Anhänge")).format(anzahl=n))
    zeilen.append("")
    zeilen += [z.strip() for z in mail.text.splitlines() if z.strip()]
    return [z[:breite] for z in zeilen[:anzahl]]


def ansicht_text(mail: Mail) -> str:
    """Lesbare Fassung: Kopf, Anhaenge, Trennlinie, Text."""
    zeilen = kopfzeilen(mail)
    zeilen.insert(1, tr("An: {wert}").format(wert=mail.an or "-"))
    if mail.cc:
        zeilen.insert(2, tr("Kopie: {wert}").format(wert=mail.cc))
    if mail.anhaenge:
        zeilen.append(tr("Anhänge:"))
        for a in mail.anhaenge:
            details = [a.typ, _groesse_text(a.groesse) if a.groesse is not None else ""]
            info = ", ".join(filter(None, details))
            zeilen.append(f"  - {a.name}" + (f" ({info})" if info else ""))
    if mail.unvollstaendig:
        zeilen.append(tr("Hinweis: Die Mail ist sehr verschachtelt; nicht alle Teile werden gezeigt."))
    zeilen.append("-" * 80)
    zeilen.append(mail.text or tr("(kein Text)"))
    return "\n".join(zeilen)


def ansicht_pdf(quelle: Path | str, ziel: Path | str) -> None:
    """Schreibt die lesbare Fassung der Mail als PDF nach ``ziel`` (Quelle bleibt unveraendert).

    Raises:
        MailFehler
    """
    from src.core.office_convert import txt_zeilen, zeilen_in_pdf

    zeilen_in_pdf(txt_zeilen(ansicht_text(lesen(quelle))), Path(ziel))


def pdf_anhaenge(pfad: Path) -> list[tuple[str, bytes]]:
    """PDF-Anhaenge als (Name, Inhalt), gleiche Regel wie in der Suche (Issue #327).

    Raises:
        MailFehler
    """
    from src.search.extract import msg_pdf_anhaenge, pdf_anhaenge_aus_bytes

    try:
        if pfad.stat().st_size > MAX_BYTES:
            raise MailFehler(tr("Die Mail-Datei ist zu groß (über {mb} MB).").format(mb=MAX_BYTES // (1024 * 1024)))
        if pfad.suffix.lower() == ".msg":
            try:
                return msg_pdf_anhaenge(str(pfad))
            except Exception as e:
                raise MailFehler(tr("Die Mail-Datei ist beschädigt.")) from e
        roh = pfad.read_bytes()
    except OSError as e:
        raise MailFehler(tr("Die Mail-Datei lässt sich nicht lesen: {fehler}").format(fehler=e)) from e
    try:
        return pdf_anhaenge_aus_bytes(roh)
    except Exception as e:  # noqa: BLE001 - der Parser ist nachsichtig; das hier ist wirklich kaputt
        raise MailFehler(tr("Die Mail-Datei ist beschädigt.")) from e


def pdf_anhang_anzahl(pfad: Path | str) -> int:
    """Wie viele PDF-Anhaenge die Mail hat (0 auch bei unlesbarer Datei) - fuer Menue und Knopf."""
    try:
        return len(pdf_anhaenge(Path(pfad)))
    except MailFehler:
        return 0


def pdf_anhaenge_herauslegen(pfad: Path | str) -> list[Path]:
    """PDF-Anhaenge der Mail unveraendert in den Ordner der Mail legen (Issue #642).

    Gleiche Namen bekommen " (2)", " (3)" ...; nichts wird ueberschrieben, die
    Mail bleibt unveraendert. Liefert die neuen Dateien (leer: keine PDF-Anhaenge).

    Raises:
        MailFehler: Mail nicht lesbar oder zu gross
        OSError: Ordner nicht beschreibbar
    """
    from src.search.suchindex import anhaenge_ablegen

    pfad = Path(pfad)
    return anhaenge_ablegen(pdf_anhaenge(pfad), pfad.parent)
