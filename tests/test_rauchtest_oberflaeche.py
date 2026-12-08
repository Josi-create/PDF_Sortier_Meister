"""Rauchtest der gebauten Oberflaeche (scripts/rauchtest_oberflaeche.py, Linux-Probebau #421).

Statt des gebauten Programms laeuft ein kleines Shell-Skript, das die Protokollzeile
schreibt (oder sich sofort beendet). Nur unter Linux/macOS (Shell-Skript als Programm).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Shell-Skript als Programm")

SKRIPT = Path(__file__).resolve().parents[1] / "scripts" / "rauchtest_oberflaeche.py"


def _modul():
    spec = importlib.util.spec_from_file_location("rauchtest_oberflaeche_421", SKRIPT)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def _programm(tmp_path: Path, rumpf: str) -> Path:
    p = tmp_path / "programm.sh"
    p.write_text("#!/bin/sh\n" + rumpf, encoding="utf-8")
    p.chmod(0o755)
    return p


def test_bestanden_wenn_fenster_sichtbar_und_programm_laeuft(tmp_path, monkeypatch, capsys):
    modul = _modul()
    monkeypatch.setattr(modul, "WARTEN_DANACH", 1.0)
    programm = _programm(tmp_path, (
        'mkdir -p "$PDFSM_DATA_DIR/logs"\n'
        'echo "INFO | Start: Hauptfenster sichtbar nach 1.0 s" > "$PDFSM_DATA_DIR/logs/pdf_sortier_meister.log"\n'
        "exec sleep 60\n"
    ))
    monkeypatch.setattr(sys, "argv", ["rauchtest", str(programm)])
    assert modul.main() == 0
    assert "bestanden" in capsys.readouterr().out


def test_fehler_wenn_programm_beim_start_endet(tmp_path, monkeypatch, capsys):
    modul = _modul()
    programm = _programm(tmp_path, "echo kaputt\nexit 3\n")
    monkeypatch.setattr(sys, "argv", ["rauchtest", str(programm)])
    assert modul.main() == 1
    aus = capsys.readouterr().out
    assert "Rueckgabewert 3" in aus
    assert "kaputt" in aus
