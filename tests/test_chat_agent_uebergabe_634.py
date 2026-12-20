"""Issue #634: Der Chat gibt Aufgaben, die er nicht selbst erledigen kann, an einen Agenten weiter.

Erkennung (Frage oder Antwort), Uebergabe-Prompt (Auftrag, Verlauf, Pfade, keine Schluessel)
und der Dialog zum Fortfuehren in einer anderen KI.
"""
from __future__ import annotations

import sys
from unittest.mock import Mock

import pytest
from PyQt6.QtWidgets import QApplication, QLabel, QPushButton

from src.core import agent_uebergabe as au
from src.gui import agent_dialog
from src.gui.chat_view import ChatView
from src.rag.citation import Citation
from src.rag.rag_controller import RAGResponse
from src.utils.config import ChatConfig


# --------------------------------------------------------------------------- Erkennung


@pytest.mark.parametrize("frage", [
    "Lege einen neuen Ordner an",
    "Speichere das als Datei",
    "Erstelle eine Word-Datei",
    "Bitte die Tabelle bearbeiten",
    "Bitte als Excel", "Als .xlsx", "als docx", "Schreib das in eine Datei",
    "Create an Excel spreadsheet", "Save this as PDF",
    "Bitte an die Krankenkasse schicken",
    "Kannst du das abschicken?",
    "Schick den Brief an Max Mustermann",
    "Ich möchte das bei der Kasse einreichen",
    "Füll bitte das Formular aus",
    "Formular ausfüllen und senden",
    "Den Betrag überweisen",
    "Please send this to the insurance",
    "Fill in the form for me",
])
def test_bitten_ueber_den_chat_hinaus_werden_erkannt(frage):
    assert au.braucht_agent(frage)


@pytest.mark.parametrize("frage", [
    "Wann habe ich die Rechnung geschickt?",
    "Welche Sendung kam zuletzt?",
    "Was steht in der Excel-Datei?",
    "Erstelle eine Zusammenfassung der PDF.",
    "Create a summary of the spreadsheet.",
    "Zeige mir die Tabelle im Chat.",
    "What does this file contain?",
    "Wie hoch war die Stromrechnung 2024?",
    "Zeig mir alle Briefe der Versicherung",
    "",
])
def test_gewoehnliche_fragen_bleiben_im_chat(frage):
    assert not au.braucht_agent(frage)


@pytest.mark.parametrize("antwort", [
    "Hier ist der Entwurf. Abschicken kann ich ihn leider nicht.",
    "Das kann ich nicht selbst versenden.",
    "Das geht über meine Möglichkeiten hinaus.",
    "Ich kann leider keine Datei erstellen.", "Ich kann nicht direkt speichern.",
    "Ich kann kein PDF erzeugen.", "Ich kann keine Dateien öffnen.",
    "Ich kann keine Tabelle bearbeiten.", "Ich kann nicht herunterladen.",
    "Ich kann leider nicht drucken.", "I can't create files.", "I cannot save files.",
    "I can’t open that file.",
    "I can't send emails, but here is a draft.",
])
def test_antwort_die_es_selbst_sagt_wird_erkannt(antwort):
    assert au.braucht_agent("Bitte um Kostenübernahme", antwort)


# --------------------------------------------------------------------------- Prompt


def test_prompt_enthaelt_auftrag_verlauf_und_pfade(tmp_path):
    pfad = str(tmp_path / "Ablage Ä" / "Quittung Sanitätshaus.pdf")
    prompt = au.uebergabe_prompt(
        [au.Schritt("Was steht auf der Quittung?", "Ein Betrag von 42,00 EUR."),
         au.Schritt("Bitte an die Kasse schicken", "Hier ist das Schreiben … Abschicken kann ich es nicht.")],
        [pfad, pfad, ""])
    assert "pdfsuche" in prompt
    assert "Schicke nichts ab" in prompt
    assert "Meine Bitte:\nBitte an die Kasse schicken" in prompt
    assert "Ich: Was steht auf der Quittung?" in prompt
    assert "Chat: Hier ist das Schreiben" in prompt
    assert prompt.count(pfad) == 1


def test_prompt_ohne_schluessel_und_passwoerter():
    prompt = au.uebergabe_prompt([au.Schritt(
        "Mein Schlüssel ist sk-ant-api03-abcdefghijklmnopqrstuvwxyz, Passwort: geheim123",
        "Token=ghp_abcdefghijklmnopqrstuvwxyz0123")])
    assert "sk-ant" not in prompt
    assert "geheim123" not in prompt
    assert "ghp_" not in prompt
    assert au.GEHEIM_ERSATZ in prompt


# --------------------------------------------------------------------------- Chat


class _StubLLM:
    llm_provider = None

    def is_llm_available(self) -> bool:
        return False


def _view(qtbot) -> ChatView:
    view = ChatView(db=None, hybrid_classifier=_StubLLM(), chat_config=ChatConfig(), kompakt=True)
    qtbot.addWidget(view)
    return view


def _runde(view: ChatView, frage: str, antwort: str, citations=()) -> None:
    view._letzte_frage = frage
    view._zeige_antwort(RAGResponse(answer_text=antwort, used_llm=True, citations=list(citations)))


def test_excel_beispiel_669(qtbot):
    frage = "Erstelle eine neue Tabelle mit den von Dir aktuell recherchierten aktualisierten Daten und Zählernummern"
    antwort = "Ich kann keine Excel-Datei anlegen. Hier ist die Tabelle zum Kopieren, z. B. nach Excel …"
    assert au.braucht_agent(frage)
    assert au.braucht_agent("", antwort)
    assert au.braucht_agent(frage, antwort)
    view = _view(qtbot)
    _runde(view, frage, antwort)
    assert [k.text() for k in view.uebergabe_knoepfe()] == ["↗ In anderer KI fortführen …"]


def test_modell_empfiehlt_agent_ohne_schluesselwort(qtbot):
    view = _view(qtbot)
    view._letzte_frage = "Trage den Termin ein"
    view._zeige_antwort(RAGResponse(answer_text="Der Kalender fehlt.", used_llm=True, agent_empfohlen=True))
    assert len(view.uebergabe_knoepfe()) == 1


def test_gewoehnliche_antwort_ohne_knopf(qtbot):
    view = _view(qtbot)
    _runde(view, "Wie hoch war die Rechnung?", "42,00 EUR.")
    assert view.uebergabe_knoepfe() == []


def test_dialog_und_prompt_in_der_zwischenablage(qtbot, tmp_path):
    view = _view(qtbot)
    bezug = tmp_path / "Quittung.pdf"
    beleg = tmp_path / "Ablage" / "Kasse 2025.pdf"
    view.set_bezug(bezug)
    _runde(view, "Was steht auf der Quittung?", "Ein Rezept über 42,00 EUR.")
    _runde(view, "Bitte an die Krankenkasse schicken", "Hier ist das Schreiben [1].",
           [Citation(index=1, filename=beleg.name, file_path=str(beleg), valid=True)])

    knoepfe = view.uebergabe_knoepfe()
    assert [k.text() for k in knoepfe] == ["↗ In anderer KI fortführen …"]
    knoepfe[0].click()
    prompt = QApplication.clipboard().text()
    assert "Meine Bitte:\nBitte an die Krankenkasse schicken" in prompt
    assert "Ich: Was steht auf der Quittung?" in prompt
    assert str(bezug) in prompt and str(beleg) in prompt
    dialog = view.findChild(agent_dialog.AgentDialog)
    assert dialog.isVisible()
    taste = "⌘V" if sys.platform == "darwin" else "Strg+V"
    assert any(taste in label.text() for label in dialog.findChildren(QLabel))
    assert [k.text() for k in dialog.findChildren(QPushButton)][:4] == [
        "Claude öffnen", "ChatGPT öffnen", "Hermes öffnen", "Anderen KI-Client verwenden"]
    dialog.reject()


def test_ohne_agent_ein_knopf_zum_kopieren_und_zuruecksetzen_leert_den_verlauf(qtbot):
    view = _view(qtbot)
    _runde(view, "Erste Frage", "Erste Antwort")
    view._on_reset()
    _runde(view, "Formular ausfüllen", "Hier der Entwurf.")
    knoepfe = view.uebergabe_knoepfe()
    assert [k.text() for k in knoepfe] == ["↗ In anderer KI fortführen …"]
    knoepfe[0].click()
    prompt = QApplication.clipboard().text()
    assert "Formular ausfüllen" in prompt
    assert "Erste Frage" not in prompt

@pytest.mark.parametrize("name", ["Claude", "ChatGPT", "Hermes", "andere"])
def test_client_nur_auf_klick_und_auswahl_merken(qtbot, monkeypatch, tmp_path, name):
    monkeypatch.setattr(agent_dialog, "get_app_data_dir", lambda: tmp_path)
    starts = []
    monkeypatch.setattr(agent_dialog, "client_oeffnen", lambda ziel: starts.append(ziel) is None)
    view = _view(qtbot)
    dialog = agent_dialog.AgentDialog(view)
    dialog.open()
    dialog.merken.setChecked(True)
    pos = (*agent_dialog.CLIENTS, "andere").index(name)
    assert not starts
    dialog.findChildren(QPushButton)[pos].click()
    assert not dialog.isVisible()
    neu = agent_dialog.AgentDialog(view)
    assert neu.merken.isChecked()
    assert neu.findChildren(QPushButton)[pos].isDefault()
    assert starts == ([] if name == "andere" else [name])
    neu.merken.setChecked(False)
    neu.findChildren(QPushButton)[3].click()
    assert not agent_dialog.AgentDialog(view).merken.isChecked()


def test_startfehler_laesst_auftrag_und_dialog_offen(qtbot, monkeypatch):
    monkeypatch.setattr(agent_dialog, "client_oeffnen", lambda ziel: False)
    view = _view(qtbot)
    _runde(view, "Bitte als Excel", "Hier die Daten.")
    view.uebergabe_knoepfe()[0].click()
    dialog = view.findChild(agent_dialog.AgentDialog)
    dialog.findChildren(QPushButton)[0].click()
    assert dialog.fehler.isVisible()
    assert "Bitte als Excel" in QApplication.clipboard().text()
    dialog.reject()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows AppsFolder")
def test_windows_oeffnet_nur_gewaehlte_app_ohne_argumente(monkeypatch):
    shell = Mock()
    apps = [Mock(Name=name) for name in ("Claude", "ChatGPT", "Hermes")]
    shell.NameSpace.return_value.Items.return_value = apps
    monkeypatch.setattr("win32com.client.Dispatch", lambda name: shell)
    assert agent_dialog.client_oeffnen("ChatGPT")
    apps[1].InvokeVerb.assert_called_once_with()
    apps[0].InvokeVerb.assert_not_called()
    apps[2].InvokeVerb.assert_not_called()
    shell.NameSpace.return_value.Items.return_value = []
    assert not agent_dialog.client_oeffnen("Claude")
