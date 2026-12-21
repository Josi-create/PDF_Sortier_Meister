"""#658 – nur synthetische Nachrichten, einschliesslich eines binaeren Outlook-Containers."""
import struct
from email.message import EmailMessage

import fitz
import pytest
from extract_msg.ole_writer import OleWriter

import helfer_suche as h
from src.core import duplikate, eml_ansicht, office_analyse
from src.rag.retrieval import RetrievalService
from src.search import db, extract
from src.search.pdfsm_daten import PdfsmDaten
from src.search.indexer import Indexer
from src.search.suchindex import Suchindex


def outlook(pfad, pdf=None):
    writer = OleWriter()
    eigenschaften = struct.pack("<HHIQ", 3, 0x340D, 6, 0x40000)
    eigenschaften += struct.pack("<HHIQ", 0x40, 0x0039, 6, 132539760000000000)
    writer.addEntry("__properties_version1.0", bytes(32) + eigenschaften)
    kopf = ("From: test@example.org\r\nTo: ziel@example.org\r\n"
            "Date: Fri, 1 Jan 2021 12:00:00 +0000\r\nMessage-ID: <post@example.org>\r\n")
    for key, wert in {"001A": "IPM.Note", "0037": "Testbrief", "1000": "Wasserzaehler",
                      "1035": "<post@example.org>", "007D": kopf}.items():
        writer.addEntry("__substg1.0_" + key + "001F", wert.encode("utf-16le"))
    if pdf:
        writer.addEntry("__nameid_version1.0", storage=True)
        for nummer in ("0002", "0003", "0004"):
            writer.addEntry(["__nameid_version1.0", "__substg1.0_" + nummer + "0102"], b"")
        ordner = "__attach_version1.0_#00000000"
        writer.addEntry(ordner, storage=True)
        writer.addEntry([ordner, "__properties_version1.0"], bytes(8) + struct.pack("<HHIQ", 3, 0x3705, 6, 1))
        writer.addEntry([ordner, "__substg1.0_37010102"], pdf)
        writer.addEntry([ordner, "__substg1.0_3707001F"], "Anlage.pdf".encode("utf-16le"))
    writer.write(str(pfad))
    return pfad


def nachricht(text="Wasserzaehler", kennung="post@example.org"):
    mail = EmailMessage()
    mail["Subject"] = "Testbrief"
    mail["From"] = "test@example.org"
    mail["To"] = "ziel@example.org"
    mail["Date"] = "Fri, 1 Jan 2021 12:00:00 +0000"
    if kennung:
        mail["Message-ID"] = f"<{kennung}>"
    mail.set_content(text)
    return mail


@pytest.mark.parametrize("endung", [".eml", ".MSG"])
def test_pdf_ist_kontext_und_bleibt_erhalten(tmp_path, endung):
    pfad = tmp_path / ("Mail" + endung)
    with fitz.open() as doc:
        doc.new_page().insert_text((50, 50), "Vertragsnummer 4711")
        pdf = doc.tobytes()
    if endung == ".eml":
        mail = nachricht("Wasserzaehler\nAm Dienstag schrieb A:\nAlte Rechnung")
        mail.add_attachment(pdf, maintype="application", subtype="pdf", filename="Anlage.pdf")
        pfad.write_bytes(mail.as_bytes())
    else:
        outlook(pfad, pdf)
    vorher = pfad.read_bytes()
    daten = eml_ansicht.lesen(pfad)
    assert daten.von == "test@example.org" and daten.an == "ziel@example.org"
    assert daten.anhaenge[0].name == "Anlage.pdf"
    text, _, daten = office_analyse.analysiere(pfad)
    assert "Wasserzaehler" in text and "Alte Rechnung" not in text
    assert "Vertragsnummer 4711" in text and daten[0].year == 2021
    eml_ansicht.ansicht_pdf(pfad, tmp_path / "Vorschau.pdf")
    assert eml_ansicht.pdf_anhaenge_herauslegen(pfad)[0].read_bytes() == pdf
    assert pfad.read_bytes() == vorher


def test_archiv_und_eingang(tmp_path):
    archiv = tmp_path / "Archiv"
    archiv.mkdir()
    msg = outlook(archiv / "Brief.msg")
    eml = tmp_path / "Eingang.eml"
    eml.write_bytes(nachricht().as_bytes())
    config = h.konfig_fuer(tmp_path, wurzeln=[str(archiv)])
    assert Indexer(config, synchron=True).lauf() == 0
    index = Suchindex(config)
    assert index.suche("Wasserzaehler")["gesamt"] == 1
    chat = RetrievalService(PdfsmDaten(index, None))
    quelle = chat.retrieve("Mail Wasserzaehler", bedeutung=False)[0]
    assert quelle.file_path == str(msg) and "Wasserzaehler" in quelle.text_snippet
    assert extract.msg_text(str(msg))["mail_id"] == "post@example.org"
    assert duplikate.moegliche_mailkopien([eml], index.mail_kandidaten) == {eml: {msg}}
    assert duplikate.moegliche_mailkopien([eml, msg]) == {eml: {msg}, msg: {eml}}
    eml.write_bytes(nachricht(kennung=None).as_bytes())
    assert duplikate.moegliche_mailkopien([eml, msg])
    eml.write_bytes(nachricht(kennung="anders@example.org").as_bytes())
    assert not duplikate.moegliche_mailkopien([eml, msg])
    eml.write_bytes(nachricht("Ganz andere Nachricht").as_bytes())
    assert not duplikate.moegliche_mailkopien([eml, msg])
    rows = [dict(typ="mail", filename="Testbrief", datum=1, file_path=str(p)) for p in (msg, eml)]
    assert RetrievalService._ohne_kopien(rows) == rows
    neu = archiv / "Umbenannt.eml"
    eml.rename(neu)
    assert Indexer(config, synchron=True).lauf() == 0
    assert index.suche("andere")["treffer"][0]["pfad"] == str(neu)
    assert index.mail_als_eml(index.suche("Wasserzaehler")["treffer"][0]).read_bytes() == msg.read_bytes()
    # Verschieben und Rueckgaengig melden, ohne erneuten Indexlauf.
    verschoben = msg.rename(archiv / "Neu.msg")
    assert index.datei_verschoben(str(msg), str(verschoben))
    assert chat.retrieve("Wasserzaehler", bedeutung=False)[0].file_path == str(verschoben)
    verschoben.rename(msg)
    assert index.datei_verschoben(str(verschoben), str(msg))
    assert chat.retrieve("Wasserzaehler", bedeutung=False)[0].file_path == str(msg)
    # Index aus einer frueheren Version. Beim naechsten Lauf auch unveraenderte Mails ergaenzen.
    con = db.verbinde(index.db_datei)
    try:
        con.execute("UPDATE dokumente SET mail_id=NULL, mail_abdruck=NULL")
        con.commit()
    finally:
        con.close()
    assert Indexer(config, synchron=True).lauf() == 0
    assert index.mail_kandidaten("post@example.org", "")


def test_ollama_erhaelt_mailtext_und_manuelle_ablage_bleibt_moeglich(tmp_path, monkeypatch):
    from src.ml.llm_provider import LLMConfig
    from src.ml.ollama_provider import OllamaProvider

    pfad = outlook(tmp_path / "Post.msg")
    text, keywords, _ = office_analyse.analysiere(pfad)
    provider = OllamaProvider(LLMConfig(api_key="", model="test", base_url="http://127.0.0.1:11434"))
    anfragen = []

    def antwort(system, prompt, json_mode):
        anfragen.append(prompt)
        return '{"folder":"Wasser","filename":"Verbrauch","confidence":0.8}', None

    monkeypatch.setattr(provider, "_chat", antwort)
    assert provider.classify_document(text, ["Wasser"], keywords).folder_suggestion == "Wasser"
    assert provider.suggest_filename(text, pfad.name).filename_suggestion.startswith("Verbrauch")
    assert len(anfragen) == 2 and all("Wasserzaehler" in prompt for prompt in anfragen)
    monkeypatch.setattr(provider, "_chat", lambda *a, **k: (None, "Offline"))
    assert not provider.suggest_filename(text, pfad.name).success
    assert eml_ansicht.lesen(pfad).text == "Wasserzaehler"


def test_defekte_msg(tmp_path):
    pfad = tmp_path / "Defekt.msg"
    pfad.write_bytes(b"not an email")
    with pytest.raises(eml_ansicht.MailFehler):
        eml_ansicht.lesen(pfad)
    assert office_analyse.analysiere(pfad)[0] == ""
