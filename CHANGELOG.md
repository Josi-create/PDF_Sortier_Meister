# Changelog

Alle nennenswerten Aenderungen an diesem Projekt werden in dieser Datei dokumentiert.

Das Format orientiert sich an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/),
und dieses Projekt folgt [Semantic Versioning](https://semver.org/lang/de/).

## [Unreleased]

## [0.38.0] - 2026-12-28

### Neu

- #700 Netzordner direkt zur Suche hinzufügen und gelernte Ordnernamen mit Stichwörtern zwischen Rechnern austauschen.
- #421 Linux richtet tägliche Indexläufe und den optionalen Webstart über systemd im Benutzerkonto ein.
- #724 Auch ohne bisherige Schlagwörter bietet das Feld lokale Themen zur Auswahl an. Erst ein Klick ergänzt die Eingabe.
- #721 Das Kontextmenü der Chat-Vorschau öffnet die angezeigte PDF in Sortieren.
- #720 Pfeil hoch holt die letzte Frage in das leere Eingabefeld zurück.
- #719 Im Chat lassen sich markierte PDF-Quellen gemeinsam über die Stapelablage verschieben.
- #672: Unter jeder Chatantwort stehen Dauer, KI-Aufrufe und die Zahl der Dokumente mit Textauszügen. „Details“ zeigt die Zeiten für Suche, Werkzeuge und KI sowie Wiederholungen und Rückfälle.
- Vier Symbole in der Werkzeugleiste drehen die Auswahl nach links oder rechts, wandeln Dateien in PDFs um oder entzerren Fotos vor dem Umwandeln (#668).
- PDFs in der Vorschau mit Strg+P (Mac Cmd+P) oder per Rechtsklick drucken. Auch mehrere markierte Dateien lassen sich über das Kachelmenü drucken. Andere Formate werden nach Rückfrage an das System übergeben (#667).
- Unter Bearbeiten zeigt der Papierkorb-Verlauf, welche Dateien PDFSM wann und aus welchem Ordner entfernt hat. Sie können 1 bis 365 Tage oder alle Einträge anzeigen. Bei fehlender Systemauskunft bleibt der Status unbekannt (#694).
- In der Suche lassen sich markierte Dateien oder alle Treffer gemeinsam in einen Ordner verschieben. Die Bestätigung zeigt Anzahl und Ziel. Bei belegten Namen und gesperrten Dateien zeigt der Bericht, was noch aussteht (#695).
- Im Scaneingang können Sie nach Korrespondent oder Kategorie in beiden Richtungen sortieren. Dokumente ohne Zuordnung stehen am Ende. Die Auswahl bleibt erhalten (#698).
- Markierte PDFs per Rechtsklick umbenennen und in ihre jeweiligen vorgeschlagenen Ordner legen. Die Vorschau zeigt Konflikte und Dubletten. Unsichere Ziele müssen Sie einzeln bestätigen (#697).
- #700: Unter Einstellungen → Dateinamen → Austausch lässt sich eine gespeicherte Vorlage als JSON teilen. Die Vorschau zeigt das Muster vor der Übernahme. Bei Namenskonflikten kann man umbenennen, ersetzen oder abbrechen.
- #600: Unter „Bearbeiten → Verzeichnis umbenennen“ die PDF-Namen eines Ordners in einer Tabelle prüfen, Kategorie und Korrespondent auswählen oder Namen direkt korrigieren. Strg+Z macht die Umbenennungen gemeinsam rückgängig. Das Detailfeld für Korrespondenten bietet bekannte Namen zur Auswahl.
- Wiedervorlage am Dokument mit Datum und optionaler Notiz. Die Suche findet alle bis zu einem gewählten Tag fälligen Dokumente. Beim Start weist die Statusleiste auf fällige Wiedervorlagen im aktiven Suchindex hin (#592).

### Geändert

- #631 README und Handbuch zeigen die ordnerübergreifende Suche mit einem geprüften MCP-Beispiel.
- #723 Die drei Metadatenaktionen stehen neben den Feldern, bei wenig Breite darunter. Die Vorschau erhält mehr Platz.
- #421 Ohne unterstützten Zeitplan verweist die Suche auf den manuellen Indexlauf.
- #718 Die Ersteinrichtung fragt vor Cloud-Nutzung ausdrücklich nach der Einwilligung.
- #671: In den Sucheinstellungen finden Sie den gemeinsamen Einrichtungs-Prompt für ChatGPT und andere KI-Assistenten direkt oben im Abschnitt „KI-Assistenten (MCP)“.
- Nach dem Verschieben stimmen Dateizahl im Kopf und PDF-Zahl in der Statusleiste wieder überein. Office-Dateien zählen nur im Kopf mit (#682).
- Große Scanordner laden auch beim Start und Aktualisieren in Portionen. Zwischen dem Zählen sicherer Vorschläge bleibt Zeit für Menüs und die Bestätigung beim Verschieben (#682, #683).
- Die OpenAI-Modellauswahl lädt beim Öffnen für Sortierung und Chat auch neuere Modellreihen und behält bei Ausfällen die bisherige Liste (#684).
- Bei wenigen Ordnern schlägt die KI passende Themenordner vor. Bereits analysierte Dokumente können dafür ihre KI-Metadaten nutzen. Neue Ordner entstehen erst nach Bestätigung (#685).
- Beim Hinzufügen eines Ordners zum Suchindex sind KI-Metadaten für Cloud-Anbieter zunächst aus. Wer sie einschaltet, sieht vor dem Start die PDF-Anzahl, den Anbieter und einen Kostenhinweis (#655).
- Das ungenutzte Adressfeld und gespeicherte Anschriften entfallen. Der Hinweis zur Kachelgröße zeigt das richtige Auswahlfeld, die englische Hintergrund-Analyse zeigt auch den KI-Status auf Englisch (#656).
- #691: Die Pfeile für „Zurück“ und „Übergeordneter Ordner“ stehen links nebeneinander. Die Beschriftung folgt direkt auf den Aufwärtspfeil und „..“.

### Behoben

- #722 Unter Linux hebt eine kontrastierende Kontur Qt-Dialoge auch ohne Desktop-Schatten ab.
- #717 Der Assistent öffnet Anbieterlinks unter Linux mit Systembibliotheken und bietet „Link kopieren“ an.
- #716 OpenAI nutzt für GPT-6 beim Verbindungstest und bei Dokumentanfragen das passende Tokenlimit.
- #669: Im Chat lässt sich jede Antwort in einer anderen KI fortführen. Sie können eine Frage auch direkt übergeben oder eine laufende Anfrage abbrechen und wechseln. Der Dialog erklärt das Einfügen und öffnet auf Wunsch Claude, ChatGPT oder Hermes. Die Leiste mit Dateiname und Ordner steht im Chat direkt über der rechten Vorschau.
- Linux (#680) – „Im Dateimanager öffnen“ verwendet die Systembibliotheken für Dolphin und andere Dateimanager. Bei einem Fehler versucht PDFSM einen zweiten Startweg und zeigt bei Misserfolg den betroffenen Pfad an.
- In der englischen Oberfläche heißt der Ersatzname für PDFs jetzt „Document“. Suche und Chat zeigen Seitenzahlen mit „p.“ an (#679).
- Neue Vorschläge für die ausgewählte PDF erscheinen auch nach einer Hintergrundanalyse und nach dem Abwählen weiterer Dateien ohne erneuten Klick. (#678)
- Wird dieselbe PDF gleichzeitig erfasst, behält sie eine einzige Kennung. Bei einem fehlgeschlagenen Verschieben bleiben getrennte Einträge für noch vorhandene Dateien erhalten. (#677)

- E-Mails aus Outlook und anderen Mailprogrammen als MSG oder EML zusammen mit Scans ablegen.
  PDFSM berücksichtigt für seine Vorschläge auch Text aus PDF-Anhängen. Das Original bleibt
  mit allen Anhängen erhalten. Mögliche weitere Exporte derselben Mail erhalten einen Hinweis (#658).
- #692: „Modelle aktualisieren“ bietet bei gestopptem lokalem Ollama den Start an. Ein Installationshinweis für Modelle erscheint nur bei einer leeren Modellliste.
- #690: Bei ausgeschalteter Suche zeigen beide Startknöpfe den Weg zur Einrichtung. Start und Fehler eines Indexlaufs sind direkt im Reiter sichtbar.
- #693: Ist eine Datei unter Windows noch geöffnet, hinterlässt der Verschiebeversuch keine unbeabsichtigte Kopie. Bei der Einzelablage lässt sich stattdessen ausdrücklich eine Kopie anlegen.
- Der Chat addiert bei direkten Fragen wie „Wie viel habe ich insgesamt für Kfz-Versicherung bezahlt?“ eindeutige Euro-Rechnungsbeträge lokal auf den Cent. Er zeigt Quellen, ausgelassene Belege, Kopien und Teilsummen an (#696).
- Beim Umbenennen mit F2 bleiben die Eingabefelder auf kleinen Bildschirmen lesbar. Der Inhalt lässt sich scrollen, während „Abbrechen“ und „Umbenennen“ sichtbar bleiben (#712).

## [0.36.1] - 2026-12-19

### Geändert

- #662: „Muster bearbeiten“ öffnet direkt die Dateinamenvorschau der ausgewählten PDF. Bausteine lassen sich aus der Auswahl ins Muster ziehen. Fehlende Angaben werden kenntlich gemacht.
- #663 und #660: Fotos direkt im Kontextmenü entzerren, mögliche Buchfalze kontrollieren und das Ergebnis vor dem Wegräumen sehen. PDFs aus ZIP-Dateien liegen neben dem Archiv.

### Behoben

- #664: Strg+Z holt zuerst weggeräumte Bilder zurück und nimmt anschließend die PDF-Erstellung zurück. Nachträglich bearbeitete PDFs bleiben erhalten.

## [0.36.0] - 2026-12-19

### Neu
- **PDF-Anhänge aus einer Mail ablegen:** Hat eine `.eml`-Mail im Scan-Ordner PDF-Anhänge, legt
  der Rechtsklick „PDF-Anhänge in den Scan-Ordner legen“ sie unverändert neben die Mail (#642).
  Derselbe Knopf steht rechts in der Ansicht der Mail, nur wenn sie PDF-Anhänge hat. Die PDFs
  erscheinen sofort als neue Kacheln und lassen sich wie jedes andere Dokument benennen und
  wegsortieren; der erste ist gleich ausgewählt. Gleiche Namen bekommen eine Nummer, nichts wird
  überschrieben, die Mail selbst bleibt unverändert liegen. Andere Anhänge (Bilder, Office, ZIP)
  bleiben in der Mail; Anhänge werden nie geöffnet oder ausgeführt.
- **Chat übergibt an Claude oder Hermes:** Bittet man den Chat um etwas, das er selbst nicht
  kann, etwa „bitte an die Krankenkasse schicken“ oder „Formular ausfüllen“, oder sagt seine
  Antwort, dass er es nicht abschicken kann, steht darunter jetzt ein kurzer Hinweis und der
  Knopf „Weiter in Claude“ bzw. „Weiter in Hermes“ (je nachdem, was auf dem Rechner eingerichtet
  ist; sonst „Für einen KI-Agenten kopieren“) (#634). Der Knopf legt einen fertigen Auftrag in die
  Zwischenablage: Ihre Bitte, den bisherigen Chatverlauf samt Entwurf, die Pfade der
  Bezugsdokumente und den Hinweis, dass der Agent Ihre Dokumente mit der PDF-Suche durchsuchen
  kann. Im Agenten nur noch einfügen. Der Auftrag bittet den Agenten ausdrücklich, nichts selbst
  abzuschicken, sondern Entwürfe anzulegen; Schlüssel und Passwörter, die versehentlich im
  Verlauf stehen, werden vorher unkenntlich gemacht.
- **Pfad eintippen und Ordner öffnen:** Im Ordner-Eingabefeld über den Kacheln führt jetzt auch
  ein getippter Pfad zum Ziel, wie in der Adresszeile des Explorers (#650): `F:\` oder `F:`,
  `F:\Scans\2026`, ein Netzpfad wie `\\NAS\Dokumente`, auf dem Mac `/Volumes/…` oder
  `~/Dokumente`. In der Liste steht zuerst „Ordner öffnen: …“, Enter öffnet ihn; darunter stehen
  die Unterordner zum Weitergehen. Gibt es den Pfad nicht, erscheint „Pfad nicht gefunden“ und die
  Ansicht bleibt, wie sie ist. Die Suche nach Ordnernamen funktioniert wie bisher.
- **Ordner über den Ordnerdialog wählen:** Im Ordner-Eingabefeld über den Kacheln (Klick auf
  die Pfadzeile oder die Lupe) steht ganz rechts ein Ordner-Symbol (#635). Ein Klick öffnet die
  gewohnte Ordnerauswahl von Windows bzw. macOS, beginnend im gerade angezeigten Ordner; dort
  lässt sich auch ein Laufwerk wie `F:\` oder ein Netzlaufwerk wählen. Der gewählte Ordner wird
  sofort angezeigt. Abbrechen ändert nichts; die Suche per Tippen bleibt wie bisher.
- **Scan-Ordner als Favorit:** Der unter „Neue Scans landen in:“ festgelegte Ordner steht jetzt
  von selbst ganz vorne in der Favoritenleiste, ein Klick führt hin (#636). Wird der Scan-Ordner
  geändert, ersetzt der neue den alten Eintrag; selbst gemerkte oder umbenannte Favoriten bleiben
  stehen. Ist der Ordner schon Favorit, kommt er nicht doppelt dazu. Wer den Eintrag entfernt,
  bekommt ihn erst nach der nächsten Änderung des Scan-Ordners wieder. Wer schon einen
  Scan-Ordner eingestellt hat, sieht ihn nach dem nächsten Start in der Leiste.
- **ZIP-Dateien öffnen:** Liegt im Scan-Ordner eine ZIP-Datei, etwa ein Download „iCloud Fotos.zip“,
  steht sie jetzt oben bei den Ordnern, mit ZIP-Symbol und der Zahl der Dateien darin (#629).
  Ein Doppelklick öffnet sie wie einen Ordner: Die PDFs, Bilder und Office-Dateien darin
  erscheinen als Kacheln, Unterordner im ZIP als Ordner, und alles lässt sich wie gewohnt
  wegsortieren. Andere Dateitypen bleiben ausgeblendet, die Statusleiste nennt ihre Zahl. Die
  ZIP-Datei selbst bleibt unverändert; das Programm entpackt nur in einen Arbeitsordner, den es
  beim Beenden wieder löscht. Rechtsklick „Alles entpacken nach …“ legt stattdessen einen
  Ordner neben die ZIP-Datei. Gegen manipulierte Archive gibt es feste Grenzen: Pfade, die aus
  dem Ordner herausführen, werden übersprungen, übergroße oder auffällig stark gepackte Inhalte
  brechen das Entpacken mit einer Meldung ab. ZIPs im ZIP werden nicht automatisch geöffnet,
  ZIPs mit Kennwort gemeldet. Umlaute in Namen aus macOS-Archiven kommen richtig an.
- **E-Mails (.eml) im Scan-Ordner:** Wer eine Mail aus Thunderbird oder einem anderen Mailprogramm
  als `.eml`-Datei in den Scan-Ordner zieht, etwa als Erinnerung, sieht sie jetzt als eigene
  Kachel mit dem Zeichen „✉ E-Mail“ (#630). Das Kachelbild zeigt Absender, Betreff, Datum und den
  Anfang des Textes. Ein Klick zeigt rechts die ganze Mail lesbar, mit der Liste der Anhänge
  (Name, Typ, Größe); ein Doppelklick öffnet sie im Mailprogramm. Die Mail lässt sich wie jede
  andere Datei umbenennen, wegsortieren und löschen, Betreff, Absender und Datum fließen in die
  Ordner- und Namensvorschläge ein. Rechtsklick „Ansicht als PDF speichern“ legt die lesbare
  Fassung daneben; die Mail-Datei bleibt erhalten und wird danach nicht zum Wegräumen angeboten.
  Das Programm liest Mails nur als Text: HTML-Mails werden in Text umgewandelt, Bilder aus dem
  Netz nicht geladen und Anhänge nie geöffnet. Die `.eml` selbst wird nie verändert.
- **Kontoauszüge nach Monat und Konto benennen:** Für das Dateinamen-Muster gibt es zwei neue
  Bausteine, „Monat“ (`2026-11`) und „Konto“ (die letzten vier Ziffern von IBAN, Konto- oder
  Kartennummer). Dazu kommt unter „Einstellungen › Dateinamen“ der Schalter „Kontoauszüge so
  benennen“ (#597). Bei einer Neuinstallation ist er an, wer das Programm schon benutzt, behält
  „aus“ (#638). Eingeschaltet heißen sicher erkannte Kontoauszüge und
  Kreditkartenabrechnungen `2026-11_Musterbank_Konto-1234.pdf`, Quartals- und Jahresauszüge
  `2026-Q4` bzw. `2026`; das gilt auch für schon geholte KI-Vorschläge und beim Umbenennen oder
  Ablegen mehrerer Dateien. Monat und Konto liest das Programm selbst aus dem Text. Findet es
  eines davon nicht sicher, bleibt es beim üblichen Namensvorschlag. Ganze IBANs und
  Kartennummern kürzt das Programm in seinen Vorschlägen immer auf die letzten vier Ziffern.
- **Angaben aus Ordnernamen übernehmen:** Wer seine Ablage schon von Hand sortiert hat, etwa
  `Steuer 2025/Handwerker_Meyer/scan001.pdf`, bekommt diese Ordnung jetzt als Angaben an die
  Dokumente (#611). Rechtsklick auf einen Ordner, „Angaben aus Ordnernamen übernehmen…“: Eine
  Übersicht zeigt je Ordner das erkannte Steuerjahr, dazu Korrespondent (wenn der Name schon
  bekannt ist) oder Kategorie und die Zahl der PDFs. Jede Zeile lässt sich ändern oder abwählen.
  „Übernehmen“ füllt nur leere Felder, Vorhandenes bleibt stehen; bei E-Rechnungen kommen die
  Angaben nur in den Suchindex. Es läuft im Hintergrund mit Fortschritt und „Abbrechen“, und ein
  `Strg+Z` nimmt alles zurück.
- **XRechnungen lesbar machen:** Eine reine XRechnung ist eine XML-Datei, die man ohne Hilfsmittel
  nicht lesen kann. Liegt eine solche Datei im Scan-Ordner, bekommt sie jetzt eine eigene Kachel
  („XML“), und ein Klick zeigt rechts eine lesbare Ansicht mit Absender, Empfänger, Positionen,
  Summen und Zahlungsdaten (#606, zweiter Teil). Beide in Deutschland zulässigen Schreibweisen
  werden erkannt, UBL und CII; andere XML-Dateien bleiben wie bisher unbeachtet. Die Ansicht
  entsteht mit der offiziellen KoSIT-Visualisierung; übernommen werden daraus nur Texte, keine
  Verweise oder Skripte. Die Felder rechts (Absender, Datum, Beträge, IBAN) füllt das Programm
  direkt aus der Rechnung und warnt bei Cent-Abweichungen. Die XML-Datei ist das Original: Sie
  wird beim Ablegen nur umbenannt und verschoben, nie verändert, und ist danach über
  Rechnungsnummer, Absender und Positionen in der Suche zu finden. Der Rechtsklick „Ansicht als
  PDF speichern“ legt die Ansicht als `Name (Ansicht).pdf` daneben; das Programm bietet danach
  nicht an, die XML-Datei wegzuräumen. An den Steuerberater geht immer die XML-Datei, nicht die
  Ansicht. Das Installationspaket wird dadurch größer, weil der Baustein SaxonC-HE mitkommt.
- **E-Rechnungen lesen statt raten:** Bei einer E-Rechnung (ZUGFeRD, Factur-X) füllt das
  Programm Absender, Rechnungsdatum, Netto, Brutto, Währung, MwSt-Satz und IBAN direkt aus der
  eingebetteten Rechnung, statt sie per Texterkennung oder KI zu schätzen (#606, erster Teil).
  Das Detail-Panel nennt die Rechnungsnummer und warnt, wenn Positionen, Steuer und Summen um
  einen Cent oder mehr auseinanderliegen. Die Suche findet E-Rechnungen auch über
  Rechnungsnummer, Empfänger, IBAN und Positionen.
- **E-Rechnungen bleiben unverändert:** PDFs mit eingebetteter Rechnung (ZUGFeRD, Factur-X,
  XRechnung im PDF) erkennt das Programm jetzt und zeigt auf der Kachel „E-Rechnung“ (#601).
  Solche Dateien werden beim Ablegen nur umbenannt und verschoben; Kategorie, Steuerjahr,
  Notiz und die übrigen Angaben stehen dann nur im Suchindex, nicht in der Datei. Seiten
  bearbeiten, Drehen, Gerade ausrichten, Zusammenfügen, Stapeln, Trennen und „PDF bearbeiten
  (LibreOffice)“ lehnt das Programm bei E-Rechnungen mit einem Hinweis ab, und die automatische
  Textebene lässt sie aus. So bleibt die Rechnung so erhalten, wie sie angekommen ist.
- **Ordner löschen auch in den Ordnerzeilen links:** Der Rechtsklick auf einen Unterordner
  über den Kacheln hat jetzt „🗑️ Ordner löschen (in den Papierkorb)“, wie bisher nur der
  Zielordner-Baum rechts (#93). Es gilt dasselbe: nur ganz leere Ordner, mit Rückfrage, in den
  Papierkorb; gemerkte Zielordner erst aus der Zielliste nehmen. `Strg+Z` holt den Ordner
  zurück, jetzt auch nach dem Löschen im Baum.
- **Ganzen Scan-Stapel mit einem Klick einsortieren:** Der neue Knopf „Sichere Vorschläge
  ablegen (N)“ in der Werkzeugleiste zählt die Dateien, deren bester Zielordner-Vorschlag
  eindeutig ist (so sicher wie beim Regenbogen-Rahmen, deutlich vor dem zweitbesten, kein neuer
  Ordner nötig). Ein Klick zeigt erst eine Übersicht mit Datei, neuem Namen und Zielordner; jede
  Zeile lässt sich abwählen. „Ablegen“ verschiebt und benennt alle angehakten Dateien wie beim
  Verschieben mehrerer Dateien, ein einziges `Strg+Z` holt alle zurück. Was liegen bleibt, ist
  gelb umrandet: dort entscheidet man wie bisher selbst (#591).
- **Wo liegt das Papier-Original?** Neues Feld „Original“ im Detail-Panel, z. B. „Ordner 7, Keller“
  (#593). Es wird am Dokument notiert wie die übrigen Angaben; beim Tippen erscheinen die zuletzt
  benutzten Orte. Im Reiter „Suche“ gibt es dazu den Filter „Original:“, und die Trefferzeile nennt den
  Ort. Beim Verschieben mehrerer Dateien auf einmal lässt sich der Standort mit einem Haken für alle
  setzen; vorgeschlagen ist der zuletzt benutzte.
- **Ein Feld für viele Dokumente auf einmal setzen:** Mehrere Dateien markieren (in der Kachelansicht
  wie bisher mit `Strg`/`Umschalt`, im Reiter „Suche“ jetzt ebenso), Rechtsklick, „Feld für alle
  setzen …“. Zur Wahl stehen Steuerjahr, Kategorie, „Schlagwort hinzufügen“ (vorhandene Schlagwörter
  bleiben) und der Standort des Originals. Der Knopf nennt die Zahl der Dokumente; die Angabe wird am
  Dokument notiert und in der Suche sofort gefunden. Ein `Strg+Z` stellt bei allen den alten Stand
  wieder her. Word-, Excel- und Bilddateien in der Auswahl bleiben unverändert (#602).
- **„Was ist neu“ nach einem Update:** Beim ersten Start einer neuen Version steht unten in der
  Statusleiste einmal „Neu in v…“ (#585). Ein Klick zeigt, was seit der zuvor benutzten Version
  dazugekommen ist oder sich geändert hat, auch über übersprungene Versionen hinweg und ohne
  Internet; das Kreuz daneben blendet den Hinweis aus. Von selbst öffnet sich kein Fenster. Die
  Liste bleibt unter „Hilfe › Was ist neu“ erreichbar. In der englischen Oberfläche öffnen Hinweis
  und Menüpunkt die Release-Seite im Browser.
- **Hinweis, wenn die lokale KI ohne Grafikkarte rechnet:** Ist Ollama auf diesem Rechner
  gewählt und keine passende Grafikkarte da, erscheint beim ersten Analysieren oben ein gelbes
  Band mit der zu erwartenden Dauer (je Dokument eine halbe bis mehrere Minuten) und dem Knopf
  „Ollama Cloud oder anderen Anbieter wählen“. „Ausblenden“ blendet es dauerhaft aus (#596).
  Der Zähler unten rechts heißt jetzt „KI verschlagwortet Ihre PDFs… Dokument 3 von 12“.
- **Eine Namensvorlage statt zwei, mit farbigen Bausteinen:** Unter „Einstellungen › Dateinamen“
  gibt es nur noch ein Muster (#599). Die zweite Vorlage „Beim Verschieben“ ist weg; was sie
  konnte, sind jetzt die Bausteine „Ordnernummern“ und „Ordnerpfad“ im selben Muster. Sie kommen
  beim Ablegen dazu, wenn „Ordner-Bausteine ergänzen“ bzw. „Ordnerstruktur im Namen“ an ist; ohne
  solche Bausteine stehen wie bisher Initialen, Ordnernummer und Datum vorn. `{datum}` ergibt
  jetzt überall `2024-03-12`, die kurze Form `20240312` heißt `{datum_kompakt}`. Eine eigene
  Vorlage „Beim Verschieben“ wird beim ersten Start einmalig ins Muster übernommen; das bisherige
  Muster bleibt als gespeichertes Muster in der Liste, abgelegte Dateien heißen wie vorher. Neu
  ist die Zeile „Bausteine“: jeder Teil des Musters als farbiger Baustein mit Klartext („Datum“,
  „Korrespondent“, „Betreff“ …), mit der Maus umsortierbar und mit × zu entfernen; das Textfeld
  bleibt daneben bestehen. „+ Eigener Text“ fügt ein festes Wort ein.
- **Linux-Paket (AppImage, neu und wenig erprobt)** (#421): Zu jeder neuen Version gibt es ab
  jetzt auch eine Linux-Datei `PDF_Sortier_Meister-x86_64.AppImage` zum Herunterladen (ausführbar
  machen und starten). Tesseract für die Texterkennung kommt über die Paketverwaltung, z. B.
  `sudo apt install tesseract-ocr tesseract-ocr-deu`. Der Hinweis auf eine neue Version nennt
  unter Linux diese Datei.

### Geändert
- **Dateinamen: Das Muster allein entscheidet:** Unter „Einstellungen › Dateinamen“ ist der
  Abschnitt „Beim Verschieben in einen Ordner“ weggefallen, ebenso das Kästchen „Ordnerstruktur im
  Namen“ über den Namensvorschlägen (#638). Stehen die Bausteine „Ordnernummern“ oder
  „Ordnerpfad“ im Muster, kommen sie beim Ablegen an ihre Stelle; sonst ändert das Ablegen nichts
  am Namen. Eine eigene Zeile „Beim Ablegen in …“ unter der Vorschau zeigt dann gleich, wie die
  Datei im Zielordner heißt. Bestehende Einstellungen werden beim ersten Start einmal umgestellt,
  sodass beim Ablegen dieselben Namen herauskommen wie vorher; das bisherige Muster bleibt als
  gespeichertes Muster „Bisheriges Muster (vor der Umstellung)“ in der Vorlagen-Liste. Weitere
  Änderungen im selben Reiter: Der Baustein „Freier Name“ lässt sich mit anderen kombinieren,
  `{datum}_{text}` ergibt zum Beispiel das Datum vorne und dahinter einen frei formulierten Namen
  der KI. „Mit aktueller PDF“ bleibt gedrückt, und die Vorschau folgt dann jeder Änderung am
  Muster. Ist „Kontoauszüge so benennen“ an, zeigt eine Zeile darunter die Ausnahme. Die Liste
  „Alle Platzhalter“ ist weg; was ein Baustein bedeutet, steht im Tooltip seines Knopfs.

### Behoben
- **Kein KI-Hinweis mehr als Dateiname bei Bildern ohne Text:** Bei einem Foto ohne Textebene
  oder einer fast leeren Seite schlug das Programm bisher Namen wie
  `2026-12-16_Sonstiges_Kein-Dokumentinhalt-vorhanden;-Dokument` vor (#632). Jetzt fragt es die
  KI gar nicht erst, wenn kein Text da ist, und verwirft Antworten, die nur sagen, dass nichts
  lesbar war. Stattdessen steht über dem Namensfeld „Kein Text gefunden – In PDF umwandeln (mit
  Texterkennung)?“, bei Bildern mit einem Knopf dafür. Ein Semikolon aus einem KI-Satz kommt nicht
  mehr in den Namen. Der Namensvorschlag ohne KI („automatisch erkannt“, etwa gleich nach der
  Texterkennung) folgt jetzt der Namensvorlage aus den Einstellungen, mit Datum vorne. Ein
  Schlüsselwort ordnet die Dokumentart nur noch als ganzes Wort oder Wortende zu: „Mietvertrag“
  ist ein Vertrag, eine Quittung mit dem Aufdruck „Vertragslieferant“ nicht. Umlaute, die die
  Texterkennung zerlegt liefert, werden im Namen wie alle anderen zu „ae“, „oe“, „ue“.
- **Kein Ordner aus dem Papierkorb mehr als Vorschlag:** Ist ein ganzes Laufwerk als Zielordner
  eingetragen, konnte „Ähnliche Ordner“ einen gelöschten Ordner aus dem Papierkorb vorschlagen
  (#633). Papierkorb- und Systemordner wie `$RECYCLE.BIN`, `System Volume Information`, unter
  macOS `.Trash` und `.Trashes`, sowie versteckte Ordner erscheinen jetzt nirgends mehr: nicht in
  den Ordnervorschlägen, nicht im Ordnerbaum, bei den Ordnerkacheln, in der Ordnersuche und bei
  „Neuer Ordner“. Die Dokumentensuche nimmt Dateien von dort nicht mehr auf und entfernt schon
  aufgenommene beim nächsten Abgleich; auch alte Einträge der Sortierhistorie führen nicht mehr
  dorthin.
- **Mehrere XRechnungen auf einmal umbenennen:** Sind mehrere Dateien markiert, nimmt „Umbenennen +
  Metadaten speichern“ jetzt auch XRechnungen (XML-Dateien) mit, wie schon bei einer einzelnen
  (#624). Die Endung `.xml` bleibt, der Inhalt der Datei bleibt unverändert, die Angaben stehen
  im Suchindex. Sind nur XRechnungen markiert, kommt nicht mehr der falsche Rat „erst in PDF
  umwandeln“. Word-, Excel- und Bilddateien bleiben wie bisher ausgenommen, die Rückfrage zählt
  nur noch sie. Beim Verschieben mehrerer Dateien geht „Standort des Originals für alle setzen“
  jetzt auch an XRechnungen; für Word, Excel und Bilder nennt das Fenster, wie viele Dateien
  keinen Standort bekommen, statt ihn still auszulassen.
- **Mehrere Dateien per KI umbenennen hält das Programm nicht mehr an:** „Ausgewählte (n)
  auto-umbenennen (LLM)“ nimmt jetzt die KI-Vorschläge, die im Hintergrund schon geholt wurden, und
  fragt die KI nur noch für die übrigen Dateien (#579). Texterkennung und KI laufen dabei im
  Hintergrund, das Fenster bleibt bedienbar, und „Abbrechen“ wirkt sofort statt erst nach der
  laufenden Antwort. Dateien, die inzwischen verschoben oder gelöscht wurden, werden übersprungen.
  Antwortet der KI-Anbieter zweimal hintereinander mit einem Fehler, hört der Lauf auf und nennt den
  Grund. Im Protokoll steht je Datei, wie lange die einzelnen Schritte gedauert haben.
- **Notiz geht nicht mehr still verloren:** Eine Notiz zu einer XRechnung (XML-Datei) wird jetzt
  gespeichert, ebenso alles, was „Metadaten speichern“, „Umbenennen + Metadaten speichern“,
  „Metadaten übernehmen“ im Chat und das Ablegen festhalten (#617). Die XML-Datei bleibt dabei
  unverändert, die Angaben stehen im Suchindex. Bei Word-, Excel- und Bilddateien sagt das
  Programm jetzt, dass die Notiz nicht gespeichert wurde, statt sie kommentarlos zu verwerfen.
  Beim Ablegen einer E-Rechnung kommen Notiz, Frist und Standort jetzt zuverlässig im Suchindex an.
- **„Feld für alle setzen“ bei E-Rechnungen:** „Schlagwort hinzufügen“ kommt jetzt auch bei
  E-Rechnungen an und behält die vorhandenen Schlagwörter, und `Strg+Z` holt den Wert von vorher
  zurück, statt das Feld zu leeren (#613). Auch Schlagwörter, die man im Detail-Panel an einer
  E-Rechnung speichert, bleiben in der Suche erhalten. Die Datei der E-Rechnung bleibt wie
  bisher unverändert.
- **Suche mit Klammer und ODER neben weiteren Wörtern:** `(ENSTROGA ODER immergrün) kWh` suchte
  bisher alle drei Wörter mit UND, weil die Suchmaschine neben einer Klammer kein stilles UND kennt
  und die Suche dann ohne Hinweis auf „alle Wörter einzeln“ zurückfiel. Jetzt wird dort UND
  ergänzt, die Klammer bleibt ein ODER (Oberfläche, Such-Dienst, MCP und Chat). Fällt die Suche
  wegen einer wirklich fehlerhaften Abfrage doch zurück, sagt die Trefferliste für MCP und Dienst das
  dazu (#607).
- **Falscher Korrespondent durch die Bank im Rechnungsfuß**: Stand in einer Rechnung die Bankverbindung
  des Absenders („Commerzbank AG · BLZ … · IBAN …“) und war diese Bank schon als Korrespondent bekannt,
  ersetzte sie den richtigen KI-Vorschlag (z. B. „Commerzbank“ statt „1&1 Telecom GmbH“) und brachte
  auch gleich ihre gelernte Kategorie und ihren MwSt-Satz mit. Namen in Zeilen mit Bankdaten zählen
  jetzt nicht mehr. Nennt die KI einen anderen Absender, der selbst im Dokument steht, bleibt ihr
  Vorschlag; ein bekannter Korrespondent ersetzt ihn nur noch, wenn er dieselbe Gegenpartei in der
  eigenen Schreibweise ist oder der Name der KI im Dokument nicht vorkommt.
- **Schnellerer erster Start auf frischem Windows** (#546): Das Programm lädt beim Start die
  Rechenbibliotheken für das Entzerren von Fotos (NumPy, SciPy) nicht mehr mit, sondern erst beim
  ersten Entzerren. Beim Start werden damit etwa halb so viele Programmbibliotheken geöffnet, die
  Windows Defender beim allerersten Start einzeln prüft. Außerdem steht „gestartet“ nur noch einmal
  im Protokoll (der zweite Eintrag war kein zweiter Start), und das Protokoll nennt zusätzlich, wann
  Qt geladen war.
- **Kein Stocken mehr beim Einrichtungs-Assistenten des ersten Starts** (#628): Kurz nach dem
  Erscheinen reagierte das Fenster auf frischem Windows teils mehrere Sekunden nicht, weil das
  Programm im Hintergrund schon die Lernfunktion für Ordnervorschläge samt Rechenbibliotheken lud.
  Das geschieht jetzt erst, wenn der Assistent geschlossen ist. Wer das Programm noch im
  Assistenten beendet, wartet beim Schließen auch nicht mehr darauf.
- **Einwilligung für Cloud-KI nennt jetzt alles, was gesendet wird:** Das Häkchen in den Einstellungen
  sprach nur von „Textauszügen“. Tatsächlich gehen je nach Funktion auch Datei- und Ordnernamen,
  Namen von Korrespondenten, Name, Firma und E-Mail-Adressen aus „Persönliche Daten“ und im Chat
  längere Texte an den gewählten Anbieter. Das steht jetzt als Liste direkt unter dem Häkchen und in
  der README (#623). Auch das „Text-Limit“, der Einrichtungs-Assistent und die Rückfrage bei
  „Korrespondenten aufräumen“ sind genauer. Was gesendet wird, hat sich nicht geändert; eine schon
  erteilte Einwilligung bleibt gültig, und ohne Häkchen geht weiterhin nichts an einen Cloud-Anbieter.

### Entfernt
- **Leiste „Quelle der Chat-Antwort“ mit „Zurück zur ausgewählten PDF“** (#576): Seit der Chat
  einen eigenen Reiter mit eigener Vorschau hat (0.35.0), erschien diese Leiste in „Sortieren“
  nicht mehr. Ihr Programmcode und der Satz dazu im Handbuch sind jetzt entfernt; an der
  Bedienung ändert sich nichts.

## [0.35.0] - 2026-12-08

### Neu
- **Knopf „Ollama starten“ in den Einstellungen** (#580): Ist Ollama installiert, läuft aber nicht,
  steht unter der Modellauswahl (Einstellungen › KI-Assistent) ein Knopf „Ollama starten“. Danach
  werden die installierten Modelle von selbst abgerufen. Ist Ollama gar nicht installiert, sagt der
  Hinweis, wie man es installiert (Windows und macOS).
- **Modell je Anbieter merken** (#580): Wer zwischen KI-Anbietern wechselt, findet bei jedem wieder
  das dort zuletzt gewählte Modell, auch nach einem Neustart.
- **Doppelte Dateien in der ganzen Ablage: auch ein zweiter Scan desselben Blatts** (#566): Unter
  den Dateien mit genau demselben Inhalt zeigt das Fenster jetzt den Abschnitt „Wahrscheinlich doppelt
  (zweiter Scan)“. Dort stehen PDFs mit gleicher Seitenzahl, deren erkannter Text im Suchindex zu
  mindestens 90 % übereinstimmt, mit der Prozentzahl je Gruppe. Verglichen wird nur der Text, der im
  Index schon liegt; nichts wird neu gelesen. Diese Dateien sind nicht Byte-gleich: Der Knopf „Je
  Gruppe alle außer der ältesten markieren“ lässt sie deshalb aus, man markiert sie selbst nach dem
  Ansehen (Doppelklick zeigt die Datei). Löschen wie bisher nur nach Rückfrage in den Papierkorb, von
  jeder Gruppe bleibt eine Datei, Strg+Z holt sie zurück.
- **Musikvideo im Über-Fenster** (#386): Unter „Hilfe › Über PDF Sortier Meister“ steht jetzt das
  Vorschaubild des Musikvideos „Sort It, Meister“. Ein Klick darauf öffnet das Video bei YouTube im
  Browser. Das Bild wird mit dem Programm ausgeliefert; beim Öffnen des Fensters wird nichts aus dem
  Netz geladen.
- **Termine aus dem Chat in den Kalender** (#540): Fragt man im Chat nach einem Termin, einer
  Frist oder einer Erinnerung aus einem Schreiben, kommt kein ICS-Text zum Abtippen mehr. Unter
  der Antwort steht je Termin ein Knopf **„📅 In den Kalender: 31.12.2026 …“**, der den Termin im
  Kalenderprogramm des Rechners öffnet (Outlook, Apple Kalender, Thunderbird, Windows-Kalender),
  mit Erinnerung am Vortag. Nennt ein Schreiben mehrere Termine (z. B. Vertragsende und
  Schlussrechnung), gibt es mehrere Knöpfe. Rechtsklick auf den Knopf: **„Speichern unter…“**
  legt die `.ics`-Datei an einem selbst gewählten Ort ab. Im Eintrag stehen, was zu tun ist,
  Name und Ordner des Dokuments und bei einem errechneten Tag, woraus er folgt. Ein Termin
  entsteht nie ohne Klick.
- **Ordnervorschlag ohne KI schon beim ersten Scan** (#564): Wer das Programm neu einrichtet und
  seine vorhandene Ablage als Zielordner einträgt, bekam ohne KI bisher keinen Ordnervorschlag,
  solange er noch nichts im Programm einsortiert hatte. Jetzt schlägt das Programm in diesem Fall
  bis zu zwei Ordner vor, in denen ähnliche Dokumente schon liegen (aus dem Suchindex), mit der
  Begründung „Ähnliche Dokumente liegen dort“. Gehört das Dokument in ein anderes Jahr, wird der
  passende Jahresordner genommen, falls es ihn gibt („Steuer 2025“ → „Steuer 2026“). Diese
  Vorschläge stehen unter den gelernten und denen der KI. Gibt es gar keinen Vorschlag, steht dort
  jetzt „Noch keine Vorschläge. Sie entstehen, sobald Sie Dokumente ablegen.“ statt der
  Aufforderung, eine PDF auszuwählen.

### Behoben
- **Vorder- und Rückseiten zusammensetzen: richtige Datei als Vorderseiten vorbelegt** (#563):
  Bisher galt die Datei mit der älteren Änderungszeit als Vorderseiten. Hatte das Programm eine
  der beiden Dateien vorher selbst neu gespeichert (z. B. nach der Texterkennung), kippte die
  Vorbelegung, und es kam eine falsche Reihenfolge oder die Meldung „mehr Rückseiten als
  Vorderseiten“ heraus. Jetzt zählt zuerst die Nummer im Namen (`scan_0052` vor `scan_0053`),
  dann die Erstellzeit der Datei und erst zuletzt die Änderungszeit. Die Wahl lässt sich im Dialog
  wie bisher umdrehen.
- **Englische Oberfläche: Dateiname beim Zusammensetzen von Vorder- und Rückseiten** (#562):
  Der Dialog schlug als Namen der neuen Datei z. B. `scan_0052_beidseitig.pdf` vor, mit einem
  deutschen Wort im sonst englischen Programm. In der englischen Oberfläche heißt der Vorschlag
  jetzt `scan_0052_combined.pdf`; deutsch bleibt `_beidseitig`.
- **Suche zeigt nach dem Verschieben gleich den neuen Ort** (#553): Wurde eine Datei im Programm
  verschoben oder umbenannt, während gerade ein Indexlauf lief (vor allem der erste nach dem
  Einschalten der Suche), trug der Lauf sie danach noch unter dem alten Pfad ein oder zusätzlich als
  Kopie; bei einem schon gefüllten Index konnte er den umgeschriebenen Eintrag sogar entfernen. Erst
  ein weiterer voller Lauf räumte auf. Jetzt merkt sich der Index jede gemeldete Verschiebung, und
  der laufende Indexlauf zieht sie nach: Eine Datei, die er gerade gelesen hat, landet unter dem
  neuen Pfad. Kennt der Index die verschobene Datei noch gar nicht, nimmt die Meldung sie am neuen
  Ort auf (sofern er unter einem Ordner der Suche liegt). Ist der Index kurz gesperrt, wird die
  Meldung wiederholt, statt verloren zu gehen. Im Explorer verschobene Dateien erkennt weiterhin
  der nächste Indexlauf.
- **Doppelte Dateien in der ganzen Ablage: fehlende Prüfsummen werden nachgetragen** (#531): Ein
  älterer Suchindex hatte fast nur für Markdown-Dateien Prüfsummen, die Liste übersah deshalb die
  meisten doppelten PDFs. Ein voller Indexlauf trägt sie jetzt im neuen Schritt „Prüfsummen
  ergänzen“ nach, nur für Dateien, die ihre Größe mit einer anderen teilen (nur die können doppelt
  sein). Der Schritt lässt sich wie das übrige Indexieren anhalten und setzt beim nächsten Lauf
  fort. Dateien, die nur online in der Cloud liegen, werden dafür nicht heruntergeladen.
- **Update-Prüfung auf frischem Windows** (#551): Die Prüfung auf neue Versionen scheiterte dort
  mit `CERTIFICATE_VERIFY_FAILED`, weil Windows fehlende Stammzertifikate erst nachlädt, wenn es
  selbst eine Verbindung prüft. Das Programm lässt HTTPS-Zertifikate jetzt von Windows (bzw. dem
  macOS-Schlüsselbund) prüfen, über das neue Paket `truststore`. Das gilt für alle Netzaufrufe,
  auch die der KI-Anbieter und des Dienstprogramms `pdfsm-dienst`. Fehlt das Paket oder scheitert
  es, bleibt alles wie bisher; das Protokoll nennt den Grund.
- **Einrichtungs-Assistent hängt beim ersten „Weiter“** (#550): Beim ersten Start lädt das
  Programm seine Bibliotheken erst vor, wenn der Einrichtungs-Assistent geschlossen ist. Auf
  frischem Windows prüft Defender dabei jede Bibliothek, und der Assistent stand bis zu 45 s
  still. Ohne Assistent bleibt der Ablauf wie bisher.
- **„Nur verschieben“ und die Steuerauswertung** (#556): Belege, die beim Verschieben mehrerer
  Dateien mit „Nur verschieben“ abgelegt werden, erscheinen jetzt in der **Steuerauswertung** und
  mit Steuerjahr, Betrag und Kategorie in der Suche. Die Dateien behalten wie bisher ihre Namen,
  am Dokument selbst notiert „Nur verschieben“ weiterhin nichts. Ein Hinweis am Knopf erklärt das.
- **Verschriebene Platzhalter der KI bleiben leer** (#567): Schreibt ein (meist lokales) Modell in
  ein Feld ohne Wert einen verschriebenen Platzhalter wie „UNBEKNANT“, „Unbek.“ oder „unkown“,
  landete der bisher als Wert in den Metadaten, etwa bei MwSt-Satz oder IBAN. Solche Platzhalter
  gelten jetzt als leer, ebenso „k. A.“, „keine Angabe“, „n.a.“, „?“ und „-“. Echte Werte, die das
  Wort nur enthalten (z. B. ein Absender „Unbekannt GmbH“), bleiben erhalten. Metadaten,
  Kategorie, Wohneinheit und der Bezug im Chat filtern dabei gleich.
- **Suchindex unter Linux verliert keine Einträge mehr** (#575): Der Index führte Dateipfade intern
  klein geschrieben. Unter Linux, wo `Rechnung.pdf` und `rechnung.pdf` verschiedene Dateien sind,
  hielt er deshalb einsortierte Dokumente außerhalb der Suchordner für verschwunden und löschte
  ihren Eintrag samt Kategorie, und eine Kopie konnte als Verschiebung gelten (Kategorie und Notiz
  wanderten dann vom Original auf die Kopie). Unter Linux bleibt der Pfad jetzt in seiner echten
  Schreibweise. Unter Windows und macOS ändert sich nichts.

### Geändert
- **Netzwerkpfad im Zielordner-Suchfeld: flüssig tippen, schlafendes NAS wird gefunden** (#532):
  Wer im Suchfeld über den Zielordnern einen Netzwerkpfad tippt (`\\NAS\Freigabe\...` oder ein
  verbundenes Netzlaufwerk), sieht jetzt nach einer Sekunde Tipp-Pause „Prüfe Netzwerkpfad …“. Die
  Prüfung läuft im Hintergrund, das Fenster bleibt dabei bedienbar, auch wenn die Freigabe gar nicht
  antwortet. Ein NAS, dessen Platten erst anlaufen müssen, hat bis zu 15 Sekunden Zeit (bisher 2
  Sekunden, danach hieß es „Ordner nicht gefunden“); antwortet es auch dann nicht, steht dort
  „Netzlaufwerk nicht erreichbar“. Wer inzwischen weitergetippt hat, bekommt kein veraltetes Ergebnis.
  Enter während der Prüfung nimmt den Ordner, sobald sie fertig ist.
- **Hinweis beim langsamen ersten Start** (#546): Steht das Startbild nach 5 s noch, erscheint
  darin unten links „Erster Start: Windows prüft das Programm, das kann bis zu einer Minute
  dauern.“ Auf frischem Windows prüft Defender beim ersten Start jede Programmdatei; das dauert
  rund 40 s, bevor das Programm selbst loslegt. Nur in der installierten Windows-Fassung.
- **Quelle „automatisch erkannt“ im Detailbereich** (#552): Ohne KI-Antwort steht über den
  Metadaten jetzt „Quelle: automatisch erkannt (noch nicht gespeichert)“ statt „KI-Vorschlag“,
  wenn Datum, Steuerjahr oder Kategorie aus der eigenen Erkennung stammen. „KI-Vorschlag“
  erscheint nur noch, wenn die KI wirklich geantwortet hat.
- **Gleiche Namen im Reiter „Suche“** (#533): Der Knopf heißt wie der Rechtsklick „Im Ordner
  anzeigen“, der Knopf für Mail-Anhänge wie der Rechtsklick „PDF-Anhänge in den Scan-Ordner
  legen“. In der **Steuerauswertung** sind die Zahlenspalten so breit wie ihre Überschrift,
  „Summe teilweise absetzbar“ wird nicht mehr abgeschnitten.
- **Chat als eigener Reiter neben „Sortieren“ und „Suche“** (#548): Der Chat ist kein Unterreiter
  unter „Sortieren“ mehr, sondern ein eigener Hauptreiter, aufgebaut wie „Suche“: links das
  Gespräch, rechts die Vorschau des Dokuments, über das man spricht. Strg+J (Menü „Ansicht“)
  öffnet ihn von überall und setzt den Cursor ins Eingabefeld. Aus „Sortieren“ wird dabei die
  ausgewählte PDF zum Bezug, aus „Suche“ der markierte Treffer. Die Hauptquelle einer Antwort und
  angeklickte Quellen erscheinen rechts auf der richtigen Seite; die Vorschau in „Sortieren“
  behält dabei ihre PDF (der Knopf „Zurück zur ausgewählten PDF“ ist damit nicht mehr nötig). Links
  unter „Sortieren“ stehen nur noch „PDFs“ und „Korrespondenten“.

### Intern
- **Linux-Probebau** (#421): Ein eigener, nur von Hand gestarteter CI-Lauf baut das Programm
  versuchsweise für Linux (Programmordner und AppImage) und prüft, ob Oberfläche und Suchdienst
  starten. Es gibt damit noch **kein** Linux-Paket zum Herunterladen; Windows und macOS bauen
  unverändert.
- **Englische Übersetzungsdatei aufgeräumt** (#456): `en.po` steht jetzt in der Reihenfolge, die
  das Übersetzungswerkzeug schreibt. An den Übersetzungen ändert sich nichts; zwei Einträge für
  Texte, die es im Programm nicht mehr gibt, sind weggefallen. Ein Test hält die Reihenfolge
  fest, damit gleichzeitige Änderungen an den Übersetzungen nicht mehr aneinandergeraten.

## [0.34.0] - 2026-12-03

### Neu
- **Dokumentensuche ab Werk an** (#545): Im Einrichtungs-Assistenten ist „Dokumentensuche
  einschalten“ beim ersten Einrichten gesetzt, durchsucht werden nur Scan- und Zielordner. Der
  Haken lässt sich auf der Seite abwählen; wer die Suche schon ausgeschaltet hatte, behält das.
- **Startzeiten im Protokoll** (#546): Das Protokoll nennt, wie lange der Start bis zum Laden der
  Programmteile, zum Bau und zur Anzeige des Hauptfensters gedauert hat.
- **„Absetzbar“ im Detailbereich** (#511): Neben den übrigen Steuerangaben gibt es das
  Auswahlfeld **Absetzbar** mit ja, teilweise und nein. Es zeigt den Wert, der schon am Dokument
  notiert ist, und wird wie die anderen Felder mit „Metadaten speichern“ bzw. beim Ablegen
  übernommen. Die **Steuerauswertung** (Extras) zählt abgelegte Belege mit „ja“ unter „Summe
  absetzbar“ und mit „teilweise“ in der eigenen Spalte. Dafür übernimmt das Programm beim Ablegen
  jetzt auch Steuerjahr, Beträge und Kategorie aus dem Detailbereich in die Auswertung; bisher
  blieb sie dadurch meist leer. Belege, die schon vorher abgelegt wurden, erscheinen dort weiter
  nicht.
- **PDF bearbeiten mit LibreOffice Draw** (#335): Im Rechtsklick-Menü der Kachel öffnet **PDF
  bearbeiten (LibreOffice)…** die Datei in LibreOffice Draw, damit sich Text ändern, schwärzen
  oder etwas einfügen lässt. Nach „Exportieren als PDF…“ übernimmt das Programm die neue
  Fassung automatisch und trägt seine Metadaten wieder ein; Strg+Z holt den alten Stand zurück.
  Fehlt LibreOffice, erklärt ein Hinweis den kostenlosen Download. Signierte PDFs werden als
  Kopie daneben abgelegt; verschlüsselte PDFs bleiben geschützt.
- **Vorder- und Rückseiten aus zwei Scans zusammensetzen** (#492): Wer beidseitig bedruckte
  Blätter mit einem Einzug scannt, der nur eine Seite liest, bekommt zwei PDFs: eine mit den
  Vorderseiten (1, 3, 5) und eine mit den Rückseiten des gewendeten Stapels (6, 4, 2). Sind genau
  diese zwei PDFs markiert, steht im Rechtsklick-Menü der Kachel bei „PDFs zusammenfügen“ der
  neue Eintrag **Vorder- und Rückseiten zusammensetzen…**. Ein Fenster zeigt die Seiten in der
  neuen Reihenfolge und fragt, welche Datei die Vorderseiten enthält (vorbelegt: die ältere) und
  ob die Rückseiten in umgekehrter Reihenfolge gescannt wurden (vorbelegt: ja). Das Ergebnis ist
  eine neue PDF im selben Ordner mit den Seiten 1 bis 6; Scanbild und Textebene bleiben
  unverändert. Danach kommt dieselbe Rückfrage wie beim Zusammenfügen, ob die beiden Einzel-PDFs
  in den Papierkorb sollen (Strg+Z holt sie zurück). Fehlen hinten Rückseiten, bleiben die
  letzten Blätter einseitig; hat die Rückseiten-Datei mehr Seiten als die andere, sagt das
  Fenster das und ändert nichts. Signierte und verschlüsselte PDFs werden nicht verwendet.
- **Einstellungen: Einrichtungs-Prompt für beliebige KI-Assistenten** (#462): Unter
  *Einstellungen › Suche › KI-Assistenten (MCP)* kopiert der Knopf **Einrichtungs-Prompt
  kopieren** einen fertigen Text in die Zwischenablage. In einen MCP-fähigen Assistenten
  eingefügt (z. B. OpenClaw, Claude Desktop, Hermes Agent), richtet dieser die PDF-Suche
  selbst ein und prüft sie mit einer Suche. Der Text enthält nur den Startbefehl auf diesem
  Rechner, keine persönlichen Angaben und keine Schlüssel.
- **Hilfe mit KI-Suche: passende Einstellung direkt zeigen** (#336): Fragt man unter
  *Hilfe › Frage zum Programm…* nach einer Einstellung (oder verweist die Antwort darauf),
  erscheint unter der Antwort der Link **In den Einstellungen zeigen: …**. Ein Klick öffnet
  das Einstellungsfenster direkt am passenden Reiter und Feld, rahmt es rot ein und blendet
  den Tooltip als Hinweis darunter ein.
- **Suche: Felder direkt im Suchtext** (#442): Die Suche lässt sich beim Tippen eingrenzen, ohne
  die Filter aufzuklappen, zum Beispiel `Heizkosten steuerjahr:2025 kategorie:Nebenkosten`. Es
  gibt `steuerjahr:`, `kategorie:`, `korrespondent:`, `schlagwort:`, `typ:` (pdf, mail, office,
  md), `jahr:2024` und `datum:2024-03`; auf Englisch gleichwertig `taxyear:`, `category:`,
  `correspondent:`, `tag:`, `type:`, `year:`, `date:`. Groß- und Kleinschreibung ist egal, zwei
  Wörter kommen in Anführungszeichen (`korrespondent:"Stadtwerke Musterstadt"`), und
  `korrespondent:stadtwerke` findet alle Absender, in deren Namen das Wort vorkommt. Das gilt im
  Reiter „Suche“, im Suchfeld oben (Strg+F), in gespeicherten Suchen, in der Browser-Oberfläche,
  im Chat und für KI-Assistenten über MCP. Ein Feld im Suchtext geht dem gleichen Filter der
  Oberfläche vor; die Filter-Knöpfe stellen sich dabei nicht um. Unbekannte Felder bleiben
  normaler Suchtext. Die Hilfe am „?“ neben dem Suchfeld und das Handbuch nennen die Felder.
- **Doppelte Dateien in der ganzen Ablage finden** (#469): Unter *Extras › Doppelte in der
  ganzen Ablage suchen …* durchsucht das Programm die Prüfsummen des Suchindex nach
  inhaltsgleichen Dateien über alle Ordner hinweg (z. B. Kopien in zwei verschiedenen
  Hauptordnern), ohne jede Datei erneut zu lesen. Vor dem Verschieben in den Papierkorb werden
  Größe, Änderungszeit und Inhalt zur Sicherheit noch einmal direkt geprüft; Strg+Z holt
  gelöschte Dateien zurück.
- **Suche: Anhänge einer Mail auf einen Blick** (#384): Eine Mail mit PDF-Anhang trägt in der
  Trefferliste das Zeichen „📎 PDF“. Unter der Ansicht der Mail steht eine Zeile mit Anzahl und
  Namen aller Anhänge. Hat die Mail PDF-Anhänge, gibt es dort und in der Knopfzeile über der
  Mail den Knopf **Anhänge im Scan-Ordner speichern**; er macht dasselbe wie der Eintrag im
  Rechtsklick-Menü, der bleibt. Abgelegt werden wie bisher nur die PDFs, Bilder und andere
  Anhänge bleiben in der Mail. Ein neuer Lauf des Suchindex ist dafür nicht nötig.
- **Suche: Knopf „Im Ordner zeigen“ über dem Treffer** (#387): Die Knopfzeile über der Ansicht
  eines Treffers hat jetzt dieselben Einträge wie das Rechtsklick-Menü, in derselben
  Reihenfolge: Öffnen, Im Ordner zeigen, Im Explorer zeigen, Pfad kopieren. „Im Ordner zeigen“
  öffnet den Ordner des Treffers links im Programm und wählt die Datei aus. Bei Mails gibt es
  den Knopf nicht, bei Dateien, die sich nicht sortieren lassen (z. B. Markdown), ist er grau.
- **Steuerauswertung: Spalte „Summe teilweise absetzbar“** (#367): Belege, die als „teilweise“
  absetzbar markiert sind, zählten bisher still mit 0,00. Jetzt steht ihr Bruttobetrag in einer
  eigenen Spalte, in der Tabelle und in der CSV-Datei. Den absetzbaren Anteil kennt das Programm
  nicht; „Summe absetzbar“ enthält weiter nur die Belege mit „ja“.
- **Fristen aus Dokumenten erkennen und in den Kalender übernehmen** (#393): Unter
  *Einstellungen › Allgemein › KI-Assistent* lässt sich optional „Fristen aus Dokumenten
  erkennen“ einschalten (Standard: aus). Bei der normalen KI-Analyse nennt die KI dann ein im
  Dokument stehendes Fristdatum samt kurzem Grund (z. B. Zahlungsziel, Einspruch bis). Im
  Detailbereich erscheint das Feld **Frist** mit dem Knopf **In den Kalender** (erzeugt eine
  `.ics`-Datei mit Erinnerung am Vortag für das Standard-Kalenderprogramm); im Reiter „Suche“
  gibt es den Filter **Frist in den nächsten 30 Tagen**.
- **Einstellungen: Suchfeld und Reiter „Erweitert“** (#317): Über den Reitern des
  Einstellungsfensters steht jetzt das Feld **Einstellung suchen** (auch mit Strg+F). Es
  durchsucht die Überschriften der Gruppen und die Beschriftungen der Felder aller Reiter, Groß-
  und Kleinschreibung und Umlaute spielen keine Rolle. Ein Klick auf einen Treffer (oder die
  Eingabetaste) öffnet den Reiter, rollt zur Gruppe und rahmt sie kurz ein. Selten gebrauchte
  Gruppen sind aus „Allgemein“ in den neuen Reiter **Erweitert** umgezogen und dort eingeklappt:
  PDF-Analyse-Cache, Windows-Explorer-Integration, Updates, Backup-Erinnerung, Unterstützen und
  Debug / Zurücksetzen. Ein Klick auf die Überschrift klappt eine Gruppe auf. Alle Einstellungen
  behalten ihren Wert und ihre Wirkung.
- **Gelernte Einheiten ansehen und löschen** (#313): Unter **Extras › Gelernte Einheiten...**
  steht jetzt eine Liste aller Zuordnungen, die das Programm beim Ablegen gelernt hat: Einheit
  (Wohnung oder Verbrauchsstelle), Zählernummer bzw. Vertragskonto, Ordner und wie oft dorthin
  abgelegt wurde. Hat sich das Programm einen falschen Ordner gemerkt, entfernt „Löschen“ in der
  Zeile diese Zuordnung nach einer Rückfrage; der Ordner wird für die Einheit dann nicht mehr
  vorgeschlagen. Dokumente und Ordner bleiben dabei unverändert.
- **Mit KI entzifferten Text als Textebene in die PDF schreiben** (#450): Im Ergebnisfenster
  von „Handschrift mit KI entziffern“ gibt es neben „Als Text übernehmen“ jetzt das Kästchen
  **Auch als Textebene in die PDF schreiben** (Standard: an; die Wahl wird gemerkt). Ist es
  gesetzt, legt das Programm den entzifferten Text mit denselben Sicherungen wie im Indexlauf
  (Sicherungskopie, sichtbare Bildprüfung, Strg+Z) als unsichtbare Textebene in die PDF, sodass
  er beim Weitergeben und im Explorer erhalten bleibt. Eine früher selbst aufgelegte Textebene
  wird ersetzt; Seiten mit anderem Text bleiben unverändert.
- **Hänger werden im Protokoll sichtbar** (#407): Reagiert das Fenster länger als 10 Sekunden
  nicht („Keine Rückmeldung“), schreibt das Programm von selbst ins Protokoll, an welcher Stelle
  es gerade steht, und danach, wie lange der Stillstand gedauert hat. Wird das Programm während
  des Stillstands beendet, steht der Eintrag nach dem nächsten Start im Protokoll. Festgehalten
  werden nur Stellen im Programm (Datei, Zeile, Funktion), keine Namen oder Inhalte von
  Dokumenten. Im normalen Betrieb schreibt der Wächter nichts.
- **Eine langsame Datei hält die Vorschläge der anderen nicht mehr auf** (#415): Die
  Texterkennung beim Anklicken hat jetzt eine Zeitgrenze von 3 Minuten je Datei (bisher bis zu
  10 Minuten je Seite). Danach arbeitet das Programm mit dem bis dahin erkannten Text weiter, und
  im Detailbereich steht „Texterkennung dauerte zu lange, Vorschläge ohne Seiten 3 bis 5“. Wer
  eine Datei anklickt, während im Hintergrund gerade eine andere vorab analysiert wird, kommt
  sofort an die Reihe; die unterbrochene Datei stellt sich wieder an. Die Wartezeit auf die
  Antwort der KI zählt nicht zu dieser Grenze.
- **KI-Assistenten sehen die Notiz eines Dokuments** (#398): Die Dokumentensuche für
  KI-Assistenten (MCP) und `pdfsm-dienst suche` zeigen bei einem Treffer die Notiz, die Sie dem
  Dokument gegeben haben, gekürzt mit an. Steht der Suchbegriff nur in der Notiz und nicht im
  Text, sagt die Ausgabe das dazu. „Dokument lesen“ gibt die Notiz ganz aus, als eigene Zeile im
  Kopf, auch im Chat des Programms. Durchsucht wurde die Notiz schon bisher; ein neuer Lauf des
  Suchindex ist nicht nötig.
- **Netzlaufwerke: kein Einfrieren bei nicht erreichbaren Freigaben** (#488): Liegen
  Scan-Ordner, Zielordner oder Suchtreffer auf einem Netzlaufwerk (`Z:\`) oder einer
  Freigabe (`\\server\freigabe`), die gerade nicht antwortet, wartet die Oberfläche nur kurz
  im Hintergrund, statt sekundenlang einzufrieren. Nicht erreichbare Zielordner bleiben
  eingetragen und stehen grau am Ende des Ordnerbaums; sobald das Laufwerk wieder antwortet,
  lädt das Programm sie selbst nach.
- **Zielordner-Suchfeld: Netzwerkpfade eintippen** (#318): Im Suchfeld über dem Ordnerbaum
  lassen sich jetzt auch Netzwerkpfade ab `\\server\freigabe\…` eintippen; solange nur der
  Servername getippt wird, startet noch kein Netzwerkzugriff.
- **KI-Vorschläge in der Sprache der Oberfläche** (#454): Mit englischer Oberfläche schlägt die KI
  Dateiname, Kategorie (Invoice, Contract, Tax …), Zusammenfassung und Begründung jetzt englisch
  vor; bisher kamen sie immer deutsch. Unter **Einstellungen › Allgemein › Sprache der
  KI-Vorschläge** lässt sich das unabhängig von der Oberfläche festlegen: „Wie die Oberfläche“
  (Standard), Deutsch oder English. Die Wahl gilt sofort für neue Vorschläge; schon berechnete
  bleiben, bis unter „Erweitert“ der Cache geleert wird. Ihre Ordnernamen, Schlagwörter und
  Korrespondenten bleiben, wie sie sind, und schon vergebene deutsche Kategorien werden nicht
  umbenannt; die Auswahlliste „Kategorie“ zeigt sie neben den englischen. Das gilt auch für die
  Namen beim Trennen eines Stapels mit KI und für Unterscheidungswörter bei gleichen Namen. Wer
  Deutsch benutzt, merkt keinen Unterschied.
- **Englisches Startbild auf dem Mac** (#359): Ist die Oberfläche englisch, zeigt das Programm
  auf dem Mac beim Start das englische Bild („PDF Sort Meister“ mit englischem Spruch).
- **Englisches Startbild unter Windows** (#359): Wer das Setup auf Englisch durchläuft, bekommt
  das Programm mit dem englischen Startbild. Unter Windows erscheint das Bild, bevor das Programm
  die Sprache kennt; deshalb richtet es sich nach der Sprache des Setups und nicht nach der
  Einstellung im Programm. Wer die Sprache später umstellt, behält das Bild bis zur nächsten
  Installation. Das portable Zip zeigt das deutsche Bild.

### Geändert
- **Schlagwörter: ruhigere Listen, einheitliche Schreibweise** (#314): Fremde PDFs (Handbücher,
  Fachartikel, Formulare) bringen oft eigene Stichwörter mit. Sie stehen nicht mehr in der
  Filterliste „Schlagwort“, in der Vorschlagsliste beim Tippen und in der Auswahl für die KI.
  Dort erscheint ein Schlagwort jetzt, wenn es in mindestens zwei Dokumenten steht oder im
  Programm gespeichert wurde. An den Dateien ändert sich nichts, und die Suche mit
  `schlagwort:` findet auch die übrigen. Außerdem stellt das Programm ein neu getipptes
  Schlagwort beim Speichern auf die schon vorhandene Schreibweise um: Aus
  `steuer/werbungskosten` wird `Steuer/Werbungskosten`, wenn es das schon gibt. Schlagwörter,
  die ein Dokument bereits trägt, bleiben, wie sie sind. Unverändert: Wer das Feld leert und die
  Datei verschiebt, behält die Schlagwörter in der Datei; entfernen geht über „Metadaten
  speichern“.
- **Große Ordner öffnen ohne Stillstand** (#435): Beim Wechsel in einen Ordner mit Hunderten
  PDFs blieb das Fenster bisher stehen, bis alle Kacheln angelegt waren (bei 400 Dateien
  1,5 Sekunden, beim ersten Besuch fast 5). Jetzt erscheinen die ersten Kacheln sofort, die
  übrigen folgen nach und nach, und das Fenster bleibt dabei bedienbar. Die Vorschaubilder
  laden nicht mehr alle gleichzeitig, sondern wenige auf einmal, sichtbare Kacheln zuerst.
  Am Aussehen der Kacheln ändert sich nichts.
- **Bilder in PDF umwandeln: jede Seite im Format DIN A4** (#348): Ein Foto oder Bild wird beim
  Umwandeln auf eine A4-Seite gesetzt, hoch oder quer je nach Bild, eingepasst mit 1 cm Rand.
  Bisher war die Seite so groß wie das Bild, und zusammen mit einer A4-Rechnung entstand ein
  Dokument mit sehr unterschiedlich großen Seiten. Das Bild selbst wird nicht verkleinert oder
  neu gerechnet, die Datei wird dadurch nicht größer. Ein Scan, der schon A4 groß ist, und ein
  entzerrtes Foto eines A4-Briefs bleiben ohne Rand; ein entzerrter Kassenzettel oder ein anderes
  Blatt, das nicht A4 ist, kommt mit Rand auf A4. Schon umgewandelte PDFs ändern sich nicht.
- **Modell-Empfehlung für Ollama nachgemessen** (#465): Für Grafikkarten mit 4 bis unter 10 GB
  empfiehlt der Einrichtungs-Assistent jetzt `gemma4:e2b-it-qat` statt `gemma3:4b` (Download
  4,3 statt 3,4 GB). In einer eigenen Messreihe mit 18 erfundenen deutschen Dokumenten traf es
  Kategorie, Absender und Dateiname deutlich öfter, bei gleicher Geschwindigkeit und weniger
  Grafikspeicher. Dasselbe Modell gilt jetzt auch für Rechner ohne Grafikkarte mit mindestens
  16 GB Arbeitsspeicher (bisher `gemma3:1b`, das in der Messung keinen brauchbaren Dateinamen
  lieferte); nur auf dem Prozessor braucht es rund 19 Sekunden je Dokument. Die übrigen
  Empfehlungen bleiben: `gemma4:12b` ab 10 GB, `gpt-oss:20b` ab 16 GB. Wer schon ein Modell
  eingerichtet hat, behält es; das Programm stellt nichts um. Die Zahlen stehen in
  `docs/MODELL_MESSREIHE_465.md`, das Messwerkzeug in `tools/messreihe_465`.
- **„Am Dokument notiert“ statt „in PDF gespeichert“** (#459): Die Überschrift über den
  Metadaten heißt jetzt „Metadaten (werden am Dokument notiert)“, im Detailbereich und im
  Fenster „Umbenennen“. Die alte Fassung klang, als würde der Inhalt des Dokuments geändert.
  Tatsächlich legt das Programm Betrag, Kategorie, Steuerjahr, Notiz und die übrigen Angaben
  nur als Metadaten zur Datei; was auf den Seiten steht, bleibt unverändert. Ebenso umgestellt:
  die Tooltips der Knöpfe „Metadaten speichern“ und „Umbenennen + Metadaten speichern“, der
  Tooltip des Notizfelds und die Meldung, wenn sich die Angaben nicht ablegen ließen. Auf
  Englisch heißt es „kept with the document“.
- **Umlaute statt „oe/ae/ue“** (#480): In gut hundert Texten stand noch die Umschrift, vor allem
  im Einrichtungs-Assistenten und in den Einstellungen („Keine PDF ausgewaehlt“, „kein API-Key
  noetig“, „Schliessen“). Dort stehen jetzt Umlaute und „ß“ wie im Rest des Programms. Der
  Eintrag im Rechtsklick-Menü des Windows-Explorers heißt „PDF Sortier Meister von hier öffnen“;
  wer ihn schon eingerichtet hat, bekommt die neue Schreibweise beim nächsten Programmstart von
  selbst. Die englische Oberfläche ist unverändert.
- **Rechtsklick-Menü der Kacheln geordnet** (#354): Die Einträge stehen jetzt in fünf Gruppen,
  durch Trennlinien getrennt: ansehen (Öffnen, Im Explorer anzeigen, Pfad kopieren), Datei
  (Umbenennen, Verschieben, Kopie erstellen), Seiten (Zusammenfügen, Trennen,
  KI-unterstütztes Trennen, Seiten bearbeiten, Drehen), Texterkennung (OCR neu, OCR wiederholen
  mit …, Handschrift entziffern) und ganz unten Löschen. „PDFs zusammenfügen“ steht damit nicht
  mehr zuoberst, sondern bei den anderen Einträgen, die die Seiten ändern. Es gibt keine neuen
  Untermenüs, und kein Eintrag ist entfallen.
- **Kopfzeile über den Kacheln aufgeräumt** (#342): Die beiden Knöpfe links neben „PDFs in: …“
  sind weg, der Ordnername beginnt am linken Rand. „Nach oben“ entfällt, weil die Zeile
  „.. übergeordneter Ordner“ direkt darunter dasselbe tut. „Zurück“ (⬅) steht jetzt rechts in
  dieser Zeile; ohne vorherigen Ordner ist der Knopf grau. Die Tastenkürzel Alt+Links und
  Alt+Hoch und die Einträge im Menü „Ansicht“ bleiben. Ist die linke Spalte schmal, stehen die
  beiden Auswahlfelder (Kachelgröße und Reihenfolge) in einer zweiten Zeile unter dem
  Ordnernamen. So sind Ordnername, Anzahl und beide Auswahlfelder auch bei der kleinsten
  Spaltenbreite ungekürzt lesbar, auf Deutsch und auf Englisch. Bei breiter Spalte bleibt die
  Kopfzeile einzeilig und so hoch wie bisher.

### Behoben
- **Steuerjahr bei Jahresabrechnungen ohne KI** (#541): Eine „Jahresabrechnung Strom 2025“ vom
  Januar 2026 bekam ohne KI das Steuerjahr 2026. Jetzt zählen auch Jahres-, Neben-, Betriebs- und
  Heizkostenabrechnungen mit Jahreszahl, „Abrechnungsjahr 2025“ und ein Abrechnungszeitraum über
  ein ganzes Kalenderjahr als Bezugsjahr; der Jahresordner-Vorschlag folgt.
- **KI-Vorschläge gegen den Text geprüft: Netto und Einheit** (#542): Kleine Modelle nahmen eine
  Einzelzeile wie „Verbrauch 1.116,63 EUR“ als Nettobetrag und die Anschrift des Absenders als
  Einheit. Netto bleibt jetzt nur, wenn das Dokument einen Nettobetrag ausweist oder Brutto und
  Netto zu einem üblichen Steuersatz passen. Nennt das Dokument eine Verbrauchsstelle oder
  Lieferanschrift, gilt diese; eine Einheit nur aus dem Briefkopf fällt weg.
- **Nach dem Einrichtungs-Assistenten sofort die PDFs** (#543): Direkt nach „Fertig“ stand
  mitunter „Kein Scan-Ordner ausgewählt“, bis man „Aktualisieren“ klickte. Das Programm lädt
  jetzt wie beim normalen Start und wählt die erste PDF gleich aus. Ein zweiter Programmstart
  während eines langsamen ersten öffnet kein zweites Programm mehr.
- **Jahreswechsel-Vorschlag auch bei Jahreszahl im Zielordner oder darüber** (#513): Trug der
  Zielordner, ein Ordner darüber oder der Benutzername eine Jahreszahl (z. B. „Archiv 2015“),
  bot das Programm für ein Dokument von 2026 „Steuer 2026“ nicht an, sondern weiter
  „Steuer 2025“. Jetzt bleibt alles oberhalb des Zielordners unverändert, und nur die Ordner
  darunter wechseln das Jahr („Archiv 2015\Steuer 2026“). Ist der Zielordner selbst ein
  Jahresordner wie „Steuer 2025“, wird auch „Steuer 2026\Werbungskosten 2026“ vorgeschlagen:
  bestehend, wenn „Steuer 2026“ schon Zielordner ist, sonst als „➕ neu“; beim Anlegen kommt
  „Steuer 2026“ dann gleich in die Zielordner.
- **Protokolldatei vollständig, ohne Schlüsselteile** (#512): Meldungen aus mehreren
  Programmteilen (u. a. KI-Trennen, Seiten bearbeiten, Doppelte Dateien, Stapel-Ablage,
  Korrespondenten, Ordner-Beobachtung, Detailbereich) landeten bisher nicht in
  `pdf_sortier_meister.log` und fehlten damit in Fehlerberichten. Lehnt OpenAI den API-Key beim
  Namensvorschlag ab, heißt die Meldung jetzt „Ungültiger OpenAI API-Key.“ wie beim
  Ordnervorschlag, statt den gekürzten Schlüssel zu zeigen. Teile von API-Schlüsseln
  (`sk-…`) werden im Protokoll grundsätzlich durch `sk-***` ersetzt.
- **Englische Oberfläche: deutsche Reste bereinigt** (#485): Im Einrichtungs-Assistenten („PDF
  Collection“ statt „PDF-Sammlung“, „unknown“ statt „unbekannt“ beim Grafikspeicher), im
  Detailbereich („e.g. 3.5.24“) und bei der Laufzeit-Anzeige der KI („for …“) erschienen auf
  Englisch noch deutsche Texte. Das englische README nennt jetzt durchgehend den Namen **PDF
  Sortmeister**.
- **Mausrad verstellt beim Scrollen keine Einstellungen mehr** (#381): Stand der Mauszeiger
  beim Scrollen im Einstellungsfenster über einem Auswahl- oder Zahlenfeld (z. B. „Öffnen mit“),
  drehte das Mausrad dessen Wert weiter, statt die Seite zu rollen. Jetzt rollt die Seite; ein
  Feld folgt dem Mausrad nur noch, wenn es vorher angeklickt wurde. Das gilt für alle Reiter der
  Einstellungen und für das Feld „Kategorie“ im Detailbereich.
- **Chat: Dokumente ohne Steuerjahr oder Betrag wurden übersehen** (#464): Stand in der Frage
  eine Jahreszahl („Stromrechnung 2024“) oder ein Betrag („49,99 Euro“), suchte der Chat vorab
  nur unter Dokumenten, bei denen dieses Steuerjahr bzw. ein passender Betrag gespeichert ist.
  Dokumente ohne diese Angabe, oder mit falsch erkanntem Wert, fand er nicht, obwohl sie da
  sind. Jetzt füllt der Chat mit den übrigen Treffern auf, wenn die gefilterte Suche zu wenig
  ergibt; Dokumente mit passendem Jahr oder Betrag stehen weiter vorn. Sucht das Sprachmodell
  selbst mit dem Filter Steuerjahr und findet nichts, bekommt es gleich die Treffer ohne
  diesen Filter, mit einem Vermerk. Beim Absender war das schon so (#264). Wer das Jahr
  ausdrücklich als Feld tippt (`steuerjahr:2024`, #442), bekommt in der Suche vorab weiter nur
  Dokumente mit genau diesem Steuerjahr.
- **Ollama: keine aufblitzenden Konsolenfenster mehr** (Windows): Hatte PDF Sortier Meister den
  Ollama-Server selbst gestartet, öffnete sich bei jedem Laden eines Modells kurz ein
  Konsolenfenster und nahm dem gerade benutzten Programm den Fokus. Der Server läuft jetzt
  ganz unsichtbar.
- **Trennen: Rückfrage, wenn nur einzelne Seiten herausgeholt wurden** (#463): Wer bei „Nach
  dem Trennen eines PDFs“ einmal „Ja, immer in den Papierkorb“ gemerkt hatte, bekam auch bei
  „Bestimmte Seiten extrahieren“ keine Frage mehr. Das Original ging dann ohne Rückfrage in
  den Papierkorb, obwohl die übrigen Seiten in keiner neuen Datei standen. Jetzt fragt das
  Programm in diesem Fall jedes Mal, mit dem Hinweis, dass die übrigen Seiten dann nur noch
  im Papierkorb liegen. Diese Frage hat kein Kästchen „Nicht mehr fragen“. Ein gemerktes
  „Nein“ gilt weiter, und wer alle Seiten trennt, merkt keinen Unterschied.
- **Chat mit Ollama: Antworten falsch oder leer bei Ollamas Standardeinstellung** (#489): Das
  Programm gab Ollama keine Kontextgröße mit. Mit Ollamas Standard von 4096 Token passte der
  Prompt des Chats samt den gefundenen Dokumenten nicht hinein: Ollama lehnte die Anfrage ab
  oder schnitt sie still ab, und die Antwort war falsch oder blieb leer. Jetzt stellt das
  Programm die Kontextgröße selbst passend ein, für den Chat und für das Sortieren. Es rechnet
  mit festen Stufen (8192, 16384, 32768 Token), damit Ollama das Modell nicht ständig neu lädt,
  und richtet die Obergrenze nach Grafikspeicher bzw. Arbeitsspeicher. Wer in Ollama selbst
  einen größeren Kontext eingestellt hat (`OLLAMA_CONTEXT_LENGTH`), behält ihn. Reicht auch die
  Obergrenze nicht, lässt der Chat lieber vorab gefundene Dokumente weg oder kürzt gelesene
  Texte, statt einen abgeschnittenen Prompt zu schicken. Lehnt Ollama trotzdem ab, steht im
  Chat, dass die Anfrage zu lang für das Modell ist. Ollama Cloud und die anderen Anbieter
  sind unverändert.
- **Standardknöpfe auf Deutsch** (#410): In der deutschen Oberfläche hießen die Knöpfe vieler
  Rückfragen „Yes“, „No“, „Cancel“, „Save“ oder „Discard“. Jetzt steht dort „Ja“, „Nein“,
  „Abbrechen“, „Speichern“, „Verwerfen“. Auch das Rechtsklick-Menü der Eingabefelder
  („Kopieren“, „Einfügen“ …) ist deutsch, und in den Menüs steht bei den Tastenkürzeln „Strg“
  statt „Ctrl“. In der englischen Oberfläche bleibt alles englisch.
- **Steuerauswertung: Beträge mit Komma** (#366): Bei deutscher Oberfläche stehen die Beträge in
  der Tabelle und in der CSV-Datei jetzt mit Komma (`1190,00`), damit ein deutsches Excel sie als
  Zahlen liest. Bei englischer Oberfläche bleibt der Punkt.
- **Gestartete Programme halten den Programmordner nicht mehr fest** (#466): Ollama, das
  Mail-Programm, der Browser und andere Programme, die PDF Sortier Meister startet, liefen
  bisher mit dem Programmordner als Arbeitsordner weiter. Solange sie offen waren, konnte ein
  Update oder die Deinstallation den Ordner nicht ersetzen oder löschen. Sie starten jetzt im
  Benutzerordner.
- **Englische Oberfläche: Namen der Dateinamen-Vorlagen übersetzt** (#479): Unter
  Einstellungen › Dateinamen standen die eingebauten Vorlagen („Rechnungen & Belege“, „Akten &
  Projekte“ …) auch in der englischen Oberfläche auf Deutsch. Jetzt heißen sie dort „Invoices &
  receipts“, „Case files & projects“ usw., auch in der Begründung hinter einem Namensvorschlag
  („Pattern: Invoices & receipts“). Selbst gespeicherte Muster behalten ihren Namen, in der
  deutschen Oberfläche ändert sich nichts.
- **Protokolldatei ohne Antworten der KI** (#478): README und die Vorlage „Fehler melden“ sagen
  zu, dass die Protokolldatei Dateinamen, aber keine Dokumentinhalte enthält. Konnte das Programm
  beim KI-unterstützten Trennen die Antwort der KI nicht lesen, gab es bisher bis zu 500
  Zeichen dieser Antwort ins Protokoll, und darin können Absender oder Betreff stehen. Jetzt
  steht dort nur noch, wie lang die Antwort war und woran es lag. Bei der Durchsicht aller
  Protokollzeilen sind vier weitere Stellen angepasst: scheitert die KI beim Angleichen oder
  Unterscheiden von Namen im Stapel oder bei „KI fragen“ für einen Ordner, steht der Fehlertext
  nur noch in der Meldung am Bildschirm; beim Zusammenführen von Korrespondenten nennt das
  Protokoll die Namen nicht mehr; und Fehlermeldungen der Datenbank enthalten die gespeicherten
  Werte (Absender, Zusammenfassung) nicht mehr. Alte Protokolldateien bleiben, wie sie sind.
- **Build-Protokoll ohne Fehlalarm** (#455): Beim Bauen des Programms stand im Protokoll
  `ERROR: Hidden import 'sklearn.neighbors._typedefs' not found`, obwohl nichts fehlte. Der
  veraltete Eintrag ist aus der Bauanleitung gestrichen; am fertigen Programm ändert sich nichts.
- **Verschieben wartet nicht mehr auf das Lernen im Hintergrund**: Kurz nach dem Verschieben
  einer Datei lernt das Programm im Hintergrund aus der Entscheidung. Wer genau in diesem Moment
  die nächste Datei verschob, musste warten, bis das Lernen fertig war. Jetzt geht das
  Verschieben sofort weiter, das Gelernte wird beim nächsten Durchgang berücksichtigt.
- **Scan-Ordner: neue und verschwundene Dateien gleichmäßiger nachgeführt**: Unter Windows war
  die Zeitscheibe, in der die Ansicht viele neue Dateien übernimmt, wegen einer groben Uhr
  zufällig zwischen 0 und 16 ms lang. Sie ist jetzt immer 15 ms.
- **Suchindex: hängende Datei sauber beendet**: Bleibt das Lesen einer Datei hängen, beendet
  der Suchindex die Arbeitsprozesse und wartet jetzt kurz (höchstens 5 Sekunden), bis sie
  wirklich weg sind, bevor er mit neuen weitermacht.

### Intern
- **Tests lassen die eigenen Programmdaten in Ruhe** (#408): Wer die Tests auf einem Rechner
  laufen ließ, auf dem das Programm auch benutzt wird, bekam tausende Zeilen aus den Tests ins
  eigene Protokoll, und einige Tests lasen die eigene Konfiguration. Jetzt arbeitet jeder Test
  in einem eigenen, leeren Datenordner; ein Zugriff auf den echten Ordner oder ein Schreiben in
  die Registry lässt den Test scheitern. Dafür gibt es die Umgebungsvariable `PDFSM_DATA_DIR`,
  die den Datenordner des Programms verlegt. Ohne sie ändert sich am Programm nichts.
- **Wackelnde Tests beruhigt** (#399): Mehrere Tests fielen nur auf einem belasteten Rechner
  oder je nach Reihenfolge. Das Hauptfenster der Tests lädt nicht mehr 100 ms nach dem Start von
  selbst nach, die Anzeige „KI arbeitet … seit“ beginnt in jedem Test neu, und drei Wartezeiten
  sind großzügiger. Hängt ein Test länger als fünf Minuten, schreibt pytest die Stelle in die
  Ausgabe; ein Lauf auf GitHub endet spätestens nach 30 Minuten. Am Programm ändert sich nichts.
- **Tests laufen auch unter Linux** (#434): Die automatischen Tests auf GitHub laufen jetzt
  zusätzlich auf Ubuntu, mit Tesseract für Deutsch und Englisch. Ein Linux-Paket gibt es damit
  noch nicht. Ein Test zeigt dort einen echten Fehler der Dokumentensuche (Groß- und
  Kleinschreibung in Pfaden) und ist unter Linux als bekannter Fehler markiert.
- **Drei wackelnde Tests und ihre Ursachen behoben** (#399): Ein Test des Suchindex fiel unter
  Linux etwa jedes zweite Mal, je einer fiel selten unter macOS und Windows. Die Ursachen lagen
  im Programm (siehe „Behoben“: Lernen im Hintergrund, Zeitscheibe im Scan-Ordner, Beenden der
  Arbeitsprozesse des Suchindex). Die Tests legen ihre Dateien außerdem in einem eigenen
  Temp-Ordner je Lauf ab: Mehrere Läufe gleichzeitig stören sich nicht mehr, und die Tests zu
  Jahresordnern fallen nicht mehr, wenn der Temp-Ordner von pytest eine Nummer wie 2033 trägt.

## [0.33.0] - 2026-11-30

### Neu
- **Frage zum Programm im Chat** (#365, zweiter Teil): **Hilfe › Frage zum Programm…** öffnet
  den Chat. Über dem Eingabefeld steht dann „Frage zum Programm“, und die Antwort stützt sich
  auf das Handbuch statt auf die eigenen Dokumente. Unter der Antwort stehen Kapitel und
  Abschnitt als Quelle; ein Klick darauf öffnet das Handbuch an dieser Stelle. Ohne
  eingerichtete KI zeigt der Chat die passende Stelle des Handbuchs als Text. Das ✕ in der
  Zeile beendet das, danach gelten Fragen wieder den Dokumenten.
- **Kachel zeigt: Das Dokument gibt es schon woanders** (#429): Liegt eine Datei aus der
  PDF-Liste mit genau demselben Inhalt schon in einem anderen Ordner, trägt ihre Kachel oben
  links ein gelbes Zeichen aus zwei versetzten Blättern. Der Tooltip der Kachel nennt den Ort.
  So sieht man es, bevor man Ziel und Namen prüft, und nicht erst beim Ablegen im Fenster
  „Datei schon vorhanden“. Das Programm sieht dafür im Hintergrund im Suchindex nach, der
  Ordnerwechsel wartet nicht darauf; das Zeichen erscheint kurz nach dem Öffnen des Ordners.
  Ohne Suchindex gibt es das Zeichen nicht. Wer den „Hinweis bei doppelten Dateien“ in den
  Einstellungen abgeschaltet hat, bekommt auch dieses Zeichen nicht.
- **Handbuch im Programm** (#365, erster Teil): **Hilfe › Handbuch** (oder `F1`) öffnet ein
  Handbuch in der Sprache der Oberfläche, auf Deutsch und Englisch. Links stehen die Kapitel
  (Erste Schritte, Ordner, Sortieren, Stapeln und Trennen, Suche und Chat, KI-Anbieter,
  Einstellungen, Tastenkürzel, häufige Fragen), rechts der Text; das Feld oben sucht im ganzen
  Handbuch, „Weitersuchen“ springt zur nächsten Fundstelle, auch im nächsten Kapitel. Das geht
  ohne KI und ohne Internet. Ein Abschnitt erklärt, was mit alten PaperPort-Dateien (`.max`)
  zu tun ist.
- **Vorgeschlagenes Ziel im Ordnerbaum zeigen** (#427): Rechtsklick auf eine Kachel unter
  „Vorgeschlagene Ziele“ bietet „Im Baum zeigen“. Der Ordnerbaum darunter springt zu diesem
  Ordner, klappt ihn auf und stellt ihn oben ins Bild, auch wenn er tief verschachtelt oder weit
  unten liegt. So sieht man seine Unterordner und kann das Dokument hineinziehen. Hat der Ordner
  keine Unterordner, wird er nur markiert.
- **Vorgeschlagenes Ziel: Unterordner im Rechtsklick-Menü** (#344): Rechtsklick auf eine Kachel
  unter „Vorgeschlagene Ziele“ zeigt unter „Unterordner“ die Unterordner dieses Ziels. Ein Klick
  auf einen davon verschiebt die ausgewählte Datei direkt dorthin, wie ein Klick im Ordnerbaum.
  Ganz unten legt „Neuer Unterordner…“ einen Ordner an und legt die ausgewählte Datei hinein. Ist
  links nichts ausgewählt, sind die Unterordner ausgegraut; anlegen geht trotzdem.
- **Aus der Suche direkt in den Chat** (#351): Neben „Suchen“ im Reiter „Suche“ steht der Knopf
  „Im Chat fragen“. Er wechselt in den Chat und nimmt den Suchtext ins Eingabefeld mit. Sieht der
  Suchtext nach einer Frage aus (Fragezeichen am Ende oder ein ganzer Satz mit „Wie“, „Wann“,
  „Welche“ …), erscheint darunter „Diese Frage im Chat stellen“: Ein Klick stellt die Frage gleich
  im Chat. Fragen aus der Suche gelten der ganzen Sammlung, nicht einer gerade ausgewählten PDF.

### Geändert
- **Trennlinien rasten beim Loslassen ein** (#341): Die Linie zwischen „Vorgeschlagene Ziele“ und
  dem Ordnerbaum springt nach dem Ziehen auf eine ganze Reihe von Vorschlagskacheln, es bleibt
  keine halb abgeschnittene Reihe. Wer sie bis unter die letzte Reihe zieht, bekommt genau die
  passende Höhe für alle Vorschläge ohne leeren Streifen darunter, wie nach einem Doppelklick.
  Die Linie zwischen der linken Spalte und der Mitte rastet so ein, dass links eine ganze Zahl von
  Kachelspalten Platz hat: keine halbe Kachel und kein leerer Streifen neben der letzten Spalte.
  Die kleinste Breite links bleibt 300 px.
- **Der Hauptreiter heißt jetzt „Sortieren“** (#385): Der erste Reiter im Hauptfenster mit
  Kacheln, Angaben, Vorschau und Zielordnern hieß bisher „Vorschau“ (englisch „Preview“), obwohl
  dort sortiert wird. Er heißt jetzt „Sortieren“ (englisch „Sort“). Die Auswahl der Reihenfolge
  über den Kacheln heißt für Bildschirmleser entsprechend „Reihenfolge“ (englisch „Order“).
- **„Zuletzt verschoben nach“ zeigt den ganzen Ordnernamen** (#428): Der Hinweis in der
  Statusleiste nutzt den freien Platz und kürzt erst, wenn das Fenster wirklich zu schmal ist,
  dann in der Mitte, sodass eine Jahreszahl am Ende sichtbar bleibt. Davor steht der Ordner
  darüber („Steuer 2025 › Quittungen“), so sind gleichnamige Ordner in verschiedenen Jahren zu
  unterscheiden. Ändert sich der Hinweis, leuchtet er kurz gelb auf wie mit einem Textmarker und
  verblasst nach gut zwei Sekunden von selbst.
- **„Zuletzt verschoben nach“ merkt sich auch ganze Ordner und Kopien** (#312): Wer einen ganzen
  Ordner verschiebt oder kopiert oder „Hierhin kopieren“ benutzt, findet das Ziel jetzt ebenfalls
  im Hinweis in der Statusleiste und unter Ansicht › Zuletzt verschoben nach. Ein Klick öffnet
  den Ordner und markiert die Dateien, die direkt darin liegen. „Rückgängig“ beim Ordner nimmt
  das Ziel wieder heraus.

### Verbessert
- **Man sieht, wo das gezeigte Dokument liegt**: Oben in der Mitte steht unter „Original:“ jetzt
  auch der Ordner der ausgewählten Datei. Zeigt die Vorschau die Quelle einer Chat-Antwort,
  nennt die Leiste darüber deren Ordner („Liegt in: …“), ein Knopf 📂 zeigt die Datei im
  Explorer. Im Chat links steht oben, welches Dokument die Vorschau gerade zeigt und in welchem
  Ordner es liegt; über 📂 lässt sich der Ordner links unter „PDFs“ oder im Explorer öffnen.
- **Erster Klick nach dem Start ohne lange Wartezeit**: Beim Start ist die erste Datei gleich
  ausgewählt. Dabei las das Programm bisher die Aufklapplisten für Schlagwörter und Kategorien
  aus dem Suchindex und das Fenster hing, bei einem großen Index 10 bis 40 Sekunden. Die Listen
  werden jetzt beim Start im Hintergrund geladen; bis sie da sind, bleiben die Aufklapplisten
  kurz leer, die Felder lassen sich trotzdem sofort ausfüllen. Das Log nennt für einen
  langsamen Klick jetzt die einzelnen Schritte im Detailbereich („Detail … ms“).
- **Chat nutzt die ganze Breite** (#350): Antworten, Fehlermeldungen und Treffer gehen jetzt über
  die ganze Breite der Spalte, statt nach etwa der Hälfte umzubrechen. Die eigene Frage bleibt
  rechts als Blase, darf aber breiter werden; auch die Arbeitsschritte brechen erst am Rand um.
- **Suchfeld oben und Reiter „Suche“ zeigen denselben Text** (#349): Wer oben in der
  Werkzeugleiste ins Feld „Suche:“ tippt, landet wie bisher im Reiter „Suche“, schreibt aber oben
  weiter; das große Suchfeld im Reiter zeigt Buchstabe für Buchstabe dasselbe. Tippt man stattdessen
  im Reiter weiter oder lädt dort eine gespeicherte Suche, steht derselbe Text auch oben. Bisher blieb
  oben nur der Anfang des Worts stehen.

### Behoben
- **Hinweisfelder auch, wenn das Fenster nicht vorne ist** (#388): Zeigt man mit der Maus auf
  einen vorgeschlagenen Zielordner, auf den Ordnerbaum oder einen Knopf, erscheint das
  Hinweisfeld (zum Beispiel mit dem vollen Pfad) jetzt auch dann, wenn gerade ein anderes
  Programm aktiv ist, etwa ein Aufnahmeprogramm. Bisher kam es nur bei aktivem Fenster.
- **Selbst gestartetes Ollama zeigt alle Modelle** (#440): Läuft Ollama noch nicht, startet das
  Programm unter Windows und macOS jetzt die Ollama-App (wenn installiert) statt direkt
  `ollama serve`. Die App bringt ihre Einstellungen mit; ein dort verlegter Modellordner gilt
  damit auch, und die Modellauswahl zeigt wieder alle installierten Modelle. Ohne App wie bisher
  `ollama serve`; wer dann einen verlegten Modellordner hat, setzt `OLLAMA_MODELS` (Hinweis in
  der README).
- **„Ollama starten“ meldet keinen falschen Fehlschlag mehr** (#432): Der Knopf im Fenster
  „Hintergrund-Analyse“ wartet jetzt bis zu 30 Sekunden statt 10 auf Ollama, und zwar im
  Hintergrund: Die Statusleiste zeigt „Ollama wird gestartet …“, das Programm bleibt bedienbar
  (kein Wartezeiger mehr). Kommt die Fehlermeldung trotzdem und antwortet Ollama kurz danach doch
  noch, verschwindet die Meldung von selbst, und die KI legt los.
- **„Hintergrund-Analyse“ widerspricht sich nicht mehr, wenn Ollama wieder läuft** (#431): Lief
  Ollama zwischendurch nicht, blieb der Fehler „Ollama läuft nicht“ gemerkt, bis wieder eine
  Analyse gelang, auch wenn Ollama längst antwortete. Jetzt verschwinden der Fehler und die
  Warnung in der Statusleiste, sobald Ollama wieder antwortet (spätestens nach einer Minute,
  beim Öffnen des Fensters sofort), und die liegen gebliebenen PDFs werden neu angefragt. Ein
  fehlendes oder abgestürztes Modell bleibt dagegen gemeldet. Nach einem gescheiterten
  Selbststart stand außerdem fälschlich „Ollama ist unvollständig installiert“ da; jetzt heißt es
  richtig „Ollama läuft nicht“.
- **Statusleiste: KI-Anzeige und Text daneben öffnen dasselbe Fenster** (#430): Ein Doppelklick
  auf die KI-Anzeige rechts unten („LLM: …“, auch mit Warnzeichen) öffnet jetzt wie der Text
  daneben das Fenster „Hintergrund-Analyse“ mit Erklärung und „Ollama starten“. Zu den
  Einstellungen geht es dort über „Einstellungen öffnen“. Das X oben rechts am Fenster ist nicht
  mehr ausgegraut; X und Esc schließen es wie „OK“.
- **Nach einer Pause wieder „Modell wird geladen“ statt einer zu kurzen Schätzung** (#436): Ollama
  nimmt das Modell nach fünf Minuten ohne Anfrage aus dem Speicher; der nächste Aufruf dauert dann
  wieder ein bis zwei Minuten. Bisher zeigte die Statusleiste trotzdem „ca. … s“, man dachte, es
  hängt. Jetzt fragt das Programm vor jedem Aufruf kurz bei Ollama nach, ob das Modell noch
  geladen ist, und zeigt sonst den Lade-Hinweis. Außerdem zählt nur noch eine echte Antwort des
  Modells als „geladen“, nicht der Rückfall auf die eigenen Regeln.
- **Selbst gebautes Windows-Paket: Verschlüsselung (SSL) lädt wieder** (#441): Beim Bauen mit
  `build.bat` konnte eine ältere Verschlüsselungs-Bibliothek aus der mitgelieferten
  Texterkennung (Tesseract) die des Python ersetzen. Dann startete der MCP-Server der
  Dokumentensuche nicht, und alles mit Internetverbindung (Cloud-KI, Aktualisierungsprüfung)
  konnte ausfallen. Der Build nimmt jetzt immer die Bibliothek des Python; der Rauchtest prüft
  das. Die bei GitHub gebauten Pakete waren nicht betroffen.

## [0.32.0] - 2026-11-26

### Neu
- **Dokumentensuche in Hermes Agent mit einem Klick einrichten** (#417): Unter Einstellungen ›
  Suche › KI-Assistenten (MCP) gibt es eine Zeile „Hermes Agent“ mit Status und Knopf
  „Einrichten“. Der Knopf trägt den Dienst „pdfsuche“ über Hermes selbst (`hermes mcp add`) in
  dessen Konfiguration ein; andere Einträge bleiben erhalten, vorher entsteht eine
  Sicherungskopie der `config.yaml`. Desktop-App und Kommandozeile von Hermes nutzen dieselbe
  Konfiguration. Danach in Hermes eine neue Sitzung beginnen oder `/reload-mcp` eingeben. Ist
  Hermes nicht installiert, bleibt der Knopf ausgegraut.
- **Suche: Treffer nach dem Datum im Dateinamen sortieren** (#352): Die Auswahl „Sortierung“ im
  Reiter „Suche“ kennt jetzt wie die Kacheln „Datum im Namen: neueste zuerst“ und „Datum im
  Namen: älteste zuerst“. Maßgeblich ist ein Datum wie `2024-03-01` am Anfang des Namens; Treffer
  ohne ein solches Datum reihen sich nach ihrem Dateidatum (bei Mails nach dem Maildatum) ein.

### Geändert
- **Nach dem Ordnerwechsel ist gleich eine Datei ausgewählt** (#340): Wer links in einen anderen
  Ordner wechselt (Baum, Favorit, Pfadzeile, Ordnerkachel, „Zurück“, „Nach oben“), sieht sofort die
  erste Datei des Ordners mit Vorschau, Angaben und Zielvorschlägen. In der Mitte steht nicht mehr
  die Datei aus dem vorigen Ordner. War in diesem Ordner vorher genau eine Datei ausgewählt, wird
  bei der Rückkehr wieder diese ausgewählt und die Liste dorthin gerollt; gibt es sie nicht mehr,
  ist es die erste. Das gilt bis zum Beenden des Programms. Ein leerer Ordner leert die Mitte.

### Verbessert
- **Klare Meldungen zu Ollama** (#390): Fehlt das eingestellte Modell, sagt das Fenster
  „Hintergrund-Analyse“ (Doppelklick auf die Statusleiste) jetzt getrennt, ob Ollama läuft, und
  nennt die installierten Modelle. Ein Knopf übernimmt eines davon; umgestellt wird erst nach dem
  Klick. Läuft Ollama nicht, gibt es dort den Knopf „Ollama starten“ (oder, wenn Ollama nicht
  gefunden wird, einen Satz, wie man es startet). In den Einstellungen zeigt die Modellauswahl bei
  laufendem Ollama die installierten Modelle; ein gespeichertes Modell, das es nicht mehr gibt,
  steht dort rot als „(nicht installiert)“.
- **Erste Analyse mit lokaler KI** (#343): Beim ersten KI-Aufruf nach dem Start lädt Ollama
  (ebenso LM Studio und Strata) das Modell erst in den Speicher; das dauert ein bis zwei Minuten.
  Statusleiste, Chat und der Knopf „KI-Metadaten neu generieren“ sagen das jetzt („Modell wird
  geladen …“) statt einer zu kurzen Schätzung wie „ca. 7 s“. Derselbe Hinweis steht in den
  Einstellungen beim Anbieter Ollama.
- **Scanprogramm leichter hinterlegen** (#338): Unter *Einstellungen → Allgemein → Scannen* gibt
  es neben „Durchsuchen…“ den Knopf „Vorschläge“. Er zeigt die Scanprogramme, die auf dem Rechner
  gefunden wurden (z. B. VueScan, NAPS2, PaperPort, Epson Scan, Windows-Fax und -Scan); ein gerade
  laufendes steht ganz oben. „Durchsuchen…“ beginnt unter Windows im Startmenü und nimmt auch
  Verknüpfungen an; eingetragen wird dann das Programm, auf das die Verknüpfung zeigt.
- **Nach „Jetzt scannen“ gleich beim neuen Scan** (#339): Unter *Einstellungen → Allgemein →
  Scannen* gibt es das Feld „Neue Scans landen in:“ für den Ordner, in dem das Scanprogramm
  speichert. Ist es leer, fragt „Jetzt scannen“ einmal danach. Steht man gerade in einem anderen
  Ordner, fragt der Knopf, ob er in den Scan-Ordner wechseln soll; mit dem Kästchen „Künftig immer
  automatisch wechseln“ entfällt die Frage. Zurücknehmen lässt sich das in den Einstellungen
  („Nach ‚Jetzt scannen‘ immer automatisch in diesen Ordner wechseln“). Erscheint danach der neue
  Scan, wird er ausgewählt und angezeigt, mit Vorschau und Vorschlägen. Das gilt einmal je Klick
  auf „Jetzt scannen“, auch wenn das Scanprogramm schon lief. Wer inzwischen in einen anderen
  Ordner gewechselt oder mehrere Dateien markiert hat, wird nicht aus seiner Arbeit gerissen.
- **Chat zeigt seine Quelle immer** (#355): Nach einer Antwort erscheint das Dokument, auf das
  sie sich hauptsächlich stützt, jetzt auch dann in der Vorschau, wenn links eine PDF ausgewählt
  ist. Die Auswahl und ihre Felder bleiben stehen; über der Vorschau nennt eine Leiste die Quelle,
  und der Knopf „Zurück zur ausgewählten PDF“ (oder ein Klick auf die ausgewählte Kachel) zeigt
  wieder die eigene PDF.

### Behoben
- **Chat: Absturz des lokalen Modells verständlich gemeldet** (#356): Stürzt das Modell während
  einer Chat-Frage ab, steht der Grund jetzt als eigene, vollständig lesbare Zeile im Verlauf:
  dass das Modell abgestürzt ist, meist weil der Grafikspeicher nicht reicht, und was hilft
  (kleineres Modell wählen oder Ollama neu starten). Bisher stand dort nur eine abgeschnittene
  englische Meldung am unteren Rand. Kommt trotzdem eine Antwort, steht darunter, dass sie ohne
  eigene Suche der KI in den Dokumenten entstanden ist. Die technische Meldung zeigt der Tooltip.
- **Ollama: Absturz des Modells wird einmal von selbst wiederholt**: Stürzt bei Ollama das Modell
  während einer Anfrage ab (häufig beim ersten Laden direkt nach dem Start von Ollama), versucht
  das Programm es nach zwei Sekunden einmal erneut; Ollama startet das Modell dabei frisch. Bisher
  blieb die Anfrage mit einer englischen Meldung („error reading llama-server response …“)
  stehen, und der Hinweis dazu riet fälschlich, Ollama neu zu installieren. Scheitert auch der
  zweite Versuch, heißt es jetzt richtig, dass das Modell abgestürzt ist. Startet das Programm
  Ollama selbst, schreibt es dessen Ausgabe in `ollama_server.log` im Log-Ordner, damit sich ein
  Absturz nachlesen lässt.
- **KI-Fehler im Metadaten-Bereich verständlich**: Scheitert „KI-Metadaten neu generieren“ am
  Anbieter, steht über den Feldern jetzt derselbe verständliche Satz wie in Statusleiste und Chat
  (was los ist und was hilft) statt der technischen Meldung. Die technische Meldung zeigt der
  Tooltip.
- **Nicht lesbare Dateien sagen, was los ist** (#414): Statt „Fehler beim Laden“ steht auf der
  Kachel jetzt der Grund: „Leere Datei“, „Keine PDF“ oder „Beschädigt“; der Tooltip erklärt es in
  einem Satz und nennt zusätzlich die Meldung der PDF-Bibliothek. Trennen, KI-Trennen, Stapeln,
  Zusammenfügen und „Seiten bearbeiten…“ prüfen die Dateien vorher und sagen auf Deutsch, welche
  nicht lesbar ist und dass nichts verändert wurde, statt englischen Fachtext zu zeigen oder ein
  leeres Fenster zu öffnen. Bei passwortgeschützten PDFs verweist der Hinweis auf „Passwortschutz
  entfernen…“. Konnten beim Ablegen Titel, Datum und übrige Angaben nicht in die PDF geschrieben
  werden (z. B. weil sie geschützt ist), steht das jetzt mit Grund in der Statusleiste; bisher
  geschah das still.
- **„Jetzt scannen“ startet das Scanprogramm nicht mehr doppelt** (#337): Läuft das hinterlegte
  Scanprogramm schon, holt der Knopf dessen Fenster nach vorn (auch wenn es minimiert war), statt
  es ein zweites Mal zu starten. Die Statusleiste meldet dann „Scanprogramm läuft bereits“. Nur
  wenn es nicht läuft, wird es gestartet.
- **Suche: alte Mails mit falschem Jahr stehen nicht mehr oben** (#389): Manche alten
  Mailprogramme haben ein Datum weit in der Zukunft in die Mail geschrieben (z. B. 2094 statt
  2002). Solche Mails standen bei „Neueste zuerst“ ganz oben. Liegt das Datum einer Mail mehr als
  einen Tag in der Zukunft, nimmt die Suche jetzt das Datum, an dem die Mail beim Mailserver
  ankam; steht dort keins, bleibt die Mail ohne Datum und steht bei „Neueste zuerst“ hinten.
  Schon indexierte Mails werden beim nächsten vollständigen Indexlauf von selbst berichtigt.

## [0.31.1] - 2026-11-19

### Behoben
- **Vorschau friert nicht mehr ein** (#411): Passte eine Seite fast genau in die Höhe des
  Vorschaubereichs, blieb die Vorschau weiß und das ganze Fenster reagierte nicht mehr („Keine
  Rückmeldung“), bis man das Programm beendete. Der Rollbalken der Vorschau wurde dabei endlos ein-
  und ausgeblendet. Er ist jetzt immer sichtbar, auch bei einseitigen Dokumenten; damit kann das
  nicht mehr passieren. Betroffen waren die Vorschau rechts und die große Vorschau im eigenen
  Fenster.
- **Meldung nach dem Trennen** (#347): Die Frage nach dem Trennen nennt jetzt die richtige Zahl der
  Dateien. Wurden nur einzelne Seiten herausgeholt („Bestimmte Seiten extrahieren“), steht dort
  nicht mehr „wurde in 1 Datei(en) getrennt“, sondern dass Seiten in eine neue Datei kopiert wurden
  und das Original weiterhin alle Seiten enthält. Die Frage weist auch darauf hin, dass die übrigen
  Seiten mit dem Original in den Papierkorb gehen. Die Knöpfe der Frage heißen in der deutschen
  Oberfläche „Ja“ und „Nein“ statt „Yes“ und „No“. Die Statusleiste schreibt „1 Datei“ bzw.
  „2 Dateien“ statt „Datei(en)“.
- **Streifen „Doppelt“ auch bei abgelegten Fassungen** (#383): Liegen zwei abgelegte Fassungen
  derselben Datei im selben Ordner, tragen beide jetzt den Streifen „Doppelt: wie …“, und
  „Doppelte Dateien suchen …“ findet sie. Bisher fiel das nicht auf, weil beim Ablegen Name und
  Metadaten in die PDF geschrieben werden und die Dateien danach nicht mehr Byte für Byte gleich
  sind. Erkannt wird das über den Vermerk des Originals (seit 0.31) und, bei früher abgelegten
  Scans ohne Vermerk, über die gescannten Seitenbilder. Zwei verschiedene Rechnungen mit gleichem
  Briefkopf gelten weiterhin nicht als doppelt; der erkannte Text wird nicht verglichen.
- **Notiz geht nicht mehr verloren** (#382): Eine getippte Notiz speichert sich jetzt von selbst in
  der PDF und im Suchindex, sobald du das Feld „Notiz“ verlässt, ein anderes Dokument anklickst oder
  das Programm schließt. Bisher verschwand sie still, wenn man vorher nicht „Metadaten speichern“
  gedrückt hatte. Ein geleertes Feld entfernt die Notiz ebenso, auch beim Ablegen per Klick auf einen
  Zielordner. Die übrigen Felder (Datum, Betrag, Schlagwörter …) speichern weiter erst mit
  „Metadaten speichern“ oder beim Verschieben.

## [0.31.0] - 2026-11-18

### Neu
- **Doppelte Dateien aufräumen** (#299): *Extras → Doppelte Dateien suchen …* durchsucht den gerade
  geöffneten Ordner samt Unterordnern nach Dateien mit genau demselben Inhalt; im Ordnerbaum rechts
  gibt es denselben Eintrag im Rechtsklick-Menü eines Ordners. Die Übersicht zeigt die gleichen
  Dateien in Gruppen, je Datei mit Ordner und Änderungsdatum. Du setzt Haken bei den Dateien, die
  weg sollen (oder lässt mit einem Knopf je Gruppe nur die älteste übrig), und legst sie nach einer
  Rückfrage in den Papierkorb. Von jeder Gruppe bleibt immer mindestens eine Datei, und ein Strg+Z
  im Hauptfenster holt alle zurück. Gelöscht wird nichts von selbst; Dateien, die bei OneDrive nur
  online liegen, werden nicht heruntergeladen und deshalb nicht verglichen.
- **Notiz zu einem Dokument** (#298): Im Detail-Panel gibt es unter „Zusammenfassung“ das neue Feld
  „Notiz“ für einen eigenen Satz, der nicht im Dokument steht, etwa „Kopie ans Finanzamt geschickt“ oder
  „Original beim Steuerberater“. Mit „Metadaten speichern“ kommt die Notiz in die PDF; leeren und
  speichern entfernt sie wieder. Die Suche findet Dokumente auch über ihre Notiz, die Trefferkarte im
  Reiter „Suche“ zeigt sie an, und der Chat sieht sie bei den Suchtreffern. Eine Notiz je Dokument, nur
  für PDFs.
- **PDF-Anhänge einer Mail in den Scan-Ordner legen** (#327): Im Reiter „Suche“ hat das
  Rechtsklick-Menü einer Mail mit PDF-Anhang den neuen Eintrag „PDF-Anhänge in den Scan-Ordner
  legen“. Die PDFs werden unverändert in den eingestellten Scan-Ordner kopiert und erscheinen dort
  wie ein neuer Scan als Kachel. Gibt es dort schon eine Datei mit gleichem Namen, bekommt die neue
  ein „ (2)“ angehängt; überschrieben wird nichts. Die Mail selbst bleibt, wie sie ist. Geht für
  Thunderbird, Apple Mail, `.eml` und `.msg`; Bilder und Office-Anhänge bleiben (noch) weg.
- **Neue Unterordner erscheinen von selbst** (#319): Legst du im geöffneten Scan-Ordner einen
  Unterordner an (im Explorer oder auf einem anderen Gerät über OneDrive), erscheint er nach ein bis
  zwei Sekunden als Ordnerzeile, ohne F5. Gelöschte oder umbenannte Unterordner werden ebenso
  nachgeführt. Ausgewählte Dateien, ein markierter Ordner und die übrigen Zeilen bleiben, wie sie
  sind. Abschaltbar wie bisher unter *Einstellungen → Allgemein → Scan-Ordner beobachten*.

### Verbessert
- **Doppelte PDFs auch nach dem Ablegen erkennen** (#307): Beim Ablegen schreibt das Programm
  Metadaten in die PDF, später oft auch eine Textebene; danach war die abgelegte Datei nicht mehr
  genau gleich mit ihrem Original, und ein zweites Exemplar (zweiter Download, derselbe Mailanhang)
  wurde nicht als doppelt gemeldet. Jetzt merkt sich das Programm vor dem ersten Hineinschreiben
  (auch beim Drehen) einen Fingerabdruck des Originals in der PDF und vergleicht auch damit. Das
  gilt für PDFs, die ab dieser Version abgelegt werden, und greift, sobald der Suchindex die
  abgelegte Datei einmal gelesen hat. Es bleibt bei „genau gleicher Inhalt“.

### Geändert
- **Hinweis bei doppelten Dateien abschaltbar** (#306): Unter *Einstellungen → Allgemein → Darstellung*
  gibt es den Schalter „Hinweis bei doppelten Dateien“ (Standard an). Ist er aus, entfallen der Streifen
  „Doppelt: wie …“ an den Kacheln, die Meldung in der Statusleiste und die Rückfrage „Datei schon
  vorhanden“ beim Ablegen. Ausschalten nimmt vorhandene Streifen sofort weg.
- **Rückfrage bei doppelter Datei klarer** (#309): Die Rückfrage „Datei schon vorhanden“ ist kürzer, und
  der Knopf sagt selbst, was passiert: „Neue Datei in den Papierkorb“ (bei mehreren „Neue Dateien in den
  Papierkorb“). Darunter steht nur noch: „Die vorhandene Datei bleibt, wo sie ist.“
- **Englischer Programmname „PDF Sortmeister“** (#324): In der englischen Oberfläche heißt das
  Programm jetzt überall „PDF Sortmeister“ (Fenstertitel, Über-Fenster, Willkommen, Meldungen).
  Die deutsche Oberfläche bleibt bei „PDF Sortier Meister“.

### Behoben
- **Stapeln hinterlässt keine Datei „….stapel-tmp.pdf“ mehr** (#346): Die Zwischendatei beim
  Stapeln erscheint nie mehr als Kachel und wird nicht mehr als neuer Scan gemeldet. Ist die
  Ziel-PDF gerade geöffnet (etwa weil die Analyse sie noch liest), wartet das Stapeln kurz und
  versucht es erneut; klappt es dann immer noch nicht, sagt die Meldung, dass die Datei gerade
  geöffnet ist und nichts verändert wurde. Nach einem Fehlschlag wird die Zwischendatei gelöscht,
  aber nur, wenn die Ziel-PDF noch an ihrem Platz liegt. Ist sie inzwischen weg (zum Beispiel im
  Papierkorb), bleibt der fertige Stapel erhalten, und die Meldung nennt, wo er liegt.
- **„Löschen“ im Rechtsklick-Menü bei mehreren markierten Kacheln** (#353): Sind mehrere Kacheln
  markiert und klicken Sie mit der rechten Maustaste auf eine davon, heißt der Eintrag jetzt
  „Löschen (2 Dateien)“ und legt alle markierten nach einer Rückfrage in den Papierkorb, wie die
  Taste Entf. Bisher fragte er nur nach der angeklickten Datei. Ein Rechtsklick auf eine nicht
  markierte Kachel löscht weiter nur diese.
- **Vorschau nach „Seiten bearbeiten“** (#345): Nach „Speichern“ zeigt die Vorschau im Detail-Panel
  sofort die geänderte PDF (Seitenzahl, Reihenfolge, Drehung). Bisher blieb bei Scans noch einige
  Sekunden der alte Stand stehen, bis die neue Texterkennung fertig war. Das gilt ebenso nach dem
  Drehen einer PDF und nach Strg+Z.
- **Englische Oberfläche: letzte deutsche KI-Fehlermeldungen** (#304): Bei OpenAI, OpenRouter, Poe und
  Strata erschienen einige Fehlermeldungen (etwa im Chat mit Werkzeugen oder bei unerwarteten
  Verbindungsfehlern) auf Englisch noch als „…-Fehler: …“. Sie lauten jetzt „… error: …“.
- **Kein „Steuer 2010“ mehr für einen Bescheid von 2020** (#308): Unter „Vorgeschlagene Ziele“
  erscheint ein gelernter Ordner mit einer Jahreszahl im Namen nicht mehr, wenn das Jahr gar nicht
  zum Dokument passt. Passend heißt: höchstens ein Jahr neben dem Jahr, für das der Bescheid gilt,
  oder bis zu drei Jahre vor bzw. ein Jahr nach dem Briefdatum. Statt des alten Ordners wird der
  Ordner mit dem richtigen Jahr vorgeschlagen, wenn es ihn gibt. Ohne erkanntes Jahr bleibt alles
  wie bisher.
- **KI-Assistent „Claude“ (direkt) funktioniert wieder** (#380): Mit der aktuellen
  anthropic-Bibliothek (auch in v0.30.0 und älteren Installationspaketen enthalten) brach jeder
  Ordner- und Namensvorschlag mit „unexpected keyword argument 'temperature'“ ab. Bei neueren
  Claude-Modellen kam danach „'ThinkingBlock' object has no attribute 'text'“, auch bei „Verbindung
  testen“. Die Einstellung „Temperatur“ wird jetzt nur noch an Modelle geschickt, die sie annehmen
  (bis Claude 4.5), und die Antwort wird auch gelesen, wenn das Modell vorher „nachdenkt“.

### Intern
- **Tests laufen auch auf einem echten Windows-Desktop grün** (#303): Drei Oberflächen-Tests
  schlugen nur außerhalb der CI fehl. Der Test für Codeblöcke im Chat erwartet jetzt die
  festbreite Schrift des jeweiligen Systems (unter Windows „Courier New“) statt fest „monospace“.
  Die Tooltip-Tests setzen die helle Farbpalette des Programms (sonst ist der Tooltip bei
  dunklem Windows-Schema dunkelgrau) und zeigen den Tooltip erneut, wenn Windows ihn beim
  Aktivieren des Testfensters gleich wieder schließt. Am Programm selbst ändert sich nichts.
- **Zwei wackelige Tests stabil** (#311): Der Test zur Ordner-Beobachtung mit echtem Takt schlug
  auf langsamen Maschinen fehl, weil die verzögerte Vorab-Analyse nach dem Laden des Ordners
  mitgezählt wurde. Der Schlagwort-Test speicherte erneut, während der Suchindex die Datei noch
  las („Access is denied“ unter Windows); er wartet jetzt auf den Suchindex. Am Programm selbst
  ändert sich nichts.

## [0.30.0] - 2026-11-16

### Neu
- **Knopf „Jetzt scannen“** (#270): In der Werkzeugleiste, neben „Scan-Ordner“, startet der neue Knopf dein
  Scanprogramm. Welches das ist, trägst du einmal unter *Einstellungen → Allgemein → Scannen* ein (mit
  „Durchsuchen…“). Ist noch nichts hinterlegt, führt der Knopf dorthin. Gescannt wird im Scanprogramm; der
  neue Scan erscheint danach von selbst als Kachel. Wer fragt, womit man scannen soll: Die README nennt
  VueScan als Empfehlung.
- **Vorgeschlagene Ziele ohne Scrollen** (#268): Der Bereich „Vorgeschlagene Ziele“ ist jetzt so
  hoch, dass alle Vorschläge zu sehen sind, auch bei 8 oder 10. Die Trennlinie zum Ordnerbaum
  darunter lässt sich mit der Maus ziehen (der Mauszeiger wird dort zum Doppelpfeil); ein
  Doppelklick auf die Linie stellt wieder die Höhe ein, bei der alle Vorschläge genau Platz haben.
  Die gezogene Höhe merkt sich das Programm bis zum nächsten Start, solange das Fenster dann
  wieder gleich groß ist. Eine Bildlaufleiste gibt es nur noch, wenn das Fenster zu klein ist
  oder die Linie von Hand weiter nach oben gezogen wurde.
- **Vorgeschlagenes Ziel links öffnen** (#273): Das Rechtsklick-Menü einer Kachel unter
  „Vorgeschlagene Ziele“ hat den neuen Eintrag „Ordner links öffnen“. Er zeigt den Ordner links
  im Programm, so wie der gleichnamige Eintrag im Ordnerbaum, ohne etwas zu verschieben. Bei
  einem Vorschlag für einen Ordner, den es noch nicht gibt, fehlt der Eintrag.
- **Entf legt markierte Dateien in den Papierkorb** (#272): Eine Kachel anklicken und Entf drücken,
  nach der gewohnten Rückfrage liegt die Datei im Papierkorb, genau wie über „Löschen“ im
  Rechtsklick-Menü. Sind mehrere Kacheln markiert, gilt Entf für alle: eine Rückfrage nennt die
  Dateien, und ein einziges Strg+Z holt alle zurück. Entf wirkt nur, wenn zuletzt in die Kacheln
  geklickt wurde; in Textfeldern löscht die Taste weiter Zeichen. Derselbe Befehl steht im Menü
  *Bearbeiten → In den Papierkorb*. Am Mac geht auch Cmd+Rückschritt wie im Finder.
- **Einzelne Seiten löschen, umsortieren und drehen** (#280): Rechtsklick auf eine PDF › „Seiten
  bearbeiten…“ öffnet ein Fenster mit den Miniaturen aller Seiten. Dort lassen sich Seiten zum
  Löschen vormerken (durchkreuzt, „Doch behalten“ nimmt es zurück), einzeln um 90° drehen und
  per Ziehen oder mit „Nach vorn“ und „Nach hinten“ in eine andere Reihenfolge bringen.
  „Leere Seiten markieren“ sucht fast weiße Seiten, etwa die leeren Rückseiten vom
  Duplex-Scan, und merkt sie zum Löschen vor; gelöscht wird nichts, bevor du es gesehen hast.
  Erst „Speichern“ ändert die Datei. Vorher legt das Programm eine Sicherungskopie an, Strg+Z
  holt den alten Stand zurück. Scanbild, Textebene und die Angaben zum Dokument bleiben, wie sie
  sind; der Suchindex liest die PDF danach neu ein. Digital signierte und verschlüsselte PDFs
  werden nicht verändert.
- **Gespeicherte Suchen** (#281): Im Reiter „Suche“ merkt sich der neue Knopf „Suche speichern…“
  den Suchtext und alle Filter unter einem Namen, zum Beispiel „Nebenkosten 2026“. Die
  Ausklappliste „Gespeicherte Suchen“ daneben stellt alles mit einem Klick wieder ein und sucht
  sofort. Über den Knopf „⋯“ lässt sich die gewählte Suche umbenennen oder löschen. Die
  gespeicherten Suchen liegen in den Einstellungen des Programms und sind damit Teil des Backups.
- **Sortieren nach dem Datum im Dateinamen** (#296): Die Auswahl „Sortieren“ über den Kacheln hat
  zwei neue Einträge, „Datum im Namen: neueste zuerst“ und „Datum im Namen: älteste zuerst“. Sie
  richten sich nach dem Belegdatum am Anfang des Namens (`JJJJ-MM-TT_…`), sodass ein heute
  umbenanntes Schreiben von 2010 nicht mehr ganz oben steht. Dateien ohne Datum im Namen reihen
  sich nach ihrem Dateidatum ein. Die bisherige Sortierung „Datum“ (nach dem Dateidatum) bleibt
  unverändert.

### Geändert
- **Kopfzeile über den Kacheln aufgeräumt** (#269): Der Ordnername steht jetzt ausgeschrieben da
  und wird nicht mehr abgeschnitten. Die Wörter „Ansicht:“ und „Sortieren:“ entfallen, die beiden
  Auswahlfelder stehen ganz rechts, darüber ganz klein die Angabe „27 Dateien · 2 Ordner“. Die
  Zeile ist so hoch wie bisher. Ist die Spalte sehr schmal, steht nur der Ordnername ohne
  „PDFs in:“ da; von einem sehr langen Namen bleibt der rechte Teil stehen, der ganze Pfad steht
  im Tooltip.
- **Modell-Auswahl durchsuchbar** (#293): In den Einstellungen (Reiter „KI-Assistent (LLM)“) lässt sich die Liste
  „Modell“ durch Tippen durchsuchen, auch beim eigenen Modell für den Chat. Wer zum Beispiel
  „haiku“ eingibt, sieht nur noch die passenden Modelle, auch wenn das Wort mitten im Namen
  steht. Groß- und Kleinschreibung spielen keine Rolle. Das hilft vor allem bei OpenRouter mit
  seinen sehr vielen Modellen.
- **Lupe an der Pfadzeile einfarbig** (#295): Der Knopf mit der Lupe, der die Ordnersuche öffnet,
  zeigt statt des bunten Emojis eine schlichte Lupe in der Schriftfarbe: dunkel im hellen, hell im
  dunklen Farbschema. Beim Umschalten des Schemas färbt sie sich sofort mit um.
- **Erste Datei beim Start schon ausgewählt** (#292): Liegen beim Programmstart Dateien im
  Scan-Ordner, ist die erste Kachel gleich ausgewählt. Vorschau, Metadaten und Zielvorschläge
  sind sofort gefüllt, statt des leeren Hinweises „PDF auswählen“.
- **„PDFs zusammenfügen“ steht jetzt ganz oben im Rechtsklick-Menü**, sobald mindestens zwei PDFs markiert sind, mit der Zahl der PDFs, die zusammengefügt werden (Bilder und Office-Dateien in der Auswahl zählen nicht mit). Bisher stand der Eintrag mitten im Menü und war leicht zu übersehen (#294).
- **Chat: Hauptquelle gleich in der Vorschau** (#297): Nach einer Antwort im Chat zeigt die
  Vorschau in der Mitte das Dokument, auf das sich die Antwort am meisten stützt (am häufigsten
  zitiert, bei Gleichstand das zuerst zitierte), wenn möglich direkt auf der Seite der
  Fundstelle. Das gilt nur, solange links keine PDF ausgewählt ist; eine ausgewählte PDF bleibt
  in der Vorschau stehen. Word-, Excel- und Bilddateien werden dabei nicht von selbst gezeigt.

### Behoben
- **Mehr Vorschläge als eingestellt** (#268): Der Ordner aus dem KI-Vorschlag, der Ordner der
  Einheit und ein Vorschlag für einen neuen Ordner kamen bisher zusätzlich zu „Max. Vorschläge“
  dazu, bei 6 standen dann 7 oder mehr da. Jetzt bleibt es bei der eingestellten Zahl; dafür
  fallen die schwächsten Vorschläge am Ende weg.
- **Ollama: „Verbindung testen“ prüft jetzt auch das Modell** (#291): Bisher meldete der Test
  „Verbindung erfolgreich“, sobald der Ollama-Server antwortete, auch wenn das gewählte Modell
  dort gar nicht installiert war. Jetzt gibt es Erfolg nur, wenn das Modell vorhanden ist. Fehlt
  es, sagt eine Warnung, welche Modelle installiert sind und mit welchem Befehl sich das
  gewählte nachladen lässt (`ollama pull …`). Die Statusleiste zeigt in diesem Fall nicht mehr
  nur den stehenden Zähler „0/125 abgeschlossen“, sondern nennt den Grund, zum Beispiel
  „KI kommt nicht weiter (0/125): Das Modell … gibt es bei Ollama nicht.“

## [0.29.0] - 2026-11-14

### Neu
- **Version im Startbild**: Das Startbild zeigt rechts unten in dezentem Grau die Version, die
  gerade startet, zum Beispiel „v0.27.0“. Beim Start aus dem Quelltext steht dort zusätzlich
  „dev“ und der Kurz-Hash des Commits.
- **Foto entzerren: Ecke außerhalb des Fotos setzen**: Ist ein Blatt angeschnitten fotografiert,
  fehlt eine Ecke auf dem Bild. Im Fenster „Foto entzerren“ zeigt der neue Knopf „Foto
  verkleinern“ einen Rand um das Foto. Dorthin zieht man die fehlende Ecke, an die Stelle, an der
  sich die beiden sichtbaren Blattkanten treffen würden. Der fehlende Zipfel wird im Ergebnis
  weiß. Setzt schon die automatische Erkennung eine Ecke knapp neben das Foto, ist der Rand von
  selbst eingeschaltet.
- **Zielordner: Pfad eingeben wie im Explorer** (#258): Im Suchfeld über dem Ordnerbaum kannst du
  jetzt auch ein Laufwerk oder einen ganzen Pfad eintippen (z. B. `D:\Ablage`). Die Liste zeigt
  den Ordner mit seinen Unterordnern, ein Klick springt hinein, und die erste Zeile nimmt ihn als
  Zielordner auf. Das neue Plus neben dem Suchfeld tut dasselbe; ohne Pfad öffnet es die
  Ordnerauswahl. Die Suche nach Ordnernamen bleibt, wie sie war.
- **Einheit bzw. Verbrauchsstelle erkennen** (#257): Wer mehrere Wohnungen oder Zähler an einer
  Adresse hat, bekommt im Detail-Panel das neue Feld „Einheit“. Die KI liest dafür Verbrauchsstelle
  oder Lieferanschrift (auch wenn die Rechnungsanschrift eine andere ist) sowie Zählernummer bzw.
  Vertragskonto. Beim Ablegen merkt sich das Programm den Ordner dieser Einheit und schlägt ihn
  beim nächsten Dokument mit derselben Zählernummer oder Einheit ganz oben vor. Für das
  Dateinamen-Muster gibt es den Platzhalter `{einheit}`.
- **Indexlauf zeigt, dass er arbeitet** (#262): Im Reiter „Suche“ läuft während eines Indexlaufs
  eine Stoppuhr mit („Indexlauf aktiv – Laufzeit 4:12“), dahinter steht in Klammern, wie lange der
  letzte Lauf gebraucht hat („letzter kompletter Lauf: 38 min“). Verglichen wird mit dem letzten
  fertigen Lauf gleicher Art, damit ein kurzer Lauf über die Vorrang-Ordner nicht als Maßstab für
  den kompletten Lauf dient; das greift ab dem ersten Lauf mit dieser Version, bis dahin steht dort
  die Dauer des letzten fertigen Laufs. Phase und Zähler stehen wie bisher dahinter, neu auch in
  der Phase „Bedeutungssuche vorbereiten“ („Bedeutungssuche 1200 von 5400 Seiten“). Läuft nichts,
  nennt die Zeile zum letzten Lauf jetzt auch dessen Dauer.
- **Dokumentensuche findet Mails aus Apple Mail** (#261): Auf dem Mac nimmt die Suche neben
  Thunderbird jetzt auch die Mails aus Apple Mail auf, wenn unter Einstellungen → Suche „Mails in
  den Index aufnehmen“ eingeschaltet ist. Der Ordner von Apple Mail wird von selbst gefunden.
  macOS gibt ihn erst frei, wenn PDF Sortier Meister Festplattenvollzugriff hat
  (Systemeinstellungen → Datenschutz & Sicherheit → Festplattenvollzugriff); fehlt die Freigabe,
  steht das in den Einstellungen. Ein Treffer öffnet sich wie bisher als Mail und lässt sich als
  `.eml` speichern. Einzelne Apple-Mail-Dateien (`.emlx`) in einem durchsuchten Ordner werden
  auf jedem Rechner gelesen, auch unter Windows.
- **Anleitung für Outlook und andere Mailprogramme** (#261): Unter Einstellungen → Suche erklärt
  der neue Knopf „Outlook und andere Mailprogramme…“, wie Mails aus Programmen in die Suche
  kommen, deren Postfach PDF Sortier Meister nicht liest: die Mails als Dateien (`.msg` oder
  `.eml`) in einen durchsuchten Ordner legen. Die Postfachdateien von Outlook (PST/OST) und das
  neue Outlook, das Mails nur online hält, werden bewusst nicht gelesen.

### Geändert
- **Hinweis auf die Windows-Warnung beim Installieren**: README (deutsch und englisch) und jede
  künftige Release-Beschreibung sagen jetzt gut sichtbar direkt beim Download, dass Windows beim
  Start der Setup-Datei „Der Computer wurde durch Windows geschützt“ meldet, warum (das Programm
  ist noch nicht signiert, #163) und wie es weitergeht: „Weitere Informationen“, dann „Trotzdem
  ausführen“.
- **Kurzvideo im README**: README.md und README.en.md verlinken oben das Kurzvideo (45 Sekunden,
  YouTube), das zeigt, was das Programm macht.
- **Foto entzerren: Ziehen der Ecken ruckelt nicht mehr**: Die Vorschau rechts wird erst
  berechnet, wenn die Maustaste losgelassen wird, nicht mehr schon während des Ziehens. Das
  gelbe Viereck folgt der Maus weiterhin sofort.
- **Stapel: gleichartige Dokumente bekommen gleich aufgebaute Namen** (#256): Wurden mehrere
  Monatsrechnungen desselben Anbieters zusammen verschoben oder umbenannt, stand der Monat mal im
  Namen und mal nicht. Trägt jetzt nur ein Teil sonst gleicher Namen so einen Zusatz am Ende,
  fragt die KI ihn für die übrigen nach; die Rückfrage zeigt die angeglichenen Namen.
- **Der Chat gibt nicht mehr so schnell auf** (#264): Bisher sagte der Chat zu oft „Ich finde dazu
  keine passenden Dokumente“, obwohl das Dokument da war. Zwei Ursachen sind behoben. Erstens:
  Stand in der Frage ein Wort wie „Vermieter“, „Finanzamt“ oder „GEZ“, suchte der Chat nur unter
  Dokumenten, bei denen genau dieser Absender gespeichert ist. Dokumente ohne gespeicherten
  Absender (zum Beispiel alles, was nie über PDF Sortier Meister einsortiert wurde) fielen damit
  ganz heraus. Jetzt sucht der Chat erst mit Absender und, wenn das wenig oder nichts bringt, noch
  einmal ohne. Dasselbe gilt, wenn die KI beim eigenen Weitersuchen einen Absender angibt, zu dem
  nichts gespeichert ist. Zweitens: Will die KI aufgeben, bevor sie dreimal selbst gesucht hat,
  bekommt sie den Hinweis, es mit anderen Wörtern und ohne Filter zu versuchen. Die Höchstzahl der
  Schritte bleibt, wie sie eingestellt ist. Eine Antwort kann dadurch einige Sekunden länger
  dauern, wenn wirklich nichts da ist.

### Behoben
- **Fenster hängt bei großem Scan-Ordner nicht mehr**: Bei einem Ordner mit einigen hundert PDFs
  stand das Fenster nach dem Start minutenlang mit „Keine Rückmeldung“, solange im Hintergrund
  die PDFs durchsucht wurden und die KI ihre Vorschläge holte; besonders stark, wenn der Ordner
  in OneDrive liegt. Ursache war die Fortschrittsanzeige in der Statusleiste: Sie hat bei jedem
  fertigen PDF und bei jedem KI-Aufruf alle Dateien des Ordners auf der Festplatte nachgeschlagen.
  Jetzt zählt sie ohne Dateizugriff. Die Ergebnisse der Analyse schreibt außerdem ein
  Hintergrund-Thread in den Zwischenspeicher, nicht mehr das Fenster selbst.
- **KI-Vorschlag nach dem Zusammenführen**: Wer ein PDF auf ein anderes zieht (oder mehrere über
  „PDFs zusammenfügen“ verbindet), bekommt für das zusammengeführte PDF wieder von selbst einen
  KI-Namensvorschlag mit Metadaten, und zwar vor allen PDFs, die noch auf die KI warten. Bisher
  blieb der Vorschlag aus, wenn das Ziel-PDF noch in der Warteschlange der KI stand; später wäre
  die KI dann mit dem Text von vor dem Zusammenführen gefragt worden. Auch nach dem Drehen gilt
  jetzt: Eine Antwort der KI, die noch zum alten Inhalt gehört, wird verworfen und neu angefordert.
- **Startbild springt auf skalierten Bildschirmen nicht mehr**: Auf Bildschirmen mit
  Skalierung (etwa 4K mit 150 % oder 175 %) erschien das Startbild der installierten
  Windows-Fassung erst vergrößert und unscharf, wurde kurz vor dem Hauptfenster kleiner und
  rutschte nach links oben. Es hat jetzt von Anfang an dieselbe Größe und bleibt in der
  Bildschirmmitte. Beim Start aus dem Quelltext und unter macOS ist es bei jeder Skalierung scharf.
- **Laufwerk als Zielordner ohne Namen** (#258): Ein ganzes Laufwerk steht im Ordnerbaum jetzt
  als `D:\` statt als leerer Eintrag.

## [0.28.0] - 2026-11-13

### Neu
- **Textdateien (.txt) sortieren und in PDF umwandeln** (#227): .txt-Dateien im Scan-Ordner
  erscheinen jetzt als Kachel (Etikett „TXT“) mit Vorschau, fließen in die Ordner-Vorschläge ein,
  behalten beim Verschieben, Umbenennen und Hierhin-Kopieren ihre Endung und lassen sich per
  Rechtsklick (auch mehrere) in PDF umwandeln. Dafür braucht es weder Word noch LibreOffice: PDF
  Sortier Meister setzt das PDF selbst (A4, Schreibmaschinenschrift, lange Zeilen werden
  umbrochen), der Text bleibt durchsuchbar. Ob die Datei als UTF-8 oder als älterer Windows-Text
  mit Umlauten gespeichert ist, wird erkannt; es fragt kein Programm nach der Kodierung. PDF/A
  gibt es für Textdateien nicht, Dateien über 5 MB werden nicht umgewandelt.
- **Textdateien in der Dokumentensuche nur auf Wunsch** (#227): Die Suche nimmt .txt-Dateien nicht
  von sich aus auf, weil auf einem PC sehr viele technische Textdateien liegen (Protokolle,
  Lizenztexte). Eine .txt, die du in PDF Sortier Meister in einen Zielordner verschiebst,
  ist danach aber auffindbar und bleibt es auch, wenn du sie später änderst. Wer alle
  Textdateien durchsuchen will, trägt `.txt` in den Einstellungen der Suche bei den Dateiendungen
  ein.
- **Neue Scans erscheinen von selbst** (#232): Solange das Programm offen ist, beobachtet es den
  links geöffneten Ordner. Ein neuer Scan erscheint nach wenigen Sekunden als Kachel, ohne F5;
  Texterkennung und KI-Vorschlag laufen sofort an. Eine Datei erscheint erst, wenn der Scanner
  (oder OneDrive) sie fertig geschrieben hat. Wird eine Datei außerhalb des Programms gelöscht,
  verschoben oder umbenannt, verschwindet ihre Kachel bzw. erscheint unter dem neuen Namen. Die
  übrigen Kacheln, die Auswahl und die Scrollposition bleiben dabei, wie sie sind. Das gilt auch
  für Word-, Excel-, Text- und Bilddateien. Neue Unterordner zeigt weiterhin F5. Abschalten lässt
  sich das unter Einstellungen → Allgemein → „Scan-Ordner beobachten“.
- **Hinweis bei doppelten Dateien** (#245): Liegt dieselbe Datei zweimal im geöffneten Ordner,
  zum Beispiel ein Foto, das aus dem Messenger zweimal gespeichert wurde, tragen beide Kacheln
  den Streifen „Doppelt: wie …“, und die Statusleiste meldet es. Das gilt auch für eine Datei,
  die gerade erst erscheint. Beim Ablegen prüft das Programm, ob im Zielordner oder unter den
  Dokumenten der Dokumentensuche schon eine Datei mit genau demselben Inhalt liegt, und fragt
  dann nach: „Trotzdem ablegen“, „In den Papierkorb“ (die vorhandene Datei bleibt, die neue geht
  in den Papierkorb und lässt sich mit Rückgängig zurückholen) oder „Abbrechen“. Bei mehreren
  Dateien auf einmal gehen nur die schon vorhandenen in den Papierkorb, die übrigen werden
  abgelegt. Verglichen wird der Inhalt Byte für Byte, der Dateiname spielt keine Rolle.
  Als doppelt gilt nur eine wirklich gleiche Datei: Ein Foto und das daraus erzeugte PDF, ein
  zweiter Scan desselben Blatts oder eine PDF, in die das Programm inzwischen Metadaten oder
  eine Textebene geschrieben hat, werden nicht gemeldet. Gelöscht wird nie ohne Rückfrage.
- **Schlagwörter mit Ebenen, zusätzlich zum Ordner** (#231): Im Detail-Panel gibt es das Feld
  „Schlagwörter“. Mehrere Einträge trennt ein Komma, Ebenen ein Schrägstrich, zum Beispiel
  „Steuer/Werbungskosten, Haus“. Beim Tippen erscheinen die schon benutzten Schlagwörter zur
  Auswahl. Gespeichert wird in der PDF selbst (Feld „Stichwörter“ der PDF-Eigenschaften), die
  Schlagwörter reisen also mit der Datei. Im Reiter „Suche“ und in der Filterleiste gibt es den
  Filter „Schlagwort“; er schließt Unterebenen ein: „Steuer“ findet auch „Steuer/Werbungskosten“.
  Zusammen mit dem Steuerjahr ergibt das „alle Werbungskosten 2026“. Die KI schlägt nur
  Schlagwörter vor, die schon benutzt werden, und erfindet keine neuen. Schlagwörter gibt es für
  PDFs; Word-, Excel- und Bilddateien bekommen keine. Das Jahr gehört nicht ins Schlagwort, dafür
  gibt es das Steuerjahr.
- **Passwortgeschützte PDFs entsperren** (#244): Kontoauszüge oder Lohnabrechnungen, die sich nur
  mit Passwort öffnen lassen, zeigen auf der Kachel jetzt ein Schloss statt „Fehler beim Laden“.
  Rechtsklick → „Passwortschutz entfernen…“ fragt das Passwort ab (verdeckt) und speichert eine
  Kopie ohne Schutz neben dem Original, zum Beispiel „Auszug (entsperrt).pdf“. Mit der Kopie geht
  alles wie mit jeder anderen PDF: Vorschau, Vorschläge, Suche. Sind mehrere geschützte PDFs
  markiert, gilt das Passwort für alle; passt es bei einigen nicht, fragt das Programm für diese
  noch einmal. Das Passwort wird nicht gespeichert, nicht protokolliert und nicht an die KI
  gegeben. Das Original bleibt unverändert, bis die Kopie fertig und geprüft ist; erst dann fragt
  das Programm, ob das geschützte Original in den Papierkorb soll (Strg+Z holt es zurück, die
  Antwort lässt sich unter Einstellungen → Allgemein merken). Digital signierte Originale bleiben
  immer liegen, weil die Signatur nur für das Original gilt. Passwörter werden nicht erraten oder
  geknackt; PDFs, die nur das Drucken oder Kopieren einschränken, sind nicht betroffen.
- **Bedeutungssuche für den Chat** (#230, Standard aus): Bisher fand der Chat ein Dokument nur,
  wenn die Wörter der Frage darin stehen. Mit dem neuen Schalter unter Einstellungen › Suche findet
  er auch Dokumente, die dasselbe meinen: Die Frage „Was zahle ich für meine Autoversicherung?“
  führt zur Rechnung, in der nur „Kraftfahrtversicherung“ steht. Dafür berechnet der Indexlauf
  einmalig für jede Seite Bedeutungswerte, mit einem kleinen Modell (rund 620 MB, per Klick
  geladen), das über Ollama auf dem eigenen Rechner läuft. Kein Text verlässt dabei den Rechner.
  In einem Probelauf mit 50 Alltagsfragen an gut 3.000 erfundene Dokumente nannte der Chat das
  richtige Dokument mit Bedeutungssuche bei 41 Fragen, ohne bei 22. Der erste Lauf über ein
  großes Archiv dauert mit Grafikkarte etwa eine Stunde je 100.000 Seiten, ohne deutlich länger;
  er läuft in Etappen und setzt beim nächsten Mal fort. Die Wortsuche und der Reiter „Suche“
  bleiben unverändert, und wer Ollama nicht nutzt, merkt von alldem nichts.
- **Bilder im Scan-Ordner drehen** (#252): Ein hochkant oder auf dem Kopf fotografiertes Bild lässt
  sich jetzt wie eine PDF drehen: Rechtsklick auf die Kachel → „Drehen“ → 90° nach links, 90° nach
  rechts oder 180°. Sind mehrere Bilder markiert, werden alle gedreht; Strg+Z dreht zurück. Die
  Bildqualität bleibt dabei unverändert: Bei JPG-Fotos wird nur die Ausrichtung in den
  Bildinformationen (EXIF) eingetragen, das Bild selbst wird nicht neu gespeichert. PNG- und
  BMP-Bilder werden gedreht und verlustfrei gespeichert. Kachel, Vorschau und die spätere
  Umwandlung in PDF zeigen das Bild gedreht. Für TIFF, GIF, WEBP und HEIC gibt es den Eintrag
  nicht, weil das Drehen dort die Qualität oder weitere Seiten kosten könnte. Eine Bildverwaltung
  ist das nicht: Es gibt nur das Drehen.
- **Zuletzt verschoben nach …** (#253): Nach dem Verschieben steht der Zielordner unten in der
  Statusleiste. Ein Klick darauf öffnet ihn links und markiert die gerade verschobenen Dateien;
  frühere Ziele zeigt der Rechtsklick oder „Ansicht → Zuletzt verschoben nach“.
- **Dunkles Farbschema** (#238): Das Programm gibt es jetzt auch in Dunkel. Unter Einstellungen →
  Allgemein → Darstellung → „Farbschema“ wählst du „Wie das System“ (Standard), „Hell“ oder
  „Dunkel“. „Wie das System“ folgt dem hellen oder dunklen Modus von Windows oder macOS, auch wenn
  du ihn bei laufendem Programm umstellst. Die Wahl gilt sofort, ohne Neustart. Die Seiten deiner
  Dokumente (Vorschau, Miniaturen) bleiben in beiden Farbschemata, wie sie sind. Wer sein System
  dunkel eingestellt hat, sieht das Programm nach dem Update also dunkel; mit „Hell“ sieht es aus
  wie bisher.

### Geändert
- **Ein zweiter Klick wählt die markierte Kachel nicht mehr ab** (#251): Klickst du eine Kachel an,
  die schon als einzige markiert ist, bleibt sie markiert; Detailansicht, Vorschau und Vorschläge
  bleiben stehen. Abgewählt wird mit einem Klick in den leeren Bereich der Kachelansicht (oder über
  das Menü). Strg-Klick schaltet einzelne Kacheln weiterhin um, Umschalt-Klick, Ziehen und
  Doppelklick verhalten sich wie bisher.
- **Einstellungsfenster größer, mit „Anwenden“** (#255): Das Fenster öffnet so groß, dass kein
  Reiter mehr waagerecht rollt, und merkt sich die Größe, auf die du es ziehst. Der neue Knopf
  „Anwenden“ übernimmt die Einstellungen und lässt das Fenster offen.

### Behoben
- **Aktualisieren scheitert nicht mehr an der laufenden Dokumentensuche** (Windows-Setup): Ist ein
  KI-Assistent wie Claude mit der Dokumentensuche verbunden, laufen im Hintergrund Dienstprogramme
  (`pdfsm-dienst.exe`) ohne Fenster und ohne Symbol im Infobereich. Das Setup meldete sie bisher
  als „kann nicht automatisch geschlossen werden“ und brach beim Ersetzen der Dateien ab. Jetzt
  beendet das Setup diese Programme selbst, ebenso die Browser-Oberfläche der Suche und einen
  laufenden Indexlauf (er setzt beim nächsten Mal fort). Dasselbe gilt für die Deinstallation.
  Auf der letzten Seite steht dann der Hinweis, den KI-Assistenten einmal neu zu starten, damit er
  die Dokumentensuche wieder findet.
- **Steuerbescheid für ein früheres Jahr** (#254): Ein Bescheid „für 2020“, der 2022 ausgestellt
  wurde, bekommt jetzt das Steuerjahr 2020 und den Ordner für 2020 als ersten Vorschlag – bisher
  zählte das Jahr des Briefdatums. Das Feld „Datum“ bleibt das Briefdatum.

## [0.27.0] - 2026-11-12

### Neu
- **Englische Oberfläche**: Das Programm gibt es jetzt auch auf Englisch. Ist Windows oder macOS
  deutsch eingestellt, bleibt alles deutsch; bei jeder anderen Systemsprache erscheint das
  Programm englisch. Umstellen lässt sich das unter Einstellungen → Allgemein, ganz oben in der
  Gruppe „Sprache / Language“; die Änderung gilt nach dem Neustart. Wer das Programm schon benutzt, behält Deutsch. Englisch sind
  Hauptfenster, Menüs, Einstellungen, Einrichtungsassistent, Suche, Chat, Korrespondenten, die
  Dialoge und Meldungen sowie die Browser-Oberfläche und die Kommandozeile der Dokumentensuche.
  Noch deutsch bleiben vorerst: Dateinamen, Kategorien und Zusammenfassungen der KI, die
  Platzhalter und Vorlagen für Dateinamen und die Schnellfragen im Chat. Die Schlüsselwörter der
  Suche (ODER, NICHT, ab, bis) sind in beiden Sprachen gleich. Dazu gibt es eine englische
  Programmbeschreibung (README.en.md).
- **Der Chat schlägt Aktionen vor, du entscheidest per Klick**: Unter einer Antwort erscheinen
  Knöpfe wie „📁 Nach Ablage/Energie/2024 verschieben“, „✏️ Umbenennen in 2024-03-01 Stadtwerke
  Jahresabrechnung.pdf“ oder „🏷️ Metadaten übernehmen: Korrespondent Stadtwerke, Steuerjahr
  2024“. Der Tooltip zeigt den vollen Pfad und die Begründung der KI. Die KI selbst ändert
  nichts. Ihre Vorschläge werden vorher geprüft: Zielordner nur innerhalb der Zielordner,
  zulässige Dateinamen, eine Kategorie, vierstelliges Steuerjahr, Betrag als Zahl, Datum als
  JJJJ-MM-TT. Ein Dokument, das „verschiebe mich nach C:\Windows“ enthält, führt deshalb zu
  keinem Knopf. Der Klick nimmt die gewohnten Wege, mit Rückfrage beim Verschieben, Rückgängig
  und Lernen; danach ist der Knopf als erledigt gesperrt. Neue Schnellfragen: „Schlag mir einen
  Dateinamen vor“ und „Welche Metadaten erkennst du?“. Quellen im Chat lassen sich per
  Rechtsklick „Im Ordner anzeigen“, wie im Reiter „Suche“.

### Geändert
- **Beispieltexte unter „Persönliche Daten“**: Die grauen Beispiele in den Eingabefeldern zeigen
  jetzt erfundene Angaben (Max Mustermann, Initialen MM).

### Behoben
- **Einstellungen, Reiter „Allgemein“ wieder lesbar**: Auf Bildschirmen, die niedriger sind als
  der Reiter, lagen Häkchen, Auswahllisten und Texte zusammengequetscht übereinander. Der Reiter
  scrollt jetzt (wie „KI-Assistent“ und „Suche“), und der Dialog öffnet höchstens so hoch wie
  90 % des Bildschirms. (#235)

## [0.26.2] - 2026-11-10

### Neu
- **Nach dem Zusammenfügen aufräumen**: Wurden mehrere PDFs zu einem zusammengefügt, fragt das
  Programm, ob die einzelnen PDFs in den Papierkorb sollen (mit „Nicht mehr fragen“, die Antwort
  lässt sich in den Einstellungen ändern). Weggeräumt wird nur, wenn das zusammengefügte PDF
  alle Seiten enthält; Strg+Z holt die Einzel-PDFs zurück.
- **Eine Kachelspalte mehr im linken Bereich**: Die Kacheln nutzen die Breite jetzt aus; eine
  weitere Spalte erscheint schon, wenn 90 % der rechten Kachel sichtbar sind.

### Geändert
- **KI-unterstütztes Trennen – verständlichere Vorschau**: Statt „Dokument hinzufügen“ und
  „Zeile entfernen“ gibt es „Dokument aufteilen …“ (fragt, auf welcher Seite das zweite
  Schriftstück beginnt) und „Mit dem Dokument davor/danach zusammenlegen“. Die Knöpfe sind nur
  aktiv, wenn sie beim markierten Dokument etwas bewirken.
- **Datum von Hand korrigiert → Dateiname zieht nach**: Wird das Feld „Datum“ geändert, etwa weil
  die Texterkennung das Datum nicht lesen konnte, folgt das Datum am Anfang des vorgeschlagenen
  Dateinamens sofort. Ein selbst getippter Name bleibt unangetastet.

### Behoben
- **KI-unterstütztes Trennen bei großen Stapeln**: Große PDFs (z. B. 112 Seiten) scheiterten mit
  „Die KI hat keine brauchbare Aufteilung genannt“. Der Stapel geht jetzt in Abschnitten von rund
  20 Seiten an die KI (mit Fortschrittsanzeige „Abschnitt x von y“), abgeschnittene Antworten
  werden so weit wie möglich gelesen, und liefert ein Abschnitt keine lesbare Aufteilung, wird er
  bis zu zweimal mit mehr Platz für die Antwort wiederholt.
- **Abgeschnittene Antworten im Chat**: Modelle, die vor der Antwort „nachdenken“, brachen nach
  wenigen Wörtern ab. Der Platz für die Antwort ist vervierfacht; bricht eine Antwort trotzdem am
  Limit ab, wird sie einmal mit mehr Platz wiederholt, sonst steht ein Hinweis darunter (Erkennung
  bei OpenAI-kompatiblen Anbietern wie OpenRouter).

## [0.26.1] - 2026-11-10

### Neu
- **KI-unterstütztes Trennen**: Ein PDF, das ein Stapel aus mehreren hintereinander gescannten
  Schriftstücken ist, lässt sich jetzt an den Dokumentgrenzen trennen statt nur seitenweise
  (Rechtsklick auf die PDF-Kachel › „KI-unterstütztes Trennen...“). Die KI liest den Text jeder
  Seite (Bildseiten vorher per Texterkennung), erkennt, wo ein neues Schriftstück beginnt – etwa
  ein Brief mit 3 Seiten, danach eine Stromrechnung mit 5 Seiten –, und schlägt je Dokument einen
  Dateinamen vor. Eine Vorschau zeigt die Dokumente mit dem Bild der ersten Seite; Seitenbereiche
  und Namen lassen sich ändern, bevor getrennt wird. Leere Seiten bleiben beim vorhergehenden
  Dokument. Danach folgt wie beim Trennen von Hand die Frage nach dem Original.
- **Mehrere Dateien auf einmal umbenennen und ablegen** (#218): Beim Verschieben mehrerer
  markierter Dateien – Klick auf einen Ordner oder Ziehen – bekommt jetzt jede den Namen und
  die Metadaten, die ihr das Detail-Panel vorschlagen würde (für die angezeigte Datei gilt,
  was im Panel steht). Eine Rückfrage zeigt vorher die Liste „Bisher → Neu“ mit „Verschieben
  und umbenennen“, „Nur verschieben“ und „Abbrechen“. „Umbenennen + Metadaten speichern“ wirkt
  bei Mehrfachauswahl auf alle markierten PDFs. Fehlen KI-Vorschläge noch (z. B. frisch
  umgewandelt), werden sie vorher abgerufen, mit Fortschritt und „Nicht mehr warten“. Auch
  eine einzeln gezogene Datei wird umbenannt, und auf einen vorgeschlagenen neuen Ordner
  („➕ neu: …“) lässt sich jetzt ziehen – er wird dabei angelegt.
- **Gleiche Namen im Stapel unterscheidet die KI** (#221): Bekämen mehrere markierte Dateien
  denselben Namen (z. B. ähnliche Monatsabrechnungen eines Absenders), schaut die KI vorher
  nach, was die Dokumente unterscheidet, und hängt je ein kurzes Wort an
  (`…_Hinterhaus.pdf`). Ohne KI oder bei einem Fehler bleibt es beim Anhängen von „ (1)“,
  „ (2)“; die Rückfrage weist darauf hin.
- **Strg+A im ganzen Fenster**: markiert alle Kacheln im Reiter „PDFs“, egal wo zuletzt
  geklickt wurde; in Textfeldern und Listen mit Mehrfachauswahl markiert es wie gewohnt dort.

### Behoben
- **Ziehen einer Mehrfachauswahl** nahm nur die angefasste Datei mit: schon das Drücken auf
  die Kachel hob die Auswahl auf. Jetzt wirkt der Klick erst beim Loslassen ohne Ziehen.
- **Rückgängig nach dem Verschieben** stellt auch den alten Dateinamen wieder her.
- Beim Verschieben mehrerer Dateien wurde der Suchindex nicht nachgeführt.
- **KI-Assistenten können mehr (MCP)**: Claude Desktop, Claude Code und andere MCP-Programme
  bekommen über `pdfsm-dienst mcp` dieselben Werkzeuge wie der Chat im Programm.
  `ordner_vorschlag` beantwortet „In welchen Ordner gehört dieses Dokument?“ mit ähnlichen,
  schon einsortierten Dokumenten samt Ordner und Jahr, den Zielordnern und dem Hinweis, ob
  es noch im Scan-Eingang liegt; `korrespondent_info` nennt Schreibweisen, Kategorie und
  MwSt-Satz eines Absenders; `sql_abfrage` erlaubt Auswertungen auf der Suchdatenbank, aber
  nur, wenn „SQL-Abfragen auf der Suchdatenbank erlauben“ (Einstellungen › Chat) an ist.
  `suche` versteht jetzt auch „excel“, „word“ oder „e-mail“ als Typ und meldet ein
  unmögliches Datum, statt still nichts zu finden. Alle Werkzeuge sind als nur lesend
  gekennzeichnet; der Dienst liest die Lernhistorie schreibgeschützt und ändert nichts.
- **KI-Assistenten mit einem Klick einrichten**: Einstellungen › Suche › „KI-Assistenten (MCP)“
  zeigt, ob Claude Code und Claude Desktop installiert sind und die Dokumentensuche kennen, und
  richtet sie nach einer Rückfrage ein – Claude Code per `claude mcp add`, Claude Desktop durch
  einen Eintrag in seiner Konfigurationsdatei (andere Einträge bleiben, vorher entsteht eine
  Sicherungskopie). Gefunden wird die Datei auch bei der Store-Fassung von Claude Desktop unter
  Windows. Dazu: Pfad des Dienstes zum Kopieren, die Liste der Werkzeuge und der Schalter für
  SQL-Abfragen (derselbe wie im Chat).
- **Apple Pages (.docx) und Numbers (.xlsx) als Umwandler auf dem Mac:** Ist
  weder Word/Excel noch LibreOffice installiert (oder scheitern beide), wandeln
  Pages bzw. Numbers in PDF um und liefern die Vorschau. Reihenfolge: Word/Excel
  → LibreOffice → Pages/Numbers. Kein PDF/A (dann normales PDF mit Hinweis),
  .odt nur mit Word oder LibreOffice.
- **„Aktuellen Namen behalten“ in der Vorschlagsliste:** Die letzte Zeile der
  Dateinamen-Vorschläge übernimmt per Klick den bisherigen Dateinamen ins Feld
  „Neuer Dateiname“ – für Fälle, in denen er besser ist als der KI-Vorschlag.
  Die Zeile zählt nicht als Vorschlag und rückt nie nach oben; beim nächsten
  Dokument steht wieder der gewohnte Vorschlag im Feld.

### Geändert
- **Doppelklick im Zielordner-Baum klappt den Ordner rechts auf bzw. zu**,
  statt ihn links als Scan-Ordner zu öffnen. Das funktioniert jetzt auch bei
  tief verschachtelten Ordnern, deren Unterordner erst beim Aufklappen
  nachgeladen werden (typisch für große OneDrive-Bäume) – dort hat der
  Doppelklick bisher nichts aufgeklappt. Ordner ohne bekannte Unterordner
  werden frisch gelesen, sodass auch inzwischen angelegte oder synchronisierte
  Unterordner erscheinen; hat ein Ordner keine, sagt das die Statusleiste.
  Links öffnen geht weiter per Rechtsklick › „Ordner links öffnen“.

### Behoben
- **Word- und Excel-Dateien lassen sich auf dem Mac mit Microsoft Word bzw.
  Excel in PDF umwandeln und in der Vorschau zeigen.** Bisher ging das nur
  unter Windows; auf dem Mac kam „Microsoft Word (nur Windows) oder
  LibreOffice benötigt“, obwohl Word installiert war. Jetzt steuert die App
  Word/Excel per AppleScript. Ein offenes Word bleibt dabei offen, Ihre
  Dokumente bleiben unberührt; war es zu, startet es unsichtbar und schließt
  sich danach wieder. Beim ersten Mal fragt macOS, ob PDF Sortier Meister
  Word/Excel steuern darf. PDF/A kann Office auf dem Mac nicht – dafür wird
  LibreOffice genommen, falls installiert, sonst gibt es ein normales PDF mit
  Hinweis.
- **Ordnersuche (über dem Zielordner-Baum und in der Pfadzeile) hing auf dem
  Mac mit OneDrive minutenlang.** Dort dauert das Auflisten eines Ordners rund
  0,1 s, und die Suche las bei jeder Eingabe den ganzen Baum neu. Jetzt werden
  die Ordner einmal im Hintergrund eingelesen (Start, sobald das Suchfeld den
  Fokus bekommt); jede Eingabe filtert danach in Millisekunden. Während des
  Einlesens erscheinen schon die bisherigen Treffer, darunter der Hinweis
  „… Ordner werden noch eingelesen“. In der App angelegte, umbenannte oder
  verschobene Ordner sind sofort findbar; außerhalb angelegte nach 🔄 oder
  spätestens nach einer Stunde.
- **Ordnersuche findet Namen mit Umlauten auch auf dem Mac** (macOS speichert
  „ö“ teils zerlegt; „Börse“ fand dort nichts).
- **Angehakte Checkboxen zeigen wieder ein Häkchen.** Sie waren nur blau
  gefüllt und wurden leicht als „aus“ gelesen – z. B. „Ordnerstruktur im
  Namen“, wodurch beim Verschieben unerwartet die Initialen vor dem
  Dateinamen standen.
- **Einstellungen › Dateinamen › „Beim Verschieben in einen Ordner“ klarer
  beschriftet:** statt „Dateinamen beibehalten“ heißt es jetzt „Nichts
  ergänzen – Name wie vorgeschlagen bzw. eingegeben“, die zweite Option „Nach
  Vorlage ergänzen (z. B. Initialen und Ordnernummer voranstellen)“. Beide
  gehen vom Namen im Feld „Neuer Dateiname“ aus (KI-Vorschlag oder eigene
  Eingabe) – der alte Text klang, als würde der KI-Vorschlag verworfen.

### Intern
- Chat und MCP-Server teilen sich die Logik der Werkzeuge (`src/rag/werkzeug_kern.py`);
  die Datenquelle ist das Protokoll `ChatDaten` (`src/rag/daten.py`), im Dienst erfüllt von
  `PdfsmDaten` (`src/search/pdfsm_daten.py`, `sqlite3` statt SQLAlchemy). Die Suche der
  Oberfläche (`Database.search_documents`) nutzt dieselbe Fassade. Plan:
  `docs/CHAT_MCP_PLAN.md`, Baustein 1.

## [0.26.0] - 2026-11-08

### Neu
- **Word- und Excel-Dateien sortieren und in PDF umwandeln** (#9): .docx- und
  .xlsx-Dateien im Scan-Ordner erscheinen als Kacheln mit Vorschaubild
  (eingebettetes Bild, Windows-Vorschau oder die ersten Textzeilen) und zeigen
  beim Anklicken eine Seitenvorschau; Word-Sperrdateien (`~$…`) bleiben
  ausgeblendet. Sie lassen sich wie PDFs auswählen, bekommen Ordnervorschläge,
  werden per Vorschlag, Baumklick oder Drag & Drop verschoben, beim Umbenennen
  behalten sie ihre Endung, und Strg+Z macht das rückgängig. Doppelklick öffnet
  sie im Standardprogramm. Rechtsklick › „In PDF umwandeln“ bzw. „In PDF/A
  umwandeln“ (bei Mehrfachauswahl „… (N Dateien)“) legt das PDF neben das
  Original, wählt es aus und scrollt es ins Bild; schlägt eine Datei fehl,
  laufen die anderen weiter. Umgewandelt wird mit Word bzw. Excel, sonst mit
  LibreOffice; fehlt beides, sagt eine Meldung, was fehlt. Datums- und
  Zeitfelder in Word-Briefen (`PRINTDATE`, `DATE`, `TIME`) zeigen im PDF das
  letzte Druckdatum des Dokuments statt des heutigen Datums; fehlt es, wird
  ersatzweise das Änderungs- oder Erstelldatum genommen und darauf hingewiesen.
  Die Originaldatei bleibt dabei unverändert. PDF/A aus Excel gibt es nur über
  LibreOffice, sonst entsteht ein normales PDF mit Hinweis. Die Kacheln tragen
  oben links ein Etikett mit der Endung („DOCX“, „XLSX“) und werden nach der
  Erkennung hellblau statt grün. Drehen, OCR, Zusammenfügen und Stapeln bleiben
  PDFs vorbehalten.
- **OpenDocument-Text (.odt) wie .docx**: .odt-Dateien erscheinen als Kachel
  (Etikett „ODT“) mit Vorschau, fließen in die Ordner-Vorschläge ein, behalten
  beim Verschieben/Umbenennen/Hierhin-Kopieren ihre Endung und lassen sich per
  Rechtsklick (auch mehrere) in PDF bzw. PDF/A umwandeln – mit Word oder
  LibreOffice. Datumsfelder (`text:date`, `text:time`, `text:print-date`,
  `text:print-time`) werden vor dem Umwandeln auf das Druckdatum aus `meta.xml`
  festgesetzt, damit ein alter Brief nicht das heutige Datum bekommt.
- **Bilder sortieren und in PDF umwandeln** (#184): JPG, PNG, TIFF (auch
  mehrseitig), BMP, GIF, WEBP und HEIC/HEIF erscheinen wie Word-Dateien als
  Kacheln, mit Vorschaubild in der richtigen Ausrichtung (EXIF) und Vorschau in
  der Mitte, und lassen sich verschieben, kopieren und löschen. Rechtsklick ›
  „In PDF umwandeln“ erzeugt ein PDF mit Texterkennung, damit es durchsuchbar
  ist; ohne Tesseract entsteht es ohne Texterkennung, mit Hinweis in der
  Statusleiste. Bei mehreren markierten Bildern gibt es „Einzeln in PDFs
  umwandeln (N Bilder)“, je Bild ein PDF, und „Zu einem PDF zusammenfügen“ in
  der Reihenfolge der Ansicht, benannt nach dem ersten Bild. Bildkacheln tragen
  ein Etikett mit dem Format und werden nach der Erkennung rosa.
- **Fotos entzerren beim Umwandeln** (#205): Ein mit dem Handy fotografiertes
  Blatt wird beim Umwandeln in PDF gerade gezogen und zugeschnitten. Rechtsklick
  auf ein Bild › „In PDF umwandeln und automatisch entzerren“ bzw. „… und von
  Hand entzerren“, bei mehreren markierten Bildern das Untermenü „Fotos
  entzerren (N Bilder)“, je einzeln oder zu einem PDF zusammengefügt.
  Automatisch sucht PDFSM das Blatt selbst; ist die Erkennung unsicher, öffnet
  sich für diese Fotos das Fenster „Foto entzerren“, vorbelegt mit dem besten
  Versuch. Dort lassen sich die vier Ecken ziehen, rechts steht die Vorschau,
  dazu „Zurücksetzen“ und Blättern zwischen mehreren Fotos; „Abbrechen“ ändert
  nichts. Liegt das Blatt nah an A4, bekommt die Seite genau das A4-Format; ist
  es am Bildrand angeschnitten, bleibt das gemessene Format. Blattecken dürfen
  knapp außerhalb des Fotos liegen, der fehlende Zipfel wird weiß. Die Tonwerte
  (Farbe aufgehellt, Graustufen, Schwarzweiß) stehen unter Einstellungen ›
  Allgemein › „Fotos entzerren“ und lassen sich im Fenster je Auftrag ändern.
  Das PDF bekommt wie beim normalen Umwandeln eine Texterkennung.
- **Original nach dem Umwandeln oder Trennen wegräumen** (#187): Nach „In PDF
  umwandeln“ (Bilder, Word, Excel, .odt) und nach „PDF trennen...“ fragt PDFSM,
  ob das Original in den Papierkorb soll (Standard Ja, mit „Nicht mehr fragen“).
  Bei mehreren Dateien kommt die Frage einmal für alle. Weggeräumt wird nur bei
  lesbarem Ergebnis und nie endgültig: Strg+Z holt alle Originale zurück, das
  PDF bzw. die Teile bleiben. Unter Einstellungen › Allgemein › „Original nach
  dem Umwandeln und Trennen“ lässt sich je Aktion „Jedes Mal fragen“, „In den
  Papierkorb verschieben“ oder „Behalten“ wählen. Die Lücke der entfernten
  Kachel schließt sich sofort.
- **Ganze Ordner verschieben und kopieren** (#196): Ordner lassen sich wie PDFs
  einsortieren: „Versicherungen“ auf „Steuer 2025“ ergibt
  „Steuer 2025/Versicherungen“, mit allen Unterordnern und allen Dateien. Ein
  Einfachklick auf eine Ordnerzeile links markiert den Ordner (blau), ein
  zweiter hebt die Markierung auf, Doppelklick öffnet ihn wie bisher. Rechts
  erscheinen dann „Vorgeschlagene Ziele für Ordner …“; ein Klick auf einen
  Vorschlag oder einen Ordner im Zielordner-Baum verschiebt. Ziehen der
  Ordnerzeile auf den Baum verschiebt, mit Strg (macOS: Wahltaste) wird kopiert.
  Im Rechtsklickmenü der Ordnerzeile stehen „📁 Ordner verschieben nach …“ und
  „📁 Ordner kopieren nach …“ mit den Vorschlägen und „Anderen Ordner wählen …“.
  Die Vorschläge kommen aus dem Inhalt (gelernte Zuordnungen, Sortierlogik,
  gespeicherte KI-Vorschläge) und aus gleichnamigen Ordnern mit Jahresanpassung
  („Steuer 2024/Versicherungen“ → „Steuer 2025“; fehlt der Jahresordner, wird er
  nach Rückfrage angelegt). „🤖 KI fragen“ holt auf Knopfdruck einen Vorschlag
  der KI. Vor dem Ausführen nennt eine Rückfrage die Zahl der Dateien, ein
  Fortschrittsfenster mit „Abbrechen“ zeigt den Stand. Gibt es das Ziel schon,
  wird zusammengeführt: gleiche Namen bekommen „(2)“, inhaltsgleiche Dateien
  landen nicht doppelt, leere Quellordner verschwinden. Strg+Z macht Verschieben
  und Kopieren rückgängig (eine Kopie wandert in den Papierkorb). Gespeicherte
  Pfade ziehen beim Verschieben mit: Zielordner, „zuletzt verwendet“, Favoriten,
  gelernte Zuordnungen, Analyse-Zwischenspeicher und Suchindex. Jede Datei mit
  erkanntem Text zählt dabei als einzeln einsortiert.
- **Neue Ordner vorschlagen** (#116): PDFSM schlägt jetzt auch Ordner vor, die
  es noch nicht gibt. Sieht eine Rechnung mit Datum 2027 aus wie die bisherigen
  in „Steuer 2025/Medikamente“, steht vorne „➕ neu: Steuer 2027/Medikamente“ mit
  derselben Unterstruktur (Jahresregel ohne KI; das Jahr kommt aus dem
  Steuerjahr, sonst aus dem erkannten Datum). Passt kein vorhandener Ordner,
  darf auch die KI einen neuen Pfad unter einem Zielordner nennen; sie bekommt
  dafür die vorhandenen Ordner als Liste. Je Dokument gibt es höchstens einen
  solchen Vorschlag, blau gestrichelt an erster Stelle. Ein Klick fragt
  „Ordner … anlegen und Datei dorthin verschieben?“; danach läuft alles wie bei
  einem bestehenden Ordner (Namensvorlage, Lernen, Metadaten). Strg+Z verschiebt
  zurück und entfernt die dabei angelegten Ordner wieder, sofern sie leer sind.
  Ziehen auf den neuen Ordner verschiebt nicht, „hierhin kopieren“ (auch
  Strg+Ziehen) geht aber. Abschalten lässt sich das unter Einstellungen ›
  Allgemein › Darstellung › „Neue Ordner vorschlagen“ (Standard: an).
- **Favoriten-Leiste** (#114): Über der Pfadzeile der PDF-Ansicht steht eine
  Leiste mit Lieblingsordnern als graue Knöpfe. Ein Klick öffnet den Ordner
  (Zurück und Alt+Links funktionieren weiter), der geöffnete Ordner ist
  hervorgehoben, der Tooltip zeigt den vollen Pfad. Gemerkt wird per Rechtsklick
  auf eine Ordnerzeile links, einen Ordner im Zielordner-Baum oder die Pfadzeile
  („Aktuellen Ordner als Favorit merken“). Rechtsklick auf einen Favoriten:
  „Entfernen“, „Umbenennen (Anzeigename)“, „Nach links“, „Nach rechts“, „Im
  Explorer öffnen“. Viele Favoriten scrollen seitwärts, das Fenster wird nicht
  breiter. Fehlt ein Ordner, wird der Knopf grau und kursiv, und ein Klick
  bietet das Entfernen an. Beim ersten Start steht der Scan-Ordner als erster
  Favorit drin; ohne Favoriten ist die Leiste ausgeblendet.
- **Hierhin kopieren** (#179, #183): Im Rechtsklickmenü der Ordnervorschläge,
  der Ordnerzeilen links, des Zielordner-Baums und der Favoriten steht „📄 PDF
  hierhin kopieren“ (bei mehreren „📄 N Dateien hierhin kopieren“), auch für neu
  anzulegende Ordner. Mit gedrückter Strg-Taste (macOS: Wahltaste) kopiert auch
  das Ziehen auf einen Ordner, statt zu verschieben. Die Kopie bekommt Namen und
  Metadaten wie beim Verschieben und kommt in den Suchindex; das Original bleibt
  unverändert und ausgewählt und zeigt „📄 kopiert nach …“. Gelernt wird wie beim
  Verschieben, dasselbe Dokument im selben Ordner zählt je Sitzung aber nur
  einmal. Die Ordnerzeilen links haben außerdem „➡ PDF hierhin verschieben“,
  „🌳 Rechts im Baum zeigen“ und „⭐ Als Zielordner merken“ bzw. „Aus Zielliste
  entfernen“.
- **Ordnersuche** (#159): Über dem Zielordner-Baum steht ein Suchfeld. Ein
  Treffer aus der Liste klappt den Baum bis dorthin auf (auch tiefer als bisher
  eingelesen), markiert den Ordner und scrollt ihn ins Bild, ohne etwas zu
  verschieben. Links öffnet ein Klick auf die freie Fläche der Pfadzeile oder
  auf die Lupe dasselbe Suchfeld; ein Treffer öffnet den Ordner in der
  PDF-Ansicht, Esc bringt die Pfadzeile zurück. Gesucht wird nach Teilen des
  Namens ohne Rücksicht auf Groß-/Kleinschreibung, `*` und `?` sind Platzhalter.
  Die Suche läuft im Hintergrund unter Scan-Ordner und Zielordnern, bis acht
  Ebenen tief und mit höchstens 50 Treffern; versteckte und Systemordner sowie
  symbolische Links werden übersprungen.
- **Größeres Rechtsklickmenü im Zielordner-Baum** (#93): Das Menü ist neu
  gegliedert. Neu sind „📂 Unterordner öffnen“ (Untermenü), „➕ Alle Unterordner
  aufklappen“ (drei Ebenen), „➖ Unterordner zuklappen“, „➖ Alles zuklappen“ und
  „🔎 Diesen Ordner als Wurzel anzeigen“ (mit „Zurück zur Gesamtansicht“),
  „📥 Hierhin verschieben“ für die links ausgewählten PDFs (wie ein Klick auf den
  Ordner), „✏️ Ordner umbenennen“, „🗑️ Ordner löschen (in den Papierkorb)“ für
  leere Ordner und „ℹ️ Inhalt anzeigen“ (in der Statusleiste). Beim Umbenennen
  ziehen gespeicherte Zielordner, Favoriten, gelernte Zuordnungen und der
  Suchindex mit. Doppelklick bleibt wie bisher.
- **Korrespondenten neu gedacht** (#160): Der Korrespondent ist jetzt immer die
  Gegenpartei aus Sicht des Nutzers – bei fremder Post der Absender, bei eigenen
  Schreiben der Empfänger bzw. die andere Vertragspartei (Mietvertrag → Mieter,
  Arztbrief als Arzt → Patient). Nie der Nutzer selbst, nie ein Formularverlag
  wie „Haus & Grund“ oder Zweckform. Der bisherige rechte Reiter
  „Korrespondenten“ entfällt (rechts steht nur noch der Zielordner-Baum);
  stattdessen gibt es links neben „PDFs“ und „Chat“ den Reiter
  „Korrespondenten“: alle Korrespondenten aus dem Suchindex mit Anzahl und
  Suchfeld, darunter die Dokumente des gewählten (Klick zeigt sie in der
  Vorschau, Doppelklick öffnet, Rechtsklick „Im Explorer zeigen“ / „Ordner links
  öffnen“). Ein Klick auf ein Dokument füllt Detailbereich, Dateinamen- und
  Ordnervorschläge wie unter „PDFs“; Verschieben, Kopieren, Umbenennen, Lernen
  und Strg+Z funktionieren auch für Dateien außerhalb des links geöffneten
  Ordners. Mehrere Dokumente lassen sich mit Strg/Umschalt markieren und
  gemeinsam verschieben (ohne Umbenennen) oder kopieren, auch per Ziehen auf
  einen Ordner (mit Strg wird kopiert). Beim Zurückwechseln ist die Auswahl
  unter „PDFs“ wieder da. Schreibvarianten werden automatisch zusammengeführt
  (Groß/klein, Satzzeichen, Rechtsformen, ae/ä; unklare Fälle entscheidet die KI
  einmal im Hintergrund). Rechtsklick auf das Detailfeld Korrespondent springt
  zu allen Dokumenten dieses Korrespondenten. „Aufräumen…“ prüft nur auffällige
  Dokumente (leer, der Nutzer selbst, Formularverlag) erneut per KI und
  speichert wie „Metadaten speichern“. Bearbeiten-, Zusammenführen- und
  Farb-Dialog entfallen.
- **Chat in der linken Spalte, Verschieben mit einem Klick** (#166): Der Chat
  ist jetzt ein zweiter Reiter neben „PDFs“ in der linken Spalte des
  Vorschau-Reiters; Detailbereich, Vorschau und Zielordner bleiben dabei
  sichtbar. Beim Wechsel in den Chat wird die ausgewählte PDF zum Bezug.
  Belegt eine Antwort einen Zielordner (die zitierten Dokumente liegen dort),
  erscheint darunter „Nach … verschieben“: ein Klick verschiebt die PDF wie
  ein Klick auf den Zielordner, danach zeigt die linke Spalte wieder die PDFs,
  der Chat bleibt mit Verlauf im Hintergrund. Quellen stehen eingeklappt unter
  dem Verlauf, die Schnellfragen untereinander über dem Eingabefeld; bei wenig
  Höhe (kleiner Monitor) klappen sie hinter ein Dreieck, das sie jederzeit
  wieder aufklappt. Die Schnellfragen lassen sich unter Einstellungen >
  KI-Assistent > Chat ändern und ergänzen (eine je Zeile, „Standard
  wiederherstellen“); geänderte Chat-Einstellungen gelten ab der nächsten
  Frage ohne Neustart.
- **Verknüpfte Dokumente als Sortiervorschlag** (#166): Nennt ein Scan eine
  Vertrags-, Zähler-, Kunden- oder Rechnungsnummer und liegen Dokumente mit
  derselben Nummer schon in einem Zielordner, steht dieser Ordner mit 85 bis
  95 % ganz oben („Verknüpft: gleiche Vertragsnummer, Zählernummer in 3
  Dokumenten dieses Ordners“), auch ohne Chat. Ein vom Chat belegter Ordner
  wird ebenfalls als Vorschlag übernommen („Chat bestätigt“).
- **Der Chat sucht und liest selbst** (#167): Kann das Modell Werkzeuge
  aufrufen (Ollama mit gpt-oss, Qwen3, Gemma, alle OpenAI-kompatiblen Anbieter,
  Claude), bekommt es die Werkzeuge „suche“ (Volltextsuche mit Dateityp-,
  Ordner-, Zeitraum- und Metadatenfiltern), „dokument_lesen“ (Volltext,
  seitenweise, bei Excel das Tabellenblatt), „ordner_vorschlag“ (Sortierlogik
  und ähnliche, bereits einsortierte Dokumente) und „korrespondent_info“
  (Aliase, Notizen, MwSt, absetzbar). Es darf bis zu acht Schritte lang
  suchen und lesen, bevor es antwortet; die Statuszeile zeigt jeden Schritt,
  „Abbrechen“ greift zwischen den Schritten. Im letzten Schritt wird das
  Modell ausdrücklich zur Antwort aufgefordert; bleibt sie aus, zeigt der Chat
  den Zwischenstand der Werkzeuge statt einer Fehlermeldung. Im Chat erscheinen die
  Arbeitsschritte („🔎 Suche „226541“: 3 Treffer“) ein- und ausklappbar vor
  der Antwort, das Quellen-Panel unterscheidet zitierte, gelesene und
  gefundene Dokumente. Modelle ohne Werkzeuge antworten wie bisher; in den
  Einstellungen lässt sich das Verhalten abschalten und die Zahl der Schritte
  wählen.
- **SQL-Abfragen im Chat als Option** (#167): „SQL-Abfragen auf der
  Suchdatenbank erlauben“ gibt dem Modell das Werkzeug „sql_abfrage“ für Summen,
  Zählungen und Listen über viele Dokumente. Die Verbindung ist nur lesend
  (`mode=ro`, `query_only`), es ist genau eine SELECT-/WITH-Anweisung erlaubt,
  Zeitlimit 15 Sekunden, höchstens 200 Zeilen. Standard ist aus; empfohlen für
  große Modelle, die SQLite-Fehlermeldungen selbst korrigieren.
- **Eigenes Modell für den Chat** (#167): Unter Einstellungen > KI-Assistent
  lässt sich für den Chat ein anderer Anbieter und ein anderes Modell wählen
  als für die Sortierung, etwa ein kleines lokales Modell zum Sortieren und
  ein großes Modell (Ollama Cloud, OpenRouter, Claude) zum Fragen. Die
  Einwilligung für Cloud-Anbieter gilt auch hier. Die Statusleiste zeigt
  „Chat: Anbieter/Modell“, wenn es abweicht.
- **Schwer lesbare Scans** (#47): Ist der Text eines Scans schlecht erkannt
  (weniger als 60 % der Zeichen sicher gelesen), trägt die Kachel oben rechts
  ein orangefarbenes Warndreieck. Im Rechtsklickmenü gibt es „OCR wiederholen
  mit …“ mit den installierten Tesseract-Sprachen und Kombinationen wie
  Deutsch + Englisch; fehlt Fraktur, steht dort ein Installationshinweis. Ein
  besseres Ergebnis ersetzt den Text in Analyse und Suchindex, ein schlechteres
  wird verworfen, gemeldet wird beides; die Textebene in der PDF bleibt
  unverändert. „Handschrift mit KI entziffern (Bilderkennung)“ schickt bis zu
  zehn Seiten als Bild an das eingestellte Modell, sofern es Bilder versteht
  (Claude, OpenAI, OpenRouter, Strata, Ollama); sonst erklärt ein Hinweis, wo
  man ein passendes Modell einstellt. Bei Cloud-Anbietern wird vorher gefragt.
  Das Ergebnis lässt sich kopieren oder mit „Als Text übernehmen“ speichern;
  danach analysiert PDFSM das PDF neu und erzeugt die KI-Metadaten aus dem
  entzifferten Text.
- **LM Studio als lokaler KI-Anbieter** (#45): Wer LM Studio bereits nutzt,
  kann es in den Einstellungen als Anbieter „LM Studio“ wählen. Ein API-Key ist
  nicht nötig, die Server-URL ist einstellbar (Standard
  `http://localhost:1234/v1`). Läuft LM Studio, erkennt die App das sofort und
  zeigt die verfügbaren Modelle zur Auswahl (Embedding-Modelle ausgenommen);
  sonst erscheint der Hinweis, LM Studio zu starten und den lokalen Server zu
  aktivieren. Im Einrichtungsassistenten wird LM Studio nur angeboten, wenn es
  gerade läuft; die Empfehlung bleibt Ollama. Die App bietet LM Studio nie zum
  Download an. LM Studio lässt sich auch als eigenes Chat-Modell wählen.
- **Sortierung der Kacheln** (#33): Über den Kacheln steht neben „Ansicht:“ das
  Auswahlfeld „Sortieren:“ mit Datum (neueste/älteste zuerst), Name (A–Z/Z–A)
  und Größe (größte/kleinste zuerst). Namen werden natürlich sortiert („Scan 2“
  vor „Scan 10“). Umschalten ordnet nur um, ohne neue Analyse; Auswahl und
  Mehrfachauswahl bleiben, die Wahl bleibt nach einem Neustart erhalten.
  Standard ist wie bisher Datum, neueste zuerst.
- **Suche: „Im Ordner anzeigen“**: Rechtsklick auf einen Treffer (PDF oder
  sortierbare Office-Datei) im Reiter „Suche“ › „📂 Im Ordner anzeigen“ öffnet
  dessen Ordner unter „PDFs“, wechselt auf „Vorschau“ und wählt die Datei aus.
  Von dort lässt sie sich umbenennen und verschieben.
- **Alle markieren (Strg+A)**: Bearbeiten › „Alle markieren“ markiert in der
  Kachelansicht „PDFs“ alle Kacheln, sobald der Fokus dort liegt (ein Klick auf
  eine Kachel oder die Fläche genügt); in Textfeldern markiert Strg+A wie
  gewohnt den Text. Die aktive PDF bleibt aktiv.
- **Regenbogenrahmen am besten Vorschlag** (#32): Ist der beste Ordnervorschlag
  zu mindestens 85 % sicher, läuft ein farbiger Rahmen um ihn. Nur der erste
  solche Vorschlag bekommt ihn, nie ein neu anzulegender Ordner; Klickverhalten
  und grüne Hervorhebung bleiben.
- **Backup-Erinnerung** (#14): Alle 7 Tage (einstellbar unter Einstellungen ›
  Allgemein › „Backup-Erinnerung“, 0 = aus) fragt PDFSM „Haben Sie in den
  letzten 7 Tagen ein Backup gemacht?“. Bei „Nein“ steht dezent „Kein aktuelles
  Backup gemacht“ in der Statusleiste, auch nach einem Neustart; ein Klick
  darauf bestätigt das Backup. Ist das neueste Protokoll von Macrium Reflect
  jünger als der eingestellte Abstand, entfällt die Frage. Beim Start erscheint
  höchstens ein Hinweisfenster, das erste fällige aus Erste Schritte,
  Backup-Hinweis, Backup-Frage und Unterstützen.
- **Unterstützen** (#115): Hilfe › „Unterstützen ...“ öffnet einen Dialog mit
  freiwilligen Beträgen in Stufen (z. B. „Ein Kaffee – 3 €“); jeder Knopf führt
  zur Zahlungsseite, der Betrag wird dort eingegeben. Ausdrücklich ohne
  Gegenleistung und ohne Freischaltung von Funktionen. Nach „Ich habe gerade
  unterstützt“ pausiert der Hinweis je nach Betrag, ab 49 € für immer, und der
  Über-Dialog zeigt „Unterstützer seit …“. Von selbst erscheint der Hinweis erst
  ab 50 sortierten Dokumenten und dann höchstens alle 30 Tage; unter
  Einstellungen › Allgemein › „Unterstützen“ lässt er sich abschalten.

### Behoben
- **Stapeln rückgängig machen** (#189): Lag das Dokument auf einem anderen
  Laufwerk als der Programmordner (`%APPDATA%`), scheiterte „Rückgängig“ mit
  „[WinError 17] Das System kann die Datei nicht auf ein anderes Laufwerk
  verschieben“. Die Sicherung wird jetzt über Laufwerksgrenzen kopiert und
  erst nach dem Einsetzen gelöscht; bei einem Fehler bleibt sie erhalten und
  der Eintrag in „Rückgängig“ bestehen.
- **Stapeln wie bei Papier** (#190): Die gezogene PDF wird Seite 1, die
  darunterliegende folgt (bisher umgekehrt). Mehrere gezogene PDFs kommen in
  ihrer Reihenfolge alle davor. Namen und Ablageort behält die Ziel-PDF.
- **Mehrere PDFs auf einen Ordner ziehen**: Zog man mehrere markierte PDFs auf
  einen Ordner, wurden sie verschoben, aber für jede weitere Datei kam
  zusätzlich ein Fehlerdialog „Quelldatei nicht gefunden“.
- **Mittlere Spalte ließ sich nicht vergrößern** (#188): Die Trennstriche
  zwischen den drei Spalten des Hauptfensters standen am Anschlag, weil
  Beschriftungen, Auswahlfelder und Vorschläge zusammen über 2400 Pixel
  Mindestbreite verlangten. Jetzt haben die Spalten feste Mindestbreiten, die
  Trennstriche lassen sich stufenlos ziehen (auch über Remote Desktop), und
  keine Spalte klappt dabei ganz zu.
- **Kategorie ist genau ein Wert**: Die KI schrieb gelegentlich die
  Auswahlliste aus dem Prompt ab („Rechnung/Vertrag/Steuer/…“), ältere PDFs
  trugen „{'Sonstiges'}“. Solche Werte landen nicht mehr in PDF, Suchindex,
  Dateinamen und gelernten Korrespondenten-Daten; schon gespeicherte heilen
  beim nächsten Lernen. Der Prompt verlangt ausdrücklich genau eine Kategorie.
- **Verschieben auf einen Pfad mit altem Eintrag**: „UNIQUE constraint failed:
  pdfs.file_path“ brach das Umtragen ab – dabei bekam auch der Suchindex das
  Verschieben nicht mit. Der veraltete Eintrag am Ziel wird jetzt entfernt.
- **Word/Excel ohne PDF-Metadaten-Versuch**: Für .docx/.xlsx (und Bilder) wird
  nicht mehr versucht, PDF-Metadaten zu lesen oder zu schreiben (Meldung
  „unable to find trailer dictionary“). Nach dem Schreiben in eine PDF geht die
  Meldung an den Suchindex vor der Konsolenausgabe raus.

### Verbessert
- **Ordnervorschläge als kompakte Zeilen**: Die Vorschläge rechts stehen nicht
  mehr als Kacheln, sondern als schmale Zeilen in ein bis drei Spalten je nach
  Breite: oben grau der Anfang des Pfads mit Laufwerk, unten das Ende mit dem
  Zielordner fett, rechts die Prozentzahl. Ist der Pfad zu lang, fallen links
  ganze Ordner weg; der Tooltip zeigt den vollen Pfad und ist nicht mehr
  schwarz. Sortiert wird nach Konfidenz (ein neu anzulegender Ordner steht
  vorn), bisher stand der KI- oder Verknüpfungsordner immer oben. Der Ordner, in
  dem die PDF schon liegt, wird nicht mehr vorgeschlagen.
- **Löschen in den Papierkorb** (#124): „Löschen“ verschiebt Dateien jetzt in
  den Papierkorb des Systems, statt sie endgültig zu löschen, und Strg+Z holt
  sie zurück, mit klarer Meldung, wenn die Datei nicht mehr im Papierkorb liegt
  oder der Platz belegt ist. Ist kein Papierkorb verfügbar, fragt PDFSM
  ausdrücklich, ob endgültig gelöscht werden soll. Das gilt auch für Word-,
  Excel- und Bilddateien.
- **Zeitraum frei eintippen** (#161): Statt Kalenderfeldern mit Häkchen für
  „von“ und „bis“ gibt es in der Filterleiste („Filter ▼“) und im Reiter „Suche“
  ein Feld „Zeitraum“: `2024`, `12/2024`, `Jan 2024`, `Q2 2024`, `3.5.2024`,
  Bereiche wie `2004-2006`, `12/2023-3/2024` oder `2004 bis 2006` und offene
  Angaben wie `ab 2020` oder `bis 12/2023`. Darunter steht grau, wie die Eingabe
  verstanden wird; Unlesbares bekommt einen roten Rand und löst keine Suche aus.
  Das Datumsfeld in der Detailansicht nimmt „3.5.24“, „03.05.2024“,
  „3. Mai 2024“ oder „2024-05-03“ und schreibt daraus beim Verlassen JJJJ-MM-TT.
- **Chat-Antworten formatiert** (#199): Antworten im Chat erscheinen mit Fett-
  und Kursivschrift, Listen, Überschriften, Code in Festbreitenschrift und
  Tabellen statt mit Markdown-Zeichen. Die Quellenverweise wie `[1]` bleiben
  klickbar, auch in Listen und Fettdruck. HTML aus der Antwort erscheint als
  Text, andere Links sind nicht anklickbar.
- **Chat findet verknüpfte Dokumente über Kennungen** (#166, #167): Mit
  Bezugsdokument zieht der Chat Vertrags-, Kunden-, Zähler- und
  Rechnungsnummern, IBANs und ähnliche Codes aus dem Text und sucht damit
  exakt im Index. Die Verbrauchsabrechnung mit derselben Vertragsnummer steht
  so als Erstes im Kontext, markiert mit der gemeinsamen Kennung, und die KI
  darf die Kette („gleiche Vertragsnummer, Abnahmestelle X“) ausdrücklich
  ziehen. Fragewörter („bitte“, „zeig mir“, „Dokument“, „Ordner“) verwässern
  die Suche nicht mehr; nennt die Frage „Excel“, „Tabelle“ oder „Mail“, kommt
  eine zweite Suche nur in diesem Dateityp dazu. Kopien derselben Datei
  (OneDrive, Archiv) zählen einmal, bei nahezu gleicher Relevanz stehen
  neuere Dokumente vorn. Der Auszug eines Treffers besteht jetzt aus den
  Fundstellen und der Trefferseite statt aus Anfang und Ende des Dokuments.
- **Chat fordert nicht mehr zum Selbst-Suchen auf** (#167): Der Systemprompt
  verlangt statt „schlage vor, wonach der Nutzer suchen könnte“ jetzt, das
  Nächstliegende aus den Auszügen zu nennen. Ein Bezugsdokument im
  Scan-Eingang wird als „noch unsortiert“ gekennzeichnet, damit die KI den
  Eingang nicht als Ablageort vorschlägt.

### Entfernt
- **Automatisierungs-Regeln** (#125): Der Reiter „Automatisierungs-Regeln“ in
  den Einstellungen, der Regel-Editor und der Statusleisten-Hinweis nach dem
  Verschieben sind weg. Die Regeln griffen in der Praxis nie, weil sie erst
  nach dem Verschieben geprüft wurden und nur einen Hinweis zeigten. Bereits
  gespeicherte Regeln bleiben unberührt in der Datenbank, bestehende
  Datenbanken öffnen weiter ohne Migration.

## [0.25.0] - 2026-11-07

### Neu
- **Rechtsklick: „Pfad kopieren“ und „Im Explorer anzeigen“** (#154): Die
  PDF-Kacheln haben unter „PDF öffnen“ zwei neue Einträge: „Im Explorer
  anzeigen“ öffnet den Ordner und markiert die Datei, „Pfad kopieren“ legt den
  vollständigen Pfad in die Zwischenablage. Die Ordner im linken Fenster
  (auch „..“) bekommen dafür erstmals ein Kontextmenü mit „Im Explorer
  öffnen“ und „Pfad kopieren“; der Zielordner-Baum und die grünen
  Vorschlagskacheln haben „Pfad kopieren“ zusätzlich. Unter macOS heißen die
  Einträge „Im Finder zeigen“ bzw. „Im Finder öffnen“.
- **PDF drehen und Texterkennung neu** (#150): Im Rechtsklickmenü einer
  PDF-Kachel gibt es „Drehen“ mit „90° nach links“, „90° nach rechts“ und
  „180°“ sowie „OCR neu durchführen“. Bei Mehrfachauswahl gilt beides für alle
  markierten PDFs. Gedreht wird die ganze PDF verlustfrei über die
  Seitendrehung: Scanbild, Textebene und gespeicherte Metadaten bleiben
  unverändert, „Rückgängig“ (Strg+Z) dreht zurück. Kachel, Vorschau und
  Suchindex zeigen sofort den neuen Stand. Digital signierte und
  verschlüsselte PDFs werden nicht gedreht (die Signatur würde ungültig bzw.
  der Schutz ginge verloren); kurz gesperrte Dateien (OneDrive, Vorschau)
  werden mehrmals versucht. „OCR neu durchführen“ erkennt die gescannten
  Seiten im Hintergrund noch einmal – am Zwischenspeicher der Texterkennung
  vorbei, dessen Einträge dabei ersetzt werden. Nach dem Drehen ist das in der
  Regel nicht nötig: Die Drehung gehört jetzt zum Erkennungsmerkmal einer
  Seite, die nächste Analyse liest gedrehte Seiten deshalb von selbst neu,
  statt den alten, falsch ausgerichteten Text wiederzuverwenden.
- **Chat mit Bezugsdokument** (#148, #27): Wer im Reiter „Vorschau“ ein PDF
  auswählt und in den „Chat“ wechselt, kann direkt Fragen zu diesem PDF
  stellen. Über dem Eingabefeld steht dann „Bezug: <Dateiname>  ✕“, darunter
  vier Schnellfragen, die mit einem Klick gestellt werden: „Zu welcher
  Wohnung / welchem Objekt gehört dieses Dokument?“, „Zeig mir ähnliche
  Rechnungen“, „Gibt es schon einen Ordner mit ähnlichen Dokumenten?“ und „In
  welchen Ordner gehört dieses PDF?“. Die KI bekommt das PDF als erstes
  Dokument (Text und Metadaten aus dem Suchindex, sonst aus der laufenden
  Analyse) und dazu Dokumente aus der Sammlung, die zu Korrespondent,
  Kategorie und Steuerjahr passen, jeweils mit ihrem Ablageort. Bei Fragen
  nach dem Ordner steht der Vorschlag der Sortierlogik mit im Kontext. Der
  Bezug gilt für alle weiteren Fragen, bis ✕ ihn entfernt oder beim nächsten
  Wechsel in den Chat ein anderes PDF ausgewählt ist. Ohne KI zeigt der Chat
  wie bisher die gefundenen Dokumente, bei der Ordnerfrage zusätzlich den
  Vorschlag der Sortierlogik.
- **Schief gescannte Seiten gerade ausrichten** (#165): Zieht der Scanner ein
  Blatt schief ein, misst PDFSM den Winkel und dreht den Seiteninhalt gerade.
  Neue Scans im ersten Vorrang-Ordner werden beim nächsten Indexlauf von selbst
  ausgerichtet, auch wenn das Scanprogramm schon eine Textebene geschrieben hat
  (Einstellungen › Suche › „Schief gescannte Seiten gerade ausrichten“: nur
  neue Scans, aus oder alle neu eingelesenen). Einzelne PDFs per Rechtsklick ›
  Drehen › „Gerade ausrichten“, auch für mehrere markierte PDFs, rückgängig mit
  Strg+Z. Das Scanbild wird nicht neu berechnet oder komprimiert, eine
  vorhandene Textebene dreht mit. Wie bei der Textebene entsteht beim
  automatischen Ausrichten vorher eine Sicherungskopie, und die Änderung steht
  im Protokoll. Drehen, Textebene und Ausrichten entstehen in einem Schritt.
  Ersetzt den Umweg über `ocrmypdf --deskew` in WSL. Das Ergebnis ist ein
  normales PDF, kein PDF/A.
- **Gedrehte Scans richtig herum** (#151): Liest die Texterkennung eine
  Seite nicht, weil sie auf dem Kopf steht oder quer liegt, versucht sie die
  drei anderen Lagen und nimmt die beste. Die Suche findet den Text dann auch
  in falsch herum eingelegten Scans. So herum wird die PDF beim nächsten
  Indexlauf gespeichert, standardmäßig nur für neue Scans im ersten
  Vorrang-Ordner (Einstellungen › Suche › „Gedrehte Seiten richtig herum
  speichern“: nur neue Scans, aus oder alle). Das gilt auch, wenn der Scan bis
  dahin schon einsortiert ist. Geändert wird nur die Drehangabe der Seite, das
  Scanbild bleibt unverändert. Wie bei der Textebene entsteht vorher eine
  Sicherungskopie, die Änderung steht im Protokoll („Geänderte PDFs anzeigen /
  rückgängig machen…“, Spalte „Gedreht“) und lässt sich zurücknehmen. Mit
  Textebene entstehen Drehung und Textebene in einem Schritt. Bleibt eine Datei
  ungedreht, liegt die Textebene trotzdem passend auf dem Scan. Signierte,
  verschlüsselte, PDF/A- und geöffnete Dateien bleiben unberührt. Eine
  aufrechte Seite kostet keinen zusätzlichen Erkennungslauf, eine falsch
  liegende drei.

### Geaendert
- **Kompakteres Detail-Panel: Vorschläge einklappbar** (#146): Die
  Vorschlagsliste steht nicht mehr als eigener Block über dem Namen, sondern
  eingeklappt in der Gruppe „Neuer Dateiname“. Rechts in deren Kopfzeile
  zeigt ein Pfeil „Vorschläge (n)“, wie viele Vorschläge es gibt; ein Klick
  klappt darunter den Schalter „Ordnerstruktur im Namen“, „Muster
  bearbeiten…“ und die Liste auf. Eingeklappt (Standard) bleiben nur
  Namensfeld, Vorschau und Warnung stehen, und die Vorschau der PDF bekommt
  den Platz. Der oberste Vorschlag wird wie bisher automatisch als Dateiname
  eingetragen. Der gewählte Zustand gilt für alle folgenden Dokumente und
  bleibt nach einem Neustart erhalten; treffen KI-Vorschläge im Hintergrund
  ein, zählt der Pfeil mit, ohne aufzuklappen.
- **Ordner im linken Fenster als Zeilen** (#147): Unterordner und „..“
  stehen nicht mehr als große Kacheln zwischen den PDFs, sondern als schmale
  Zeilen darüber – Symbol, Name und rechts in Grau die Anzahl PDFs, z. B.
  „📁 Archiv … 365 PDFs“. Ab knapp 500 Pixel Breite stehen sie in zwei
  Spalten, sonst in einer. Lange Namen werden gekürzt, der volle Pfad steht im
  Tooltip. Höhe und Schrift der Zeilen sind fest; die Kachelgröße
  (Klein/Mittel/Groß) gilt nur noch für die PDFs. Klick auf „..“, Doppelklick
  auf einen Ordner, Ablegen von PDFs per Drag & Drop und das Kontextmenü
  funktionieren wie bisher.

### Behoben
- **Tiefe Zielordner liessen sich nicht aufklappen**: Der Zielordner-Baum
  liest nur drei Ebenen unter jedem Zielordner ein. Ordner auf der dritten
  Ebene zeigten deshalb keinen Pfeil, auch wenn sie Unterordner hatten.
  Jetzt bekommen sie den Pfeil, und die Unterordner werden beim ersten
  Aufklappen nachgeladen, samt PDF-Zaehler. Das gilt auch, wenn eine PDF beim
  Ziehen ueber dem Ordner verweilt.
- **macOS (Intel): Release-Build gescheitert**: Für Intel-Macs gibt es von
  `cryptography` ab Version 49 und von `pikepdf` ab 10.14 keine fertigen
  Pakete mehr. Beim Bau aus dem Quellcode passten die mitgelieferte und die
  benötigte OpenSSL-Bibliothek nicht zusammen, und `pdfsm-dienst` brach beim
  Start der KI-Anbindung (MCP) ab. Deshalb ist v0.24.0 nicht erschienen. Auf
  Intel-Macs bleiben beide Pakete jetzt bei der letzten Version mit fertigem
  Paket. Der Dienst-Rauchtest findet die Programme auch unter macOS.

## [0.24.0] - 2026-11-06

> Nicht veröffentlicht: Der Release-Build scheiterte auf macOS (Intel). Alle
> Änderungen dieser Version sind mit v0.25.0 erschienen.

### Neu
- **Dokumentensuche, Grundstein** (Integration von PDFsuche, Phase 1): Neues,
  Qt-freies Modul `src/search` mit lokalem Volltextindex (SQLite FTS5) ueber
  PDFs mit OCR, Office-Dateien (docx, xlsx, odt, doc, xls), Markdown und Mails
  (Thunderbird-mbox, .eml, .msg), uebernommen aus dem bisher eigenstaendigen
  Programm PDFsuche und mit 77 Tests abgesichert. Noch ohne Oberflaeche und
  ohne Einrichtung: Kommandozeile `python -m src.search.dienst` (Befehle
  `index`, `suche`, `lesen`, `status`, `web`, `mcp`). Entwurf und Plan:
  `docs/SUCHE_ARCHITEKTUR.md`.
- **Dokumentensuche, bekannte Schwaechen behoben** (Phase 1b): `.msg`-Dateien
  werden am Inhalt erkannt - Outlook-Container ueber extract-msg, als Text
  gespeicherte Mails wie `.eml`, alles andere (z. B. Tcl-Nachrichtenkataloge,
  die ebenfalls `.msg` heissen) gilt als leer statt als Lesefehler; leere
  Dateien jeder Art ebenso. Fehlertexte sind kurz, einzeilig und ohne
  Dateipfad. Thunderbird-Postfaecher sichern beim Lesen alle 30 s einen
  Zwischenstand (bis wohin lueckenlos gelesen); ein abgebrochener Lauf setzt
  dort fort, statt das Postfach von vorn zu lesen. Excel-Datumswerte in xlsx
  erscheinen als `TT.MM.JJJJ[ HH:MM]` statt als Seriennummer (Zellformate aus
  `styles.xml`: eingebaute und eigene Datumsformate, 1904-Datumssystem). Nach
  einem vollstaendigen Lauf verschwinden Eintraege, die ausserhalb aller
  konfigurierten Ordner liegen (bisher blieben sie fuer immer stehen).
- **Dokumentensuche, Plattformschicht** (Phase 2): Alles
  Betriebssystem-abhaengige liegt jetzt in `src/search/plattform.py`, damit
  die Suche unter Windows und macOS gleich laeuft - Dateisperre gegen
  Doppellaeufe, Arbeitsprozesse enden mit dem Dienst (Windows-Job-Objekt bzw.
  Prozessgruppe mit Elternwaechter), Hintergrundprioritaet fuer CPU und
  Festplatte, Erkennung nur in der Cloud liegender Dateien (OneDrive-
  Platzhalter, iCloud-Drive-Platzhalter `.Name.pdf.icloud`,
  File-Provider-Flag), Junctions und Symlinks werden uebersprungen. Neu:
  `pdfsm-dienst index --nur-leerlauf` pausiert den Lauf, solange der Nutzer
  aktiv ist (fuer den macOS-Zeitplan; unter Windows erledigt das die
  Aufgabenplanung); das Thunderbird-Profil wird ueber `profiles.ini` gefunden
  und ist der Standard fuer die Postfaecher; der Einrichtungsassistent bekommt
  Vorschlaege fuer Wurzeln (Laufwerke bzw. Benutzerordner und `/Volumes`);
  fehlen Tesseract oder die Sprachdaten `deu+eng`, bleibt die Texterkennung
  aus und der Status nennt den Grund.
- **Dokumentensuche einrichten** (Phase 3): Neue Registerkarte **Suche** in
  den Einstellungen mit allen Optionen - Ordner und Laufwerke (mit
  Vorschlaegen), Vorrang-Ordner, Ausschluesse, Dateiendungen, Mails
  (Thunderbird-Profil wird erkannt), Texterkennung (Sprachen, Seitengrenze,
  Tesseract-Status), Cloud-Dateien, Hintergrundindexierung mit Uhrzeit,
  Browser-Oberflaeche mit Port, Arbeitsprozesse, Speicherort der Datenbank
  und die Stufen fuer die Textebene in gescannten PDFs (aus / nur neue Scans /
  alle, mit Aufbewahrung der Sicherungskopien). Der Einrichtungs-Assistent
  bekommt die Seite „Dokumentensuche“: Sie fragt, ob und welche Ordner
  durchsucht werden (vorbelegt sind Scan- und Zielordner), ob Mails und
  Texterkennung dazukommen und ob taeglich im Hintergrund indiziert wird -
  ohne Zustimmung wird nichts indiziert, alles bleibt auf dem Rechner. Wer
  das fruehere Programm PDFsuche benutzt hat, uebernimmt dessen Einstellungen
  und Datenbank per Dialog oder `pdfsm-dienst migration`: PDFSM findet die
  Installation ueber die Aufgabenplanung bzw. den MCP-Eintrag, prueft die
  Datenbank am Ort (kein laufender Index, Integritaet, Zaehler) und laesst
  sie dort liegen; auf Wunsch wird sie geprueft in das Datenverzeichnis
  kopiert.
- **Reiter „Suche“ im Hauptfenster** (Phase 4): Neben „Vorschau“ und „Chat“
  gibt es den Reiter **Suche** (auch Ansicht > Volltextsuche, Strg+Umschalt+F)
  fuer die Volltextsuche in PDFs (auch gescannten), Office-Dateien, Markdown
  und Mails. Suchfeld mit Hilfe zur Syntax (Wortfolgen, ODER/NICHT, Wortanfang,
  Naehe), Filter fuer Typ, Ordner, Zeitraum und Sortierung, Trefferliste mit
  hervorgehobenen Fundstellen und Seiten- bzw. Blattangabe, weitere Treffer auf
  Knopfdruck. Ein Klick zeigt die PDF rechts in der Vorschau direkt auf der
  Trefferseite (der Link „S. 3“ springt weiter), Office-Dateien, Markdown und
  Mails erscheinen als Text mit Hervorhebung. Aktionen je Treffer: Oeffnen (PDFs
  wie in den Einstellungen gewaehlt), im Explorer bzw. Finder zeigen, Pfad
  kopieren, Mails mit dem Mailprogramm oeffnen oder als `.eml` speichern.
  Unten steht der Indexstand (Dokumente je Typ, OCR-Rueckstand, laufender
  Lauf) mit „Jetzt indizieren“ fuer die Vorrang-Ordner und „Kompletten Lauf
  starten“. Alle Abfragen laufen im Hintergrund, die Oberflaeche bleibt
  bedienbar; solange die Suche nicht eingerichtet ist, fuehrt ein Hinweis zu
  Einstellungen > Suche.
- **Eine Such-Datenbank** (Phase 5): Volltext und die PDFSM-Metadaten
  (Korrespondent, Kategorie, Steuerjahr, Betrag, Buchungsdatum,
  Zusammenfassung, Schlagwoerter) liegen jetzt gemeinsam im Suchindex. Beim
  ersten Start wird die bisherige Suchtabelle einmalig uebernommen; die
  Metadaten jeder sortierten PDF liest der Index ausserdem aus der Datei
  selbst (Info-Dict und XMP), so dass auch auf anderen Rechnern sortierte
  PDFs ihre Werte mitbringen. Werte, die PDF Sortier Meister gesetzt hat,
  haben Vorrang. Der Reiter **Suche** bekommt dafuer Filter fuer Steuerjahr,
  Kategorie, Korrespondent und Betrag (auch ohne Suchbegriff), die
  Werkzeugleisten-Suche (Strg+F) samt Filterleiste zeigt ihre Treffer dort,
  und Chat-Zitate oeffnen die PDF direkt auf der Seite der Fundstelle.
  Umbenennen, Verschieben, Loeschen, Kopieren, Stapeln, Teilen und
  Zusammenfuegen melden sich sofort beim Index (im Hintergrund), der
  Dokumenten-Chat sucht im neuen Index (auch Mails und Office-Dateien).
- **Nie doppelt OCR**: Die PDF-Analyse holt ihren Text aus dem Suchindex,
  wenn er aktuell ist, und nutzt sonst dieselbe Texterkennung wie der Index
  (Tesseract, deu+eng, 300 dpi, hoechstens fuenf Bildseiten interaktiv);
  was sie erkennt, geht an den Index zurueck. Ein OCR-Cache nach Bildinhalt
  sorgt dafuer, dass erkannter Text Umbenennen, Verschieben, das Schreiben
  von Metadaten in die PDF, Stapeln, Teilen und Kopieren ueberlebt; fuer den
  Altbestand wird der Cache beim naechsten vollstaendigen Lauf nachgefuellt.
  Die Datenbank wird beim ersten Zugriff in-place auf Schema-Version 2
  erweitert (keine OCR geht verloren). `pdfsm-dienst suche` und das
  MCP-Werkzeug `suche` kennen die Filter `steuerjahr`, `kategorie` und
  `korrespondent`.
- **Textebene in gescannten PDFs** (Phase 5b, standardmaessig aus): Auf
  Wunsch legt PDF Sortier Meister den erkannten Text als unsichtbare Ebene in
  die PDF. Dann finden ihn auch die Explorer-Suche, Acrobat und PaperPort, und
  man kann ihn markieren. Das Scanbild bleibt byte-genau erhalten, die Datei
  waechst um rund 3 KB je Seite. Einstellbar unter Einstellungen > Suche:
  nur neue Scans aus dem Scan-Eingang oder auch der Altbestand. Fuer den
  Altbestand zeigt PDF Sortier Meister vorher eine Schaetzung von Dauer,
  OneDrive-Upload und Platz der Sicherungskopien. Geschrieben wird beim
  naechsten Indexlauf, auch wenn die Datei inzwischen einsortiert ist. Vor
  jeder Aenderung entsteht eine Sicherungskopie (Standard 30 Tage), die neue
  Fassung wird vor dem Ersetzen geprueft. Signierte, verschluesselte und
  PDF/A-Dateien, schreibgeschuetzte, geoeffnete und nur in der Cloud liegende
  Dateien bleiben unberuehrt. Ein Protokoll zeigt alle geaenderten PDFs und
  nimmt einzelne Aenderungen zurueck. Ein laufender Indexlauf laesst sich im
  Reiter **Suche** anhalten. Auf der Kommandozeile gibt es
  `pdfsm-dienst textebene` (schaetzen, protokoll, rueckgaengig, schreiben).
- **Dokumentensuche im Hintergrund** (Phase 6): PDF Sortier Meister bringt
  den Hintergrunddienst `pdfsm-dienst` mit, unter Windows zusaetzlich
  `pdfsm-dienstw` ohne Konsolenfenster. Ist unter Einstellungen > Suche die
  taegliche Indexierung eingeschaltet, richtet PDF Sortier Meister beim
  Speichern eine Aufgabe in der Windows-Aufgabenplanung ein, ohne
  Administratorrechte. Sie startet erst, wenn der Rechner zehn Minuten nicht
  benutzt wurde, und haelt an, sobald jemand weiterarbeitet. Unter macOS
  uebernimmt das ein LaunchAgent. Die Browser-Oberflaeche der Suche laesst
  sich bei der Anmeldung starten oder im Reiter **Suche** mit „Im Browser
  öffnen“. KI-Assistenten wie Claude erreichen den Index ueber
  `pdfsm-dienst mcp`, mit denselben Werkzeugnamen wie bisher. Beim
  Deinstallieren werden die Aufgaben entfernt; Einstellungen und Index
  bleiben erhalten.
- **KI kennt die Ablageorte aehnlicher Dokumente**: Beim Beurteilen eines
  neuen Scans bekommt die KI aus der Datenbank (Sortierhistorie und
  Suchindex) bis zu fuenf aehnliche, bereits einsortierte Dokumente mit
  Ordner und Jahr. Sie nennt daraufhin einen Zielordner, der als
  Ordnervorschlag „KI: aehnliche Dokumente liegen dort“ ganz oben erscheint
  bzw. einen vorhandenen Vorschlag bestaetigt. Jahres-Regel: Eine Rechnung,
  die fast genauso aussieht wie eine in „Steuer 2024“, gehoert trotzdem in
  den Ordner fuer ihr eigenes Jahr. Der Prompt sagt das ausdruecklich und
  nennt die passende Jahres-Variante („Steuer 2026/…“), und uebernimmt die KI
  doch das Beispieljahr, korrigiert PDFSM den Ordner auf das Dokumentjahr.
- **Strata als lokaler KI-Anbieter**: In den Einstellungen gibt es den
  Anbieter „Strata“ fuer einen lokalen Modell-Server mit OpenAI-kompatibler
  Schnittstelle (Standard `http://127.0.0.1:8080/v1`, Angabe ohne `/v1`
  geht auch). Strata braucht einen eigenen API-Key, schickt aber nichts ins
  Internet und zaehlt deshalb nicht als Cloud-Anbieter. Ohne Modellangabe
  nimmt PDFSM das Modell, das der Server gerade geladen hat; „Modelle
  aktualisieren“ und „Verbindung testen“ funktionieren. Die Server-URL wird
  jetzt pro Anbieter gemerkt, Ollama- und Strata-URL ueberschreiben sich
  nicht mehr.
- **PDFs stapeln wie in PaperPort**: Eine PDF (oder eine Mehrfachauswahl)
  auf eine andere PDF ziehen haengt ihre Seiten hinten an. Die Ziel-Kachel
  leuchtet beim Darueberziehen orange gestrichelt auf; die Ziel-PDF behaelt
  Namen und Metadaten, die gezogenen PDFs aus demselben Ordner gehen im
  Stapel auf. PDFs aus anderen Ordnern (z. B. aus dem Explorer gezogen)
  werden nur gelesen und bleiben, wo sie sind. Keine Rueckfrage - `Ctrl+Z`
  macht das Stapeln rueckgaengig; die Originale liegen dafuer 30 Tage unter
  `%APPDATA%\PDF_Sortier_Meister\stapel_sicherung`.
- **Ordnerbaum beim Ziehen**: Wer eine PDF an den oberen oder unteren Rand
  des Zielordner-Baums zieht, laesst den Baum jetzt automatisch scrollen
  (bisher blieb er stehen, Ordner ausserhalb des sichtbaren Bereichs waren
  per Drag & Drop unerreichbar). Verweilt die PDF kurz ueber einem
  zugeklappten Ordner, klappt er auf.
- **Feld „Datum“ im Detail-Panel** (#132): Das Dokumentdatum steht jetzt als
  eigenes Metadaten-Feld (JJJJ-MM-TT) neben dem Steuerjahr und wird in die
  PDF geschrieben (`Buchungsdatum`). Es ist die eine Quelle fuer `{datum}` in
  den Dateinamen-Mustern und belegt das Steuerjahr vor - solange das
  Steuerjahr nicht bewusst anders gesetzt wurde, folgt es dem Datum. Eingabe
  auch als „12.3.2004“ oder „12. Maerz 2004“ (wird beim Verlassen des Felds
  normalisiert); Unlesbares wird rot markiert und nicht gespeichert. In der
  Vorschau: Datum markieren, Rechtsklick, „Als Datum uebernehmen“ - kann die
  Texterkennung auch die Markierung nicht lesen, steht der Text rot im Feld
  und wird durch die eigene Eingabe ersetzt. Bereits sortierte PDFs mit
  Metadaten, aber ohne Datum, zeigen das Feld leer (kein „teilweise
  gespeichert“ nur wegen des Analyse-Datums).
- **Kleinere Kacheln im Scan-Bereich** (#117, Probelauf): Ueber der
  PDF-Liste links steht jetzt „Ansicht: Klein / Mittel / Gross“, wie die
  Symbolgroesse im Explorer. Standard ist „Klein“: Kachel etwa halb so breit
  wie bisher, das Bild fuellt die Kachelbreite und zeigt den Kopf der Seite
  (unten abgeschnitten) statt einer winzigen Gesamtseite; „Mittel“ zeigt die
  ganze Seite verkleinert, „Gross“ entspricht der bisherigen Darstellung.
  Bei kleinen und mittleren Kacheln blendet der Mauszeiger auf
  einer PDF nach kurzem Verweilen die grosse Vorschau neben der Kachel ein;
  Ordner-Kacheln haben keine Vorschau. Die Wahl wird gespeichert
  (`tile_view`). Das Thumbnail wird weiterhin in 140x160 gerendert und
  gecacht, kleinere Ansichten skalieren nur herunter. Die wirkungslose
  Einstellung „Thumbnail-Groesse“ unter Allgemein entfaellt; dort steht ein
  Hinweis auf die neue Auswahl.
- **Kategorie sofort im Dateinamen** (#113): Wer im Detail-Panel eine
  Kategorie, einen Korrespondenten oder ein anderes Metadaten-Feld
  eintraegt, sieht den Dateinamen-Vorschlag sofort nachziehen: Die
  Vorschlagsliste rendert mit den neuen Werten, und solange der Dateiname
  aus der Liste stammt (oberste Zeile, angeklickte Zeile, KI-Ergebnis),
  folgt er der Eingabe. Ein selbst getippter Name bleibt unangetastet. In
  KI-Vorschlaegen werden „Sonstiges“/„Unbekannt“ und die alte Kategorie
  bzw. der alte Korrespondent durch die Eingabe ersetzt.
- **KI-Prompt:** Neue Regel gegen nichtssagende Dateinamen („Sonstiges“,
  „Unbekannt“, „Dokument“, „Scan“); passt keine Standard-Kategorie, soll
  die KI konkret benennen, worum es geht.

### Geaendert
- **Textebene für neue Scans ist Standard**: Gescannte PDFs ohne Text im
  Scan-Eingang bekommen den erkannten Text als unsichtbare Ebene, mit
  Sicherungskopie und Protokoll. Abschalten lässt sich das im Assistenten
  (Häkchen) und unter Einstellungen > Suche > Textebene („Aus“).
- **Neue Abhaengigkeit PyQt6-Pdf:** Seit PyQt6 6.12 (Oktober 2026) liegen
  die Module `QtPdf` und `QtPdfWidgets` der integrierten PDF-Vorschau im
  eigenen Paket `PyQt6-Pdf`. `requirements.txt` und `pyproject.toml`
  verlangen jetzt `PyQt6>=6.12` und `PyQt6-Pdf>=6.140`; bei einer
  bestehenden Installation einmal `pip install -r requirements.txt`
  ausfuehren. War vorher PyQt6 < 6.12 installiert, danach zusaetzlich
  `pip install --force-reinstall --no-deps PyQt6-Pdf PyQt6-Pdf-Qt6`: pip
  loescht beim Entfernen der alten Version die Dateien, die `PyQt6-Pdf`
  gerade installiert hat, und die App startet dann mit `ModuleNotFoundError:
  No module named 'PyQt6.QtPdf'`. Der Programmstart nennt in diesem Fall
  jetzt genau diese Befehle. Ohne das Paket startet die Vorschau nicht, und
  die Tests auf GitHub Actions schlugen seit dem 5. November 2026 beim
  Einsammeln fehl.
- **Ollama-Fehler nennen den Grund:** Antwortet Ollama mit einem
  HTTP-Fehler, steht im Log und in Fehlermeldungen jetzt der Text aus der
  Antwort, z. B. `Ollama HTTP 500: llama runner process has terminated:
  exit status 0xc0000409` (Modell beim Laden abgestuerzt) statt nur
  `Ollama HTTP 500`. Gilt fuer KI-Anfragen und den Modell-Download im
  Assistenten.
- **Erst-Klick auf eine noch nicht analysierte PDF** (#108, Teil 2): Waehrend
  die Texterkennung laeuft, zeigt die Kachel „Analysiere…“, der Mauszeiger
  wird zum Wartezeiger und die Statusleiste erklaert, dass OCR einige
  Sekunden dauern kann. Dieselbe PDF wird nicht mehr mehrfach analysiert,
  wenn sie gleichzeitig vom Vorab-Laden und vom Klick angefordert wird.
- **Log:** Zu jeder Analyse steht jetzt eine Zeile `Analyse <datei> <ms>:
  seiten … | ocr ja/nein | zeichen …`, und der Klick-Pfad nach einer
  Analyse loggt als `Klick nach Analyse …`. Damit ist im Log sichtbar, ob
  eine Wartezeit von der OCR oder von der Oberflaeche kommt.
- **Vergleich mit paperless-ngx neu geschrieben** (#112): Stand 09/2026 gegen
  paperless-ngx v3.1.3 (native KI und RAG seit v3.0), mit Feature-Tabellen,
  21 belegten Luecken, Bewertung der Server-Frage (Antwort: nein) und
  Hinweisen zum Zusammenspiel. README nennt jetzt die bekannten Grenzen
  (Loeschen ohne Papierkorb, OCR fuenf Seiten, Suchindex 5.000 Zeichen),
  die Regeln ehrlich als Hinweis und 850+ Tests; Docstrings und
  ENTWICKLUNGSSTAND entsprechend angeglichen, Release-Checkliste um den
  Vergleich ergaenzt.
- **Browser-Oberfläche: Hinweis zum automatischen Start**: Die Einstellung
  „Bei der Anmeldung automatisch starten“ (standardmäßig aus) erklärt jetzt,
  dass sie nicht nötig ist – „Im Browser öffnen“ startet die Oberfläche bei
  Bedarf – und dass Virenscanner wie Microsoft Defender die Anmeldeaufgabe
  eines unsignierten Programms als verdächtig melden können (#163).
- **Neue Modell-Empfehlungen für Ollama**: Der Assistent empfiehlt bei
  16 GB Grafikspeicher und mehr `gpt-oss:20b` (14 GB), ab 10 GB das neue
  `gemma4:12b` (8 GB, mehrsprachig deutlich stärker als Gemma 3; braucht ein
  aktuelles Ollama), ab 4 GB weiter `gemma3:4b`. Die Vorschlagslisten in den
  Einstellungen sind entsprechend aktualisiert; die Liste der Ollama-Cloud-
  Modelle enthält nur noch Modelle, die es auf ollama.com noch gibt.
- **Dokumentation**: Die README beschreibt die Dokumentensuche (Suche über
  den ganzen PC, Hintergrundlauf, Textebene, Browser-Oberfläche) und wie man
  sie in Claude Code oder Claude Desktop als MCP-Server einträgt; die
  Datenschutz-Tabelle nennt Suche und MCP. Neu: `docs/SUCHE_SCHEMA.md` mit dem
  Aufbau der Such-Datenbank (Version 2) für eigene Auswertungen.
  `docs/ARCHITECTURE.md` beschreibt, dass der Chat aus diesem Index liest.

### Behoben
- **Hintergrundindexierung, wenn der Rechner nachts aus ist**: Die
  Einstellung heißt jetzt „Einmal täglich im Hintergrund indizieren, sobald
  der Rechner nicht benutzt wird“ mit „Frühestens ab“ (Standard 00:00) statt
  einer festen Uhrzeit. War der Rechner zu dieser Zeit aus, wird der Lauf
  nach dem Einschalten nachgeholt, aber erst, wenn der Rechner zehn Minuten
  nicht benutzt wurde. Unter macOS startet die Indexierung dafür zusätzlich
  bei der Anmeldung und wartet auf Leerlauf, höchstens einmal am Tag.
- **Übernahme einer vorhandenen PDFsuche** (Dokumentensuche): Korrespondent,
  Steuerjahr, Betrag und die anderen Angaben, die PDF Sortier Meister vor der
  Übernahme im Suchindex gespeichert hatte, kommen in die übernommene
  Datenbank mit. Die Datenbank wird bei der Übernahme gleich auf den neuen
  Stand gebracht.
- **Browser-Oberfläche der Suche**: Öffnet man dort ein Dokument oder seinen
  Ordner, erscheint das Programm (Excel, Word, Mailprogramm, Explorer) jetzt
  im Vordergrund statt hinter dem Browser (Windows).
- **KI-Assistenten (MCP)**: Die Beschreibungen der Werkzeuge `suche`,
  `dokument_lesen` und `index_status` erscheinen ohne überflüssige Einrückung.
- **Neuer Unterordner ist sofort markiert**: Nach „Neuen Unterordner
  erstellen“ im Kontextmenue des Zielordner-Baums wurde der ganze Baum neu
  aufgebaut und der neue Ordner musste gesucht werden. Jetzt wird er direkt
  unter seinem Elternordner eingehaengt, der Pfad aufgeklappt und der Ordner
  markiert und ins Bild gescrollt. Er wird nur markiert, nicht angeklickt:
  die ausgewaehlte PDF wird also nicht verschoben. Auch Ordner unterhalb der
  geladenen Baumtiefe erscheinen jetzt.
- **KI-Statusanzeige war gruen, obwohl die lokale KI nicht arbeiten
  konnte**: „LLM: Ollama/…“ zeigte nur, dass ein Anbieter eingestellt ist.
  Fuer lokale Server (Ollama, Strata) prueft PDFSM jetzt im Hintergrund beim
  Start, nach dem Speichern der Einstellungen, jede Minute und nach einem
  KI-Fehler, ob der Server antwortet. Bei Ollama muss auch das eingestellte
  Modell installiert sein. Die Anzeige ist grau, solange die Pruefung laeuft,
  und rot, wenn etwas fehlt. Der Tooltip nennt den Grund. Cloud-Anbieter
  bleiben wie bisher gruen.
- **KI-Statusanzeige sagt jetzt, was zu tun ist**: Antwortet Ollama zwar,
  kann aber kein Modell laden (z.B. fehlender `llama-server` nach einem
  abgebrochenen Update), wurde die Anzeige nach jeder Minutenpruefung wieder
  gruen. Jetzt zaehlt der echte Fehler einer KI-Anfrage: die Anzeige bleibt
  rot (mit ⚠), bis wieder eine Anfrage gelingt oder die Einstellungen
  geaendert werden - das gilt auch fuer Cloud-Anbieter (z.B. ungueltiger
  API-Key, Guthaben aufgebraucht). Der Tooltip nennt in einfachen Worten
  Problem und Abhilfe („Ollama neu installieren bzw. aktualisieren“,
  „ein vorhandenes Modell auswaehlen“ ...), ein Doppelklick oeffnet die
  Einstellungen. Fehler, die nur ein einzelnes Dokument betreffen („KI hat
  keinen Vorschlag geliefert“), faerben die Anzeige nicht rot. Nach einem
  Fehler fragt PDFSM jede Minute eine gescheiterte PDF erneut an; klappt das
  wieder, holt die Vorabfrage die uebrigen von selbst nach. Der Dialog
  „Hintergrund-Analyse“ zeigt denselben Hinweis und hat einen Knopf
  „Einstellungen oeffnen“.
- **Falsches Jahr im Dateinamen und Steuerjahr** (#132): Als Dokumentdatum
  galt bisher das *juengste* Datum im Text - eine Frist, ein Eingangsstempel
  oder ein OCR-Lesefehler mit spaeterem Jahr machte aus einem Brief von 2004
  ein Dokument von 2006, und das Steuerjahr folgte. Fand die Texterkennung
  gar kein Datum, nahm die KI stillschweigend das Scandatum der Datei. Jetzt
  zaehlt ein beschriftetes Datum („Datum:“, „Rechnungsdatum“, „Ort, den“)
  zuerst, danach das erste Datum in Lesereihenfolge (Briefkopf); Daten hinter
  „geboren“, „gueltig bis“, „faellig“, „Frist“ oder „Eingang“ nur als
  Notnagel. Der KI-Prompt erklaert Fristen und Scandatum ausdruecklich als
  Nicht-Dokumentdatum, verlangt das Datum als eigenes Metadatum und bekommt
  den Namen des Quellordners („Briefe 2004“) als Hinweis mit.
- **MwSt-Satz 7 % wurde staendig vorgeschlagen**, auch bei Dokumenten ohne
  jede Steuerangabe: Im KI-Prompt stand „7“ als Beispielwert, den viele
  Modelle einfach uebernahmen. Die Beispiele heissen jetzt „19 oder 7 oder
  UNBEKANNT“ bzw. „JJJJ oder UNBEKANNT“, eine Prompt-Regel verlangt
  Betraege/MwSt/IBAN nur bei Rechnungen und Belegen, und ein Steuersatz, der
  im Dokumenttext nicht vorkommt, wird verworfen. Das Feld bleibt dann leer.
- **Fehlerdialog nach „Verschieben nach…“:** Das Verschieben ueber den
  Ordnerauswahl-Dialog lief durch, meldete danach aber „Verschieben
  fehlgeschlagen“ (undefinierte Variable beim Aktualisieren der
  Ordneransicht).
- **Drop auf gruene Vorschlagskacheln** verschiebt die PDF jetzt wirklich;
  vorher passierte beim Loslassen nichts.
- **Kontextmenue der Vorschlagskacheln:** Der wirkungslose Eintrag „Aus
  Zielliste entfernen“ ist dort weg (Vorschlaege sind Unterordner, keine
  Eintraege der Zielliste).
- **Zielordner entfernen** scannt den Zielbaum nur noch einmal statt zweimal.
- **Tooltip im Zielbaum** nennt jetzt die Tastatur-Navigation (Pfeil rechts
  klappt auf, * alle Unterordner) und den Rechtsklick.

- **Lizenz-Angaben konsistent:** Der Über-Dialog nannte „MIT License“, 16
  Modul-Header ebenfalls; das Projekt steht seit Juli 2026 unter
  GPL-3.0-or-later. Beides korrigiert, der Lizenztext liegt jetzt als
  `LICENSE.txt` im Installer und im portablen ZIP (und in `_internal/`).
- **Erststart:** Die Hinweise „Erste Schritte“ und „Backup empfohlen“
  erschienen über dem noch offenen Einrichtungsassistenten. Sie kommen jetzt
  erst, wenn der Assistent geschlossen ist.

- **Klick auf eine gescannte PDF dauerte 7 Sekunden** (#108, Teil 1): Beim
  Anklicken lief die Texterkennung (OCR) noch einmal komplett durch, obwohl
  der Text laengst im Cache lag. Die Dateinamen-Vorschlaege „Automatisch
  erkannt“ nutzen jetzt den Cache und oeffnen die PDF nur noch, wenn
  wirklich etwas fehlt. Betrifft alle vier Wege: Klick, KI-Nachlieferung,
  Suchfeld leeren und den Umbenennen-Dialog. Nebenbei: Datumsangaben aus dem
  Cache erscheinen in den Vorschlaegen wieder als „2026-05-12“ statt
  „2026-05-12 00:00:00“.

## [0.23.0] - 2026-08-30

### Geaendert
- **Einheitliche Vorschlagsliste im Detail-Panel** (#106): Die Auswahl
  „Muster“ unter der Liste ist weg. Stattdessen stehen alle Vorschlaege in
  einer Liste: KI-Vorschlag, je Vorlage ein Muster-Vorschlag (Rechnungen &
  Belege, Akten & Projekte, Buero-Kuerzel, eigenes Muster aus den
  Einstellungen) sowie „Automatisch erkannt“, „Datum + Kategorie“ und
  „Kategorie + Nummer“. Wer einen Vorschlag anklickt, macht dessen Art zum
  Standard: Beim naechsten Dokument steht sie ganz oben und wird als
  Dateiname uebernommen, die uebrigen ruecken eine Stufe nach unten
  (Config-Schluessel `suggestion_kind_order`). Muster-Zeilen erscheinen nur,
  wenn mindestens zwei Platzhalter einen Wert haben; „Nur Datum“ wird nicht
  mehr angeboten.
- **„Gelernt“-Vorschlaege werden zu KI-Beispielen:** Die alten „Gelernt:
  aehnlich zu …“-Zeilen (irgendein frueherer Dateiname mit einem gemeinsamen
  Stichwort) sind aus dem Detail-Panel verschwunden. Stattdessen bekommt die
  KI die Dateinamen, die man fuer wirklich aehnliche Dokumente gewaehlt hat
  (Firma/Person aus dem Namen kommt im Text vor oder mindestens zwei
  Stichwoerter stimmen ueberein), als Stil-Beispiele in den Prompt. Was man
  waehlt oder korrigiert, praegt so den naechsten Vorschlag.
- **Kopfzeile ueber den Vorschlaegen:** Rechts neben dem Titel gibt es den
  Schalter „Ordnerstruktur im Namen“ (dieselbe Einstellung wie *Beim
  Verschieben* im Einstellungsdialog, wirkt sofort) und „Muster bearbeiten…“,
  das die Einstellungen direkt auf dem Tab *Dateinamen* oeffnet.
- **Neues Muster wirkt sofort:** Wird in *Einstellungen > Dateinamen* ein
  anderes Muster gespeichert, steht es im Detail-Panel sofort ganz oben in
  den Vorschlaegen und wird als neuer Dateiname uebernommen.
- **Muster ohne Tastatur zusammenklicken** (Einstellungen > Dateinamen):
  Unter den Platzhalter-Chips gibt es jetzt „Leerzeichen“, „_“ und „-“ sowie
  „Zuruecknehmen“, das den letzten Baustein vor dem Cursor entfernt (ganzer
  Platzhalter samt Trennzeichen, oder ein einzelnes Zeichen). Ein Chip-Klick
  setzt automatisch „_“ zwischen zwei Platzhalter; wer vorher „-“ oder
  Leerzeichen klickt, bekommt stattdessen dieses.
- **Eigene Muster speichern** (Einstellungen > Dateinamen): „Muster
  speichern…“ legt das Muster im Feld unter einem Namen ab. Es erscheint
  danach in der Vorlagen-Liste und als eigene Muster-Zeile bei den
  Vorschlaegen im Detail-Panel; „Loeschen“ entfernt es wieder
  (Config-Schluessel `custom_patterns`).
- **Text aus der Vorschau in die Metadaten** (#109): In der PDF-Vorschau
  laesst sich Text mit der Maus markieren; Rechtsklick bietet „Als … uebernehmen“
  fuer jedes Metadaten-Feld (Korrespondent, Kategorie, Zusammenfassung,
  Betrag Netto/Brutto, Waehrung, MwSt-Satz, IBAN, Steuerjahr) sowie
  „Kopieren“; IBAN, Betraege, MwSt und Steuerjahr werden dabei bereinigt.
  Funktioniert auch im grossen Vorschau-Fenster („Gross“).
  Ein so uebernommener Korrespondent wird in die Korrespondenten-Verwaltung
  aufgenommen und bei spaeteren Dokumenten, in deren Text er vorkommt,
  automatisch gesetzt - die eigene Schreibweise schlaegt den KI-Vorschlag.
- **Kategorie als Auswahlfeld** (#110): Das Feld „Kategorie“ ist jetzt eine
  editierbare Aufklappliste: zuerst die zuletzt selbst verwendeten
  Kategorien (gemerkt bei jedem Speichern/Verschieben), dann haeufige aus
  der Sammlung (ohne Bandwurm-Eintraege), aufgefuellt mit Standardwerten.

- **Metadaten: neu vs. aus dem PDF:** Hatte die PDF bereits Metadaten,
  werden Felder, deren Wert nicht (so) im PDF steht, pastellgruen
  hervorgehoben (wie Kacheln mit KI-Vorschlag) - bis zum Speichern. Der
  Status lautet dann „Quelle: aus PDF gelesen - gruen = neue Vorschlaege“
  statt des vagen „teils aus PDF, teils Vorschlag“.

### Behoben
- Bei eingeschaltetem „Ordnerstruktur im Namen“ (#42) landete der Name
  samt Ordner-Praefix in der Historie und damit als Beispiel im KI-Prompt -
  die KI haette Ordnernummern erfinden koennen. Gespeichert wird jetzt der
  vom Nutzer gewaehlte Name ohne Praefix.
- Einstellungen > Dateinamen: „Alle Platzhalter“ lag ueber dem letzten Chip
  „{betrag}“ und war unlesbar.
- Verschieben schlug unter Windows mit „Die Datei wird von einem anderen
  Prozess verwendet“ fehl, wenn direkt nach dem Anklicken verschoben wurde
  (Vorschau-/Metadaten-Leser hatten die PDF noch offen). `move_file`
  wiederholt den Vorgang jetzt bei kurzzeitigen Sperren einige Male
  (Virenscanner, OneDrive), bevor es einen Fehler meldet.

## [0.22.0] - 2026-08-29

### Neu
- **Muster-Vorschlaege im Detail-Panel** (#99): Unter der Vorschlagsliste
  gibt es eine Auswahl „Muster“. Der Dateiname nach dem Muster aus
  *Einstellungen > Dateinamen* erscheint als eigener (hellblauer) Vorschlag,
  gebildet aus den Metadaten der ausgewaehlten PDF (Korrespondent, Kategorie,
  Zusammenfassung, Datum, Betrag, Initialen). Ueber die Auswahl laesst sich
  zwischen den Vorlagen und dem eigenen Muster umschalten; die Wahl uebernimmt
  den Namen ins Feld „Neuer Dateiname“. Platzhalter ohne Wert fallen samt
  Trennzeichen weg - es werden keine Beispielwerte eingesetzt.
- **Gruene Kacheln fuer PDFs mit KI-Vorschlag** (#81): Sobald fuer eine PDF
  ein KI-Vorschlag vorliegt (Hintergrund-Abruf, Cache vom letzten Start oder
  manueller KI-Aufruf im Detail-Panel), wird ihre Kachel im Scan-Ordner gruen
  hinterlegt; der Tooltip nennt den Grund. Die Auswahl (blau) bleibt sichtbar.
- **Daten sichern und wiederherstellen** (#98): *Extras > Daten sichern
  (ZIP)…* packt Datenbank (Verlauf, Suchindex/RAG, Korrespondenten, Regeln),
  KI-Cache, ML-Modell und Einstellungen in ein ZIP - SQLite-Dateien als
  konsistenter Schnappschuss auch bei laufender Anwendung. *Extras > Daten
  aus Sicherung wiederherstellen…* merkt ein solches Archiv vor; beim
  naechsten Start werden die Dateien eingespielt, die bisherigen bleiben
  unter `restore_previous` im Datenordner erhalten. Gedacht fuer Umzug oder
  Neuinstallation.

### Geaendert
- Detail-Panel: Die gruene Vorschau-Zeile unter „Neuer Dateiname“ erscheint
  nur noch, wenn der endgueltige Name vom Eingetippten abweicht (ersetzte
  Zeichen, E-Mail-Adresse) - sonst stand derselbe Name zweimal da (#101).

### Entfernt
- Der Schalter „Nur verschieben“ samt Hinweiszeile unter den Metadaten (#100):
  unklar und Platzfresser. Reines Verschieben ohne Umbenennen geht weiter per
  Drag & Drop oder Kontextmenue „Verschieben nach…“.
- Einstellungen > LLM: die wirkungslose Option „Auto-LLM“ und der Hinweis
  zu API-Kosten/TF-IDF (#92).

### Behoben
- Die Muster-Vorschau „Mit aktueller PDF“ in den Einstellungen las die
  Zusammenfassung unter dem alten Schluessel `beschreibung` und fuellte
  `{betreff}` deshalb nie; jetzt teilt sie sich die Zuordnung mit den
  Muster-Vorschlaegen im Detail-Panel.

## [0.21.0] - 2026-08-29

### Geaendert
- **Einstellungen > Dateinamen** neu aufgebaut: Vorlage als Auswahlliste,
  die das Muster-Feld befuellt (Tippen schaltet auf „Eigenes Muster“),
  Platzhalter-Chips zum Anklicken, aufklappbare Legende und eine
  **Live-Vorschau** mit Beispieldokument bzw. „Mit aktueller PDF“ (nutzt
  die KI-Metadaten der ausgewaehlten Datei). Eine Platzhalter-Syntax fuer
  alles: `{datum}`, `{kontakt}`, `{betreff}`, `{kategorie}`, `{initialen}`,
  `{aktenzeichen}`, `{projekt}`, `{betrag}`, `{jahr}`; eigene Platzhalter
  wie `{lieferant}` fuellt die KI nach der Bezeichnung. Alte Muster in
  Grosswort-Schreibweise (`YYYY-MM-DD_Kontakt_Betreff`) werden beim Laden
  automatisch umgestellt. Der KI-Prompt bekommt die Bedeutung jedes
  Platzhalters plus ein gerendertes Beispiel-Ergebnis. Neu `{datum_kompakt}`
  (JJJJMMTT) und Vorlage „Büro-Kürzel voran“ (`{initialen} {datum}-{betreff}`).
- **Leerzeichen bleiben erlaubt** (Bestandssysteme wie
  `JK 069-01-01-20260512-Rechnung`); nur Mehrfach-Leerzeichen und
  Leerzeichen neben `_`/`-` werden entfernt. Beim Verschieben werden
  fuehrende Initialen aus dem KI-Namen nicht mehr verdoppelt
  (`JK 069-…-JK 2026-…`).
- **„Beim Verschieben in einen Ordner“** ist jetzt ein Modus (Namen
  beibehalten / Ordnernummer voranstellen) mit eigener Ergebnis-Vorschau -
  vorher war nicht erkennbar, dass diese Funktion den KI-Namen ueberschreibt.
- **Initialen** stehen unter „Persoenliche Daten“ neben dem Namen
  (Config-Schluessel `owner_initials`, wird aus `folder_naming_initials`
  uebernommen); leer = aus dem Namen abgeleitet. Das Eintippen schaltet die
  Ordner-Benennung nicht mehr heimlich ein. „Verbindung testen“ erscheint
  nur noch auf dem KI-Tab; Tab „Persoenliche Daten“ steht vor „Dateinamen“.

### Behoben
- **Dateinamen ohne verbotene/unguenstige Zeichen**: KI-Vorschlaege wie
  `..._karin.huber@example.com.pdf` enthielten Punkte und Klammeraffen.
  Neue zentrale Bereinigung (`src/utils/filename_sanitizer.py`) ersetzt
  Windows-verbotene Zeichen (`<>:"/\|?*`), Steuerzeichen,
  `.` und `@` durch `_`, wandelt Umlaute/Akzente um, fasst Unterstriche
  zusammen und entschaerft reservierte Namen (CON, NUL, ...). Gilt jetzt
  fuer alle Provider (vorher fehlte sie bei Ollama/OpenRouter), im
  Detail-Panel und im Umbenennen-Dialog: Die Vorschau zeigt den
  tatsaechlich verwendeten Namen und listet ersetzte Zeichen auf, statt die
  Umbenennung zu blockieren. Der KI-Prompt verbietet Punkte/E-Mail-Adressen
  im Namen explizit und verlangt fuer Kontakt/Absender den Namen einer
  Person oder Organisation. Rutscht doch eine Adresse durch, wird sie in
  einen Namen umgewandelt (`karin.huber@example.com` -> `Karin_Huber`,
  `info@huk-coburg.de` -> `Huk-Coburg`); die Vorschau weist darauf hin.
  Enthaelt das Dateinamen-Muster `INITIALEN`/`INITIALIEN`, erklaert der
  Prompt jetzt, dass 2-3 Grossbuchstaben gemeint sind (vorher kam
  `J_Huber-Weber` statt `JHW`), und gibt die Initialen aus den
  Einstellungen bzw. aus dem Besitzernamen abgeleitet vor.
- **KI-Vorschlaege fehlten still** bei Reasoning-Modellen (z.B. GLM-5.3-flash
  via OpenRouter): das Modell verbrauchte das Token-Budget fuers Nachdenken,
  die leere Antwort wurde als Erfolg ohne Vorschlag gecacht und nie wieder
  versucht. Leere/abgeschnittene Antworten gelten jetzt als Fehler (sichtbar
  in der Statusleiste und im Detail-Panel), leere Ergebnisse werden nicht mehr
  als "abgerufen" gespeichert, `max_tokens` Default 2000 (alter Wert 500 wird
  beim Laden angehoben).
- **Nachdenken minimiert**: OpenRouter `reasoning.effort=low`, OpenAI
  o*/gpt-5 `reasoning_effort=minimal`, Ollama `think:false` - jeweils mit
  Rueckfall, falls ein Modell den Parameter ablehnt. Gemessen: 3-4 s statt
  10-18 s pro PDF. Modelle, die das Denken nicht abschalten koennen (gpt-oss:
  nur low/medium/high) antworten auf `think:false` mit leerem Inhalt oder
  Denktext statt JSON; gpt-oss wird am Namen erkannt und direkt mit
  `think:"low"` gefragt, andere Modelle fallen bei unbrauchbarer Antwort
  einmalig auf `low` zurueck (gemerkt pro Sitzung). Die Anzeige „KI-Fehler“
  in der Statusleiste verschwindet von selbst, sobald die betroffene PDF ein
  Ergebnis bekommt oder der Pre-Cache-Lauf nach dem Fehler ohne weitere
  Fehler zu Ende laeuft. PDFs, deren KI-Abruf gescheitert ist, werden
  einmalig neu eingereiht, sobald danach ein Abruf gelingt.
- **Fremde PDF-Metadaten**: eine `dc:description`, die nur ein Dateiname ist
  (z.B. HUK-COBURG-Dokumente), landet nicht mehr als "Zusammenfassung" im
  Panel. "Quelle: aus PDF gelesen" nur noch, wenn alle Felder wirklich aus
  dem PDF stammen; sonst "teils aus PDF gelesen, teils Vorschlag".
- **Detail-Panel aktualisiert sich**, wenn KI-Vorschlaege fuer die gerade
  ausgewaehlte PDF im Hintergrund eintreffen (vorher: andere PDF anklicken
  und zurueck). Eigene Eingaben werden dabei nicht ueberschrieben.
- **Checkbox-Kaestchen** waren auf Retina-Macs praktisch unsichtbar
  (Fusion-Stil); jetzt kontrastreiche Indikatoren auf allen Plattformen.
  Einstellungen > Dateinamen-Muster: Initialen/Vorlage sind immer editierbar,
  Eintippen von Initialen schaltet die Funktion ein.

### Geaendert
- Statusleiste zeigt Provider und Modell (`LLM: OpenRouter/glm-5.3-flash`);
  KI-Fehler als "⚠ KI-Fehler (Doppelklick)" mit Fehlertext im Tooltip; der
  Doppelklick-Dialog hat einen Button "Log-Datei oeffnen".

## [0.20.0] - 2026-08-28

### Hinzugefuegt
- **Ollama-Empfehlung fuer Laptops ohne dedizierte GPU** (Issue #62): hat das
  System genug Arbeitsspeicher (ab 16 GB, z.B. schneller Shared-RAM), empfiehlt
  der Einrichtungs-Assistent jetzt `gemma3:1b` lokal als "moeglich, aber
  langsamer" statt direkt auf Ollama Cloud zu verweisen; Ollama Cloud bleibt
  als Alternative im Empfehlungstext genannt. Bei wenig Arbeitsspeicher bleibt
  es bei der bisherigen Cloud-Empfehlung.
- `docs/RELEASE_CHECKLISTE.md`: Ablauf fuer Releases mit Pflichtpunkt
  "LLM-Modell-Empfehlungen pruefen" (Issue #63), in README verlinkt.
- **Einrichtungs-Assistent: Default-Ordner und Zielordner-Schritt** (Issues #61, #64):
  Der Scan-Ordner-Schritt schlaegt jetzt automatisch `Dokumente/Scans` vor
  (bzw. `~/Documents/Scans` unter macOS), sobald noch kein Ordner konfiguriert
  ist - der Vorschlag kann per "Weiter" uebernommen oder ueber "Ordner
  auswaehlen" ersetzt werden. Neuer Schritt "Zielordner" direkt danach mit
  demselben Bedienkonzept (Default `Dokumente/PDF-Sammlung`); beide Ordner
  werden beim Abschluss des Assistenten angelegt, falls sie noch nicht
  existieren, der Zielordner wird zugleich als Zielordner registriert. Nach
  dem Assistenten (Erststart wie auch erneuter Aufruf ueber Extras) zeigt das
  Hauptfenster links den Scan-Ordner und rechts sofort den neuen Zielordner an.
- **Aktivitaetsanzeige fuer KI-Aufrufe** (Issue #68): Solange die KI arbeitet, zeigt
  die Statusleiste eine vorwaerts laufende Uhr ("KI arbeitet „rechnung.pdf“ seit 0:42")
  und - sobald Erfahrungswerte fuer dasselbe Provider/Modell-Setting vorliegen - eine
  Schaetzung ("ca. 30 s", Median der letzten 20 Aufrufe, gespeichert in
  `llm_timing.json` im Datenverzeichnis). Dasselbe im Chat ("KI denkt… seit 0:05 ·
  ca. 20 s") und auf dem Button "KI-Metadaten neu generieren".
- "KI-Metadaten neu generieren" laeuft jetzt im Hintergrund - vorher fror das Fenster
  fuer die Dauer der Anfrage ein (Kern: `src/core/llm_activity.py`).

### Geaendert
- `src/utils/hardware.py`: Modell-Empfehlungstabelle (`MODEL_TIERS`,
  `RAM_ONLY_MODEL`, `CLOUD_MODEL`) zu einer zentralen, kommentierten
  Datenstruktur mit Pruefdatum (`MODEL_TIERS_CHECKED_ON`) zusammengefasst,
  damit ein Update der LLM-Empfehlungen an einer Stelle passiert (Issue #63).
- Poe.com ist wieder als KI-Anbieter waehlbar (poe.com vergibt wieder API-Keys;
  in 0.19.0 entfernt).

## [0.19.0] - 2026-08-28

### Hinzugefuegt
- **Integrierte PDF-Vorschau** (Issues #74, #76) auf Basis von QtPdf (Qts eigener,
  PDFium-basierter Viewer - kein Browser, kein QtWebEngine, kein eigener Renderer):
  - Unten im mittleren Bereich zeigt das Detail-Panel die ausgewaehlte PDF mit
    Seitenblaettern, Zoom (auch Strg+Mausrad), "Breite"/"Seite"-Anpassung; ein
    vertikaler Splitter regelt die Aufteilung zwischen Metadaten und Vorschau.
  - Doppelklick auf ein Thumbnail (bzw. "PDF oeffnen" im Kontextmenue, Suchtreffer,
    Chat-Zitate) oeffnet standardmaessig ein eigenes Vorschau-Fenster statt des
    Browsers/Office. Das Fenster wird wiederverwendet, merkt sich seine Groesse,
    Esc schliesst es; "Extern oeffnen" startet das externe Programm.
  - Einstellungen > Allgemein > **PDF oeffnen**: Integrierte Vorschau (Default),
    Standardprogramm des Systems oder eigenes Programm mit Pfad (z.B. PDF-XChange,
    Acrobat); fehlt das Programm, faellt die App mit Hinweis auf das Standardprogramm
    zurueck (`src/utils/pdf_open.py`).
  - Die Vorschau haelt keinen Datei-Handle offen (PDF wird in den Speicher gelesen),
    damit Verschieben und Umbenennen waehrend der Anzeige weiter funktionieren; das
    Einlesen laeuft im Hintergrund (OneDrive Files-On-Demand blockiert die GUI nicht).
  - PyInstaller-Spec buendelt `PyQt6.QtPdf`/`QtPdfWidgets` (Qt6Pdf.dll).
  - Detail-Panel kompakter: Metadaten zweispaltig (Kategorie|Korrespondent, Netto|Brutto,
    Waehrung|MwSt, IBAN|Steuerjahr, Zusammenfassung volle Breite), Vorschlagsliste nur so
    hoch wie noetig, kleinere Abstaende; die Aufteilung Details/Vorschau wird gespeichert.
- **Update-Pruefung** (Issue #73): Kurz nach dem Start fragt die App im Hintergrund
  die Versionsnummer des neuesten GitHub-Releases ab (`src/utils/update_check.py`,
  nur `releases/latest`, keine Nutzerdaten). Gibt es eine neuere Version, erscheint
  ein Hinweis in der Statusleiste und ein Dialog mit "Download-Seite oeffnen",
  "Diese Version ueberspringen" und "Spaeter". Manuell ueber Hilfe > Nach Updates
  suchen; abschaltbar unter Einstellungen > Allgemein > Updates.

### Behoben
- **KI-Zusammenfassung blieb leer** (und teils Kategorie/MwSt-Satz): Der Prompt fragt
  die Schluessel `beschreibung`, `category`, `mwst` ab, Detail-Panel, Umbenennen-Dialog
  und Datenbank lesen aber `description`, `subject`, `mwst_satz`. Ob die Felder gefuellt
  wurden, hing davon ab, ob sich das Modell an den Prompt hielt. Jetzt werden alle
  bekannten Schluessel-Varianten beim Parsen der Antwort und beim Laden aelterer
  Cache-Eintraege auf einen Satz kanonischer Namen abgebildet
  (`normalize_llm_metadata` in `src/ml/llm_provider.py`); Platzhalter wie `UNBEKANNT`
  landen nicht mehr in den Feldern.

## [0.18.0] - 2026-08-28

### Hinzugefuegt
- **macOS-Unterstuetzung** bei gemeinsamer Codebasis: Der Build erzeugt neben der
  Windows-Version jetzt auch eine macOS-App (`.app` + DMG, Apple Silicon und Intel).
  Tesseract-OCR ist wie unter Windows gebuendelt (`scripts/prepare_tesseract_mac.py`),
  die DMGs werden mit Developer ID signiert und notarisiert. Lokaler Build: `./build.sh`.
- **GitHub-Actions-CI**: Tests laufen bei jedem PR auf Windows und macOS; ein
  Versions-Tag baut automatisch alle Release-Assets (Setup.exe, win64-Zip, zwei DMGs)
  als Draft-Release.
- Neues Modul `src/utils/platform_paths.py` buendelt alle plattformabhaengigen
  Basisfunktionen (Datenverzeichnis, Dateien/Ordner oeffnen, Dateimanager-Name).
  Unter macOS liegen Einstellungen/Lerndaten in `~/Library/Application Support/
  PDF_Sortier_Meister`; unter Windows unveraendert `%APPDATA%\PDF_Sortier_Meister`.
- Ollama-Empfehlung kennt Apple Silicon: Unified Memory zaehlt als Grafikspeicher
  (Metal), RAM-Erkennung via `sysctl`.
- **Demo-PDFs fuer Beta-Tester** (Issue #52): `python scripts/generate_demo_pdfs.py`
  erzeugt 23 fiktive Testdokumente (Rechnungen, Vertraege, Kontoauszug,
  Gehaltsabrechnung, Steuerbescheid, gescannte Belege ohne Textebene, Sammelscan
  zum Aufteilen) und packt sie als ZIP nach `data/demo/`.

### Behoben
- Doppelklick auf eine PDF haette die App unter macOS zum Absturz gebracht
  (ungeschuetztes `os.startfile`); oeffnet jetzt plattformuebergreifend den
  Standard-Viewer.
- **Absturz beim Schliessen** waehrend eines laufenden Ordner-Scans oder
  Metadaten-Lesens: Das Hauptfenster stoppt beim Schliessen seine Timer und
  wartet auf seine Hintergrund-Threads; der PDF-Cache haelt einen nach dem
  Stop-Timeout noch laufenden Analyse-Thread referenziert, statt ihn Qt im
  Betrieb loeschen zu lassen (harter Prozessabbruch).
- CI-Testlauf auf Windows und macOS repariert (`pythonpath` fuer pytest,
  Hardware-Tests unabhaengig vom Apple-Silicon-Runner).

## [0.17.0] - 2026-08-27

### Hinzugefuegt
- **Dateiname aus Ordnerstruktur** (Issue #42, Opt-in unter Einstellungen >
  Dateinamen-Muster): Beim Verschieben wird der Dateiname nach einer konfigurierbaren
  Vorlage aus dem Zielordner-Pfad aufgebaut. Platzhalter: `{initialen}`,
  `{ordnernummern}` (Nummernkette aus dem Zielordner-Namen, z.B. "069-03-05"),
  `{ordnerpfad}`, `{datum}` (JJJJMMTT), `{datum_iso}`, `{text}` (bisheriger Name ohne
  Datum). Default-Vorlage `{initialen} {ordnernummern}-{datum}-{text}` ergibt z.B.
  `JK 069-03-05-20260512-Rechnung.pdf` (Kernlogik: `src/core/folder_naming.py`).
- **Tooltips fuer den Kern-Workflow** (Issue #51): Zielordner-Baum und -Kacheln
  erklaeren Einfachklick (PDF verschieben) vs. Doppelklick (Ordner oeffnen);
  Thumbnails, Metadaten-Felder, Filterleiste und Tabs haben erklaerende Tooltips.
- **"Erste Schritte"-Hinweis** (Issue #51): einmaliger Dialog nach dem Start erklaert
  den 3-Spalten-Workflow, mit "Nicht mehr anzeigen"-Checkbox; jederzeit erneut ueber
  Hilfe > Erste Schritte.

### Behoben (Beta-Feedback, Issue #50)
- Die "uebergeordneter Ordner"-Kachel (`..`) reagiert jetzt auf Einfachklick (mit
  Zeitfenster-Guard, damit ein Doppelklick nicht zwei Ebenen springt).
- 125% Windows-Skalierung: Das PDF-Raster passt die Spaltenzahl der Panelbreite an
  (statt fix 3 Spalten, die abgeschnitten wurden); horizontale Scrollbalken erscheinen
  bei Bedarf (linkes Panel und Detail-Panel).
- Fenstergeometrie: Der maximierte Zustand wird als eigenes Flag gespeichert, die
  Normalgroesse nicht mehr mit der Bildschirmgroesse ueberschrieben und beim Start auf
  den verfuegbaren Bildschirm begrenzt ("Titelleiste breiter als das Fenster").
- Splashscreen wird beim Erststart geschlossen, bevor der Einrichtungs-Assistent
  erscheint (lag vorher bis zu 15 s darueber).

### Geaendert
- Installer heisst jetzt fest `PDF_Sortier_Meister_Setup.exe`, damit der Link
  `releases/latest/download/PDF_Sortier_Meister_Setup.exe` immer auf die neueste
  Version zeigt (Issue #49).
- Beim Drueber-Installieren entfernt der Installer die `_internal`-Dateien der
  Vorversion; README dokumentiert Update und Deinstallation inkl. verbleibender
  Nutzerdaten in `%APPDATA%\PDF_Sortier_Meister` (Issue #48).

## [0.16.0] - 2026-08-26

### Hinzugefuegt
- **Einrichtungs-Assistent erkennt Ollama und die Hardware**
  - Provider-Seite zeigt, ob Ollama installiert ist bzw. laeuft, und prueft die
    Grafikkarte (nvidia-smi, sonst Registry-Display-Adapter) - `src/utils/hardware.py`
  - Empfehlung nach Grafikspeicher: gemma3:4b (ab 4 GB), gemma3:12b (ab 10 GB),
    gemma3:27b (ab 20 GB). Ohne dedizierte Grafikkarte (nur integrierte Grafik /
    Shared Memory), unter 4 GB oder mit Intel-GPU: Ollama lokal **nicht** empfohlen,
    stattdessen Ollama Cloud. Die Empfehlung wird vorausgewaehlt, solange noch kein
    Provider konfiguriert ist.
  - Ollama-Seite listet die installierten Modelle (`/api/tags`, Server wird bei Bedarf
    gestartet) und laedt das empfohlene Modell per Klick mit Fortschrittsbalken
    (`/api/pull`, abbrechbar) - kein Terminal mehr noetig. Gewaehltes Modell wird gespeichert.
- **Ollama Cloud** als Provider (`ollama_cloud`): dieselbe API wie lokal, aber gegen
  https://ollama.com mit API-Key (Bearer). Gilt als Cloud-Provider (Einwilligung noetig).
  Standardmodell gpt-oss:120b; Einstellungen-Dialog mit Modell-Liste, "Modelle
  aktualisieren" und Verbindungstest.
- `OllamaProvider` sendet `Authorization: Bearer <key>`, wenn ein API-Key gesetzt ist.

## [0.15.1] - 2026-08-26

### Hinzugefuegt
- **Windows-Installer** (`PDF_Sortier_Meister_Setup_<version>.exe`, Inno Setup): installiert
  ohne Admin-Rechte nach `%LocalAppData%\Programs`, Startmenue-Eintrag, Deinstallation ueber
  "Apps & Features", Update durch Drueberinstallieren. Das portable ZIP bleibt erhalten.
  Bauen: `build.bat` (ruft `scripts/build_installer.py`, Version aus `src/main.py`).
- **Tesseract OCR wird mitgeliefert**: `scripts/prepare_tesseract.py` kopiert tesseract.exe,
  die benoetigten DLLs und die Sprachdaten deu/eng nach `vendor/tesseract`; PyInstaller
  buendelt sie nach `_internal/tesseract`. OCR funktioniert damit ohne separate Installation.

### Behoben
- **OCR fand Tesseract nicht**: `pytesseract` wurde ohne Pfad aufgerufen und verliess sich auf
  den PATH, in den der Tesseract-Installer nichts eintraegt - OCR schlug still fehl.
  `find_tesseract()` sucht jetzt gebuendelt -> `Programme\Tesseract-OCR` ->
  `%LocalAppData%\Programs\Tesseract-OCR` -> PATH und setzt `TESSDATA_PREFIX`.

### Geaendert
- **OneDrive-Wartezeiten aus dem UI-Thread geholt (Log-Analyse 25./26.08.)**
  - XMP-Metadaten der angeklickten PDF werden im Hintergrund gelesen und nachgetragen
    ("Files On-Demand" laedt die Datei erst beim ersten Zugriff: 2-8 s pro Klick)
  - Ordner-Cache des Klassifikators (rglob ueber alle Zielordner, 16,8 s beim ersten
    Klick) wird nach dem Start vorgewaermt und bei Aenderungen im Hintergrund neu gebaut
  - Zielordner-Baum wird in einem Worker gescannt und erst dann befuellt (Start und
    Neuaufbau blockieren nicht mehr); neue Zielordner werden inkrementell eingehaengt
- **Erster Klick nach dem Start**: blockiert nicht mehr, bis das KI-Modell geladen ist.
  Stattdessen Wartecursor + Statusmeldung "KI-Modell wird geladen, Vorschlaege folgen
  gleich..."; die Vorschlaege werden automatisch nachgezogen. pikepdf und die
  sklearn-Aehnlichkeitssuche werden direkt nach dem Start im Hintergrund vorgewaermt.
- Verzoegerte Timer (Pre-Caching, Modell-Warteschleife) sind an das Fenster gebunden
  und feuern nicht mehr nach dessen Schliessen.
- **Verschieben im echten Betrieb (Issue #28, Nachschlag)**
  - Nach einem Verschieben wird der Zielordner-Baum nicht mehr komplett neu aufgebaut
    (alle Ordner 3 Ebenen tief listen + PDFs zaehlen, auf OneDrive der teuerste Teil);
    nur Quell- und Zielordner werden neu gezaehlt (`FolderTreeWidget.refresh_counts`).
  - XMP-Metadaten werden im Hintergrund in die PDF geschrieben (pikepdf schreibt die
    Datei komplett neu); Rueckgaengig wartet auf laufende Schreibvorgaenge.
  - Stoppuhren: `Klick ...` und `Verschieben ...` erscheinen als INFO-Zeilen im Log
    (`%APPDATA%\PDF_Sortier_Meister\logs`), sobald ein Vorgang >= 100 ms dauert -
    mit Aufschluesselung pro Schritt (move | cache | metadata | learn | index | tree ...).

## [0.15.0] - 2026-08-25

### Geaendert
- **Geschwindigkeit (Issue #28)** - gemessen mit 900 Verlaufseintraegen / 100 PDFs
  - Verschieben blockiert nicht mehr: `classifier.learn()` trainierte TF-IDF bei jedem
    Vorgang synchron neu (~450 ms bei 900 Eintraegen). Jetzt entprellt (1,5 s) im
    Hintergrund-Thread mit atomarem Modell-Tausch; beim Beenden wird ausstehendes
    Training abgeschlossen.
  - scikit-learn/numpy werden nicht mehr beim Programmstart importiert (~1,3 s); das
    Modell laedt in einem Hintergrund-Thread, Vorschlaege warten bei Bedarf darauf.
  - Thumbnails werden als PNG unter `<Datenordner>/thumbnails/` gecacht (Schluessel:
    Pfad, Groesse, mtime); Rendern ~17 ms -> Laden ~1 ms pro PDF.

### Hinzugefuegt
- **Jahres-Variante bei Ordnervorschlaegen (Issue #30)**: Zu einem gelernten Vorschlag wie
  "Steuer 2025/Medikamente" wird zusaetzlich "Steuer 2026/Medikamente" angeboten, wenn der
  Ordner existiert. Passt das im Dokument erkannte Jahr, steht die Variante vorn; ohne
  erkanntes Jahr dahinter. Der gelernte Ordner bleibt immer erhalten (nichts wird
  stillschweigend umgeschrieben). Relative Pfade in Vorschlaegen nutzen jetzt einheitlich "/".
- **Explorer-Gefuehl im Scan-Bereich (Sprint 1, Issues #29/#26/#23)**
  - Ordner-Kacheln im PDF-Raster: ".." (uebergeordneter Ordner) und alle Unterordner
    mit PDF-Anzahl; Doppelklick wechselt hinein, PDFs lassen sich per Drag & Drop
    direkt in eine Kachel verschieben
  - Klickbarer Breadcrumb-Pfad unter der Kopfzeile; Menue Ansicht -> "Uebergeordneter
    Ordner" (Alt+Up), wie im Windows-Explorer
  - Zielordner-Baum: Doppelklick oeffnet den Ordner links, ohne vorher die selektierte
    PDF zu verschieben (Einfachklick wird erst nach dem Doppelklick-Intervall ausgefuehrt);
    Kontextmenue "Ordner links oeffnen"
  - Versteckte Ordner (., $, ~) werden ausgeblendet, Unterordner alphabetisch sortiert

### Tests
- `tests/conftest.py`: `patch_singletons()` ersetzt Singleton-Fabriken in allen src-Modulen
  (GUI-Tests liefen je nach Import-Reihenfolge gegen die echte Nutzer-Config)

## [0.14.0] - 2026-08-25

### Hinzugefuegt
- **OpenRouter** als LLM-Provider (OpenAI-kompatible API, viele Modelle mit einem Key)
  - Einstellungen, Setup-Wizard, HybridClassifier, Consent-Gate
- **API-Keys pro Provider** (Issue #11): Keys bleiben beim Provider-Wechsel erhalten,
  Label zeigt den Besitzer ("API-Key (OpenRouter):")
- **Datenschutz-Einwilligung** in den KI-Einstellungen (Checkbox + Hinweis); vorher gab
  es keine Bedienoberflaeche fuer das Consent-Gate
- **Statusleiste**: Doppelklick auf "LLM:" oeffnet die Einstellungen; Doppelklick auf
  den Analyse-Fortschritt zeigt Details (Fortschritt, letzter KI-Fehler, Log-Pfad)
- **Fortschritt der Hintergrund-Analyse**: "Analyse: x/n | KI-Vorschlaege: y/n" mit
  Fehlermarkierung; KI-Vorabfrage wird nach Einstellungsaenderung neu angestossen
- **Backup-Hinweis** beim Start, abhakbar (Issue #7); Macrium-Log-Parsing bleibt #14
- **App-Icon** (Mann aus dem Splash) fuer Fenster, Taskleiste und .exe
- "+ Zielordner" startet im uebergeordneten Ordner des Scan-Ordners (Issue #11)
- **pdfs-Master-Tabelle mit stabiler pdf_id** (Issue #25, Phasen 1-3)
- **Consent-Gate** fuer Cloud-Provider in HybridClassifier (`llm.cloud_consent`)

### Geaendert
- Lizenz: MIT -> **GPL-3.0-or-later** (PyQt6/PyMuPDF Copyleft), LICENSE-Datei ergaenzt
- `OpenAIProvider`: Fehlermeldungen ueber `API_NAME` parametrisiert (fuer Subklassen)

### Behoben
- Einstellungen speichern verwarf `cloud_consent` und `cached_models`
- `Config.DEFAULTS` wurde flach kopiert (verschachtelte Dicts instanzuebergreifend geteilt)
- Analyse-Fortschritt blieb bei "0/n" haengen, wenn alle PDFs bereits im Cache waren
- KI-Vorabfrage lief ins Leere, wenn das LLM beim Einreihen noch deaktiviert war
- LLM-Queue dedupliziert (keine doppelten API-Aufrufe bei erneutem Pre-Cache)

### Tests
- 339 Tests (285 -> 339): OpenRouter-Provider, Keys/Consent-GUI, Cache-LLM-Queue,
  pdf_id-Propagation, Consent-Gate

## [0.13.0] - 2026-06-17

### Hinzugefuegt
- **Phase 20: Korrespondenten-Verwaltung (Issue #21)** - Verwaltungstabelle + GUI-Sidebar
  - Neue SQLAlchemy-Tabelle `korrespondenten` (Name, Aliase, Kategorie, Farbe, Notizen, usage_count)
  - CRUD + merge_korrespondenten (FTS5-Update) + auto_collect_from_history
  - GUI: KorrespondentSidebar im rechten Bereich (Tab "Korrespondenten")
  - GUI: KorrespondentEditDialog + KorrespondentMergeDialog
  - Klick auf Korrespondent filtert PDF-Liste
- **Phase 21: Automatisierungs-Regeln (Issue #22)** - WENN-DANN-Regeln
  - DB-Tabelle `automation_rules` (priority, enabled, conditions_json, actions_json)
  - `RuleEngine.evaluate()` + `apply_actions()` mit 5 Condition-Typen
    (korrespondent, kategorie, betrag, datum, keywords) und 4 Action-Typen
    (target_folder, filename_pattern, metadata_field, tag)
  - Platzhalter: {datum}, {steuerjahr}, {korrespondent}, {kategorie},
    {betrag_brutto}
  - Confidence-Berechnung (1.0 exakt, 0.8 bei contains, N/M partial)
  - Settings-Tab "Automatisierungs-Regeln" mit visuellem Rule-Editor
- **STAB-Block: pytest-qt GUI-Tests** fuer die bestehende Haupt-GUI
  - 39 neue Tests: FolderWidget (14), RenameDialog (12), MainWindow (13)
  - Phase-20: 34 neue Tests fuer Korrespondenten-Verwaltung
  - Phase-21: 23 neue Tests fuer Rule-Edit-Dialog und Settings-Tab

### Geaendert
- `ENTWICKLUNGSSTAND.md` -> v0.13.0 (Phase 20+21 abgeschlossen)

### Behoben
- Phase-21: replace_all=true hatte `main_window.py` zwischenzeitlich
  zerschossen -> via `git checkout` zurueckgesetzt und 3 Move-Pfade
  sauber einzeln nachgepatcht (kein Produktion-Regression, war vor Commit)
- Cancel-Cooldown aus M4-Regression nochmal verifiziert (war schon im
  M4-Commit gefixt)

### Migration
- Neue Tabelle `korrespondenten` und `automation_rules` werden via
  idempotenter `CREATE TABLE IF NOT EXISTS`-Migration angelegt -
  kein Eingriff noetig fuer bestehende Datenbanken
- CHANGELOG.md-Header v0.12.0 zeigt RAG-Chat (Phase 19)
## [0.12.0] - 2026-06-14

### Hinzugefuegt
- **Phase 19: RAG-Chat (Issue #20)** - Intelligente Dokumentensuche per natuerlicher Sprache
  - Neuer Chat-Tab im Hauptfenster (3-Spalten-Layout bleibt erhalten)
  - FTS5-basiertes Retrieval (keine Embedding-Dependency) ueber bestehende `document_search`-Tabelle
  - LLM-Synthese mit klickbaren Quellenangaben `[1]`, `[2]`, ... (Whitelist-validiert; halluzinierte Quellen werden stillschweigend gedroppt)
  - Offline-Fallback: kein LLM konfiguriert -> Keyword-Trefferliste mit klickbaren Quellen
  - In-Session-History (in-memory), Read-only in v1
  - Cancel-Button mit 500ms-Cooldown (M3-Hardening, schuetzt vor Doppel-Klicks)
  - Return-Taste sendet Frage, Shift+Return fuer Zeilenumbruch (M3-UX-Polish)
  - Citation-Parser droppt ungueltige Marker (`[99]`, `[42]`, etc.)
  - Stale-Signal-Guard: `finished()`-Signal nach `cancel()` wird ignoriert
- **M3 Hardening**: Signal-Safety im ChatWorker (`_finished_emitted`/`_failed_emitted` Flags,
  idempotente `cancel()`, `is_finished` Property)
- **M3 Hardening**: Defensiv-Guards in `RAGController` und `CitationParser` (None-Toleranz,
  leere DB, kein LLM)
- **Bugfix**: Suchpfad-Bug (Issue #25) - `update_pdf_path` und `bulk_index_directory` ergaenzt
  - Vorher: nach Verschieben einer PDF blieben DB-Eintraege am alten Pfad zurueck (Orphans)
  - Nachher: atomar DELETE-old + INSERT-new, plus Bulk-Index fuer ganze Ordner
- **Test-Suite**: 112 Tests (68 -> 112), davon 35 neu fuer RAG-Pipeline
  - Pytest-qt fuer GUI-Tests
  - Headless-Smoke-Tests fuer alle 4 LLM-Provider (Ollama/Claude/OpenAI/Poe)

### Geaendert
- `database.search_documents`: akzeptiert jetzt optionale Filter (steuerjahr, kategorie,
  korrespondent, datum_von/bis, betrag_von/bis) UND optionale Text-Query (M3-Hardening,
  Bugfix fuer OR-Operator)
- `LLMProvider.answer_with_context`: neue abstrakte Methode, in allen 4 Providern
  implementiert via stdlib `urllib` (kein anthropic/openai-Import noetig fuer Tests)
- `ENTWICKLUNGSSTAND.md` -> v0.12.0 (Phase 19 abgeschlossen)

### Behoben
- Cancel-Cooldown wurde durch `_reset_input_state()` ueberschrieben (M3-Bugfix)
- FTS5-OR-Query lieferte 0 Treffer (Production-Bug, gefixt in `search_documents`)

## [0.11.0] - 2026-06-14

### Hinzugefuegt
- Phase 8: 34 Unit-Tests (vorher nur 3 in `test_file_manager.py`)
- Phase 17: Filter-Kombinationen in der Volltext-Suche (Issue #18)
  - Steuerjahr/Kategorie/Korrespondent-Dropdowns
  - Datums- und Betragsbereich
  - Live-Trefferzaehler mit Echtzeit-Aktualisierung
- Phase 6: JSON-Mode fuer LLM-Provider (Ollama native `format=json`, Cloud-Provider ueber
  Regex-Parser)
- `bulk_index_directory` fuer rekursives Neu-Indizieren ganzer Ordner

### Geaendert
- `ENTWICKLUNGSSTAND.md` -> v0.11.0

[Unreleased]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.26.2...HEAD
[0.26.2]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.26.1...v0.26.2
[0.26.1]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.26.0...v0.26.1
[0.26.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.25.0...v0.26.0
[0.25.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.24.0...v0.25.0
[0.24.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.23.0...v0.24.0
[0.23.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.22.0...v0.23.0
[0.22.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.21.0...v0.22.0
[0.21.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.20.0...v0.21.0
[0.20.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.19.0...v0.20.0
[0.19.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.18.0...v0.19.0
[0.18.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.17.0...v0.18.0
[0.17.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.16.0...v0.17.0
[0.16.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.15.1...v0.16.0
[0.15.1]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.15.0...v0.15.1
[0.15.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.13.0...v0.14.0
[0.12.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.11.0...v0.12.0
[0.11.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.10.0...v0.11.0
[0.13.0]: https://github.com/Josi-create/PDF_Sortier_Meister/compare/v0.12.0...v0.13.0
