# Aufbereitung der Daten (Entwurf)

> Entwurf vom 14.12.2026. Zahlen aus `docs/auswertung.md` und `eval/summary.json`. Bitte gegenlesen und in eigene Worte fassen.

## 1 Quellen und Auswahl

Grundlage sind öffentliche Texte der Oldenburgischen IHK zur Ausbildung. Aus der Sitemap (1.397 Einträge) und einer Sammelseite haben wir 422 Kandidaten ermittelt. 115 Dokumente sind im Bestand: 84 Webseiten und 31 PDFs.

| Gruppe | Dokumente | Warum enthalten |
|---|---|---|
| Ratgeberseiten | 79 | beantworten die häufigsten Fragen von Azubis und Betrieben |
| Rechtstexte | 4 | verbindliche Regeln, Fundstelle nach Paragraf |
| Gebührenordnung | 1 | einzige Quelle für konkrete Beträge |
| FAQ und Anleitungen | 5 | Online-Prüfungsanmeldung, Vertragserstellung, Hilfsangebote |
| Formulare | 23 | Anträge und Vertragsmuster |
| Ausbildereignung | 3 | Prüfung nach AEVO |

Nicht aufgenommen haben wir vor allem Profile einzelner Berufe (141 Kandidaten) und Vergütungen einzelner Branchen (59), weil sie den Umfang fast verdreifacht hätten. Elf Seiten waren nicht mehr abrufbar. Alle Gründe stehen in `sources.yaml` und `data/candidates.csv`.

## 2 Der Weg in Schritten

| Schritt | Was passiert | Davor | Danach |
|---|---|---|---|
| Auswählen | Thema prüfen, mehrfache Adressen zusammenfassen | 422 Kandidaten | 115 Dokumente |
| Einlesen | Text aus HTML und PDF holen | 115 Dateien | 766.448 Zeichen |
| Bereinigen | Seitenrahmen, Kopf-/Fußzeilen, Füllzeichen entfernen; Tabellen und Lesereihenfolge reparieren | 766.448 Zeichen | 529.268 Zeichen (−31 %) |
| Zuschneiden | an Überschriften und Paragrafen trennen | 115 Dokumente | 889 Abschnitte |
| Doppeltes entfernen | gleiche oder fast gleiche Abschnitte | 889 Abschnitte | 875 Abschnitte |

## 3 Was verworfen wurde und warum

- **Seitenrahmen (158.704 Zeichen):** Menü, Cookie-Hinweis und Fußzeile stehen auf allen 84 Webseiten und beantworten keine Frage.
- **Gender-Hinweis (170-mal, 20.011 Zeichen):** immer derselbe Satz.
- **Gebührentarif ab Teil E (19.428 Zeichen):** Gefahrgut, Verkehr und Versicherungsvermittler haben keinen Bezug zur Ausbildung.
- **Sprungmarken (15.278 Zeichen):** wiederholen nur die Überschriften.
- **Doppelte Abschnitte (14):** Dieselben Textbausteine stehen z. B. auf den Seiten zur Zwischen- und zur Abschlussprüfung.
- **Kontaktdaten einzelner Personen:** für die Auskunft nicht nötig.

Bewusst **nicht** gelöscht: gleich lautende Paragrafen der beiden Prüfungsordnungen. Sie gelten für verschiedene Prüfungen, und die Fundstelle muss stimmen.

## 4 Drei Beispiele

**Lesereihenfolge im FAQ-PDF.** Im PDF liegen die Textstücke ungeordnet. Wir setzen die Zeilen über ihre Position auf der Seite neu zusammen.

- Vorher: `Ausbildungsbetriebe: werden? Wo kann die Online Prüfungsanmeldung vorgenommen ausschließlich über das IHK entfällt.`
- Nachher: `Wo kann die Online Prüfungsanmeldung vorgenommen werden? Für die Anmeldung ist ein Online-Account im IHK-Online-Portal (Tibros) erforderlich!`

**Gebührentabelle.** Beim Auslesen mit `pdftotext -layout` rutschten die Beträge eine Zeile nach oben: Neben der Ausbildereignungsprüfung standen 580 statt 170 Euro. PyMuPDF liest die Reihenfolge auch ohne Nachbearbeitung richtig, verteilt eine Position aber auf mehrere Zeilen. Wir schreiben jeden Betrag mit seinem Oberpunkt in eine Zeile:
`Pädagogische Qualifikation - 9.1 Ausbildereignungsprüfung nach Ausbildereignungsverordnung: 170,00 €`

**Stand eines Dokuments.** Der Dateiname der Gebührenordnung nennt den 20.11.2018, der Inhalt ist die Fassung vom 15.09.2026. Wir lesen den Stand deshalb aus dem Text.

## 5 Erste Messung

25 Fragen, vor der ersten Suche aus den Originalen formuliert: 20 beantwortbar, 5 nicht. Verglichen wird der aufbereitete Bestand mit dem Rohtext, der stur alle 1.000 Zeichen geschnitten ist. Modelle: `text-embedding-3-small` und `gpt-4o-mini`, 5 Treffer je Frage.

| Messgröße | Ziel (Vorschlag) | Rohtext | Aufbereitet |
|---|---|---|---|
| Richtige Quelle unter den ersten 5 | ≥ 80 % | 20 von 20 | 20 von 20 |
| Richtige Textstelle unter den ersten 5 | – | 19 von 20 | 19 von 20 |
| Richtige Textstelle auf Platz 1 | – | 15 von 20 | 13 von 20 |
| Antwort korrekt | – | 18 von 20 | 18 von 20 |
| Nicht beantwortbare Fragen abgelehnt | ≥ 80 % | 5 von 5 | 5 von 5 |
| Verbrauchte Tokens für 25 Fragen | – | 36.315 | 27.061 (−25 %) |

**Die vorgeschlagenen Ziele sind erreicht, aber die Aufbereitung macht die Antworten in dieser Messung nicht besser.** Belegt sind ein Viertel weniger Tokens sowie eindeutige Fundstellen mit Titel, Paragraf und Stand. Mögliche Gründe:

- Die Fragen sind einfach und oft nah am Wortlaut der Seiten.
- Bei 20 Fragen sind Unterschiede von ein oder zwei Fragen Zufall. Der unveränderte Rohtext kam in zwei Läufen auf 17 und 18 richtige Antworten.

**Verlauf:** Im ersten Lauf kam der aufbereitete Bestand auf 17 von 20 (`eval/summary_v1.json`). Dabei fiel auf, dass Gebühren unter falschen Überschriften standen. Nach der Korrektur waren es 18. Weil wir die Ergebnisse vorher kannten, sind die 25 Fragen dafür kein unabhängiger Test mehr.

**Fehlfälle im aufbereiteten Bestand:**

- *Was kostet die Ausbildereignungsprüfung?* Die Stelle mit 170 Euro ist nicht unter den ersten 5, stattdessen kommen Seiten über Lehrgangspreise. Im ersten Lauf lag sie auf Platz 5.
- *Wie viele Urlaubstage hat ein 17-jähriger Azubi mindestens?* Erwartet waren 25 Werktage, geantwortet wurden 27. Maßgeblich ist das Alter zu Jahresbeginn; die Frage ist deshalb selbst nicht ganz eindeutig.

## 6 Zweite Messung: neue Fragen und Stichwortsuche

**Anlass.** Die 170-Euro-Stelle fehlte unter den ersten 5 Treffern. Unsere Vermutung: Eine zusätzliche Stichwortsuche (BM25) findet solche Fachwörter besser. Wir führen ihre Rangliste mit der Bedeutungssuche zusammen (Reciprocal Rank Fusion, übliche Standardwerte, nichts nachjustiert).

**Neue Fragen.** Weil die ersten 25 Fragen kein unabhängiger Test mehr sind, haben wir vor dem Bau der Stichwortsuche 25 weitere festgelegt (20 beantwortbar, 5 nicht), bewusst in Alltagssprache.

| Neue Fragen | Rohtext | Aufbereitet | Aufbereitet + Stichwortsuche |
|---|---|---|---|
| Richtige Quelle unter den ersten 5 | 20 von 20 | 20 von 20 | 18 von 20 |
| Richtige Textstelle unter den ersten 5 | 19 von 20 | **20 von 20** | 15 von 20 |
| Richtige Textstelle auf Platz 1 | 12 von 20 | **15 von 20** | 11 von 20 |
| Antwort korrekt (Stichwortprüfung) | 16 von 20 | **18 von 20** | 15 von 20 |
| Antwort korrekt (gelesen, siehe Grenzen) | 15 von 20 | **17 von 20** | 13 von 20 |
| Nicht beantwortbare Fragen abgelehnt | 5 von 5 | 5 von 5 | 5 von 5 |
| Verbrauchte Tokens für 25 Fragen | 38.433 | 28.800 (−25 %) | 26.735 |

Auch bei den ersten Fragen schneidet die Stichwortsuche schlechter ab: 15 statt 18 von 20 Antworten korrekt.

**Die Vermutung war falsch: Die Stichwortsuche verschlechtert die Ergebnisse.** Wir lassen sie ausgeschaltet.

- Azubis fragen mit anderen Wörtern als die IHK. Auf „Mein Ausbildungsbetrieb ist pleite“ antwortet die Seite zur *Insolvenz*. Die Bedeutungssuche findet sie auf Platz 2, die Stichwortsuche erst auf Platz 94, zusammen landet sie auf Platz 8.
- Häufige Wörter wie „Prüfung“ oder „Betrieb“ ziehen unpassende Abschnitte nach vorn.
- Auch der Anlass bleibt ungelöst: Die 170-Euro-Stelle rutscht von Platz 7 auf Platz 9.

**Die Aufbereitung liegt bei den neuen Fragen vorn,** mit zwei richtigen Antworten mehr als der Rohtext. Bei 20 Fragen und einem Lauf ist das ein Hinweis, kein Beweis. Ein Fall zeigt den Nutzen direkt: Für die Zwischenprüfung mit praktischer Prüfung nennt der Rohtext 175 Euro, der aufbereitete Bestand richtig 150 Euro.

**Fehlfälle im aufbereiteten Bestand:**

- *Was verdient man während einer Einstiegsqualifizierung?* und *Muss ich mich bei der Prüfung ausweisen?* Die richtige Stelle steht auf Platz 1, das Sprachmodell lehnt trotzdem ab. Hier liegt der Fehler nicht an der Suche.
- *Wie viele Mitglieder hat ein Prüfungsausschuss?* „Drei“ stimmt als Regel. Die Antwort ergänzt aber, es gebe derzeit keine größeren Ausschüsse. Das gilt nur für Fortbildungsprüfungen; bei Abschlussprüfungen haben vier Ausschüsse fünf Mitglieder.

## 7 Grenzen

- Der Schwellenwert allein trennt nicht: Die Frage nach der IHK Bremen erreicht 0,71, eine beantwortbare Frage nur 0,56. Vier der fünf Ablehnungen leistet das Sprachmodell, nicht die Suche.
- Ob eine Antwort korrekt ist, prüft das Programm über Stichwörter. Das ersetzt kein Lesen der Antworten: Bei den neuen Fragen zählte es vier Antworten als richtig, die es nicht sind. Aus dem Rohtext hieß es z. B., ChatGPT sei in der Projektarbeit nicht zulässig; erlaubt ist es als gekennzeichnetes Hilfsmittel.
- Alle 50 Fragen hat der KI-Assistent Claude aus den Texten formuliert, nicht Azubis. Er hat auch die Antworten auf die neuen Fragen gelesen und bewertet. **Vor der Abgabe selbst nachprüfen** (`eval/results.csv`). Auch die neuen Fragen sind nach dieser Auswertung kein unabhängiger Test mehr.
- Die Antworten stammen aus je einem Lauf. Schwankungen von einer Antwort sind normal.
- 99 von 115 Dokumenten nennen keinen Stand. Das FAQ-PDF ist von April 2025 und beschreibt die Umstellung der Prüfungsanmeldung noch als Vorhaben.
- Gehaltsfragen zu einzelnen Berufen kann der Bestand nicht beantworten.

## 8 Nächste Schritte

1. Fragen von Azubis oder Ausbildern sammeln und damit unabhängig messen.
2. Anweisung an das Sprachmodell prüfen: Es lehnt Fragen ab, obwohl die richtige Stelle vorliegt.
3. Entscheiden, ob Berufsprofile und Vergütungen dazukommen.
