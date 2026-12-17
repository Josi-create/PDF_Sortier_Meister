"""Issue #642: PDF-Anhaenge einer .eml neben die Mail legen (Qt-frei). Alle Angaben erfunden."""
from __future__ import annotations

from email.message import EmailMessage

import pytest

from src.core import eml_ansicht as ea
from tests.test_eml_630 import mail_bytes

PDF = b"%PDF-1.4\n%%EOF\n"


def _mail_mit_anhaengen(*anhaenge: tuple[str, bytes, str]) -> bytes:
    msg = EmailMessage()
    msg["From"] = "Max Mustermann <max@example.org>"
    msg["Subject"] = "Rechnungen"
    msg.set_content("Anbei die Rechnungen.")
    for name, daten, typ in anhaenge:
        haupt, unter = typ.split("/")
        msg.add_attachment(daten, maintype=haupt, subtype=unter, filename=name)
    return bytes(msg)


def test_pdf_anhang_landet_neben_der_mail(tmp_path):
    eml = tmp_path / "Erinnerung.eml"
    eml.write_bytes(mail_bytes())
    vorher = eml.read_bytes()
    assert ea.pdf_anhang_anzahl(eml) == 1
    abgelegt = ea.pdf_anhaenge_herauslegen(eml)
    assert abgelegt == [tmp_path / "Rechnung März.pdf"]
    assert abgelegt[0].read_bytes() == PDF
    assert eml.read_bytes() == vorher  # die Mail bleibt unveraendert
    assert not list(tmp_path.glob("*.part"))


def test_gleiche_namen_bekommen_nummer_nichts_wird_ueberschrieben(tmp_path):
    eml = tmp_path / "m.eml"
    eml.write_bytes(mail_bytes())
    (tmp_path / "Rechnung März.pdf").write_bytes(b"alt")
    erst = ea.pdf_anhaenge_herauslegen(eml)
    zweit = ea.pdf_anhaenge_herauslegen(eml)
    assert (tmp_path / "Rechnung März.pdf").read_bytes() == b"alt"
    assert [p.name for p in erst + zweit] == ["Rechnung März (2).pdf", "Rechnung März (3).pdf"]


def test_nur_pdf_anhaenge_keine_anderen(tmp_path):
    eml = tmp_path / "m.eml"
    eml.write_bytes(_mail_mit_anhaengen(
        ("Foto.jpg", b"\xff\xd8\xff", "image/jpeg"),
        ("Rechnung 1.pdf", PDF, "application/pdf"),
        ("Tabelle.xlsx", b"PK\x03\x04", "application/octet-stream"),
        ("Mahnung.PDF", PDF, "application/octet-stream"),
    ))
    assert ea.pdf_anhang_anzahl(eml) == 2
    assert sorted(p.name for p in ea.pdf_anhaenge_herauslegen(eml)) == ["Mahnung.pdf", "Rechnung 1.pdf"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["Mahnung.pdf", "Rechnung 1.pdf", "m.eml"]


def test_gefaehrlicher_anhangsname_bleibt_im_ordner(tmp_path):
    ordner = tmp_path / "Scan"
    ordner.mkdir()
    eml = ordner / "m.eml"
    eml.write_bytes(_mail_mit_anhaengen(("..\\..\\boese.pdf", PDF, "application/pdf")))
    abgelegt = ea.pdf_anhaenge_herauslegen(eml)
    assert len(abgelegt) == 1 and abgelegt[0].parent == ordner
    assert not (tmp_path / "boese.pdf").exists()


def test_mail_ohne_pdf_anhang(tmp_path):
    eml = tmp_path / "m.eml"
    eml.write_bytes(mail_bytes(anhang=False))
    assert ea.pdf_anhang_anzahl(eml) == 0
    assert ea.pdf_anhaenge_herauslegen(eml) == []
    assert [p.name for p in tmp_path.iterdir()] == ["m.eml"]


def test_fehlende_oder_zu_grosse_mail(tmp_path, monkeypatch):
    fehlt = tmp_path / "fehlt.eml"
    assert ea.pdf_anhang_anzahl(fehlt) == 0
    with pytest.raises(ea.MailFehler):
        ea.pdf_anhaenge_herauslegen(fehlt)
    eml = tmp_path / "m.eml"
    eml.write_bytes(mail_bytes())
    monkeypatch.setattr(ea, "MAX_BYTES", 10)
    assert ea.pdf_anhang_anzahl(eml) == 0
    with pytest.raises(ea.MailFehler):
        ea.pdf_anhaenge_herauslegen(eml)
