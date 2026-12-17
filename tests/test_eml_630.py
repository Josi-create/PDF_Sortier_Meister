"""Issue #630: .eml-Dateien lesen und als lesbare Fassung zeigen (Qt-frei). Alle Angaben erfunden."""
from __future__ import annotations

import hashlib
from email.message import EmailMessage
from pathlib import Path

import pytest

from src.core import eml_ansicht as ea
from src.core import office_convert
from src.core.office_convert import ist_office_datei, ist_sortierbar, sortierbare_endungen


def mail_bytes(html: bool = False, anhang: bool = True, betreff: str = "Rückfrage zur Rechnung") -> bytes:
    msg = EmailMessage()
    msg["From"] = "Max Mustermann <max@example.org>"
    msg["To"] = "Erika Musterfrau <erika@example.org>"
    msg["Subject"] = betreff
    msg["Date"] = "Wed, 16 Dec 2026 10:36:00 +0100"
    if html:
        msg.set_content('<html><body><p>Hallo Erika,</p><img src="https://tracker.example.org/p.gif">'
                        "<p>bitte noch die Rechnung prüfen.</p><script>alert(1)</script></body></html>",
                        subtype="html")
    else:
        msg.set_content("Hallo Erika,\n\nbitte noch die Rechnung prüfen.\n\nGruß Max")
    if anhang:
        msg.add_attachment(b"%PDF-1.4\n%%EOF\n", maintype="application", subtype="pdf",
                           filename="Rechnung März.pdf")
    return bytes(msg)


def _mail(tmp_path: Path, name: str = "Erinnerung.eml", **kw) -> Path:
    pfad = tmp_path / name
    pfad.write_bytes(mail_bytes(**kw))
    return pfad


def test_eml_gilt_als_sortierbare_datei(tmp_path):
    p = _mail(tmp_path)
    assert ".eml" in sortierbare_endungen()
    assert ist_office_datei(p) and ist_sortierbar(p)
    assert ist_office_datei(tmp_path / "GROSS.EML")


def test_kopf_text_und_anhaenge(tmp_path):
    mail = ea.lesen(_mail(tmp_path))
    assert mail.von == "Max Mustermann <max@example.org>"
    assert mail.betreff == "Rückfrage zur Rechnung"
    assert mail.datum is not None and mail.datum.year == 2026
    assert "bitte noch die Rechnung prüfen." in mail.text
    assert [(a.name, a.typ) for a in mail.anhaenge] == [("Rechnung März.pdf", "application/pdf")]
    assert mail.anhaenge[0].groesse == len(b"%PDF-1.4\n%%EOF\n")


def test_html_wird_zu_text_ohne_skripte_und_bilder(tmp_path):
    mail = ea.lesen(_mail(tmp_path, html=True, anhang=False))
    assert "bitte noch die Rechnung prüfen." in mail.text
    assert "alert" not in mail.text and "tracker" not in mail.text and "<" not in mail.text


def test_kodierte_kopfzeilen_und_latin1(tmp_path):
    roh = ("From: =?iso-8859-1?q?J=FCrgen_M=FCller?= <j@example.org>\r\n"
           "Subject: =?utf-8?b?R3LDvMOfZQ==?=\r\n"
           "Content-Type: text/plain; charset=iso-8859-1\r\n"
           "Content-Transfer-Encoding: 8bit\r\n\r\n").encode("ascii") + "Schöne Grüße".encode("latin-1")
    p = tmp_path / "alt.eml"
    p.write_bytes(roh)
    mail = ea.lesen(p)
    assert mail.von.startswith("Jürgen Müller")
    assert mail.betreff == "Grüße"
    assert mail.text == "Schöne Grüße"


def test_erste_zeilen_fuer_das_kachelbild(tmp_path):
    zeilen = ea.erste_zeilen(_mail(tmp_path))
    assert zeilen[0] == "Von: Max Mustermann <max@example.org>"
    assert zeilen[1] == "Betreff: Rückfrage zur Rechnung"
    assert zeilen[2].startswith("Datum: 16.12.2026")
    assert "📎 1 Anhang" in zeilen
    assert "Hallo Erika," in zeilen


def test_ansicht_als_pdf_laesst_mail_unveraendert(tmp_path):
    import pymupdf

    p = _mail(tmp_path)
    vorher = hashlib.sha256(p.read_bytes()).hexdigest()
    erg = office_convert.umwandeln(p)
    assert erg.pdf == tmp_path / "Erinnerung.pdf"
    with pymupdf.open(erg.pdf) as doc:
        text = "".join(s.get_text() for s in doc)
    assert "Rückfrage zur Rechnung" in text and "Rechnung März.pdf" in text and "Hallo Erika" in text
    assert hashlib.sha256(p.read_bytes()).hexdigest() == vorher
    assert office_convert.umwandler_verfuegbar(".eml")


def test_leere_und_zu_grosse_datei(tmp_path, monkeypatch):
    leer = tmp_path / "leer.eml"
    leer.write_bytes(b"")
    with pytest.raises(ea.MailFehler):
        ea.lesen(leer)
    assert ea.erste_zeilen(leer) == []
    with pytest.raises(office_convert.UmwandlungFehler):
        office_convert.umwandeln(leer)
    monkeypatch.setattr(ea, "MAX_BYTES", 10)
    with pytest.raises(ea.MailFehler):
        ea.lesen(_mail(tmp_path))


def test_kaputte_mail_stuerzt_nicht_ab(tmp_path):
    p = tmp_path / "kaputt.eml"
    p.write_bytes(b"\x00\xff\xfe Das ist keine Mail \x00\x01" * 100)
    mail = ea.lesen(p)  # der Parser ist nachsichtig: Text oder leer, aber kein Absturz
    assert isinstance(mail.text, str)


def test_viele_teile_und_tiefe_verschachtelung(tmp_path, monkeypatch):
    msg = EmailMessage()
    msg["Subject"] = "Viele"
    msg.set_content("Text")
    for i in range(30):
        msg.add_attachment(b"x", maintype="application", subtype="octet-stream", filename=f"{i}.bin")
    p = tmp_path / "viele.eml"
    p.write_bytes(bytes(msg))
    monkeypatch.setattr(ea, "MAX_TEILE", 10)
    mail = ea.lesen(p)
    assert mail.unvollstaendig and len(mail.anhaenge) < 30
    assert "nicht alle Teile" in ea.ansicht_text(mail)

    # 200-fach verschachteltes multipart: keine Rekursion, sauber abgeschnitten
    teile = ["Content-Type: multipart/mixed; boundary=b%d\r\n\r\n--b%d\r\n" % (i, i) for i in range(200)]
    p.write_bytes(("Subject: tief\r\n" + "".join(teile) + "Content-Type: text/plain\r\n\r\ninnen\r\n").encode())
    monkeypatch.setattr(ea, "MAX_TEILE", 500)
    mail = ea.lesen(p)
    assert mail.betreff == "tief"


def test_text_fuer_ordner_und_namensvorschlaege(tmp_path):
    from src.core.office_analyse import analysiere

    text, _, daten = analysiere(_mail(tmp_path))
    assert "Rückfrage zur Rechnung" in text and "Max Mustermann" in text
    assert daten and daten[0].date().isoformat() == "2026-12-16"
