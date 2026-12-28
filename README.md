# PDF Sortier Meister

*English: [README.en.md](README.en.md)*

**Gescannte PDFs sortieren, umbenennen und wiederfinden — auf dem eigenen PC (Windows, macOS & Linux), ohne Server, mit lokaler KI.**

Ordnung wie mit einem Dokumentenmanagement, aber Ihre Ordner bleiben Ihre Ordner.

**Ein Haus, viele Ordner.** Die integrierte [Dokumentensuche](docs/handbuch/de/05-suche-chat.md) findet eine Adresse in Rechnungen, Bescheiden und per OCR erfassten Scans. Über MCP kann ein KI-Assistent die Treffer nach Jahr und Thema ordnen und die Fundstellen nennen.

[![Release](https://img.shields.io/github/v/release/Josi-create/PDF_Sortier_Meister?label=Download&color=brightgreen)](https://github.com/Josi-create/PDF_Sortier_Meister/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/Josi-create/PDF_Sortier_Meister/total)](https://github.com/Josi-create/PDF_Sortier_Meister/releases)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?logo=windows)
![macOS](https://img.shields.io/badge/macOS-Apple%20Silicon%20%2B%20Intel-black?logo=apple)
![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![PyQt6](https://img.shields.io/badge/GUI-PyQt6-green.svg)
[![License](https://img.shields.io/badge/License-GPL--3.0-blue.svg)](LICENSE)
[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-%E2%98%95-FFDD00)](https://buymeacoffee.com/josicreate)

▶️ **[Kurzvideo: Was das Programm macht (45 Sekunden, YouTube)](https://youtube.com/shorts/ym5YqVzNk0Q)**

![Hauptfenster: PDF-Vorschau links, Vorschläge und Metadaten in der Mitte, Zielordner rechts](docs/screenshots/hauptfenster.png)

Der Scanner legt `scan_0042.pdf` ab — und dann? PDF Sortier Meister zeigt die Scans als
Vorschau, schlägt Zielordner und einen sprechenden Dateinamen vor, schreibt Kategorie,
Betrag und Steuerjahr als Metadaten **in die PDF selbst** und lernt aus jeder Entscheidung.
Die Dateien bleiben ganz normale PDFs in ganz normalen Ordnern (auch OneDrive) — kein
Datenbank-Silo, kein Docker, kein Server. Dazu kommt eine **Volltextsuche über den ganzen PC**:
PDFs samt Scans, Word- und Excel-Dateien, Markdown und Mails — auch für KI-Assistenten wie Claude.

> 🧪 **Beta — Tester gesucht!** Das Programm ist funktionsfähig und wird täglich benutzt,
> aber bisher nur von wenigen Leuten. Wenn du Belege scannst und Ordnung willst, probier es
> aus und sag mir, was nervt. Siehe [Beta-Tester werden](#-beta-tester-werden).

---

## ⚡ Installation

### Windows

1. **Herunterladen:** 👉 [`PDF_Sortier_Meister_Setup.exe`](https://github.com/Josi-create/PDF_Sortier_Meister/releases/latest/download/PDF_Sortier_Meister_Setup.exe) — dieser Link zeigt immer auf die **neueste Version**
2. **Doppelklick** auf die Setup-Datei. Windows zeigt dann eine Warnung, siehe Kasten. Danach: Weiter → Fertig
3. Beim ersten Start führt der Einrichtungs-Assistent durch Scan-Ordner, Zielordner und (optional) KI-Anbieter.

> [!IMPORTANT]
> **Windows warnt beim Start der Setup-Datei. Das ist bei diesem Programm zu erwarten.**
> Es erscheint ein blaues Fenster **„Der Computer wurde durch Windows geschützt“** (SmartScreen,
> „Unbekannter Herausgeber“). So geht es weiter:
>
> 1. auf **„Weitere Informationen“** klicken,
> 2. dann auf **„Trotzdem ausführen“**.
>
> Der Grund: Das Programm ist noch nicht signiert
> (siehe [Issue #163](https://github.com/Josi-create/PDF_Sortier_Meister/issues/163)). Windows kennt
> deshalb den Herausgeber nicht. Der Quellcode ist hier öffentlich einsehbar.

Texterkennung (OCR, Tesseract) ist **enthalten** — Scans ohne Textebene funktionieren ohne weitere Installation.

**Update:** Neue Version einfach über die alte drüberinstallieren (gleicher Link oben) — Einstellungen und
Lerndaten bleiben dabei erhalten, Reste der Vorversion werden automatisch aufgeräumt.

**Deinstallation:** Wie gewohnt über *Windows-Einstellungen → Apps* (bzw. *Apps & Features*). Einstellungen und
Lerndaten bleiben dabei absichtlich erhalten (praktisch bei Neuinstallation); wer alles restlos entfernen
möchte, löscht danach noch den Ordner `%APPDATA%\PDF_Sortier_Meister`.

> 📦 **Lieber ohne Installation?** Auf der [Release-Seite](https://github.com/Josi-create/PDF_Sortier_Meister/releases/latest)
> liegt auch ein portables ZIP: entpacken, `PDF_Sortier_Meister.exe` starten.

### macOS

1. **Herunterladen** (je nach Chip, siehe * → Über diesen Mac*):
   - Apple Silicon (M1–M4): 👉 [`PDF_Sortier_Meister-macos-arm64.dmg`](https://github.com/Josi-create/PDF_Sortier_Meister/releases/latest/download/PDF_Sortier_Meister-macos-arm64.dmg)
   - Intel: 👉 [`PDF_Sortier_Meister-macos-x86_64.dmg`](https://github.com/Josi-create/PDF_Sortier_Meister/releases/latest/download/PDF_Sortier_Meister-macos-x86_64.dmg)
2. DMG öffnen, **„PDF Sortier Meister" auf „Applications" ziehen**, fertig.
3. Beim ersten Start führt der Einrichtungs-Assistent durch Scan-Ordner, Zielordner und (optional) KI-Anbieter.

Texterkennung (OCR, Tesseract) ist auch hier **enthalten**. Einstellungen und Lerndaten liegen unter
`~/Library/Application Support/PDF_Sortier_Meister`.

---

## Was das Programm kann

### Sortieren wie im Explorer, nur mit Vorschlägen
- **Scan-Ordner als Dateimanager**: Ordner-Kacheln, Breadcrumb, `Alt+↑`, Doppelklick in Unterordner,
  Kachelgröße Klein / Mittel / Groß wie im Explorer (kleine Kacheln zeigen beim Überfahren die große Vorschau)
- **Zielordner-Vorschläge** aus dem PDF-Inhalt, lernend (TF-IDF, lokal, offline) — grün hervorgehoben.
  Erkennt das Jahr im Dokument, wird z. B. neben `Steuer 2025/Belege` auch `Steuer 2026/Belege` angeboten
- **Ein Klick** auf den Zielordner verschiebt, benennt um und speichert die Metadaten in einem Rutsch;
  **„Nur verschieben“**-Schalter, wenn der Dateiname bleiben soll
- **Drag & Drop**, Mehrfachauswahl (Shift/Ctrl+Klick), **Rückgängig** (`Ctrl+Z`), Kopie in mehrere Ordner
- **Explorer-Kontextmenü**: Rechtsklick auf einen Ordner oder eine PDF → „PDF Sortier Meister von hier öffnen“
- **„Jetzt scannen“** in der Werkzeugleiste startet das Scanprogramm, das unter *Einstellungen → Allgemein →
  Scannen* hinterlegt ist. Gescannt wird dort; der neue Scan erscheint danach von selbst als Kachel.
  Womit scannen? Unsere Empfehlung ist [VueScan](https://www.hamrick.com/) (kostenpflichtig, Windows und macOS);
  jedes andere Scanprogramm, das PDFs in einen Ordner speichert, geht genauso.

### Umbenennen mit Verstand
- Vorschläge aus erkanntem **Datum** (12.03.2026, „März 2026“, ISO), **Kategorie** (Rechnung, Vertrag,
  Versicherung, Bank, Gehalt, Steuer …), **Absender** und den eigenen bisherigen Umbenennungen
- Eigenes **Dateinamen-Muster** mit Platzhaltern (`{datum}_{kontakt}_{betreff}`) und Live-Vorschau vorgeben, das die KI ausfüllt (`F2` öffnet den Dialog)
- **PDF trennen**: alle Seiten einzeln oder einen Seitenbereich extrahieren
- **KI-unterstütztes Trennen**: Scan-Stapel an den Dokumentgrenzen in einzelne Schriftstücke zerlegen, mit Namensvorschlag je Dokument und Vorschau zum Anpassen
- **PDFs stapeln** wie in PaperPort: eine PDF auf eine andere ziehen legt sie davor, wie ein Blatt Papier auf den Stapel: die gezogene PDF wird Seite 1, die Ziel-PDF behält Namen und Ort (`Ctrl+Z` macht es rückgängig)

### Metadaten in der PDF, nicht in einer Datenbank
- Kategorie, Korrespondent, Betrag (netto/brutto), MwSt, IBAN, Steuerjahr, Zusammenfassung werden als
  **XMP-Metadaten in die PDF geschrieben** — ISO-Standard, bleiben beim Kopieren/Umziehen erhalten
- Zusätzlich landen die Metadaten im lokalen **Suchindex** (siehe [Dokumentensuche](#dokumentensuche-über-den-ganzen-pc))
- **Suche** (`Ctrl+F`) mit Filtern: Steuerjahr, Kategorie, Korrespondent, Datums- und Betragsbereich
- **Steuerauswertung**: Jahressummen nach Kategorie (brutto/netto/absetzbar) mit **CSV-Export**

### Korrespondenten
- **Korrespondenten-Verwaltung** (Absender mit Aliasen, Kategorie, Farbe) — Klick filtert die PDF-Liste

### KI — optional, lokal oder Cloud
- Ohne KI: alles oben funktioniert mit dem lokalen Klassifikator
- Mit KI: bessere Ordner- und Namensvorschläge, automatische Metadaten-Extraktion und ein
  **Chat über die eigenen Dokumente** (*„Was habe ich 2025 für Strom gezahlt?“* — mit klickbaren Quellen).
  Modelle mit Werkzeugaufrufen (gpt-oss, Qwen3, Gemma, Claude, OpenAI, OpenRouter) **suchen und lesen
  selbst** in der Sammlung, zeigen ihre Arbeitsschritte und können auf Wunsch lesend SQL auf der
  Suchdatenbank ausführen; für den Chat lässt sich ein anderes Modell wählen als für die Sortierung
- Anbieter: **Ollama** (lokal, kein API-Key, startet bei Bedarf automatisch), **Ollama Cloud**
  (dieselben Modelle auf ollama.com — für PCs ohne Grafikkarte), **OpenRouter**, **Anthropic Claude**,
  **OpenAI**, **Poe**
  - Läuft Ollama noch nicht, startet das Programm die Ollama-App (Windows, macOS), sonst
    `ollama serve`. Wer den Modellordner in den Einstellungen der Ollama-App verlegt hat, setzt
    zusätzlich die Umgebungsvariable `OLLAMA_MODELS` auf diesen Ordner; sonst sieht ein direkt
    gestartetes `ollama serve` nur die Modelle im Standardordner.
- Der Einrichtungs-Assistent **prüft die Grafikkarte** und empfiehlt danach: ein passendes lokales
  Modell (je nach Grafikspeicher gemma4:e2b, gemma4:12b oder gpt-oss:20b) — oder, ohne dedizierte Grafikkarte, Ollama Cloud.
  Er erkennt eine vorhandene Ollama-Installation, zeigt die installierten Modelle und lädt das
  empfohlene Modell per Klick herunter (kein Terminal nötig)
- Was das Programm aus deinen Ablagen gelernt hat, nutzt es weiter; die KI kommt dazu. Ist eine KI
  eingerichtet, fragt das Programm sie im Hintergrund zu jeder PDF im geöffneten Ordner, damit die
  Vorschläge beim Anklicken schon da sind. Abschalten: *Einstellungen → Erweitert →
  PDF-Analyse-Cache*, „LLM-Vorschläge im Hintergrund vorladen (Pre-Caching)“

### Dokumentensuche über den ganzen PC
- **Volltextsuche** über PDFs (auch gescannte: die Texterkennung liest im Hintergrund alle Seiten),
  Word, Excel und OpenDocument (`doc`, `docx`, `xls`, `xlsx`, `odt`), Markdown und Mails (Thunderbird,
  auf dem Mac auch Apple Mail, dazu `.eml`- und `.msg`-Dateien, z. B. aus Outlook gespeichert) — in den Ordnern und Laufwerken, die du auswählst. Einschalten im
  Einrichtungs-Assistenten oder unter *Einstellungen → Suche*; standardmäßig aus
- Reiter **„Suche“** neben dem Reiter „Sortieren“ (`Ctrl+Shift+F`): Treffer mit hervorgehobener Fundstelle und
  Seite, Vorschau springt auf die Trefferseite; Filter nach Typ, Ordner, Zeitraum und den PDFSM-Metadaten
  (Steuerjahr, Kategorie, Korrespondent, Betrag). Suchsyntax: `Rechnung Telekom` (alle Wörter),
  `"genaue Wortfolge"`, `Rechnung*`, `Strom ODER Gas`, `Rechnung NICHT Mahnung`; Umlaute sind egal
- Der **Chat** über die eigenen Dokumente sucht im selben Index und zitiert mit Seitenangabe. Er sitzt
  als Reiter neben „PDFs“ in der linken Spalte des Reiters „Sortieren“; die gewählte PDF ist sein Bezug: Vertrags-,
  Zähler- und Kundennummern aus dem Dokument holen die verknüpften Unterlagen (Abrechnung, Vertrag,
  Mails) in den Kontext. Belegt eine Antwort einen Zielordner, verschiebt „Nach … verschieben“ die PDF
  mit einem Klick dorthin; dieselben Verknüpfungen stehen auch ohne Chat als Sortiervorschlag oben
- **Einmal täglich im Hintergrund**, sobald der Rechner nicht benutzt wird. War er zur eingestellten Zeit
  aus, wird der Lauf nach dem Einschalten nachgeholt — erst im Leerlauf, nicht direkt nach dem Start. Bei
  Benutzung hält der Lauf an und setzt später fort. Neue Scans liest „Jetzt indizieren“ sofort ein
- **Jede Seite wird nur einmal erkannt**, auch wenn die Datei später verschoben, umbenannt oder mit neuen
  Metadaten gespeichert wird
- **Textebene für neue Scans** (abschaltbar): Gescannte PDFs ohne Text im Scan-Eingang bekommen den
  erkannten Text als unsichtbare Ebene — dann finden auch der Explorer, Acrobat und andere Programme den
  Text. Das Scanbild bleibt unverändert, vorher wird eine Sicherungskopie angelegt, jede Änderung ist
  protokolliert und lässt sich rückgängig machen (`pdfsm-dienst textebene rueckgaengig <Nr>`)
- **Gedrehte Scans richtig herum** (abschaltbar): Steht eine Seite auf dem Kopf oder liegt sie quer, liest
  die Texterkennung sie in allen vier Lagen und nimmt die beste. Neue Scans werden so herum gespeichert;
  geändert wird nur die Drehangabe, mit Sicherungskopie und Protokoll wie bei der Textebene
- **Schief gescannte Seiten gerade** (abschaltbar): Ist ein Blatt schief eingezogen, misst PDFSM den Winkel
  und dreht den Seiteninhalt gerade, bei neuen Scans von selbst, sonst per Rechtsklick › Drehen ›
  „Gerade ausrichten“. Das Scanbild wird nicht neu berechnet, eine vorhandene Textebene dreht mit
- **Browser-Oberfläche** (optional): dieselbe Suche unter `http://localhost:18425`, nur auf diesem Rechner
  erreichbar; startet auf Wunsch bei der Anmeldung
- **KI-Assistenten** (MCP): Claude Code, Claude Desktop und andere MCP-fähige Programme durchsuchen den
  Index direkt — siehe [Dokumentensuche für KI-Assistenten](#dokumentensuche-für-ki-assistenten-mcp)
- Wer bisher das eigenständige *PDFsuche* benutzt hat: Der Assistent erkennt es und übernimmt Einstellungen
  und Datenbank samt aller OCR-Ergebnisse, ohne neu zu indizieren

#### Dokumentensuche für KI-Assistenten (MCP)

Neben dem Programm liegt `pdfsm-dienst` (Windows: `pdfsm-dienst.exe` im Installationsordner,
standardmäßig `%LOCALAPPDATA%\Programs\PDF Sortier Meister`; macOS:
`/Applications/PDF Sortier Meister.app/Contents/MacOS/pdfsm-dienst`). Als MCP-Server gibt er dem
Assistenten dieselben Werkzeuge wie dem Chat im Programm:

| Werkzeug | Was es tut |
|---|---|
| `suche` | Volltextsuche mit Filtern (Typ – auch „excel“, „word“, „e-mail“ –, Ordner, Zeitraum, Steuerjahr, Kategorie, Korrespondent); Treffer mit Index-ID |
| `dokument_lesen` | Volltext eines Treffers, auch seitenweise; im Kopf steht die eigene Notiz zum Dokument |
| `index_status` | Stand des Index (Dokumente, OCR-Fortschritt, letzter Lauf) |
| `ordner_vorschlag` | In welchen Ordner gehört ein Dokument? Ähnliche, schon einsortierte Dokumente mit Ordner und Jahr, Zielordner, und ob es noch unsortiert im Scan-Eingang liegt |
| `korrespondent_info` | Was PDFSM über einen Absender gelernt hat: Schreibweisen, Kategorie, MwSt-Satz, Währung |
| `sql_abfrage` | nur wenn „SQL-Abfragen auf der Suchdatenbank erlauben“ an ist (Einstellungen › Suche › KI-Assistenten oder › Chat, derselbe Schalter): lesende SQL-Auswertungen auf der Suchdatenbank (Summen, Zählungen), mit Zeitlimit |

Alle Werkzeuge sind als *nur lesend* gekennzeichnet; keines verschiebt, benennt um oder ändert etwas.
Eine Notiz, die Sie einem Dokument im Programm gegeben haben, wird mit durchsucht: `suche` zeigt sie
gekürzt beim Treffer und sagt dazu, wenn der Suchbegriff nur in der Notiz steht.
Eine typische Frage an Claude Desktop: „In welchen Ordner gehört die Stadtwerke-Rechnung im
Scan-Eingang?“ – der Assistent sucht sie, ruft `ordner_vorschlag` auf und begründet seine Antwort.

**Einrichten über die Einstellungen** (empfohlen): Einstellungen › Suche › „KI-Assistenten (MCP)“
zeigt den Pfad des Dienstes, die Werkzeuge und den Schalter für SQL-Abfragen, und je Assistent, ob er
installiert und eingerichtet ist:

- **Claude Code**: „Einrichten“ führt nach einer Rückfrage `claude mcp add pdfsuche --scope user …`
  aus (für alle Projekte); zeigt ein vorhandener Eintrag auf ein anderes Programm, heißt der Knopf
  „Neu einrichten“ und ersetzt ihn.
- **Claude Desktop**: „In Konfiguration eintragen“ schreibt nach einer Rückfrage den Eintrag
  `pdfsuche` in `claude_desktop_config.json`. Andere Einträge bleiben erhalten, vorher entsteht eine
  Sicherungskopie (`claude_desktop_config.json.bak-JJJJMMTT-HHMMSS`). Gefunden wird die Datei an allen
  bekannten Orten: macOS `~/Library/Application Support/Claude/`, Windows bei der Store-Fassung
  `%LOCALAPPDATA%\Claude-Data\claude_…\` (ältere Store-Fassungen im Paketordner), sonst
  `%APPDATA%\Claude\`. „Eintrag kopieren“ legt das JSON in die Zwischenablage, zum Einfügen von Hand.

Danach den Assistenten neu starten. Von Hand geht es so – für **Claude Code**:

```bash
claude mcp add pdfsuche --scope user -- "<Installationsordner>\pdfsm-dienst.exe" mcp
```

Für **Claude Desktop** in `claude_desktop_config.json` unter `mcpServers`:

```json
"pdfsuche": { "command": "<Installationsordner>\\pdfsm-dienst.exe", "args": ["mcp"] }
```

Der Server liest den Index und – für Ordnervorschlag und Korrespondenten – die Lernhistorie von PDFSM,
beides nur lesend; er läuft, solange der Assistent ihn braucht. Zielordner, Scan-Eingang und den Schalter
für SQL-Abfragen liest er beim Start aus den Einstellungen (nach einer Änderung den Assistenten neu
starten). Weitere Befehle für die
Kommandozeile: `pdfsm-dienst suche "Abfrage"`, `lesen`, `status`, `index`, `web`, `zeitplan --status`
(`pdfsm-dienst --help`). Aufbau der Datenbank für eigene Auswertungen:
[docs/SUCHE_SCHEMA.md](docs/SUCHE_SCHEMA.md).


---

## 🔒 Datenschutz

Das ist ein Desktop-Programm. Ohne konfigurierten Cloud-Anbieter verlässt **nichts** den Rechner.

| Einstellung | Was den Rechner verlässt |
|---|---|
| Kein KI-Anbieter (Standard) | nichts |
| **Ollama** (lokal) | nichts — das Modell läuft auf deinem PC |
| Cloud-Anbieter (Ollama Cloud, OpenRouter, Claude, OpenAI, Poe) | Inhalte deiner Dokumente und weitere Angaben (Liste unter der Tabelle) — *nur* nach ausdrücklicher Einwilligung in den Einstellungen; die PDF-Datei selbst wird nie hochgeladen |
| Dokumentensuche, Browser-Oberfläche | nichts — Index und Oberfläche bleiben auf dem Rechner (`localhost`) |
| KI-Assistent per MCP (z. B. Claude) | was der Assistent über die Werkzeuge abfragt (Treffer, gelesener Text, Ordnervorschläge mit Dateinamen ähnlicher Dokumente, Angaben zu Korrespondenten), geht an dessen Anbieter — so, wie du es selbst einrichtest |
| SQL-Abfragen per MCP (nur wenn „SQL-Abfragen auf der Suchdatenbank erlauben“ an ist) | zusätzlich die Ergebnisse der Abfragen, die der Assistent stellt — bis zu 200 Zeilen aus der Suchdatenbank (Pfade, Metadaten, Text) |

Was ein Cloud-Anbieter bekommt, hängt davon ab, was du nutzt:

- **Vorschläge für Name, Ordner und Metadaten:** ein **Textauszug** der PDF (einstellbar 500–5000
  Zeichen, Standard 1500), Datei- und Ordnernamen, auch von ähnlichen Dokumenten, Namen von
  Korrespondenten, deine Schlagwörter, bekannte Wohnungen mit Zähler- oder Vertragsnummer sowie Name,
  Namensvarianten, Firma und E-Mail-Adressen aus „Persönliche Daten“. Ab Werk lädt das Programm die
  Vorschläge für alle PDFs im geöffneten Ordner von selbst vor (abschaltbar).
- **Extras → Ordner zum Suchindex hinzufügen...** Für „KI-Metadaten generieren“ gehen die
  unter „Vorschläge“ genannten Angaben für jede PDF mit lesbarem Text an den Anbieter.
  Unterordner sind standardmäßig eingeschlossen. Bei Cloud-Anbietern ist die Option für
  KI-Metadaten aus. Schaltest du sie ein, fragt PDFSM vor dem Start nach und nennt die
  PDF-Anzahl, den Anbieter und mögliche Kosten. Ohne KI-Metadaten läuft der Suchindex lokal.
- **Chat:** deine Fragen, die letzten Nachrichten des Gesprächs, Suchtreffer mit Namen, Ablageort und
  Angaben wie Absender oder Betrag sowie der Text der Dokumente, die der Chat dazu liest — auch
  deutlich längere Texte als oben und auch aus Office-Dateien und Mails im Suchindex.
- **KI-unterstütztes Trennen:** Textauszüge der Seiten.
- **Handschrift mit KI entziffern:** Bilder der Seiten (höchstens zehn), nur nach Rückfrage.

Alle Daten (Konfiguration, Lernhistorie, Suchindex, Logs) liegen unter `%APPDATA%\PDF_Sortier_Meister\`.
Es gibt keine Telemetrie und keinen Auto-Update-Mechanismus.

Die Dokumentensuche **liest** deine Dateien nur. Einzige Ausnahmen sind die abschaltbare Textebene sowie
das abschaltbare Drehen und Geraderichten für neue Scans (siehe oben): Sie schreiben den erkannten Text
unsichtbar in die PDF bzw. drehen falsch herum oder schief gescannte Seiten, jeweils mit Sicherungskopie.

---

## 🧪 Beta-Tester werden

Ich suche Leute, die das Programm mit *ihren* Scans ausprobieren — Privathaushalt, Selbstständige,
Buchhaltung, Steuerbüro. Du brauchst keine Technikkenntnisse.

**So geht's:**
1. ZIP herunterladen, entpacken, starten (siehe oben)
2. **Mit Kopien testen.** Das Programm verschiebt und benennt Dateien wirklich um. `Ctrl+Z` macht das
   rückgängig, aber für den Anfang: Kopiere einen Ordner mit Scans und arbeite darauf.
3. Ein paar Tage normal damit arbeiten
4. Rückmeldung geben — alles ist willkommen: Abstürze, „das habe ich nicht verstanden“, „das fehlt mir“

**Rückmeldung:**
- 🐛 [Fehler melden](https://github.com/Josi-create/PDF_Sortier_Meister/issues/new?template=bug_report.yml)
- 💡 [Wunsch / Idee](https://github.com/Josi-create/PDF_Sortier_Meister/issues/new?template=feature_request.yml)
- Bei Fehlern hilft die Log-Datei enorm: `%APPDATA%\PDF_Sortier_Meister\logs\pdf_sortier_meister.log`
  (im Explorer die Adresszeile einfügen). Die Datei enthält Dateinamen, aber keine Dokumentinhalte oder API-Keys.

---

## ☕ Unterstützen

PDF Sortier Meister ist freie Software und entsteht in meiner Freizeit — ohne Werbung, ohne Abo, ohne Telemetrie.
Wenn dir das Programm Arbeit abnimmt, freue ich mich über einen Kaffee:

👉 **[buymeacoffee.com/josicreate](https://buymeacoffee.com/josicreate)**

Davon bezahle ich zum Beispiel das Apple-Entwicklerkonto für die Mac-Version. Schreib gern dazu, dass der Kaffee
für den PDF Sortier Meister ist — das zeigt mir, wo sich die Arbeit lohnt. Genauso wertvoll: ein
[Fehlerbericht](https://github.com/Josi-create/PDF_Sortier_Meister/issues/new?template=bug_report.yml), eine Idee
oder ein ⭐ für das Repository.

---

## Aus dem Quellcode starten (Entwickler)

```bash
git clone https://github.com/Josi-create/PDF_Sortier_Meister.git
cd PDF_Sortier_Meister
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

- Python 3.10+, Windows 10/11 oder macOS (unter macOS: `source venv/bin/activate` statt `venv\Scripts\activate`)
- Bestehende Installation aktualisieren: `pip install -r requirements.txt`. War vorher PyQt6 < 6.12 installiert,
  danach einmal `pip install --force-reinstall --no-deps PyQt6-Pdf PyQt6-Pdf-Qt6` — pip entfernt beim Upgrade
  mit der alten PyQt6-Version die Dateien, die das neue Paket `PyQt6-Pdf` gerade installiert hat
  (Symptom: `ModuleNotFoundError: No module named 'PyQt6.QtPdf'` beim Start)
- OCR im Quellcode-Betrieb: Tesseract installieren — Windows: `winget install UB-Mannheim.TesseractOCR`,
  macOS: `brew install tesseract tesseract-lang` — die App findet es in den Standardordnern;
  in den Builds ist es gebündelt
- Tests: `python -m pytest tests -q` (1300+ Tests, pytest-qt); laufen per GitHub Actions auf Windows und macOS
- Dokumentensuche ohne Oberfläche: `python -m src.search.dienst --help` (dasselbe wie `pdfsm-dienst` im Build);
  die Browser-Oberfläche braucht `pip install flask waitress`
- Windows-Build: `build.bat` — PyInstaller (`pdf_sortier_meister.spec`), kopiert Tesseract nach `vendor/`
  und baut mit Inno Setup 6 den Installer (`scripts/build_installer.py`)
- macOS-Build: `./build.sh` — gleicher PyInstaller-Spec, bündelt Tesseract (`scripts/prepare_tesseract_mac.py`,
  benötigt Homebrew-Tesseract + Xcode Command Line Tools) und erzeugt `.app` + DMG. Mit gesetzten
  Umgebungsvariablen `MACOS_CODESIGN_IDENTITY` bzw. `APPLE_ID`/`APPLE_TEAM_ID`/`APPLE_APP_SPECIFIC_PASSWORD`
  wird signiert und notarisiert (in CI kommen diese aus den Repo-Secrets, siehe `.github/workflows/release.yml`)
- Release-Builds: ein Tag-Push (`vX.Y.Z`) baut per GitHub Actions alle Assets (Setup.exe, win64-Zip,
  zwei DMGs) und legt ein Draft-Release an

Architektur und Entscheidungen: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) ·
Dokumentensuche: [docs/SUCHE_ARCHITEKTUR.md](docs/SUCHE_ARCHITEKTUR.md), [docs/SUCHE_SCHEMA.md](docs/SUCHE_SCHEMA.md) ·
Versionshistorie: [CHANGELOG.md](CHANGELOG.md) ·
Release-Ablauf: [docs/RELEASE_CHECKLISTE.md](docs/RELEASE_CHECKLISTE.md) ·
Offene Vorhaben: [Issues](https://github.com/Josi-create/PDF_Sortier_Meister/issues)

---

## Abgrenzung zu paperless-ngx

paperless-ngx ist ein Server-System mit eigener Dokumentenablage; PDF Sortier Meister ist ein
Desktop-Werkzeug, das **deine bestehende Ordnerstruktur** beibehält und die Metadaten in die PDFs
selbst schreibt. Beides lässt sich kombinieren (erst hier sortieren, dann in paperless importieren);
paperless übernimmt dabei Datum und Titel aus dem **Dateinamen**, die eingebetteten XMP-Metadaten
liest es nicht aus. Was PDFSM gegenüber paperless-ngx (v3.1, mit eigener KI) noch fehlt und was
nicht: [Vergleich paperless-ngx.md](Vergleich%20paperless-ngx.md) (Stand 09/2026).

Bekannte Grenzen: Löschen fragt nach, ist danach aber endgültig (kein Papierkorb); die sofortige OCR
beim Anklicken eines Scans liest die ersten fünf Seiten (die übrigen erkennt der Hintergrundlauf der
Dokumentensuche); der Chat gibt der KI zum Start je Dokument höchstens 5.000 Zeichen mit — mehr liest
das Modell bei Bedarf selbst mit „dokument_lesen“ nach.

---

## Technologien

| Bibliothek | Zweck |
|---|---|
| PyQt6 | Desktop-GUI |
| PyQt6-Pdf | Integrierte PDF-Vorschau (QtPdf; seit PyQt6 6.12 eigenes Paket) |
| PyMuPDF | PDF-Rendering, Textextraktion |
| pikepdf | XMP-Metadaten in PDFs schreiben |
| pytesseract / Tesseract | OCR für Scans ohne Textebene (Deutsch und Englisch; im Hintergrund alle Seiten) |
| scikit-learn | TF-IDF-Klassifikator (lokal, lernend) |
| SQLAlchemy + SQLite | Lernhistorie, Korrespondenten |
| SQLite FTS5 | Suchindex der Dokumentensuche (Volltext je Seite, OCR-Cache, Metadaten) |
| extract-msg, olefile, xlrd | Dokumentensuche: Outlook-Mails (.msg), Word 97–2003 (.doc), Excel 97–2003 (.xls) |
| mcp | MCP-Server der Dokumentensuche für KI-Assistenten (z. B. Claude) |
| Flask + waitress (optional) | Browser-Oberfläche der Dokumentensuche |
| anthropic / openai (optional) | Cloud-KI-Anbieter |

---

## Lizenz

**GPL-3.0-or-later** — siehe [LICENSE](LICENSE). Freie Software: nutzen, weitergeben, verändern.

> Warum GPL? Zwei Kernbibliotheken sind Copyleft — **PyQt6** (GPLv3) und **PyMuPDF** (AGPLv3).
> Ein daraus gebautes Programm muss dieselbe Freiheit weitergeben.

| Bibliothek | Lizenz |
|---|---|
| PyQt6, PyQt6-Pdf | GPL v3 / kommerziell (Riverbank) |
| PyMuPDF | AGPL v3 / kommerziell (Artifex) |
| pikepdf | MPL-2.0 |
| scikit-learn, SQLAlchemy, numpy, python-dateutil, watchdog | BSD / permissiv |
| pytesseract | Apache-2.0 |
| saxonche (SaxonC-HE, Saxonica) | MPL-2.0 |
| KoSIT XRechnung-Visualisierung (XSLT-Dateien, mitgeliefert unter `src/core/kosit_visualisierung`) | Apache-2.0 |
| extract-msg | GPL v3 |
| olefile, xlrd, Flask | BSD |
| mcp | MIT |
| waitress (optional) | ZPL 2.1 |
| anthropic, openai (optional) | MIT / Apache-2.0 |

---

*Entwickelt mit Unterstützung von Claude Code*
