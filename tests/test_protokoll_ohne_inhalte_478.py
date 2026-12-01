"""Issue #478: Die Protokolldatei enthaelt Dateinamen, aber keine Dokumentinhalte."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.utils.database import Database

SRC = Path(__file__).resolve().parent.parent / "src"
PROTOKOLL_METHODEN = {"debug", "info", "warning", "warn", "error", "exception", "critical", "log"}
# Namen, unter denen im Programm die Antwort einer KI oder der Text eines Dokuments steht
INHALT_NAMEN = {"antwort", "response_text", "extracted_text", "texte", "frage", "prompt", "user_question"}


def _namen_ohne_len(knoten: ast.AST):
    """Alle Variablennamen unter ``knoten``, ausser denen in ``len(...)`` (die Laenge verraet nichts)."""
    if isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Name) and knoten.func.id == "len":
        return
    if isinstance(knoten, ast.Name):
        yield knoten.id
    for kind in ast.iter_child_nodes(knoten):
        yield from _namen_ohne_len(kind)


def _funde(quelltext: str) -> list[tuple[int, list[str]]]:
    funde = []
    for knoten in ast.walk(ast.parse(quelltext)):
        if not (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute)
                and knoten.func.attr in PROTOKOLL_METHODEN
                and "log" in ast.unparse(knoten.func.value).lower()):
            continue
        namen = {n for teil in [*knoten.args, *knoten.keywords] for n in _namen_ohne_len(teil)}
        if namen & INHALT_NAMEN:
            funde.append((knoten.lineno, sorted(namen & INHALT_NAMEN)))
    return funde


def test_pruefung_erkennt_die_alte_zeile_und_laesst_die_neue_durch():
    assert _funde('logger.warning("nicht lesbar: %r", antwort[:500])') == [(1, ["antwort"])]
    assert _funde('logging.getLogger(__name__).info(f"Antwort: {antwort}")') == [(1, ["antwort"])]
    assert _funde('logger.warning("nicht lesbar: %d Zeichen", len(antwort))') == []


def test_kein_protokollaufruf_bekommt_ki_antwort_oder_dokumenttext():
    funde = [f"{datei.relative_to(SRC).as_posix()}:{zeile}: {namen}"
             for datei in sorted(SRC.rglob("*.py"))
             for zeile, namen in _funde(datei.read_text(encoding="utf-8"))]
    assert not funde, "Protokollzeile mit KI-Antwort oder Dokumenttext:\n" + "\n".join(funde)


def test_datenbankfehler_nennt_die_werte_der_abfrage_nicht(tmp_path):
    """Sonst stuenden Absender oder Zusammenfassung ueber ``... fehlgeschlagen: {e}`` im Protokoll."""
    db = Database(db_path=str(tmp_path / "t.db"))
    session = db.get_session()
    try:
        with pytest.raises(SQLAlchemyError) as fehler:
            session.execute(text("INSERT INTO gibt_es_nicht (a) VALUES (:a)"), {"a": "Musterbank Kontoauszug"})
    finally:
        session.close()
    assert "Musterbank" not in str(fehler.value)
    assert "gibt_es_nicht" in str(fehler.value)  # die Abfrage selbst bleibt zur Fehlersuche lesbar
