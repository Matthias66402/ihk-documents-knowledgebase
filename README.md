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
python -m eval.run_eval --llm   # messen: Rohtext, aufbereitet, mit Stichwortsuche
pytest                          # Aufbereitung prüfen (nach prepare)
```

Geladene Originale bleiben liegen; `python pipeline.py ingest --refresh` lädt sie neu.

Die Messung hält 5 API-Anfragen pro Minute ein und dauert beim ersten Mal rund 30 Minuten. Fertige Antworten werden gespeichert, ein Abbruch kostet also nichts. Ohne `--llm` misst sie nur die Suche, in Sekunden.

Die Stichwortsuche (`src/keyword.py`) ist standardmäßig aus, weil sie in der Messung schlechter abschnitt; einschalten mit `answer(frage, hybrid=True)`.

Die Originale der IHK und alle Volltexte liegen nicht im Repository (fremde Inhalte, teils mit Kontaktdaten). `prepare` lädt und erzeugt sie neu; ändert die IHK ihre Seiten, können die Zahlen abweichen. Herkunft, Abrufzeit und Prüfsumme jeder Datei stehen in `data/raw/manifest.jsonl`.

## Fragen stellen

Nach `prepare` und `embed`:

```powershell
python ask.py "Wie lange dauert die Probezeit?"   # eine Frage
python ask.py                                     # Eingabemodus, Ende mit leerer Eingabe
```

Ausgegeben werden die Antwort und die darin belegten Quellen. Findet der Assistent nichts Passendes, verweist er an die Ausbildungsberatung. Jede Frage steht für sich, es gibt keinen Gesprächsverlauf. Jede Frage geht an OpenAI und verursacht geringe Kosten.

## Einstieg für eine Oberfläche

Eine Oberfläche braucht nur die Funktion `answer(frage)` aus `src/rag.py`; `ask.py` zeigt die Verwendung. Voraussetzung sind ein eigener OpenAI-Schlüssel in `.env` und je ein Lauf von `prepare` und `embed`.

```python
from src.rag import answer

r = answer("Wie lange dauert die Probezeit?")
print(r["answer"])
for i, h in enumerate(r["used"], 1):
    print(f"[{i}]", h["title"], h["url"])
```

| Feld | Inhalt |
|---|---|
| `answer` | Antworttext mit Belegnummern wie `[3]`, oder der Verweis an die Ausbildungsberatung |
| `status` | `beantwortet`, `gepasst` (Auszüge gefunden, aber keine Antwort darin) oder `kein_treffer` (nichts ähnlich genug) |
| `used` | Auszüge, die das Sprachmodell bekam, in der Reihenfolge der Belegnummern, u. a. mit `title`, `heading`, `url`, `text`, `version`, `similarity` |
| `tokens` | Verbrauch des Sprachmodells, 0 bei `kein_treffer` |

- Quellen nur bei `beantwortet` anzeigen: `used` ist auch bei `gepasst` gefüllt. `cited_sources()` in `ask.py` wählt die im Text belegten aus.
- Fehler abfangen: `NotFoundError` (chromadb), wenn der Vector Store fehlt, und `OpenAIError` (openai) bei Schlüssel- oder Verbindungsproblemen.

## Was wo liegt

| Pfad | Inhalt |
|---|---|
| `ask.py` | Fragen über die Kommandozeile |
| `sources.yaml` | Quellenliste mit Begründung, was fehlt |
| `data/raw/` | Originale und Herkunft (`manifest.jsonl`) |
| `data/clean/`, `data/chunks.jsonl` | bereinigte Texte, Abschnitte |
| `data/rejected_*.jsonl` | alles Verworfene mit Grund |
| `docs/auswertung.md` | Zahlen je Schritt, automatisch erzeugt |
| `docs/kapitel-aufbereitung.md` | Entwurf des Berichtskapitels |
| `eval/` | Fragen (`questions.csv`, `questions_test.csv`), aktuelle Ergebnisse, frühere Läufe (`*_v1`, `*_v2`) |
