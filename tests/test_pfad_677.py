"""Pfadkonflikte mit zwei unabhängigen Datenbankzugriffen (#677)."""
from src.utils.database import Database
from tests.helfer_suche import pdf_mit_text


def test_paralleles_einlesen_desselben_pfades(tmp_path, monkeypatch):
    db = Database(tmp_path / "test.db")
    pdf = pdf_mit_text(tmp_path / "scan.pdf", ["Rechnung Test"])
    generate = db._generate_pdf_id
    vergeben = []

    def zwischen_lesen_und_schreiben():
        # Zweiter Zugriff nach der ersten Abfrage, aber vor dem INSERT.
        andere = Database(db.db_path)
        vergeben.append(andere.get_or_create_pdf_id(str(pdf), pdf.name))
        return generate()

    monkeypatch.setattr(db, "_generate_pdf_id", zwischen_lesen_und_schreiben)
    assert db.get_or_create_pdf_id(str(pdf), pdf.name) == vergeben[0]


def test_fremdes_ziel_und_rueckweg(tmp_path):
    db = Database(tmp_path / "test.db")
    a = pdf_mit_text(tmp_path / "a.pdf", ["Quelle"])
    b = pdf_mit_text(tmp_path / "b.pdf", ["Fremdes Dokument"])
    def kennung(p):
        return db.get_or_create_pdf_id(str(p), p.name)

    ida, idb = kennung(a), kennung(b)
    assert not db.update_pdf_path(str(a), str(b), b.name)
    assert (kennung(a), kennung(b)) == (ida, idb)
    c = tmp_path / "c.pdf"
    a.rename(c)
    assert db.update_pdf_path(str(a), str(c), c.name)
    assert kennung(c) == ida
    c.rename(a)
    assert db.update_pdf_path(str(c), str(a), a.name)
    assert (kennung(a), kennung(b)) == (ida, idb)
