"""
Hardware-Erkennung fuer die Ollama-Empfehlung im Einrichtungs-Assistenten.

Ermittelt Grafikkarten (Name, dedizierter Grafikspeicher, integriert oder
dediziert) und den Arbeitsspeicher und leitet daraus ab, ob Ollama lokal
sinnvoll ist und welches Modell zur Grafikkarte passt.

Quellen (Windows):
1. ``nvidia-smi`` - liefert bei NVIDIA-Karten den exakten Speicher.
2. Registry ``HKLM\\SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-...}``
   (Display-Adapter): ``DriverDesc`` + ``HardwareInformation.qwMemorySize``.
   Deckt AMD/Intel ab und dient als Fallback fuer NVIDIA ohne nvidia-smi.

Integrierte GPUs (Intel UHD/Iris, AMD Radeon Graphics in APUs) melden zwar
einen Speicherwert, teilen sich aber den Arbeitsspeicher - fuer Ollama zaehlt
das nicht als Grafikspeicher.

macOS: ``sysctl hw.memsize`` liefert den Arbeitsspeicher; auf Apple Silicon
zaehlt der gemeinsame Speicher (Unified Memory) als Grafikspeicher, weil
Ollama ihn ueber Metal direkt nutzt.
"""

from __future__ import annotations

import ctypes
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, NamedTuple, Optional
from src.i18n import tr


@dataclass
class GpuInfo:
    name: str
    vram_mb: int          # dedizierter Grafikspeicher in MB (0 = keiner/unbekannt)
    dedicated: bool       # False = integrierte Grafik (nutzt den Arbeitsspeicher)
    vendor: str           # "nvidia" | "amd" | "intel" | "other"


@dataclass
class OllamaRecommendation:
    local_ok: bool                 # Ollama lokal empfohlen?
    model: Optional[str]           # empfohlenes lokales Modell (None -> Cloud)
    model_size_gb: float           # Downloadgroesse des Modells
    reason: str                    # Begruendung fuer den Nutzer
    gpu: Optional[GpuInfo]         # die massgebliche Grafikkarte


# ---------------------------------------------------------------------------
# Modell-Empfehlungen - zuletzt geprueft am 2026-12-01.
#
# Ollama-Modelle veralten schnell (neue Gemma-/Llama-Generationen, andere
# Downloadgroessen). Diese Tabelle ist die EINE Stelle, die bei einem Update
# angepasst werden muss - siehe docs/RELEASE_CHECKLISTE.md ("LLM-Modell-
# Empfehlungen pruefen"). ``recommend()`` liest ausschliesslich daraus.
#
# Stand 11/2026: gpt-oss:20b (14 GB) liefert nach der Erfahrung des
# Entwicklers auf Karten mit 16 GB die besten Ergebnisse und bekommt deshalb
# auch alle groesseren Karten (gemma4:26b mit 19 GB waere die Alternative,
# ist aber unerprobt). Gemma 4 ist bei gleicher Groesse mehrsprachig deutlich
# staerker als Gemma 3 (MMMLU: gemma4:12b 83 %, gemma3:27b 71 %), braucht aber
# ein aktuelles Ollama.
#
# Stand 12/2026, Messreihe zu Issue #465 (18 erfundene deutsche Dokumente, je
# zwei Durchgaenge, Weg wie im Programm; tools/messreihe_465, Ergebnis in
# docs/MODELL_MESSREIHE_465.md): Fuer 4 GB loest gemma4:e2b-it-qat (4,3 GB
# Download, belegt mit Ollamas Standardkontext 2,9 GB Grafikspeicher)
# gemma3:4b ab - Kategorie 36 statt 28 von 36, Absender 35 statt 16, bei
# gleicher Geschwindigkeit. gemma4:12b blieb ohne Fehler und bleibt, die
# Kandidaten fuer 8 und 12 GB waren nicht besser. gpt-oss:20b war beim
# Sortieren nicht treffsicherer als gemma4:12b, nur schneller, beantwortet im
# Chat aber schwere Fragen deutlich besser (14 von 14 gegen 8 von 14) und
# bleibt deshalb. Qwen3.8-27B (IQ3_S) war im Chat gleich gut, aber dreimal so
# langsam. Nicht gemessen: Karten ab 24 GB.
# ---------------------------------------------------------------------------
MODEL_TIERS_CHECKED_ON = "2026-12-19"


class ModelTier(NamedTuple):
    min_vram_mb: int      # ab dieser Grafikspeicher-Groesse (MB) empfohlen
    model: str             # Ollama-Modellname
    size_gb: float          # Downloadgroesse in GB


# (min. Grafikspeicher in MB, Modell, Downloadgroesse in GB) - absteigend
MODEL_TIERS = [
    ModelTier(15000, "gpt-oss:20b", 14.0),   # 16-GB-Karten melden zwischen 15,3 und 16,4 GB
    ModelTier(10000, "gemma4:12b", 8.0),
    ModelTier(4000, "gemma4:e2b-it-qat", 4.3),
]
MIN_VRAM_MB = MODEL_TIERS[-1].min_vram_mb

# Laptops/Desktops ohne dedizierte Grafikkarte, aber mit genug Arbeitsspeicher
# (z.B. schneller DDR5-Shared-RAM): das kleinste Gemma-4-Modell laeuft auch
# rein auf der CPU. Spuerbar langsamer als mit GPU, aber fuer gelegentliche
# Nutzung brauchbar - daher "moeglich", nicht die Standardempfehlung.
# Messreihe #465 nur auf dem Prozessor (Ryzen 7 5800X3D, 8 Kerne): gemma4:e2b-it-qat
# braucht rund 19 s je Dokument und 3,6 GB Arbeitsspeicher bei vollen Treffern;
# gemma3:1b war mit 12 s kaum schneller, lieferte aber in keinem Fall einen
# Dateinamen und nur bei jedem dritten Beleg den richtigen Betrag.
RAM_ONLY_MIN_RAM_MB = 16000
RAM_ONLY_MODEL = ModelTier(RAM_ONLY_MIN_RAM_MB, "gemma4:e2b-it-qat", 4.3)

# Modell fuer Ollama Cloud (kein lokaler Download, benoetigt API-Key).
CLOUD_MODEL = "gpt-oss:120b"

_INTEGRATED_PATTERNS = (
    r"intel\(r\)\s+(uhd|hd|iris)",
    r"intel.*(uhd|iris)\s+graphics",
    r"radeon\(tm\)\s+graphics",
    r"amd radeon graphics",
    r"radeon.*vega.*graphics",
    r"radeon\s+\d{3}m\b",          # Radeon 610M/680M/780M/890M (APUs)
)
_IGNORE_PATTERNS = (
    r"microsoft basic",
    r"remote display",
    r"virtual",
    r"vmware",
    r"virtualbox",
    r"parsec",
    r"displaylink",
    r"citrix",
)


def classify_gpu_name(name: str) -> tuple[str, bool, bool]:
    """
    Ordnet einen Adapternamen ein.

    Returns:
        (vendor, dedicated, ignore)
    """
    low = name.lower()
    if any(re.search(p, low) for p in _IGNORE_PATTERNS):
        return "other", False, True
    if "nvidia" in low or "geforce" in low or "quadro" in low:
        vendor = "nvidia"
    elif "amd" in low or "radeon" in low:
        vendor = "amd"
    elif "intel" in low:
        vendor = "intel"
    else:
        vendor = "other"
    integrated = any(re.search(p, low) for p in _INTEGRATED_PATTERNS)
    return vendor, not integrated, False


def parse_nvidia_smi(output: str) -> list[GpuInfo]:
    """Parst ``nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits``."""
    gpus = []
    for line in output.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2 or not parts[0]:
            continue
        try:
            vram = int(float(parts[1]))
        except ValueError:
            continue
        gpus.append(GpuInfo(name=parts[0], vram_mb=vram, dedicated=True, vendor="nvidia"))
    return gpus


def _nvidia_smi_gpus() -> list[GpuInfo]:
    try:
        kwargs = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, **kwargs,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return parse_nvidia_smi(result.stdout)


def _registry_value_to_int(value) -> int:
    if isinstance(value, int):
        return value
    if isinstance(value, (bytes, bytearray)) and value:
        return int.from_bytes(value, "little", signed=False)
    return 0


def _registry_gpus() -> list[GpuInfo]:
    """Display-Adapter aus der Windows-Registry (funktioniert ohne Zusatztools)."""
    if sys.platform != "win32":
        return []
    import winreg

    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    gpus = []
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
    except OSError:
        return []
    with root:
        index = 0
        while True:
            try:
                sub = winreg.EnumKey(root, index)
            except OSError:
                break
            index += 1
            if not re.fullmatch(r"\d{4}", sub):
                continue
            try:
                with winreg.OpenKey(root, sub) as key:
                    name = winreg.QueryValueEx(key, "DriverDesc")[0]
                    vram_bytes = 0
                    for value_name in ("HardwareInformation.qwMemorySize",
                                       "HardwareInformation.MemorySize"):
                        try:
                            vram_bytes = _registry_value_to_int(
                                winreg.QueryValueEx(key, value_name)[0]
                            )
                            if vram_bytes:
                                break
                        except OSError:
                            continue
            except OSError:
                continue
            vendor, dedicated, ignore = classify_gpu_name(name)
            if ignore:
                continue
            gpus.append(GpuInfo(
                name=name,
                vram_mb=int(vram_bytes // (1024 * 1024)) if dedicated else 0,
                dedicated=dedicated,
                vendor=vendor,
            ))
    return gpus


def detect_gpus() -> list[GpuInfo]:
    """Alle Grafikkarten; NVIDIA-Werte aus nvidia-smi haben Vorrang."""
    gpus = _nvidia_smi_gpus()
    seen = {g.name.lower() for g in gpus}
    for g in _registry_gpus():
        if g.name.lower() in seen:
            continue
        seen.add(g.name.lower())
        gpus.append(g)
    return gpus


def is_apple_silicon() -> bool:
    """True auf Macs mit Apple-Silicon-Chip (M1 und neuer)."""
    import platform

    return sys.platform == "darwin" and platform.machine() == "arm64"


def total_ram_mb() -> int:
    """Physischer Arbeitsspeicher in MB (0, wenn nicht ermittelbar)."""
    if sys.platform == "darwin":
        try:
            result = subprocess.run(
                ["sysctl", "-n", "hw.memsize"],
                capture_output=True, text=True, timeout=5,
            )
            return int(result.stdout.strip()) // (1024 * 1024)
        except (OSError, subprocess.SubprocessError, ValueError):
            return 0
    if sys.platform != "win32":
        return 0

    class _MemStatus(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = _MemStatus()
    status.dwLength = ctypes.sizeof(_MemStatus)
    try:
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return 0
    except Exception:
        return 0
    return int(status.ullTotalPhys // (1024 * 1024))


def _gb(mb: int) -> str:
    return f"{mb / 1024:.0f} GB"


def hat_passende_grafikkarte(gpus: list[GpuInfo], apple: Optional[bool] = None) -> bool:
    """True, wenn ein lokales Ollama-Modell auf einer Grafikkarte rechnen kann (Issue #596).

    Passend ist wie in :func:`recommend` eine dedizierte Karte ab ``MIN_VRAM_MB``,
    ausser Intel (von Ollama unter Windows nicht genutzt), oder Apple Silicon.
    """
    if is_apple_silicon() if apple is None else apple:
        return True
    return any(
        g.dedicated and g.vendor != "intel" and g.vram_mb >= MIN_VRAM_MB for g in gpus
    )


# Erwartete Dauer je Dokument auf dem Prozessor (Issue #596): Messreihe #465
# rund 20 s mit gemma4:e2b-it-qat auf 8 Kernen; groessere Modelle oder
# schwaechere Prozessoren brauchen mehrere Minuten.
CPU_SEKUNDEN_JE_DOKUMENT = (20, 120)


def dauer_ohne_grafikkarte(anzahl: int) -> tuple[int, int]:
    """Grobe Dauer in Minuten (von, bis) fuer *anzahl* Dokumente ohne Grafikkarte."""
    anzahl = max(1, anzahl)
    von = max(1, -(-anzahl * CPU_SEKUNDEN_JE_DOKUMENT[0] // 60))
    bis = max(von, -(-anzahl * CPU_SEKUNDEN_JE_DOKUMENT[1] // 60))
    return von, bis


def recommend(gpus: list[GpuInfo], ram_mb: int = 0) -> OllamaRecommendation:
    """
    Leitet aus der Hardware eine Ollama-Empfehlung ab.

    Regeln:
    - keine dedizierte Grafikkarte (nur integrierte Grafik oder gar keine):
      lokal nicht empfohlen -> Ollama Cloud, ausser es ist genug Arbeitsspeicher
      vorhanden (RAM_ONLY_MIN_RAM_MB) - dann ist das kleinste Gemma-4-Modell
      auf der CPU "moeglich, aber langsamer", mit Ollama Cloud als Alternative
    - dedizierte Karte mit weniger als 4 GB: ebenfalls Cloud
    - Intel Arc: von Ollama unter Windows nicht unterstuetzt -> Cloud
    - Apple Silicon: Unified Memory zaehlt als Grafikspeicher (Metal);
      Ollama kann davon etwa zwei Drittel nutzen
    - sonst: groesstes Modell aus ``MODEL_TIERS``, das in den Grafikspeicher passt
    """
    if is_apple_silicon():
        # Kein dediziertes VRAM, aber die GPU nutzt den gemeinsamen
        # Speicher direkt - Ollama laeuft lokal ueber Metal.
        usable_mb = (ram_mb * 2) // 3
        gpu = GpuInfo(tr("Apple Silicon (Unified Memory)"), usable_mb, True, "apple")
        for min_mb, model, size_gb in MODEL_TIERS:
            if usable_mb >= min_mb:
                reason = (
                    tr(
                        "Apple Silicon mit {0} gemeinsamem Speicher erkannt - empfohlenes "
                        "Modell: {model} (Download ca. {size_gb:.0f} GB)."
                    ).format(_gb(ram_mb), model=model, size_gb=size_gb)
                )
                return OllamaRecommendation(True, model, size_gb, reason, gpu)
        return OllamaRecommendation(
            False, None, 0.0,
            tr(
                "Apple Silicon erkannt, aber mit {0} Arbeitsspeicher zu wenig für ein "
                "brauchbares lokales Modell."
            ).format(_gb(ram_mb)),
            gpu,
        )

    dedicated = [g for g in gpus if g.dedicated]
    best = max(dedicated, key=lambda g: g.vram_mb) if dedicated else None

    if best is None:
        integrated = next((g for g in gpus if not g.dedicated), None)
        gpu_desc = (
            tr("Nur integrierte Grafik erkannt ({name})").format(name=integrated.name) if integrated
            else tr("Keine Grafikkarte erkannt")
        )
        if ram_mb >= RAM_ONLY_MIN_RAM_MB:
            # Kein dediziertes VRAM, aber genug Arbeitsspeicher fuer das
            # kleinste Gemma-4-Modell auf der CPU (z.B. Laptop mit schnellem
            # Shared-RAM) - moeglich, aber deutlich langsamer als mit GPU.
            reason = (
                tr(
                    "{gpu_desc}, aber {0} Arbeitsspeicher vorhanden. {model} läuft auch "
                    "ohne Grafikkarte auf dem Prozessor - möglich, aber je nach Dokument "
                    "spürbar langsamer als mit GPU. Alternative: Ollama Cloud (keine "
                    "Wartezeit, aber Dokumentinhalte und weitere Angaben werden dabei an "
                    "ollama.com übertragen)."
                ).format(_gb(ram_mb), gpu_desc=gpu_desc, model=RAM_ONLY_MODEL.model)
            )
            return OllamaRecommendation(
                True, RAM_ONLY_MODEL.model, RAM_ONLY_MODEL.size_gb, reason, integrated
            )
        reason = (
            f"{gpu_desc}"
            + (
                tr(", die sich den Arbeitsspeicher teilt. Ein lokales Modell würde "
                "auf dem Prozessor laufen - pro Dokument dauert das oft eine "
                "Minute oder länger.")
                if integrated else
                tr(". Ein lokales Modell würde auf dem Prozessor laufen - pro "
                "Dokument dauert das oft eine Minute oder länger.")
            )
        )
        return OllamaRecommendation(False, None, 0.0, reason, integrated)

    if best.vendor == "intel":
        return OllamaRecommendation(
            False, None, 0.0,
            tr(
                "{name} erkannt - Intel-Grafikkarten werden von Ollama unter Windows nicht "
                "unterstützt, das Modell liefe auf dem Prozessor."
            ).format(name=best.name),
            best,
        )

    if best.vram_mb < MIN_VRAM_MB:
        vram_text = _gb(best.vram_mb) if best.vram_mb else tr("unbekannt")
        return OllamaRecommendation(
            False, None, 0.0,
            tr(
                "{name} erkannt, aber mit {vram_text} Grafikspeicher zu wenig für ein "
                "brauchbares lokales Modell (mindestens {0})."
            ).format(_gb(MIN_VRAM_MB), name=best.name, vram_text=vram_text),
            best,
        )

    for min_mb, model, size_gb in MODEL_TIERS:
        if best.vram_mb >= min_mb:
            reason = (
                tr(
                    "{name} mit {0} Grafikspeicher erkannt - empfohlenes Modell: {model} "
                    "(Download ca. {size_gb:.0f} GB)."
                ).format(_gb(best.vram_mb), name=best.name, model=model, size_gb=size_gb)
            )
            if best.vendor == "amd":
                reason += (
                    tr(" Hinweis: Ollama unterstützt unter Windows nur neuere "
                    "AMD-Karten (Radeon RX 6000/7000/9000).")
                )
            return OllamaRecommendation(True, model, size_gb, reason, best)

    # unerreichbar (MIN_VRAM_MB entspricht der kleinsten Stufe), Sicherheitsnetz
    return OllamaRecommendation(False, None, 0.0, tr("Keine Empfehlung möglich."), best)


def detect_and_recommend() -> OllamaRecommendation:
    """Erkennung + Empfehlung in einem Schritt (dauert < 1 s, nvidia-smi inklusive)."""
    return recommend(detect_gpus(), total_ram_mb())
