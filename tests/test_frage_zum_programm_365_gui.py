"""„Hilfe › Frage zum Programm…“ (Issue #365, zweiter Teil): Antworten aus dem Handbuch."""

from pathlib import Path

import pytest
from PyQt6.QtWidgets import QLabel

from src.gui.chat_view import ChatView
from src.gui.handbuch import HANDBUCH_WURZEL, HandbuchDialog
from src.rag.handbuch_frage import HandbuchAntwort, HandbuchController, abschnitte, passende_stellen
from src.utils.config import ChatConfig


def _handbuch(tmp_path: Path) -> Path:
    ordner = tmp_path / "Handbüch" / "de"
    ordner.mkdir(parents=True)
    (ordner / "01-ordner.md").write_text(
        "# Ordner\n\nEinleitung zu den Ordnern.\n\n"
        "## Scan-Ordner\n\nDen Scan-Ordner wählt man unter Datei.\n\n"
        "## Zielordner\n\nZielordner fügt man mit dem Plus hinzu.\n",
        encoding="utf-8",
    )
    fuelltext = "\n\n".join(f"Zeile {n} zum Stapeln." for n in range(80))
    (ordner / "02-stapeln.md").write_text(
        "# Stapeln und Trennen\n\n## PDFs stapeln\n\n" + fuelltext + "\n\n"
        "## PDF trennen\n\nEin PDF trennt man mit der Schere. Siehe [Ordner](01-ordner.md).\n\n"
        "```\n# kein Kapitel\n## kein Abschnitt\n```\n",
        encoding="utf-8",
    )
    return ordner


class _KI:
    def __init__(self, antwort="", fehler=None, verfuegbar=True):
        self.antwort, self.fehler, self.verfuegbar = antwort, fehler, verfuegbar
        self.aufrufe = []

    def is_available(self):
        return self.verfuegbar

    def answer_with_context(self, system_prompt, context_docs, user_question, max_tokens=1000):
        self.aufrufe.append((system_prompt, context_docs, user_question))
        if self.fehler:
            raise self.fehler
        return self.antwort


class _StubLLM:
    llm_provider = None

    def is_llm_available(self) -> bool:
        return False


# -- Stellen finden -------------------------------------------------------------------------


def test_abschnitte_teilen_nach_zwischenueberschriften(tmp_path):
    stellen = abschnitte(_handbuch(tmp_path))
    assert [s.titel for s in stellen] == [
        "Ordner",
        "Ordner › Scan-Ordner",
        "Ordner › Zielordner",
        "Stapeln und Trennen › PDFs stapeln",
        "Stapeln und Trennen › PDF trennen",
    ]
    assert "## kein Abschnitt" in stellen[-1].text  # Codeblock bleibt Text
    assert abschnitte(tmp_path / "fehlt") == []


def test_passende_stelle_steht_vorn_und_unsinn_findet_nichts(tmp_path):
    ordner = _handbuch(tmp_path)
    assert passende_stellen("Wie trenne ich ein PDF?", ordner)[0].abschnitt == "PDF trennen"
    assert passende_stellen("Wo stelle ich den Scan-Ordner ein?", ordner)[0].abschnitt == "Scan-Ordner"
    assert passende_stellen("Wie koche ich Nudeln?", ordner) == []
    assert passende_stellen("", ordner) == []
    assert passende_stellen("wie ist das", ordner) == []  # nur Füllwörter


@pytest.mark.parametrize(
    "sprache, frage, datei",
    [
        ("de", "Was mache ich mit .max Dateien?", "09-fragen.md"),
        ("de", "Wie richte ich Ollama ein?", "06-ki.md"),
        ("en", "How do I set up Ollama?", "06-ki.md"),
        ("en", "Which keyboard shortcuts are there?", "08-tastenkuerzel.md"),
    ],
)
def test_echtes_handbuch_liefert_das_richtige_kapitel(sprache, frage, datei):
    stellen = passende_stellen(frage, HANDBUCH_WURZEL / sprache)
    assert stellen and stellen[0].datei.name == datei


# -- Controller -----------------------------------------------------------------------------


def test_ohne_ki_kommt_die_stelle_als_text(tmp_path):
    ordner = _handbuch(tmp_path)
    for ki in (None, _KI(verfuegbar=False)):
        antwort = HandbuchController(ki, ChatConfig(), ordner=ordner).ask("Wie trenne ich ein PDF?")
        assert isinstance(antwort, HandbuchAntwort)
        assert not antwort.used_llm and not antwort.ki_hinweis
        assert antwort.stellen[0].abschnitt == "PDF trennen"
        assert "Schere" in antwort.stellen[0].text


def test_mit_ki_stuetzt_sich_die_antwort_nur_auf_das_handbuch(tmp_path):
    ordner = _handbuch(tmp_path)
    ki = _KI("Mit der Schere [1]. Mehr dazu in [9].")
    meldungen = []
    antwort = HandbuchController(ki, ChatConfig(), ordner=ordner).ask(
        "Wie trenne ich ein PDF?", fortschritt=meldungen.append
    )
    assert antwort.used_llm
    assert antwort.answer_text == "Mit der Schere [1]. Mehr dazu in ."  # erfundene Nummer entfernt
    assert [s.abschnitt for s in antwort.stellen] == ["PDF trennen"]  # nur die genannte Stelle
    _prompt, kontext, frage = ki.aufrufe[0]
    assert frage == "Wie trenne ich ein PDF?"
    assert kontext[0]["filename"] == "Stapeln und Trennen › PDF trennen"
    assert "Schere" in kontext[0]["text_snippet"]
    assert len(meldungen) == 2


def test_nummern_werden_auf_die_genannten_stellen_umgestellt(tmp_path):
    ki = _KI("Erst [2], dann [1], noch einmal [2].")
    antwort = HandbuchController(ki, ChatConfig(), ordner=_handbuch(tmp_path)).ask("Scan-Ordner und Zielordner")
    assert antwort.answer_text == "Erst [1], dann [2], noch einmal [1]."
    assert len(antwort.stellen) == 2
    assert antwort.stellen[0].titel == ki.aufrufe[0][1][1]["filename"]


def test_scheitert_die_ki_kommt_trotzdem_die_stelle(tmp_path):
    ordner = _handbuch(tmp_path)
    for ki in (_KI(fehler=RuntimeError("kaputt")), _KI(antwort="  ")):
        antwort = HandbuchController(ki, ChatConfig(), ordner=ordner).ask("Wie trenne ich ein PDF?")
        assert not antwort.used_llm
        assert antwort.ki_hinweis
        assert antwort.stellen[0].abschnitt == "PDF trennen"
    antwort = HandbuchController(_KI(fehler=RuntimeError("kaputt")), None, ordner=ordner).ask("PDF trennen")
    assert antwort.ki_fehler_roh == "kaputt"


def test_ohne_treffer_wird_die_ki_nicht_gefragt(tmp_path):
    ki = _KI("erfunden")
    antwort = HandbuchController(ki, ChatConfig(), ordner=_handbuch(tmp_path)).ask("Wie koche ich Nudeln?")
    assert antwort.stellen == [] and not antwort.used_llm
    assert ki.aufrufe == []


# -- Chat -----------------------------------------------------------------------------------


def _view(qtbot, tmp_path, ki=None):
    view = ChatView(db=None, hybrid_classifier=_StubLLM(), chat_config=ChatConfig())
    qtbot.addWidget(view)
    ordner = _handbuch(tmp_path)
    view._handbuch_controller_bauen = lambda: HandbuchController(ki, view.chat_config, ordner=ordner)
    return view


def _fragen(qtbot, view, frage):
    view.input_edit.setPlainText(frage)
    view._on_send()
    qtbot.waitUntil(lambda: view._chat_thread is None, timeout=5000)


def _blasen(view, eigenschaft):
    return [b for b in view._history_container.findChildren(QLabel) if b.property(eigenschaft)]


def test_zeile_frage_zum_programm_und_bezug(qtbot, tmp_path):
    view = _view(qtbot, tmp_path)
    view.show()
    view.set_bezug(tmp_path / "Brief Müller.pdf")
    assert view.bezug_box.isVisible() and not view.handbuch_leiste.isVisible()

    view.set_handbuch_modus(True)
    assert view.handbuch_modus
    assert view.handbuch_leiste.isVisible() and not view.bezug_box.isVisible()
    assert "Programm" in view.input_edit.placeholderText()
    view.set_bezug(tmp_path / "Anderer Brief.pdf")  # Wechsel in den Chat setzt den Bezug neu
    assert not view.bezug_box.isVisible()

    view.handbuch_beenden_btn.click()  # ✕
    assert not view.handbuch_modus
    assert not view.handbuch_leiste.isVisible() and view.bezug_box.isVisible()
    assert view.bezug.name == "Anderer Brief.pdf"


def test_ohne_ki_zeigt_der_chat_die_stelle_und_springt_ins_handbuch(qtbot, tmp_path):
    view = _view(qtbot, tmp_path)
    view.set_handbuch_modus(True)
    _fragen(qtbot, view, "Wie trenne ich ein PDF?")

    assert view._controller is None  # der Dokumenten-Chat wurde nicht bemüht
    (antwort,) = _blasen(view, "handbuch_antwort")
    assert "Schere" in antwort.text() and "PDF trennen" in antwort.text()
    assert "01-ordner.md" not in antwort.text()  # Links aus dem Handbuch-Text führen nirgends hin
    (quellen,) = _blasen(view, "handbuch_quellen")
    assert "Stapeln und Trennen › PDF trennen" in quellen.text()

    with qtbot.waitSignal(view.handbuch_requested, timeout=1000) as signal:
        quellen.linkActivated.emit("1")
    datei, abschnitt = signal.args
    assert Path(datei).name == "02-stapeln.md" and abschnitt == "PDF trennen"


def test_mit_ki_stehen_antwort_und_quelle_im_chat(qtbot, tmp_path):
    view = _view(qtbot, tmp_path, ki=_KI("Mit der **Schere** [1]."))
    view.set_handbuch_modus(True)
    _fragen(qtbot, view, "Wie trenne ich ein PDF?")

    (antwort,) = _blasen(view, "handbuch_antwort")
    assert "Schere" in antwort.text() and 'href="1"' in antwort.text()
    (quellen,) = _blasen(view, "handbuch_quellen")
    assert "[1] Stapeln und Trennen › PDF trennen" in quellen.text()
    with qtbot.waitSignal(view.handbuch_requested, timeout=1000) as signal:
        antwort.linkActivated.emit("1")
    assert signal.args[1] == "PDF trennen"


def test_nichts_gefunden_bietet_das_handbuch_an(qtbot, tmp_path):
    view = _view(qtbot, tmp_path)
    view.set_handbuch_modus(True)
    _fragen(qtbot, view, "Wie koche ich Nudeln?")
    assert not _blasen(view, "handbuch_antwort")
    blase = [b for b in view._history_container.findChildren(QLabel) if "handbuch:" in b.text()][0]
    with qtbot.waitSignal(view.handbuch_requested, timeout=1000) as signal:
        blase.linkActivated.emit("handbuch:")
    assert signal.args == ["", ""]


def test_nach_dem_beenden_gilt_die_frage_wieder_den_dokumenten(qtbot, tmp_path):
    from src.rag.rag_controller import RAGResponse

    class _Dokumente:
        chat_session = None

        def __init__(self):
            self.fragen = []

        def reset(self):
            pass

        def ask(self, question):
            self.fragen.append(question)
            return RAGResponse(answer_text="", used_llm=False)

    view = _view(qtbot, tmp_path)
    view._controller = _Dokumente()
    view.set_handbuch_modus(True)
    _fragen(qtbot, view, "Wie trenne ich ein PDF?")
    assert view._controller.fragen == []
    view.set_handbuch_modus(False)
    _fragen(qtbot, view, "Rechnung vom Januar")
    assert view._controller.fragen == ["Rechnung vom Januar"]


# -- Handbuch-Fenster -----------------------------------------------------------------------


def test_handbuch_springt_zum_abschnitt(qtbot, tmp_path):
    ordner = _handbuch(tmp_path)
    dialog = HandbuchDialog(ordner=ordner)
    qtbot.addWidget(dialog)
    dialog.resize(600, 300)
    dialog.show()
    qtbot.waitExposed(dialog)

    assert dialog.zeige_stelle(str(ordner / "02-stapeln.md"), "PDF trennen") is True
    assert dialog.aktuelle_zeile() == 1
    assert dialog.text.textCursor().block().text() == "PDF trennen"
    assert dialog.text.verticalScrollBar().value() > 0  # weit unten, also gerollt

    assert dialog.zeige_stelle(ordner / "01-ordner.md", "gibt es nicht") is True  # Kapitelanfang
    assert dialog.aktuelle_zeile() == 0
    assert dialog.text.verticalScrollBar().value() == 0
    assert dialog.zeige_stelle(ordner / "99-fehlt.md", "x") is False
