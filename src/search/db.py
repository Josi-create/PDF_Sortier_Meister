"""SQLite-Datenbank der Dokumentensuche: Schema, Speichern, Suchen.

Uebernommen aus PDFsuche (``db.py``). Das Schema ist in
``docs/SUCHE_ARCHITEKTUR.md`` beschrieben. Version 1 stammt aus PDFsuche;
Version 2 (Phase 5 der Integration) ergaenzt **additiv und in-place** den
OCR-Cache nach Bildinhalt (``ocr_cache``, ``seiten.bild_hash``) und die
PDFSM-Metadaten in ``dokumente`` (``pdf_id``, ``korrespondent``, ``kategorie``,
``steuerjahr``, ``betrag``, ``buchungsdatum``, ``zusammenfassung``,
``schlagwoerter``, ``metadaten_quelle``) samt ``metadaten_fts``. Die Version
wird an der Struktur erkannt (``schema_stand``), weil das alte PDFsuche
``meta.schema_version`` bei jedem Start auf 1 zuruecksetzt.

Alle Funktionen arbeiten auf einer ``sqlite3.Connection`` aus ``verbinde()``.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from src.core.sortierung import datum_aus_namen
from src.i18n import tr
from src.search import suchfelder

SCHEMA_VERSION = 2

# Sortierung nach dem Datum am Anfang des Dateinamens (Issue #352, wie die Kacheln in #296)
NAMENSDATUM_SORTIERUNGEN = ("namensdatum_neu", "namensdatum_alt")

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    schluessel TEXT PRIMARY KEY,
    wert       TEXT
);

CREATE TABLE IF NOT EXISTS dokumente (
    id           INTEGER PRIMARY KEY,
    pfad         TEXT NOT NULL UNIQUE COLLATE NOCASE, -- Dateipfad; bei Mails aus mbox: "<mbox>#<offset>"
    datei        TEXT NOT NULL COLLATE NOCASE,        -- echte Datei auf der Platte (bei mbox die mbox-Datei)
    name         TEXT NOT NULL,                       -- Dateiname bzw. Mail-Betreff
    ordner       TEXT NOT NULL,                       -- Ordner bzw. Thunderbird-Postfach
    typ          TEXT NOT NULL,                       -- 'pdf' | 'md' | 'mail' | 'office'
    format       TEXT NOT NULL,                       -- 'pdf' | 'md' | 'eml' | 'msg' | 'mbox' | 'docx' | ...
    groesse      INTEGER,                             -- Bytes
    mtime_ns     INTEGER,                             -- Aenderungszeit der Datei (ns)
    datum        REAL,                                -- Unix-Zeit: Mail-Datum bzw. Aenderungsdatum
    seiten       INTEGER,                             -- Seitenzahl (PDF) bzw. Tabellenblaetter, sonst 1
    textstatus   TEXT NOT NULL,                       -- siehe docs/SUCHE_ARCHITEKTUR.md
    ocr_seiten   INTEGER NOT NULL DEFAULT 0,          -- Anzahl per OCR erkannter Seiten
    prioritaet   INTEGER NOT NULL DEFAULT 9,          -- 0 = erster Vorrang-Ordner, 9 = Rest
    titel        TEXT,
    autor        TEXT,
    mail_von     TEXT,
    mail_an      TEXT,
    mail_datum   TEXT,                                -- ISO 8601
    mail_betreff TEXT,
    mail_anhaenge TEXT,                               -- Dateinamen der Anhaenge, durch " | " getrennt
    mbox_offset  INTEGER,
    mbox_laenge  INTEGER,
    fehler       TEXT,
    indiziert_am TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_dok_datei  ON dokumente(datei);
CREATE INDEX IF NOT EXISTS ix_dok_status ON dokumente(textstatus, prioritaet);
CREATE INDEX IF NOT EXISTS ix_dok_typ    ON dokumente(typ, datum);
CREATE INDEX IF NOT EXISTS ix_dok_ordner ON dokumente(ordner);

CREATE TABLE IF NOT EXISTS seiten (
    id     INTEGER PRIMARY KEY,
    dok_id INTEGER NOT NULL REFERENCES dokumente(id) ON DELETE CASCADE,
    seite  INTEGER NOT NULL,     -- 1-basiert
    quelle TEXT NOT NULL,        -- 'text' | 'ocr' | 'ohne_text' (wartet auf OCR) | 'ocr_fehler'
    text   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_seiten_dok ON seiten(dok_id, seite);

CREATE VIRTUAL TABLE IF NOT EXISTS seiten_fts USING fts5(
    text, content='seiten', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS seiten_ai AFTER INSERT ON seiten BEGIN
    INSERT INTO seiten_fts(rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS seiten_ad AFTER DELETE ON seiten BEGIN
    INSERT INTO seiten_fts(seiten_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
CREATE TRIGGER IF NOT EXISTS seiten_au AFTER UPDATE OF text ON seiten BEGIN
    INSERT INTO seiten_fts(seiten_fts, rowid, text) VALUES ('delete', old.id, old.text);
    INSERT INTO seiten_fts(rowid, text) VALUES (new.id, new.text);
END;

CREATE VIRTUAL TABLE IF NOT EXISTS dokumente_fts USING fts5(
    name, ordner, content='dokumente', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS dok_ai AFTER INSERT ON dokumente BEGIN
    INSERT INTO dokumente_fts(rowid, name, ordner) VALUES (new.id, new.name, new.ordner);
END;
CREATE TRIGGER IF NOT EXISTS dok_ad AFTER DELETE ON dokumente BEGIN
    INSERT INTO dokumente_fts(dokumente_fts, rowid, name, ordner) VALUES ('delete', old.id, old.name, old.ordner);
END;
CREATE TRIGGER IF NOT EXISTS dok_au AFTER UPDATE OF name, ordner ON dokumente BEGIN
    INSERT INTO dokumente_fts(dokumente_fts, rowid, name, ordner) VALUES ('delete', old.id, old.name, old.ordner);
    INSERT INTO dokumente_fts(rowid, name, ordner) VALUES (new.id, new.name, new.ordner);
END;

CREATE TABLE IF NOT EXISTS mbox_stand (
    datei     TEXT PRIMARY KEY COLLATE NOCASE,
    groesse   INTEGER NOT NULL,     -- bis hierher gelesen (Byte-Offset)
    mtime_ns  INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS laeufe (
    id        INTEGER PRIMARY KEY,
    beginn    TEXT NOT NULL,
    ende      TEXT,
    status    TEXT NOT NULL,      -- 'laeuft' | 'fertig' | 'abgebrochen' | 'fehler'
    phase     TEXT,
    statistik TEXT                -- JSON
);

-- Bequeme Sicht: ein Datensatz pro Dokument mit Volltext (Seiten durch Seitenvorschub getrennt)
CREATE VIEW IF NOT EXISTS v_dokument_text AS
    SELECT d.id, d.pfad, d.datei, d.name, d.typ, d.textstatus, d.datum,
           group_concat(s.text, char(12)) AS volltext
    FROM dokumente d LEFT JOIN (SELECT * FROM seiten ORDER BY dok_id, seite) s ON s.dok_id = d.id
    GROUP BY d.id;
"""

# Version 2: additiv, idempotent (``ergaenze_schema``); Spalten kommen per ALTER TABLE dazu
V2_SPALTEN = {
    "pdf_id": "TEXT",            # stabile Kennung aus der pdfs-Tabelle von PDFSM
    "korrespondent": "TEXT",
    "kategorie": "TEXT",
    "steuerjahr": "TEXT",
    "betrag": "REAL",            # brutto
    "buchungsdatum": "TEXT",     # ISO
    "zusammenfassung": "TEXT",
    "schlagwoerter": "TEXT",
    "metadaten_quelle": "TEXT",  # 'pdf' = beim Indizieren aus der Datei gelesen, 'pdfsm' = von PDFSM gesetzt (Vorrang)
    "textebene_am": "TEXT",      # Phase 5b: OCR-Textebene in die PDF geschrieben (ISO-Zeit); NULL = nein
    "textebene_grund": "TEXT",   # Phase 5b: warum (noch) nicht, z. B. 'signiert', 'gesperrt' (textebene.py)
    "ocr_lesbar_alle": "INTEGER",  # Issue #47: Zeichen aller von OCR erkannten Woerter (extract.lesbarkeit); NULL = nicht gemessen
    "ocr_lesbar_gut": "INTEGER",   # Issue #47: davon die sicher erkannten (Konfidenz ab LAGE_KONFIDENZ)
    "notiz": "TEXT",             # Issue #298: eigene Notiz des Nutzers zum Dokument
}
# Spalten des OCR-Caches, die nach dem ersten Stand von Version 2 dazukamen (Phase 5b)
OCR_CACHE_SPALTEN = {
    "ebene": "BLOB",             # reine Text-PDF von Tesseract fuer die unsichtbare Textebene
    "ebene_am": "TEXT",          # wann sie entstand (Aufbewahrung, textebene.aufraeumen)
    "drehung": "INTEGER",        # Issue #151: Lage von Text und Text-PDF (90/180/270 im Uhrzeigersinn); NULL = wie angezeigt
    "drehen": "INTEGER",         # Issue #151: 1 = diese Drehung in die PDF schreiben (bei der OCR vorgemerkt)
}
# Spalten des Protokolls, die nach Phase 5b dazukamen
PROTOKOLL_SPALTEN = {
    "gedreht": "TEXT",           # Issue #151: gedrehte Seiten, z. B. "1:180,3:90"
    "gerade": "TEXT",            # Issue #165: gerade ausgerichtete Seiten mit Winkel, z. B. "1:-1.75"
}
# Issue #245: Pruefsumme des Dateiinhalts fuer den Hinweis auf doppelte Dateien. Bewusst nicht in
# V2_SPALTEN (die Schema-Version haengt daran) und nicht in DOK_FELDER: der Lauf traegt sie nach.
PRUEFSUMME_SPALTEN = {
    "pruefsumme": "TEXT",        # BLAKE2b (16 Byte, hex) ueber die Datei (src.core.duplikate.pruefsumme)
    "pruefsumme_stand": "TEXT",  # "<Groesse>:<Aenderungszeit ns>" der Datei, zu der sie gehoert; sonst gilt sie nicht
    # Issue #307: Groesse und Pruefsumme des Originals einer PDF, wie sie in der Datei vermerkt sind
    # (src.core.duplikate.ORIGINAL_SCHLUESSEL); gelten, solange die Datei sie traegt
    "original_groesse": "INTEGER",
    "original_pruefsumme": "TEXT",
}
# Issues #393 und #592: Frist aus dem Dokument und eigene Wiedervorlage. Wie die Pruefsumme nicht in V2_SPALTEN (die Schema-Version haengt
# daran); ``ergaenze_schema`` legt die Spalten an, ein noch nicht ergaenzter Index hat sie nicht.
WIEDERVORLAGE_SPALTEN = {
    "wiedervorlage": "TEXT",
    "wiedervorlage_notiz": "TEXT",
}
FRIST_SPALTEN = {
    "frist": "TEXT",             # Tag, bis zu dem etwas zu tun ist (ISO JJJJ-MM-TT)
    "frist_text": "TEXT",        # kurzer Text dazu, z. B. "Einspruch bis"
}
# Issue #593: Standort des Papier-Originals (z. B. "Ordner 7, Keller"); wie die Frist nicht in V2_SPALTEN
STANDORT_SPALTEN = {
    "standort": "TEXT",
}
METADATEN_FELDER = ("korrespondent", "kategorie", "steuerjahr", "betrag", "buchungsdatum", "zusammenfassung",
                    "schlagwoerter", "notiz", "frist", "frist_text", "standort", "wiedervorlage", "wiedervorlage_notiz")
_META_FTS = "korrespondent, kategorie, zusammenfassung, schlagwoerter, notiz"
_META_FTS_NEU = ", ".join(f"coalesce(new.{f}, '')" for f in _META_FTS.split(", "))
_META_FTS_ALT = ", ".join(f"coalesce(old.{f}, '')" for f in _META_FTS.split(", "))

SCHEMA_V2 = f"""
CREATE TABLE IF NOT EXISTS ocr_cache (
    bild_hash TEXT PRIMARY KEY,   -- BLAKE2b (16 Byte, hex) ueber die Bild-Streams einer Seite
    text      TEXT NOT NULL,
    sprachen  TEXT,
    dpi       INTEGER,
    erstellt  TEXT,
    ebene     BLOB,               -- Phase 5b: Text-PDF fuer die Textebene (nur, solange sie gebraucht wird)
    ebene_am  TEXT,
    drehung   INTEGER,            -- Issue #151: Text und Text-PDF stammen aus der um so viel gedrehten Seite
    drehen    INTEGER             -- Issue #151: 1 = diese Drehung in die PDF schreiben
);
CREATE INDEX IF NOT EXISTS ix_seiten_hash      ON seiten(bild_hash);
CREATE INDEX IF NOT EXISTS ix_dok_pdf_id       ON dokumente(pdf_id);
CREATE INDEX IF NOT EXISTS ix_dok_steuerjahr   ON dokumente(steuerjahr);
CREATE INDEX IF NOT EXISTS ix_dok_korrespondent ON dokumente(korrespondent);
CREATE INDEX IF NOT EXISTS ix_dok_kategorie    ON dokumente(kategorie);

-- Phase 5b: jede Aenderung einer PDF durch die Textebene, mit Sicherungskopie zum Rueckgaengigmachen
CREATE TABLE IF NOT EXISTS textebene_protokoll (
    id               INTEGER PRIMARY KEY,
    dok_id           INTEGER,     -- kein Fremdschluessel: der Eintrag bleibt, wenn das Dokument verschwindet
    pfad             TEXT NOT NULL,
    am               TEXT NOT NULL,
    seiten           TEXT,        -- Seiten mit neuer Textebene, z. B. "1,2,5"
    sicherung        TEXT,        -- Sicherungskopie des Originals; NULL = abgelaufen bzw. nach Rueckgaengig entfernt
    groesse_vorher   INTEGER,
    mtime_ns_vorher  INTEGER,
    groesse_nachher  INTEGER,
    mtime_ns_nachher INTEGER,
    status           TEXT NOT NULL,   -- 'geschrieben' | 'rueckgaengig'
    rueckgaengig_am  TEXT,
    gedreht          TEXT,        -- Issue #151: gedrehte Seiten, z. B. "1:180,3:90"
    gerade           TEXT         -- Issue #165: gerade ausgerichtete Seiten mit Winkel, z. B. "1:-1.75"
);
CREATE INDEX IF NOT EXISTS ix_textebene_dok ON textebene_protokoll(dok_id);

-- Issue #165: gemessene Schraeglage schief gescannter Seiten, am Bild-Hash wie der OCR-Cache
CREATE TABLE IF NOT EXISTS schraeglage (
    bild_hash TEXT PRIMARY KEY,
    winkel    REAL NOT NULL,      -- Grad gegen den Uhrzeigersinn, um die die angezeigte Seite gerade steht
    gerade    INTEGER NOT NULL DEFAULT 0,  -- 1 = zum Ausrichten vorgemerkt; 0 = erledigt (auch nach Rueckgaengig)
    erkannt   TEXT
);
CREATE INDEX IF NOT EXISTS ix_schraeglage_gerade ON schraeglage(bild_hash) WHERE gerade = 1;

-- Issue #553: Verschiebungen, die die Oberflaeche gemeldet hat. Ein laufender Indexlauf kennt die
-- Dateien noch unter ihrem alten Pfad und zieht sie hiermit nach; er leert die Tabelle zu Beginn.
CREATE TABLE IF NOT EXISTS verschiebungen (
    id   INTEGER PRIMARY KEY,
    alt  TEXT NOT NULL,
    neu  TEXT NOT NULL,
    am   TEXT
);

CREATE VIRTUAL TABLE IF NOT EXISTS metadaten_fts USING fts5(
    {_META_FTS}, content='dokumente', content_rowid='id',
    tokenize="unicode61 remove_diacritics 2"
);
CREATE TRIGGER IF NOT EXISTS meta_ai AFTER INSERT ON dokumente BEGIN
    INSERT INTO metadaten_fts(rowid, {_META_FTS}) VALUES (new.id, {_META_FTS_NEU});
END;
CREATE TRIGGER IF NOT EXISTS meta_ad AFTER DELETE ON dokumente BEGIN
    INSERT INTO metadaten_fts(metadaten_fts, rowid, {_META_FTS}) VALUES ('delete', old.id, {_META_FTS_ALT});
END;
CREATE TRIGGER IF NOT EXISTS meta_au AFTER UPDATE OF {_META_FTS} ON dokumente BEGIN
    INSERT INTO metadaten_fts(metadaten_fts, rowid, {_META_FTS}) VALUES ('delete', old.id, {_META_FTS_ALT});
    INSERT INTO metadaten_fts(rowid, {_META_FTS}) VALUES (new.id, {_META_FTS_NEU});
END;
"""

# Statuswerte, die bedeuten "Text vollstaendig im Index"
FERTIG = ("text", "ocr", "leer")
# Statuswerte, bei denen der vorhandene Text verwendbar ist (ggf. unvollstaendig)
VERWENDBAR = FERTIG + ("ocr_teilweise", "ocr_ausstehend")
# 'ausstehend': von PDFSM nur mit Metadaten angelegt, Text liest der naechste Lauf (Groesse/mtime fehlen)


def jetzt() -> str:
    return datetime.now().isoformat(timespec="seconds")


def verbinde(pfad: str | Path, nur_lesen: bool = False) -> sqlite3.Connection:
    """Verbindung oeffnen. Schreibend: WAL-Modus, Ordner wird angelegt. Lesend: ``mode=ro``."""
    pfad = str(pfad)
    if nur_lesen:
        uri = Path(pfad).resolve().as_uri() + "?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=30, check_same_thread=False)
    else:
        Path(pfad).parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(pfad, timeout=60, check_same_thread=False)
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=30000")
    con.row_factory = sqlite3.Row
    return con


def init(con: sqlite3.Connection) -> None:
    """Schema anlegen (neue Datenbank) bzw. eine Version-1-Datenbank additiv auf Version 2 bringen."""
    con.executescript(SCHEMA)
    ergaenze_schema(con)


def _spalten(con, tabelle: str) -> set[str]:
    return {r[1] for r in con.execute(f"PRAGMA table_info({tabelle})")}


def _tabelle_vorhanden(con, name: str) -> bool:
    return con.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (name,)).fetchone() is not None


def schema_stand(con) -> int:
    """Schema-Version an der Struktur erkennen: 0 (leer), 1 (PDFsuche) oder 2 (mit OCR-Cache und Metadaten)."""
    spalten = _spalten(con, "dokumente")
    if not spalten:
        return 0
    if (set(V2_SPALTEN) <= spalten and "bild_hash" in _spalten(con, "seiten")
            and set(OCR_CACHE_SPALTEN) <= _spalten(con, "ocr_cache")
            and set(_META_FTS.split(", ")) <= _spalten(con, "metadaten_fts")
            and set(PROTOKOLL_SPALTEN) <= _spalten(con, "textebene_protokoll")
            and _tabelle_vorhanden(con, "schraeglage")):
        return 2
    return 1


def ergaenze_schema(con) -> bool:
    """Version 2 additiv und idempotent ergaenzen (Spalten nur, wenn sie fehlen; Tabellen ``IF NOT EXISTS``).

    Kein Neuaufbau, keine OCR geht verloren; auch bei 3 GB unter einer Sekunde.
    Liefert True, wenn etwas geaendert wurde.
    """
    geaendert = False
    spalten = _spalten(con, "dokumente")
    for name, typ in V2_SPALTEN.items():
        if name not in spalten:
            con.execute(f"ALTER TABLE dokumente ADD COLUMN {name} {typ}")
            geaendert = True
    for name, typ in (*PRUEFSUMME_SPALTEN.items(), *FRIST_SPALTEN.items(), *STANDORT_SPALTEN.items(),
                      *WIEDERVORLAGE_SPALTEN.items()):
        if name not in spalten:
            con.execute(f"ALTER TABLE dokumente ADD COLUMN {name} {typ}")
            geaendert = True
    for feld in ("mail_id", "mail_abdruck"):
        if feld not in spalten:
            con.execute(f"ALTER TABLE dokumente ADD COLUMN {feld} TEXT")
            geaendert = True
        con.execute(f"CREATE INDEX IF NOT EXISTS ix_dok_{feld} ON dokumente({feld}) "
                    f"WHERE {feld} IS NOT NULL")
    # Issue #245: Dokumente gleicher Groesse schnell finden (nur sie koennen inhaltsgleich sein)
    con.execute("CREATE INDEX IF NOT EXISTS ix_dok_groesse ON dokumente(groesse)")
    con.execute("CREATE INDEX IF NOT EXISTS ix_dok_original_groesse ON dokumente(original_groesse)")
    # Issue #393: "Frist in den naechsten 30 Tagen" - nur die wenigen Dokumente mit Frist ansehen
    con.execute("CREATE INDEX IF NOT EXISTS ix_dok_frist ON dokumente(frist) WHERE frist IS NOT NULL")
    con.execute("CREATE INDEX IF NOT EXISTS ix_dok_wiedervorlage ON dokumente(wiedervorlage) "
                "WHERE wiedervorlage IS NOT NULL")
    if "bild_hash" not in _spalten(con, "seiten"):
        con.execute("ALTER TABLE seiten ADD COLUMN bild_hash TEXT")
        geaendert = True
    if _tabelle_vorhanden(con, "ocr_cache"):
        cache_spalten = _spalten(con, "ocr_cache")
        for name, typ in OCR_CACHE_SPALTEN.items():
            if name not in cache_spalten:
                con.execute(f"ALTER TABLE ocr_cache ADD COLUMN {name} {typ}")
                geaendert = True
    fts_neu = not _tabelle_vorhanden(con, "metadaten_fts")
    if not fts_neu and not set(_META_FTS.split(", ")) <= _spalten(con, "metadaten_fts"):
        # Issue #298: Spalte "notiz" im Metadaten-Index - Tabelle und Trigger neu anlegen; der Inhalt
        # steht in "dokumente" (content=) und wird unten neu aufgebaut, nur Metadaten, schnell
        con.executescript("DROP TRIGGER IF EXISTS meta_ai; DROP TRIGGER IF EXISTS meta_ad; "
                          "DROP TRIGGER IF EXISTS meta_au; DROP TABLE metadaten_fts;")
        fts_neu = True
    if not _tabelle_vorhanden(con, "textebene_protokoll"):
        geaendert = True
    con.executescript(SCHEMA_V2)
    protokoll_spalten = _spalten(con, "textebene_protokoll")
    for name, typ in PROTOKOLL_SPALTEN.items():
        if name not in protokoll_spalten:
            con.execute(f"ALTER TABLE textebene_protokoll ADD COLUMN {name} {typ}")
            geaendert = True
    # Offene Textebenen im Cache schnell finden (Phase 5b); nach SCHEMA_V2, die Spalte kommt ggf. erst per ALTER
    con.execute("CREATE INDEX IF NOT EXISTS ix_ocr_cache_ebene ON ocr_cache(ebene_am) WHERE ebene IS NOT NULL")
    # Vorgemerkte Drehungen (Issue #151) ebenso
    con.execute("CREATE INDEX IF NOT EXISTS ix_ocr_cache_drehen ON ocr_cache(drehung) WHERE drehen = 1")
    if fts_neu:
        con.execute("INSERT INTO metadaten_fts(metadaten_fts) VALUES ('rebuild')")
        geaendert = True
    if lies_meta(con, "schema_version") != str(SCHEMA_VERSION):
        setze_meta(con, "schema_version", str(SCHEMA_VERSION))
        geaendert = True
    con.commit()
    return geaendert


def setze_meta(con, schluessel: str, wert) -> None:
    con.execute(
        "INSERT OR REPLACE INTO meta VALUES (?, ?)",
        (schluessel, wert if isinstance(wert, str) else json.dumps(wert)),
    )


def lies_meta(con, schluessel: str, standard=None):
    r = con.execute("SELECT wert FROM meta WHERE schluessel = ?", (schluessel,)).fetchone()
    return r[0] if r else standard


# --------------------------------------------------------------------------- Schreiben

DOK_FELDER = (
    "pfad", "datei", "name", "ordner", "typ", "format", "groesse", "mtime_ns", "datum", "seiten",
    "textstatus", "ocr_seiten", "prioritaet", "titel", "autor", "mail_von", "mail_an", "mail_datum",
    "mail_id", "mail_abdruck", "mail_betreff", "mail_anhaenge", "mbox_offset", "mbox_laenge", "fehler", "indiziert_am",
)


def speichere(con: sqlite3.Connection, dok: dict, seiten: list[tuple[int, str, str]],
              bild_hashes: dict[int, str] | None = None) -> int:
    """Dokument anlegen oder ersetzen. ``seiten = [(seite, quelle, text), ...]``. Liefert die id.

    Die Metadatenspalten (Version 2) gehoeren nicht zu ``DOK_FELDER`` und bleiben
    beim Ersetzen erhalten (Vorrangregel fuer Werte von PDFSM). ``bild_hashes``
    (Seite -> Hash) kommt in ``seiten.bild_hash`` (OCR-Cache).
    """
    dok = {**dok, "indiziert_am": jetzt()}
    dok.setdefault("ocr_seiten", 0)
    dok.setdefault("prioritaet", 9)
    werte = [dok.get(f) for f in DOK_FELDER]
    r = con.execute("SELECT id FROM dokumente WHERE pfad = ?", (dok["pfad"],)).fetchone()
    if r:
        dok_id = r[0]
        con.execute("DELETE FROM seiten WHERE dok_id = ?", (dok_id,))
        con.execute(
            "UPDATE dokumente SET " + ", ".join(f"{f} = ?" for f in DOK_FELDER) + " WHERE id = ?",
            (*werte, dok_id),
        )
    else:
        cur = con.execute(
            f"INSERT INTO dokumente ({', '.join(DOK_FELDER)}) VALUES ({', '.join('?' * len(DOK_FELDER))})",
            werte,
        )
        dok_id = cur.lastrowid
    if seiten:
        hashes = bild_hashes or {}
        con.executemany(
            "INSERT INTO seiten (dok_id, seite, quelle, text, bild_hash) VALUES (?, ?, ?, ?, ?)",
            [(dok_id, s, q, t, hashes.get(s)) for s, q, t in seiten],
        )
    return dok_id


def pruefsumme_setzen(con, dok_id: int, summe: str, groesse: int, mtime_ns: int) -> None:
    """Pruefsumme des Dateiinhalts eintragen (Issue #245); sie gilt fuer genau diesen Stand der Datei."""
    con.execute("UPDATE dokumente SET pruefsumme = ?, pruefsumme_stand = ? WHERE id = ?",
                (summe, f"{groesse}:{mtime_ns}", dok_id))


VERSCHIEBUNGEN_HOECHSTENS = 5000   # so viele Meldungen bleiben hoechstens stehen (ohne laufenden Indexlauf)


def verschiebung_merken(con, alt: str, neu: str) -> None:
    """Gemeldete Verschiebung fuer einen laufenden Indexlauf festhalten (Issue #553)."""
    cur = con.execute("INSERT INTO verschiebungen (alt, neu, am) VALUES (?, ?, ?)", (alt, neu, jetzt()))
    con.execute("DELETE FROM verschiebungen WHERE id <= ?", (cur.lastrowid - VERSCHIEBUNGEN_HOECHSTENS,))


def verschiebungen_seit(con, nach_id: int) -> list[tuple[int, str, str]]:
    """Gemeldete Verschiebungen mit einer Nummer groesser ``nach_id``: ``[(id, alt, neu), ...]``."""
    try:
        return [tuple(r) for r in con.execute(
            "SELECT id, alt, neu FROM verschiebungen WHERE id > ? ORDER BY id", (nach_id,))]
    except sqlite3.OperationalError:
        return []


def pruefsumme_fehlt(con) -> list[dict]:
    """Dateien ohne gueltige Pruefsumme, die ihre Groesse mit einer anderen teilen (Issue #531).

    Nur diese koennen doppelt sein (``doppelte_kandidaten``); dazu zaehlen auch
    Dateien so gross wie das vermerkte Original einer anderen PDF (Issue #307).
    Postfach-Eintraege und Dateien, die nur mit Namen im Index stehen (Cloud, leer, zu gross),
    fehlen. Je Datei ``{"id", "pfad", "groesse", "mtime_ns"}``, nach Vorrang und Pfad.
    """
    try:
        zeilen = con.execute(
            """
            WITH dateien AS (
                SELECT id, pfad, groesse, mtime_ns, prioritaet, pruefsumme, pruefsumme_stand FROM dokumente
                 WHERE (typ != 'mail' OR format IN ('eml','msg')) AND format != 'mbox' AND groesse > 0 AND mtime_ns IS NOT NULL
                   AND textstatus NOT IN ('cloud', 'leer', 'zu_gross', 'ausstehend')
            ), geteilt AS (
                SELECT groesse FROM dateien GROUP BY groesse HAVING COUNT(*) > 1
                UNION
                SELECT original_groesse FROM dokumente
                 WHERE original_groesse IS NOT NULL AND original_pruefsumme IS NOT NULL
            )
            SELECT id, pfad, groesse, mtime_ns FROM dateien
             WHERE groesse IN (SELECT groesse FROM geteilt)
               AND (pruefsumme IS NULL OR pruefsumme_stand IS NOT (groesse || ':' || mtime_ns))
             ORDER BY prioritaet, pfad
            """).fetchall()
    except sqlite3.OperationalError:
        return []
    return [dict(r) for r in zeilen]


def original_setzen(con, dok_id: int, original: tuple[int, str] | None) -> None:
    """Groesse und Pruefsumme des Originals einer PDF eintragen oder (None) leeren (Issue #307)."""
    groesse, summe = original if original else (None, None)
    con.execute("UPDATE dokumente SET original_groesse = ?, original_pruefsumme = ? WHERE id = ?",
                (groesse, summe, dok_id))


def gleiche_groesse(con, groesse: int) -> list[dict]:
    """Dokumente mit dieser Dateigroesse als ``{"pfad", "pruefsumme", "pruefsumme_stand"}`` (Issue #245).

    Dazu kommen PDFs, deren Original so gross war (Issue #307), als
    ``{"pfad", "pruefsumme": <des Originals>, "original": True}``.
    Mails aus mbox-Dateien sind keine eigenen Dateien und fehlen. In einer
    Datenbank, die die Spalten noch nicht hat, bleiben die Pruefsummen leer.
    """
    try:
        zeilen = con.execute(
            "SELECT pfad, pruefsumme, pruefsumme_stand FROM dokumente WHERE groesse = ? AND format != 'mbox'",
            (int(groesse),)).fetchall()
    except sqlite3.OperationalError:
        zeilen = con.execute(
            "SELECT pfad, NULL AS pruefsumme, NULL AS pruefsumme_stand FROM dokumente "
            "WHERE groesse = ? AND format != 'mbox'", (int(groesse),)).fetchall()
    erg = [dict(r) for r in zeilen]
    try:
        originale = con.execute(
            "SELECT pfad, original_pruefsumme FROM dokumente WHERE original_groesse = ? "
            "AND original_pruefsumme IS NOT NULL", (int(groesse),)).fetchall()
    except sqlite3.OperationalError:
        originale = []
    erg.extend({"pfad": r[0], "pruefsumme": r[1], "original": True} for r in originale)
    return erg


def doppelte_kandidaten(con) -> list[dict]:
    """Dateien, deren Pruefsumme (oder die ihres Originals, Issue #307) im Index mehrfach vorkommt (Issue #469).

    Je Datei ``{"pfad", "pruefsumme", "pruefsumme_stand", "original_groesse", "original_pruefsumme"}``.
    Nur eigenstaendige Maildateien (EML und MSG), keine Postfach-Eintraege.
    Ob die Dateien noch so auf der Platte liegen, prueft ``src.core.duplikate.doppelte_im_index``.
    In einer Datenbank ohne die Spalten ist die Liste leer.
    """
    try:
        zeilen = con.execute(
            """
            WITH schluessel AS (
                SELECT id, pruefsumme AS summe FROM dokumente
                 WHERE (typ != 'mail' OR format IN ('eml','msg')) AND pruefsumme IS NOT NULL
                UNION
                SELECT id, original_pruefsumme FROM dokumente
                 WHERE typ != 'mail' AND original_pruefsumme IS NOT NULL
            ), mehrfach AS (
                SELECT summe FROM schluessel GROUP BY summe HAVING COUNT(*) > 1
            )
            SELECT pfad, pruefsumme, pruefsumme_stand, original_groesse, original_pruefsumme
              FROM dokumente
             WHERE id IN (SELECT id FROM schluessel WHERE summe IN (SELECT summe FROM mehrfach))
             ORDER BY pfad
            """).fetchall()
    except sqlite3.OperationalError:
        return []
    return [dict(r) for r in zeilen]


def fast_gleiche_kandidaten(con, min_zeichen: int = 200) -> list[dict]:
    """PDFs mit erkanntem Text fuer den Textvergleich der fast gleichen Dateien (Issue #566).

    Je Datei ``{"id", "pfad", "seiten", "pruefsumme", "pruefsumme_stand"}``; nur PDFs (keine
    Mails, keine Office-Dateien) mit mindestens ``min_zeichen`` Zeichen Text. In einer Datenbank
    ohne die Spalten der Pruefsummen bleiben diese leer.
    """
    sql = """
        SELECT d.id, d.pfad, d.seiten, {summe} AS pruefsumme, {stand} AS pruefsumme_stand
          FROM dokumente d JOIN seiten s ON s.dok_id = d.id
         WHERE d.typ = 'pdf' AND d.format = 'pdf' AND s.quelle IN ('text', 'ocr')
         GROUP BY d.id HAVING SUM(length(s.text)) >= ?
         ORDER BY d.pfad
    """
    try:
        zeilen = con.execute(sql.format(summe="d.pruefsumme", stand="d.pruefsumme_stand"),
                             (int(min_zeichen),)).fetchall()
    except sqlite3.OperationalError:
        zeilen = con.execute(sql.format(summe="NULL", stand="NULL"), (int(min_zeichen),)).fetchall()
    return [dict(r) for r in zeilen]


def seitentexte(con, dok_ids) -> dict[int, str]:
    """Der erkannte Text dieser Dokumente, alle Seiten zusammen: ``{id: text}`` (Issue #566)."""
    ids = [int(i) for i in dok_ids]
    texte: dict[int, list[str]] = {}
    for start in range(0, len(ids), 500):
        teil = ids[start:start + 500]
        ph = ",".join("?" * len(teil))
        for dok_id, text in con.execute(
                f"SELECT dok_id, text FROM seiten WHERE dok_id IN ({ph}) AND quelle IN ('text', 'ocr') "
                "ORDER BY dok_id, seite", teil):
            texte.setdefault(dok_id, []).append(text)
    return {k: "\n".join(v) for k, v in texte.items()}


def loesche(con: sqlite3.Connection, dok_ids) -> None:
    ids = list(dok_ids)
    for i in range(0, len(ids), 500):
        teil = ids[i:i + 500]
        ph = ",".join("?" * len(teil))
        con.execute(f"DELETE FROM seiten WHERE dok_id IN ({ph})", teil)
        con.execute(f"DELETE FROM dokumente WHERE id IN ({ph})", teil)


def _betrag(wert) -> float | None:
    """'59,99 EUR' / '1.234,50' / 59.99 -> 59.99; Unbrauchbares -> None."""
    if wert is None or wert == "":
        return None
    if isinstance(wert, (int, float)):
        return float(wert)
    s = re.sub(r"[^\d,.\-]", "", str(wert))
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _meta_wert(feld: str, wert):
    if feld == "betrag":
        return _betrag(wert)
    if wert is None:
        return None
    if feld in ("frist", "wiedervorlage"):
        # Issue #393: nur ein ganzer Tag JJJJ-MM-TT, damit Filter und Sortierung stimmen
        from src.core.fristen import als_datum
        tag = als_datum(wert)
        return tag.isoformat() if tag else None
    s = str(wert).strip()
    return s or None


def metadaten_setzen(con, dok_id: int, felder: dict, pdf_id: str | None = None, quelle: str = "pdfsm") -> bool:
    """PDFSM-Metadaten eines Dokuments setzen (nur die uebergebenen Felder; None/leer loescht).

    Vorrangregel: Werte mit Quelle ``'pdfsm'`` ueberschreibt die Quelle ``'pdf'``
    (beim Indizieren aus der Datei gelesen) nie. Liefert True, wenn geschrieben wurde.
    """
    werte = {k: _meta_wert(k, v) for k, v in (felder or {}).items() if k in METADATEN_FELDER}
    gefuellt = any(v is not None for v in werte.values())
    if quelle == "pdf":
        r = con.execute("SELECT metadaten_quelle FROM dokumente WHERE id = ?", (dok_id,)).fetchone()
        if r is None or r[0] == "pdfsm" or not gefuellt:
            return False
    elif not gefuellt:
        # Nur leere Werte: nichts ueberschreiben und keinen Vorrang beanspruchen (z. B. reiner pdf_id-Nachtrag).
        # Ausnahme: eine ausdruecklich geleerte Notiz ("") verschwindet auch allein (Issue #382)
        # und ebenso eine geleerte Frist samt ihrem Text (Issue #393)
        # und ein geleerter Standort des Originals (Issue #593)
        leerbar = ("notiz", "frist", "frist_text", "standort", "wiedervorlage", "wiedervorlage_notiz")
        werte = {k: None for k in leerbar if (felder or {}).get(k) == ""}
    # Issue #602: ausdruecklich zu leerende Spalten (Strg+Z nach "Feld fuer alle setzen")
    werte.update({k: None for k in (felder or {}).get("_leeren") or () if k in METADATEN_FELDER})
    if pdf_id:
        werte["pdf_id"] = str(pdf_id)
    if not werte:
        return False
    if gefuellt:
        werte["metadaten_quelle"] = quelle
    if "wiedervorlage" in werte and werte["wiedervorlage"] is None:
        werte["wiedervorlage_notiz"] = None
    if "frist" in werte and werte["frist"] is None:
        werte["frist_text"] = None  # ohne Frist kein Text zur Frist (Issue #393)
    cur = con.execute("UPDATE dokumente SET " + ", ".join(f"{k} = ?" for k in werte) + " WHERE id = ?",
                      (*werte.values(), dok_id))
    return cur.rowcount > 0


def metadaten_ersetzen(con, feld: str, alt: str, neu: str) -> int:
    """Einen Wert in allen Dokumenten ersetzen (z. B. Korrespondenten-Merge). Liefert die Trefferzahl."""
    if feld not in METADATEN_FELDER:
        raise ValueError(f"Unbekanntes Metadatenfeld: {feld}")
    return con.execute(f"UPDATE dokumente SET {feld} = ? WHERE {feld} = ?", (neu, alt)).rowcount


def werte(con, feld: str, absteigend: bool = False) -> list[str]:
    """Vorkommende Werte eines Metadatenfelds (ohne leere), sortiert."""
    if feld not in METADATEN_FELDER:
        raise ValueError(f"Unbekanntes Metadatenfeld: {feld}")
    return [r[0] for r in con.execute(
        f"SELECT DISTINCT {feld} FROM dokumente WHERE {feld} IS NOT NULL AND {feld} != '' "
        f"ORDER BY {feld} {'DESC' if absteigend else 'ASC'}")]


def top_werte(con, feld: str, limit: int = 10) -> list[str]:
    """Die haeufigsten Werte eines Metadatenfelds, haeufigste zuerst."""
    if feld not in METADATEN_FELDER:
        raise ValueError(f"Unbekanntes Metadatenfeld: {feld}")
    return [r[0] for r in con.execute(
        f"SELECT {feld}, count(*) n FROM dokumente WHERE {feld} IS NOT NULL AND {feld} != '' "
        f"GROUP BY {feld} ORDER BY n DESC, {feld} LIMIT ?", (int(limit),))]


def werte_mit_anzahl(con, feld: str) -> list[tuple[str, int]]:
    """Vorkommende Werte eines Metadatenfelds mit ihrer Dokumentzahl, haeufigste zuerst (Issue #160)."""
    if feld not in METADATEN_FELDER:
        raise ValueError(f"Unbekanntes Metadatenfeld: {feld}")
    return [(r[0], r[1]) for r in con.execute(
        f"SELECT {feld}, count(*) n FROM dokumente WHERE {feld} IS NOT NULL AND {feld} != '' "
        f"GROUP BY {feld} ORDER BY n DESC, {feld}")]


def dokumente_mit_werten(con, feld: str, werte, limit: int = 5000) -> list[dict]:
    """Dokumente, deren Metadatenfeld einen der ``werte`` hat; neueste zuerst
    (Buchungsdatum, sonst Dateidatum), dann Name (Issue #160)."""
    if feld not in METADATEN_FELDER:
        raise ValueError(f"Unbekanntes Metadatenfeld: {feld}")
    werte = [str(w) for w in werte if w not in (None, "")]
    if not werte:
        return []
    zeilen = []
    for i in range(0, len(werte), 900):
        teil = werte[i:i + 900]
        zeilen += [dict(r) for r in con.execute(
            f"SELECT * FROM dokumente WHERE {feld} IN ({','.join('?' * len(teil))})", teil)]

    def neu_zuerst(d: dict):
        datum = d.get("buchungsdatum") or ""
        if not datum and d.get("datum"):
            try:
                datum = datetime.fromtimestamp(float(d["datum"])).strftime("%Y-%m-%d")
            except (OverflowError, OSError, ValueError):
                datum = ""
        return datum

    zeilen.sort(key=lambda d: (d.get("name") or "").casefold())
    zeilen.sort(key=neu_zuerst, reverse=True)
    return [_kurz(d) for d in zeilen[:int(limit)]]


def anzahl(con, typ: str | None = None) -> int:
    if typ:
        return con.execute("SELECT count(*) FROM dokumente WHERE typ = ?", (typ,)).fetchone()[0]
    return con.execute("SELECT count(*) FROM dokumente").fetchone()[0]


# --------------------------------------------------------------------------- OCR-Cache (Version 2)

def ocr_cache_holen(con, hashes) -> dict[str, str]:
    """Bekannte OCR-Texte zu Bild-Hashes: ``{hash: text}``."""
    hs = sorted({h for h in hashes if h})
    erg: dict[str, str] = {}
    for i in range(0, len(hs), 500):
        teil = hs[i:i + 500]
        for r in con.execute(f"SELECT bild_hash, text FROM ocr_cache WHERE bild_hash IN ({','.join('?' * len(teil))})",
                             teil):
            erg[r[0]] = r[1]
    return erg


def ocr_cache_eintragen(con, eintraege, sprachen: str | None = None, dpi: int | None = None,
                        ersetzen: bool = False) -> int:
    """``[(hash, text), ...]`` in den Cache. Liefert die Zahl geschriebener Eintraege.

    Vorhandene Hashes bleiben, ausser mit ``ersetzen`` ("OCR neu durchfuehren",
    Issue #150): Dann ersetzt der neue Text den alten, und eine Text-PDF der
    alten Erkennung (``ebene``) faellt mit weg.
    """
    zeilen = [(h, t, sprachen, dpi, jetzt()) for h, t in eintraege if h and t is not None]
    if not zeilen:
        return 0
    vorher = con.total_changes
    art = "REPLACE" if ersetzen else "IGNORE"
    con.executemany(f"INSERT OR {art} INTO ocr_cache (bild_hash, text, sprachen, dpi, erstellt) VALUES (?, ?, ?, ?, ?)",
                    zeilen)
    return con.total_changes - vorher


def ocr_status_aktualisieren(con, dok_id: int, fehler: str | None = None) -> str:
    """Textstatus und ``ocr_seiten`` eines Dokuments aus seinen Seiten ableiten; liefert den Status."""
    r = con.execute(
        """SELECT sum(quelle = 'ohne_text') rest, sum(quelle = 'ocr') ocr, sum(quelle = 'ocr_fehler') fehl
           FROM seiten WHERE dok_id = ?""", (dok_id,)).fetchone()
    if r["rest"]:
        status = "ocr_ausstehend"
    elif r["fehl"]:
        status = "ocr_teilweise"
    else:
        status = "ocr"
    con.execute("UPDATE dokumente SET textstatus = ?, ocr_seiten = ?, fehler = coalesce(?, fehler) WHERE id = ?",
                (status, r["ocr"] or 0, fehler, dok_id))
    return status


def ocr_ebenen_eintragen(con, dok_id: int, ebenen: dict) -> int:
    """Text-PDFs fuer die Textebene (``{seite: bytes}``) in den OCR-Cache legen, nach dem Bild-Hash der Seite.

    Der Cache-Eintrag (Text) muss schon bestehen; Seiten ohne Hash bekommen
    keine Textebene. Liefert die Zahl gespeicherter Textebenen.
    """
    if not ebenen:
        return 0
    ph = ",".join("?" * len(ebenen))
    hashes = {r[0]: r[1] for r in con.execute(
        f"SELECT seite, bild_hash FROM seiten WHERE dok_id = ? AND seite IN ({ph}) AND bild_hash IS NOT NULL",
        (dok_id, *ebenen.keys()))}
    n = 0
    zeit = jetzt()
    for seite, daten in ebenen.items():
        h = hashes.get(seite)
        if h and daten:
            n += con.execute("UPDATE ocr_cache SET ebene = ?, ebene_am = ? WHERE bild_hash = ?",
                             (sqlite3.Binary(daten), zeit, h)).rowcount
    return n


def ocr_drehungen_eintragen(con, dok_id: int, drehungen: dict, drehen: bool = False) -> int:
    """Lage der OCR (``{seite: 90 | 180 | 270}``, Issue #151) zum Cache-Eintrag der Seite legen.

    ``drehen``: die Drehung zum Schreiben in die PDF vormerken
    (``SearchConfig.drehen_vormerken``). Liefert die Zahl geaenderter Eintraege.
    """
    if not drehungen:
        return 0
    ph = ",".join("?" * len(drehungen))
    hashes = {r[0]: r[1] for r in con.execute(
        f"SELECT seite, bild_hash FROM seiten WHERE dok_id = ? AND seite IN ({ph}) AND bild_hash IS NOT NULL",
        (dok_id, *drehungen.keys()))}
    n = 0
    for seite, grad in drehungen.items():
        h = hashes.get(seite)
        if h and int(grad) % 360:
            n += con.execute("UPDATE ocr_cache SET drehung = ?, drehen = ? WHERE bild_hash = ?",
                             (int(grad) % 360, 1 if drehen else 0, h)).rowcount
    return n


def ocr_lesbarkeit_eintragen(con, dok_id: int, lesbarkeit: dict, ersetzen: bool = False) -> None:
    """Lesbarkeit der OCR (``{seite: (alle, gut)}``, Issue #47) zum Dokument legen.

    Die Summen stehen am Dokument (nicht an der Seite): Sie bleiben stehen, wenn
    der Indexlauf die Textebene in die Datei geschrieben hat und die Seiten
    danach als Text gelten. Neue OCR-Seiten kommen zu den vorhandenen hinzu
    (erst die ersten Seiten im PDF-Analyzer, den Rest der Indexlauf); mit
    ``ersetzen`` ("OCR neu/wiederholen") gelten nur noch die uebergebenen.
    """
    if not lesbarkeit:
        return
    alle = sum(int(w[0]) for w in lesbarkeit.values())
    gut = sum(int(w[1]) for w in lesbarkeit.values())
    if not ersetzen:
        r = con.execute("SELECT ocr_lesbar_alle, ocr_lesbar_gut FROM dokumente WHERE id = ?", (dok_id,)).fetchone()
        if r and r[0] is not None and r[1] is not None:
            alle += r[0]
            gut += r[1]
    con.execute("UPDATE dokumente SET ocr_lesbar_alle = ?, ocr_lesbar_gut = ? WHERE id = ?", (alle, gut, dok_id))


def ocr_lesbarkeit_holen(con, pfad: str) -> tuple[int, int] | None:
    """Gemessene Lesbarkeit der OCR einer Datei ``(alle, gut)`` (Issue #47); None, wenn unbekannt."""
    r = con.execute("SELECT ocr_lesbar_alle, ocr_lesbar_gut FROM dokumente WHERE pfad = ?", (pfad,)).fetchone()
    if not r or r[0] is None or r[1] is None:
        return None
    return r[0], r[1]


def schraeglagen_eintragen(con, dok_id: int, schraeglagen: dict, vormerken: bool = True) -> int:
    """Gemessene Schraeglagen (``{seite: grad}``, Issue #165) am Bild-Hash der Seite ablegen.

    Ein schon bekannter Hash bleibt, wie er ist: Nach dem Ausrichten oder
    Rueckgaengigmachen ist er erledigt (``gerade = 0``) und wird nicht erneut
    vorgemerkt, auch nicht fuer eine Kopie des Scans. Liefert die Zahl neuer Eintraege.
    """
    if not schraeglagen:
        return 0
    ph = ",".join("?" * len(schraeglagen))
    hashes = {r[0]: r[1] for r in con.execute(
        f"SELECT seite, bild_hash FROM seiten WHERE dok_id = ? AND seite IN ({ph}) AND bild_hash IS NOT NULL",
        (dok_id, *schraeglagen.keys()))}
    n = 0
    zeit = jetzt()
    for seite, winkel in schraeglagen.items():
        h = hashes.get(int(seite))
        if h and winkel is not None:
            n += con.execute("INSERT OR IGNORE INTO schraeglage (bild_hash, winkel, gerade, erkannt) VALUES (?, ?, ?, ?)",
                             (h, round(float(winkel), 2), 1 if vormerken else 0, zeit)).rowcount
    return n


def ocr_text_eintragen(con, dok_id: int, texte: dict, sprachen: str | None = None, dpi: int | None = None,
                       nur_offene: bool = True, ebenen: dict | None = None, cache_ersetzen: bool = False,
                       drehungen: dict | None = None, drehen: bool = False,
                       lesbarkeit: dict | None = None) -> int:
    """OCR-Ergebnis (``{seite: text | None}``) uebernehmen: Seiten fuellen, Cache befuellen, Status ableiten.

    ``None`` als Text markiert die Seite als ``ocr_fehler``. Mit ``nur_offene``
    werden nur Seiten geaendert, die noch auf OCR warten (``ohne_text``/``ocr_fehler``).
    ``ebenen`` (``{seite: text_pdf}``, Phase 5b) kommen zum Cache-Eintrag der
    Seite, ebenso ``drehungen`` (Lage der OCR, Issue #151; ``drehen`` merkt
    sie zum Schreiben vor). ``cache_ersetzen`` ueberschreibt vorhandene
    Cache-Eintraege (neue OCR auf Wunsch, Issue #150). Liefert die Zahl der
    erkannten Seiten. ``lesbarkeit`` (``{seite: (alle, gut)}``, Issue #47)
    kommt summiert zum Dokument (``ocr_lesbarkeit_eintragen``).
    """
    bedingung = " AND quelle IN ('ohne_text', 'ocr_fehler')" if nur_offene else ""
    erkannt = []
    for seite, text in texte.items():
        if text is None:
            con.execute(f"UPDATE seiten SET quelle = 'ocr_fehler' WHERE dok_id = ? AND seite = ?{bedingung}",
                        (dok_id, seite))
        else:
            cur = con.execute(f"UPDATE seiten SET text = ?, quelle = 'ocr' WHERE dok_id = ? AND seite = ?{bedingung}",
                              (text, dok_id, seite))
            if cur.rowcount:
                erkannt.append(seite)
    if erkannt:
        ph = ",".join("?" * len(erkannt))
        zeilen = con.execute(f"SELECT bild_hash, text FROM seiten WHERE dok_id = ? AND seite IN ({ph})",
                             (dok_id, *erkannt)).fetchall()
        ocr_cache_eintragen(con, [(r[0], r[1]) for r in zeilen], sprachen, dpi, ersetzen=cache_ersetzen)
        if ebenen:
            ocr_ebenen_eintragen(con, dok_id, {s: e for s, e in ebenen.items() if s in erkannt})
        if drehungen:
            ocr_drehungen_eintragen(con, dok_id, {s: g for s, g in drehungen.items() if s in erkannt}, drehen)
        if lesbarkeit:
            ocr_lesbarkeit_eintragen(con, dok_id, {s: w for s, w in lesbarkeit.items() if s in erkannt},
                                     ersetzen=cache_ersetzen)
        # Weitere offene Seiten desselben Dokuments mit bekanntem Bild (z. B. gleiches Deckblatt) gleich mit fuellen
        offen = con.execute("SELECT seite, bild_hash FROM seiten WHERE dok_id = ? AND quelle = 'ohne_text' "
                            "AND bild_hash IS NOT NULL", (dok_id,)).fetchall()
        if offen:
            cache = ocr_cache_holen(con, [r[1] for r in offen])
            for seite, h in offen:
                if h in cache:
                    con.execute("UPDATE seiten SET text = ?, quelle = 'ocr' WHERE dok_id = ? AND seite = ?",
                                (cache[h], dok_id, seite))
    ocr_status_aktualisieren(con, dok_id)
    return len(erkannt)


# --------------------------------------------------------------------------- Suchen

_OPS = {"UND": "AND", "ODER": "OR", "NICHT": "NOT", "NAHE": "NEAR"}


def _als_woerter(text: str) -> str:
    """Robuste Ersatzabfrage: jedes Wort in Anfuehrungszeichen, zusammengesetzte Stuecke als Phrase."""
    teile = []
    for stueck in re.findall(r'"[^"]*"|\S+', text):
        if stueck.startswith('"'):
            woerter = re.findall(r"\w+", stueck)
            if woerter:
                teile.append('"' + " ".join(woerter) + '"')
            continue
        if stueck.upper() in _OPS or stueck in ("AND", "OR", "NOT"):
            continue
        praefix = stueck.endswith("*")
        woerter = re.findall(r"\w+", stueck)
        if not woerter:
            continue
        p = '"' + " ".join(woerter) + '"'
        teile.append(p + ("*" if praefix else ""))
    return " ".join(teile)


_FTS_STUECK = re.compile(r'"[^"]*(?:"|$)\*?|NEAR\s*\([^)]*\)?|\(|\)|[^\s()"]+')


def _und_an_klammern(t: str) -> str:
    """Explizites AND neben Klammergruppen einsetzen (Issue #607).

    FTS5 verknuepft Begriffe nur untereinander stillschweigend mit AND; ``(A OR B) C``,
    ``C (A OR B)`` und ``(A) (B)`` sind dort Syntaxfehler. Wo zwei Operanden ohne Operator
    aneinanderstossen und einer davon eine Klammer oder eine NEAR-Gruppe ist, kommt ``AND``
    dazwischen. Zwischen einfachen Begriffen bleibt alles, wie es ist.
    """
    teile, zuletzt, vorher = [], 0, None  # vorher: Art des letzten Stuecks
    for m in _FTS_STUECK.finditer(t):
        stueck = m.group()
        if stueck in ("AND", "OR", "NOT"):
            art = "op"
        elif stueck == "(":
            art = "auf"
        elif stueck == ")":
            art = "zu"
        elif stueck.startswith("NEAR") and "(" in stueck:
            art = "gruppe"
        else:
            art = "wort"
        if (vorher in ("zu", "wort", "gruppe") and art in ("auf", "wort", "gruppe")
                and (vorher, art) != ("wort", "wort")):
            teile.append(t[zuletzt:m.start()].rstrip() + " AND ")
            zuletzt = m.start()
        vorher = art
    teile.append(t[zuletzt:])
    return "".join(teile)


def fts_abfrage(text: str) -> str:
    """Deutsche Operatoren (UND, ODER, NICHT, NAHE) in FTS5-Syntax uebersetzen.

    Neben Klammergruppen wird ``AND`` ausgeschrieben, weil FTS5 dort kein stilles UND kennt (Issue #607).
    """
    t = text.strip()
    for de, en in _OPS.items():
        t = re.sub(rf"(?<![\w\"]){de}(?![\w\"])", en, t)
    return _und_an_klammern(t)


def _filter(typ=None, ordner=None, von=None, bis=None, status=None, steuerjahr=None, kategorie=None,
            korrespondent=None, betrag_von=None, betrag_bis=None, pdf_id=None, steuerjahr_von=None,
            steuerjahr_bis=None, schlagwort=None, frist_tage=None, standort=None, wiedervorlage_bis=None) -> tuple[str, list]:
    sql, args = [], []
    if wiedervorlage_bis:
        from datetime import date
        sql.append("d.wiedervorlage <= ?")
        args.append(date.fromisoformat(wiedervorlage_bis).isoformat())
    if frist_tage:
        # Issue #393: Frist von heute bis in ``frist_tage`` Tagen (ISO-Text sortiert wie das Datum)
        from src.core.fristen import filter_grenzen
        sql.append("d.frist >= ? AND d.frist <= ?")
        args += list(filter_grenzen(int(frist_tage)))
    schlagwort = _schlagwort_sauber(schlagwort)
    if schlagwort:
        # Issue #231: das Schlagwort selbst oder eine Unterebene (Steuer -> Steuer/Werbungskosten);
        # instr unterscheidet Gross-/Kleinschreibung, das automatische Stichwort "steuer" zaehlt nicht
        sql.append(f"(instr({_SCHLAGWORT_LISTE}, ?) > 0 OR instr({_SCHLAGWORT_LISTE}, ?) > 0)")
        args += [f",{schlagwort},", f",{schlagwort}/"]
    if typ:
        typen = [t.strip() for t in str(typ).split(",") if t.strip()]
        sql.append(f"d.typ IN ({','.join('?' * len(typen))})")
        args += typen
    if ordner:
        sql.append("(d.datei LIKE ? ESCAPE '\\' OR d.ordner LIKE ? ESCAPE '\\')")
        muster = "%" + (
            ordner.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").replace("/", "\\\\")
            if os.sep == "\\" else
            ordner.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        ) + "%"
        args += [muster, muster]
    if von:
        sql.append("d.datum >= ?")
        args.append(_zeit(von))
    if bis:
        sql.append("d.datum < ?")
        args.append(_zeit(bis) + 86400)
    if status:
        sql.append("d.textstatus = ?")
        args.append(status)
    for spalte, wert in (("steuerjahr", steuerjahr), ("kategorie", kategorie), ("korrespondent", korrespondent),
                         ("pdf_id", pdf_id), ("standort", standort)):
        if isinstance(wert, (list, tuple)):
            # Issue #442: mehrere Schreibweisen aus einem Feld im Suchtext (korrespondent:stadtwerke)
            sql.append(f"d.{spalte} IN ({','.join('?' * len(wert))})")
            args += [str(w) for w in wert]
        elif wert:
            sql.append(f"d.{spalte} = ?")
            args.append(str(wert))
    if betrag_von is not None and betrag_von != "":
        sql.append("d.betrag >= ?")
        args.append(float(betrag_von))
    if betrag_bis is not None and betrag_bis != "":
        sql.append("d.betrag <= ?")
        args.append(float(betrag_bis))
    if steuerjahr_von:
        sql.append("d.steuerjahr >= ?")
        args.append(str(steuerjahr_von)[:4])
    if steuerjahr_bis:
        sql.append("d.steuerjahr <= ?")
        args.append(str(steuerjahr_bis)[:4])
    return (" AND " + " AND ".join(sql)) if sql else "", args


# Spalte schlagwoerter als ",a,b/c," - Trenner Komma oder Semikolon, mit oder ohne Leerzeichen
_SCHLAGWORT_LISTE = ("(',' || replace(replace(replace(coalesce(d.schlagwoerter, ''), ';', ','), ', ', ','), "
                     "' ,', ',') || ',')")


def _schlagwort_sauber(schlagwort) -> str:
    from src.core.schlagwoerter import mit_oberebenen

    stufen = mit_oberebenen(str(schlagwort)) if schlagwort else []
    return stufen[-1] if stufen else ""


def schlagwoerter(con, alle: bool = False) -> list[tuple[str, int]]:
    """Schlagwoerter des Nutzers samt Oberebenen mit ihrer Dokumentzahl, haeufigste zuerst (Issue #231).

    Die automatischen Stichwoerter der Analyse (``rechnung``, ``bank``, ...) zaehlen nicht mit.
    Ohne ``alle`` nur Schlagwoerter, die in mindestens ``MINDEST_DOKUMENTE`` Dokumenten stehen
    oder im Programm gespeichert wurden (Quelle ``'pdfsm'``): Stichwoerter, die eine einzelne
    fremde PDF mitbringt, bleiben aus den Listen (Issue #314). Der Filter selbst findet sie weiter.
    """
    from src.core.schlagwoerter import MINDEST_DOKUMENTE, zaehlen

    anzahl: dict[str, int] = {}
    eigene: set[str] = set()
    for wert, n, im_programm in con.execute(
            "SELECT schlagwoerter, count(*), max(metadaten_quelle = 'pdfsm') FROM dokumente "
            "WHERE schlagwoerter IS NOT NULL AND schlagwoerter != '' GROUP BY schlagwoerter"):
        for wort in zaehlen([wert]):
            anzahl[wort] = anzahl.get(wort, 0) + n
            if im_programm:
                eigene.add(wort)
    if not alle:
        anzahl = {w: n for w, n in anzahl.items() if n >= MINDEST_DOKUMENTE or w in eigene}
    return sorted(anzahl.items(), key=lambda kv: (-kv[1], kv[0].casefold()))


def _zeit(datum: str) -> float:
    datum = str(datum).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%Y"):
        try:
            return datetime.strptime(datum, fmt).timestamp()
        except ValueError:
            pass
    raise ValueError(tr("Unbekanntes Datum: {datum!r} (erwartet JJJJ-MM-TT oder TT.MM.JJJJ)").format(datum=datum))


def _felder_im_text(con, abfrage: str) -> tuple[str, dict]:
    """Felder im Suchtext (``steuerjahr:2025 kategorie:Nebenkosten``, Issue #442) als Filter.

    Liefert den Suchtext ohne die Felder und die Filter dazu. Kategorie,
    Korrespondent und Schlagwort werden an die Schreibweise im Index angeglichen
    (Gross-/Kleinschreibung egal; ``korrespondent:stadtwerke`` findet auch
    "Stadtwerke Musterstadt").
    """
    zerlegt = suchfelder.zerlege(abfrage)
    felder = dict(zerlegt.felder)
    for feld in ("kategorie", "korrespondent"):
        if feld in felder:
            felder[feld] = suchfelder.schreibweisen(felder[feld], werte(con, feld))
    if "schlagwort" in felder:
        gesucht = _schlagwort_sauber(felder["schlagwort"]).casefold()
        felder["schlagwort"] = next((w for w, _n in schlagwoerter(con, alle=True) if w.casefold() == gesucht),
                                    felder["schlagwort"])
    return zerlegt.rest, felder


def suche(con, abfrage: str, typ=None, ordner=None, von=None, bis=None, sortierung="relevanz",
          anzahl=30, start=0, max_stellen=3, nur_namen=False, steuerjahr=None, kategorie=None,
          korrespondent=None, betrag_von=None, betrag_bis=None, pdf_id=None, steuerjahr_von=None,
          steuerjahr_bis=None, schlagwort=None, frist_tage=None, standort=None, wiedervorlage_bis=None) -> dict:
    """Volltextsuche. Liefert ``{'treffer': [...], 'gesamt': n, 'mehr': bool, 'abfrage': fts, 'dauer_ms': ms}``.

    Ausschnitte enthalten die Marker ``\\x02`` (Beginn) und ``\\x03`` (Ende) um Fundstellen.
    Bei FTS5-Syntaxfehlern wird die Abfrage als Folge einzelner Woerter wiederholt;
    dann steht ``'ersatz': True`` im Ergebnis (Issue #607).
    Die Metadatenfilter (Version 2) sind Gleichheitsbedingungen auf ``dokumente``;
    ``betrag_von/bis`` sind Zahlen. Ohne ``abfrage`` liefert die Suche alle
    Dokumente, die zu den Filtern passen (neueste zuerst bzw. nach ``sortierung``).
    Felder im Suchtext (``steuerjahr:2025``, siehe :mod:`src.search.suchfelder`, Issue #442)
    setzen dieselben Filter und gehen einem gleichnamigen Argument vor.
    ``frist_tage`` (Issue #393) laesst nur Dokumente durch, deren Frist von heute bis in
    so vielen Tagen ablaeuft; ohne Suchbegriff stehen sie nach der Frist sortiert, die naechste zuerst.
    ``wiedervorlage_bis`` (Issue #592) umfasst auch bereits überfällige Dokumente.
    ``standort`` (Issue #593) laesst nur Dokumente mit diesem Standort des Papier-Originals durch.
    """
    if ((frist_tage and "frist" not in _spalten(con, "dokumente"))
            or (wiedervorlage_bis and "wiedervorlage" not in _spalten(con, "dokumente"))
            or (standort and "standort" not in _spalten(con, "dokumente"))):
        # Index noch ohne die Spalte (wird beim naechsten Schreiben ergaenzt): kein Dokument hat sie gefuellt
        return {"treffer": [], "gesamt": 0, "mehr": False, "abfrage": "", "dauer_ms": 0}
    abfrage, aus_text = _felder_im_text(con, abfrage or "")
    if aus_text:
        typ = aus_text.get("typ", typ)
        steuerjahr = aus_text.get("steuerjahr", steuerjahr)
        kategorie = aus_text.get("kategorie", kategorie)
        korrespondent = aus_text.get("korrespondent", korrespondent)
        schlagwort = aus_text.get("schlagwort", schlagwort)
        if "von" in aus_text:
            von, bis = aus_text["von"], aus_text["bis"]
    filt, fargs = _filter(typ, ordner, von, bis, None, steuerjahr, kategorie, korrespondent, betrag_von, betrag_bis,
                          pdf_id, steuerjahr_von, steuerjahr_bis, schlagwort, frist_tage, standort, wiedervorlage_bis)
    t0 = time.perf_counter()
    if not (abfrage or "").strip():
        if sortierung == "relevanz":
            if wiedervorlage_bis:
                sortierung = "wiedervorlage"
            elif frist_tage:
                sortierung = "frist"
        return _nur_filter(con, filt, fargs, sortierung, anzahl, start, t0)
    hat_meta_fts = _tabelle_vorhanden(con, "metadaten_fts")

    def ausfuehren(fts: str):
        # 1) Fundstellen im Inhalt, nach Relevanz
        grenze = 4000
        zeilen = []
        if not nur_namen:
            zeilen = con.execute(
                f"""SELECT s.dok_id, s.seite, s.quelle,
                           snippet(seiten_fts, 0, char(2), char(3), ' … ', 24) AS ausschnitt,
                           bm25(seiten_fts) AS rang
                    FROM seiten_fts
                    JOIN seiten s ON s.id = seiten_fts.rowid
                    JOIN dokumente d ON d.id = s.dok_id
                    WHERE seiten_fts MATCH ? {filt}
                    ORDER BY rang LIMIT {grenze}""",
                (fts, *fargs),
            ).fetchall()
        # 2) Treffer in Dateiname / Ordner / Betreff
        namen = con.execute(
            f"""SELECT d.id, bm25(dokumente_fts) AS rang
                FROM dokumente_fts JOIN dokumente d ON d.id = dokumente_fts.rowid
                WHERE dokumente_fts MATCH ? {filt}
                ORDER BY rang LIMIT 1000""",
            (fts, *fargs),
        ).fetchall()
        # 3) Treffer in den PDFSM-Metadaten (Korrespondent, Kategorie, Zusammenfassung, Schlagwoerter)
        meta = []
        if hat_meta_fts:
            meta = con.execute(
                f"""SELECT d.id, bm25(metadaten_fts) AS rang
                    FROM metadaten_fts JOIN dokumente d ON d.id = metadaten_fts.rowid
                    WHERE metadaten_fts MATCH ? {filt}
                    ORDER BY rang LIMIT 1000""",
                (fts, *fargs),
            ).fetchall()
        return zeilen, namen, meta, len(zeilen) >= grenze

    fts = fts_abfrage(abfrage)
    ersatz = False  # Issue #607: Operatoren nicht verstanden, alle Woerter mit UND gesucht
    try:
        zeilen, namen, meta, abgeschnitten = ausfuehren(fts)
    except sqlite3.OperationalError:
        fts = _als_woerter(abfrage)
        ersatz = True
        if not fts:
            return {"treffer": [], "gesamt": 0, "mehr": False, "abfrage": fts, "dauer_ms": 0, "ersatz": True}
        zeilen, namen, meta, abgeschnitten = ausfuehren(fts)

    dok: dict[int, dict] = {}
    for z in zeilen:
        e = dok.setdefault(z["dok_id"], {"rang": z["rang"], "stellen": [], "treffer_seiten": 0, "im_namen": False,
                                         "im_metadaten": False})
        e["treffer_seiten"] += 1
        if len(e["stellen"]) < max_stellen:
            e["stellen"].append({"seite": z["seite"], "quelle": z["quelle"], "text": z["ausschnitt"]})
    for z in namen:
        e = dok.setdefault(z["id"], {"rang": 0.0, "stellen": [], "treffer_seiten": 0, "im_namen": True,
                                     "im_metadaten": False})
        e["im_namen"] = True
        e["rang"] = min(e["rang"], 0.0) - 5.0  # Namenstreffer nach vorn
    for z in meta:
        e = dok.setdefault(z["id"], {"rang": 0.0, "stellen": [], "treffer_seiten": 0, "im_namen": False,
                                     "im_metadaten": True})
        e["im_metadaten"] = True
        e["rang"] = min(e["rang"], 0.0) - 5.0  # Metadatentreffer ebenfalls nach vorn

    if not dok:
        return {"treffer": [], "gesamt": 0, "mehr": False, "abfrage": fts,
                "dauer_ms": round((time.perf_counter() - t0) * 1000), "ersatz": ersatz}

    # Metadaten laden
    ids = list(dok)
    meta = {}
    for i in range(0, len(ids), 900):
        teil = ids[i:i + 900]
        for r in con.execute(f"SELECT * FROM dokumente WHERE id IN ({','.join('?' * len(teil))})", teil):
            meta[r["id"]] = dict(r)

    liste = []
    for i, e in dok.items():
        if i in meta:
            liste.append({**_kurz(meta[i]), **e})
    if sortierung in ("neu", "namensdatum_neu"):
        liste.sort(key=lambda x: -_sortierdatum(x, sortierung))
    elif sortierung in ("alt", "namensdatum_alt"):
        liste.sort(key=lambda x: _sortierdatum(x, sortierung))
    else:
        liste.sort(key=lambda x: x["rang"])

    return {
        "treffer": liste[start:start + anzahl],
        "gesamt": len(liste),
        "mehr": abgeschnitten,
        "abfrage": fts,
        "dauer_ms": round((time.perf_counter() - t0) * 1000),
        "ersatz": ersatz,
    }


def _sortierdatum(treffer: dict, sortierung: str) -> float:
    """Zeit, nach der ein Treffer bei Datumssortierung eingereiht wird.

    Bei ``namensdatum_*`` (Issue #352) zaehlt das Datum JJJJ-MM-TT am Anfang des Namens;
    Treffer ohne solches Datum reihen sich nach ihrem Dokumentdatum ein.
    """
    if sortierung in NAMENSDATUM_SORTIERUNGEN:
        im_namen = datum_aus_namen(treffer.get("name") or "")
        if im_namen is not None:
            return im_namen
    return treffer.get("datum") or 0


def _nur_filter(con, filt: str, fargs: list, sortierung: str, anzahl: int, start: int, t0: float) -> dict:
    """Ohne Suchbegriff: alle Dokumente, die zu den Filtern passen (fuer die Metadatenfilter von PDFSM)."""
    if not filt:
        return {"treffer": [], "gesamt": 0, "mehr": False, "abfrage": "", "dauer_ms": 0}
    richtung = "ASC" if sortierung in ("alt", "namensdatum_alt") else "DESC"
    reihenfolge = f"d.datum {richtung}"
    if sortierung in NAMENSDATUM_SORTIERUNGEN:
        # Datum am Namensanfang (Issue #352), sonst das Dokumentdatum - wie bei den Kacheln (#296)
        con.create_function("pdfsm_namensdatum", 1, datum_aus_namen, deterministic=True)
        reihenfolge = f"coalesce(pdfsm_namensdatum(d.name), d.datum) {richtung}"
    if sortierung == "wiedervorlage":
        reihenfolge = "d.wiedervorlage ASC"
    if sortierung == "frist":
        reihenfolge = "d.frist ASC"  # Issue #393: die naechste Frist zuerst
    gesamt = con.execute(f"SELECT count(*) FROM dokumente d WHERE 1 = 1 {filt}", fargs).fetchone()[0]
    zeilen = con.execute(
        f"SELECT * FROM dokumente d WHERE 1 = 1 {filt} ORDER BY {reihenfolge}, d.name LIMIT ? OFFSET ?",
        (*fargs, int(anzahl), int(start)),
    ).fetchall()
    treffer = [{**_kurz(dict(r)), "rang": 0.0, "stellen": [], "treffer_seiten": 0, "im_namen": False,
                "im_metadaten": False} for r in zeilen]
    return {"treffer": treffer, "gesamt": gesamt, "mehr": False, "abfrage": "",
            "dauer_ms": round((time.perf_counter() - t0) * 1000)}


def _kurz(r: dict) -> dict:
    return {k: r.get(k) for k in (
        "id", "pfad", "datei", "name", "ordner", "typ", "format", "groesse", "datum", "seiten",
        "textstatus", "ocr_seiten", "mail_von", "mail_an", "mail_datum", "mail_betreff", "mail_anhaenge", "fehler",
        "pdf_id", "korrespondent", "kategorie", "steuerjahr", "betrag", "buchungsdatum", "zusammenfassung",
        "schlagwoerter", "notiz", "metadaten_quelle", "frist", "frist_text", "standort",
        "wiedervorlage", "wiedervorlage_notiz",
    )}


def dokument(con, dok_id: int) -> dict | None:
    r = con.execute("SELECT * FROM dokumente WHERE id = ?", (dok_id,)).fetchone()
    return dict(r) if r else None


def dokument_nach_pfad(con, pfad: str) -> dict | None:
    r = con.execute("SELECT * FROM dokumente WHERE pfad = ?", (str(pfad),)).fetchone()
    return dict(r) if r else None


def seiten_text(con, dok_id: int, von: int | None = None, bis: int | None = None,
                hervorheben: str | None = None) -> list[dict]:
    """Seiten eines Dokuments; mit ``hervorheben`` werden Fundstellen mit \\x02/\\x03 markiert."""
    sql = "SELECT id, seite, quelle, text FROM seiten WHERE dok_id = ?"
    args: list = [dok_id]
    if von:
        sql += " AND seite >= ?"
        args.append(von)
    if bis:
        sql += " AND seite <= ?"
        args.append(bis)
    zeilen = [dict(r) for r in con.execute(sql + " ORDER BY seite", args)]
    if hervorheben:
        hervorheben = suchfelder.zerlege(hervorheben).rest  # Felder im Suchtext sind keine Fundstellen (#442)
    if hervorheben and zeilen:
        markiert = {}
        for fts in (fts_abfrage(hervorheben), _als_woerter(hervorheben)):
            try:
                for r in con.execute(
                    "SELECT rowid, highlight(seiten_fts, 0, char(2), char(3)) AS h FROM seiten_fts "
                    "WHERE seiten_fts MATCH ? AND rowid IN (SELECT id FROM seiten WHERE dok_id = ?)",
                    (fts, dok_id),
                ):
                    markiert[r["rowid"]] = r["h"]
                break
            except sqlite3.OperationalError:
                continue
        for z in zeilen:
            if z["id"] in markiert:
                z["text"] = markiert[z["id"]]
                z["treffer"] = True
    return zeilen


def volltext(con, dok_id: int, max_zeichen: int = 0) -> str:
    """Gesamter Text eines Dokuments, Seiten durch Seitenvorschub (\\f) getrennt; optional gekappt."""
    teile = []
    laenge = 0
    for r in con.execute("SELECT text FROM seiten WHERE dok_id = ? ORDER BY seite", (dok_id,)):
        teile.append(r[0])
        laenge += len(r[0]) + 1
        if max_zeichen and laenge >= max_zeichen:
            break
    text = "\f".join(teile)
    return text[:max_zeichen] if max_zeichen else text


def notiz_fundstellen(con, fts: str, dok_ids, woerter: int = 32) -> dict[int, str]:
    """Ausschnitt der Notiz (Issue #298) je Dokument, in dessen Notiz die Abfrage ``fts`` trifft (Issue #398).

    ``fts`` ist die FTS-Abfrage, wie ``suche`` sie im Ergebnis unter ``abfrage`` liefert. Die
    Fundstellen sind mit ``\\x02``/``\\x03`` markiert; Dokumente, deren Notiz nicht trifft,
    fehlen im Ergebnis. Ein Index ohne Notizspalte liefert nichts.
    """
    ids = [int(i) for i in dok_ids]
    spalten = _META_FTS.split(", ")
    if not (fts or "").strip() or not ids:
        return {}
    erg: dict[int, str] = {}
    try:
        for i in range(0, len(ids), 900):
            teil = ids[i:i + 900]
            for r in con.execute(
                f"""SELECT rowid, snippet(metadaten_fts, {spalten.index("notiz")}, char(2), char(3), ' … ', ?)
                    FROM metadaten_fts
                    WHERE metadaten_fts MATCH ? AND rowid IN ({','.join('?' * len(teil))})""",
                (max(1, min(int(woerter), 64)), fts, *teil),
            ):
                if r[1] and "\x02" in r[1]:
                    erg[r[0]] = r[1]
    except sqlite3.OperationalError:  # aelterer Index ohne metadaten_fts bzw. ohne Spalte "notiz"
        return {}
    return erg


def text_fuer_datei(con, pfad: str) -> dict | None:
    """Textstand einer Datei fuer den PDF-Analyzer.

    Liefert None, wenn die Datei nicht im Index ist, sonst ein dict mit
    ``dok_id``, ``textstatus``, ``aktuell`` (Groesse und mtime der Datei stimmen
    noch mit dem Index ueberein), ``text`` (Seiten mit \\f getrennt), ``seiten``
    (``[(nr, quelle, text), ...]``) und ``ocr_offen`` (Seitennummern ohne Text).
    """
    d = dokument_nach_pfad(con, pfad)
    if not d:
        return None
    aktuell = False
    try:
        st = os.stat(d["datei"])
        aktuell = st.st_size == d["groesse"] and st.st_mtime_ns == d["mtime_ns"]
    except OSError:
        pass
    seiten = [(r["seite"], r["quelle"], r["text"]) for r in con.execute(
        "SELECT seite, quelle, text FROM seiten WHERE dok_id = ? ORDER BY seite", (d["id"],))]
    return {
        "dok_id": d["id"],
        "textstatus": d["textstatus"],
        "aktuell": aktuell,
        "text": "\f".join(t for _, _, t in seiten),
        "seiten": seiten,
        "ocr_offen": [nr for nr, q, _ in seiten if q == "ohne_text"],
    }


def status(con) -> dict:
    pro_typ = {r["typ"]: r["n"] for r in con.execute("SELECT typ, count(*) n FROM dokumente GROUP BY typ")}
    pro_status = {r["textstatus"]: r["n"] for r in con.execute(
        "SELECT textstatus, count(*) n FROM dokumente GROUP BY textstatus")}
    seiten = con.execute("SELECT count(*) FROM seiten").fetchone()[0]
    ocr = con.execute("SELECT coalesce(sum(ocr_seiten),0) FROM dokumente").fetchone()[0]
    ausstehend_seiten = con.execute("SELECT count(*) FROM seiten WHERE quelle = 'ohne_text'").fetchone()[0]
    laeufe = [dict(r) for r in con.execute("SELECT * FROM laeufe ORDER BY id DESC LIMIT 10")]
    for lauf in laeufe:
        try:
            lauf["statistik"] = json.loads(lauf["statistik"] or "{}")
        except ValueError:
            pass
    try:
        textebene = {
            "geschrieben": con.execute("SELECT count(*) FROM dokumente WHERE textebene_am IS NOT NULL").fetchone()[0],
            "gruende": {r[0]: r[1] for r in con.execute(
                "SELECT textebene_grund, count(*) FROM dokumente WHERE textebene_grund IS NOT NULL "
                "AND textebene_am IS NULL GROUP BY textebene_grund")},
        }
    except sqlite3.OperationalError:   # Datenbank noch ohne die Spalten der Phase 5b (nur lesend geoeffnet)
        textebene = {"geschrieben": 0, "gruende": {}}
    try:                               # Issue #151: richtig herum gedrehte PDFs (noch nicht rueckgaengig gemacht)
        textebene["gedreht"] = con.execute(
            "SELECT count(DISTINCT pfad) FROM textebene_protokoll WHERE gedreht IS NOT NULL "
            "AND status = 'geschrieben'").fetchone()[0]
    except sqlite3.OperationalError:
        textebene["gedreht"] = 0
    try:                               # Issue #165: gerade ausgerichtete PDFs
        textebene["gerade"] = con.execute(
            "SELECT count(DISTINCT pfad) FROM textebene_protokoll WHERE gerade IS NOT NULL "
            "AND status = 'geschrieben'").fetchone()[0]
    except sqlite3.OperationalError:
        textebene["gerade"] = 0
    return {
        "dokumente": sum(pro_typ.values()),
        "pro_typ": pro_typ,
        "pro_status": pro_status,
        "seiten": seiten,
        "ocr_seiten": ocr,
        "ocr_ausstehend_seiten": ausstehend_seiten,
        "laeufe": laeufe,
        "fortschritt": lies_meta(con, "fortschritt", ""),
        "schema_version": lies_meta(con, "schema_version", ""),
        "textebene": textebene,
    }
