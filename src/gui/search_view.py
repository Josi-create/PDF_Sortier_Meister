"""Reiter „Suche“ im Hauptfenster: Volltextsuche im Index der Dokumentensuche (Phase 4).

Links Suchfeld mit Syntaxhilfe, Filter (Typ, Ordner, Zeitraum, Sortierung)
und die Trefferliste mit hervorgehobenen Fundstellen samt Seiten- bzw.
Blattangabe; rechts eine eigene :class:`PdfPreviewWidget`-Instanz, die direkt
auf die Trefferseite springt, bzw. die Textvorschau fuer Office-Dateien,
Markdown und Mails. Unten der Indexstand mit „Jetzt indizieren“.

Alle Datenbankzugriffe laufen in den Threads aus :mod:`src.gui.search_worker`;
die Oberflaeche blockiert nie. Ergebnisse veralteter Abfragen (schnelles
Weitertippen) werden ueber eine Generation verworfen.

GPL-3.0-or-later - Copyright (c) 2026
"""

from __future__ import annotations

import os
from datetime import datetime
from html import escape
from pathlib import Path

from PyQt6 import sip
from PyQt6.QtCore import QDate, QEvent, QPoint, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from src.core import fristen
from src.core.office_convert import ist_sortierbar
from src.gui import farben
from src.gui.farben import css, farbe, stil
from src.gui.pdf_preview_widget import PdfPreviewWidget
from src.gui.umbruch_layout import UmbruchLayout
from src.gui.search_worker import DokumentLaden, StatusAbfrage, SuchAbfrage
from src.gui.treffer_verschieben import treffer_verschieben
from src.gui.zeitraum_feld import ZeitraumFeld
from src.search.ausgabe import datum as datum_text
from src.gui.pfad_aktionen import im_dateimanager_zeigen
from src.search.suchindex import Suchindex, anhaenge_ablegen
from src.utils.netzpfad import erreichbar, existiert, ist_ordner
from src.utils.platform_paths import adresse_oeffnen, file_manager_name, open_with_default_app
from src.i18n import tr

TYPEN = (("", tr("Alle")), ("pdf", "PDF"), ("office", tr("Office")), ("md", tr("Markdown")), ("mail", tr("Mail")))
SORTIERUNGEN = (("relevanz", tr("Relevanz")), ("neu", tr("Neueste zuerst")), ("alt", tr("Älteste zuerst")),
                ("namensdatum_neu", tr("Datum im Namen: neueste zuerst")),  # Issue #352
                ("namensdatum_alt", tr("Datum im Namen: älteste zuerst")))
STATUS_MARKEN = {
    "ocr_ausstehend": tr("OCR ausstehend"), "ocr_teilweise": tr("OCR teilweise"), "fehler": tr("Fehler"),
    "cloud": tr("nur in der Cloud"), "zu_gross": tr("zu groß"), "verschluesselt": tr("verschlüsselt"), "leer": tr("ohne Text"),
    "ausstehend": tr("noch nicht gelesen"),
}
METADATEN_FILTER = ("steuerjahr", "kategorie", "korrespondent", "schlagwort", "standort")
TYP_NAMEN = {"pdf": "PDF", "office": tr("Office"), "md": tr("Markdown"), "mail": tr("Mails")}
TABELLEN_FORMATE = ("xlsx", "xlsm", "xls")

SEITENGROESSE = 50            # Treffer je Ladevorgang („Weitere Treffer laden“)
TIPP_VERZOEGERUNG_MS = 500    # Suche beim Tippen erst nach dieser Pause
GESPEICHERTE_SUCHEN = "gespeicherte_suchen"  # Schluessel in der Konfiguration (Issue #281)
MIN_ZEICHEN_TIPPEN = 3        # kuerzere Eingaben nur mit Enter suchen
STATUS_INTERVALL_MS = 15_000  # Indexstand waehrend eines Laufs auffrischen
UHR_INTERVALL_MS = 1000       # Stoppuhr eines laufenden Indexlaufs (Issue #262)
MELDUNG_MS = 6000
WEB_PRUEFEN_MS = 6000         # nach dem Start der Browser-Oberflaeche pruefen, ob sie antwortet

_MARK_AUF = '<span style="background-color:$treffer_flaeche; color:$treffer_text;"><b>'
_MARK_ZU = "</b></span>"

HILFE_HTML = (
    tr("<b>So wird gesucht</b><ul>"
    "<li>Mehrere Wörter: alle müssen vorkommen – <code>Rechnung Telekom</code></li>"
    "<li>Genaue Wortfolge: <code>\"Betrag in Höhe von\"</code></li>"
    "<li>Oder / Nicht: <code>Mietvertrag ODER Pachtvertrag</code>, <code>Rechnung NICHT Mahnung</code></li>"
    "<li>Wortanfang: <code>Rechnung*</code> findet Rechnungen, Rechnungsnummer …</li>"
    "<li>Nähe: <code>NEAR(Kündigung Frist, 10)</code> – höchstens 10 Wörter auseinander</li>"
    "<li>Umlaute sind egal: <code>Muller</code> findet auch <code>Müller</code></li>"
    "<li>Auch Dateinamen, Ordner und Mail-Betreffs werden durchsucht.</li>"
    "</ul>")
    # Issue #442
    + tr("<p><b>Felder im Suchtext</b> grenzen ein: <code>Heizkosten steuerjahr:2025 kategorie:Nebenkosten</code>"
    "<br>Es gibt <code>steuerjahr:</code>, <code>kategorie:</code>, <code>korrespondent:</code>, "
    "<code>schlagwort:</code>, <code>typ:</code> (pdf, mail, office, md), <code>jahr:2024</code> und "
    "<code>datum:2024-03</code>. Zwei Wörter in Anführungszeichen: "
    "<code>korrespondent:\"Stadtwerke Musterstadt\"</code></p>")
)


# --------------------------------------------------------------------------- Darstellungshelfer (Qt-frei, testbar)

# Issue #351: Woerter, mit denen eine Frage an den Chat meist anfaengt (Deutsch und Englisch)
_FRAGEWOERTER = frozenset((
    "wie", "was", "wer", "wem", "wen", "wessen", "wann", "wo", "warum", "wieso", "weshalb", "weswegen",
    "welche", "welcher", "welches", "welchen", "welchem", "wieviel", "wieviele", "woher", "wohin",
    "wozu", "womit", "wofür", "worüber", "worauf", "wovon", "habe", "hab", "hat", "haben", "hatte",
    "bin", "ist", "sind", "war", "waren", "gibt", "gab", "kann", "können", "muss", "müssen", "soll",
    "sollte", "darf", "brauche", "fasse",
    "how", "what", "who", "whom", "whose", "when", "where", "why", "which", "do", "does", "did",
    "is", "are", "was", "were", "can", "could", "should", "have", "has", "summarize",
))
_SUCHSYNTAX = ('"', "*", "NEAR(", " ODER ", " NICHT ", " OR ", " NOT ", " AND ", " UND ")


# Issue #384: Zeichen in der Trefferliste fuer Mails mit PDF-Anhang
PDF_ANHANG_SYMBOL = "📎" + chr(0xA0) + "PDF"   # geschuetztes Leerzeichen: bricht nicht um


def sieht_nach_frage_aus(text: str) -> bool:
    """Sieht der Suchtext nach einer Frage an den Chat aus statt nach Suchwoertern (Issue #351)?

    Ja bei mindestens zwei Woertern mit Fragezeichen am Ende oder bei einem ganzen Satz
    (mindestens vier Woerter), der mit einem Fragewort anfaengt. Suchsyntax (Anfuehrungszeichen,
    ``*``, ``NEAR(``, ODER/NICHT) spricht fuer eine gewollte Volltextsuche.
    """
    t = " ".join((text or "").split())
    woerter = t.split(" ") if t else []
    if len(woerter) < 2 or any(z in f" {t} " for z in _SUCHSYNTAX):
        return False
    if t.endswith("?"):
        return True
    return len(woerter) >= 4 and woerter[0].lower().strip(",.:;!") in _FRAGEWOERTER


def markiert_html(text: str, zeilen: bool = False) -> str:
    """Fundstellen-Marker (``\\x02``/``\\x03``) in HTML-Hervorhebung umwandeln, alles andere maskieren.

    Ohne ``zeilen`` wird Leerraum geglaettet (Ausschnitte in der Liste), mit
    ``zeilen`` bleiben Zeilenumbrueche erhalten (Textvorschau).
    """
    t = text or ""
    if not zeilen:
        t = " ".join(t.split())
    return escape(t).replace("\x02", css(_MARK_AUF)).replace("\x03", _MARK_ZU)


def zahl(n) -> str:
    """1234567 -> „1.234.567“."""
    return f"{int(n or 0):,}".replace(",", ".")


def groesse_text(b) -> str:
    if b is None:
        return ""
    b = int(b)
    if b < 1024:
        return f"{b} B"
    if b < 1024 ** 2:
        return f"{b / 1024:.0f} KB"
    if b < 1024 ** 3:
        return f"{b / 1024 ** 2:.1f} MB"
    return f"{b / 1024 ** 3:.2f} GB"


def ist_tabelle(d: dict) -> bool:
    return (d.get("format") or "") in TABELLEN_FORMATE


def titel_von(d: dict) -> str:
    if d.get("typ") == "mail":
        return d.get("mail_betreff") or d.get("name") or ""
    return d.get("name") or ""


def typ_kuerzel(d: dict) -> str:
    if d.get("typ") == "office":
        return (d.get("format") or "office").upper()
    return (d.get("typ") or "").upper()


def meta_zeile(d: dict) -> str:
    """Datum, Seiten/Blaetter, Groesse, OCR bzw. bei Mails Datum, Absender, Anhaenge."""
    if d.get("typ") == "mail":
        teile = [datum_text(d.get("datum")), tr("Von: {0}").format(d.get('mail_von') or '?')]
        if d.get("mail_anhaenge"):
            teile.append(tr("Anhänge: {mail_anhaenge}").format(mail_anhaenge=d['mail_anhaenge']))
    else:
        teile = [datum_text(d.get("datum"))]
        if d.get("seiten"):
            n = int(d["seiten"])
            if ist_tabelle(d):
                teile.append(f"{n} {'Blatt' if n == 1 else 'Blätter'}")
            else:
                teile.append(f"{n} S.")
        if d.get("groesse") is not None:
            teile.append(groesse_text(d["groesse"]))
        if d.get("ocr_seiten"):
            teile.append(tr("{ocr_seiten} S. per OCR").format(ocr_seiten=d['ocr_seiten']))
    return " · ".join(t for t in teile if t)


def anhang_namen(d: dict) -> list[str]:
    """Namen der Anhaenge einer Mail, wie sie im Index stehen (Spalte ``mail_anhaenge``, mit " | " getrennt)."""
    if d.get("typ") != "mail":
        return []
    return [n.strip() for n in str(d.get("mail_anhaenge") or "").split(" | ") if n.strip()]


def anhang_zeile(d: dict) -> str:
    """Zeile unter der Mail (Issue #384): Anzahl und Namen der Anhaenge, leer ohne Anhang."""
    namen = anhang_namen(d)
    if not namen:
        return ""
    if len(namen) == 1:
        return tr("1 Anhang: {name}").format(name=namen[0])
    return tr("{anzahl} Anhänge: {namen}").format(anzahl=len(namen), namen=", ".join(namen))


def metadaten_zeile(d: dict) -> str:
    """PDFSM-Metadaten eines Treffers: Korrespondent · Kategorie · Steuerjahr · Betrag · Buchungsdatum."""
    teile = [d.get("korrespondent"), d.get("kategorie")]
    if d.get("steuerjahr"):
        teile.append(tr("Steuerjahr {steuerjahr}").format(steuerjahr=d['steuerjahr']))
    if d.get("betrag") is not None and d.get("betrag") != "":
        try:
            teile.append(f"{float(d['betrag']):,.2f} €".replace(",", "X").replace(".", ",").replace("X", "."))
        except (TypeError, ValueError):
            teile.append(str(d["betrag"]))
    if d.get("buchungsdatum"):
        teile.append(str(d["buchungsdatum"]))
    frist = fristen.anzeige(d.get("frist"), d.get("frist_text") or "")
    if frist:  # Issue #393
        teile.append(tr("Frist {frist}").format(frist=frist))
    termin = fristen.anzeige(d.get("wiedervorlage"), d.get("wiedervorlage_notiz") or "")
    if termin:
        teile.append(tr("Wiedervorlage {termin}").format(termin=termin))
    if d.get("standort"):  # Issue #593: wo das Papier-Original liegt
        teile.append(tr("Original: {standort}").format(standort=d["standort"]))
    return " · ".join(str(x) for x in teile if x)


def stellen_beschriftung(d: dict, seite) -> str:
    if d.get("typ") == "pdf":
        return tr("S. {0}").format(seite)
    if ist_tabelle(d):
        return tr("Blatt {seite}").format(seite=seite)
    return ""


def _zeitpunkt(text) -> datetime | None:
    try:
        return datetime.fromisoformat(str(text))
    except ValueError:
        return None


def stoppuhr_text(sekunden: float) -> str:
    """Laufzeit als Stoppuhr: 252 -> „4:12“, 3852 -> „1:04:12“."""
    s = max(0, int(sekunden))
    if s < 3600:
        return f"{s // 60}:{s % 60:02d}"
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def dauer_text(sekunden: float) -> str:
    """Dauer eines abgeschlossenen Laufs in Worten: „42 s“, „38 min“, „2 h 05 min“."""
    s = max(0, int(sekunden))
    if s < 60:
        return tr("{0} s").format(s)
    minuten = round(s / 60)
    if minuten < 60:
        return tr("{0} min").format(minuten)
    return tr("{0} h {1} min").format(minuten // 60, f"{minuten % 60:02d}")


def lauf_dauer(lauf: dict) -> int | None:
    """Dauer eines beendeten Laufs in Sekunden (aus der Statistik, sonst Ende minus Beginn)."""
    statistik = lauf.get("statistik")
    if isinstance(statistik, dict) and isinstance(statistik.get("dauer_s"), (int, float)):
        return int(statistik["dauer_s"])
    beginn, ende = _zeitpunkt(lauf.get("beginn")), _zeitpunkt(lauf.get("ende"))
    if beginn is None or ende is None:
        return None
    return max(0, int((ende - beginn).total_seconds()))


def _lauf_art(lauf: dict) -> str:
    statistik = lauf.get("statistik")
    return str(statistik.get("art") or "") if isinstance(statistik, dict) else ""


def _lauf_aktiv_text(st: dict, jetzt: datetime | None, start: datetime | None) -> str:
    """„Indexlauf aktiv – Laufzeit 4:12 (letzter Lauf: 38 min): Phase – Zähler“ (Issue #262)."""
    laeufe = [lauf for lauf in st.get("laeufe") or [] if isinstance(lauf, dict)]
    aktuell = laeufe[0] if laeufe and laeufe[0].get("status") == "laeuft" else None
    if aktuell is not None:
        # Der Lauf steht schon in der Datenbank: sein Beginn gilt (auch fuer Laeufe des Zeitplans)
        start = _zeitpunkt(aktuell.get("beginn")) or start
    text = tr("Indexlauf aktiv")
    if jetzt is not None and start is not None:
        text += " – " + tr("Laufzeit {0}").format(stoppuhr_text((jetzt - start).total_seconds()))
    # Vergleichswert: der letzte fertige Lauf gleicher Art; Laeufe aus aelteren Versionen kennen ihre Art nicht
    art = _lauf_art(aktuell) if aktuell is not None else ""
    fertige = [lauf for lauf in laeufe if lauf.get("status") == "fertig" and lauf_dauer(lauf) is not None]
    gleiche = [lauf for lauf in fertige if art and _lauf_art(lauf) == art]
    vergleich = gleiche or [lauf for lauf in fertige if not art or not _lauf_art(lauf)]
    if vergleich:
        dauer = dauer_text(lauf_dauer(vergleich[0]))
        if gleiche and art == "voll":
            text += " " + tr("(letzter kompletter Lauf: {0})").format(dauer)
        else:
            text += " " + tr("(letzter Lauf: {0})").format(dauer)
    if st.get("fortschritt"):
        text += f": {st['fortschritt']}"
    return text


def status_zeile(st: dict, jetzt: datetime | None = None, start: datetime | None = None) -> str:
    """Indexstand in einem Satz fuer die Statusleiste des Reiters.

    ``jetzt`` schaltet die Stoppuhr eines laufenden Laufs ein; ``start`` ist der
    Ersatz-Beginn (Klick auf den Knopf), solange der Lauf noch nicht in der Datenbank steht.
    """
    if st.get("fehler"):
        return tr("Indexstand nicht lesbar: {fehler}").format(fehler=st['fehler'])
    if not st.get("vorhanden"):
        if st.get("laeuft"):
            return _lauf_aktiv_text(st, jetzt, start)
        return (tr("Noch kein Index vorhanden – „Jetzt indizieren“ liest die Vorrang-Ordner ein, "
                "„Kompletten Lauf starten“ alle Ordner."))
    pro_typ = dict(st.get("pro_typ") or {})
    reihenfolge = [k for k in TYP_NAMEN if k in pro_typ] + [k for k in pro_typ if k not in TYP_NAMEN]
    detail = ", ".join(f"{TYP_NAMEN.get(k, k)} {zahl(pro_typ[k])}" for k in reihenfolge if pro_typ[k])
    teile = [tr("{0} Dokumente{1}").format(zahl(st.get('dokumente')), f' ({detail})' if detail else '')]
    if st.get("ocr_ausstehend_seiten"):
        teile.append(tr("OCR ausstehend: {0} Seiten").format(zahl(st['ocr_ausstehend_seiten'])))
    if st.get("ocr_grund"):
        teile.append(tr("Texterkennung aus ({ocr_grund})").format(ocr_grund=st['ocr_grund']))
    geschrieben = (st.get("textebene") or {}).get("geschrieben")
    if geschrieben:
        teile.append(tr("Textebene in {0} PDFs").format(zahl(geschrieben)))
    if st.get("laeuft"):
        teile.append(_lauf_aktiv_text(st, jetzt, start))
    elif st.get("laeufe"):
        lauf = st["laeufe"][0]
        stand = lauf.get('status') or '?'
        dauer = lauf_dauer(lauf)
        if dauer is not None:
            stand = tr("{0}, Dauer {1}").format(stand, dauer_text(dauer))
        teile.append(tr("Letzter Lauf: {0} ({1})").format(lauf.get('beginn') or '?', stand))
    return " · ".join(teile)


def fehlt_meldung(pfad) -> str:
    """Warum sich eine Datei nicht oeffnen laesst: geloescht oder Netzlaufwerk nicht erreichbar (#488)."""
    if pfad and not erreichbar(pfad):
        return tr("Das Netzlaufwerk ist gerade nicht erreichbar.")
    return tr("Die Datei existiert nicht mehr.")


def dokument_html(d: dict, seiten: list[dict]) -> str:
    """Textvorschau eines Dokuments: Kopf, dann je Seite/Blatt der Text mit Fundstellen.

    Vor der ersten Seite mit Treffern steht der Anker ``treffer`` (zum Hinscrollen).
    """
    kopf = [f"<h3 style='margin:0 0 4px 0'>{escape(titel_von(d))}</h3>"]
    if d.get("typ") == "mail":
        zeilen = [tr("Von: {0}").format(escape(d.get('mail_von') or '')), tr("An: {0}").format(escape(d.get('mail_an') or '')),
                  tr("Datum: {0}").format(escape(datum_text(d.get('datum')) if d.get('datum') else str(d.get('mail_datum') or '')))]
        if d.get("mail_anhaenge"):
            zeilen.append(tr("Anhänge: {0}").format(escape(str(d['mail_anhaenge']))))
        kopf.append(css("<p style='color:$grau_66; margin:0'>") + "<br>".join(zeilen) + "</p>")
    else:
        kopf.append(f"<p style='color:{farbe('grau_66')}; margin:0'>{escape(meta_zeile(d))} · "
                    f"Status: {escape(d.get('textstatus') or '')}</p>")
        if d.get("datei") and not existiert(d["datei"]):
            if not erreichbar(d["datei"]):  # Issue #488: Freigabe antwortet nicht
                kopf.append(css(tr("<p style='color:$rost_text'>Das Netzlaufwerk ist gerade nicht erreichbar – "
                            "hier der im Index gespeicherte Text.</p>")))
            else:
                kopf.append(css(tr("<p style='color:$rost_text'>Die Datei existiert nicht mehr – "
                            "hier der im Index gespeicherte Text.</p>")))
    teile = []
    anker_gesetzt = False
    for s in seiten:
        ueberschrift = ""
        if d.get("typ") == "pdf":
            ueberschrift = tr("Seite {0}{1}").format(s.get('seite'), ' · OCR' if s.get('quelle') == 'ocr' else '')
        elif ist_tabelle(d):
            ueberschrift = tr("Blatt {0}").format(s.get('seite'))
        anker = ""
        if s.get("treffer") and not anker_gesetzt:
            anker, anker_gesetzt = '<a name="treffer"></a>', True
        text = markiert_html(s.get("text") or "", zeilen=True) or tr("<i>(kein Text)</i>")
        if ueberschrift:
            teile.append(f"<h4 style='margin:10px 0 2px 0'>{anker}{escape(ueberschrift)}</h4>")
        else:
            teile.append(anker)
        teile.append(f"<p style='white-space:pre-wrap; margin:0'>{text}</p>")
    if not seiten:
        teile.append(css(tr("<p style='color:$grau_88'>Kein Text vorhanden.</p>")))
    return "".join(kopf) + "<hr>" + "".join(teile)


# --------------------------------------------------------------------------- Trefferkarte

class TrefferKarte(QFrame):
    """Ein Treffer in der Liste: Kopf (Typ, Titel, Marken), Metazeile, Pfad, Fundstellen.

    Signale: ``angeklickt(karte)``, ``doppelklick(karte)``,
    ``mehrfach_geklickt(karte, bereich)`` (Strg-Klick, mit Umschalt ``bereich`` = True; Issue #602),
    ``seite_angeklickt(karte, seite)`` (Link „S. 3“ / „Blatt 2“ einer Fundstelle),
    ``kontextmenue(karte, globale_position)``.
    """

    angeklickt = pyqtSignal(object)
    mehrfach_geklickt = pyqtSignal(object, bool)
    doppelklick = pyqtSignal(object)
    seite_angeklickt = pyqtSignal(object, int)
    kontextmenue = pyqtSignal(object, QPoint)

    _STIL = "QFrame#trefferKarte {{ background: palette(base); border: {rand}; border-radius: 6px; }}"

    def __init__(self, dok: dict, parent=None) -> None:
        super().__init__(parent)
        self.dok = dok
        self.setObjectName("trefferKarte")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menue_angefordert)
        self.stellen_labels: list[QLabel] = []
        self._bauen()
        self.set_ausgewaehlt(False)

    def _label(self, html: str, stil: str = "", links: bool = False) -> QLabel:
        lbl = QLabel(html, self)
        lbl.setWordWrap(True)
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)  # Rechtsklick geht an die Karte
        lbl.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse if links
                                    else Qt.TextInteractionFlag.NoTextInteraction)
        if stil:
            farben.stil(lbl, stil)
        return lbl

    def _bauen(self) -> None:
        d = self.dok
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(3)

        marken = []
        marke = STATUS_MARKEN.get(d.get("textstatus") or "")
        if marke:
            marken.append(marke)
        if d.get("im_namen"):
            marken.append(tr("Treffer im Namen"))
        if d.get("im_metadaten"):
            marken.append(tr("Treffer in Metadaten"))
        # Issue #384: Mail mit PDF-Anhang sofort erkennbar (steht im Index, kein Blick in die Mail)
        self.hat_pdf_anhang = Suchindex.hat_pdf_anhaenge(d)
        symbol = (f'&nbsp; <span style="color:{farbe("rost_text")}; font-weight:bold;">{PDF_ANHANG_SYMBOL}</span>'
                  if self.hat_pdf_anhang else "")
        kopf = (f'<span style="color:{farbe("blau_kraeftig")}; font-weight:bold;">{escape(typ_kuerzel(d))}</span>{symbol}&nbsp; '
                f"<b>{escape(titel_von(d))}</b>"
                + "".join(f'&nbsp; <span style="color:{farbe("rost_text")};">[{escape(m)}]</span>' for m in marken))
        self.kopf_label = self._label(kopf)
        if self.hat_pdf_anhang:
            self.kopf_label.setToolTip(tr("Diese Mail hat einen PDF-Anhang"))
        lay.addWidget(self.kopf_label)

        self.meta_label = self._label(escape(meta_zeile(d)), "color: $grau_66; font-size: 11px;")
        lay.addWidget(self.meta_label)
        self.metadaten_label = None
        if metadaten_zeile(d):
            self.metadaten_label = self._label(escape(metadaten_zeile(d)), "color: $gruen_text_suche; font-size: 11px;")
            lay.addWidget(self.metadaten_label)
        # Issue #298: eigene Notiz zum Dokument (eine Zeile, Umbrueche als Leerzeichen)
        self.notiz_label = None
        notiz = " ".join(str(d.get("notiz") or "").split())
        if notiz:
            self.notiz_label = self._label(escape(tr("Notiz: {notiz}").format(notiz=notiz)),
                                           "color: $grau_66; font-size: 11px; font-style: italic;")
            lay.addWidget(self.notiz_label)

        pfad = d.get("ordner") if d.get("typ") == "mail" and d.get("format") == "mbox" else d.get("pfad")
        self.pfad_label = self._label(escape(pfad or ""), "color: $grau_88; font-size: 11px;")
        lay.addWidget(self.pfad_label)

        for s in d.get("stellen") or []:
            beschriftung = stellen_beschriftung(d, s.get("seite"))
            link = (f'<a href="seite:{s.get("seite")}" style="color:{farbe("blau_kraeftig")}; text-decoration:none;">'
                    f"{escape(beschriftung)}</a>&nbsp; ") if beschriftung else ""
            lbl = self._label(link + markiert_html(s.get("text") or ""), links=bool(link))
            lbl.linkActivated.connect(self._link_aktiviert)
            lay.addWidget(lbl)
            self.stellen_labels.append(lbl)

        if d.get("im_namen") and not d.get("stellen"):
            lay.addWidget(self._label(tr("(Treffer im Datei-/Ordnernamen)"), "color: $grau_88; font-size: 11px;"))
        if (d.get("treffer_seiten") or 0) > len(d.get("stellen") or []):
            lay.addWidget(self._label(tr("… insgesamt {treffer_seiten} Seiten mit Treffern").format(treffer_seiten=d['treffer_seiten']),
                                      "color: $grau_88; font-size: 11px;"))

    def set_ausgewaehlt(self, an: bool) -> None:
        self._ausgewaehlt = an
        stil(self, self._STIL.format(rand="2px solid $blau_kraeftig" if an else "1px solid palette(mid)"))

    def ist_ausgewaehlt(self) -> bool:
        return self._ausgewaehlt

    def _link_aktiviert(self, href: str) -> None:
        if href.startswith("seite:"):
            try:
                self.seite_angeklickt.emit(self, int(href[6:]))
            except ValueError:
                pass

    def _menue_angefordert(self, pos: QPoint) -> None:
        self.kontextmenue.emit(self, self.mapToGlobal(pos))

    def mousePressEvent(self, event):  # noqa: N802 (Qt-API)
        if event.button() == Qt.MouseButton.LeftButton:
            tasten = event.modifiers()
            if tasten & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier):
                self.mehrfach_geklickt.emit(self, bool(tasten & Qt.KeyboardModifier.ShiftModifier))
            else:
                self.angeklickt.emit(self)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):  # noqa: N802 (Qt-API)
        if event.button() == Qt.MouseButton.LeftButton:
            self.doppelklick.emit(self)
        super().mouseDoubleClickEvent(event)


# --------------------------------------------------------------------------- Ansicht

class SearchView(QWidget):
    """Inhalt des Reiters „Suche“.

    Signale:
        open_pdf_requested(Path): PDF so oeffnen, wie es eingestellt ist (Hauptfenster)
        open_pdf_external_requested(Path): „Extern öffnen“ aus der Vorschau
        im_ordner_anzeigen_requested(Path): „Im Ordner anzeigen“ (Ordner in „PDFs“, Datei auswaehlen)
        einrichten_requested: Knopf „Einrichten…“ im Hinweis (Einstellungen > Suche)
        suche_fertig(dict): Ergebnis der angezeigten Abfrage (auch fuer Tests)
        status_aktualisiert(dict): Indexstand ist da
        vorschau_fertig(int): Textvorschau fuer dieses Dokument steht
        chat_requested(str, bool): in den Chat wechseln mit diesem Text; True = gleich fragen (#351)
        feld_fuer_alle_requested(list): „Feld für alle setzen …“ fuer die markierten Dateien (#602)
    """

    open_pdf_requested = pyqtSignal(Path)
    open_pdf_external_requested = pyqtSignal(Path)
    im_ordner_anzeigen_requested = pyqtSignal(Path)
    einrichten_requested = pyqtSignal()
    suche_fertig = pyqtSignal(object)
    treffer_verschoben = pyqtSignal(list)
    status_aktualisiert = pyqtSignal(object)
    vorschau_fertig = pyqtSignal(int)
    chat_requested = pyqtSignal(str, bool)  # Issue #351: (Text, sofort fragen)
    feld_fuer_alle_requested = pyqtSignal(list)  # Issue #602: Pfade der markierten Treffer

    def __init__(self, config, parent=None) -> None:
        """``config``: die :class:`~src.utils.config.Config` (liefert ``get_search_config()``)."""
        super().__init__(parent)
        self.config = config
        self.konfig = None
        self.index: Suchindex | None = None
        self.seitengroesse = SEITENGROESSE
        self.status: dict = {}
        self.angezeigte_abfrage = ""
        self.verworfene_ergebnisse = 0  # Ergebnisse veralteter Generationen (Tests)

        self._generation = 0            # Suchabfragen
        self._vorschau_generation = 0   # Dokument laden
        self._abfragen: dict[int, tuple[str, int]] = {}  # Generation -> (Text, Start)
        self._threads: list[QThread] = []
        self._karten: list[TrefferKarte] = []
        self._aktuelle: TrefferKarte | None = None
        self._markiert: list[TrefferKarte] = []  # Issue #602: weitere markierte Karten (Strg/Umschalt)
        self._letzte_id: int | None = None
        self._ergebnis: dict | None = None
        self._start = 0
        self._pdf_pfad: Path | None = None
        self._pending_seite: int | None = None
        self._status_laeuft = False
        self._lauf_geklickt: datetime | None = None   # Start per Knopf, bis der Lauf in der Datenbank steht
        self._uhr_text = ""                           # zuletzt von der Stoppuhr gesetzter Text

        self._tipp_timer = QTimer(self)
        self._tipp_timer.setSingleShot(True)
        self._tipp_timer.setInterval(TIPP_VERZOEGERUNG_MS)
        self._tipp_timer.timeout.connect(self._suche_starten)
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(STATUS_INTERVALL_MS)
        self._status_timer.timeout.connect(self.refresh_status)
        self._meldung_timer = QTimer(self)
        self._meldung_timer.setSingleShot(True)
        self._meldung_timer.setInterval(MELDUNG_MS)
        self._meldung_timer.timeout.connect(lambda: self.meldung_label.setVisible(False))
        self._nachlauf_timer = QTimer(self)  # Indexstand kurz nach dem Start eines Laufs
        self._nachlauf_timer.setSingleShot(True)
        self._nachlauf_timer.setInterval(2000)
        self._nachlauf_timer.timeout.connect(self.refresh_status)
        self._uhr_timer = QTimer(self)       # Stoppuhr: die Laufzeit zaehlt sichtbar weiter
        self._uhr_timer.setInterval(UHR_INTERVALL_MS)
        self._uhr_timer.timeout.connect(self._uhr_tick)

        self._ui_bauen()
        self.refresh_settings()
        farben.melder.geaendert.connect(self._farbschema_geaendert)

    def _farbschema_geaendert(self) -> None:
        """Trefferkarten tragen ihre Farben im Text: nach einem Wechsel des Farbschemas neu aufbauen."""
        if self._karten:
            self._suche_starten()

    # ------------------------------------------------------------------ Aufbau

    def _ui_bauen(self) -> None:
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(6, 6, 6, 6)
        aussen.setSpacing(6)

        # Hinweis, solange die Suche nicht eingerichtet ist
        self.hinweis = QFrame()
        self.hinweis.setObjectName("suchHinweis")
        stil(self.hinweis, "QFrame#suchHinweis { background: $hinweis_flaeche; border: 1px solid $hinweis_rand; "
                                   "border-radius: 6px; }")
        h = QHBoxLayout(self.hinweis)
        h.setContentsMargins(12, 8, 12, 8)
        self.hinweis_label = QLabel(
            tr("Die Dokumentensuche ist noch nicht eingerichtet. Sie durchsucht PDFs (auch gescannte), "
            "Office-Dateien, Markdown und Mails auf diesem Rechner – alles bleibt lokal.")
        )
        self.hinweis_label.setWordWrap(True)
        h.addWidget(self.hinweis_label, 1)
        self.einrichten_button = QPushButton(tr("Einrichten…"))
        self.einrichten_button.setToolTip(tr("Einstellungen > Suche öffnen"))
        self.einrichten_button.clicked.connect(self.einrichten_requested)
        h.addWidget(self.einrichten_button)
        aussen.addWidget(self.hinweis)

        # Suchbereich: links Suche und Treffer, rechts Vorschau
        self.suchbereich = QSplitter(Qt.Orientation.Horizontal)
        self.suchbereich.addWidget(self._links_bauen())
        self.suchbereich.addWidget(self._rechts_bauen())
        self.suchbereich.setStretchFactor(0, 4)
        self.suchbereich.setStretchFactor(1, 5)
        self.suchbereich.setSizes([460, 560])
        aussen.addWidget(self.suchbereich, 1)

        # Statuszeile: Indexstand und Laeufe
        status = QHBoxLayout()
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        stil(self.status_label, "color: $grau_66; font-size: 11px;")
        status.addWidget(self.status_label, 1)
        self.refresh_button = QToolButton()
        self.refresh_button.setText("↻")
        self.refresh_button.setToolTip(tr("Indexstand aktualisieren"))
        self.refresh_button.setAutoRaise(True)
        self.refresh_button.clicked.connect(self.refresh_status)
        status.addWidget(self.refresh_button)
        self.index_button = QPushButton(tr("Jetzt indizieren"))
        self.index_button.setToolTip(tr("Vorrang-Ordner (z. B. frisch gescannte PDFs) sofort einlesen – "
                                     "läuft im Hintergrund"))
        self.index_button.clicked.connect(lambda: self._lauf_starten(True))
        status.addWidget(self.index_button)
        self.index_all_button = QPushButton(tr("Kompletten Lauf starten"))
        self.index_all_button.setToolTip(tr("Alle eingerichteten Ordner, Laufwerke und Postfächer einlesen – "
                                         "läuft im Hintergrund"))
        self.index_all_button.clicked.connect(lambda: self._lauf_starten(False))
        status.addWidget(self.index_all_button)
        self._start_tipps = {b: b.toolTip() for b in (self.index_button, self.index_all_button)}
        self.web_button = QPushButton(tr("Im Browser öffnen"))
        self.web_button.setToolTip(tr("Browser-Oberfläche der Suche öffnen (nur auf diesem Rechner erreichbar); "
                                   "läuft sie noch nicht, wird sie gestartet"))
        self.web_button.clicked.connect(self._web_oeffnen)
        self.web_button.setVisible(False)
        status.addWidget(self.web_button)
        self.anhalten_button = QPushButton(tr("Anhalten"))
        self.anhalten_button.setToolTip(tr("Den laufenden Indexlauf anhalten – laufende Aufträge werden noch "
                                        "fertig, der nächste Lauf setzt fort"))
        self.anhalten_button.clicked.connect(self._lauf_anhalten)
        self.anhalten_button.setVisible(False)
        status.addWidget(self.anhalten_button)
        aussen.addLayout(status)

    def _links_bauen(self) -> QWidget:
        links = QWidget()
        lay = QVBoxLayout(links)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        zeile = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(tr("Suchen in PDFs, Office-Dateien, Markdown und Mails …"))
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setToolTip(HILFE_HTML)
        self.search_edit.returnPressed.connect(self._suche_starten)
        self.search_edit.textChanged.connect(self._text_geaendert)
        self.search_edit.installEventFilter(self)
        zeile.addWidget(self.search_edit, 1)
        self.search_button = QPushButton(tr("Suchen"))
        self.search_button.clicked.connect(self._suche_starten)
        zeile.addWidget(self.search_button)
        self.help_button = QToolButton()
        self.help_button.setText("?")
        self.help_button.setToolTip(tr("Hilfe zur Suchsyntax"))
        self.help_button.clicked.connect(self._hilfe_zeigen)
        zeile.addWidget(self.help_button)
        lay.addLayout(zeile)
        self._chat_weg_bauen(zeile, lay)  # Issue #351

        # Gespeicherte Suchen (Issue #281): Suchtext und Filter unter einem Namen merken
        gespeichert = QHBoxLayout()
        self.gespeichert_combo = QComboBox()
        self.gespeichert_combo.setToolTip(tr("Eine gespeicherte Suche wählen: setzt Suchtext und alle Filter "
                                             "und sucht sofort"))
        self.gespeichert_combo.activated.connect(self._gespeicherte_gewaehlt)
        gespeichert.addWidget(self.gespeichert_combo, 1)
        self.speichern_button = QPushButton(tr("Suche speichern…"))
        self.speichern_button.setToolTip(tr("Suchtext und alle Filter unter einem Namen merken"))
        self.speichern_button.clicked.connect(self._suche_speichern)
        gespeichert.addWidget(self.speichern_button)
        self.gespeichert_menue_button = QToolButton()
        self.gespeichert_menue_button.setText("⋯")
        self.gespeichert_menue_button.setToolTip(tr("Gewählte gespeicherte Suche umbenennen oder löschen"))
        self.gespeichert_menue_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menue = QMenu(self.gespeichert_menue_button)
        self.umbenennen_aktion = menue.addAction(tr("Umbenennen…"))
        self.umbenennen_aktion.triggered.connect(self._gespeicherte_umbenennen)
        self.loeschen_aktion = menue.addAction(tr("Löschen"))
        self.loeschen_aktion.triggered.connect(self._gespeicherte_loeschen)
        self.gespeichert_menue_button.setMenu(menue)
        gespeichert.addWidget(self.gespeichert_menue_button)
        self.gespeichert_combo.currentIndexChanged.connect(lambda _i: self._gespeichert_knoepfe())
        lay.addLayout(gespeichert)
        self._gespeicherte_fuellen()

        filter1 = QHBoxLayout()
        self._typ_gruppe = QButtonGroup(self)
        self._typ_gruppe.setExclusive(True)
        self.typ_buttons: dict[str, QToolButton] = {}
        for typ, beschriftung in TYPEN:
            b = QToolButton()
            b.setText(beschriftung)
            b.setCheckable(True)
            b.setProperty("typ", typ)
            self._typ_gruppe.addButton(b)
            self.typ_buttons[typ] = b
            filter1.addWidget(b)
        self.typ_buttons[""].setChecked(True)
        self._typ_gruppe.buttonClicked.connect(lambda _b: self._filter_geaendert())
        filter1.addStretch(1)
        filter1.addWidget(QLabel(tr("Sortierung:")))
        self.sort_combo = QComboBox()
        for key, beschriftung in SORTIERUNGEN:
            self.sort_combo.addItem(beschriftung, key)
        self.sort_combo.currentIndexChanged.connect(lambda _i: self._filter_geaendert())
        filter1.addWidget(self.sort_combo)
        lay.addLayout(filter1)

        filter2 = QHBoxLayout()
        filter2.addWidget(QLabel(tr("Ordner:")))
        self.ordner_edit = QLineEdit()
        self.ordner_edit.setPlaceholderText(tr("Teil des Pfads oder Postfachs, z. B. Steuer"))
        self.ordner_edit.setClearButtonEnabled(True)
        self.ordner_edit.editingFinished.connect(self._filter_geaendert)
        filter2.addWidget(self.ordner_edit, 1)
        filter2.addWidget(QLabel(tr("Zeitraum:")), 0, Qt.AlignmentFlag.AlignTop)
        self.zeitraum_edit = ZeitraumFeld()
        self.zeitraum_edit.setToolTip(tr("Dokumentdatum (Dateidatum bzw. Mail-Datum); leer = kein Filter"))
        self.zeitraum_edit.geaendert.connect(self._filter_geaendert)
        filter2.addWidget(self.zeitraum_edit, 1)
        lay.addLayout(filter2)

        # PDFSM-Metadaten (Phase 5): Steuerjahr, Kategorie, Korrespondent, Betrag
        filter3 = QHBoxLayout()
        self.meta_combos: dict[str, QComboBox] = {}
        for feld, beschriftung in (("steuerjahr", tr("Steuerjahr:")), ("kategorie", tr("Kategorie:")),
                                   ("korrespondent", tr("Korrespondent:"))):
            filter3.addWidget(QLabel(beschriftung))
            combo = QComboBox()
            combo.addItem(tr("Alle"), "")
            combo.setMinimumWidth(90)
            combo.currentIndexChanged.connect(lambda _i: self._filter_geaendert())
            self.meta_combos[feld] = combo
            filter3.addWidget(combo, 1 if feld != "steuerjahr" else 0)
        # Schlagwort (Issue #231), Unterebenen eingeschlossen: in der Zeile mit Ordner und
        # Zeitraum, dort ist Platz - die Metadatenzeile wuerde den Reiter sonst breiter machen
        filter2.addWidget(QLabel(tr("Schlagwort:")), 0, Qt.AlignmentFlag.AlignTop)
        combo = QComboBox()
        combo.addItem(tr("Alle"), "")
        combo.setMinimumWidth(90)
        combo.setToolTip(tr("Nur Dokumente mit diesem Schlagwort anzeigen; Unterebenen zählen mit\n"
                            "(„Steuer“ findet auch „Steuer/Werbungskosten“)"))
        combo.currentIndexChanged.connect(lambda _i: self._filter_geaendert())
        self.meta_combos["schlagwort"] = combo
        filter2.addWidget(combo, 1, Qt.AlignmentFlag.AlignTop)
        filter3.addWidget(QLabel(tr("Betrag von:")))
        self.betrag_von_spin = self._betrag_feld()
        filter3.addWidget(self.betrag_von_spin)
        filter3.addWidget(QLabel(tr("bis:")))
        self.betrag_bis_spin = self._betrag_feld()
        filter3.addWidget(self.betrag_bis_spin)
        lay.addLayout(filter3)

        # Issue #393: nur Dokumente, deren Frist bald ablaeuft (sichtbar nur mit eingeschalteter Erkennung)
        self.frist_check = QCheckBox(
            tr("Frist in den nächsten {tage} Tagen").format(tage=fristen.FILTER_TAGE))
        self.frist_check.setToolTip(
            tr("Nur Dokumente zeigen, deren Frist von heute bis in {tage} Tagen abläuft;\n"
               "ohne Suchbegriff steht die nächste Frist oben.").format(tage=fristen.FILTER_TAGE))
        self.frist_check.toggled.connect(lambda _an: self._filter_geaendert())
        self.frist_check.setVisible(fristen.aktiv(self.config))
        filter4 = QHBoxLayout()
        filter4.addWidget(self.frist_check)
        # Issue #593: Standort des Papier-Originals; erst sichtbar, wenn ein Dokument einen traegt
        self.standort_label = QLabel(tr("Original:"))
        combo = QComboBox()
        combo.addItem(tr("Alle"), "")
        combo.setMinimumWidth(90)
        combo.setToolTip(tr("Nur Dokumente zeigen, deren Papier-Original an diesem Ort liegt"))
        combo.currentIndexChanged.connect(lambda _i: self._filter_geaendert())
        self.meta_combos["standort"] = combo
        filter4.addWidget(self.standort_label)
        filter4.addWidget(combo, 1)
        filter4.addStretch(1)
        lay.addLayout(filter4)

        termine = QHBoxLayout()
        self.wiedervorlage_check = QCheckBox(tr("Wiedervorlage fällig bis"))
        self.wiedervorlage_bis = QDateEdit(QDate.currentDate())
        self.wiedervorlage_bis.setCalendarPopup(True)
        self.wiedervorlage_bis.setDisplayFormat("dd.MM.yyyy")
        self.wiedervorlage_bis.setEnabled(False)
        self.wiedervorlage_check.toggled.connect(self.wiedervorlage_bis.setEnabled)
        self.wiedervorlage_check.toggled.connect(lambda _: self._filter_geaendert())
        self.wiedervorlage_bis.dateChanged.connect(lambda _: self._filter_geaendert())
        termine.addWidget(self.wiedervorlage_check)
        termine.addWidget(self.wiedervorlage_bis)
        termine.addStretch()
        lay.addLayout(termine)
        self._standort_zeigen()

        self.count_label = QLabel("")
        stil(self.count_label, "color: $grau_66;")
        self.count_label.setWordWrap(True)
        zeile = QHBoxLayout()
        zeile.addWidget(self.count_label, 1)
        self.verschieben_button = QPushButton(tr("Verschieben…"))
        self.verschieben_button.setToolTip(tr("Mit Strg oder Umschalt mehrere Treffer markieren."))
        menue = QMenu(self.verschieben_button)
        auswahl = menue.addAction(tr("Markierte Treffer…"), self._markierte_verschieben)
        alle = menue.addAction(tr("Alle Treffer der Suche…"), self._alle_verschieben)
        menue.aboutToShow.connect(lambda: auswahl.setEnabled(bool(self.markierte_karten())))
        alle.setToolTip(tr("Auch Treffer auf weiteren Seiten berücksichtigen."))
        self.verschieben_button.setMenu(menue)
        self.verschieben_button.hide()
        zeile.addWidget(self.verschieben_button)
        lay.addLayout(zeile)

        self.treffer_scroll = QScrollArea()
        self.treffer_scroll.setWidgetResizable(True)
        self.treffer_scroll.setFrameShape(QFrame.Shape.StyledPanel)
        self.treffer_scroll.installEventFilter(self)
        self.treffer_container = QWidget()
        self.treffer_layout = QVBoxLayout(self.treffer_container)
        self.treffer_layout.setContentsMargins(4, 4, 4, 4)
        self.treffer_layout.setSpacing(6)
        self.hilfe_label = QLabel(HILFE_HTML)
        self.hilfe_label.setWordWrap(True)
        self.hilfe_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        stil(self.hilfe_label, "color: $grau_44; padding: 8px;")
        self.treffer_layout.addWidget(self.hilfe_label)
        self.mehr_button = QPushButton(tr("Weitere Treffer laden"))
        self.mehr_button.setVisible(False)
        self.mehr_button.clicked.connect(self._mehr_laden)
        self.treffer_layout.addWidget(self.mehr_button)
        self.treffer_layout.addStretch(1)
        self.treffer_scroll.setWidget(self.treffer_container)
        lay.addWidget(self.treffer_scroll, 1)
        return links

    def _chat_weg_bauen(self, zeile: QHBoxLayout, lay: QVBoxLayout) -> None:
        """Issue #351: Knopf „Im Chat fragen“ neben der Suche und das Angebot, eine Frage im Chat zu stellen."""
        self.chat_button = QPushButton(tr("Im Chat fragen"))
        self.chat_button.setToolTip(tr("In den Chat wechseln und die KI fragen; der Suchtext kommt "
                                       "ins Eingabefeld des Chats"))
        self.chat_button.clicked.connect(lambda: self.chat_requested.emit(self.search_edit.text().strip(), False))
        zeile.addWidget(self.chat_button)

        self.frage_hinweis = QFrame()
        self.frage_hinweis.setObjectName("frageHinweis")
        stil(self.frage_hinweis, "QFrame#frageHinweis { background: $hinweis_flaeche; "
                                 "border: 1px solid $hinweis_rand; border-radius: 4px; }")
        h = QHBoxLayout(self.frage_hinweis)
        h.setContentsMargins(8, 4, 8, 4)
        self.frage_label = QLabel(tr("Das sieht nach einer Frage aus. Die Suche findet nur Wörter, "
                                     "der Chat beantwortet Fragen."))
        self.frage_label.setWordWrap(True)
        h.addWidget(self.frage_label, 1)
        self.frage_button = QPushButton(tr("Diese Frage im Chat stellen"))
        self.frage_button.clicked.connect(lambda: self.chat_requested.emit(self.search_edit.text().strip(), True))
        h.addWidget(self.frage_button)
        self.frage_hinweis.setVisible(False)
        lay.addWidget(self.frage_hinweis)
        self.search_edit.textChanged.connect(
            lambda text: self.frage_hinweis.setVisible(sieht_nach_frage_aus(text)))

    def _rechts_bauen(self) -> QWidget:
        rechts = QWidget()
        lay = QVBoxLayout(rechts)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        self.titel_label = QLabel(tr("Kein Treffer ausgewählt"))
        self.titel_label.setStyleSheet("font-weight: bold;")
        self.titel_label.setWordWrap(True)
        self.titel_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.titel_label)
        self.pfad_label = QLabel("")
        stil(self.pfad_label, "color: $grau_88; font-size: 11px;")
        self.pfad_label.setWordWrap(True)
        self.pfad_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.pfad_label)

        # Issue #384: bei Mails stehen hier bis zu fuenf Knoepfe - die Zeile bricht um, statt die
        # rechte Seite breit zu druecken
        aktionen = UmbruchLayout()
        self.aktionen_layout = aktionen
        self.open_button = QPushButton(tr("Öffnen"))
        self.open_button.setToolTip(tr("PDFs wie in den Einstellungen gewählt, andere Dateien mit dem "
                                    "Standardprogramm, Mails mit dem Mailprogramm"))
        self.open_button.clicked.connect(lambda: self._mit_aktuellem(self._oeffnen))
        aktionen.addWidget(self.open_button)
        # Issue #387: wie im Rechtsklick-Menue, gleich hinter "Oeffnen"
        self.folder_button = QPushButton(tr("Im Ordner anzeigen"))
        self.folder_button.setToolTip(tr("Den Ordner dieser Datei links im Programm öffnen und die Datei auswählen"))
        self.folder_button.clicked.connect(lambda: self._mit_aktuellem(self._im_ordner_anzeigen))
        aktionen.addWidget(self.folder_button)
        self.show_button = QPushButton(tr("Im {0} zeigen").format(file_manager_name()))
        self.show_button.clicked.connect(lambda: self._mit_aktuellem(self._im_dateimanager_zeigen))
        aktionen.addWidget(self.show_button)
        self.copy_button = QPushButton(tr("Pfad kopieren"))
        self.copy_button.clicked.connect(lambda: self._mit_aktuellem(self._pfad_kopieren))
        aktionen.addWidget(self.copy_button)
        self.eml_button = QPushButton(tr("Als .eml speichern…"))
        self.eml_button.setToolTip(tr("Die Mail als Datei ablegen (z. B. zu den Belegen)"))
        self.eml_button.clicked.connect(lambda: self._mit_aktuellem(self._eml_speichern))
        aktionen.addWidget(self.eml_button)
        # Issue #384: derselbe Knopf wie in der Anhangszeile unter der Mail
        self.anhang_button = self._anhang_knopf()
        aktionen.addWidget(self.anhang_button)
        lay.addLayout(aktionen)
        for b in (self.open_button, self.folder_button, self.show_button, self.copy_button):
            b.setEnabled(False)
        self.eml_button.setVisible(False)
        self.anhang_button.setVisible(False)

        self.meldung_label = QLabel("")
        stil(self.meldung_label, "color: $rost_text;")
        self.meldung_label.setWordWrap(True)
        self.meldung_label.setVisible(False)
        lay.addWidget(self.meldung_label)

        self.vorschau_stack = QStackedWidget()
        self.vorschau_hinweis = QLabel(tr("Treffer auswählen – PDFs erscheinen hier auf der Trefferseite, "
                                       "Office-Dateien, Markdown und Mails als Text."))
        self.vorschau_hinweis.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vorschau_hinweis.setWordWrap(True)
        stil(self.vorschau_hinweis, "color: $grau_88; padding: 16px;")
        self.vorschau_stack.addWidget(self.vorschau_hinweis)
        self.pdf_vorschau = PdfPreviewWidget(self, compact=False)
        self.pdf_vorschau.document_loaded.connect(self._pdf_geladen)
        self.pdf_vorschau.load_failed.connect(self._pdf_fehler)
        self.pdf_vorschau.open_external_requested.connect(self.open_pdf_external_requested)
        self.vorschau_stack.addWidget(self.pdf_vorschau)
        self.text_vorschau = QTextBrowser()
        self.text_vorschau.setOpenLinks(False)
        self.text_vorschau.setOpenExternalLinks(False)
        self.vorschau_stack.addWidget(self.text_vorschau)
        self.vorschau_stack.setCurrentWidget(self.vorschau_hinweis)
        lay.addWidget(self.vorschau_stack, 1)

        # Issue #384: Anhaenge der Mail unter der Ansicht (Anzahl und Namen), daneben der Knopf
        self.anhang_leiste = QFrame()
        self.anhang_leiste.setObjectName("anhangLeiste")
        stil(self.anhang_leiste, "QFrame#anhangLeiste { border-top: 1px solid palette(mid); }")
        unten = QHBoxLayout(self.anhang_leiste)
        unten.setContentsMargins(0, 4, 0, 0)
        self.anhang_label = QLabel("")
        self.anhang_label.setWordWrap(True)
        self.anhang_label.setTextFormat(Qt.TextFormat.PlainText)
        self.anhang_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        unten.addWidget(self.anhang_label, 1)
        self.anhang_button_unten = self._anhang_knopf()
        unten.addWidget(self.anhang_button_unten, 0, Qt.AlignmentFlag.AlignTop)
        self.anhang_button_unten.setVisible(False)
        self.anhang_leiste.setVisible(False)
        lay.addWidget(self.anhang_leiste)
        return rechts

    def _anhang_knopf(self) -> QPushButton:
        """Knopf „PDF-Anhänge in den Scan-Ordner legen“ (Issue #384); der Aufrufer blendet ihn ein und aus."""
        knopf = QPushButton(tr("PDF-Anhänge in den Scan-Ordner legen"))
        knopf.setToolTip(tr("Die PDF-Anhänge dieser Mail in den Scan-Ordner kopieren; "
                            "Bilder und andere Anhänge bleiben in der Mail"))
        knopf.clicked.connect(lambda: self._mit_aktuellem(self._anhaenge_in_scan_ordner))
        return knopf

    def _betrag_feld(self) -> QDoubleSpinBox:
        feld = QDoubleSpinBox()
        feld.setRange(0.0, 1_000_000_000.0)
        feld.setDecimals(2)
        feld.setSpecialValueText("–")
        feld.setSuffix(" €")
        feld.setToolTip(tr("Bruttobetrag aus den PDFSM-Metadaten; „–“ = kein Filter"))
        feld.valueChanged.connect(lambda _v: self._filter_geaendert())
        return feld

    # ------------------------------------------------------------------ Einstellungen / Sichtbarkeit

    def refresh_settings(self) -> None:
        """Konfiguration neu lesen (nach dem Einstellungsdialog); verwirft laufende Abfragen."""
        self.konfig = self.config.get_search_config()
        self.index = Suchindex(self.konfig)
        aktiv = bool(self.konfig.aktiv)
        self.hinweis.setVisible(not aktiv)
        self.suchbereich.setEnabled(aktiv)
        self.refresh_button.setEnabled(aktiv)
        for button, tipp in self._start_tipps.items():
            button.setEnabled(aktiv)
            button.setToolTip(tipp if aktiv else tr("Dokumentensuche ausgeschaltet (Einstellungen > Suche)."))
            button.setStyleSheet("" if aktiv else "QPushButton:disabled { color: palette(mid); }")
        self.anhalten_button.hide()
        self._nachlauf_timer.stop()
        self._lauf_geklickt = None
        self.status = {}
        self.web_button.setVisible(aktiv and bool(self.konfig.web_aktiv))
        if not fristen.aktiv(self.config) and self.frist_check.isChecked():
            self.frist_check.blockSignals(True)
            self.frist_check.setChecked(False)  # Issue #393: kein unsichtbarer Filter
            self.frist_check.blockSignals(False)
        self.frist_check.setVisible(fristen.aktiv(self.config))
        self._generation += 1
        self._vorschau_generation += 1
        self._status_timer.stop()
        self._uhr_timer.stop()
        self._liste_leeren(hilfe=True)
        self.count_label.setText("")
        self.status_label.setText("" if aktiv else tr("Dokumentensuche ausgeschaltet (Einstellungen > Suche)."))
        if aktiv and self.isVisible():
            self.refresh_status()

    def tab_gezeigt(self) -> None:
        """Der Reiter wurde gewaehlt: Indexstand auffrischen, Suchfeld fokussieren."""
        self.refresh_status()
        if self.suchbereich.isEnabled():
            self.search_edit.setFocus()

    def fokus(self) -> None:
        self.search_edit.setFocus()
        self.search_edit.selectAll()

    def showEvent(self, event):  # noqa: N802 (Qt-API)
        super().showEvent(event)
        self.refresh_status()

    def shutdown(self, timeout_ms: int = 3000) -> None:
        """Timer anhalten und auf Hintergrund-Threads warten (beim Schliessen)."""
        for t in (self._tipp_timer, self._status_timer, self._meldung_timer, self._nachlauf_timer,
                  self._uhr_timer):
            t.stop()
        self._generation += 1
        self._vorschau_generation += 1
        self.pdf_vorschau.shutdown(timeout_ms)
        for t in list(self._threads):
            if not sip.isdeleted(t):
                t.wait(timeout_ms)
        self._threads = []

    # ------------------------------------------------------------------ Threads

    def wiedervorlagen_pruefen(self, fertig):
        """Beim Start nur die Anzahl aus dem aktiven Index abfragen."""
        if self.index is not None and self.konfig.aktiv:
            thread = SuchAbfrage(self.index, 0, "", {
                "wiedervorlage_bis": QDate.currentDate().toString(Qt.DateFormat.ISODate),
                "anzahl": 0,
            }, self)
            thread.fertig.connect(fertig)
            self._thread_starten(thread)

    def _thread_starten(self, thread: QThread) -> None:
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._threads_aufraeumen)
        self._threads.append(thread)
        thread.start()

    def _threads_aufraeumen(self) -> None:
        self._threads = [t for t in self._threads if not sip.isdeleted(t) and t.isRunning()]

    # ------------------------------------------------------------------ Suche

    def _text_geaendert(self, text: str) -> None:
        t = text.strip()
        if not t:
            self._tipp_timer.stop()
            if self._hat_filter():
                self._tipp_timer.start()   # reine Filterabfrage
                return
            self._generation += 1  # laufende Abfragen verfallen
            self._liste_leeren(hilfe=True)
            self.count_label.setText("")
            self.angezeigte_abfrage = ""
        elif len(t) >= MIN_ZEICHEN_TIPPEN:
            self._tipp_timer.start()

    def _filter_geaendert(self) -> None:
        if self.search_edit.text().strip() or self._hat_filter():
            self._tipp_timer.start()
        else:
            self._text_geaendert("")

    def _zeitraum_zuruecksetzen(self) -> None:
        self.zeitraum_edit.zuruecksetzen()

    def _filter_argumente(self) -> dict:
        """Filter der Oberflaeche als Argumente fuer ``Suchindex.suche``."""
        args: dict = {"sortierung": self.sort_combo.currentData() or "relevanz"}
        knopf = self._typ_gruppe.checkedButton()
        typ = knopf.property("typ") if knopf is not None else ""
        if typ:
            args["typ"] = typ
        ordner = self.ordner_edit.text().strip()
        if ordner:
            args["ordner"] = ordner
        von, bis = self.zeitraum_edit.grenzen()
        if von:
            args["von"] = von
        if bis:
            args["bis"] = bis
        for feld, combo in self.meta_combos.items():
            wert = combo.currentData() if combo.currentIndex() > 0 else ""
            if wert:
                args[feld] = wert
        if self.betrag_von_spin.value() > 0:
            args["betrag_von"] = self.betrag_von_spin.value()
        if self.betrag_bis_spin.value() > 0:
            args["betrag_bis"] = self.betrag_bis_spin.value()
        if self.wiedervorlage_check.isChecked():
            args["wiedervorlage_bis"] = self.wiedervorlage_bis.date().toString(Qt.DateFormat.ISODate)
        if self.frist_check.isChecked():
            args["frist_tage"] = fristen.FILTER_TAGE  # Issue #393
        return args

    def _hat_filter(self) -> bool:
        """Mindestens ein Filter gesetzt (dann sucht der Index auch ohne Suchbegriff)?"""
        args = self._filter_argumente()
        args.pop("sortierung", None)
        return bool(args)

    def suchen(self, text: str, typ: str | None = None, steuerjahr: str = "", kategorie: str = "",
               korrespondent: str = "", von: str = "", bis: str = "", betrag_von: float = 0.0,
               betrag_bis: float = 0.0, schlagwort: str = "", standort: str = "") -> None:
        """Suche von aussen (Werkzeugleiste, Strg+F): Suchbegriff und Filter setzen, sofort suchen."""
        for w in (self.search_edit, self.sort_combo, self.ordner_edit, self.zeitraum_edit,
                  self.betrag_von_spin, self.betrag_bis_spin, *self.meta_combos.values()):
            w.blockSignals(True)
        try:
            self.gespeichert_combo.setCurrentIndex(0)
            self.search_edit.setText(text or "")
            if typ is not None and typ in self.typ_buttons:
                self.typ_buttons[typ].setChecked(True)
            for feld, wert in (("steuerjahr", steuerjahr), ("kategorie", kategorie), ("korrespondent", korrespondent),
                               ("schlagwort", schlagwort), ("standort", standort)):
                self._combo_waehlen(self.meta_combos[feld], wert)
            self.zeitraum_edit.setGrenzen(von, bis)
            self.betrag_von_spin.setValue(float(betrag_von or 0))
            self.betrag_bis_spin.setValue(float(betrag_bis or 0))
        finally:
            for w in (self.search_edit, self.sort_combo, self.ordner_edit, self.zeitraum_edit,
                      self.betrag_von_spin, self.betrag_bis_spin, *self.meta_combos.values()):
                w.blockSignals(False)
        self._suche_starten()

    @staticmethod
    def _combo_waehlen(combo: QComboBox, wert: str) -> None:
        """Wert waehlen; ein noch unbekannter Wert wird als Eintrag ergaenzt."""
        if not wert:
            combo.setCurrentIndex(0)
            return
        i = combo.findData(wert)
        if i < 0:
            combo.addItem(str(wert), str(wert))
            i = combo.count() - 1
        combo.setCurrentIndex(i)

    def leeren(self) -> None:
        """Suchfeld, Filter und Trefferliste zuruecksetzen (Werkzeugleiste „Suche leeren“)."""
        self._tipp_timer.stop()
        felder = (self.search_edit, self.ordner_edit, self.zeitraum_edit, self.betrag_von_spin,
                  self.betrag_bis_spin, self.frist_check, self.wiedervorlage_check,
                  self.wiedervorlage_bis, *self.meta_combos.values())
        for w in felder:
            w.blockSignals(True)
        try:
            self.gespeichert_combo.setCurrentIndex(0)
            self.search_edit.clear()
            self.ordner_edit.clear()
            for combo in self.meta_combos.values():
                combo.setCurrentIndex(0)
            for spin in (self.betrag_von_spin, self.betrag_bis_spin):
                spin.setValue(0.0)
            self.frist_check.setChecked(False)
            self._wiedervorlage_setzen(None)
            self._zeitraum_zuruecksetzen()
        finally:
            for w in felder:
                w.blockSignals(False)
        self._generation += 1  # laufende Abfragen verfallen
        self._liste_leeren(hilfe=True)
        self.count_label.setText("")
        self.angezeigte_abfrage = ""

    # ------------------------------------------------------------------ Gespeicherte Suchen (Issue #281)

    def suchzustand(self) -> dict:
        """Suchtext und alle Filter, so wie sie gespeichert werden (nur gesetzte Felder)."""
        zustand = self._filter_argumente()
        text = self.search_edit.text().strip()
        if text:
            zustand["text"] = text
        return zustand

    def _wiedervorlage_setzen(self, wert):
        tag = QDate.fromString(str(wert or ""), Qt.DateFormat.ISODate)
        self.wiedervorlage_check.setChecked(tag.isValid())
        self.wiedervorlage_bis.setEnabled(tag.isValid())
        self.wiedervorlage_bis.setDate(tag if tag.isValid() else QDate.currentDate())

    def suchzustand_setzen(self, zustand: dict) -> None:
        """Suchtext und alle Filter aus einem gespeicherten Zustand setzen (ohne zu suchen).

        Fehlende Felder gelten als „kein Filter“; unlesbare Werte (von Hand geaenderte
        Konfiguration) werden uebergangen.
        """
        felder = (self.search_edit, self.sort_combo, self.ordner_edit, self.zeitraum_edit,
                  self.betrag_von_spin, self.betrag_bis_spin, self.frist_check, self.wiedervorlage_check,
                  self.wiedervorlage_bis, *self.meta_combos.values())
        for w in felder:
            w.blockSignals(True)
        try:
            self.search_edit.setText(str(zustand.get("text") or ""))
            typ = str(zustand.get("typ") or "")
            self.typ_buttons[typ if typ in self.typ_buttons else ""].setChecked(True)
            self.sort_combo.setCurrentIndex(max(0, self.sort_combo.findData(zustand.get("sortierung") or "relevanz")))
            self.ordner_edit.setText(str(zustand.get("ordner") or ""))
            try:
                self.zeitraum_edit.setGrenzen(str(zustand.get("von") or ""), str(zustand.get("bis") or ""))
            except ValueError:
                self.zeitraum_edit.zuruecksetzen()
            for feld, combo in self.meta_combos.items():
                self._combo_waehlen(combo, str(zustand.get(feld) or ""))
            for spin, feld in ((self.betrag_von_spin, "betrag_von"), (self.betrag_bis_spin, "betrag_bis")):
                try:
                    spin.setValue(float(zustand.get(feld) or 0))
                except (TypeError, ValueError):
                    spin.setValue(0.0)
            # Issue #393: ohne eingeschaltete Erkennung bleibt der (dann unsichtbare) Filter aus
            self.frist_check.setChecked(bool(zustand.get("frist_tage")) and fristen.aktiv(self.config))
            self._wiedervorlage_setzen(zustand.get("wiedervorlage_bis"))
        finally:
            for w in felder:
                w.blockSignals(False)
        self._standort_zeigen()

    def gespeicherte_suchen(self) -> list[dict]:
        """Die gespeicherten Suchen aus den Einstellungen, nach Namen sortiert."""
        roh = self.config.get(GESPEICHERTE_SUCHEN, [])
        liste = [dict(e) for e in (roh if isinstance(roh, list) else [])
                 if isinstance(e, dict) and str(e.get("name") or "").strip() and isinstance(e.get("suche"), dict)]
        return sorted(liste, key=lambda e: str(e["name"]).casefold())

    def _gespeicherte_fuellen(self, auswahl: str = "") -> None:
        """Ausklappliste neu aufbauen; ``auswahl`` ist der Name, der danach gewaehlt ist."""
        combo = self.gespeichert_combo
        combo.blockSignals(True)
        try:
            combo.clear()
            combo.addItem(tr("Gespeicherte Suchen …"), None)
            for eintrag in self.gespeicherte_suchen():
                combo.addItem(str(eintrag["name"]), eintrag["suche"])
            combo.setCurrentIndex(max(0, combo.findText(auswahl)) if auswahl else 0)
        finally:
            combo.blockSignals(False)
        self._gespeichert_knoepfe()

    def _gespeichert_knoepfe(self) -> None:
        self.gespeichert_menue_button.setEnabled(self.gespeichert_combo.currentIndex() > 0)

    def _gespeicherte_schreiben(self, liste: list[dict], auswahl: str = "") -> None:
        self.config.set(GESPEICHERTE_SUCHEN, liste)
        self._gespeicherte_fuellen(auswahl)

    @staticmethod
    def _gleicher_name(a: str, b: str) -> bool:
        return str(a).strip().casefold() == str(b).strip().casefold()

    def _gespeicherte_gewaehlt(self, index: int) -> None:
        """Eintrag der Ausklappliste angeklickt: Filter setzen und sofort suchen."""
        zustand = self.gespeichert_combo.itemData(index)
        if index <= 0 or not isinstance(zustand, dict):
            return
        self.suchzustand_setzen(zustand)
        self._suche_starten()

    def _suche_speichern(self) -> None:
        """Knopf „Suche speichern…“: Namen abfragen, Suchtext und Filter in den Einstellungen ablegen."""
        if not self.search_edit.text().strip() and not self._hat_filter():
            QMessageBox.information(self, tr("Suche speichern"),
                                    tr("Es ist weder ein Suchtext noch ein Filter gesetzt."))
            return
        vorgabe = self.gespeichert_combo.currentText() if self.gespeichert_combo.currentIndex() > 0 else ""
        name, ok = QInputDialog.getText(self, tr("Suche speichern"), tr("Name der gespeicherten Suche:"),
                                        text=vorgabe)
        name = (name or "").strip()
        if not ok or not name:
            return
        liste = self.gespeicherte_suchen()
        vorhanden = next((e for e in liste if self._gleicher_name(e["name"], name)), None)
        if vorhanden is not None:
            antwort = QMessageBox.question(
                self, tr("Suche speichern"),
                tr("Es gibt schon eine gespeicherte Suche „{name}“. Überschreiben?").format(name=vorhanden["name"]))
            if antwort != QMessageBox.StandardButton.Yes:
                return
            liste.remove(vorhanden)
        liste.append({"name": name, "suche": self.suchzustand()})
        self._gespeicherte_schreiben(liste, auswahl=name)

    def _gespeicherte_umbenennen(self) -> None:
        if self.gespeichert_combo.currentIndex() <= 0:
            return
        alt = self.gespeichert_combo.currentText()
        name, ok = QInputDialog.getText(self, tr("Gespeicherte Suche umbenennen"), tr("Neuer Name:"), text=alt)
        name = (name or "").strip()
        if not ok or not name or name == alt:
            return
        liste = self.gespeicherte_suchen()
        if any(self._gleicher_name(e["name"], name) and e["name"] != alt for e in liste):
            QMessageBox.warning(self, tr("Gespeicherte Suche umbenennen"),
                                tr("Es gibt schon eine gespeicherte Suche „{name}“.").format(name=name))
            return
        for e in liste:
            if e["name"] == alt:
                e["name"] = name
        self._gespeicherte_schreiben(liste, auswahl=name)

    def _gespeicherte_loeschen(self) -> None:
        if self.gespeichert_combo.currentIndex() <= 0:
            return
        name = self.gespeichert_combo.currentText()
        antwort = QMessageBox.question(
            self, tr("Gespeicherte Suche löschen"),
            tr("Die gespeicherte Suche „{name}“ löschen? Dokumente werden dabei nicht gelöscht.").format(name=name))
        if antwort != QMessageBox.StandardButton.Yes:
            return
        self._gespeicherte_schreiben([e for e in self.gespeicherte_suchen() if e["name"] != name])

    def _werte_fuellen(self, werte: dict | None) -> None:
        """Auswahllisten der Metadatenfilter aus dem Index fuellen; die Auswahl bleibt erhalten."""
        for feld, combo in self.meta_combos.items():
            liste = list((werte or {}).get(feld) or [])
            aktuell = combo.currentData() if combo.currentIndex() > 0 else ""
            combo.blockSignals(True)
            try:
                combo.clear()
                combo.addItem(tr("Alle"), "")
                for w in liste:
                    combo.addItem(str(w), str(w))
                self._combo_waehlen(combo, aktuell)
            finally:
                combo.blockSignals(False)
        self._standort_zeigen()

    def _standort_zeigen(self) -> None:
        """Filter "Original:" (Issue #593) nur, wenn es Standorte gibt oder einer gewaehlt ist."""
        combo = self.meta_combos["standort"]
        sichtbar = combo.count() > 1
        self.standort_label.setVisible(sichtbar)
        combo.setVisible(sichtbar)

    def _suche_starten(self, start: int = 0) -> None:
        """Abfrage mit den aktuellen Filtern starten; ``start`` > 0 haengt weitere Treffer an."""
        self._tipp_timer.stop()
        if self.index is None or not self.konfig.aktiv:
            return
        text = self.search_edit.text().strip()
        if not text and not self._hat_filter():
            self._text_geaendert("")
            return
        self._generation += 1
        generation = self._generation
        self._abfragen[generation] = (text, int(start or 0))
        argumente = self._filter_argumente()
        argumente.update(anzahl=self.seitengroesse, start=int(start or 0))
        thread = SuchAbfrage(self.index, generation, text, argumente, self)
        thread.fertig.connect(self._ergebnis_da)
        thread.fehler.connect(self._abfrage_fehler)
        self._thread_starten(thread)
        self.count_label.setText(tr("Suche …") if not start else tr("Lade weitere Treffer …"))
        self.mehr_button.setEnabled(False)
        self.verschieben_button.hide()

    def _mehr_laden(self) -> None:
        if self._ergebnis is not None:
            self._suche_starten(start=self._start + len(self._ergebnis.get("treffer") or []))

    def _ergebnis_da(self, generation: int, ergebnis: dict) -> None:
        text, start = self._abfragen.pop(generation, ("", 0))
        if generation != self._generation:
            self.verworfene_ergebnisse += 1
            return
        if start == 0:
            self._liste_leeren(hilfe=False)
        self._ergebnis = ergebnis
        self._start = start
        self.angezeigte_abfrage = text
        for d in ergebnis.get("treffer") or []:
            self._karte_anlegen(d)
        gesamt = int(ergebnis.get("gesamt") or 0)
        if gesamt:
            self.count_label.setText(tr("{0}{1} Dokumente · {2} ms").format(zahl(gesamt), '+' if ergebnis.get('mehr') else '', ergebnis.get('dauer_ms', 0)))
        elif text:
            self.count_label.setText(tr("Keine Treffer für „{text}“ (Abfrage: {0})").format(ergebnis.get('abfrage', ''), text=text))
        else:
            self.count_label.setText(tr("Keine Dokumente mit diesen Filtern"))
        geladen = start + len(ergebnis.get("treffer") or [])
        self.mehr_button.setVisible(geladen < gesamt)
        self.verschieben_button.setVisible(bool(self._karten))
        self.mehr_button.setEnabled(True)
        # Bleibt das zuvor gewaehlte Dokument in der Liste, bleibt auch die Vorschau stehen
        if start == 0:
            vorherige = next((k for k in self._karten if k.dok.get("id") == self._letzte_id), None)
            if vorherige is not None:
                self._aktuelle = vorherige
                vorherige.set_ausgewaehlt(True)
            else:
                self._vorschau_leeren()
        self.suche_fertig.emit(ergebnis)

    def _abfrage_fehler(self, generation: int, text: str) -> None:
        self._abfragen.pop(generation, None)
        if generation != self._generation:
            return
        self.count_label.setText(tr("Suche fehlgeschlagen: {text}").format(text=text))
        self.mehr_button.setEnabled(True)

    def _liste_leeren(self, hilfe: bool) -> None:
        self._letzte_id = self._aktuelle.dok.get("id") if self._aktuelle is not None else None
        for k in self._karten:
            self.treffer_layout.removeWidget(k)
            k.setParent(None)
            k.deleteLater()
        self._karten = []
        self._markiert = []
        self._aktuelle = None
        self._ergebnis = None
        self._start = 0
        self.hilfe_label.setVisible(hilfe)
        self.verschieben_button.hide()
        self.mehr_button.setVisible(False)
        if hilfe:
            self._vorschau_leeren()

    def _karte_anlegen(self, d: dict) -> None:
        karte = TrefferKarte(d, self.treffer_container)
        karte.angeklickt.connect(self._karte_angeklickt)
        karte.mehrfach_geklickt.connect(self._karte_mehrfach)
        karte.doppelklick.connect(self._karte_doppelklick)
        karte.seite_angeklickt.connect(self._seite_angeklickt)
        karte.kontextmenue.connect(self._kontextmenue_zeigen)
        self.treffer_layout.insertWidget(self.treffer_layout.indexOf(self.mehr_button), karte)
        self._karten.append(karte)

    def karten(self) -> list[TrefferKarte]:
        return list(self._karten)

    def aktuelle_karte(self) -> TrefferKarte | None:
        return self._aktuelle

    # ------------------------------------------------------------------ Auswahl und Vorschau

    def _karte_angeklickt(self, karte: TrefferKarte) -> None:
        self._markierung_aufheben()
        self._auswaehlen(karte)

    # Mehrfachauswahl (Issue #602): Strg-Klick nimmt eine Karte dazu oder heraus, Umschalt-Klick
    # markiert alle von der gezeigten bis zur angeklickten. Die Vorschau bleibt beim gezeigten Treffer.

    def _karte_mehrfach(self, karte: TrefferKarte, bereich: bool) -> None:
        if self._aktuelle is None or self._aktuelle not in self._karten:
            self._auswaehlen(karte)
            return
        if bereich:
            a, b = sorted((self._karten.index(self._aktuelle), self._karten.index(karte)))
            neu = [k for k in self._karten[a:b + 1] if k is not self._aktuelle]
            for k in self._markiert:
                if k not in neu and not sip.isdeleted(k):
                    k.set_ausgewaehlt(False)
            self._markiert = neu
            for k in neu:
                k.set_ausgewaehlt(True)
        elif karte is self._aktuelle:
            return
        elif karte in self._markiert:
            self._markiert.remove(karte)
            karte.set_ausgewaehlt(False)
        else:
            self._markiert.append(karte)
            karte.set_ausgewaehlt(True)

    def _markierung_aufheben(self) -> None:
        for k in self._markiert:
            if not sip.isdeleted(k):
                k.set_ausgewaehlt(False)
        self._markiert = []

    def markierte_karten(self) -> list[TrefferKarte]:
        """Gezeigter Treffer und alle mit Strg/Umschalt markierten, in Listenreihenfolge."""
        if self._aktuelle is None:
            return []
        dabei = {id(self._aktuelle), *(id(k) for k in self._markiert)}
        return [k for k in self._karten if id(k) in dabei]

    def _markierte_verschieben(self) -> None:
        treffer_verschieben(self, [k.dok for k in self.markierte_karten()])

    def _alle_verschieben(self) -> None:
        # Gleiche Filter, aber alle Seiten ohne tausende zusätzliche Karten.
        if self._ergebnis and self._ergebnis.get("mehr"):
            self._meldung(tr("Zu viele Treffer. Bitte die Suche eingrenzen."))
            return
        if (not self._ergebnis or self._tipp_timer.isActive()
                or self.angezeigte_abfrage != self.search_edit.text().strip()):
            self._meldung(tr("Bitte die Suche erneut ausführen."))
            return
        gesamt = self._ergebnis["gesamt"]
        if len(self._karten) == gesamt:
            treffer_verschieben(self, [k.dok for k in self._karten])
            return
        args = self._filter_argumente()
        thread = SuchAbfrage(self.index, self._generation, self.angezeigte_abfrage,
                             dict(args, anzahl=gesamt), self)
        thread.fertig.connect(self._alle_geladen)
        thread.fehler.connect(self._alle_fehler)
        self.verschieben_button.hide()
        self._thread_starten(thread)

    def _alle_fehler(self, generation: int, text: str) -> None:
        if generation == self._generation:
            self.verschieben_button.show()
            self._meldung(tr("Suche fehlgeschlagen: {text}").format(text=text))

    def _alle_geladen(self, generation: int, ergebnis: dict) -> None:
        if generation != self._generation:
            return
        self.verschieben_button.show()
        if (not self._ergebnis or self._tipp_timer.isActive() or ergebnis.get("mehr")
                or len(ergebnis["treffer"]) != ergebnis["gesamt"]
                or ergebnis["gesamt"] != self._ergebnis["gesamt"]):
            self._meldung(tr("Bitte die Suche erneut ausführen."))
            return
        treffer_verschieben(self, ergebnis["treffer"])

    def metadaten_aktualisieren(self, pfad, felder: dict) -> None:
        """Neue Metadaten einer Datei in ihre Trefferkarte uebernehmen (nach „Feld für alle setzen“)."""
        ziel = os.path.normcase(os.path.normpath(str(pfad)))
        for k in self._karten:
            datei = k.dok.get("datei") or ""
            if not datei or os.path.normcase(os.path.normpath(datei)) != ziel:
                continue
            k.dok.update(felder)
            text = escape(metadaten_zeile(k.dok))
            if k.metadaten_label is not None:
                k.metadaten_label.setText(text)
                k.metadaten_label.setVisible(bool(text))
            elif text:
                k.metadaten_label = k._label(text, "color: $gruen_text_suche; font-size: 11px;")
                k.layout().insertWidget(k.layout().indexOf(k.meta_label) + 1, k.metadaten_label)

    def _karte_doppelklick(self, karte: TrefferKarte) -> None:
        self._auswaehlen(karte)
        self._oeffnen(karte.dok)

    def _seite_angeklickt(self, karte: TrefferKarte, seite: int) -> None:
        self._markierung_aufheben()
        self._auswaehlen(karte, seite)

    def _auswahl_bewegen(self, schritt: int) -> None:
        if not self._karten:
            return
        if self._aktuelle is None or self._aktuelle not in self._karten:
            i = 0 if schritt > 0 else len(self._karten) - 1
        else:
            i = max(0, min(len(self._karten) - 1, self._karten.index(self._aktuelle) + schritt))
        karte = self._karten[i]
        self._markierung_aufheben()
        self._auswaehlen(karte)
        karte.setFocus()

    def _auswaehlen(self, karte: TrefferKarte, seite: int | None = None) -> None:
        """Karte markieren und das Dokument rechts zeigen; ``seite`` = Trefferseite (1-basiert)."""
        d = karte.dok
        if seite is None:
            stellen = d.get("stellen") or []
            seite = int(stellen[0].get("seite") or 1) if stellen else 1
        if self._aktuelle is karte:
            if d.get("typ") == "pdf":
                self._pdf_seite(seite)
            return
        if self._aktuelle is not None and not sip.isdeleted(self._aktuelle):
            self._aktuelle.set_ausgewaehlt(False)
        self._aktuelle = karte
        karte.set_ausgewaehlt(True)
        self.treffer_scroll.ensureWidgetVisible(karte)
        self._aktionen_aktualisieren(d)
        self._vorschau_zeigen(d, seite)

    def _vorschau_zeigen(self, d: dict, seite: int) -> None:
        pfad = d.get("datei") or ""
        if d.get("typ") == "pdf" and pfad and existiert(pfad):
            self._pdf_pfad = Path(pfad)
            self._pending_seite = seite
            self.vorschau_stack.setCurrentWidget(self.pdf_vorschau)
            self.pdf_vorschau.load_pdf(self._pdf_pfad)
            return
        # Office, Markdown, Mail - oder eine PDF, die es nicht mehr gibt: Text aus dem Index
        self._pdf_pfad = None
        self._pending_seite = None
        self._vorschau_generation += 1
        self.text_vorschau.setHtml(css(tr("<p style='color:$grau_88'>Lade Text …</p>")))
        self.vorschau_stack.setCurrentWidget(self.text_vorschau)
        thread = DokumentLaden(self.index, self._vorschau_generation, int(d["id"]),
                               self.angezeigte_abfrage or None, self)
        thread.fertig.connect(self._dokument_geladen)
        self._thread_starten(thread)

    def _vorschau_leeren(self) -> None:
        self._pdf_pfad = None
        self._pending_seite = None
        self._vorschau_generation += 1
        self.pdf_vorschau.clear()
        self.text_vorschau.clear()
        self.vorschau_stack.setCurrentWidget(self.vorschau_hinweis)
        self.titel_label.setText(tr("Kein Treffer ausgewählt"))
        self.pfad_label.setText("")
        for b in (self.open_button, self.folder_button, self.show_button, self.copy_button):
            b.setEnabled(False)
        self.folder_button.setVisible(True)
        self.eml_button.setVisible(False)
        self.anhang_button.setVisible(False)
        self.anhang_button_unten.setVisible(False)
        self.anhang_leiste.setVisible(False)

    def _pdf_seite(self, seite: int) -> None:
        """Auf eine Seite springen; ist die PDF noch nicht geladen, wird die Seite vorgemerkt."""
        if (self.pdf_vorschau.is_showing_document() and self._pdf_pfad is not None
                and self.pdf_vorschau.current_path == self._pdf_pfad):
            self.pdf_vorschau.go_to_page(max(0, int(seite) - 1))
            self._pending_seite = None
        else:
            self._pending_seite = seite

    def _pdf_geladen(self, pfad: Path) -> None:
        if self._pdf_pfad is not None and Path(pfad) == self._pdf_pfad and self._pending_seite:
            self.pdf_vorschau.go_to_page(max(0, int(self._pending_seite) - 1))
            self._pending_seite = None

    def _pdf_fehler(self, _pfad: Path, _meldung: str) -> None:
        self._pending_seite = None  # die Vorschau zeigt den Fehler selbst an

    def _dokument_geladen(self, generation: int, d, seiten) -> None:
        if generation != self._vorschau_generation:
            return
        if d is None:
            self.text_vorschau.setHtml(tr("<p>Dieses Dokument ist nicht mehr im Index.</p>"))
            return
        self.text_vorschau.setHtml(dokument_html(d, list(seiten or [])))
        if any(s.get("treffer") for s in seiten or []):
            self.text_vorschau.scrollToAnchor("treffer")
        self.vorschau_fertig.emit(int(d["id"]))

    def _aktionen_aktualisieren(self, d: dict) -> None:
        mail = d.get("typ") == "mail"
        mbox = d.get("format") == "mbox"
        self.titel_label.setText(titel_von(d) or "–")
        self.pfad_label.setText((d.get("ordner") if mbox else d.get("pfad")) or "")
        self.open_button.setEnabled(True)
        self.open_button.setText(tr("Mail öffnen") if mail else tr("Öffnen"))
        # Issue #387: wie der Menueeintrag - Mails haben keinen Ordner im Programm (Knopf weg),
        # nicht sortierbare Dateien (z. B. Markdown) zeigen den Knopf ausgegraut
        self.folder_button.setVisible(not mail)
        self.folder_button.setEnabled(not mail and ist_sortierbar(Path(d.get("datei") or "")))
        self.show_button.setEnabled(not mbox)
        self.copy_button.setEnabled(True)
        self.eml_button.setVisible(mail)
        self.eml_button.setText(tr("Als .msg speichern…") if d.get("format") == "msg" else tr("Als .eml speichern…"))
        # Issue #384: Anhangszeile bei jeder Mail mit Anhang, der Knopf nur bei PDF-Anhaengen
        pdf_anhang = Suchindex.hat_pdf_anhaenge(d)
        self.anhang_label.setText(anhang_zeile(d))
        self.anhang_leiste.setVisible(bool(anhang_zeile(d)))
        self.anhang_button.setVisible(pdf_anhang)
        self.anhang_button_unten.setVisible(pdf_anhang)
        self.meldung_label.setVisible(False)

    # ------------------------------------------------------------------ Aktionen

    def _mit_aktuellem(self, aktion) -> None:
        if self._aktuelle is not None:
            aktion(self._aktuelle.dok)

    def _meldung(self, text: str) -> None:
        self.meldung_label.setText(text)
        self.meldung_label.setVisible(True)
        self._meldung_timer.start()

    def _aktionen_menue(self, d: dict) -> QMenu:
        """Kontextmenue eines Treffers (ohne exec, auch fuer Tests)."""
        menue = QMenu(self)
        menue.addAction(tr("Mail öffnen") if d.get("typ") == "mail" else tr("Öffnen"), lambda: self._oeffnen(d))
        if d.get("typ") != "mail" and ist_sortierbar(Path(d.get("datei") or "")):
            # Im Programm: Ordner in "PDFs" oeffnen, Datei auswaehlen (umbenennen/verschieben)
            menue.addAction(tr("📂 Im Ordner anzeigen"), lambda: self._im_ordner_anzeigen(d))
        if d.get("format") != "mbox":
            menue.addAction(tr("Im {0} zeigen").format(file_manager_name()), lambda: self._im_dateimanager_zeigen(d))
        menue.addAction(tr("Pfad kopieren"), lambda: self._pfad_kopieren(d))
        if d.get("typ") == "mail":
            speichern = tr("Als .msg speichern…") if d.get("format") == "msg" else tr("Als .eml speichern…")
            menue.addAction(speichern, lambda: self._eml_speichern(d))
        if Suchindex.hat_pdf_anhaenge(d):
            menue.addAction(tr("PDF-Anhänge in den Scan-Ordner legen"), lambda: self._anhaenge_in_scan_ordner(d))
        # Issue #602: ein Feld fuer alle markierten Treffer setzen
        markiert = self.markierte_karten()
        if len(markiert) > 1 and any(k.dok is d for k in markiert):
            pfade = [Path(k.dok["datei"]) for k in markiert if k.dok.get("typ") != "mail" and k.dok.get("datei")]
            anzahl_pdf = sum(p.suffix.lower() == ".pdf" for p in pfade)  # wie im Fenster: nur PDFs
            menue.addSeparator()
            aktion = menue.addAction(tr("Feld für alle setzen ({anzahl})…").format(anzahl=anzahl_pdf),
                                     lambda: self.feld_fuer_alle_requested.emit(pfade))
            aktion.setEnabled(anzahl_pdf > 0)
        return menue

    def _kontextmenue_zeigen(self, karte: TrefferKarte, pos: QPoint) -> None:
        if karte in self._markiert:
            # Rechtsklick in die Mehrfachauswahl: Markierung bleibt, die Karte wird gezeigt
            self._markiert.remove(karte)
            if self._aktuelle is not None and not sip.isdeleted(self._aktuelle):
                self._markiert.append(self._aktuelle)
            self._auswaehlen(karte)
            for k in self._markiert:
                k.set_ausgewaehlt(True)
        elif karte is not self._aktuelle:
            self._markierung_aufheben()
            self._auswaehlen(karte)
        self._aktionen_menue(karte.dok).exec(pos)

    def _oeffnen(self, d: dict) -> None:
        """PDFs nach Einstellung (Hauptfenster), sonst Standardprogramm; Mails im Originalformat."""
        if d.get("typ") == "mail":
            try:
                pfad = self.index.mail_als_eml(d)
            except OSError as e:
                self._meldung(tr("Die Mail konnte nicht gelesen werden: {e}").format(e=e))
                return
            open_with_default_app(pfad)
            return
        pfad = d.get("datei") or ""
        if not pfad or not existiert(pfad):
            self._meldung(fehlt_meldung(pfad))
            return
        if d.get("typ") == "pdf":
            self.open_pdf_requested.emit(Path(pfad))
        else:
            open_with_default_app(pfad)

    def _im_ordner_anzeigen(self, d: dict) -> None:
        """Treffer im Programm zeigen: Ordner in "PDFs" oeffnen, Datei auswaehlen."""
        pfad = d.get("datei") or ""
        if not pfad or not existiert(pfad):
            self._meldung(fehlt_meldung(pfad))
            return
        self.im_ordner_anzeigen_requested.emit(Path(pfad))

    def _im_dateimanager_zeigen(self, d: dict) -> None:
        pfad = d.get("datei") or ""
        if not pfad or not existiert(pfad):
            self._meldung(fehlt_meldung(pfad))
            return
        im_dateimanager_zeigen(pfad)

    def _pfad_kopieren(self, d: dict) -> None:
        QApplication.clipboard().setText(d.get("pfad") or "")
        self._meldung(tr("Pfad kopiert."))

    def _eml_speichern(self, d: dict) -> None:
        endung = ".msg" if d.get("format") == "msg" else ".eml"
        vorschlag = str(Path.home() / (Suchindex.eml_dateiname(titel_von(d)) + endung))
        ziel, _ = QFileDialog.getSaveFileName(self, tr("Mail speichern"), vorschlag, tr("E-Mail (*{endung})").format(endung=endung))
        if not ziel:
            return
        try:
            quelle = self.index.mail_als_eml(d)
            Path(ziel).write_bytes(Path(quelle).read_bytes())
        except OSError as e:
            self._meldung(tr("Speichern fehlgeschlagen: {e}").format(e=e))
            return
        self._meldung(tr("Gespeichert: {ziel}").format(ziel=ziel))

    def _anhaenge_in_scan_ordner(self, d: dict) -> None:
        """PDF-Anhaenge der Mail in den Scan-Ordner kopieren; die Ordner-Beobachtung macht Kacheln daraus (Issue #327)."""
        ordner = self.config.get_scan_folder() if self.config is not None else None
        if ordner is None or not ist_ordner(ordner):
            if ordner is not None and not erreichbar(ordner):
                self._meldung(tr("Der Scan-Ordner liegt auf einem Netzlaufwerk, das gerade nicht erreichbar ist."))
                return
            self._meldung(tr("Kein Scan-Ordner eingestellt oder der Ordner fehlt."))
            return
        try:
            abgelegt = anhaenge_ablegen(self.index.mail_pdf_anhaenge(d), ordner)
        except Exception as e:  # Mail unlesbar, Ordner schreibgeschuetzt, defekte .msg ...
            self._meldung(tr("Die Anhänge konnten nicht abgelegt werden: {e}").format(e=e))
            return
        if not abgelegt:
            self._meldung(tr("Die Mail enthält keine PDF-Anhänge."))
        elif len(abgelegt) == 1:
            self._meldung(tr("1 Anhang in den Scan-Ordner gelegt: {name}").format(name=abgelegt[0].name))
        else:
            self._meldung(tr("{anzahl} Anhänge in den Scan-Ordner gelegt").format(anzahl=len(abgelegt)))

    def _hilfe_zeigen(self) -> None:
        QMessageBox.information(self, tr("So wird gesucht"), HILFE_HTML)

    # ------------------------------------------------------------------ Indexstand und Laeufe

    def refresh_status(self) -> None:
        """Indexstand im Hintergrund lesen (nur wenn die Suche eingerichtet ist)."""
        if self.index is None or not self.konfig.aktiv or self._status_laeuft:
            return
        self._status_laeuft = True
        thread = StatusAbfrage(self.index, self)
        thread.fertig.connect(self._status_da)
        self._thread_starten(thread)

    def _status_da(self, st: dict) -> None:
        self._status_laeuft = False
        # Beim Wechsel der Einstellungen kann die alte Abfrage noch unterwegs sein.
        if not self.konfig.aktiv:
            return
        if isinstance(self.sender(), StatusAbfrage) and self.sender().index is not self.index:
            self.refresh_status()
            return
        if self._nachlauf_timer.isActive() and not (st or {}).get("laeuft"):
            return  # Startmeldung bis zur ersten Abfrage nach dem Anlaufen behalten
        self.status = dict(st or {})
        self._werte_fuellen(self.status.get("werte"))
        laeuft = bool(self.status.get("laeuft"))
        if not laeuft and not self._nachlauf_timer.isActive():
            self._lauf_geklickt = None
        self._status_zeigen()
        aktiv = bool(self.konfig and self.konfig.aktiv)
        self.index_button.setEnabled(aktiv and not laeuft)
        self.index_all_button.setEnabled(aktiv and not laeuft)
        self.anhalten_button.setVisible(laeuft)
        if not laeuft:
            self.anhalten_button.setEnabled(True)
        if laeuft:
            self._status_timer.start()
            self._uhr_timer.start()
        else:
            self._status_timer.stop()
            self._uhr_timer.stop()
        self.status_aktualisiert.emit(self.status)

    def _status_zeigen(self) -> None:
        self._uhr_text = status_zeile(self.status, datetime.now(), self._lauf_geklickt)
        self.status_label.setText(self._uhr_text)

    def _uhr_tick(self) -> None:
        """Stoppuhr weiterzaehlen; eine andere Meldung in der Zeile (z. B. „hält an“) bleibt stehen."""
        if self.status.get("laeuft") and self.status_label.text() == self._uhr_text:
            self._status_zeigen()

    def _lauf_starten(self, nur_prioritaet: bool) -> None:
        """Indexlauf als eigenen Prozess starten (``pdfsm-dienst index --hintergrund``)."""
        if self.index is None or not self.konfig.aktiv:
            self.status_label.setText(tr("Dokumentensuche ausgeschaltet (Einstellungen > Suche)."))
            return
        try:
            prozess = self.index.lauf_starten(nur_prioritaet=nur_prioritaet)
        except OSError as e:
            self.status_label.setText(tr("Der Indexlauf konnte nicht gestartet werden: {e}").format(e=e))
            return
        if prozess is None:
            self.status_label.setText(tr("Ein Indexlauf läuft bereits."))
        else:
            self.status_label.setText(tr("Indexlauf gestartet – die Vorrang-Ordner werden im Hintergrund eingelesen …")
                if nur_prioritaet
                else tr("Indexlauf gestartet – alle Ordner werden im Hintergrund eingelesen …"))
            self._lauf_geklickt = datetime.now()
        self.index_button.setEnabled(False)
        self.index_all_button.setEnabled(False)
        self._status_timer.start()
        self._nachlauf_timer.start()

    def _lauf_anhalten(self) -> None:
        """Den laufenden Lauf anhalten (z. B. das Nachtragen der Textebene im Altbestand)."""
        if self.index is None:
            return
        try:
            angehalten = self.index.lauf_anhalten()
        except OSError as e:
            self._meldung(tr("Der Lauf konnte nicht angehalten werden: {e}").format(e=e))
            return
        if angehalten:
            self.anhalten_button.setEnabled(False)
            self.status_label.setText(tr("Der Indexlauf hält an, sobald die laufenden Aufträge fertig sind – "
                                      "der nächste Lauf setzt fort …"))
        else:
            self.refresh_status()

    def _web_oeffnen(self) -> None:
        """Browser-Oberfläche öffnen; läuft sie noch nicht, wird sie gestartet und öffnet den Browser selbst."""
        if self.index is None:
            return
        if self.index.web_erreichbar():
            adresse_oeffnen(self.index.web_adresse())
            return
        try:
            self.index.web_starten(oeffnen=True)
        except OSError as e:
            self._meldung(tr("Die Browser-Oberfläche konnte nicht gestartet werden: {e}").format(e=e))
            return
        self.status_label.setText(tr("Die Browser-Oberfläche wird gestartet …"))
        QTimer.singleShot(WEB_PRUEFEN_MS, self._web_pruefen)

    def _web_pruefen(self) -> None:
        """Nach dem Start: antwortet die Oberfläche? Sonst ist der Port belegt oder Flask fehlt."""
        if self.index is None or self.index.web_erreichbar():
            return
        self._meldung(tr(
            "Die Browser-Oberfläche antwortet nicht. Ist Port {web_port} von einem anderen "
            "Programm belegt? Der Port lässt sich unter Einstellungen > Suche ändern."
        ).format(web_port=self.konfig.web_port))

    # ------------------------------------------------------------------ Tastatur

    def eventFilter(self, obj, event):  # noqa: N802 (Qt-API)
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if obj is self.search_edit and key == Qt.Key.Key_Down and self._karten:
                self._auswahl_bewegen(1)
                return True
            if obj is self.treffer_scroll:
                if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                    self._auswahl_bewegen(1 if key == Qt.Key.Key_Down else -1)
                    return True
                if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self._aktuelle is not None:
                    self._oeffnen(self._aktuelle.dok)
                    return True
        return super().eventFilter(obj, event)
