# KoSIT-Visualisierung der XRechnung

Die XSLT-Dateien in diesem Ordner stammen unverändert aus
[itplr-kosit/xrechnung-visualization](https://github.com/itplr-kosit/xrechnung-visualization),
Stand `v2026-12-03` (XRechnung 3.0.2), Ordner `src/xsl`:

- `ubl-invoice-xr.xsl`, `ubl-creditnote-xr.xsl`, `cii-xr.xsl`, `common-xr.xsl`, `functions.xsl`
- `xrechnung-html.xsl`
- `l10n/de.xml`, `l10n/en.xml`

Copyright: Koordinierungsstelle für IT-Standards (KoSIT). Lizenz: Apache License 2.0, siehe `LICENSE`
in diesem Ordner. Die Dateien brauchen XSLT 2.0/3.0; PDF Sortier Meister führt sie mit SaxonC-HE
(`saxonche`, Mozilla Public License 2.0, Saxonica) aus.

**Nicht von KoSIT** sind `xrechnung-viewer.css`, `xrechnung-viewer.js` und `FileSaver-v2.0.5.js`:
Das sind absichtlich leere Platzhalter von PDF Sortier Meister. `xrechnung-html.xsl` liest Dateien
dieses Namens ein; die echten Dateien (Gestaltung und Skripte für den Browser) werden nicht
gebraucht und nicht ausgeliefert. `src/core/xrechnung_ansicht.py` übernimmt aus dem Ergebnis nur
Überschriften, Bezeichnungen und Werte als reinen Text und setzt daraus das Ansichts-PDF.

Aktualisieren: die oben genannten Dateien aus dem neuen Stand von `src/xsl` ersetzen, die Angabe
des Stands hier und in `src/core/xrechnung_ansicht.py` (`KOSIT_STAND`) anpassen und
`tests/test_xrechnung_ansicht_606.py` laufen lassen.
