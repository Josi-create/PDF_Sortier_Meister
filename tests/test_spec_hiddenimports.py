"""Die Listen ``hiddenimports`` in der spec duerfen nur Module nennen, die es gibt (Issue #455).

PyInstaller meldet jeden nicht gefundenen Eintrag als ``ERROR: Hidden import ... not found``.
Der Build laeuft trotzdem durch, die Meldung verdeckt aber echte Fehler im Protokoll.
"""
import ast
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LISTEN = ("hiddenimports", "dienst_hiddenimports")


def _eintraege() -> list[tuple[str, str]]:
    baum = ast.parse((ROOT / "pdf_sortier_meister.spec").read_text(encoding="utf-8"))
    gefunden = []
    for knoten in baum.body:
        if not isinstance(knoten, ast.Assign) or not isinstance(knoten.value, ast.List):
            continue
        for ziel in knoten.targets:
            if isinstance(ziel, ast.Name) and ziel.id in LISTEN:
                gefunden += [(ziel.id, el.value) for el in knoten.value.elts
                             if isinstance(el, ast.Constant) and isinstance(el.value, str)]
    return gefunden


def test_beide_listen_werden_gelesen():
    namen = {liste for liste, _ in _eintraege()}
    assert namen == set(LISTEN)


@pytest.mark.parametrize("liste,modul", _eintraege())
def test_hiddenimport_gibt_es(liste, modul):
    paket = modul.split(".")[0]
    if importlib.util.find_spec(paket) is None:
        pytest.skip(f"{paket} ist in dieser Umgebung nicht installiert")
    assert importlib.util.find_spec(modul) is not None, (
        f"{liste}: '{modul}' gibt es nicht mehr, PyInstaller meldet dafuer "
        "'ERROR: Hidden import ... not found' - Eintrag aus der spec streichen"
    )
