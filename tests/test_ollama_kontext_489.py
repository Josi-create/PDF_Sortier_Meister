"""Kontextgroesse (num_ctx) fuer Ollama (Issue #489).

Ohne Angabe rechnet Ollama mit 4096 Token; der Chat-Prompt ist laenger. Das
Programm gibt ``num_ctx`` deshalb selbst mit: nach Bedarf, auf festen Stufen,
nie kleiner als zuvor, nie kleiner als die Einstellung des Nutzers.
"""
import io
import json
import urllib.error

import pytest

from src.ml import ollama_kontext
from src.ml.llm_hinweis import ki_hinweis
from src.ml.llm_provider import LLMConfig, Werkzeug
from src.ml.ollama_provider import OllamaCloudProvider, OllamaProvider

URL = "http://localhost:11434"


class _Server:
    """Ersatz fuer urllib.request.urlopen: je Aufruf ein Eintrag (Dict = 200, sonst (status, body))."""

    def __init__(self, antworten):
        self.antworten = list(antworten)
        self.payloads = []

    def __call__(self, req, timeout=None):
        self.payloads.append(json.loads(req.data.decode("utf-8")) if req.data else None)
        eintrag = self.antworten.pop(0) if self.antworten else {"message": {"content": "{}"}}
        if isinstance(eintrag, tuple):
            status, body = eintrag
            raise urllib.error.HTTPError(req.full_url, status, "Bad Request", {},
                                         io.BytesIO(json.dumps(body).encode("utf-8")))
        return io.BytesIO(json.dumps(eintrag).encode("utf-8"))


@pytest.fixture
def server(monkeypatch):
    def bauen(*antworten):
        fake = _Server(antworten)
        monkeypatch.setattr("urllib.request.urlopen", fake)
        return fake
    return bauen


def _provider(modell="gemma4:12b", klasse=OllamaProvider, **kw):
    return klasse(LLMConfig(api_key=kw.pop("api_key", ""), model=modell, **kw))


def _antwort(text="ok"):
    return {"message": {"role": "assistant", "content": text}}


# --------------------------------------------------------------------------- Stufen und Grenzen

@pytest.mark.parametrize("bedarf,stufe", [
    (1, 8192), (8192, 8192), (8193, 16384), (16384, 16384), (20000, 32768), (32769, 40960), (70000, 73728),
])
def test_stufe_fuer(bedarf, stufe):
    assert ollama_kontext.stufe_fuer(bedarf) == stufe


@pytest.mark.parametrize("vram,dediziert,erwartet", [
    (16303, True, (16384, 32768)),
    (12288, True, (16384, 32768)),
    (8192, True, (16384, 16384)),
    (4096, True, (8192, 16384)),
    (0, False, (8192, 16384)),
])
def test_grenzen_nach_hardware(vram, dediziert, erwartet):
    assert ollama_kontext.grenzen_fuer(vram, dediziert) == erwartet


def test_schaetzung_zaehlt_nachrichten_werkzeuge_und_bilder():
    payload = {
        "messages": [{"role": "user", "content": "x" * 3000, "images": ["a", "b"]}],
        "tools": [{"type": "function", "function": {"name": "suche", "description": "y" * 600}}],
    }
    tokens = ollama_kontext.tokens_schaetzen(payload)
    assert 1000 + 200 + 2 * ollama_kontext.TOKEN_JE_BILD <= tokens <= 1300 + 2 * ollama_kontext.TOKEN_JE_BILD


def test_kontext_waechst_auf_stufen_und_schrumpft_nicht():
    assert ollama_kontext.kontext_waehlen(URL, "m", 3000) == 8192      # Basis der (Test-)Hardware
    assert ollama_kontext.kontext_waehlen(URL, "m", 11000) == 16384    # Chat-Prompt samt Antwortbudget
    assert ollama_kontext.kontext_waehlen(URL, "m", 3000) == 16384     # danach nicht wieder kleiner
    assert ollama_kontext.kontext_waehlen(URL, "anderes", 3000) == 8192  # je Modell getrennt


def test_kappe_begrenzt_den_bedarf():
    # Kappe der Test-Hardware: 16384 - mehr gibt es nur, wenn der Nutzer es so eingestellt hat
    assert ollama_kontext.kontext_waehlen(URL, "m", 30000) == 16384


def test_einstellung_des_nutzers_wird_nicht_verkleinert(monkeypatch):
    monkeypatch.setenv("OLLAMA_CONTEXT_LENGTH", "65536")
    assert ollama_kontext.kontext_waehlen(URL, "m", 3000) == 65536
    # ein fremder Server hat mit der Umgebung dieses Rechners nichts zu tun
    assert ollama_kontext.kontext_waehlen("http://nas.example:11434", "m", 3000) == 8192


def test_schon_groesser_geladenes_modell_bleibt_so():
    assert ollama_kontext.kontext_waehlen(URL, "m", 3000, geladen=lambda: 32768) == 32768
    # die Abfrage laeuft nur bei der ersten Anfrage je Modell
    assert ollama_kontext.kontext_waehlen(URL, "m", 3000, geladen=lambda: 1 / 0) == 32768


def test_kleiner_geladenes_modell_wird_angehoben():
    assert ollama_kontext.kontext_waehlen(URL, "m", 11000, geladen=lambda: 4096) == 16384


def test_werkzeug_ergebnisse_werden_gekuerzt_frage_bleibt():
    payload = {"messages": [
        {"role": "system", "content": "System"},
        {"role": "user", "content": "FRAGE: Was kostet der Stellplatz?"},
        {"role": "tool", "content": "a" * 30000},
        {"role": "tool", "content": "b" * 9000},
    ]}
    assert ollama_kontext.nachrichten_kuerzen(payload, 5000)
    assert ollama_kontext.tokens_schaetzen(payload) <= 5000
    assert payload["messages"][1]["content"] == "FRAGE: Was kostet der Stellplatz?"
    assert payload["messages"][2]["content"].endswith(ollama_kontext.KUERZUNG_HINWEIS)
    # ohne Werkzeug-Ergebnisse wird nichts angefasst
    nur_frage = {"messages": [{"role": "user", "content": "x" * 60000}]}
    assert not ollama_kontext.nachrichten_kuerzen(nur_frage, 5000)
    assert len(nur_frage["messages"][0]["content"]) == 60000


@pytest.mark.parametrize("fehler", [
    "Ollama HTTP 400: request (6420 tokens) exceeds the available context size (4096 tokens), try increasing it",
    "Ollama HTTP 400: the prompt is longer than the context length currently available to the model",
])
def test_kontextfehler_wird_erkannt_und_verstaendlich(fehler):
    assert ollama_kontext.ist_kontextfehler(fehler)
    hinweis = ki_hinweis("Ollama", fehler, "gemma4:12b")
    assert "zu lang" in hinweis.problem and "gemma4:12b" in hinweis.problem
    assert hinweis.art == "kontext"
    assert not ollama_kontext.ist_kontextfehler("Ollama HTTP 404: model 'x' not found")


# --------------------------------------------------------------------------- Provider

def test_sortieren_sendet_num_ctx(server):
    srv = server(_antwort('{"filename": "2026-01-01_Rechnung.pdf", "metadata": {}}'))
    antwort = _provider().suggest_filename("Rechnung vom 01.01.2026", "scan.pdf")
    assert antwort.success
    assert srv.payloads[0]["options"]["num_ctx"] == 8192


def test_chat_mit_langem_prompt_bekommt_die_naechste_stufe(server):
    srv = server(_antwort("Antwort"), _antwort("Antwort"))
    p = _provider()
    suche = Werkzeug("suche", "Volltextsuche", {"type": "object", "properties": {}})
    lang = [{"role": "system", "content": "s" * 3000}, {"role": "user", "content": "d" * 21000}]
    p.chat_mit_werkzeugen(lang, [suche], max_tokens=4000)
    assert srv.payloads[0]["options"]["num_ctx"] == 16384
    # die naechste, kurze Anfrage bleibt bei der Stufe: Ollama laedt das Modell nicht neu
    p.chat_mit_werkzeugen([{"role": "user", "content": "kurz"}], [suche], max_tokens=4000)
    assert srv.payloads[1]["options"]["num_ctx"] == 16384


def test_zwei_provider_desselben_modells_teilen_den_stand(server):
    srv = server(_antwort("Antwort"), _antwort('{"filename": "a.pdf"}'))
    _provider().chat_mit_werkzeugen([{"role": "user", "content": "d" * 30000}], [], max_tokens=4000)
    _provider().suggest_filename("kurz", "scan.pdf")
    assert [p["options"]["num_ctx"] for p in srv.payloads] == [16384, 16384]


def test_zu_langer_werkzeugverlauf_wird_vor_dem_senden_gekuerzt(server):
    srv = server(_antwort("Antwort"))
    nachrichten = [
        {"role": "user", "content": "FRAGE: Summe?"},
        {"role": "assistant", "content": "", "aufrufe": []},
        {"role": "tool", "content": "t" * 90000, "aufruf_id": "1", "name": "dokument_lesen"},
    ]
    _provider().chat_mit_werkzeugen(nachrichten, [], max_tokens=4000)
    payload = srv.payloads[0]
    assert payload["options"]["num_ctx"] == 16384
    # Eingabe plus Antwortbudget passen in den Kontext: Ollama schneidet nichts still ab
    assert ollama_kontext.tokens_schaetzen(payload) + 4000 <= 16384
    assert payload["messages"][0]["content"] == "FRAGE: Summe?"
    assert len(nachrichten[2]["content"]) == 90000  # der Verlauf des Chats selbst bleibt unveraendert


def test_ablehnung_wegen_kontext_wird_mit_der_naechsten_stufe_wiederholt(server):
    srv = server(
        (400, {"error": "request (9000 tokens) exceeds the available context size (8192 tokens), try increasing it"}),
        _antwort('{"filename": "a.pdf"}'),
    )
    antwort = _provider().suggest_filename("kurz", "scan.pdf")
    assert antwort.success
    assert [p["options"]["num_ctx"] for p in srv.payloads] == [8192, 16384]


def test_ablehnung_an_der_kappe_wird_gemeldet(server):
    fehler = {"error": "the prompt is longer than the context length currently available to the model"}
    srv = server((400, fehler), (400, fehler), (400, fehler))
    antwort = _provider().chat_mit_werkzeugen([{"role": "user", "content": "d" * 30000}], [], max_tokens=4000)
    assert "context length" in antwort.fehler
    assert len(srv.payloads) == 1  # schon an der Kappe: kein zweiter Versuch


def test_antwort_ohne_werkzeuge_laesst_dokumente_weg_statt_abzuschneiden(server):
    srv = server(_antwort("Antwort [1]"))
    docs = [{"index": i, "filename": f"d{i}.pdf", "kategorie": "", "steuerjahr": "", "betrag": "",
             "korrespondent": "", "text_snippet": "x" * 9000} for i in range(1, 9)]
    text = _provider().answer_with_context("System", docs, "Was kostet es?", max_tokens=4000)
    assert text == "Antwort [1]"
    payload = srv.payloads[0]
    nutzertext = payload["messages"][1]["content"]
    assert "d1.pdf" in nutzertext and "d8.pdf" not in nutzertext  # die letzten Dokumente fehlen
    assert "Was kostet es?" in nutzertext                         # die Frage steht vollstaendig da
    assert ollama_kontext.tokens_schaetzen(payload) + 4000 <= payload["options"]["num_ctx"]


def test_antwort_ohne_werkzeuge_meldet_kontextfehler_verstaendlich(server):
    server((400, {"error": "the prompt is longer than the context length currently available to the model"}))
    text = _provider().answer_with_context("System", [], "Frage?", max_tokens=1000)
    assert "zu lang für das Modell" in text


def test_ollama_cloud_bekommt_kein_num_ctx(server):
    srv = server(_antwort("Antwort"))
    p = _provider("gpt-oss:120b", OllamaCloudProvider, api_key="k")
    p.chat_mit_werkzeugen([{"role": "user", "content": "d" * 30000}], [], max_tokens=4000)
    assert "num_ctx" not in srv.payloads[0]["options"]
    assert p.prompt_budget_zeichen(4000) is None


def test_andere_anbieter_kennen_die_grenze_nicht():
    from src.ml.llm_provider import LLMProvider

    assert not hasattr(LLMProvider, "prompt_budget_zeichen")


# --------------------------------------------------------------------------- Chat

class _Doc:
    def __init__(self, i):
        self.id, self.index, self.filename = i, i, f"d{i}.pdf"
        self.file_path, self.pdf_id = f"C:/a/d{i}.pdf", ""
        self.text_snippet, self.extra = "x" * 9000, {}
        self.kategorie = self.steuerjahr = self.betrag = self.korrespondent = ""
        self.seite = 0


def test_chat_laesst_vorab_dokumente_weg_wenn_der_prompt_nicht_passt(monkeypatch):
    from src.rag import rag_controller as rc
    from src.utils.config import ChatConfig

    gesehen = {}

    class Provider:
        def is_available(self):
            return True

        def unterstuetzt_werkzeuge(self):
            return True

        def prompt_budget_zeichen(self, antwort_tokens):
            return 30000

        def chat_mit_werkzeugen(self, nachrichten, werkzeuge, max_tokens=1000):
            from src.ml.llm_provider import WerkzeugAntwort
            gesehen["nutzer"] = nachrichten[1]["content"]
            return WerkzeugAntwort(text="Antwort [1]")

    controller = rc.RAGController(db=None, llm_provider=Provider(), chat_config=ChatConfig())
    monkeypatch.setattr(controller, "_doc_to_prompt_dict", lambda d: {
        "index": d.index, "filename": d.filename, "kategorie": "", "steuerjahr": "", "betrag": "",
        "korrespondent": "", "text_snippet": d.text_snippet})
    monkeypatch.setattr(rc, "_als_retrieved_doc", lambda d: d)
    monkeypatch.setattr(rc.Werkzeugkasten, "registriere", lambda self, d: self._dokumente.append(d) or d)
    antwort = controller._ask_mit_werkzeugen("Was kostet es?", None, [_Doc(i) for i in range(1, 9)])
    assert antwort.answer_text.startswith("Antwort")
    assert "d1.pdf" in gesehen["nutzer"] and "d8.pdf" not in gesehen["nutzer"]
    assert "FRAGE: Was kostet es?" in gesehen["nutzer"]
    assert len(gesehen["nutzer"]) <= 30000
