"""Issue #629: ZIP-Dateien oeffnen und sicher entpacken (src.core.zip_ansicht, Qt-frei)."""
from __future__ import annotations

import hashlib
import unicodedata
import zipfile
from pathlib import Path

import pytest

from src.core import zip_ansicht as za

PDF = b"%PDF-1.4\n%%EOF\n"


def _zip(pfad: Path, eintraege: dict[str, bytes], packen=zipfile.ZIP_STORED) -> Path:
    with zipfile.ZipFile(pfad, "w", compression=packen) as z:
        for name, daten in eintraege.items():
            z.writestr(name, daten)
    return pfad


def _hash(pfad: Path) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


def test_inhalt_zeigt_nur_unterstuetzte_dateien(tmp_path):
    z = _zip(tmp_path / "Fotos.zip", {
        "Rechnung.pdf": PDF,
        "Urlaub/Bild 1.jpg": b"jpg",
        "Urlaub/Bild 2.HEIC": b"heic",
        "liesmich.exe": b"MZ",
        "innen.zip": b"PK",
        "__MACOSX/Urlaub/._Bild 1.jpg": b"x",
        "._Rechnung.pdf": b"x",
        ".DS_Store": b"x",
        "Leer/": b"",
    })
    inhalt = za.inhalt_lesen(z)
    assert "Rechnung.pdf" in inhalt.dateien
    assert "Urlaub/Bild 1.jpg" in inhalt.dateien
    assert inhalt.zips == 1
    assert inhalt.nicht_unterstuetzt >= 1  # .exe (und .HEIC ohne pillow-heif)
    assert not any("MACOSX" in d or "/._" in d or d.startswith("._") or "DS_Store" in d for d in inhalt.dateien)


@pytest.mark.parametrize("boese", ["../ausserhalb.pdf", "a/../../ausserhalb.pdf", "/abs.pdf",
                                   "C:/Windows/boese.pdf", "..\\rueck.pdf"])
def test_zip_slip_wird_verhindert(tmp_path, boese):
    z = _zip(tmp_path / "boese.zip", {boese: PDF, "gut.pdf": PDF})
    ziel = tmp_path / "ziel" / "innen"
    erg = za.entpacken(z, ziel)
    assert [p.name for p in erg.dateien] == ["gut.pdf"]
    assert erg.inhalt.unsicher == 1
    alle = [p for p in tmp_path.rglob("*.pdf")]
    assert all(p.is_relative_to(ziel) for p in alle)


def test_symbolische_verknuepfung_wird_nicht_entpackt(tmp_path):
    z = tmp_path / "link.zip"
    with zipfile.ZipFile(z, "w") as f:
        info = zipfile.ZipInfo("verweis.pdf")
        info.external_attr = (0o120777 << 16)  # Unix-Symlink
        f.writestr(info, "/etc/passwd")
        f.writestr("echt.pdf", PDF)
    erg = za.entpacken(z, tmp_path / "ziel")
    assert [p.name for p in erg.dateien] == ["echt.pdf"]
    assert erg.inhalt.unsicher == 1


def test_macos_namen_ohne_utf8_kennzeichen(tmp_path):
    z = _zip(tmp_path / "mac.zip", {"GroXXsse Rechnung.pdf": PDF})
    # Wie das Archivprogramm von macOS: UTF-8 (zerlegtes ö) ohne das UTF-8-Kennzeichen
    z.write_bytes(z.read_bytes().replace(b"GroXXsse", "Gro\u0308sse".encode("utf-8")))
    name = za.inhalt_lesen(z).dateien[0]
    assert name == unicodedata.normalize("NFC", "Grösse Rechnung.pdf")
    erg = za.entpacken(z, tmp_path / "ziel")
    assert erg.dateien[0].name == name


def test_unzulaessige_zeichen_und_reservierte_namen(tmp_path):
    z = _zip(tmp_path / "w.zip", {"Rechnung: März?.pdf": PDF, "CON.pdf": PDF})
    namen = sorted(p.name for p in za.entpacken(z, tmp_path / "ziel").dateien)
    assert namen == ["Rechnung_ März_.pdf", "_CON.pdf"]


def test_verschluesselte_eintraege_werden_gezaehlt(tmp_path):
    z = _zip(tmp_path / "geheim.zip", {"geheim.pdf": b"verschluesselt", "offen.pdf": PDF})
    roh = bytearray(z.read_bytes())
    # Kennzeichen "verschluesselt" (Bit 0) im lokalen Kopf und im Verzeichnis des ersten Eintrags setzen
    for kennung, versatz in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        stelle = roh.find(kennung)
        roh[stelle + versatz] |= 0x1
    z.write_bytes(bytes(roh))
    erg = za.entpacken(z, tmp_path / "ziel")
    assert [p.name for p in erg.dateien] == ["offen.pdf"]
    assert erg.inhalt.verschluesselt == 1


def test_grenze_je_datei_bricht_ab_und_raeumt_auf(tmp_path, monkeypatch):
    monkeypatch.setattr(za, "MAX_DATEI", 1000)
    z = _zip(tmp_path / "gross.zip", {"klein.pdf": PDF, "gross.pdf": b"x" * 5000})
    ziel = tmp_path / "ziel"
    with pytest.raises(za.ZipFehler):
        za.entpacken(z, ziel)
    assert not any(p.name.startswith("gross") for p in ziel.rglob("*"))


def test_zip_bombe_verhaeltnis(tmp_path, monkeypatch):
    monkeypatch.setattr(za, "VERHAELTNIS_SOCKEL", 1000)
    z = _zip(tmp_path / "bombe.zip", {"bombe.pdf": b"\0" * 2_000_000}, packen=zipfile.ZIP_DEFLATED)
    with pytest.raises(za.ZipFehler):
        za.entpacken(z, tmp_path / "ziel")


def test_gesamtgrenze_und_eintragszahl(tmp_path, monkeypatch):
    z = _zip(tmp_path / "viele.zip", {f"{i}.pdf": b"x" * 600 for i in range(5)})
    monkeypatch.setattr(za, "MAX_GESAMT", 2000)
    with pytest.raises(za.ZipFehler):
        za.entpacken(z, tmp_path / "a")
    monkeypatch.setattr(za, "MAX_GESAMT", 10 ** 9)
    monkeypatch.setattr(za, "MAX_EINTRAEGE", 3)
    with pytest.raises(za.ZipFehler):
        za.inhalt_lesen(z)


def test_kaputtes_zip(tmp_path):
    z = tmp_path / "kaputt.zip"
    z.write_bytes(b"kein zip")
    with pytest.raises(za.ZipFehler):
        za.inhalt_lesen(z)


def test_ansicht_oeffnen_laesst_zip_unveraendert_und_merkt_herkunft(tmp_path):
    scan = tmp_path / "Scan Ördner"
    scan.mkdir()
    z = _zip(scan / "iCloud Fotos.zip", {"Brief.pdf": PDF, "Album/Foto.png": b"png"})
    vorher = _hash(z)
    erg = za.ansicht_oeffnen(z)
    assert erg.ordner.name == "iCloud Fotos.zip" and erg.ordner.is_dir()
    assert (erg.ordner / "Brief.pdf").read_bytes() == PDF
    assert _hash(z) == vorher
    assert za.herkunft(erg.ordner) == (z.resolve(), ())
    assert za.herkunft(erg.ordner / "Album") == (z.resolve(), ("Album",))
    assert za.echter_ordner(erg.ordner / "Album") == scan.resolve()
    assert za.herkunft(scan) is None and za.echter_ordner(scan) == scan

    # Weggeraeumtes bleibt in dieser Sitzung weg
    (erg.ordner / "Brief.pdf").unlink()
    zweit = za.ansicht_oeffnen(z)
    assert zweit.schon_offen and not (zweit.ordner / "Brief.pdf").exists()

    za.aufraeumen()
    assert not za.wurzel().exists()
    assert _hash(z) == vorher


def test_abbruch_beim_oeffnen_hinterlaesst_nichts(tmp_path):
    z = _zip(tmp_path / "a.zip", {"1.pdf": PDF, "2.pdf": PDF})
    with pytest.raises(za.ZipAbgebrochen):
        za.ansicht_oeffnen(z, fortschritt=lambda i, n: i < 1)
    assert not za.ansicht_ordner(z).parent.exists()


def test_alles_entpacken_neben_das_zip(tmp_path):
    z = _zip(tmp_path / "Fotos.zip", {"a.pdf": PDF, "liesmich.txt": b"hallo", "Programm.exe": b"MZ"})
    (tmp_path / "Fotos").mkdir()  # schon da: neuer Name
    erg = za.alles_entpacken(z)
    assert erg.ordner == tmp_path / "Fotos (1)"
    assert sorted(p.name for p in erg.dateien) == ["Programm.exe", "a.pdf", "liesmich.txt"]


def test_zip_dateien_im_ordner(tmp_path):
    _zip(tmp_path / "b.ZIP", {"a.pdf": PDF})
    _zip(tmp_path / "a.zip", {"a.pdf": PDF})
    (tmp_path / "ordner.zip").mkdir()
    (tmp_path / "x.pdf").write_bytes(PDF)
    assert [p.name for p in za.zip_dateien(tmp_path)] == ["a.zip", "b.ZIP"]
