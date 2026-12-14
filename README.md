# RAG-Assistent Ausbildung, Oldenburgische IHK

Bereitet öffentliche Texte der Oldenburgischen IHK zur Ausbildung auf, speichert sie lokal in ChromaDB und beantwortet Fragen daraus mit Quellenangabe.

## Einrichten

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # OPENAI_API_KEY eintragen
```

## Ausführen

```powershell
python discover.py              # optional: Kandidaten neu suchen -> data/candidates.csv
python pipeline.py prepare      # laden, bereinigen, zuschneiden, Bericht (keine API-Kosten)
python pipeline.py embed        # Embeddings berechnen, in data/chroma/ speichern
python -m eval.run_eval --llm   # messen: Rohtext gegen aufbereiteten Bestand
pytest                          # Aufbereitung prüfen (nach prepare)
```

Geladene Originale bleiben liegen; `python pipeline.py ingest --refresh` lädt sie neu.

Die Originale der IHK und alle Volltexte liegen nicht im Repository (fremde Inhalte, teils mit Kontaktdaten). `prepare` lädt und erzeugt sie neu; ändert die IHK ihre Seiten, können die Zahlen abweichen. Herkunft, Abrufzeit und Prüfsumme jeder Datei stehen in `data/raw/manifest.jsonl`.

## Was wo liegt

| Pfad | Inhalt |
|---|---|
| `sources.yaml` | Quellenliste mit Begründung, was fehlt |
| `data/raw/` | Originale und Herkunft (`manifest.jsonl`) |
| `data/clean/`, `data/chunks.jsonl` | bereinigte Texte, Abschnitte |
| `data/rejected_*.jsonl` | alles Verworfene mit Grund |
| `docs/auswertung.md` | Zahlen je Schritt, automatisch erzeugt |
| `docs/kapitel-aufbereitung.md` | Entwurf des Berichtskapitels |
| `eval/` | Fragen, Ergebnisse, erste Fassung (`*_v1`) |
