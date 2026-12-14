# Auswertung des Textbestands

Erzeugt mit `python pipeline.py report`. Alle Zahlen stammen aus `data/`.

## Von den Rohdaten zum Datensatz

| Schritt | Was passiert | Davor | Danach |
|---|---|---|---|
| Auswählen | Thema prüfen, gleiche Seiten unter mehreren Adressen zusammenfassen | 422 Kandidaten | 115 Dokumente |
| Einlesen | Text aus HTML und PDF holen | 115 Dateien (84 HTML, 31 PDF mit 116 Seiten) | 766.448 Zeichen |
| Bereinigen | Seitenrahmen, Kopf-/Fußzeilen, Füllzeichen, Personenkontakte entfernen; Tabellen und Lesereihenfolge reparieren | 766.448 Zeichen | 529.268 Zeichen (-31%) |
| Zuschneiden | An Überschriften und Paragrafen trennen, rund 1000 Zeichen; kurze Abschnitte verbinden | 115 Dokumente | 889 Abschnitte |
| Doppeltes entfernen | Gleiche oder fast gleiche Abschnitte | 889 Abschnitte | 875 Abschnitte |

## Bei der Auswahl verworfen

| Grund | Kandidaten |
|---|---|
| Profil eines einzelnen Berufs, außerhalb des Umfangs | 141 |
| Vergütung einer einzelnen Branche, außerhalb des Umfangs | 59 |
| Weiterbildung, außerhalb des Umfangs | 49 |
| Fachkräfteberatung, nicht Ausbildung | 18 |
| nicht mehr abrufbar (404) | 11 |
| Werbung/Projektbericht | 8 |
| Werbung/Aktion | 4 |
| Weiterbildungsstipendium/Förderung | 2 |
| Prüferwerbung | 2 |
| Online-Formular ohne Fachinhalt | 1 |
| Sammelseite, wiederholt die Einzelseiten | 1 |

Danach von Hand geprüft: Begründungen stehen oben in `sources.yaml`.

## Beim Bereinigen verworfen

| Grund | Teile | Zeichen | Beispiel |
|---|---|---|---|
| Seitenrahmen außerhalb des Artikels (Menü, Cookie-Hinweis, Kontakt, Fußzeile) | 84 | 158.704 | Ausbildungsbetrieb werden! - Oldenburgische IHK Zum Hauptinhalt spring |
| Gender-Hinweis | 170 | 20.011 | * Für eine bessere Lesbarkeit verwenden wir meist die männliche Form.  |
| Gebührentarif ab Teil E: kein Bezug zur Ausbildung | 1 | 19.428 | ## E. Schulung und Prüfung von Gefahrgutfahrern #### 1. Verfahren auf  |
| Sprungmarken | 65 | 15.278 | Wie wird man Ausbildungsbetrieb? Wer darf ausbilden? Terminvereinbarun |
| Zeile ohne Information | 423 | 11.187 | zurück |
| Kopf-/Fußzeile | 186 | 7.519 | 1 |
| Füllpunkte und Dateigrößen-Angaben | 29 | 3.041 |  (nicht barrierefrei, PDF-Datei · 272 KB) |
| Inhaltsverzeichnis | 18 | 1.966 | Psychische Versorgung & Krisenhilfe .................................. |
| Rubrikzeile | 85 | 1.375 | Ausbildung |
| Teilen/Drucken-Leiste | 83 | 1.154 | teilen drucken |
| Bildunterschrift | 11 | 617 | IHK Ausbildungsbotschafter an der Oberschule Edewecht |
| Online-Rechner | 1 | 617 | Die angestrebte Wochenarbeitszeit darf nie weniger als 50 % der regulä |
| Kontaktdaten einzelner Personen | 1 | 60 | (nicht gezeigt) |
| Buchstabenleiste | 1 | 43 | A B C D E F G H I K L M N O P R S T V W Z Ö |
| Seitenzahl | 6 | 6 | 1 |

Vollständig in `data/rejected_clean.jsonl`.

## Doppelte Abschnitte

| Grund | Abschnitte |
|---|---|
| Fast gleicher Abschnitt | 1 |
| Gleicher Abschnitt | 13 |

Vollständig in `data/rejected_chunk.jsonl`.

## Bestand je Quelle

| Quelle | Dokumente | Zeichen roh | Zeichen bereinigt | Abschnitte | Ø Zeichen je Abschnitt |
|---|---|---|---|---|---|
| aevo | 3 | 17.710 | 11.635 | 19 | 588 |
| anleitungen_faq | 5 | 48.630 | 33.912 | 65 | 450 |
| formulare | 23 | 62.375 | 46.609 | 74 | 556 |
| gebuehren | 1 | 32.465 | 16.239 | 26 | 545 |
| ratgeber | 79 | 490.807 | 313.010 | 520 | 564 |
| rechtstexte | 4 | 114.461 | 107.863 | 171 | 599 |

## Länge der Abschnitte

| Zeichen je Abschnitt | Abschnitte |
|---|---|
| bis 150 | 13 |
| 151-300 | 168 |
| 301-500 | 236 |
| 501-700 | 162 |
| 701-900 | 164 |
| über 900 | 132 |

## Aktualität

| Stand laut Dokument | Dokumente |
|---|---|
| 2021 | 1 |
| 2022 | 1 |
| 2023 | 1 |
| 2025 | 8 |
| 2026 | 5 |
| kein Stand im Dokument | 99 |

## Häufigste Begriffe

bbig (265), prüfung (256), ausbildung (244), auszubildenden (232), auszubildende (208), online (147), abschlussprüfung (142), antrag (139), ausbildungsbetrieb (107), ausbildungszeit (101), ausbilder (96), betrieb (96), oldenburgischen (93), unternehmen (92), zulassung (86), portal (84), bitte (80), hinweis (80), prüfungsausschuss (78), dies (76)
