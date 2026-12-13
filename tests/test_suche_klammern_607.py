"""Issue #607: Klammergruppen mit ODER neben weiteren Begriffen (``(A OR B) C``) bleiben ODER-Suchen."""

import pytest

from src.search import ausgabe, db


@pytest.fixture
def con(tmp_path):
    c = db.verbinde(tmp_path / "suche.db")
    db.init(c)
    for name, text in (("a.pdf", "ENSTROGA Abschlag 300 kWh"), ("b.pdf", "immergrün Rechnung 2500 kWh"),
                       ("c.pdf", "ENSTROGA Vertrag"), ("d.pdf", "Stadtwerke 100 kWh Rechnung")):
        db.speichere(c, {"pfad": f"/x/{name}", "datei": f"/x/{name}", "name": name, "ordner": "/x", "typ": "pdf",
                         "format": "pdf", "groesse": 1, "mtime_ns": 1, "datum": 0.0, "seiten": 1,
                         "textstatus": "text"}, [(1, "text", text)])
    c.commit()
    yield c
    c.close()


def _namen(con, abfrage):
    return sorted(t["name"] for t in db.suche(con, abfrage)["treffer"])


@pytest.mark.parametrize("eingabe, erwartet", [
    ("(ENSTROGA OR immergrün) kWh", "(ENSTROGA OR immergrün) AND kWh"),
    ("kWh (ENSTROGA ODER immergrün)", "kWh AND (ENSTROGA OR immergrün)"),
    ("(a OR b) (c OR d)", "(a OR b) AND (c OR d)"),
    ('"x y" (a OR b)', '"x y" AND (a OR b)'),
    ("a* (b OR c)", "a* AND (b OR c)"),
    ("(a OR b) NAHE(c d, 5)", "(a OR b) AND NEAR(c d, 5)"),
    ("NEAR(a b) NEAR(c d)", "NEAR(a b) AND NEAR(c d)"),
    ("((a OR b) c) d", "((a OR b) AND c) AND d"),
    # schon gueltig oder ohne Klammern: unveraendert
    ("a b c", "a b c"),
    ("(a OR b) AND c", "(a OR b) AND c"),
    ("A NICHT (B ODER C)", "A NOT (B OR C)"),
    ("NEAR(a b, 10)", "NEAR(a b, 10)"),
])
def test_fts_abfrage_setzt_and_an_klammern(eingabe, erwartet):
    assert db.fts_abfrage(eingabe) == erwartet


@pytest.mark.parametrize("abfrage", ["(ENSTROGA OR immergrün) kWh", "(ENSTROGA ODER immergrun) kWh",
                                     "kWh (ENSTROGA OR immergrün)", "(ENSTROGA OR immergrün) UND kWh"])
def test_klammer_mit_oder_und_weiterem_begriff(con, abfrage):
    erg = db.suche(con, abfrage)
    assert sorted(t["name"] for t in erg["treffer"]) == ["a.pdf", "b.pdf"]
    assert erg["ersatz"] is False


def test_zwei_klammergruppen_und_nicht(con):
    assert _namen(con, "(ENSTROGA OR Stadtwerke) (kWh OR Vertrag)") == ["a.pdf", "c.pdf", "d.pdf"]
    assert _namen(con, "kWh NICHT (ENSTROGA ODER immergrün)") == ["d.pdf"]


def test_ersatzsuche_wird_gemeldet(con):
    erg = db.suche(con, "(ENSTROGA OR")  # offene Klammer: echter Syntaxfehler
    assert erg["ersatz"] is True and erg["abfrage"] == '"ENSTROGA"'
    assert sorted(t["name"] for t in erg["treffer"]) == ["a.pdf", "c.pdf"]
    assert "Operatoren" in ausgabe.ergebnisse(erg, "(ENSTROGA OR")
    assert "Operatoren" not in ausgabe.ergebnisse(db.suche(con, "ENSTROGA"), "ENSTROGA")
