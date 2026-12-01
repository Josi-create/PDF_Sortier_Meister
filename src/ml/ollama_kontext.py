"""Kontextgroesse (``num_ctx``) fuer Anfragen an einen lokalen Ollama-Server (Issue #489).

Ollama rechnet ohne Angabe mit seinem Standardkontext (4096 Token). Der Prompt
des Chats ist mit den vorab gefundenen Dokumenten laenger; Ollama lehnt die
Anfrage dann ab (HTTP 400) oder schneidet den Prompt still ab, und die Antwort
wird falsch oder bleibt leer (Messung zu Issue #465). Deshalb gibt das Programm
die Kontextgroesse selbst mit:

- **Bedarf** = geschaetzte Token des Prompts (Nachrichten und Werkzeuge) plus
  das Budget fuer die Antwort (``num_predict``) plus etwas Luft.
- **Feste Stufen** (8192, 16384, 32768), weil Ollama das Modell bei jedem
  Wechsel von ``num_ctx`` neu laedt. Je Server und Modell merkt sich das
  Programm die groesste bisher gebrauchte Stufe und verkleinert sie nicht mehr.
- **Basis und Kappe nach Hardware:** Die Basis gilt von der ersten Anfrage an
  (Sortieren und Chat teilen sich das Modell), die Kappe wird nur fuer lange
  Prompts ueberschritten, wenn der Nutzer selbst mehr eingestellt hat.
- **Einstellung des Nutzers:** Steht ``OLLAMA_CONTEXT_LENGTH`` in der Umgebung
  (lokaler Server) oder ist das Modell schon mit groesserem Kontext geladen,
  bleibt es dabei; das Programm verkleinert nicht.

Qt-frei und ohne Netz ausser :func:`geladener_kontext` (kurze Abfrage ``/api/ps``).
"""

from __future__ import annotations

import json
import os
import threading
import urllib.request
from urllib.parse import urlparse

STUFEN = (8192, 16384, 32768)

# Deutsch mit Zahlen, Tabellen und JSON liegt bei rund 3 bis 3,5 Zeichen je
# Token; 3,0 schaetzt den Bedarf eher zu hoch als zu niedrig.
ZEICHEN_JE_TOKEN = 3.0
# Luft fuer Rollenmarken, Vorlage des Modells und Schaetzfehler
LUFT_TOKEN = 512
# Ein Bild (Vision-Modelle) kostet je nach Modell einige hundert Token
TOKEN_JE_BILD = 1024

# Basis und Kappe, wenn die Hardware nicht erkannt wird
BASIS_UNBEKANNT = 8192
KAPPE_UNBEKANNT = 16384

KUERZUNG_HINWEIS = "\n[… gekürzt: der Kontext des Modells reicht für den ganzen Text nicht …]"

_KONTEXTFEHLER = ("context size", "context length", "context window", "exceeds the available context",
                  "longer than the context")

_sperre = threading.Lock()
# (Server, Modell) -> zuletzt gesendete Kontextgroesse
_stand: dict[tuple[str, str], int] = {}
_grenzen: tuple[int, int] | None = None


def ist_kontextfehler(fehler: str) -> bool:
    """True, wenn Ollama die Anfrage ablehnt, weil sie nicht in den Kontext passt."""
    text = (fehler or "").lower()
    return any(m in text for m in _KONTEXTFEHLER)


def tokens_schaetzen(payload: dict) -> int:
    """Schaetzt die Token der Eingabe einer ``/api/chat``-Anfrage (Nachrichten, Werkzeuge, Bilder)."""
    zeichen = 0
    bilder = 0
    for nachricht in payload.get("messages") or []:
        zeichen += len(str(nachricht.get("content") or "")) + 16
        if nachricht.get("tool_calls"):
            zeichen += len(json.dumps(nachricht["tool_calls"], ensure_ascii=False))
        if nachricht.get("thinking"):
            zeichen += len(str(nachricht["thinking"]))
        bilder += len(nachricht.get("images") or [])
    if payload.get("tools"):
        zeichen += len(json.dumps(payload["tools"], ensure_ascii=False))
    return int(zeichen / ZEICHEN_JE_TOKEN) + bilder * TOKEN_JE_BILD


def stufe_fuer(bedarf: int) -> int:
    """Kleinste Stufe, die den Bedarf deckt; ueber der groessten Stufe das naechste Vielfache von 8192."""
    for stufe in STUFEN:
        if bedarf <= stufe:
            return stufe
    return ((int(bedarf) + 8191) // 8192) * 8192


def grenzen_fuer(vram_mb: int, dediziert: bool) -> tuple[int, int]:
    """(Basis, Kappe) zu einer Hardware.

    Gemessen (Issue #465, RTX 5080): 16384 statt 4096 kostet 0,1 bis 0,8 GB
    Grafikspeicher (gpt-oss:20b 12,7 -> 12,8 GB, gemma4:12b 8,1 -> 8,4 GB).

    - ab 10 GB Grafikspeicher: Basis 16384, Kappe 32768
    - 6 bis unter 10 GB: Basis und Kappe 16384
    - kleinere Karten und Rechner ohne Grafikkarte: Basis 8192, Kappe 16384
      (der Chat braucht meist 16384; das Modell wird dafuer einmal neu geladen)
    """
    if dediziert and vram_mb >= 10000:
        return 16384, 32768
    if dediziert and vram_mb >= 6000:
        return 16384, 16384
    return 8192, 16384


def grenzen() -> tuple[int, int]:
    """(Basis, Kappe) fuer diesen Rechner; einmal je Programmlauf ermittelt."""
    global _grenzen
    with _sperre:
        if _grenzen is not None:
            return _grenzen
    ergebnis = (BASIS_UNBEKANNT, KAPPE_UNBEKANNT)
    try:
        from src.utils import hardware

        if hardware.is_apple_silicon():
            # gemeinsamer Speicher: zwei Drittel gelten als nutzbar (wie recommend())
            ergebnis = grenzen_fuer((hardware.total_ram_mb() * 2) // 3, True)
        else:
            karten = [g for g in hardware.detect_gpus() if g.dedicated]
            if karten:
                ergebnis = grenzen_fuer(max(g.vram_mb for g in karten), True)
            else:
                ergebnis = grenzen_fuer(0, False)
    except Exception:  # noqa: BLE001 - ohne Hardware-Erkennung gelten die vorsichtigen Werte
        pass
    with _sperre:
        if _grenzen is None:
            _grenzen = ergebnis
        return _grenzen


def ist_lokal(base_url: str) -> bool:
    """True fuer einen Ollama-Server auf diesem Rechner."""
    try:
        host = (urlparse(base_url).hostname or "").lower()
    except ValueError:
        return False
    return host in ("localhost", "127.0.0.1", "::1", "0.0.0.0")


def nutzer_kontext(base_url: str) -> int:
    """Kontextgroesse, die der Nutzer fuer seinen lokalen Ollama eingestellt hat (0 = nichts erkennbar)."""
    if not ist_lokal(base_url):
        return 0
    try:
        return max(0, int(os.environ.get("OLLAMA_CONTEXT_LENGTH", "") or 0))
    except ValueError:
        return 0


def geladener_kontext(base_url: str, modell: str, headers: dict | None = None, timeout: float = 1.5) -> int:
    """Kontextgroesse, mit der ``modell`` gerade bei Ollama geladen ist (0 = nicht geladen/unbekannt)."""
    try:
        req = urllib.request.Request(f"{base_url}/api/ps", headers=headers or {})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            daten = json.loads(resp.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 - nur eine Zusatzauskunft
        return 0
    for eintrag in daten.get("models") or []:
        if modell in (eintrag.get("name"), eintrag.get("model")):
            try:
                return max(0, int(eintrag.get("context_length") or 0))
            except (TypeError, ValueError):
                return 0
    return 0


def kontext_waehlen(base_url: str, modell: str, bedarf: int, geladen=None) -> int:
    """Waehlt ``num_ctx`` fuer eine Anfrage und merkt sich den Stand je Server und Modell.

    Args:
        bedarf: geschaetzte Token der Eingabe plus Antwortbudget (ohne Luft).
        geladen: Funktion ohne Argumente, die den Kontext des schon geladenen
            Modells liefert; sie wird nur bei der ersten Anfrage je Modell gerufen.

    Die Wahl faellt nie unter den bisherigen Stand, die Basis der Hardware und
    die Einstellung des Nutzers. Ueber die Kappe geht sie nur, wenn der Nutzer
    selbst mehr eingestellt hat oder das Modell schon so geladen ist.
    """
    basis, kappe = grenzen()
    schluessel = (base_url, modell)
    with _sperre:
        bisher = _stand.get(schluessel, 0)
    untergrenze = max(basis, nutzer_kontext(base_url), bisher)
    if not bisher and geladen is not None:
        try:
            untergrenze = max(untergrenze, int(geladen() or 0))
        except Exception:  # noqa: BLE001
            pass
    gewaehlt = max(untergrenze, min(stufe_fuer(bedarf + LUFT_TOKEN), max(kappe, untergrenze)))
    with _sperre:
        _stand[schluessel] = max(gewaehlt, _stand.get(schluessel, 0))
        return _stand[schluessel]


def kontext_anheben(base_url: str, modell: str, bisher: int) -> int:
    """Naechste Stufe nach einem Kontextfehler (bis zur Kappe); 0, wenn es nicht hoeher geht."""
    _, kappe = grenzen()
    for stufe in STUFEN:
        if stufe > bisher and stufe <= max(kappe, bisher):
            with _sperre:
                _stand[(base_url, modell)] = max(stufe, _stand.get((base_url, modell), 0))
            return stufe
    return 0


def prompt_budget(base_url: str, modell: str, antwort_tokens: int) -> int:
    """So viele Token darf die Eingabe hoechstens haben, damit sie samt Antwort in den Kontext passt."""
    _, kappe = grenzen()
    with _sperre:
        bisher = _stand.get((base_url, modell), 0)
    return max(1024, max(kappe, nutzer_kontext(base_url), bisher) - int(antwort_tokens) - LUFT_TOKEN)


def nachrichten_kuerzen(payload: dict, max_tokens: int) -> bool:
    """Kuerzt Werkzeug-Ergebnisse, bis die Eingabe in ``max_tokens`` passt. True, wenn gekuerzt wurde.

    Angefasst werden nur Nachrichten der Rolle ``tool`` (Suchtreffer, gelesene
    Dokumente), die laengste zuerst; Frage, Systemtext und Antworten des
    Modells bleiben, wie sie sind. So schneidet Ollama nie selbst und still ab.
    """
    gekuerzt = False
    for _ in range(64):
        zuviel = tokens_schaetzen(payload) - max_tokens
        if zuviel <= 0:
            break
        kandidaten = [n for n in payload.get("messages") or []
                      if n.get("role") == "tool" and len(str(n.get("content") or "")) > 400]
        if not kandidaten:
            break
        laengste = max(kandidaten, key=lambda n: len(str(n.get("content") or "")))
        text = str(laengste.get("content") or "").removesuffix(KUERZUNG_HINWEIS)
        neu = max(300, len(text) - int(zuviel * ZEICHEN_JE_TOKEN) - len(KUERZUNG_HINWEIS) - 16)
        if neu >= len(text):
            break
        laengste["content"] = text[:neu] + KUERZUNG_HINWEIS
        gekuerzt = True
    return gekuerzt


def zuruecksetzen() -> None:
    """Vergisst Stand und Hardware-Grenzen (Tests)."""
    global _grenzen
    with _sperre:
        _stand.clear()
        _grenzen = None
