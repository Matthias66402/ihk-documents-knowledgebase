"""Schritt 4 - Embeddings (OpenAI) und Vector Store (ChromaDB als lokaler Ordner data/chroma/)."""
import hashlib
from functools import lru_cache

import chromadb
from openai import OpenAI

from .chunk import embedding_text
from .config import (BASELINE_CHUNKS, BASELINE_COLLECTION, CHROMA_DIR, CHUNKS, COLLECTION, EMBED_CACHE, EMBED_MODEL,
                     read_jsonl, save_step, write_jsonl)

BATCH = 100
META = ("doc_id", "source", "url", "title", "heading", "clause", "version", "chars")


@lru_cache(maxsize=1)
def openai_client() -> OpenAI:
    return OpenAI()  # liest OPENAI_API_KEY aus .env


@lru_cache(maxsize=1)
def chroma():
    return chromadb.PersistentClient(path=str(CHROMA_DIR))


def _key(text: str) -> str:
    return hashlib.sha256(f"{EMBED_MODEL}\n{text}".encode()).hexdigest()


@lru_cache(maxsize=1)
def _cache() -> dict:
    return {r["key"]: r["vec"] for r in read_jsonl(EMBED_CACHE)}


def embed_texts(texts: list[str]) -> tuple[list[list[float]], int]:
    """Embeddings holen; schon berechnete kommen aus dem Zwischenspeicher. Gibt auch die neuen Tokens zurück."""
    cache, tokens = _cache(), 0
    missing = [t for t in dict.fromkeys(texts) if _key(t) not in cache]
    for i in range(0, len(missing), BATCH):
        batch = missing[i:i + BATCH]
        resp = openai_client().embeddings.create(model=EMBED_MODEL, input=batch)
        tokens += resp.usage.total_tokens
        cache.update({_key(t): d.embedding for t, d in zip(batch, resp.data)})
    if missing:
        write_jsonl(EMBED_CACHE, [{"key": k, "vec": v} for k, v in cache.items()])
    return [cache[_key(t)] for t in texts], tokens


def build(name: str, chunks: list[dict]) -> int:
    vectors, tokens = embed_texts([embedding_text(c) for c in chunks])
    if name in [c.name for c in chroma().list_collections()]:
        chroma().delete_collection(name)
    col = chroma().create_collection(name, metadata={"hnsw:space": "cosine"})
    for i in range(0, len(chunks), 500):
        part = chunks[i:i + 500]
        col.add(ids=[c["id"] for c in part], embeddings=vectors[i:i + 500], documents=[c["text"] for c in part],
                metadatas=[{k: c[k] for k in META} for c in part])
    print(f"{name}: {col.count()} Abschnitte gespeichert, {tokens} Tokens neu berechnet ({EMBED_MODEL})")
    return col.count()


def run() -> None:
    n = build(COLLECTION, read_jsonl(CHUNKS))
    build(BASELINE_COLLECTION, read_jsonl(BASELINE_CHUNKS))   # nur für den Vergleich in eval/
    save_step("einbetten", abschnitte=n, modell=EMBED_MODEL)
