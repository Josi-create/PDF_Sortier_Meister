# PDF Sortier Meister vs. ORDNA

**Stand 28. Dezember 2026 · PDFSM v0.38.0 vom 28.12.2026 · ORDNA 0.54.1 vom 24.12.2026**

Mit [PDFSM v0.38.0](https://github.com/Josi-create/PDF_Sortier_Meister/releases/tag/v0.38.0) gibt es die Wiedervorlage aus dem Vergleich jetzt auch in PDFSM. Wer etwa am Freitag alle offenen Schreiben der Woche prüfen will, wählt in der Suche „Wiedervorlage fällig bis“ und setzt das Datum auf Freitag. Beim Start weist PDFSM auf fällige Wiedervorlagen im aktiven Suchindex hin. Der [Änderungsverlauf von ORDNA](https://zuentec.de/changelog.html) nennt am 28.12. weiter 0.54.1 als jüngste Version.

Mit [0.54.1 vom 24.12.](https://zuentec.de/changelog.html#v0-54-1) hat ORDNA laut Hersteller die Ablage bei gesperrten Dateien und vollem Datenträger korrigiert. Eine E-Mail wandert erst in den Papierkorb, wenn alle Anhänge im Archiv sind. Fehlt ein früher archiviertes Dokument inzwischen, kann man es wieder einlesen. Manuelle Korrekturen bleiben beim Aktualisieren erhalten.

Bei der Word-Konvertierung entfernt ORDNA externe Verknüpfungen aus DOCX-Dateien. Alte DOC-Dateien und DOCX mit eingebettetem HTML oder RTF bleiben im Quellordner. Für Anwender mit gemischten Eingängen lohnt sich deshalb nach dem Lauf ein Blick in diesen Ordner.

Laut [Änderungsverlauf vom 23.12.](https://zuentec.de/changelog.html) nimmt ORDNA jetzt auch einzelne Dateien per Drag-and-drop an. Das Original bleibt am bisherigen Ort. Eine bereits identisch archivierte Datei meldet ORDNA, ohne eine weitere Kopie anzulegen. Fortschritt, Ergebnis und Abbruch für Ordner, Postfach und einzelne Dateien sind auf einer gemeinsamen Statuskarte zu finden.

Ollama kann auf einem zweiten Rechner laufen. Dann sendet ORDNA laut Hersteller bis zu 3.500 Zeichen vom Anfang jedes erkannten Texts an diesen Rechner. Öffentliche Zieladressen sind gesperrt. Die Verbindung zu Ollama selbst nutzt unverschlüsseltes HTTP. Bei Grafikkartenproblemen kann die CPU übernehmen. Bricht das Modell bei drei Dokumenten in Folge ab, stoppt der Lauf und nennt die Zahl der noch ausstehenden Dokumente. Auch das Installationsprogramm und die Programmdateien sind jetzt signiert.

Diese Angaben stammen aus dem Änderungsprotokoll. Die Praxistabellen beziehen sich weiterhin auf 0.53.2.

In PDFSM v0.36.1 lassen sich PDF-Anhänge direkt neben der EML-Datei ablegen (#642). Mit v0.36.1 kann man am geöffneten Dokument sehen, wie sich das Namensmuster auswirkt (#662), und Fotos vor der PDF-Erstellung entzerren und prüfen (#663). Quelle ist das [Änderungsprotokoll](CHANGELOG.md). Der frühere Praxistest wurde nicht wiederholt.

Am 18.12.2026 geprüft: Der Änderungsverlauf von ORDNA nennt jetzt **0.53.4 vom 17.12.2026** (0.53.3 ist nicht erschienen). Nur Fehlerbehebungen: Die Abschlusszeile eines Laufs nennt den Grund, wenn Dateien nicht fertig wurden, und zählt alle Dateien mit; ein gescheiterter Download des Erkennungsmodells wird begründet; Mails, deren Anhänge sich nicht umwandeln lassen, bleiben im Postfach; Umlaute in Meldungen der Texterkennung stimmen. Weiter kein Preis und kein Datum für 1.0.0. An den Tabellen ändert das nichts; die Spalte „ORDNA 0.53.2“ bleibt, weil das die ausprobierte Fassung ist. Bei PDFSM seit gestern Mittag nichts Neues auf `main`.

Am 17.12.2026 geprüft: ORDNA weiter 0.53.2, ohne Preis und Datum für 1.0.0. Bei PDFSM neu auf `main`: ZIP-Dateien wie einen Ordner öffnen (#629), .eml-Mails im Scan-Ordner als Kachel mit Vorschau (#630), die Einwilligung für Cloud-KI zählt alles auf, was gesendet wird (#623).

Nachtrag 17.12.2026, mittags (ORDNA nicht erneut geprüft): Bei PDFSM neu auf `main`: das Namensmuster entscheidet allein (#638), mehrere XRechnungen auf einmal umbenennen (#624); „Kontoauszüge so benennen“ ist bei einer Neuinstallation jetzt an.

Am 16.12.2026 geprüft: Der Änderungsverlauf von ORDNA nennt weiter 0.53.2 als neueste Version, ohne Preis und ohne Datum für 1.0.0. Bei PDFSM ist #597 (Kontoauszüge nach Monat und Kontoendung) jetzt auf `main`, dazu „Was ist neu“ nach einem Update (#585) und das Umbenennen mehrerer Dateien per KI ohne Anhalten des Fensters (#579).

Am 15.12.2026 geprüft: Der Änderungsverlauf von ORDNA nennt weiter 0.53.2 als neueste Version, ohne Preis und ohne Datum für 1.0.0. Bei PDFSM sind seit v0.35.0 fünf Punkte aus diesem Vergleich auf `main` (noch nicht veröffentlicht): #591, #593, #596, #602 (ein Feld für alle) und #601 mit #606 (E-Rechnungen, seit dem 15.12.2026 auch die lesbare Ansicht reiner XRechnung-XML-Dateien); die Tabelle nennt sie mit „auf `main`“. Der Fehler im Zusammenspiel von #602 und #601 (#613) ist auf `main` behoben. Dazu kommen #599 (eine Namensvorlage statt zwei, mit farbigen Bausteinen), #611 (Angaben aus Ordnernamen übernehmen) und #617 (Notiz und Angaben zu XRechnung-XML-Dateien im Suchindex).

Quellen: Produktseite und Änderungsverlauf von ORDNA (zuentec.de/ordna.html, zuentec.de/changelog.html,
zu Rechnungen auch zuentec.de/rechnungen-digital-archivieren.html (gelesen am 15.12.2026),
am 12.12.2026 gelesen, am 15.12.2026 auf Neues geprüft), die Vorstellungs-Threads des Entwicklers in Windows-Foren und ein eigener Praxistest
von ORDNA 0.53.2 am 11.12.2026 auf einem frischen Windows 11 ohne Grafikkarte, mit sechs erfundenen
Muster-Scans. Für PDFSM: `CHANGELOG.md` und Code bis v0.35.0. Ein Test, ein Rechner, keine Messreihe.

> **Einordnung:** ORDNA und PDF Sortier Meister zielen auf dieselben Leute: Einzelnutzer mit Ordnern voller
> Scans, die keinen Server wollen. Beide legen normale PDFs in normalen Windows-Ordnern ab, beide rechnen
> lokal. Der Unterschied liegt in der Haltung: **ORDNA entscheidet selbst** und legt eine Kopie in **14 feste
> Dokumentarten-Ordner**; man berichtigt hinterher. **PDFSM schlägt vor, der Mensch bestätigt** mit einem Klick,
> und zwar in **seiner eigenen, schon vorhandenen Ordnerstruktur**, aus der das Programm lernt. Wer seine Ordner
> schon selbst sortiert hat, ist bei PDFSM richtig; wer bei null anfängt und nichts entscheiden will, bei ORDNA.

## 1. Steckbrief

| | **PDF Sortier Meister** | **ORDNA** |
|---|---|---|
| Plattform | Windows, macOS, Linux (AppImage für x86_64) | nur Windows |
| Lizenz, Preis | GPL-3.0, kostenlos, Quelltext öffentlich | kostenlos als öffentliche Beta; laut Änderungsverlauf wird „die erste verkaufte Version“ 1.0.0 heißen. Quelltext nicht öffentlich |
| KI | wahlweise ohne KI (lernender Klassifikator), Ollama lokal, Ollama Cloud, LM Studio, Cloud-Anbieter | im Praxistest lokal über Ollama mit llama3.1 (4,6 GB); ohne Grafikkarte eine bis mehrere Minuten je Dokument. Seit 0.54.0 kann Ollama auch auf einem zweiten Rechner laufen. |
| Ablage | die eigenen Ordner, Dateien werden verschoben und umbenannt | Kopie in einem eigenen Archivordner mit 14 Dokumentarten-Ordnern (umbenennbar), Original bleibt liegen |
| Angaben zum Dokument | in der PDF (XMP) und im lokalen Suchindex | in ORDNAs eigener Datenhaltung und in einer Excel-Mappe |
| Installation | ohne Administratorrechte; Ollama separat, im Assistenten geführt | Setup bietet Ghostscript (mit Adminrechten, englischer Assistent), Ollama und Modell per Häkchen an |
| Sprachen | Deutsch, Englisch | Deutsch, Englisch, Französisch, Spanisch |
| Versionen seit Oktober | v0.24 bis v0.38 | 0.41 (Anfang Oktober) bis 0.54.1 (24.12.2026) |

## 2. Funktionen im Vergleich

Zeichen: ✅ vorhanden · ◐ teilweise · ❌ fehlt. Issue-Nummern beziehen sich auf PDFSM.

| Funktion | PDFSM v0.38.0 | ORDNA 0.53.2 (Praxistest) |
|---|---|---|
| Vorschau und Bestätigung vor dem Ablegen | ✅ Kachel mit Vorschau, grüner Zielordner-Vorschlag | ❌ legt ab, Berichtigen danach, ohne Vorschau im Dialog |
| Ganzen Ordner in einem Rutsch einsortieren | ◐ (#591): alle sicheren Vorschläge nach einer Übersicht mit einem Klick, der Rest bleibt zur eigenen Entscheidung | ✅ Kernablauf |
| Eigene Ordnerstruktur lernen | ✅; (#611) auch Steuerjahr, Korrespondent oder Kategorie aus den Ordnernamen übernehmen | ❌ feste Dokumentarten; die Namen der Unterordner lassen sich als Standort der Papieroriginale mitnehmen |
| Stapel-Scans an Dokumentgrenzen trennen | ✅ mit KI | ❌ im Test wurden vier Schriftstücke zu einem Dokument |
| Dateiname aus Muster | ✅ Platzhalter, Stil-Beispiele; Muster mit verschiebbaren Bausteinen und Vorschau am geöffneten Dokument (#599, #662); das Muster allein entscheidet, auch beim Ablegen (#638) | ✅ Bausteine, bei Rechnungen bis zu zwei eigene Kennzeichen |
| Kontoauszüge nach Monat und Kontoendung | ✅ (#597): Schalter „Kontoauszüge so benennen“ (bei Neuinstallation an, bei bestehender Einrichtung aus, #638), z. B. `2026-11_Bank_Konto-1234.pdf`, Quartals- und Jahresauszüge `2026-Q4` bzw. `2026`; Monat und Kontoendung liest das Programm selbst aus dem Text, sonst bleibt der übliche Name | ✅ |
| Volltextsuche | ✅ ganzer PC, auch Office, Mails, Markdown; Umlaute egal | ◐ nur das eigene Archiv; „Restmuell“ fand „Restmüll“ nicht |
| Chat über die Dokumente, MCP für KI-Assistenten | ✅ | ❌ |
| Stapelbearbeitung von Suchtreffern (ein Feld für alle) | ✅ (#602): Steuerjahr, Kategorie, Schlagwort hinzufügen, Standort; aus der Suche oder der Mehrfachauswahl, mit `Strg+Z`. Bei E-Rechnungen stehen die Werte nur im Suchindex, die Datei bleibt unverändert | ✅ |
| Wiedervorlage je Dokument, Filter „fällig bis“ | ✅ Datum und optionale Notiz (#592), unabhängig vom Kalendereintrag für Fristen | ✅ |
| Standort des Papier-Originals | ✅ (#593): Feld „Original“, Suchfilter, für mehrere Dateien auf einmal | ✅ |
| PDF/A beim Ablegen | ❌ Textebene ja, PDF/A nur beim Umwandeln von Office-Dateien (Vorschlag #594) | ✅ über Ghostscript |
| E-Rechnungen (ZUGFeRD, XRechnung) erkennen und unverändert lassen | ✅ (#601, #606): PDFs mit eingebetteter Rechnung werden erkannt und nicht verändert, Absender, Datum, Beträge und IBAN kommen aus der Rechnung selbst, mit Cent-Abgleich; reine XRechnung-XML-Dateien (UBL und CII) bekommen eine lesbare Ansicht und werden nur umbenannt und verschoben | ◐ PDFs mit eingebetteter Rechnung bleiben seit 0.45.1 unverändert; eine reine XRechnung als XML-Datei verarbeitet ORDNA laut eigener Seite nicht |
| Mail-Postfach per IMAP abrufen | ◐ lokale Mails durchsuchen, Anhang in den Scan-Ordner (#327); IMAP: Vorschlag #595 | ✅ auch zeitgesteuert |
| Duplikate | ✅ Hinweis, Liste aller Doppelten, fast gleiche Scans | ✅ in eigenen Ordner „Duplikate“ |
| Prüfsumme je Datei | ✅ des Originals (#307, #531) | ✅ mit „Archiv prüfen“ auf leere, unlesbare, veränderte Dateien |
| Eingangsfilter („nicht archivieren“) | ❌ bewusst: der Mensch entscheidet je Kachel | ✅ Regeln, nichts wird gelöscht |
| Steuer- und Rechnungsübersicht | ✅ Steuerauswertung brutto/netto, CSV | ◐ Excel-Mappe je Dokumentart; ohne Excel nicht zu öffnen |
| Datensicherung | ◐ Programmdaten (Verlauf, Lernmodell, Einstellungen) als ZIP (#98) und Backup-Erinnerung (#14); die Dokumente liegen ohnehin in den eigenen (Cloud-)Ordnern | ✅ geplante Sicherung des Archivs auf ein anderes Laufwerk (0.53.0) |
| Hinweis „KI ohne Grafikkarte langsam“ | ✅ (#596): gelbes Band beim ersten Analysieren mit Wechsel zu einem anderen Anbieter | ✅ |
| Seiten bearbeiten, PDFs zusammenfügen, Rückgängig | ✅ | ❌ |

## 3. Was PDFSM übernehmen kann

Schon als Issue: #591 (ganzer Ordner, auf `main`), #592 (Wiedervorlage, seit v0.38.0), #593 (Standort, auf `main`),
#594 (PDF/A), #595 (IMAP), #596 (Hinweis ohne Grafikkarte, auf `main`), #597 (Kontoauszüge, auf `main`),
#601 und #606 (E-Rechnungen, auf `main`), #602 (ein Feld für alle, auf `main`).

Neu vorgeschlagen am 12.12.2026 (Abschnitt 4).

Bewusst **nicht** übernommen:
- **Feste Dokumentarten-Ordner und Ablegen ohne Rückfrage.** Widerspricht dem Kern von PDFSM (eigene Ordner,
  der Mensch bestätigt). #591 holt den Zeitgewinn, ohne die Kontrolle abzugeben.
- **Eingangsfilter-Regeln.** Regeln sind seit v0.26.0 bewusst entfernt (#125); wer ein Dokument nicht
  ablegen will, lässt die Kachel liegen oder löscht sie in den Papierkorb.
- **Excel-Mappe.** Die Steuerauswertung mit CSV deckt das ab und braucht kein Office.
- **Archivkopie neben dem Original.** PDFSM verschiebt bewusst; zwei Fassungen derselben Datei sind genau das,
  was die Liste der Doppelten aufräumt.
- **Französisch und Spanisch.** Eine Frage für Marketing und den CEO, keine Produktlücke.

## 4. Neue Vorschläge aus diesem Vergleich

- **#601** E-Rechnungen (ZUGFeRD, Factur-X, XRechnung) erkennen und beim Ablegen nicht verändern. Erster
  Schritt ist eine Prüfung, ob PDFSM die eingebettete Rechnung heute beschädigt (nicht geprüft).
  Seit 14.12.2026 auf `main`, zusammen mit dem ersten Teil von #606 (Angaben aus der Rechnung lesen);
  seit 15.12.2026 auch der zweite Teil (lesbare Ansicht für XRechnung-XML).
- **#602** Ein Feld für viele Dokumente auf einmal setzen (Steuerjahr, Kategorie, Schlagwort) aus der Suche
  oder der Mehrfachauswahl. Seit 14.12.2026 auf `main`; der Fehler bei E-Rechnungen (#613) ist behoben.

## 5. Beobachten

Bei neuen Versionen den Änderungsverlauf prüfen. Wichtig wird der
Übergang zu 1.0.0, weil ORDNA dann kostenpflichtig wird; dann steht „kostenlos und quelloffen“ als
Unterschied für PDFSM.
