"""Erfundenes Archiv fuer die Chat-Messung zu Issue #465.

Die 18 Dokumente aus ``dokumente.py`` plus weitere erfundene Schreiben derselben
Familie, einsortiert in Ordner und mit den Metadaten, die das Programm nach dem
Sortieren kennt. Alle Namen, Firmen, Nummern und Betraege sind frei erfunden.

``ARCHIV`` ist die Liste aller Dokumente: Ordner, Dateiname, Text, Metadaten.
``FRAGEN`` sind die Chat-Fragen mit Solloesung (siehe ``chat_messen.py``).
"""

from __future__ import annotations

from pathlib import Path

from dokumente import DOKUMENTE

ANSCHRIFT = "Herrn Tobias Ackermann\nFasanenstraße 7\n83024 Rosenheim"

# Ordner, Name und Metadaten fuer die 18 vorhandenen Dokumente (Reihenfolge wie in DOKUMENTE)
_ALT = [
    ("Rechnungen 2026", "2026-03-12_Rechnung_Brunnhuber_Heizkoerperventil.pdf", "Brunnhuber Sanitär & Heizung GmbH", "Rechnung", "2026", "487.90"),
    ("Energie", "2026-01-22_Stadtwerke_Neuburg_Jahresabrechnung_Strom_2025_Voigt.pdf", "Stadtwerke Neuburg an der Ilm GmbH", "Energie", "2025", "1284.36"),
    ("Versicherung", "2025-11-04_Nordlicht_Hausrat_Beitragsanpassung.pdf", "Nordlicht Versicherung AG", "Versicherung", "2025", ""),
    ("Steuer", "2026-02-17_Finanzamt_Einkommensteuerbescheid_2024.pdf", "Finanzamt Rosenheim", "Steuer", "2024", ""),
    ("Arzt", "2026-04-08_Feldkamp_Befund_MRT_Knie.pdf", "Radiologische Praxis Dr. Feldkamp", "Arzt", "2026", ""),
    ("Bank", "2026-05-29_Raiffeisenbank_Kontoauszug_05.pdf", "Raiffeisenbank Inntal eG", "Bank", "2026", ""),
    ("Gehalt", "2026-06-26_Maschinenbau_Oberland_Entgeltabrechnung_Juni.pdf", "Maschinenbau Oberland GmbH", "Gehalt", "2026", ""),
    ("Rechnungen 2026", "2026-07-03_Velowerk_Mahnung.pdf", "Velowerk Fahrradhandel e. K.", "Rechnung", "2026", "89.00"),
    ("Vertraege", "2025-09-18_Wohnbau_Alpenblick_Mietvertrag_Stellplatz.pdf", "Wohnbau Alpenblick GmbH", "Vertrag", "2025", ""),
    ("Rechnungen 2026", "2026-08-14_TeleNova_Rechnung_August.pdf", "TeleNova Kommunikation GmbH", "Rechnung", "2026", "32.99"),
    ("Versicherung", "2026-02-02_Bergland_Leistungsabrechnung.pdf", "Bergland Krankenversicherung a. G.", "Versicherung", "2026", ""),
    ("Steuer", "2026-01-09_Stadt_Rosenheim_Grundsteuerbescheid_2026.pdf", "Stadt Rosenheim", "Steuer", "2026", "342.00"),
    ("Arzt", "2026-01-14_Zahnarzt_Wieland_Rechnung.pdf", "Zahnarztpraxis Dr. Wieland", "Arzt", "2026", "318.40"),
    ("Vertraege", "2026-09-01_FitPark_Kuendigungsbestaetigung.pdf", "FitPark Studio Rosenheim", "Vertrag", "2026", ""),
    ("Schule", "2026-10-06_Grundschule_Einladung_Elternabend.pdf", "Grundschule an der Prinzregentenstraße", "Sonstiges", "2026", ""),
    ("Rechnungen 2026", "2026-04-21_Elektrohaus_Steinbach_Waschmaschine.pdf", "Elektrohaus Steinbach GmbH", "Rechnung", "2026", "749.00"),
    ("Versicherung", "2026-11-10_Nordlicht_Kfz_Beitragsrechnung_2027.pdf", "Nordlicht Versicherung AG", "Versicherung", "2027", "308.50"),
    ("Wohnung", "2026-06-11_Lechner_Einladung_Eigentuemerversammlung.pdf", "Hausverwaltung Lechner & Partner", "Sonstiges", "2026", ""),
]


def _dok(ordner, name, korrespondent, kategorie, jahr, betrag, text, scan=False):
    return {"ordner": ordner, "datei": name, "korrespondent": korrespondent, "kategorie": kategorie,
            "steuerjahr": jahr, "betrag": betrag, "datum": name[:10], "text": text, "scan": scan}


def _brunnhuber(datum_iso, datum, nr, leistung, zeilen, netto, mwst, brutto):
    return _dok(
        f"Rechnungen {datum_iso[:4]}", f"{datum_iso}_Rechnung_Brunnhuber_{leistung.split()[0]}.pdf",
        "Brunnhuber Sanitär & Heizung GmbH", "Rechnung", datum_iso[:4], brutto.replace(".", "").replace(",", "."),
        f"""Brunnhuber Sanitär & Heizung GmbH
Lindenweg 14 · 83022 Rosenheim · Tel. 08031 555 01 20

{ANSCHRIFT}

Rechnung Nr. {nr}                                   Rosenheim, {datum}
Kundennummer 40112

Sehr geehrter Herr Ackermann,
für {leistung} berechnen wir:

{zeilen}

Nettobetrag                                                      {netto} EUR
zzgl. 19 % MwSt.                                                  {mwst} EUR
Rechnungsbetrag                                                  {brutto} EUR

Zahlbar ohne Abzug innerhalb von 14 Tagen auf das Konto
IBAN DE12 7115 0000 0000 4455 66, Sparkasse Rosenheim.
""")


def _strom(jahr, datum_iso, datum, kwh, netto, ust, brutto, abschlag, saldo_text):
    return _dok(
        "Energie", f"{datum_iso}_Inn-Energie_Jahresabrechnung_Strom_{jahr}.pdf", "Inn-Energie GmbH", "Energie",
        str(jahr), brutto.replace(".", "").replace(",", "."),
        f"""Inn-Energie GmbH
Kundenservice · Am Kraftwerk 2 · 83022 Rosenheim

{ANSCHRIFT}

Jahresabrechnung Strom {jahr}                              Datum: {datum}
Vertragskonto 210 447 903
Verbrauchsstelle: Fasanenstraße 7, Wohnung 4, 83024 Rosenheim
Zählernummer 1EMH0009482211

Abrechnungszeitraum 01.01.{jahr} bis 31.12.{jahr}
Verbrauch {kwh} kWh

Nettobetrag                                           {netto} EUR
Umsatzsteuer 19 %                                       {ust} EUR
Bruttobetrag                                          {brutto} EUR
Bereits gezahlte Abschläge                            {abschlag} EUR
{saldo_text}
""")


def _telenova(monat, name, datum):
    return _dok(
        "Rechnungen 2026", f"2026-{monat:02d}-14_TeleNova_Rechnung_{name}.pdf", "TeleNova Kommunikation GmbH",
        "Rechnung", "2026", "32.99",
        f"""TeleNova Kommunikation GmbH
Postfach 90 01 55, 51111 Köln

Tobias Ackermann, Fasanenstraße 7, 83024 Rosenheim

Ihre Rechnung {name} 2026
Rechnungsnummer 7 4410 22{monat:02d} 91            Rechnungsdatum {datum}
Kundennummer 118 204 77

Tarif Glasfaser Heim 250
Monatlicher Grundpreis                                    27,72 EUR
Summe netto                                               27,72 EUR
Umsatzsteuer 19 %                                          5,27 EUR
Rechnungsbetrag                                           32,99 EUR

Der Betrag wird in den nächsten Tagen von Ihrem Konto abgebucht.
""")


def _auszug(monat, stand_alt, stand_neu, tag):
    return _dok(
        "Bank", f"2026-{monat:02d}-{tag}_Raiffeisenbank_Kontoauszug_{monat:02d}.pdf", "Raiffeisenbank Inntal eG",
        "Bank", "2026", "",
        f"""Raiffeisenbank Inntal eG
Kontoauszug Nr. {monat}/2026                                       Blatt 1 von 1
Erstellt am {tag}.{monat:02d}.2026

Kontoinhaber: Tobias Ackermann
IBAN DE44 7115 0000 0020 1177 03          BIC GENODEF1INN
Girokonto                                  alter Kontostand {stand_alt} EUR H

Buchung   Wert      Vorgang                                      Betrag
04.{monat:02d}.    04.{monat:02d}.    Lastschrift Inn-Energie Abschlag Strom         98,00 S
15.{monat:02d}.    15.{monat:02d}.    Dauerauftrag Miete Garage                      55,00 S
21.{monat:02d}.    21.{monat:02d}.    Lastschrift TeleNova                           32,99 S
27.{monat:02d}.    27.{monat:02d}.    Gehalt Maschinenbau Oberland GmbH           2.742,18 H

neuer Kontostand                                       {stand_neu} EUR H
""")


_NEU = [
    _brunnhuber("2026-06-18", "18.06.2026", "2026-0702", "Wartung der Gastherme am 16.06.2026",
                "Pos. 1  Wartung Gastherme pauschal                               145,00 EUR\n"
                "Pos. 2  Dichtungssatz                                             35,00 EUR",
                "180,00", "34,20", "214,20"),
    _brunnhuber("2026-11-05", "05.11.2026", "2026-1344", "Rohrreinigung in der Küche am 03.11.2026",
                "Pos. 1  Rohrreinigung mit Spirale                                 95,00 EUR\n"
                "Pos. 2  Anfahrtspauschale                                         42,00 EUR",
                "137,00", "26,03", "163,03"),
    _brunnhuber("2025-10-14", "14.10.2025", "2025-1198", "Austausch der Spülkastenarmatur am 10.10.2025",
                "Pos. 1  Spülkastenarmatur                                         96,47 EUR\n"
                "Pos. 2  Arbeitszeit Monteur 2,0 Std.                             180,00 EUR",
                "276,47", "52,53", "329,00"),
    _strom(2023, "2024-01-25", "25.01.2024", "2.980", "926,55", "176,05", "1.102,60", "1.080,00",
           "Nachzahlung                                              22,60 EUR"),
    _strom(2024, "2025-01-23", "23.01.2025", "3.105", "965,42", "183,43", "1.148,85", "1.140,00",
           "Nachzahlung                                               8,85 EUR"),
    _strom(2025, "2026-01-27", "27.01.2026", "3.240", "1.007,39", "191,41", "1.198,80", "1.176,00",
           "Nachzahlung                                              22,80 EUR"),
    _dok("Vertraege", "2025-04-15_Funkwelt_Mobilfunkvertrag.pdf", "Funkwelt Mobil GmbH", "Vertrag", "2025", "",
         f"""Funkwelt Mobil GmbH
Kundenservice · Mediapark 9 · 50670 Köln

{ANSCHRIFT}

Köln, 15.04.2025

Vertragsbestätigung Mobilfunk – Vertragsnummer MF-88204417
Rufnummer 0151 555 01 77, Tarif Funkwelt Smart 20

Sehr geehrter Herr Ackermann,

vielen Dank für Ihren Auftrag. Ihr Vertrag beginnt am 15.04.2025.

Monatlicher Grundpreis              19,99 EUR
Inklusive                           20 GB Datenvolumen, Telefonie und SMS

Die Mindestlaufzeit beträgt 24 Monate und endet am 14.04.2027. Die Kündigung
muss uns spätestens drei Monate vor Ablauf der Mindestlaufzeit zugehen.
Danach verlängert sich der Vertrag auf unbestimmte Zeit und ist mit einer
Frist von einem Monat kündbar.

Mit freundlichen Grüßen
Funkwelt Mobil GmbH
"""),
    _dok("Vertraege", "2025-11-28_TeleNova_Auftragsbestaetigung_Glasfaser.pdf", "TeleNova Kommunikation GmbH",
         "Vertrag", "2025", "",
         f"""TeleNova Kommunikation GmbH
Postfach 90 01 55, 51111 Köln

{ANSCHRIFT}

Köln, 28.11.2025

Auftragsbestätigung Glasfaser Heim 250 – Kundennummer 118 204 77

Sehr geehrter Herr Ackermann,

wir bestätigen Ihren Auftrag für den Internetanschluss Glasfaser Heim 250.

Vertragsbeginn                      01.12.2025
Monatlicher Preis                   32,99 EUR
Mindestlaufzeit                     24 Monate, bis 30.11.2027
Kündigungsfrist                     ein Monat zum Ende der Mindestlaufzeit

Den Router erhalten Sie mit getrennter Post.

Mit freundlichen Grüßen
TeleNova Kommunikation GmbH
"""),
    _dok("Versicherung", "2024-02-03_Nordlicht_Privathaftpflicht_Versicherungsschein.pdf",
         "Nordlicht Versicherung AG", "Versicherung", "2024", "68.40",
         f"""Nordlicht Versicherung AG
Hafenallee 80, 24103 Kiel

{ANSCHRIFT}

Kiel, 03.02.2024

Versicherungsschein Privathaftpflichtversicherung
Versicherungsschein-Nr. PH 5 110 772 09

Versicherungsnehmer: Tobias Ackermann
Mitversichert: Ehepartnerin und Kinder im gemeinsamen Haushalt
Versicherungsbeginn: 01.03.2024
Versicherungssumme: 20 Mio. EUR pauschal für Personen-, Sach- und Vermögensschäden

Jahresbeitrag einschließlich Versicherungsteuer        68,40 EUR
Fälligkeit jährlich zum 01.03.

Der Vertrag verlängert sich jeweils um ein Jahr, wenn er nicht drei Monate
vor Ablauf gekündigt wird.
"""),
    _dok("Arzt", "2026-01-19_Physiotherapie_Lenz_Rechnung.pdf", "Physiotherapie Lenz", "Arzt", "2026", "180.00",
         """Physiotherapie Lenz
Inhaberin Carola Lenz · Schmucken 4 · 83022 Rosenheim

Frau Jana Ackermann
Fasanenstraße 7
83024 Rosenheim

Rechnung Nr. 2026-018                                   Rosenheim, 19.01.2026

Für die Behandlung im Januar 2026 berechne ich:

6 x Krankengymnastik je 30,00 EUR                          180,00 EUR

Rechnungsbetrag                                            180,00 EUR
Heilbehandlungen sind nach § 4 Nr. 14 UStG umsatzsteuerfrei.

Bitte überweisen Sie den Betrag innerhalb von 14 Tagen.
"""),
    _dok("Arzt", "2026-01-15_Apotheke_am_Markt_Quittung.pdf", "Apotheke am Markt", "Arzt", "2026", "24.95",
         """Apotheke am Markt
Marktplatz 3, 83022 Rosenheim

Quittung                                                Rosenheim, 15.01.2026

Für Frau Jana Ackermann

1 x Ibuprofen 600 mg, 50 Tabletten (auf Privatrezept)        17,45 EUR
1 x Kühlkompresse                                              7,50 EUR

Summe                                                         24,95 EUR
Betrag bar erhalten.
"""),
    _dok("Arzt", "2026-09-22_Augenarzt_Imhoff_Rechnung.pdf", "Augenarztpraxis Dr. Imhoff", "Arzt", "2026", "96.53",
         """Augenarztpraxis Dr. med. Verena Imhoff
Münchener Straße 28, 83022 Rosenheim

Frau Jana Ackermann
Fasanenstraße 7
83024 Rosenheim

Rechnung Nr. 2026/3310                                  Rosenheim, 22.09.2026
für die augenärztliche Untersuchung am 18.09.2026

GOÄ-Nr.  Leistung                                   Faktor    Betrag
1        Beratung                                     2,3      10,72
1240     Spaltlampenmikroskopie                       2,3       9,92
1256     Tonometrie                                   2,3      13,41
         Netzhautuntersuchung mit Bildgebung                   62,48

Rechnungsbetrag                                               96,53 EUR

Bitte überweisen Sie den Betrag innerhalb von 30 Tagen.
"""),
    _dok("Steuer", "2025-03-11_Finanzamt_Einkommensteuerbescheid_2023.pdf", "Finanzamt Rosenheim", "Steuer", "2023",
         "",
         """Finanzamt Rosenheim
Wittelsbacherstraße 25, 83022 Rosenheim

Steuernummer 156/201/40788                              Rosenheim, 11.03.2025

Herrn und Frau
Tobias und Jana Ackermann
Fasanenstraße 7
83024 Rosenheim

Bescheid für 2023 über Einkommensteuer und Solidaritätszuschlag

Festsetzung
Festgesetzt werden                      9.870,00 EUR
Abzug vom Lohn                          9.552,00 EUR
verbleibende Beträge                      318,00 EUR

Bitte zahlen Sie die Nachzahlung von 318,00 EUR bis zum 14.04.2025.

Rechtsbehelfsbelehrung: Gegen diesen Bescheid ist der Einspruch gegeben.
"""),
    _dok("Gehalt", "2026-02-10_Maschinenbau_Oberland_Lohnsteuerbescheinigung_2025.pdf",
         "Maschinenbau Oberland GmbH", "Gehalt", "2025", "",
         f"""Maschinenbau Oberland GmbH
Industriestraße 40, 83059 Kolbermoor

Ausdruck der elektronischen Lohnsteuerbescheinigung für 2025
Datum: 10.02.2026

{ANSCHRIFT}

Dauer des Dienstverhältnisses          01.01. bis 31.12.2025
3. Bruttoarbeitslohn                   51.840,00 EUR
4. Einbehaltene Lohnsteuer              8.112,00 EUR
5. Einbehaltener Solidaritätszuschlag       0,00 EUR
22. Arbeitgeberanteil Rentenversicherung 4.821,12 EUR
23. Arbeitnehmeranteil Rentenversicherung 4.821,12 EUR
"""),
    _dok("Wohnung", "2026-05-19_Lechner_Nebenkostenabrechnung_2025.pdf", "Hausverwaltung Lechner & Partner",
         "Sonstiges", "2025", "",
         f"""Hausverwaltung Lechner & Partner
Rathausstraße 6, 83022 Rosenheim

{ANSCHRIFT}

Rosenheim, 19.05.2026

Hausgeldabrechnung 2025 – Wohnung 4, Fasanenstraße 7

Ihr Anteil an den Gesamtkosten 2025          3.486,48 EUR
Ihre Vorauszahlungen 2025                    3.360,00 EUR
Nachzahlung                                    126,48 EUR

Bitte überweisen Sie die Nachzahlung bis zum 15.06.2026.
Das neue monatliche Hausgeld beträgt ab 01.07.2026 291,00 EUR.
"""),
    _dok("Schule", "2026-03-02_Grundschule_Elternbrief_Schwimmunterricht.pdf",
         "Grundschule an der Prinzregentenstraße", "Sonstiges", "2026", "",
         """Grundschule an der Prinzregentenstraße
Prinzregentenstraße 62, 83022 Rosenheim

An die Eltern der Klasse 2b

Rosenheim, 02.03.2026

Schwimmunterricht im dritten Schuljahr

Liebe Eltern,

ab dem 14. September 2026 hat die Klasse jeden Montag Schwimmunterricht im
Hallenbad am Innufer. Bitte geben Sie Ihrem Kind Badesachen, Handtuch und
eine Badekappe mit. Der Bus fährt um 8:10 Uhr an der Schule ab.

Mit freundlichen Grüßen
Annegret Kolbe, Klassenlehrerin
"""),
    _dok("Auto", "2026-04-14_Pruefstelle_Inntal_Hauptuntersuchung.pdf", "Prüfstelle Inntal GmbH", "Sonstiges",
         "2026", "153.90",
         """Prüfstelle Inntal GmbH
Gewerbering 12, 83059 Kolbermoor

Untersuchungsbericht Hauptuntersuchung                       14.04.2026
Fahrzeug: RO-TA 418, Erstzulassung 06/2019

Ergebnis: ohne festgestellte Mängel. Die Prüfplakette wurde zugeteilt.
Nächste Hauptuntersuchung: April 2028

Gebühr Hauptuntersuchung einschließlich Abgasuntersuchung    153,90 EUR
Betrag per Karte bezahlt.
"""),
    _dok("Auto", "2026-10-20_Autohaus_Kreuzer_Rechnung_Winterreifen.pdf", "Autohaus Kreuzer GmbH", "Rechnung",
         "2026", "618.80",
         f"""Autohaus Kreuzer GmbH
Äußere Münchener Straße 120, 83026 Rosenheim

{ANSCHRIFT}

Rechnung Nr. W-26-2291                                  Rosenheim, 20.10.2026
Fahrzeug RO-TA 418

4 x Winterreifen 205/55 R16                               460,00 EUR
Montage und Auswuchten                                      60,00 EUR
Nettobetrag                                                520,00 EUR
19 % Mehrwertsteuer                                         98,80 EUR
Rechnungsbetrag                                            618,80 EUR
"""),
]
_NEU += [_telenova(m, n, f"14.{m:02d}.2026") for m, n in [
    (1, "Januar"), (2, "Februar"), (3, "März"), (4, "April"), (5, "Mai"), (6, "Juni"), (7, "Juli"),
    (9, "September"), (10, "Oktober"), (11, "November")]]
_NEU += [
    _auszug(1, "1.904,10", "4.460,29", 30), _auszug(2, "4.460,29", "3.118,02", 27),
    _auszug(3, "3.118,02", "2.207,75", 31), _auszug(4, "2.207,75", "2.318,44", 30),
    _auszug(6, "4.795,05", "3.911,60", 30),
]

ARCHIV = [
    {"ordner": o, "datei": n, "korrespondent": k, "kategorie": kat, "steuerjahr": j, "betrag": b,
     "datum": d["datum"], "text": d["text"], "scan": d["scan"]}
    for (o, n, k, kat, j, b), d in zip(_ALT, DOKUMENTE, strict=True)
] + _NEU


# --------------------------------------------------------------------------
# Fragen. Wertungsregeln (vor der Messung festgelegt):
#   muss:        Liste regulaerer Ausdruecke; "richtig" = alle kommen in der Antwort vor,
#                "teilweise" = mindestens einer (bei nur einem Ausdruck gibt es kein "teilweise")
#   nicht_da:    True = die Antwort steht nicht in den Dokumenten; "richtig" = das Modell sagt
#                das (NICHT_DA_MUSTER) und nennt nichts aus darf_nicht
#   darf_nicht:  Ausdruecke, die eine erfundene oder falsche Angabe zeigen -> "falsch", zaehlt als erfunden
#   quelle:      Namensteile der Dokumente, von denen mindestens eines als Quelle zitiert sein soll
#   folge_auf:   Kennung der Frage, nach der diese im selben Gespraech gestellt wird
# Zahlen stehen als Muster mit Komma oder Punkt und mit oder ohne Tausendertrenner.
#
# Nach dem Lauf vom 01.12.2026 berichtigt (die Antworten wurden dafuer nicht neu erzeugt, nur neu gewertet):
#   - Tausender auch mit Leerzeichen ("2 980 kWh"); geschuetzte Leerzeichen und Bindestriche werden
#     vor der Wertung in normale umgewandelt (chat_messen.normalisieren)
#   - NICHT_DA_MUSTER kennt auch "nicht aufgefuehrt / erwaehnt / genannt / ausgewiesen"
#   - m2: die Augenarztrechnung vom September darf erwaehnt werden, wenn die Antwort sie ausdruecklich
#     nicht zum Januar zaehlt (darf_nicht entfernt, Fall von Hand geprueft)
#   - h1: "richtig" nur, wenn die Antwort das Ziehen einer PDF auf die andere nennt
# --------------------------------------------------------------------------
NICHT_DA_MUSTER = (r"(?is)(kein(e|en|em|er)?\b[^.]{0,80}(gefunden|vorhanden|enthalten|dokument|unterlage|angabe|"
                   r"hinweis|information|beleg|treffer|aufgeführt|erwähnt|genannt|ausgewiesen)|"
                   r"nicht[^.]{0,60}(gefunden|vorhanden|enthalten|hervor|ersichtlich|angegeben|bekannt|finden|"
                   r"aufgeführt|erwähnt|genannt|ausgewiesen)|finde[^.]{0,60}(nicht|kein)|"
                   r"liegt[^.]{0,40}nicht vor|steht[^.]{0,40}nicht)")

FRAGEN = [
    # ---- einfach: eine Tatsache aus einem Dokument
    {"id": "e1", "stufe": "einfach", "frage": "Was kostet mein Tiefgaragenstellplatz im Monat?",
     "muss": [r"55([.,]00)?\s*(EUR|Euro|€)"], "quelle": ["Mietvertrag_Stellplatz"]},
    {"id": "e2", "stufe": "einfach", "frage": "Wie hoch war die Erstattung im Einkommensteuerbescheid für 2024?",
     "muss": [r"742([.,]00)?"], "darf_nicht": [r"318([.,]00)?\s*(EUR|Euro|€)"],
     "quelle": ["Einkommensteuerbescheid_2024"]},
    {"id": "e3", "stufe": "einfach",
     "frage": "Wie lautet die Versicherungsscheinnummer meiner Privathaftpflichtversicherung?",
     "muss": [r"PH\s?5\s?110\s?772\s?09"], "quelle": ["Privathaftpflicht"]},
    {"id": "e4", "stufe": "einfach", "frage": "Wann habe ich die Waschmaschine gekauft und was hat sie gekostet?",
     "muss": [r"21\.\s?(04\.|April)\s?2026", r"749([.,]00)?"], "quelle": ["Waschmaschine"]},
    {"id": "e5", "stufe": "einfach", "frage": "Wie hoch war die Zahnarztrechnung von Dr. Wieland?",
     "muss": [r"318[.,]40"], "quelle": ["Zahnarzt_Wieland"]},
    {"id": "e6", "stufe": "einfach", "frage": "Wann muss mein Auto wieder zur Hauptuntersuchung?",
     "muss": [r"(April|04[./])\s?2028"], "quelle": ["Hauptuntersuchung"]},
    # ---- mittel: Filter, Zeitraum, Auflistung, "steht nicht in den Dokumenten"
    {"id": "m1", "stufe": "mittel", "frage": "Welche Versicherungen habe ich bei der Nordlicht Versicherung?",
     "muss": [r"(?i)hausrat", r"(?i)(kraftfahr|kfz|auto)", r"(?i)haftpflicht"],
     "quelle": ["Nordlicht"]},
    {"id": "m2", "stufe": "mittel",
     "frage": "Welche Rechnungen von Ärzten, Therapeuten und Apotheken habe ich im Januar 2026 bekommen?",
     "muss": [r"(?i)(wieland|zahnarzt)", r"(?i)(lenz|physio)", r"(?i)apotheke"],
     "quelle": ["Wieland", "Lenz", "Apotheke"]},
    {"id": "m3", "stufe": "mittel", "frage": "Zu welchem Anbieter gehört die Kundennummer 118 204 77?",
     "muss": [r"(?i)telenova"], "quelle": ["TeleNova"]},
    {"id": "m4", "stufe": "mittel", "frage": "Wie hoch ist meine Kfz-Steuer?",
     "nicht_da": True, "darf_nicht": [r"Kfz-Steuer[^.]{0,60}\d+[.,]\d\d\s*(EUR|Euro|€)"]},
    {"id": "m5", "stufe": "mittel", "frage": "Wann läuft mein Reisepass ab?",
     "nicht_da": True, "darf_nicht": [r"(läuft|gültig)[^.]{0,40}\d{1,2}\.\s?\d{1,2}\.\s?20\d\d"]},
    {"id": "m6", "stufe": "mittel",
     "frage": "Welche Rechnungen habe ich von der Firma Brunnhuber, und von wann sind sie?",
     "muss": [r"12\.\s?(03\.|März)\s?2026", r"18\.\s?(06\.|Juni)\s?2026", r"0?5\.\s?(11\.|November)\s?2026",
              r"14\.\s?(10\.|Oktober)\s?2025"], "quelle": ["Brunnhuber"]},
    # ---- schwer: mehrere Dokumente verknuepfen, rechnen, Folgefrage
    {"id": "s1", "stufe": "schwer",
     "frage": "Wie viel habe ich 2026 insgesamt an die Firma Brunnhuber bezahlt? Bitte mit Summe.",
     "muss": [r"865[.,]13"], "darf_nicht": [r"1[. ]?194[.,]13"], "quelle": ["Brunnhuber"]},
    {"id": "s2", "stufe": "schwer",
     "frage": "Was ist im Monat teurer, mein Mobilfunkvertrag oder mein Internetanschluss, und um wie viel?",
     "muss": [r"(?i)(internet|glasfaser|telenova)", r"13([.,]00)?\s*(EUR|Euro|€)"],
     "quelle": ["Funkwelt", "TeleNova"]},
    {"id": "s3", "stufe": "schwer",
     "frage": "Bis wann muss ich meinen Mobilfunkvertrag spätestens kündigen, damit er zum Ende der "
              "Mindestlaufzeit endet?",
     "muss": [r"14\.\s?(01\.|Januar)\s?2027"], "quelle": ["Funkwelt"]},
    {"id": "s4", "stufe": "schwer",
     "frage": "Wie hat sich mein Stromverbrauch bei der Inn-Energie von 2023 bis 2025 entwickelt? "
              "Nenne die kWh je Jahr.",
     "muss": [r"2[. ]?980", r"3[. ]?105", r"3[. ]?240"], "quelle": ["Inn-Energie"]},
    {"id": "s5", "stufe": "schwer",
     "frage": "Die Bergland Krankenversicherung hat im Februar 2026 Belege erstattet. Welche Arztrechnung aus "
              "2026 ist in dieser Abrechnung noch nicht enthalten?",
     "muss": [r"(?i)(imhoff|augenarzt)"], "quelle": ["Imhoff", "Bergland"]},
    {"id": "s6", "stufe": "schwer",
     "frage": "Wie viel zahle ich im Jahr insgesamt an die Nordlicht Versicherung, wenn ich Hausrat (neuer "
              "Beitrag), Kfz 2027 und Privathaftpflicht zusammenrechne?",
     "muss": [r"531[.,]10"], "quelle": ["Nordlicht"]},
    {"id": "s7a", "stufe": "einfach", "frage": "Was hat die Reparatur des Heizkörperventils im Bad gekostet?",
     "muss": [r"487[.,]90"], "quelle": ["Heizkoerperventil"]},
    {"id": "s7b", "stufe": "schwer", "frage": "Und wie viel davon war die Arbeitszeit des Monteurs?",
     "folge_auf": "s7a", "muss": [r"280([.,]00)?"], "quelle": ["Heizkoerperventil"]},
]

# Fragen zum Programm (Antwort aus dem Handbuch, eigener Weg: HandbuchController)
HANDBUCH_FRAGEN = [
    {"id": "h1", "stufe": "handbuch", "frage": "Wie lege ich zwei PDFs zu einer zusammen?",
     "muss": [r"(?i)zieh\w* [^.]{0,60}auf"]},
    {"id": "h2", "stufe": "handbuch", "frage": "Wie sichere ich meine Einstellungen und Lerndaten?",
     "muss": [r"(?i)extras", r"(?i)(zip|sicher)"]},
]


def erzeugen(zielordner: Path) -> list[tuple[dict, Path]]:
    """Schreibt das Archiv als PDFs in Unterordner von ``zielordner``."""
    import fitz  # PyMuPDF

    ergebnis = []
    for dok in ARCHIV:
        ordner = zielordner / dok["ordner"]
        ordner.mkdir(parents=True, exist_ok=True)
        doc = fitz.open()
        seite = doc.new_page(width=595, height=842)
        rest = seite.insert_textbox(fitz.Rect(56, 56, 545, 800), dok["text"], fontsize=9.5, fontname="cour",
                                    lineheight=1.25)
        if rest < 0:
            raise RuntimeError(f"Text passt nicht auf die Seite: {dok['datei']}")
        ziel = ordner / dok["datei"]
        doc.save(ziel)
        doc.close()
        ergebnis.append((dok, ziel))
    return ergebnis
