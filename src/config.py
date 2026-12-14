"""Zentrale Konfiguration: Pfade, Modelle, Schwellenwerte."""
import json
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA = ROOT / "data"
RAW = DATA / "raw"
RAW_MANIFEST = RAW / "manifest.jsonl"
CANDIDATES = DATA / "candidates.csv"

BASE_URL = "https://www.ihk.de"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; Lernprojekt-RAG/1.0)"}
DELAY_SECONDS = 1.0  # höflich zum Server


def load_sources() -> dict:
    with open(ROOT / "sources.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- Aufbereitung
CLEAN = DATA / "clean"
CLEAN_MANIFEST = CLEAN / "manifest.jsonl"
REJECTED_CLEAN = DATA / "rejected_clean.jsonl"   # alles Verworfene mit Grund, je Schritt eine Datei:
REJECTED_CHUNK = DATA / "rejected_chunk.jsonl"   # so verdoppelt ein zweiter Lauf nichts
CHUNKS = DATA / "chunks.jsonl"
BASELINE_CHUNKS = DATA / "chunks_baseline.jsonl"  # Rohtext in festen Stücken, nur zum Vergleich
STEPS = DATA / "steps.json"                       # Davor/Danach je Schritt

CHUNK_MAX_CHARS = 1000
CHUNK_MIN_CHARS = 150   # kürzere Abschnitte werden mit dem Nachbarn zusammengelegt
NEAR_DUPLICATE = 0.9    # Jaccard-Ähnlichkeit auf Folgen von 5 Wörtern
# Bei fast gleichen Abschnitten bleibt die verbindlichere Quelle
SOURCE_RANK = ["rechtstexte", "gebuehren", "aevo", "ratgeber", "anleitungen_faq", "formulare"]

EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")
TOP_K = int(os.getenv("TOP_K", "5"))
MIN_SIMILARITY = float(os.getenv("MIN_SIMILARITY", "0.45"))
CHROMA_DIR = DATA / "chroma"
EMBED_CACHE = DATA / "embed_cache.jsonl"
COLLECTION = "ihk_ausbildung"
BASELINE_COLLECTION = "ihk_rohtext"


def save_step(name: str, **values) -> None:
    steps = json.loads(STEPS.read_text(encoding="utf-8")) if STEPS.exists() else {}
    steps[name] = values
    STEPS.write_text(json.dumps(steps, ensure_ascii=False, indent=2), encoding="utf-8")
