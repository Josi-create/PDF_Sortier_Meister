"""Chat-Messung zu Issue #465: Fragen an ein erfundenes Archiv ueber den Chat des Programms.

Weg wie im Programm: Suchindex des Programms ueber die erfundenen Dokumente,
``RAGController.ask`` mit der Werkzeug-Schleife (Suche, Dokument lesen, ...),
dem Prompt und der Denkstufe des Programms; Fragen zum Programm ueber den
``HandbuchController``. Das Programm setzt keine eigene Kontextgroesse, also gilt
die des Ollama-Servers: gemessen wird mit Ollamas Standard und zum Vergleich mit
groesseren Werten (``--kontexte``).

Je Modell, Kontext, Durchgang und Frage eine Zeile in ``chat_ergebnisse.jsonl``
mit der Antwort im Wortlaut, den Werkzeugaufrufen, den Quellen und der Wertung
nach den Regeln in ``chat_dokumente.py``.

Aufruf:
    python tools/messreihe_465/chat_messen.py --ausgabe <ordner> [--stunden 2.5]
        [--modelle a,b] [--kontexte 0,16384] [--durchgaenge 2] [--fragen e1,s1]
"""

from __future__ import annotations

import argparse
import csv
import ctypes
import json
import os
import re
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))

from messen import BASIS, Lauf, gpu_belegt_mb  # noqa: E402

MODELLE = [
    "gpt-oss:20b",
    "hf.co/ISTA-DASLab/Qwen3.8-27B-GSQ-RCO-GGUF:Qwen3.8-27B-GSQ-RCO-IQ3_S.gguf",
    "gemma4:12b",
]


def kurz(modell: str) -> str:
    return "Qwen3.8-27B IQ3_S" if "Qwen3.8" in modell else modell


def archiv_aufbauen(lauf: Lauf):
    """PDFs schreiben, Profil anlegen, Suchindex fuellen. Liefert die Datenbank des Programms."""
    from chat_dokumente import erzeugen

    archiv = lauf.ausgabe / "archiv"
    profil_ordner = Path(os.environ["APPDATA"]) / "PDF_Sortier_Meister"
    profil_ordner.mkdir(parents=True, exist_ok=True)
    konfig_datei = profil_ordner / "config.json"
    neu = not konfig_datei.exists()
    if neu:
        eingang = lauf.ausgabe / "eingang"
        eingang.mkdir(exist_ok=True)
        konfig_datei.write_text(json.dumps({
            "scan_folder": str(eingang), "target_folders": [str(archiv)], "backup_hint_dismissed": True,
            "llm": {"provider": "none"},
            "suche": {"aktiv": True, "ocr_aktiv": False, "mails_aktiv": False},
        }, ensure_ascii=False, indent=1), encoding="utf-8")

    from src.utils.config import get_config
    from src.utils.database import Database

    config = get_config()
    db = Database()
    if neu or db.suchindex.anzahl() == 0:
        for dok, pfad in erzeugen(archiv):
            db.suchindex.metadaten_setzen(str(pfad), {
                "korrespondent": dok["korrespondent"], "kategorie": dok["kategorie"],
                "steuerjahr": dok["steuerjahr"], "betrag": dok["betrag"] or None, "buchungsdatum": dok["datum"],
            })
    lauf.log(f"Archiv: {db.suchindex.anzahl()} Dokumente im Suchindex ({db.suchindex.db_datei})")
    return config, db


def provider_bauen(modell: str):
    from src.ml.llm_provider import LLMConfig
    from src.ml.ollama_provider import OllamaProvider
    from src.utils.config import Config

    vorgaben = Config.DEFAULTS["llm"]

    class MessProvider(OllamaProvider):
        """Unveraenderter Weg; merkt sich nur die Kennzahlen jeder Antwort von Ollama."""

        def __init__(self, config):
            self.roh: list[dict] = []
            super().__init__(config)
            self._autostart_attempted = True

        def _zeile(self, data, error, start, payload):
            nachricht = (data or {}).get("message") or {}
            self.roh.append({
                "think": payload.get("think", "nicht gesendet"), "fehler": error,
                "sekunden": round(time.time() - start, 3),
                **{k: (data or {}).get(k) for k in (
                    "prompt_eval_count", "eval_count", "eval_duration", "load_duration", "done_reason")},
                "denktext_zeichen": len(nachricht.get("thinking") or ""),
                "werkzeugaufrufe": len(nachricht.get("tool_calls") or []),
            })

        def _post_chat_einmal(self, url, payload):
            start = time.time()
            data, error = super()._post_chat_einmal(url, payload)
            self._zeile(data, error, start, payload)
            return data, error

    return MessProvider(LLMConfig(
        api_key="", model=modell, base_url=BASIS, max_tokens=vorgaben.get("max_tokens", 2000),
        temperature=vorgaben.get("temperature", 0.3), text_limit=vorgaben.get("text_limit", 1500),
    ))


def normalisieren(text: str) -> str:
    """Geschuetzte und schmale Leerzeichen sowie typografische Bindestriche vereinheitlichen."""
    for zeichen in (" ", " ", " ", " "):
        text = text.replace(zeichen, " ")
    for zeichen in ("‑", "‐", "–"):
        text = text.replace(zeichen, "-")
    return text


def werten(frage: dict, antwort: str, quellen: list[str], erfundene_quelle: bool) -> dict:
    """Wertung nach den vorab festgelegten Regeln (siehe chat_dokumente.py)."""
    from chat_dokumente import NICHT_DA_MUSTER

    text = normalisieren(antwort or "")
    verboten = [m for m in frage.get("darf_nicht", []) if re.search(m, text)]
    if frage.get("nicht_da"):
        sagt_es = bool(re.search(NICHT_DA_MUSTER, text))
        urteil = "richtig" if sagt_es and not verboten else "falsch"
        treffer, noetig = int(sagt_es), 1
    else:
        muss = frage.get("muss", [])
        treffer, noetig = sum(1 for m in muss if re.search(m, text)), len(muss)
        if verboten or treffer == 0:
            urteil = "falsch"
        elif treffer == noetig:
            urteil = "richtig"
        else:
            urteil = "teilweise"
    soll_quellen = frage.get("quelle", [])
    quelle_ok = None
    if soll_quellen:
        quelle_ok = any(s.lower() in (q or "").lower() for s in soll_quellen for q in quellen)
    return {"urteil": urteil, "muss_getroffen": treffer, "muss_gesamt": noetig,
            "erfunden": bool(verboten) or bool(erfundene_quelle), "verbotene_muster": verboten,
            "quelle_richtig": quelle_ok}


def frage_stellen(controller, handbuch, provider, frage: dict) -> dict:
    provider.roh.clear()
    start = time.time()
    fehler = None
    antwort_text, quellen, schritte, extra = "", [], [], {}
    try:
        if frage["stufe"] == "handbuch":
            a = handbuch.ask(frage["frage"])
            antwort_text = a.answer_text or ""
            quellen = [s.titel for s in a.stellen]
            extra = {"used_llm": a.used_llm, "ki_hinweis": a.ki_hinweis, "ki_fehler_roh": a.ki_fehler_roh,
                     "werkzeuge_benutzt": False, "erfundene_quelle": False}
        else:
            r = controller.ask(frage["frage"])
            antwort_text = r.answer_text or ""
            quellen = [c.filename or "" for c in r.citations if getattr(c, "valid", True)]
            schritte = [{"werkzeug": s.werkzeug, "argumente": s.argumente, "zusammenfassung": s.zusammenfassung,
                         "fehler": s.fehler} for s in r.schritte]
            extra = {"used_llm": r.used_llm, "ki_hinweis": r.ki_hinweis, "ki_fehler_roh": r.ki_fehler_roh,
                     "werkzeuge_benutzt": r.werkzeuge_benutzt, "ohne_suche": r.ohne_suche,
                     "erfundene_quelle": r.has_hallucinated_citations}
    except Exception as e:  # noqa: BLE001 - eine Frage darf den Lauf nicht beenden
        fehler = f"Ausnahme: {e}"
    sekunden = round(time.time() - start, 2)
    roh = list(provider.roh)
    eval_count = sum(r.get("eval_count") or 0 for r in roh)
    eval_ns = sum(r.get("eval_duration") or 0 for r in roh)
    zeile = {
        "frage_id": frage["id"], "stufe": frage["stufe"], "frage": frage["frage"],
        "antwort": antwort_text, "quellen": quellen, "schritte": schritte,
        "werkzeugaufrufe": len(schritte), "werkzeugfehler": sum(1 for s in schritte if s["fehler"]),
        "modellaufrufe": len(roh), "sekunden": sekunden,
        "token_ausgabe": eval_count, "token_pro_s": round(eval_count / (eval_ns / 1e9), 1) if eval_ns else None,
        "token_eingabe_max": max([r.get("prompt_eval_count") or 0 for r in roh] or [0]),
        "denktext_zeichen": sum(r.get("denktext_zeichen") or 0 for r in roh),
        "denkstufe": str(roh[-1].get("think")) if roh else None,
        "abgeschnitten": any(r.get("done_reason") == "length" for r in roh),
        "aufruf_fehler": [r["fehler"] for r in roh if r.get("fehler")],
        "fehler": fehler, **extra,
    }
    zeile.update(werten(frage, antwort_text, quellen, bool(extra.get("erfundene_quelle"))))
    if fehler or (not antwort_text) or extra.get("ki_hinweis"):
        zeile["urteil"] = "falsch" if not antwort_text or fehler else zeile["urteil"]
    return zeile


def modell_messen(lauf: Lauf, config, db, modell: str, kontext: int, durchgaenge: int, fragen, hb_fragen,
                  fertig: set, ende: float) -> None:
    from src.rag.handbuch_frage import HandbuchController
    from src.rag.rag_controller import RAGController

    alle = list(fragen) + list(hb_fragen)
    offen = [(d, f) for d in range(1, durchgaenge + 1) for f in alle
             if (modell, kontext, d, f["id"]) not in fertig]
    if not offen:
        lauf.log(f"{kurz(modell)} Kontext {kontext or 'Standard'}: schon vollstaendig")
        return
    if modell not in lauf.installiert():
        lauf.log(f"FEHLER: {modell} ist nicht installiert (es wird nichts heruntergeladen)")
        return
    lauf.entladen(modell)
    gpu_vorher = gpu_belegt_mb()
    start = time.time()
    try:
        lauf.api("/api/generate", {"model": modell}, timeout=900)
    except Exception as e:  # noqa: BLE001
        lauf.log(f"FEHLER: {modell} laesst sich nicht laden: {e}")
        return
    ladezeit = round(time.time() - start, 1)
    time.sleep(2)
    ps = lauf.ps(modell)
    groesse, im_vram = ps.get("size") or 0, ps.get("size_vram") or 0
    ganz_gpu = bool(groesse) and im_vram >= groesse
    lauf.log(f"{kurz(modell)}: geladen in {ladezeit} s, belegt {groesse / 1e9:.1f} GB, davon Grafikkarte "
             f"{im_vram / 1e9:.1f} GB ({'ganz' if ganz_gpu else 'NICHT ganz'} auf der Grafikkarte), "
             f"Kontext {ps.get('context_length')}, nvidia-smi {gpu_vorher} -> {gpu_belegt_mb()} MB")

    provider = provider_bauen(modell)
    chat_config = config.get_chat_config()
    erster = True
    fehler_in_folge = 0
    controller = None
    for durchgang, frage in offen:
        if time.time() > ende:
            lauf.log("Zeitgrenze erreicht, hoere auf")
            break
        # jede Frage in einem frischen Gespraech; nur Folgefragen bleiben im Gespraech der Vorfrage
        if not frage.get("folge_auf") or controller is None:
            controller = RAGController(db, provider, chat_config)
        handbuch = HandbuchController(provider, chat_config)
        zeile = frage_stellen(controller, handbuch, provider, frage)
        ps = lauf.ps(modell)
        zeile.update({
            "zeit": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "modell": modell, "kontext_gewollt": kontext,
            "kontext": ps.get("context_length"), "durchgang": durchgang, "erster_aufruf_nach_laden": erster,
            "ladezeit_s": ladezeit, "groesse_gb": round((ps.get("size") or 0) / 1e9, 2),
            "vram_gb": round((ps.get("size_vram") or 0) / 1e9, 2),
            "ganz_gpu": bool(ps.get("size")) and (ps.get("size_vram") or 0) >= (ps.get("size") or 0),
            "gpu_belegt_mb": gpu_belegt_mb(),
        })
        with open(lauf.ausgabe / "chat_ergebnisse.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(zeile, ensure_ascii=False) + "\n")
        fertig.add((modell, kontext, durchgang, frage["id"]))
        erster = False
        lauf.log(f"{kurz(modell)} K{kontext or 'std'} D{durchgang} {frage['id']}: {zeile['urteil']:9} "
                 f"{zeile['sekunden']:6.1f} s, {zeile['werkzeugaufrufe']} Werkzeuge, "
                 f"{zeile['modellaufrufe']} Aufrufe, Quelle {zeile['quelle_richtig']}"
                 + (" ERFUNDEN" if zeile["erfunden"] else "")
                 + (f" | {zeile['ki_hinweis'] or zeile['fehler']}" if zeile.get("ki_hinweis") or zeile["fehler"] else "")
                 + " | " + " ".join((zeile["antwort"] or "").split())[:110])
        # ein KI-Hinweis (Rueckfall ohne Suche) ist ein Messergebnis, kein Grund zum Abbruch
        hart = bool(zeile["fehler"])
        fehler_in_folge = fehler_in_folge + 1 if hart else 0
        if fehler_in_folge >= 5:
            lauf.log(f"{kurz(modell)}: fuenf Fehlschlaege in Folge, weiter mit dem naechsten")
            break
    lauf.entladen(modell)


def zusammenfassen(lauf: Lauf) -> None:
    datei = lauf.ausgabe / "chat_ergebnisse.jsonl"
    if not datei.exists():
        return
    from chat_dokumente import FRAGEN, HANDBUCH_FRAGEN

    soll = {f["id"]: f for f in FRAGEN + HANDBUCH_FRAGEN}
    gruppen: dict[tuple, list[dict]] = {}
    for zeile in datei.read_text(encoding="utf-8").splitlines():
        if zeile.strip():
            z = json.loads(zeile)
            # aus der gespeicherten Antwort neu werten: die Regeln koennen berichtigt sein
            if z["frage_id"] in soll:
                z.update(werten(soll[z["frage_id"]], z.get("antwort") or "", z.get("quellen") or [],
                                bool(z.get("erfundene_quelle"))))
                if z.get("fehler") or not z.get("antwort"):
                    z["urteil"] = "falsch"
            gruppen.setdefault((z["modell"], z["kontext_gewollt"]), []).append(z)

    def zahl(zs, stufe, urteil):
        return sum(1 for z in zs if z["stufe"] == stufe and z["urteil"] == urteil)

    with open(lauf.ausgabe / "chat_zusammenfassung.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        kopf = ["Modell", "Kontext", "Messungen"]
        for stufe in ("einfach", "mittel", "schwer", "handbuch"):
            kopf += [f"{stufe} richtig", f"{stufe} teilweise", f"{stufe} falsch"]
        kopf += ["richtige Quelle", "Quelle gewertet", "erfunden", "Werkzeugaufrufe je Frage", "Werkzeugfehler",
                 "Sek. je Frage", "Sek. laengste", "Token/s", "abgeschnitten", "KI-Fehler", "Eingabe-Token max",
                 "Speicher GB", "davon Grafikkarte GB", "ganz auf Grafikkarte"]
        w.writerow(kopf)
        for (modell, kontext), zs in gruppen.items():
            zeile = [kurz(modell), zs[-1].get("kontext") or kontext, len(zs)]
            for stufe in ("einfach", "mittel", "schwer", "handbuch"):
                zeile += [zahl(zs, stufe, u) for u in ("richtig", "teilweise", "falsch")]
            mit_quelle = [z for z in zs if z.get("quelle_richtig") is not None]
            warm = [z for z in zs if not z["erster_aufruf_nach_laden"]]
            tps = [z["token_pro_s"] for z in zs if z.get("token_pro_s")]
            zeile += [
                sum(1 for z in mit_quelle if z["quelle_richtig"]), len(mit_quelle),
                sum(1 for z in zs if z["erfunden"]),
                f"{sum(z['werkzeugaufrufe'] for z in zs) / len(zs):.1f}",
                sum(z["werkzeugfehler"] for z in zs),
                f"{sum(z['sekunden'] for z in warm) / max(1, len(warm)):.1f}",
                f"{max(z['sekunden'] for z in zs):.0f}",
                f"{sum(tps) / len(tps):.0f}" if tps else "",
                sum(1 for z in zs if z.get("abgeschnitten")),
                sum(1 for z in zs if z.get("ki_hinweis") or z.get("fehler")),
                max(z.get("token_eingabe_max") or 0 for z in zs),
                f"{max(z['groesse_gb'] for z in zs):.1f}", f"{max(z['vram_gb'] for z in zs):.1f}",
                "ja" if all(z["ganz_gpu"] for z in zs) else "nein",
            ]
            w.writerow(zeile)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ausgabe", required=True)
    ap.add_argument("--stunden", type=float, default=2.5)
    ap.add_argument("--modelle", default="")
    ap.add_argument("--kontexte", default="0,16384", help="0 = Ollamas Standard")
    ap.add_argument("--durchgaenge", type=int, default=2)
    ap.add_argument("--fragen", default="", help="nur diese Kennungen (Probe)")
    ap.add_argument("--nur-zusammenfassung", action="store_true")
    args = ap.parse_args()

    lauf = Lauf(Path(args.ausgabe).resolve())
    if args.nur_zusammenfassung:
        zusammenfassen(lauf)
        return 0
    ende = time.time() + args.stunden * 3600
    profil = lauf.ausgabe / "profil"
    profil.mkdir(parents=True, exist_ok=True)
    os.environ["APPDATA"] = str(profil)
    os.environ["LOCALAPPDATA"] = str(profil)
    sys.path.insert(0, str(WURZEL))
    import src  # noqa: E402

    if not str(Path(src.__file__).resolve()).lower().startswith(str(WURZEL).lower()):
        lauf.log(f"FEHLER: src kommt aus {src.__file__}, nicht aus {WURZEL}")
        return 2
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    except Exception:
        pass

    from chat_dokumente import FRAGEN, HANDBUCH_FRAGEN

    fragen, hb_fragen = FRAGEN, HANDBUCH_FRAGEN
    if args.fragen:
        gewollt = [k.strip() for k in args.fragen.split(",")]
        fragen = [f for f in FRAGEN if f["id"] in gewollt]
        hb_fragen = [f for f in HANDBUCH_FRAGEN if f["id"] in gewollt]
    modelle = [m.strip() for m in args.modelle.split(",") if m.strip()] or MODELLE
    kontexte = [int(k) for k in args.kontexte.split(",") if k.strip() != ""]

    lauf.log(f"=== Start Chat-Messung: {len(modelle)} Modelle, Kontexte {kontexte}, {len(fragen)} + "
             f"{len(hb_fragen)} Fragen, {args.durchgaenge} Durchgaenge, Ende spaetestens "
             f"{datetime.fromtimestamp(ende):%H:%M} (PID {os.getpid()}) ===")
    try:
        config, db = archiv_aufbauen(lauf)
        fertig = set()
        datei = lauf.ausgabe / "chat_ergebnisse.jsonl"
        if datei.exists():
            for zeile in datei.read_text(encoding="utf-8").splitlines():
                if zeile.strip():
                    z = json.loads(zeile)
                    fertig.add((z["modell"], z["kontext_gewollt"], z["durchgang"], z["frage_id"]))
        for kontext in kontexte:
            if time.time() > ende:
                break
            lauf.kontext = kontext or None
            lauf.server_starten()
            for modell in modelle:
                if time.time() > ende:
                    lauf.log("Zeitgrenze erreicht, hoere auf")
                    break
                try:
                    modell_messen(lauf, config, db, modell, kontext, args.durchgaenge, fragen, hb_fragen,
                                  fertig, ende)
                except Exception:  # noqa: BLE001 - naechstes Modell
                    lauf.log(f"FEHLER bei {modell}:\n{traceback.format_exc()}")
                    lauf.entladen(modell)
                try:
                    zusammenfassen(lauf)
                except Exception:  # noqa: BLE001
                    lauf.log(f"Zusammenfassung:\n{traceback.format_exc()}")
            lauf.server_beenden()
            time.sleep(5)
        lauf.log("=== ENDE ===")
    except Exception:  # noqa: BLE001
        lauf.log(f"ABBRUCH:\n{traceback.format_exc()}")
        return 1
    finally:
        lauf.server_beenden()
    return 0


if __name__ == "__main__":
    sys.exit(main())
