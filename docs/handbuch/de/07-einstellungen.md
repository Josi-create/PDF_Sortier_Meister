# Einstellungen

**Extras › Einstellungen...** öffnet die Einstellungen. Sie haben sechs Reiter.

Über den Reitern steht das Feld **„Einstellung suchen …“** (auch `Strg+F`). Es durchsucht die
Überschriften und Beschriftungen aller Reiter; Groß- und Kleinschreibung und Umlaute spielen
keine Rolle. Ein Klick auf einen Treffer oder die Eingabetaste öffnet den Reiter, rollt zur
Gruppe und rahmt sie kurz ein.

Das Mausrad rollt die Seite. Ein Auswahl- oder Zahlenfeld folgt dem Mausrad nur, wenn du es
vorher angeklickt hast.

## KI-Assistent (LLM)

Anbieter, Modell und API-Schlüssel, die Einwilligung für Cloud-Anbieter und die Länge des
Textauszugs. Für den Chat lässt sich ein eigenes Modell wählen. Wechselst du den Anbieter, ist
wieder das Modell gewählt, das du bei diesem Anbieter zuletzt hattest, auch nach einem
Neustart. Mehr dazu im Kapitel [KI-Anbieter](06-ki.md).

## Persönliche Daten

Unter „Ihre Daten“ trägst du ein, wer du bist: Name, Initialen, Namensvarianten, Eigene Firma
und E-Mail-Adressen. So hält PDFSM dich nicht für den Korrespondenten eines Schreibens;
der Korrespondent ist immer die andere Seite (Firma, Behörde, Person).

- **Namensvarianten:** weitere Schreibweisen deines Namens, mit Komma getrennt, z. B.
  „M. Mustermann, Mustermann“.
- **Initialen:** zwei bis drei Großbuchstaben für den Platzhalter `{initialen}` in Dateinamen.
  Bleibt das Feld leer, leitet PDFSM sie aus dem Namen ab.

## Dateinamen

Hier legst du fest, nach welchem Muster die KI Dateinamen vorschlägt.

- **Vorlage:** fertige Muster zur Auswahl, z. B. „Rechnungen & Belege“ oder „Akten & Projekte“.
  Bleibt das Muster leer („Standard – KI entscheidet selbst“), entscheidet die KI selbst, wie
  sie den Namen aufbaut.
- **Bausteine:** das Muster als Zeile farbiger Bausteine. Einen Baustein ziehst du mit der Maus
  an eine andere Stelle, × entfernt ihn. Die Trennzeichen dazwischen bleiben beim Umsortieren
  stehen.
- **Muster:** dasselbe als Text, Platzhalter in geschweiften Klammern, dazwischen beliebige
  Trennzeichen, z. B. `{datum}_{kontakt}_{betreff}`. Ein Klick auf einen der farbigen Knöpfe
  darunter fügt den Baustein an der Stelle des Cursors ein, „+ Eigener Text“ ein festes Wort.
  Was ein Baustein bedeutet, zeigt der Tooltip seines Knopfs. `{datum}` ergibt überall
  `2024-03-12`, die kurze Form `20240312` heißt `{datum_kompakt}`.
- **Vorschau:** Beim Ändern des Musters siehst du sofort den Namen für die ausgewählte
  PDF. Fehlende Angaben werden angezeigt. Ohne Auswahl verwendet PDFSM Beispieldaten.
- **„Beim Ablegen in …“:** Steht „Ordnernummern“ oder „Ordnerpfad“ im Muster, zeigt eine zweite
  Zeile unter der Vorschau, wie die Datei nach dem Ablegen in einem Beispiel-Zielordner heißt.
  Diese Bausteine füllt PDFSM erst beim Ablegen; im Namensvorschlag davor fehlen sie noch.
- **„Muster speichern…“** nimmt ein eigenes Muster unter einem Namen in die Vorlagen auf.
- **Bausteine „Monat“ und „Konto“:** „Monat“ (`{monat}`) ergibt den Monat des Dokuments, z. B.
  `2026-11`, bei einem Kontoauszug den Monat, den er abdeckt. „Konto“ (`{konto}`) ergibt nur die
  letzten vier Ziffern der IBAN, Konto- oder Kartennummer, z. B. `1234`.
- **„Kontoauszüge so benennen: 2026-11_Musterbank_Konto-1234.pdf“:** Nach einer Neuinstallation
  an; wer PDFSM schon vorher benutzt hat, behält seine bisherige Einstellung. Mit Haken
  heißen Kontoauszüge und Kreditkartenabrechnungen, die PDFSM sicher als solche erkennt, nach
  Auszugsmonat, Absender und den letzten vier Ziffern von Konto oder Karte, unabhängig vom
  Muster oben. Quartals- und Jahresauszüge beginnen mit `2026-Q4` bzw. `2026`. Der Name steht
  dann ganz oben bei den Vorschlägen und gilt auch, wenn du mehrere Dateien auf einmal
  umbenennst oder ablegst. Findet PDFSM Monat oder Konto nicht sicher, bleibt es beim üblichen
  Namensvorschlag. Eine ganze IBAN oder Kartennummer steht nie im vorgeschlagenen Namen.
  Solange der Haken gesetzt ist, steht darunter die Zeile „Ausnahme Kontoauszüge: …“.
- **Bausteine „Ordnernummern“ und „Ordnerpfad“:** Sie nehmen beim Ablegen Teile des
  Zielordners in den Namen auf: „Ordnernummern“ (`{ordnernummern}`) die Nummernkette aus dem
  Ordnernamen, z. B. `069-03-05`, „Ordnerpfad“ (`{ordnerpfad}`) die Namen der Ordner auf dem Weg
  dorthin, mit Bindestrich verbunden. Das Muster allein entscheidet: Stehen sie darin, kommen
  sie beim Ablegen an ihre Stelle; sonst ändert das Ablegen nichts am Namen.
- **Baustein „Freier Name“:** (`{text}`) Hier formuliert die KI den Namen frei. Er lässt sich
  mit anderen Bausteinen kombinieren: `{datum}_{text}` ergibt vorne das Datum und dahinter den
  Namen der KI.

### Eine eigene Vorlage weitergeben

Wähle eine selbst gespeicherte Vorlage und **Austausch › Vorlage exportieren…**.
Speichere die JSON-Datei. Öffne sie am anderen Rechner unter **Einstellungen ›
Dateinamen › Austausch › Vorlage importieren…**. Prüfe das Muster in der Vorschau.
Bei gleichem Namen kannst du einen anderen wählen, die lokale Vorlage ersetzen oder
abbrechen. Ein bereits vorhandenes Muster wird kein zweites Mal hinzugefügt.

## Allgemein

- **Sprache / Language:** Automatisch (Sprache des Systems), Deutsch oder Englisch. Eine andere
  Sprache gilt nach dem Neustart des Programms.
- **Sprache der KI-Vorschläge:** In dieser Sprache schlägt die KI Dateiname, Kategorie und
  Zusammenfassung vor: „Wie die Oberfläche“, Deutsch oder English. Das gilt sofort für neue
  Vorschläge; schon berechnete bleiben, bis unter „Erweitert“ der Cache geleert wird. Deine
  Ordnernamen, Schlagwörter und Korrespondenten bleiben, wie sie sind.
- **Darstellung:** das Farbschema (Wie das System, Hell, Dunkel), die Höchstzahl der
  Ordnervorschläge, „Neue Ordner vorschlagen“, „Scan-Ordner beobachten (neue Dateien erscheinen
  von selbst)“, „Hinweis bei doppelten Dateien“ und „Fristen aus Dokumenten erkennen
  (Zahlungsziel, Einspruch)“ (siehe [Sortieren und Benennen](03-sortieren.md)).
- **Scannen:** Scanprogramm (mit „Durchsuchen…“ und „Vorschläge“), der Ordner „Neue Scans
  landen in:“ und ob nach „Jetzt scannen“ immer automatisch in diesen Ordner gewechselt wird.
- **PDF öffnen (Doppelklick auf ein Thumbnail):** integrierte Vorschau, Standardprogramm des
  Systems oder ein eigenes Programm.
- **Fotos entzerren (Rechtsklick auf ein Bild):** die Tonwerte beim Umwandeln fotografierter
  Dokumente.
- **Original nach dem Umwandeln und Trennen:** je Aktion „Jedes Mal fragen“, „In den Papierkorb
  verschieben“ oder „Behalten“.

Bei wenigen Ordnern kann die KI passende Themenordner vorschlagen. PDFSM legt sie erst
nach deiner Bestätigung an.

## Suche

Die Dokumentensuche: **Ordner und Laufwerke**, **Mails**, **Texterkennung (OCR)**,
**Cloud-Dateien und Grenzen**, **Hintergrundindexierung** (Zeit des täglichen Laufs),
**Browser-Oberfläche**, **Leistung** (Zahl der Arbeitsprozesse), **Gescannte PDFs verbessern**
(Textebene, Drehung, Schräglage), **Speicherort und Übernahme**, **Bedeutungssuche für den
Chat** und **KI-Assistenten (MCP)** mit dem Schalter „SQL-Abfragen auf der Suchdatenbank
erlauben (nur lesend)“.

## Erweitert

Selten gebrauchte Einstellungen. Die Gruppen sind anfangs eingeklappt; ein Klick auf eine
Überschrift klappt die Gruppe auf.

- **PDF-Analyse-Cache:** ob Analysen über das Programmende hinaus gespeichert und KI-Vorschläge
  im Hintergrund vorgeladen werden; „Cache leeren“.
- **Windows-Explorer-Integration** (nur Windows): der Eintrag „PDF Sortier Meister von hier
  öffnen“ im Rechtsklick-Menü des Explorers.
- **Zuordnungen zwischen Rechnern austauschen** überträgt Ordnernamen und gelernte
  Stichwörter per JSON. Nutze dafür einen vertrauenswürdigen Ordner.
  Siehe [Suche, Mails und Chat](05-suche-chat.md).

- **Updates:** beim Programmstart auf neue Versionen prüfen. Dabei wird nur die Versionsnummer
  abgerufen; heruntergeladen und installiert wird nichts von selbst.
- **Backup-Erinnerung:** nach wie vielen Tagen PDFSM fragt, ob ein Backup gemacht wurde (0 =
  aus).
- **Unterstützen** und **Debug / Zurücksetzen** („Gelernte Ordnervorschläge löschen“ lässt sich
  nicht rückgängig machen).

## Daten sichern

Unter **Extras** gibt es außerdem:

- **Daten sichern (ZIP)...**: speichert Einstellungen, Verlauf, Korrespondenten, Regeln,
  das lokale Lernmodell und den KI-Cache in einer ZIP-Datei.
- **Daten aus Sicherung wiederherstellen...**: eine solche ZIP-Datei beim nächsten Start einspielen.
- **Backup-Status prüfen**.

**Bewahre die ZIP-Datei geschützt auf.** Sie enthält auch deine gespeicherten API-Schlüssel.
Gib sie nicht weiter, wenn du nur ein Namensmuster teilen möchtest. Sichere deine Dokumente
gesondert. Auch der separate Index der Dokumentensuche (`suche.db`) ist im ZIP nicht enthalten.

Die Anwendungsdaten liegen standardmäßig in diesen Ordnern.

- Windows – `%APPDATA%\PDF_Sortier_Meister`
- macOS – `~/Library/Application Support/PDF_Sortier_Meister`
- Linux – `~/.local/share/PDF_Sortier_Meister` oder, wenn `XDG_DATA_HOME` gesetzt ist,
  `$XDG_DATA_HOME/PDF_Sortier_Meister`

Weiter: [Tastenkürzel](08-tastenkuerzel.md)
