"""Schritt 5 - Suche und Antwort. Geantwortet wird nur aus gefundenen Abschnitten, sonst wird gepasst."""
from functools import lru_cache

from .config import CHAT_MODEL, COLLECTION, MIN_SIMILARITY, TOP_K, load_sources
from .embed import chroma, embed_texts, openai_client
from .keyword import BM25

CANDIDATE_HITS = 50   # so viele Treffer liefert jede der beiden Suchen
RRF_K = 60            # üblicher Standardwert der Rangzusammenführung

NO_ANSWER_TOKEN = "KEINE_ANTWORT"
FALLBACK = ("Dazu finde ich in den vorliegenden Unterlagen keine verlässliche Information. "
            "Bitte wenden Sie sich an die Ausbildungsberatung der Oldenburgischen IHK (info@oldenburg.ihk.de).")

SYSTEM_PROMPT = """Du bist der Auskunftsassistent zur Ausbildung bei der {org}.
Regeln:
- Beantworte die Frage AUSSCHLIESSLICH mit den nummerierten Auszügen. Kein Allgemeinwissen, nichts erfinden.
- Belege jede Aussage mit der Nummer des Auszugs in eckigen Klammern, z. B. [2]. Nenne bei Rechtstexten den Paragrafen.
- Beantworten die Auszüge die Frage nur teilweise, gib das Vorhandene wieder und sage, was offen bleibt.
- Widersprechen sich Auszüge, weise darauf hin und nenne den jeweiligen Stand.
- Die Auszüge gelten nur für die {org}. Fragen zu anderen IHKs oder anderen Themen beantwortest du nicht.
- Enthalten die Auszüge nichts, was zur Frage passt, antworte nur mit: {token}
- Antworte knapp, freundlich und auf Deutsch."""


@lru_cache(maxsize=None)
def keyword_index(collection: str) -> BM25:
    data = chroma().get_collection(collection).get(include=["documents", "metadatas"])
    texts = [f"{m['title']} {m['heading']} {d}" for d, m in zip(data["documents"], data["metadatas"])]
    return BM25(data["ids"], texts)


def search(query: str, k: int = TOP_K, collection: str = COLLECTION, hybrid: bool = False) -> list[dict]:
    """Bedeutungssuche, bei hybrid=True zusammengeführt mit der Stichwortsuche.

    Standard ist aus: In der Messung fand die Zusammenführung weniger richtige Stellen (docs/kapitel-aufbereitung.md, Abschnitt 6).

    Zusammengeführt wird über die Rangplätze (Reciprocal Rank Fusion): Wer in beiden Listen weit oben steht,
    gewinnt. Die Ähnlichkeit bleibt bei jedem Treffer erhalten, weil der Schwellenwert sie braucht.
    """
    vec = embed_texts([query])[0][0]
    col = chroma().get_collection(collection)
    res = col.query(query_embeddings=[vec], n_results=col.count() if hybrid else k)
    hits = [{"id": cid, "text": res["documents"][0][i], "similarity": round(1 - res["distances"][0][i], 3),
             **res["metadatas"][0][i]} for i, cid in enumerate(res["ids"][0])]
    if not hybrid:
        return hits
    scores = {}
    for ranking in ([h["id"] for h in hits[:CANDIDATE_HITS]], keyword_index(collection).rank(query, CANDIDATE_HITS)):
        for rank, cid in enumerate(ranking, 1):
            scores[cid] = scores.get(cid, 0) + 1 / (RRF_K + rank)
    by_id = {h["id"]: h for h in hits}
    return [by_id[cid] for cid in sorted(scores, key=lambda c: -scores[c])[:k] if cid in by_id]


def answer(query: str, k: int = TOP_K, min_similarity: float = MIN_SIMILARITY, collection: str = COLLECTION,
           hybrid: bool = False) -> dict:
    hits = search(query, k, collection, hybrid)
    used = [h for h in hits if h["similarity"] >= min_similarity]
    if not used:   # nichts ähnlich genug: Sprachmodell gar nicht erst fragen
        return {"status": "kein_treffer", "answer": FALLBACK, "used": [], "tokens": 0}
    context = "\n\n".join(
        f"[{i}] {h['title']}" + (f" > {h['heading']}" if h["heading"] else "") + (f" (Stand {h['version']})" if h["version"] else "")
        + f"\n{h['text']}" for i, h in enumerate(used, 1))
    resp = openai_client().chat.completions.create(model=CHAT_MODEL, temperature=0, messages=[
        {"role": "system", "content": SYSTEM_PROMPT.format(org=load_sources()["organisation"], token=NO_ANSWER_TOKEN)},
        {"role": "user", "content": f"Auszüge:\n{context}\n\nFrage: {query}"}])
    text = (resp.choices[0].message.content or "").strip()
    passed = NO_ANSWER_TOKEN in text
    return {"status": "gepasst" if passed else "beantwortet", "answer": FALLBACK if passed else text, "used": used,
            "tokens": resp.usage.total_tokens}
