# Scan-Ordner und Zielordner

## Scan-Ordner

Der Scan-Ordner ist der Eingang: Hier legt der Scanner neue PDFs ab. PDFSM zeigt ihn links wie
einen Dateimanager.

- **Scan-Ordner wechseln:** **Datei › Scan-Ordner öffnen...** (`Strg+O`) oder der Knopf
  „Scan-Ordner“ in der Werkzeugleiste.
- **Favoriten:** Rechtsklick auf einen Ordner im Ordnerbaum oder auf eine Unterordner-Zeile ›
  „★ Als Favorit merken“, oder Rechtsklick auf die Pfadzeile › „Aktuellen Ordner als Favorit
  merken“. Der Ordner steht dann in der Favoritenleiste über der Pfadzeile; ein Klick öffnet
  ihn. Rechtsklick auf einen Favoriten bietet „Entfernen“, „Umbenennen (Anzeigename)“, „Nach
  links“ und „Nach rechts“. Der Ordner aus „Neue Scans landen in:“ (siehe „Jetzt scannen“)
  steht von selbst ganz vorne. Änderst du ihn, ersetzt der neue den alten Eintrag; selbst
  gemerkte oder umbenannte Favoriten bleiben. Entfernst du ihn, kommt er erst nach der nächsten
  Änderung dieses Ordners wieder.
- **Direkt zum Ordner:** Klicke in die Pfadzeile und gib etwa `F:\Scans` oder
  `~/Dokumente` ein. Mit `Enter` öffnest du den Ordner. Ist der Pfad ungültig, bleibt
  der bisherige Ordner offen. Das Ordnersymbol rechts im Feld öffnet die Ordnerauswahl.
- **Ordner suchen:** Ein Klick auf die Lupe rechts in der Pfadzeile oder auf deren freie Fläche
  öffnet ein Suchfeld. Tippe einen Teil des Ordnernamens; gesucht wird unter dem geöffneten Ordner
  und den Zielordnern. Ein Klick auf einen Treffer öffnet den Ordner links, `Esc` schließt das
  Feld.
- **Unterordner** stehen als Zeilen über den Kacheln; ein Doppelklick öffnet sie. Die Zeile
  „.. übergeordneter Ordner“ führt eine Ebene nach oben (`Alt+↑`). Der Zurück-Pfeil links in dieser
  Zeile geht zum vorher geöffneten Ordner zurück (`Alt+←`); ohne vorherigen Ordner ist er grau.
- **Leeren Unterordner löschen:** Rechtsklick auf die Zeile › „🗑️ Ordner löschen (in den
  Papierkorb)“, wie im Ordnerbaum rechts. Das geht nur bei Ordnern, in denen gar nichts liegt;
  sonst ist der Eintrag grau. Nach einer Rückfrage landet der Ordner im Papierkorb, `Strg+Z`
  holt ihn zurück, auch nach dem Löschen im Ordnerbaum.
- **Kachelgröße und Reihenfolge:** Über den Kacheln stehen der Ordnername, die Anzahl und zwei
  Auswahlfelder: eines für die Kachelgröße (Klein, Mittel oder Groß wie im Explorer), eines für
  die Reihenfolge der Dateien. Ist die linke Spalte schmal, stehen die beiden Auswahlfelder in
  einer zweiten Zeile unter dem Ordnernamen. Kleine und mittlere Kacheln zeigen beim Überfahren
  eine große Vorschau.
- **Neue Scans** erscheinen von selbst als Kachel. `F5` aktualisiert die Ansicht von Hand.
- **Aus dem Explorer starten (Windows):** Rechtsklick auf einen Ordner oder eine PDF ›
  „PDF Sortier Meister von hier öffnen“.

Im Scaneingang kannst du nach Korrespondent oder Kategorie auf- und absteigend sortieren.
Dateien ohne Zuordnung stehen jeweils am Ende. Die Auswahl bleibt erhalten.

## ZIP-Dateien öffnen

Liegt im Scan-Ordner eine ZIP-Datei, etwa ein heruntergeladenes Fotoarchiv, steht sie bei den
Unterordnern als eigene Zeile mit dem Zeichen 🗜 und der Zahl der Dateien darin, z. B. „ZIP · 12
Dateien“. Die ZIP-Datei selbst verändert PDFSM nie.

- **Öffnen:** Ein Doppelklick oder Rechtsklick › „🗜 Öffnen“ öffnet die ZIP-Datei wie einen
  Ordner. PDFs, Bilder und Office-Dateien darin erscheinen als Kacheln, Unterordner im ZIP als
  Ordnerzeilen. Du sortierst sie weg wie gewohnt. Die Zeile „.. übergeordneter Ordner“ führt
  zurück zum Ordner der ZIP-Datei.
- **Was fehlt:** Andere Dateitypen bleiben ausgeblendet; die Statusleiste nennt ihre Zahl. Eine
  ZIP-Datei in der ZIP-Datei öffnet PDFSM nicht von selbst. Ist die ZIP-Datei mit einem Kennwort
  geschützt, sagt PDFSM das; entpacke sie dann mit dem Dateimanager.
- **Wo die Dateien liegen:** PDFSM entpackt nur in einen Arbeitsordner, den es beim Beenden
  wieder löscht. Was du wegsortierst, liegt danach im Zielordner und ist in der ZIP-Datei
  trotzdem weiter enthalten. Beendest du das Programm, während eine ZIP-Datei offen ist, beginnt
  der nächste Start im Ordner der ZIP-Datei.
- **Bilder umwandeln:** Aus Bildern im ZIP erstellte PDFs liegen neben der ZIP-Datei.
- **Alles entpacken:** Rechtsklick auf die Zeile › „Alles entpacken nach …“ legt neben der
  ZIP-Datei einen Ordner mit ihrem Namen an (gibt es den schon, mit „(1)“ dahinter), entpackt
  alles hinein und öffnet ihn.
- **Schutz:** Einträge, deren Pfad aus dem Ordner herausführen würde, überspringt PDFSM. Sehr
  große oder auffällig stark gepackte Inhalte brechen das Entpacken mit einer Meldung ab. Dauert
  das Entpacken länger, zeigt ein Fenster den Fortschritt; dort lässt es sich abbrechen.

## E-Mails mit PDF Sortier Meister archivieren

1. **Nachricht ablegen.** Ziehe eine Mail aus Outlook oder Thunderbird in einen lokalen Ordner
   oder speichere sie dort als `.eml` oder `.msg`. PDFSM braucht keinen Zugriff auf dein Postfach.
   In einem synchronisierten Ordner wie `Archiv/00_Eingang` sollten die Dateien vollständig
   heruntergeladen sein. Scans, Mails und Downloads können im selben Eingang liegen.
2. **Eingang öffnen.** Wähle diesen Ordner als Scan-Ordner. Für getrennte Eingänge öffnest du
   „Scanner-Eingang“ und „E-Mail-Eingang“ nacheinander und wählst jeweils **„★ Als Favorit merken“**.
   Über die Favoritenleiste wechselst du zwischen den Ordnern.
3. **Vorschlag prüfen.** Klicke auf die Kachel „✉ E-Mail“. Die Vorschau zeigt Absender,
   Empfänger, Datum, Betreff, Text und Anhänge. Ein Doppelklick öffnet das Mailprogramm.
   Prüfe den Dateinamen und den Zielordner. Korrigiere sie bei Bedarf oder lege einen neuen
   Ordner an. Mit der bestätigten Ablage lernt PDFSM aus deiner Auswahl.
4. **Wiederfinden.** Nimm den Archivordner in den Suchbereich auf. Nach dem Indexlauf findest
   du die Nachricht über Wörter aus ihrem Text in der [Suche und im Chat](05-suche-chat.md).

Für lokale KI wählst du in den [KI-Einstellungen](06-ki.md) **Ollama** mit einem lokalen Modell
auf deinem Rechner. Für Vorschläge nutzt PDFSM auch die Anhangsnamen und, soweit lesbar,
bis zu 1.500 Zeichen der ersten Seite der ersten drei PDF-Anhänge bis jeweils 10 MB.
Dabei gibt es keine Texterkennung für reine Bildscans. Bei einem Cloud-Anbieter können auch
diese Auszüge an den gewählten Dienst gehen.

**Original und Anhänge.** Beim Ablegen bleibt die Mail mit allen Anhängen unverändert.
Über Rechtsklick › **„PDF-Anhänge in den Scan-Ordner legen“** erhältst du zusätzliche Dateien
neben der Mail. Bei gleichen Namen hängt PDFSM eine Nummer an. **„Ansicht als PDF speichern“**
speichert Kopf, Text und Anhangsliste, ohne die Anhänge einzubetten. HTML wird als Text angezeigt.

**Doppelte Mails.** Bei eingeschalteten Dublettenhinweisen kennzeichnet PDFSM identische Dateien.
„Mögliche Mailkopie“ weist auf ähnliche Exporte hin, etwa EML und MSG derselben Nachricht.
Fahre mit der Maus über den Hinweis, um die Pfade zu sehen. Prüfe vor dem Löschen beide
Nachrichten und ihre Anhänge. Der Hinweis allein löscht keine Datei.

## Jetzt scannen

Der Knopf **„Jetzt scannen“** in der Werkzeugleiste startet dein Scanprogramm. Es wird unter
**Einstellungen › Allgemein › Scannen** hinterlegt; der Knopf „Vorschläge“ zeigt die
Scanprogramme, die auf dem Rechner gefunden wurden. Im Feld „Neue Scans landen in:“ steht der
Ordner, in den das Scanprogramm speichert. Ist er leer, fragt PDFSM beim ersten „Jetzt scannen“
danach. Ist links ein anderer Ordner geöffnet, fragt PDFSM, ob es in den Scan-Ordner wechseln soll;
mit „Künftig immer automatisch wechseln“ entfällt die Frage. Erscheint dort der neue Scan, wird er
gleich ausgewählt und angezeigt.

Gescannt wird im Scanprogramm selbst. Jedes Programm, das PDFs in einen Ordner speichert, geht.

## Zielordner

Zielordner sind die Ordner, in die du einsortierst. Sie stehen rechts im Ordnerbaum. Ein Klick
auf einen Ordner verschiebt die gewählte PDF dorthin.

- **Hinzufügen:** **Datei › Zielordner hinzufügen...**, der Knopf „+ Zielordner“ in der
  Werkzeugleiste oder „+ Hinzufügen“ über dem Ordnerbaum.
- **Vorschläge:** PDFSM liest den Inhalt der PDF und zeigt passende Ordner über dem Ordnerbaum
  unter „Vorgeschlagene Ziele“ als Kacheln. Vorhandene Ordner sind grün umrandet, neue blau gestrichelt. Ein Klick auf eine Kachel verschiebt die PDF
  dorthin. PDFSM lernt aus jeder deiner Entscheidungen. Erkennt es ein Jahr im Dokument, bietet
  es neben z. B. `Steuer 2025/Belege` auch `Steuer 2026/Belege` an. Gibt es diesen Ordner noch
  nicht, steht er als „➕ neu:“ da und wird erst nach einer Rückfrage angelegt (abschaltbar mit
  „Neue Ordner vorschlagen“ unter **Einstellungen › Allgemein**). Die Jahreszahl wechselt nur im
  Zielordner und darunter; ein Ordner darüber wie `Archiv 2015` bleibt, wie er ist. Ist der
  Zielordner selbst ein Jahresordner wie `Steuer 2025`, kommt beim Anlegen von
  `Steuer 2026/Belege` auch `Steuer 2026` gleich zu den Zielordnern.
- **Vorschläge von Anfang an:** Hat PDFSM für ein Dokument noch nichts gelernt, etwa gleich nach
  dem Einrichten mit einer schon gefüllten Ablage, schlägt es bis zu zwei Ordner vor, in denen
  ähnliche Dokumente schon liegen („Ähnliche Dokumente liegen dort (…)“). Das geht auch ohne KI.
  Gehört das Dokument in ein anderes Jahr, nimmt PDFSM den passenden Jahresordner, wenn es ihn
  gibt. Diese Vorschläge stehen unter den gelernten und denen der KI. Gibt es gar keinen
  Vorschlag, steht dort „Noch keine Vorschläge. Sie entstehen, sobald Sie Dokumente ablegen.“
- **Unterordner eines Vorschlags:** Rechtsklick auf eine Vorschlagskachel › „Unterordner“ zeigt
  die Unterordner dieses Ziels. Ein Klick auf einen davon verschiebt die gewählte Datei direkt
  dorthin. Ganz unten legt „Neuer Unterordner…“ einen Ordner an und legt die gewählte Datei
  hinein. Ist links nichts ausgewählt, sind die Unterordner ausgegraut; anlegen geht trotzdem.
- **Vorschlag im Ordnerbaum zeigen:** Rechtsklick auf eine Vorschlagskachel › „Im Baum zeigen“.
  Der Ordnerbaum springt zu diesem Ordner und klappt ihn auf, auch wenn er tief verschachtelt
  ist. So siehst du seine Unterordner und kannst die PDF hineinziehen.
- **Trennlinien:** Die Linie zwischen den Vorschlägen und dem Ordnerbaum lässt sich ziehen. Beim
  Loslassen rastet sie auf eine ganze Reihe von Kacheln ein. Die Linie zwischen der linken Spalte
  und der Mitte rastet so ein, dass links ganze Kachelspalten Platz haben.
- **Ordner suchen:** Im Feld „Ordner suchen (z. B. Zeugn*) oder Pfad eingeben“ über dem
  Ordnerbaum tippst du einen Teil des Ordnernamens. Ein ganzer Pfad geht auch, ebenso ein
  Netzwerkpfad wie `\\server\freigabe\…`. Darunter lassen sich seine Unterordner durchklicken;
  liegt er noch nicht unter deinen Zielordnern, nimmt ihn die Zeile mit ➕ auf. Einen
  Netzwerkpfad prüft PDFSM nach einer Sekunde Tipp-Pause im Hintergrund; so lange steht dort
  „Prüfe Netzwerkpfad …“, und das Fenster bleibt bedienbar. Ein NAS, das erst aufwachen muss, hat
  bis zu 15 Sekunden Zeit. Antwortet es nicht, steht dort „Netzlaufwerk nicht erreichbar“.
- **Netzlaufwerke:** Scan-Ordner und Zielordner dürfen auf einem Netzlaufwerk (`Z:\`) oder einer
  Freigabe (`\\server\freigabe`) liegen; du trägst sie ein wie jeden anderen Ordner. Antwortet
  das Laufwerk gerade nicht, wartet PDFSM nur kurz, statt stehen zu bleiben. Der Zielordner
  bleibt eingetragen und steht grau mit „⚠ … (nicht erreichbar)“ am Ende des Ordnerbaums.
  Sobald das Laufwerk wieder antwortet, lädt PDFSM ihn von selbst nach.
- **Papierkorb und Systemordner:** Ordner wie `$RECYCLE.BIN` oder `System Volume Information`,
  unter macOS `.Trash`, sowie versteckte Ordner zeigt PDFSM nirgends: nicht bei den
  Vorschlägen, im Ordnerbaum, bei den Unterordnern über den Kacheln und in der Ordnersuche. Die
  Suche nimmt Dateien von dort nicht auf. Das gilt auch, wenn ein ganzes Laufwerk als Zielordner
  eingetragen ist.

## Zuletzt verschoben nach

Nach dem Verschieben steht unten in der Statusleiste **„Zuletzt verschoben nach: …“** mit dem
Zielordner und dem Ordner darüber, z. B. „Steuer 2025 › Quittungen“. Der Hinweis leuchtet kurz
gelb auf, wenn er sich ändert.

- **Ein Klick** auf den Hinweis öffnet den Ordner links und markiert die verschobenen Dateien.
- **Frühere Ziele** zeigt ein Rechtsklick auf den Hinweis oder **Ansicht › Zuletzt verschoben
  nach**.
- Der Hinweis merkt sich auch Kopien und ganze Ordner, die du verschoben oder kopiert hast.
- Die Liste gilt, bis du das Programm beendest.

## Dateien verwalten

- **Mehrfachauswahl** mit `Umschalt`- oder `Strg`-Klick, alles markieren mit `Strg+A`,
  Auswahl aufheben mit `Esc`.
- **Ziehen und Ablegen:** PDFs lassen sich auf einen Zielordner ziehen.
- **Löschen:** `Entf` legt die markierten Dateien in den Papierkorb.
- **Rechtsklick auf eine PDF-Kachel:** Das Menü hat fünf Gruppen, durch Linien getrennt. Oben
  stehen „PDF öffnen“, der Ablageort und „Pfad kopieren“. Der Eintrag für den Ablageort
  heißt unter Windows „Im Explorer anzeigen“, unter macOS „Im Finder zeigen“ und unter
  Linux „Im Dateimanager anzeigen“. Dann folgen die Aktionen für die Datei
  („Umbenennen...“, „Verschieben nach...“, „Kopie erstellen“), dann alles, was die Seiten ändert
  (Zusammenfügen, Trennen, „Seiten bearbeiten…“, „PDF bearbeiten (LibreOffice)…“, „Drehen“;
  siehe [Stapeln, Trennen und
  Seiten](04-stapeln-trennen.md)), dann die Texterkennung („OCR neu durchführen“, „OCR
  wiederholen mit …“, „Handschrift mit KI entziffern (Bilderkennung)“) und ganz unten das
  Löschen. Sind mehrere Dateien markiert, stehen bei der Datei zusätzlich „Ausgewählte (N)
  auto-umbenennen (LLM)“ und „Feld für alle setzen (N)…“ (siehe [Sortieren und
  Benennen](03-sortieren.md)). Bei einer PDF mit Passwortschutz steht ganz oben
  „Passwortschutz entfernen…“: PDFSM fragt das Passwort ab und speichert eine Kopie ohne Schutz
  neben dem Original.
- **Rückgängig:** `Strg+Z` nimmt die letzte Aktion zurück, z. B. Verschieben, Umbenennen oder
  Stapeln.

**Bearbeiten › Papierkorb-Verlauf** zeigt, wann PDFSM welche Datei aus welchem Ordner
entfernt hat. Wähle einen Zeitraum von 1 bis 365 Tagen oder alle Einträge. Kann das
Betriebssystem keine Auskunft geben, bleibt der Status unbekannt.

## Doppelte Dateien

PDFSM erkennt Dateien mit genau demselben Inhalt, auch wenn sie anders heißen.

- **Zweimal im selben Ordner:** Die Kacheln tragen den Streifen „Doppelt: wie …“.
- **Schon in einem anderen Ordner:** Die Kachel trägt oben links ein gelbes Zeichen aus zwei
  versetzten Blättern. Zeigst du mit der Maus auf die Kachel, nennt das Hinweisfeld den Ort. So
  siehst du es, bevor du Ziel und Namen prüfst. Das Zeichen erscheint kurz nach dem Öffnen des
  Ordners. Es setzt die Dokumentensuche voraus (siehe [Suche, Mails und
  Chat](05-suche-chat.md)); ohne Suchindex gibt es das Zeichen nicht.
- **Beim Ablegen:** Gibt es den Inhalt schon in einem anderen Ordner, fragt das Fenster „Datei
  schon vorhanden“ vorher nach. „Trotzdem ablegen“ legt die Datei ab, „Neue Datei in den
  Papierkorb“ wirft sie weg; die vorhandene Datei bleibt, wo sie ist.
- **Aufräumen:** **Extras › Doppelte Dateien suchen …** findet gleiche Dateien im geöffneten
  Ordner und seinen Unterordnern.
- **In der ganzen Ablage:** **Extras › Doppelte in der ganzen Ablage suchen …** findet gleiche
  Dateien in allen Ordnern des Suchindex, z. B. Kopien in zwei verschiedenen Zielordnern. Einzelne
  EML- und MSG-Dateien zählen mit. Postfächer bleiben außen vor. Ohne Dokumentensuche ist der Eintrag grau. Dateien, die seit dem letzten
  Indexlauf geändert wurden, fehlen in der Liste. Die Prüfsummen, mit denen die Liste
  vergleicht, ergänzt jeder volle Indexlauf im Schritt „Prüfsummen ergänzen“; ein älterer Index
  findet deshalb erst nach einem vollen Lauf alle doppelten PDFs. Dateien, die nur online in der
  Cloud liegen, lädt PDFSM dafür nicht herunter.
- **Zweiter Scan desselben Blatts:** Im Fenster für die ganze Ablage folgt auf die gleichen
  Dateien der Abschnitt „Wahrscheinlich doppelt (zweiter Scan)“. Dort stehen PDFs, die nicht
  genau gleich sind, deren Text im Suchindex aber zu mindestens 90 % übereinstimmt, je Gruppe
  mit der Prozentzahl. Verglichen werden nur PDFs mit gleicher Seitenzahl und genug Text; neu
  gelesen wird dafür nichts. Diese Dateien markiert „Je Gruppe alle außer der ältesten markieren“
  nicht: Sieh sie dir vorher an (ein Doppelklick zeigt die Datei im Dateimanager) und setze die
  Haken selbst.
- In beiden Fenstern setzt du Haken bei den Dateien, die in den Papierkorb sollen; „Je Gruppe
  alle außer der ältesten markieren“ erledigt das auf einmal. Von jeder Gruppe bleibt mindestens
  eine Datei. Vor dem Löschen prüft PDFSM jede markierte Datei noch einmal; `Strg+Z` holt sie
  zurück.
- **Abschalten:** Unter **Einstellungen › Allgemein › Darstellung** schaltet „Hinweis bei
  doppelten Dateien“ den Streifen, das Zeichen und die Rückfrage ab.

Weiter: [Sortieren und Benennen](03-sortieren.md)
