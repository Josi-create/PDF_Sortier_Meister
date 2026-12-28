# Sortieren und Benennen

## Namensvorschlag

Für die gewählte PDF schlägt PDFSM einen Dateinamen vor. Dafür nutzt es das erkannte **Datum**
(z. B. 12.03.2026 oder „März 2026“), die **Kategorie** (Rechnung, Vertrag, Versicherung, Bank,
Gehalt, Steuer …), den **Absender** und deine bisherigen Umbenennungen.

Beispiel: Aus `scan_0042.pdf` wird `2026-03-12_Stadtwerke Musterstadt_Stromrechnung.pdf`.

**Kein Text gefunden:** Hat eine PDF oder ein Bild keinen lesbaren Text, etwa ein Foto ohne
Textebene oder eine fast leere Seite, fragt PDFSM die KI gar nicht erst. Über dem Namensfeld
steht dann bei einer PDF „Kein Text gefunden – die KI wurde nicht gefragt, Vorschläge nur aus
Dateiname und Datum.“, bei einem Bild „Kein Text gefunden – In PDF umwandeln (mit
Texterkennung)?“ mit dem Knopf „In PDF umwandeln“. Er legt daneben eine durchsuchbare PDF an;
das Bild bleibt erhalten.

## Umbenennen

- Der vorgeschlagene Name steht in der Mitte im Feld „Neuer Dateiname“. Dort kannst du ihn
  ändern; darunter steht, wie die Datei danach heißt. Der Pfeil „Vorschläge (…)“ rechts darüber
  klappt weitere Vorschläge auf. Ein Klick auf einen Vorschlag übernimmt ihn.
- `F2` (**Bearbeiten › Umbenennen...**) öffnet das Fenster „PDF umbenennen“: mit dem bisherigen
  Namen, den Vorschlägen zum Anklicken, dem Feld für den neuen Namen und einer Vorschau. Die
  Endung `.pdf` ergänzt PDFSM selbst.
- Ein eigenes **Dateinamen-Muster** mit Platzhaltern wie `{datum}_{kontakt}_{betreff}` legst du
  unter **Einstellungen › Dateinamen** fest; „Muster bearbeiten…“ bei den aufgeklappten
  Vorschlägen zeigt dir direkt den Namen für die ausgewählte PDF. Ziehe Bausteine aus
  der Auswahl ins Muster und prüfe in der Vorschau, welche Angaben fehlen. Mehr dazu im
  Kapitel [Einstellungen](07-einstellungen.md).
- **Mehrere PDFs von der KI benennen lassen:** mindestens zwei PDFs markieren, Rechtsklick auf
  eine davon › „Ausgewählte (N) auto-umbenennen (LLM)“ und die Rückfrage bestätigen. Dafür muss
  ein KI-Anbieter eingerichtet sein. PDFSM nimmt die Vorschläge, die es schon im Hintergrund
  geholt hat, und fragt die KI nur noch für die übrigen Dateien. Das Fenster bleibt dabei
  bedienbar, „Abbrechen“ hält den Lauf sofort an. Dateien, die inzwischen verschoben oder
  gelöscht wurden, werden übersprungen. Meldet der KI-Anbieter zweimal hintereinander einen
  Fehler, hört der Lauf auf und nennt den Grund. Am Ende steht, wie viele Dateien umbenannt,
  übersprungen, fehlgeschlagen oder nicht bearbeitet sind. Word-, Excel- und Bilddateien
  bleiben, wie sie sind.

### PDF-Namen in einem Ordner prüfen

Wähle **Bearbeiten › Verzeichnis umbenennen…** und den Ordner. PDFSM liest die PDFs direkt
in diesem Ordner lokal ein. Wähle je Zeile Kategorie und Korrespondent oder korrigiere
„Neuer Dateiname“ direkt. Lass nur die gewünschten PDFs angehakt. Klicke auf „Umbenennen“
und bestätige die Anzahl. `Strg+Z` nimmt die Umbenennungen gemeinsam zurück.

## Verschieben

- Prüfe bei einer einzelnen PDF das Feld „Neuer Dateiname“ und klicke auf den Zielordner.
  Weicht der Name vom bisherigen ab, zeigt dir die Rückfrage beide Namen. Bestätige, um
  die PDF zu verschieben und die Metadaten zu speichern.
- **Ordnernummern im Namen** ergänzen den gewählten Namen erst beim Verschieben. Dazu
  fügst du unter [Einstellungen](07-einstellungen.md) den Baustein „Ordnernummern“ oder
  „Ordnerpfad“ in dein Dateinamen-Muster ein. Auch ohne diese Bausteine übernimmt PDFSM
  beim Verschieben den Namen aus dem Feld „Neuer Dateiname“.
- Sind **mehrere Dateien** markiert, zeigt eine Rückfrage vorher die neuen Namen. Mit
  „Verschieben und umbenennen“ bekommt jede Datei ihren Namen und die Metadaten werden am
  Dokument notiert. Mit „Nur verschieben“ bleiben die Namen, wie sie sind, und am Dokument wird
  nichts notiert; Steuerjahr, Betrag und Kategorie kommen trotzdem in die Steuerauswertung und in
  die Suche.
- **Standort des Papier-Originals für alle:** In derselben Rückfrage steht unter der Liste
  „Standort des Originals für alle setzen:“ mit einem Feld, in dem der zuletzt benutzte Ort
  vorgeschlagen ist. Mit Haken wird der Ort an jeder PDF notiert, auch bei „Nur verschieben“;
  bei XRechnungen (XML-Dateien) steht er im Suchindex. Für Word-, Excel- und Bilddateien nennt
  das Fenster, wie viele davon keinen Standort bekommen.
- **Kopieren statt verschieben:** Rechtsklick auf einen Zielordner › „PDF hierhin kopieren“, oder
  die PDF mit gedrückter `Strg`-Taste (macOS: Wahltaste) auf den Ordner ziehen. Das Original
  bleibt im Scan-Ordner. So lässt sich eine PDF in mehrere Ordner legen.

## Sichere Vorschläge auf einmal ablegen

Nach einem großen Scan-Stapel ist bei vielen Dateien der beste Zielordner eindeutig. Der Knopf
**„Sichere Vorschläge ablegen (N)“** in der Werkzeugleiste legt diese Dateien in einem Rutsch ab;
N ist ihre Anzahl. Als sicher gilt ein Vorschlag, wenn er sehr sicher ist, deutlich vor dem
zweitbesten liegt, der Ordner schon besteht und kein neuer Ordner (etwa für ein neues Jahr)
vorgeschlagen wird. Gibt es keinen solchen Vorschlag, ist der Knopf grau.

1. Auf den Knopf klicken. Das Fenster „Sichere Vorschläge ablegen“ zeigt je Datei den bisherigen
   Namen, den neuen Namen und den Zielordner.
2. Bei Dateien, die liegen bleiben sollen, den Haken entfernen.
3. „Ablegen“ verschiebt und benennt alle angehakten Dateien und notiert die Metadaten am
   Dokument, wie „Verschieben und umbenennen“ bei mehreren Dateien.

Ein einziges `Strg+Z` holt alle zurück. Was liegen bleibt, ist danach gelb umrandet: Dort
entscheidest du selbst.

**Nur eine Auswahl ablegen.** Markiere mindestens zwei PDFs. Klicke mit der rechten
Maustaste auf eine markierte Kachel und wähle „PDFs umbenennen und nach Vorschlag
ablegen (N)…“. Prüfe Ziele, Namenskonflikte und Dubletten in der Vorschau. Unsichere
Ziele bestätigst du einzeln.

## Metadaten am Dokument

Unter dem Dateinamen stehen in der Mitte die Felder Datum, Steuerjahr, Kategorie, Korrespondent,
Betrag Netto, Betrag Brutto, Währung, MwSt-Satz, IBAN, Einheit (die Wohnung oder
Verbrauchsstelle, zu der das Dokument gehört), Absetzbar, Original, Schlagwörter, Zusammenfassung
und Notiz. PDFSM **notiert sie am Dokument**: als Metadaten zur Datei (XMP, ein ISO-Standard). Was
auf den Seiten steht, bleibt unverändert. Die Angaben bleiben beim Kopieren und Umziehen erhalten. Zusätzlich
landen sie im Suchindex. Eine Ausnahme sind E-Rechnungen (siehe unten): Dort stehen die
Angaben nur im Suchindex.

- Mit eingerichteter KI füllt PDFSM die Felder selbst aus; der Knopf „KI-Metadaten neu
  generieren“ fragt die KI noch einmal. Über den Feldern steht, woher die Angaben kommen, z. B.
  „Quelle: KI-Vorschlag (noch nicht gespeichert)“ oder, wenn PDFSM sie ohne Antwort der KI
  selbst erkannt hat, „Quelle: automatisch erkannt (noch nicht gespeichert)“. Einen Nettobetrag
  übernimmt PDFSM nur, wenn das Dokument einen ausweist oder Brutto und Netto zu einem üblichen
  Steuersatz passen. Als Einheit gilt eine genannte Verbrauchsstelle oder Lieferanschrift, nicht
  die Anschrift des Absenders.
- Notiert werden die Felder beim Verschieben in einen Zielordner. Soll die PDF bleiben, wo sie
  ist, nimm „Metadaten speichern“ oder „Umbenennen + Metadaten speichern“.
- Die **Notiz** ist für eigene Vermerke, z. B. „Kopie ans Finanzamt geschickt“. Sie wird von
  selbst am Dokument notiert, sobald du das Feld oder das Dokument verlässt, und wird von der
  Suche und vom Chat gefunden. Bei Word-, Excel- und Bilddateien lässt sich keine Notiz speichern;
  PDFSM sagt das in der Statusleiste. Wandle die Datei dann erst in eine PDF um.
- Im Feld **Original** notierst du, wo das Papier aufbewahrt wird, z. B. „Ordner 7, Keller“.
  Beim Tippen erscheinen die zuletzt benutzten Orte. Im Reiter „Suche“ lässt sich danach
  filtern (siehe [Suche, Mails und Chat](05-suche-chat.md)).
- **Schlagwörter** trennst du mit Komma. Ebenen schreibst du mit Schrägstrich:
  „Steuer/Werbungskosten“ wird auch unter „Steuer“ gefunden. Gibt es ein Schlagwort schon in
  anderer Schreibweise, übernimmt PDFSM beim Speichern die vorhandene: Aus
  „steuer/werbungskosten“ wird „Steuer/Werbungskosten“. Die Vorschläge beim Tippen und die
  Filterliste „Schlagwort“ zeigen nur Schlagwörter, die in mindestens zwei Dokumenten stehen oder
  in PDFSM gespeichert wurden; Stichwörter, die fremde PDFs mitbringen, stehen dort nicht. Die
  Suche mit `schlagwort:` findet auch diese.
- Zur **Einheit** merkt sich PDFSM beim Ablegen den Ordner und schlägt ihn beim nächsten
  Dokument derselben Einheit oben vor. **Extras › Gelernte Einheiten...** zeigt diese
  Zuordnungen als Liste: Einheit, Zähler / Vertragskonto, Ordner und wie oft dorthin abgelegt
  wurde. Stimmt eine Zeile nicht, entfernt „Löschen“ sie nach einer Rückfrage; der Ordner wird
  für diese Einheit dann nicht mehr vorgeschlagen. Dokumente und Ordner bleiben unverändert.

Auch bei einem neuen Archiv bietet PDFSM lokale Themen als Schlagwörter an. Erst ein
Klick fügt einen Vorschlag ins Feld ein.

### Wiedervorlage

Trage bei „Wiedervorlage“ ein Datum ein, etwa `2027-01-15`, und bei Bedarf eine Notiz.
Eine erkannte Frist kann als Vorschlag erscheinen. Klicke auf „Metadaten speichern“.
Um die Wiedervorlage samt Notiz zu entfernen, leere das Datum und speichere erneut.

Aktiviere in der Suche „Wiedervorlage fällig bis“ und wähle den Stichtag. Auch frühere
Termine sind enthalten. Beim Start weist die Statusleiste auf fällige Wiedervorlagen
im aktiven Suchindex hin.

## Ein Feld für viele Dokumente setzen

Steuerjahr, Kategorie, ein Schlagwort oder den Standort des Originals trägst du bei vielen PDFs
auf einmal ein, z. B. das Steuerjahr für alle Belege eines Ordners.

1. Mehrere Dateien markieren: bei den Kacheln mit `Strg` oder `Umschalt`, im Reiter „Suche“
   ebenso (siehe [Suche, Mails und Chat](05-suche-chat.md)).
2. Rechtsklick auf eine der markierten Dateien › „Feld für alle setzen (N)…“; N ist die Zahl der
   markierten PDFs. Ist keine PDF dabei, ist der Eintrag grau.
3. Im Fenster „Feld für alle setzen“ bei „Feld:“ wählen: „Steuerjahr“, „Kategorie“, „Schlagwort
   hinzufügen“ oder „Standort des Originals“. Bei „Wert:“ den Wert eintippen oder aus der Liste
   wählen. Beim Steuerjahr ist das Vorjahr vorbelegt.
4. „Für N Dokumente setzen“ schreibt den Wert; der Knopf nennt die Zahl der PDFs.

- Steuerjahr, Kategorie und Standort ersetzen, was schon am Dokument steht. Ein Schlagwort kommt
  dazu, die vorhandenen bleiben; mehrere trennst du mit Komma.
- Die Angabe wird am Dokument notiert (bei E-Rechnungen nur im Suchindex) und in der Suche
  sofort gefunden.
- PDFs, die den Wert schon haben, bleiben unverändert; die Statusleiste nennt ihre Zahl.
- Word-, Excel- und Bilddateien, XRechnungen als XML-Datei und Mails in der Auswahl bleiben
  unverändert: Nur PDFs tragen diese Angaben.
- Ein `Strg+Z` stellt bei allen den alten Stand wieder her. Dateien, die inzwischen verschoben
  oder umbenannt wurden, bleiben dabei, wie sie sind; ein Hinweis nennt sie.

## Angaben aus Ordnernamen übernehmen

Hast du deine Ablage schon von Hand sortiert, etwa `Steuer 2025/Handwerker_Meyer/scan001.pdf`,
macht PDFSM aus den Ordnernamen Angaben an den Dokumenten: das Steuerjahr und dazu eine Kategorie
oder einen Korrespondenten.

1. Rechtsklick auf einen Ordner, rechts im Ordnerbaum oder links auf die Zeile eines
   Unterordners › „🏷️ Angaben aus Ordnernamen übernehmen…“. PDFSM sieht den Ordner und seine
   Unterordner durch.
2. Das Fenster „Angaben aus Ordnernamen übernehmen“ zeigt je Ordner mit PDFs eine Zeile: die Zahl
   der PDFs, das Steuerjahr, die Art („Kategorie“ oder „Korrespondent“) und den Namen dazu.
   Steuerjahr, Art und Name kannst du ändern. Bei Ordnern, die du auslassen willst, entfernst du
   den Haken.
3. „Übernehmen (N PDFs)“ trägt die Angaben ein; N ist die Zahl der PDFs in den angehakten Ordnern.

- **Nur leere Felder** werden gefüllt. Was schon am Dokument oder im Suchindex steht, bleibt.
- **Steuerjahr:** Es kommt aus dem Namen des Ordners oder des nächsten Ordners darüber, der ein
  Jahr nennt. Stehen dort zwei Jahre („2023-2024“), bleibt das Feld leer. Von selbst erkennt PDFSM
  Jahre ab 2000; ältere tippst du ein.
- **Kategorie oder Korrespondent:** Enthält der Ordnername einen Korrespondenten, den PDFSM schon
  kennt, schlägt es ihn vor, sonst den Ordnernamen ohne das Jahr als Kategorie.
- **E-Rechnungen** bleiben unverändert; bei ihnen stehen die Angaben nur im Suchindex. Andere
  Dateien als PDFs lässt PDFSM aus.
- Bei vielen PDFs dauert das Schreiben eine Weile; ein Fenster zeigt den Fortschritt. „Abbrechen“
  hält das an; was bis dahin eingetragen ist, bleibt. Dateien, die nur online in der Cloud liegen,
  werden dafür heruntergeladen.
- Lässt sich eine Datei nicht beschreiben, etwa weil ein anderes Programm sie geöffnet hat, nennt
  PDFSM sie am Ende. Die übrigen werden trotzdem bearbeitet.
- Ein `Strg+Z` nimmt alle übernommenen Angaben zurück. Hast du eine davon inzwischen geändert,
  bleibt deine Änderung stehen.

## E-Rechnungen

Eine E-Rechnung (ZUGFeRD, Factur-X oder XRechnung im PDF) ist eine PDF, in der die
Rechnungsdaten zusätzlich als XML-Datei stecken. PDFSM erkennt solche PDFs: Auf der Kachel steht
unten links „E-Rechnung“.

- **Die Datei bleibt unverändert.** Beim Ablegen wird sie nur umbenannt und verschoben.
  Kategorie, Steuerjahr, Notiz und die übrigen Angaben stehen dann nur im Suchindex, nicht in
  der Datei. Gibst du die Datei weiter, gehen diese Angaben nicht mit.
- **Felder aus der Rechnung:** Korrespondent, Datum, Betrag Netto, Betrag Brutto, Währung,
  MwSt-Satz und IBAN füllt PDFSM aus der eingebetteten Rechnung, statt sie per Texterkennung
  oder KI zu schätzen. Was du selbst gespeichert hast, geht vor. Über den Feldern steht dazu
  eine Zeile, die mit „E-Rechnung“ und der Rechnungsnummer beginnt.
- **Abgleich der Summen:** Liegen Positionen, Steuer und Summen der Rechnung um einen Cent oder
  mehr auseinander oder nennt die Rechnung keine Währung, steht in dieser Zeile „Achtung:“ mit
  der Abweichung. Das ist ein Rechenabgleich, keine förmliche Prüfung der E-Rechnung.
- **Gesperrt:** Trennen, Zusammenfügen, Stapeln, „Vorder- und Rückseiten zusammensetzen…“,
  „Seiten bearbeiten…“, Drehen, Gerade ausrichten und „PDF bearbeiten (LibreOffice)…“ lehnt
  PDFSM bei einer E-Rechnung mit einem Hinweis ab. Auch die automatische Textebene lässt sie
  aus.
- **Suche:** Der Reiter „Suche“ findet E-Rechnungen auch über Rechnungsnummer, Empfänger, IBAN
  und die Positionen.

Bewahre die empfangene Datei auf. Wenn du sie etwa an deine Steuerberatung weitergibst,
bleiben die eingebetteten Rechnungsdaten erhalten. Ein Ausdruck enthält diese XML-Daten nicht.

### XRechnung als XML-Datei

Manche E-Rechnungen kommen ganz ohne PDF, nur als XML-Datei. Liegt eine solche XRechnung im
Scan-Ordner, bekommt sie eine Kachel mit dem Zeichen „XML“. PDFSM erkennt beide Schreibweisen,
UBL und CII. Andere XML-Dateien erscheinen nicht.

- **Lesen:** Ein Klick auf die Kachel zeigt in der Vorschau eine lesbare Ansicht mit Absender,
  Empfänger, Positionen, Summen und Zahlungsdaten. Sie zeigt, was in der Datei steht, und
  bestätigt nicht, dass die Rechnung gültig ist.
- **Felder:** Korrespondent, Datum, Beträge und IBAN kommen aus der XML-Datei, mit demselben
  Abgleich der Summen wie oben.
- **Ablegen:** Wie bei einer PDF, mit einem Klick auf den Zielordner. Die Datei wird dabei nur
  umbenannt und verschoben, ihr Inhalt bleibt unverändert.
- **Notiz und Angaben:** Die Notiz, „Metadaten speichern“ und „Umbenennen + Metadaten speichern“
  gehen wie bei einer PDF. Was du speicherst, steht nur im Suchindex, nicht in der XML-Datei; beim
  Ablegen geht es mit. Beim Umbenennen bleibt die Endung `.xml`. `F2` gibt es nur für PDFs. Sind
  mehrere Dateien markiert, nimmt „Umbenennen + Metadaten speichern“ die XML-Dateien mit; Word-,
  Excel- und Bilddateien bleiben dabei unverändert.
- **Ansicht als PDF:** Rechtsklick auf die Kachel › „Ansicht als PDF speichern“ legt eine PDF
  daneben, deren Name auf „(Ansicht)“ endet. Sie ist nur zum Lesen da. Das Original ist die
  XML-Datei; PDFSM bietet deshalb nicht an, sie danach wegzuräumen.
- **Suche:** Sobald du die Datei abgelegt oder Angaben dazu gespeichert hast, findet der Reiter
  „Suche“ sie über Rechnungsnummer, Absender und Positionen.

Bewahre die XML-Datei auf und gib sie weiter, nicht die Ansicht.

## Fristen

Auf Wunsch liest die KI bei der normalen Analyse auch eine Frist aus dem Dokument, z. B. ein
Zahlungsziel oder „Einspruch bis“. Eingeschaltet wird das unter **Einstellungen › Allgemein ›
Darstellung** mit „Fristen aus Dokumenten erkennen (Zahlungsziel, Einspruch)“; anfangs ist es
aus. Erkannt wird nur ein Tag, der als Datum im Dokument steht.

- Bei den Metadaten steht dann das Feld **Frist**: das Datum und ein kurzer Text, wofür es gilt.
  Beides lässt sich ändern.
- **„In den Kalender“** legt einen ganztägigen Termin am Tag der Frist an, mit Erinnerung am
  Vortag, und öffnet ihn im Kalenderprogramm des Rechners (z. B. Outlook, Apple Kalender oder
  Thunderbird). Dort bestätigst du den Termin. PDFSM erinnert nicht selbst.
- Im Reiter „Suche“ zeigt der Filter **„Frist in den nächsten 30 Tagen“** die Dokumente, deren
  Frist bald abläuft.

## Korrespondenten

Der Korrespondent ist die andere Seite eines Schreibens: der Absender fremder Post, bei eigenen
Schreiben der Empfänger. Der Reiter **„Korrespondenten“** links listet alle Korrespondenten aus
dem Suchindex auf; die Dokumentensuche muss dafür eingeschaltet sein. Verschiedene Schreibweisen
desselben Absenders fasst PDFSM zusammen.

- Das Feld „Korrespondent suchen…“ grenzt die Liste ein.
- **Ein Klick** auf einen Korrespondenten zeigt darunter seine Dokumente mit Datum, Dateiname,
  Ablageort und Kategorie.
- Ein Klick auf ein Dokument wählt es aus wie eine PDF unter „PDFs“: mit Feldern, Vorschau und
  Ordnervorschlägen. Mit `Strg` oder `Umschalt` markierst du mehrere. Die Dokumente lassen sich
  auf einen Ordner ziehen; ein Doppelklick öffnet das Dokument.
- **Rechtsklick** auf ein Dokument › „Ordner links öffnen“ zeigt seinen Ordner in der linken
  Spalte.
- **„Aufräumen…“** lässt die KI Dokumente in den Zielordnern neu bewerten, bei denen der
  Korrespondent fehlt oder nicht stimmen kann (z. B. dein eigener Name). Vorher steht da, wie
  viele es sind; abbrechen geht jederzeit.
- Aus der Mitte heraus: Rechtsklick ins Feld „Korrespondent“ › „Alle Dokumente von … anzeigen“.

Damit PDFSM dich selbst nicht für den Korrespondenten hält, trägst du deinen Namen unter
**Einstellungen › Persönliche Daten** ein.

## Steuerauswertung

**Extras › Steuerauswertung...** zeigt je Steuerjahr und Kategorie die Anzahl der Dokumente und
die Summen brutto, netto und absetzbar. Grundlage sind alle sortierten Dokumente, bei denen ein
Steuerjahr gespeichert ist. Gezählt wird, was beim Ablegen in einen Zielordner bei den Metadaten
steht: Steuerjahr, Beträge, Kategorie und Absetzbar.

Ob ein Beleg absetzbar ist, wählst du vor dem Ablegen im Feld **„Absetzbar“** (ja, teilweise
oder nein). Das Feld zeigt den Wert, der schon am Dokument notiert ist. Die KI füllt es nicht
aus, und PDFSM übernimmt es auch nicht vom letzten Beleg desselben Absenders: Jeden Beleg
entscheidest du selbst. Mit „Metadaten speichern“ wird die Angabe am Dokument notiert.

- **„Summe absetzbar“** enthält nur Belege, die als absetzbar markiert sind.
- **„Summe teilweise absetzbar“** nennt den Bruttobetrag der Belege, die als „teilweise“
  absetzbar markiert sind. Den absetzbaren Anteil kennt PDFSM nicht; deshalb stehen diese Belege
  nicht in „Summe absetzbar“.
- **„Als CSV exportieren“** speichert die Tabelle als CSV-Datei, z. B. für die Steuererklärung.
  Bei deutscher Oberfläche stehen die Beträge mit Komma (`1190,00`), damit ein deutsches Excel
  sie als Zahlen liest, bei englischer Oberfläche mit Punkt.

Weiter: [Stapeln, Trennen und Seiten](04-stapeln-trennen.md)
