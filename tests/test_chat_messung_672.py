"""Laufzeit pro Anfrage, auch bei Fehlern, Abbruch und Cache-Treffern."""
import pytest

from src.core import chat_messung as m
from src.gui.chat_laufzeit import LaufzeitZeile
from src.gui.chat_worker import ChatWorker
from src.ml.llm_provider import WerkzeugAntwort, WerkzeugAufruf
from src.rag.rag_controller import RAGController
from src.utils.config import ChatConfig
from tests.test_rag_controller_werkzeuge import FRAGE, _WerkzeugLLM, sammlung  # noqa: F401


def test_zeiten_mit_abbruch_und_zweitem_versuch(qtbot):
    zeit = [0.0]
    messung = m.Messung(uhr=lambda: zeit[0])

    def modell():
        m.modellversuch()
        m.modellversuch()
        zeit[0] += 3
        assert messung.bilanz()["ki"] == 3
        raise RuntimeError()

    with messung.aktiv():
        m.gemessen("suche", zeit.__setitem__, 0, 1)
        m.gemessen("werkzeuge", zeit.__setitem__, 0, 3)
        m.dokument("A.pdf", " ")
        m.dokument("B.pdf", "Text")
        m.dokument("B.pdf", "weiterer Text")
        with pytest.raises(RuntimeError):
            m.gemessen("ki", modell)
    zeit[0] += 0.5
    b = messung.bilanz()
    assert b == dict(gesamt=6.5, suche=1, werkzeuge=2, ki=3, dokumente=1, aufrufe=2,
                     wiederholt=1, rueckfall=0, cache=0)
    zeile = LaufzeitZeile(b)
    qtbot.addWidget(zeile)
    assert "KI-Aufrufe: 2" in zeile.kurz.text() and zeile.details.isHidden()
    zeile.knopf.click()
    assert not zeile.details.isHidden() and "Wiederholungen: 1" in zeile.details.text()


def test_provider_kuerzt_kontext():
    docs = [{"file_path": name, "text_snippet": "Text"} for name in ("A.pdf", "B.pdf")]
    messung = m.Messung()
    with messung.aktiv():
        m.kontext(docs)
        m.gemessen("ki", m.kontext, docs[:1])
    assert messung.bilanz()["dokumente"] == 1


def _frage(ctrl, bezug):
    worker = ChatWorker(ctrl, FRAGE, bezug)
    antworten = []
    worker.finished.connect(antworten.append)
    worker.run()
    assert antworten
    return worker.messung.bilanz()


def test_werkzeuge_dokumente_und_cache(sammlung):
    db, bezug = sammlung
    lesen = WerkzeugAufruf("dokument_lesen", {"dokument": "D2"})
    llm = _WerkzeugLLM([WerkzeugAntwort(aufrufe=[lesen]), WerkzeugAntwort(text="kurz", abgeschnitten=True),
                        WerkzeugAntwort(text="vollständig")])
    llm.prompt_budget_zeichen = lambda tokens: 1  # nur D1 vorab, D2 gelesen, D3 nicht mitgegeben
    ctrl = RAGController(db, llm, ChatConfig())
    b = _frage(ctrl, bezug)
    assert b["aufrufe"] == 3 and b["wiederholt"] == 1
    assert b["dokumente"] == 2
    cache = _frage(ctrl, bezug)
    assert cache["cache"] == 1 and not cache["aufrufe"] and not cache["dokumente"]
    assert len(llm.aufrufe) == 3


def test_rueckfall_und_offline(sammlung):
    db, bezug = sammlung
    llm = _WerkzeugLLM([WerkzeugAntwort(fehler="Test")])
    b = _frage(RAGController(db, llm, ChatConfig()), bezug)
    assert b["aufrufe"] == 2 and b["rueckfall"] == 1 and b["dokumente"] == 3
    b = _frage(RAGController(db, None, ChatConfig()), bezug)
    assert not b["aufrufe"] and not b["dokumente"]
