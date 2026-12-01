"""Messreihe zu Issue #465: Ollama-Modelle an erfundenen Testdokumenten.

Misst ueber denselben Weg wie das Programm: Text aus dem PDF (``PDFAnalyzer``),
dann ``OllamaProvider.suggest_filename`` mit dessen Prompt, Einstellungen und
Denkstufe. Je Modell und Dokument: Treffer bei Kategorie, Datum, Betrag,
Absender und Dateiname, Zeit, Token/s, belegter Grafikspeicher.

Laeuft unbeaufsichtigt:
- eigener Ollama-Server auf Port 11435 mit Standard-Einstellungen (die
  OLLAMA_*-Variablen des Rechners ausser OLLAMA_MODELS werden nicht vererbt),
- eigenes, leeres Profil (APPDATA zeigt in den Ausgabeordner), das echte
  Profil von PDF Sortier Meister wird weder gelesen noch geschrieben,
- Ergebnisse nach jedem Dokument in ``ergebnisse.jsonl`` (fortsetzbar),
- scheitert ein Modell, geht es mit dem naechsten weiter,
- hoert nach ``--stunden`` von selbst auf,
- ``--nur-prozessor`` versteckt die Grafikkarte vor Ollama (Stufe "ohne Grafikkarte").

Aufruf:
    python tools/messreihe_465/messen.py --ausgabe <ordner> [--stunden 7]
        [--modelle a,b] [--durchgaenge 2] [--dokumente 3]
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import json
import os
import re
import subprocess
import sys
import time
import traceback
import urllib.request
from datetime import datetime
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
PORT = 11435
BASIS = f"http://127.0.0.1:{PORT}"

# (Stufe, Modell, Hinweis). Reihenfolge = Reihenfolge der Messung: zuerst die
# heutigen Empfehlungen aus MODEL_TIERS, dann die Kandidaten je Stufe.
MODELLE = [
    ("16", "gpt-oss:20b", "heute ab 16 GB"),
    ("10", "gemma4:12b", "heute ab 10 GB"),
    ("4", "gemma3:4b", "heute ab 4 GB"),
    ("cpu", "gemma3:1b", "heute ohne Grafikkarte"),
    ("4", "qwen3.5:4b", "Kandidat"),
    ("4", "ministral-3:3b", "Kandidat"),
    ("4", "gemma4:e2b-it-qat", "Kandidat (4,3 GB Datei)"),
    ("4", "llama3.2:latest", "Vergleich, 3b"),
    ("8", "qwen3.5:9b", "Kandidat"),
    ("8", "ministral-3:8b", "Kandidat"),
    ("8", "qwen3:8b", "Kandidat"),
    ("10", "gemma3:12b", "Kandidat"),
    ("10", "gemma4:e4b", "Kandidat"),
    ("12", "qwen3:14b-q4_K_M", "Kandidat"),
    ("12", "ministral-3:14b", "Kandidat"),
    ("12", "phi4:14b", "Kandidat"),
    ("16", "hf.co/ISTA-DASLab/Qwen3.8-27B-GSQ-RCO-GGUF:Qwen3.8-27B-GSQ-RCO-IQ3_S.gguf",
     "Kandidat, kleine Variante (IQ3_S, 12 GB)"),
    ("16", "gemma4:26b-a4b-it-qat", "Kandidat (15 GB Datei, knapp)"),
]

KATEGORIEN = ["Rechnung", "Vertrag", "Steuer", "Versicherung", "Bank", "Gehalt", "Arzt", "Energie", "Sonstiges"]


def jetzt() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Lauf:
    def __init__(self, ausgabe: Path, nur_prozessor: bool = False):
        self.ausgabe = ausgabe
        self.nur_prozessor = nur_prozessor
        self.kontext: int | None = None  # None = Ollamas Standard
        ausgabe.mkdir(parents=True, exist_ok=True)
        self.protokoll_datei = ausgabe / "protokoll.log"
        self.ergebnis_datei = ausgabe / "ergebnisse.jsonl"
        self.geladen_datei = ausgabe / "neu_geladene_modelle.txt"
        self.server: subprocess.Popen | None = None

    def log(self, text: str) -> None:
        zeile = f"{jetzt()} | {text}"
        with open(self.protokoll_datei, "a", encoding="utf-8") as f:
            f.write(zeile + "\n")
        try:
            print(zeile, flush=True)
        except Exception:
            pass

    # ---------------------------------------------------------------- Ollama

    def api(self, pfad: str, daten: dict | None = None, timeout: float = 30):
        req = urllib.request.Request(
            BASIS + pfad,
            data=json.dumps(daten).encode("utf-8") if daten is not None else None,
            headers={"Content-Type": "application/json"},
            method="POST" if daten is not None else "GET",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def server_env(self) -> dict:
        env = {k: v for k, v in os.environ.items()
               if not k.upper().startswith("OLLAMA_") or k.upper() == "OLLAMA_MODELS"}
        env["OLLAMA_HOST"] = f"127.0.0.1:{PORT}"
        if self.kontext:
            env["OLLAMA_CONTEXT_LENGTH"] = str(self.kontext)
        if self.nur_prozessor:
            # Grafikkarten vor Ollama verstecken: das Modell laeuft dann ganz im Arbeitsspeicher
            env["CUDA_VISIBLE_DEVICES"] = "-1"
            env["HIP_VISIBLE_DEVICES"] = "-1"
            env["GGML_VK_VISIBLE_DEVICES"] = "-1"
        return env

    def server_starten(self) -> None:
        try:
            v = self.api("/api/version", timeout=3)
            self.log(f"Ollama-Server auf Port {PORT} laeuft schon (Version {v.get('version')})")
            return
        except Exception:
            pass
        out = open(self.ausgabe / "ollama_server.log", "ab")
        self.server = subprocess.Popen(
            ["ollama", "serve"], env=self.server_env(), stdout=out, stderr=out,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        for _ in range(60):
            time.sleep(1)
            try:
                v = self.api("/api/version", timeout=3)
                self.log(f"Ollama-Server gestartet, Port {PORT}, Version {v.get('version')}, "
                         f"OLLAMA_MODELS={os.environ.get('OLLAMA_MODELS', '(Standard)')}")
                return
            except Exception:
                continue
        raise RuntimeError("Ollama-Server startet nicht")

    def server_beenden(self) -> None:
        if self.server is not None:
            self.server.terminate()
            try:
                self.server.wait(timeout=20)
            except Exception:
                self.server.kill()
            self.server = None
            self.log("Eigenen Ollama-Server beendet")

    def installiert(self) -> set[str]:
        return {m.get("name", "") for m in self.api("/api/tags").get("models", [])}

    def modell_bereitstellen(self, modell: str) -> bool:
        if modell in self.installiert():
            return True
        self.log(f"Lade {modell} mit 'ollama pull' ...")
        start = time.time()
        with open(self.ausgabe / "pull.log", "ab") as out:
            r = subprocess.run(["ollama", "pull", modell], env=self.server_env(), stdout=out, stderr=out,
                               timeout=3 * 3600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0 or modell not in self.installiert():
            self.log(f"FEHLER: {modell} liess sich nicht laden (Code {r.returncode})")
            return False
        groesse = next((m.get("size", 0) for m in self.api("/api/tags").get("models", [])
                        if m.get("name") == modell), 0)
        with open(self.geladen_datei, "a", encoding="utf-8") as f:
            f.write(f"{jetzt()}\t{modell}\t{groesse / 1e9:.1f} GB\n")
        self.log(f"{modell} geladen: {groesse / 1e9:.1f} GB in {time.time() - start:.0f} s")
        return True

    def entladen(self, modell: str) -> None:
        try:
            self.api("/api/generate", {"model": modell, "keep_alive": 0}, timeout=60)
        except Exception as e:
            self.log(f"Entladen von {modell}: {e}")
        for _ in range(30):
            try:
                if not self.api("/api/ps").get("models"):
                    break
            except Exception:
                pass
            time.sleep(1)
        time.sleep(2)

    def ps(self, modell: str) -> dict:
        try:
            for m in self.api("/api/ps").get("models", []):
                if m.get("name") == modell or m.get("model") == modell:
                    return m
        except Exception:
            pass
        return {}


def gpu_belegt_mb() -> int | None:
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return int(r.stdout.strip().splitlines()[0])
    except Exception:
        return None


# ------------------------------------------------------------------ Wertung

def zahl(wert) -> float | None:
    """'1.284,36 EUR', '1284.36', 487.9 -> float; Unlesbares -> None."""
    if wert is None:
        return None
    if isinstance(wert, (int, float)):
        return float(wert)
    s = re.sub(r"[^\d.,-]", "", str(wert))
    if not s or not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def werten(dok: dict, dateiname: str | None, meta: dict) -> dict:
    meta = meta or {}
    kat = str(meta.get("subject") or "").strip()
    datum = str(meta.get("buchungsdatum") or meta.get("datum") or "").strip()
    brutto = zahl(meta.get("betrag_brutto"))
    netto = zahl(meta.get("betrag_netto"))
    korr = str(meta.get("korrespondent") or "").lower()

    ok_kat = kat.lower() in [k.lower() for k in dok["kategorie"]]
    ok_datum = datum == dok["datum"]
    soll = dok["betrag"]
    if soll == "egal":
        ok_betrag = None
    elif soll is None:
        ok_betrag = brutto is None and netto is None
    else:
        ok_betrag = brutto is not None and abs(brutto - soll) < 0.005
    ok_absender = any(t in korr for t in dok["absender"])

    name = dateiname or ""
    stamm = name[:-4] if name.lower().endswith(".pdf") else name
    name_form = bool(
        name.lower().endswith(".pdf")
        and 0 < len(stamm) <= 80
        and re.fullmatch(r"[A-Za-z0-9_\- ]+", stamm)
        and not re.search(r"sonstiges|unbekannt|dokument|scan", stamm, re.I)
    )
    name_datum = stamm.startswith(dok["datum"])
    klein = stamm.lower().replace("ae", "ä").replace("oe", "ö").replace("ue", "ü")
    name_absender = any(t.replace(" ", "_") in klein or t in klein.replace("_", " ").replace("-", " ")
                        for t in dok["absender"])
    return {
        "kategorie": kat, "datum": datum, "betrag_brutto": brutto, "betrag_netto": netto,
        "korrespondent": meta.get("korrespondent"),
        "ok_kategorie": ok_kat, "ok_datum": ok_datum, "ok_betrag": ok_betrag, "ok_absender": ok_absender,
        "ok_name_form": name_form, "ok_name_datum": name_datum, "ok_name_absender": name_absender,
        "ok_dateiname": bool(name_form and name_datum),
    }


# -------------------------------------------------------------------- Texte

def texte_vorbereiten(lauf: Lauf, dokumente: list[dict], pdf_ordner: Path) -> dict:
    """Text, Datum und Schluesselwoerter je PDF ueber den PDFAnalyzer des Programms."""
    cache_datei = lauf.ausgabe / "texte.json"
    if cache_datei.exists():
        cache = json.loads(cache_datei.read_text(encoding="utf-8"))
        if all(d["datei"] in cache for d in dokumente):
            return cache
    from src.core.pdf_analyzer import PDFAnalyzer

    cache = {}
    for dok in dokumente:
        pfad = pdf_ordner / dok["datei"]
        with PDFAnalyzer(pfad) as analyzer:
            text = analyzer.extract_text() or ""
            daten = analyzer.extract_dates()
            woerter = analyzer.extract_keywords()
        cache[dok["datei"]] = {
            "text": text,
            "detected_date": str(daten[0]) if daten else None,
            "keywords": list(woerter or []),
            "file_date": datetime.fromtimestamp(pfad.stat().st_mtime).strftime("%Y-%m-%d"),
        }
        lauf.log(f"Text {dok['datei']}: {len(text)} Zeichen, Datum {cache[dok['datei']]['detected_date']}, "
                 f"{'OCR' if dok['scan'] else 'Textebene'}")
    cache_datei.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return cache


# ------------------------------------------------------------------ Messung

def provider_bauen(modell: str):
    from src.ml.llm_provider import LLMConfig
    from src.ml.ollama_provider import OllamaProvider
    from src.utils.config import Config

    vorgaben = Config.DEFAULTS["llm"]

    class MessProvider(OllamaProvider):
        """Unveraenderter Weg; merkt sich nur die Rohantworten von /api/chat."""

        def __init__(self, config):
            self.roh: list[dict] = []
            super().__init__(config)
            # kein Selbststart des Ollama des Nutzers (anderer Port, andere Einstellungen)
            self._autostart_attempted = True

        def _post_chat_einmal(self, url, payload):
            start = time.time()
            data, error = super()._post_chat_einmal(url, payload)
            self.roh.append({
                "think": payload.get("think", "nicht gesendet"), "fehler": error,
                "sekunden": round(time.time() - start, 3),
                **{k: (data or {}).get(k) for k in (
                    "total_duration", "load_duration", "prompt_eval_count", "prompt_eval_duration",
                    "eval_count", "eval_duration", "done_reason")},
                "denktext_zeichen": len(((data or {}).get("message") or {}).get("thinking") or ""),
            })
            return data, error

    config = LLMConfig(
        api_key="", model=modell, base_url=BASIS,
        max_tokens=vorgaben.get("max_tokens", 2000),
        temperature=vorgaben.get("temperature", 0.3),
        text_limit=vorgaben.get("text_limit", 1500),
    )
    return MessProvider(config)


def modell_messen(lauf: Lauf, stufe: str, modell: str, hinweis: str, dokumente: list[dict], texte: dict,
                  durchgaenge: int, fertig: set, ende: float) -> None:
    offen = [(d, dok) for d in range(1, durchgaenge + 1) for dok in dokumente
             if (modell, d, dok["datei"]) not in fertig]
    if not offen:
        lauf.log(f"{modell}: schon vollstaendig gemessen")
        return
    if not lauf.modell_bereitstellen(modell):
        return

    # Modell getrennt laden, damit die Ladezeit nicht im ersten Dokument steckt
    lauf.entladen(modell)
    gpu_vorher = gpu_belegt_mb()
    start = time.time()
    try:
        lauf.api("/api/generate", {"model": modell}, timeout=900)
    except Exception as e:
        lauf.log(f"FEHLER: {modell} laesst sich nicht in den Speicher laden: {e}")
        return
    ladezeit = round(time.time() - start, 1)
    time.sleep(2)
    ps = lauf.ps(modell)
    gpu_nachher = gpu_belegt_mb()
    groesse, im_vram = ps.get("size") or 0, ps.get("size_vram") or 0
    ganz_gpu = bool(groesse) and im_vram >= groesse
    lauf.log(f"{modell}: geladen in {ladezeit} s, belegt {groesse / 1e9:.1f} GB, davon Grafikkarte "
             f"{im_vram / 1e9:.1f} GB ({'ganz' if ganz_gpu else 'NICHT ganz'} auf der Grafikkarte), "
             f"Kontext {ps.get('context_length')}, nvidia-smi {gpu_vorher} -> {gpu_nachher} MB")
    if lauf.nur_prozessor and im_vram:
        lauf.log(f"FEHLER: {modell} liegt trotz versteckter Grafikkarte mit {im_vram / 1e9:.1f} GB auf der "
                 "Karte, Modell uebersprungen")
        lauf.entladen(modell)
        return

    provider = provider_bauen(modell)
    fehler_in_folge = 0
    erster = True
    for durchgang, dok in offen:
        if time.time() > ende:
            lauf.log("Zeitgrenze erreicht, hoere auf")
            return
        t = texte[dok["datei"]]
        provider.roh.clear()
        start = time.time()
        try:
            antwort = provider.suggest_filename(
                text=t["text"], current_filename=dok["datei"], keywords=t["keywords"],
                detected_date=t["detected_date"], file_date=t["file_date"], source_folder=None,
            )
            fehler = None if antwort.success else antwort.error_message
        except Exception as e:  # noqa: BLE001 - ein Dokument darf den Lauf nicht beenden
            antwort, fehler = None, f"Ausnahme: {e}"
        sekunden = round(time.time() - start, 3)
        letzte = provider.roh[-1] if provider.roh else {}
        eval_count, eval_ns = letzte.get("eval_count") or 0, letzte.get("eval_duration") or 0
        ps = lauf.ps(modell)
        zeile = {
            "zeit": jetzt(), "nur_prozessor": lauf.nur_prozessor, "stufe": stufe, "modell": modell, "hinweis": hinweis,
            "durchgang": durchgang, "dokument": dok["datei"], "scan": dok["scan"],
            "erster_aufruf_nach_laden": erster, "ladezeit_s": ladezeit if erster else None,
            "sekunden": sekunden, "aufrufe": len(provider.roh),
            "token_ausgabe": eval_count, "token_eingabe": letzte.get("prompt_eval_count"),
            "token_pro_s": round(eval_count / (eval_ns / 1e9), 1) if eval_ns else None,
            "denkstufe": str(letzte.get("think")), "denktext_zeichen": letzte.get("denktext_zeichen"),
            "done_reason": letzte.get("done_reason"),
            "groesse_gb": round((ps.get("size") or 0) / 1e9, 2),
            "vram_gb": round((ps.get("size_vram") or 0) / 1e9, 2),
            "ganz_gpu": bool(ps.get("size")) and (ps.get("size_vram") or 0) >= (ps.get("size") or 0),
            "kontext": ps.get("context_length"), "gpu_belegt_mb": gpu_belegt_mb(),
            "erfolg": fehler is None, "fehler": fehler,
            "dateiname": getattr(antwort, "filename_suggestion", None),
            "metadata": getattr(antwort, "metadata", None),
            "roh": list(provider.roh),
        }
        zeile.update(werten(dok, zeile["dateiname"], zeile["metadata"] or {}) if fehler is None else {
            "ok_kategorie": False, "ok_datum": False,
            "ok_betrag": None if dok["betrag"] == "egal" else False,
            "ok_absender": False, "ok_dateiname": False,
        })
        with open(lauf.ergebnis_datei, "a", encoding="utf-8") as f:
            f.write(json.dumps(zeile, ensure_ascii=False) + "\n")
        fertig.add((modell, durchgang, dok["datei"]))
        erster = False
        lauf.log(f"{modell} D{durchgang} {dok['datei']}: {sekunden:5.1f} s, "
                 f"{zeile['token_pro_s']} Token/s, Kat {'+' if zeile['ok_kategorie'] else '-'} "
                 f"Datum {'+' if zeile['ok_datum'] else '-'} Betrag "
                 f"{'+' if zeile['ok_betrag'] else ('o' if zeile['ok_betrag'] is None else '-')} "
                 f"Name {'+' if zeile['ok_dateiname'] else '-'}"
                 + (f" FEHLER: {fehler}" if fehler else f" -> {zeile['dateiname']}"))
        fehler_in_folge = fehler_in_folge + 1 if fehler else 0
        if fehler_in_folge >= 4:
            lauf.log(f"{modell}: vier Fehler in Folge, weiter mit dem naechsten Modell")
            break
    lauf.entladen(modell)


def zusammenfassen(lauf: Lauf) -> None:
    """Schreibt ``zusammenfassung.csv`` (eine Zeile je Modell) aus der JSONL-Datei."""
    if not lauf.ergebnis_datei.exists():
        return
    sys.path.insert(0, str(Path(__file__).parent))
    from dokumente import DOKUMENTE

    soll = {d["datei"]: d for d in DOKUMENTE}
    je_modell: dict[str, list[dict]] = {}
    for zeile in lauf.ergebnis_datei.read_text(encoding="utf-8").splitlines():
        if zeile.strip():
            z = json.loads(zeile)
            if z.get("erfolg") and z["dokument"] in soll:
                # aus der Rohantwort neu werten: die Solloesung kann seit der Messung berichtigt sein
                z.update(werten(soll[z["dokument"]], z.get("dateiname"), z.get("metadata") or {}))
            je_modell.setdefault(z["modell"], []).append(z)

    def anteil(zeilen, feld):
        werte = [z.get(feld) for z in zeilen if z.get(feld) is not None]
        return f"{100 * sum(1 for w in werte if w) / len(werte):.0f}" if werte else ""

    def mittel(werte):
        werte = [w for w in werte if w is not None]
        return f"{sum(werte) / len(werte):.1f}" if werte else ""

    with open(lauf.ausgabe / "zusammenfassung.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Stufe", "Modell", "Messungen", "Fehler", "Kategorie %", "Datum %", "Betrag %", "Absender %",
                    "Dateiname %", "Sek. je Dokument (ohne ersten Aufruf)", "Sek. erster Aufruf", "Ladezeit s",
                    "Token/s", "Speicher GB", "davon Grafikkarte GB", "ganz auf Grafikkarte", "Kontext", "Denkstufe"])
        for modell, zeilen in je_modell.items():
            warm = [z for z in zeilen if not z["erster_aufruf_nach_laden"]]
            kalt = [z for z in zeilen if z["erster_aufruf_nach_laden"]]
            w.writerow([
                zeilen[0]["stufe"], modell, len(zeilen), sum(1 for z in zeilen if not z["erfolg"]),
                anteil(zeilen, "ok_kategorie"), anteil(zeilen, "ok_datum"), anteil(zeilen, "ok_betrag"),
                anteil(zeilen, "ok_absender"), anteil(zeilen, "ok_dateiname"),
                mittel([z["sekunden"] for z in warm]), mittel([z["sekunden"] for z in kalt]),
                mittel([z["ladezeit_s"] for z in kalt]), mittel([z["token_pro_s"] for z in warm]),
                mittel([z["groesse_gb"] for z in zeilen]), mittel([z["vram_gb"] for z in zeilen]),
                "ja" if all(z["ganz_gpu"] for z in zeilen) else "nein",
                zeilen[-1].get("kontext"), zeilen[-1].get("denkstufe"),
            ])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ausgabe", required=True)
    ap.add_argument("--stunden", type=float, default=7.0)
    ap.add_argument("--modelle", default="")
    ap.add_argument("--durchgaenge", type=int, default=2)
    ap.add_argument("--dokumente", type=int, default=0, help="nur die ersten N Dokumente (Probe)")
    ap.add_argument("--nur-prozessor", action="store_true", help="Grafikkarte verstecken (Lauf nur auf der CPU)")
    ap.add_argument("--nur-zusammenfassung", action="store_true", help="nur zusammenfassung.csv neu schreiben")
    args = ap.parse_args()

    ausgabe = Path(args.ausgabe).resolve()
    lauf = Lauf(ausgabe, nur_prozessor=args.nur_prozessor)
    if args.nur_zusammenfassung:
        zusammenfassen(lauf)
        return 0
    ende = time.time() + args.stunden * 3600

    # Eigenes, leeres Profil: das Programm liest Konfiguration und Datenbanken aus %APPDATA%
    profil = ausgabe / "profil"
    profil.mkdir(parents=True, exist_ok=True)
    os.environ["APPDATA"] = str(profil)
    os.environ["LOCALAPPDATA"] = str(profil)
    sys.path.insert(0, str(WURZEL))
    import src  # noqa: E402

    if not str(Path(src.__file__).resolve()).lower().startswith(str(WURZEL).lower()):
        lauf.log(f"FEHLER: src kommt aus {src.__file__}, nicht aus {WURZEL}")
        return 2

    # Rechner wach halten, solange der Lauf dauert (ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    except Exception:
        pass

    sys.path.insert(0, str(Path(__file__).parent))
    from dokumente import DOKUMENTE, erzeugen

    dokumente = DOKUMENTE[: args.dokumente] if args.dokumente else DOKUMENTE
    pdf_ordner = ausgabe / "pdfs"
    if not all((pdf_ordner / d["datei"]).exists() for d in DOKUMENTE):
        erzeugen(pdf_ordner)

    modelle = MODELLE
    if args.modelle:
        gewollt = [m.strip() for m in args.modelle.split(",") if m.strip()]
        bekannt = {m[1]: m for m in MODELLE}
        modelle = [bekannt.get(g, ("?", g, "zusaetzlich")) for g in gewollt]  # in der genannten Reihenfolge

    lauf.log(f"=== Start{' (nur Prozessor)' if args.nur_prozessor else ''}: {len(modelle)} Modelle, {len(dokumente)} Dokumente, {args.durchgaenge} Durchgaenge, "
             f"Ende spaetestens {datetime.fromtimestamp(ende):%H:%M} (PID {os.getpid()}) ===")
    try:
        texte = texte_vorbereiten(lauf, dokumente, pdf_ordner)
        lauf.server_starten()
        fertig = set()
        if lauf.ergebnis_datei.exists():
            for zeile in lauf.ergebnis_datei.read_text(encoding="utf-8").splitlines():
                if zeile.strip():
                    z = json.loads(zeile)
                    fertig.add((z["modell"], z["durchgang"], z["dokument"]))
        for stufe, modell, hinweis in modelle:
            if time.time() > ende:
                lauf.log("Zeitgrenze erreicht, hoere auf")
                break
            try:
                modell_messen(lauf, stufe, modell, hinweis, dokumente, texte, args.durchgaenge, fertig, ende)
            except Exception:  # noqa: BLE001 - naechstes Modell
                lauf.log(f"FEHLER bei {modell}:\n{traceback.format_exc()}")
            try:
                zusammenfassen(lauf)
            except Exception:  # noqa: BLE001
                lauf.log(f"Zusammenfassung:\n{traceback.format_exc()}")
        lauf.log("=== ENDE ===")
    except Exception:  # noqa: BLE001
        lauf.log(f"ABBRUCH:\n{traceback.format_exc()}")
        return 1
    finally:
        lauf.server_beenden()
    return 0


if __name__ == "__main__":
    sys.exit(main())
