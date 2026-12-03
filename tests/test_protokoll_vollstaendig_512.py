"""Issue #512: Protokolldatei vollstaendig, keine Schluesselteile darin."""
import logging
import re
import types
from pathlib import Path

import pytest

from src.utils import logging_config

SRC = Path(__file__).resolve().parent.parent / "src"


@pytest.fixture
def protokolldatei(tmp_path, monkeypatch):
    """Richtet das Protokoll in ``tmp_path`` ein und stellt danach den alten Stand her."""
    haupt = logging.getLogger("pdf_sortier_meister")
    alte_handler, altes_level = list(haupt.handlers), haupt.level
    alter_logger = logging_config._logger
    monkeypatch.setattr(logging_config, "get_app_data_dir", lambda *a, **k: tmp_path)
    logging_config.setup_logging(console_output=False)
    yield tmp_path / "logs" / "pdf_sortier_meister.log"
    for h in haupt.handlers:
        h.close()
    haupt.handlers[:] = alte_handler
    haupt.setLevel(altes_level)
    logging_config._logger = alter_logger


def _lesen(pfad: Path) -> str:
    for h in logging.getLogger("pdf_sortier_meister").handlers:
        h.flush()
    return pfad.read_text(encoding="utf-8")


def test_kein_modul_meldet_sich_mit_modulnamen_an():
    """``getLogger(__name__)`` haengt nicht am Protokoll des Programms."""
    funde = [
        f"{p.relative_to(SRC)}"
        for p in SRC.rglob("*.py")
        if re.search(r"getLogger\(\s*__name__\s*\)", p.read_text(encoding="utf-8"))
    ]
    assert funde == []


def test_warnung_aus_modul_landet_in_protokolldatei(protokolldatei):
    from src.gui import seiten_bearbeiten

    seiten_bearbeiten.logger.warning("Probe aus Seiten bearbeiten 512")
    assert "Probe aus Seiten bearbeiten 512" in _lesen(protokolldatei)


def test_schluesselteile_werden_unkenntlich(protokolldatei):
    log = logging.getLogger("pdf_sortier_meister.cache")
    log.warning("Incorrect API key provided: sk-proj-abcd****************wxyz. Mehr")
    try:
        raise RuntimeError("Fehler mit sk-or-v1-1234567890abcdef")
    except RuntimeError:
        log.exception("Ausnahme")
    text = _lesen(protokolldatei)
    assert "abcd" not in text and "wxyz" not in text and "1234567890" not in text
    assert "sk-***" in text
    assert "Mehr" in text


def test_abgelehnter_schluessel_beim_namensvorschlag(protokolldatei):
    from src.ml.llm_provider import LLMConfig
    from src.ml.openai_provider import OpenAIProvider

    class AuthFehler(Exception):
        pass

    def ablehnen(**kw):
        raise AuthFehler("Error code: 401 - Incorrect API key provided: sk-proj-geheim****1234.")

    p = OpenAIProvider(LLMConfig(api_key="sk-proj-geheim1234", model="gpt-4.1-nano"))
    p._openai = types.SimpleNamespace(
        APIConnectionError=type("A", (Exception,), {}),
        RateLimitError=type("B", (Exception,), {}),
        AuthenticationError=AuthFehler,
    )
    p._client = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=ablehnen))
    )
    p.is_available = lambda: True

    r = p.suggest_filename(text="Rechnung", current_filename="scan.pdf")
    assert r.success is False
    assert "geheim" not in r.error_message and "sk-" not in r.error_message

    # So schreibt der Vorab-Cache die Meldung ins Protokoll (src/core/pdf_cache.py)
    logging.getLogger("pdf_sortier_meister.cache").warning(
        f"LLM-Pre-Cache Fehler für scan.pdf: {r.error_message}"
    )
    assert "geheim" not in _lesen(protokolldatei)
