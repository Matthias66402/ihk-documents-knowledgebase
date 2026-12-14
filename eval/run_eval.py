"""Messung: drei Varianten mit denselben Fragen.

    python -m eval.run_eval          nur Suche (kostet nur die Frage-Embeddings)
    python -m eval.run_eval --llm    zusätzlich Antworten erzeugen (gedrosselt, unterbrechbar)

roh          Rohtext in festen Stücken, Bedeutungssuche
aufbereitet  aufbereiteter Bestand, Bedeutungssuche
hybrid       aufbereiteter Bestand, Bedeutungs- und Stichwortsuche

questions.csv       erste 25 Fragen; danach wurde einmal korrigiert, also kein unabhängiger Test mehr
questions_test.csv  25 neue Fragen, festgelegt bevor die Stichwortsuche gebaut wurde
Spalten: erwartete_quelle = Dokumentnummer(n), stichwort = muss in der Antwort stehen; Alternativen mit '|'.
"""
import argparse
import json
import time
from pathlib import Path

import pandas as pd

from openai import RateLimitError

from src.config import BASELINE_COLLECTION, CHAT_MODEL, COLLECTION, DATA, MIN_SIMILARITY, TOP_K, read_jsonl, write_jsonl
from src.embed import embed_texts
from src.rag import answer, search

HERE = Path(__file__).parent
SECONDS_PER_CALL = 12.5                      # der API-Zugang erlaubt 5 Anfragen pro Minute
ANSWERS = DATA / "eval_answers.jsonl"        # schon erzeugte Antworten, damit ein Abbruch nichts kostet
VARIANTS = {"roh": (BASELINE_COLLECTION, False), "aufbereitet": (COLLECTION, False), "hybrid": (COLLECTION, True)}
SETS = {"erste Fragen": "questions.csv", "neue Fragen": "questions_test.csv"}


def has(words: str, text: str) -> bool:
    return any(w.lower() in text.lower() for w in words.split("|") if w)


def cached_answer(question: str, collection: str, hybrid: bool, used: list[str]) -> dict:
    """Gleiche Frage mit gleichen Auszügen nur einmal an das Sprachmodell schicken."""
    key = json.dumps([CHAT_MODEL, collection, question, used], ensure_ascii=False)
    rows = read_jsonl(ANSWERS)
    for r in rows:
        if r["key"] == key:
            return r
    while True:
        try:
            a = answer(question, collection=collection, hybrid=hybrid)
            break
        except RateLimitError as e:
            if "per day" in str(e):
                raise
            time.sleep(SECONDS_PER_CALL)
    if a["tokens"]:
        time.sleep(SECONDS_PER_CALL)
    row = {"key": key, **{k: a[k] for k in ("status", "answer", "tokens")}}
    write_jsonl(ANSWERS, rows + [row])
    print(".", end="", flush=True)
    return row


def evaluate(q, label: str, variant: str, llm: bool) -> dict:
    collection, hybrid = VARIANTS[variant]
    hits = search(q.frage, TOP_K, collection, hybrid)
    right = [has(q.erwartete_quelle, h["doc_id"]) for h in hits]
    spot = [r and has(q.stichwort, h["text"]) for r, h in zip(right, hits)]
    row = {"fragen": label, "variante": variant, "id": q.id, "frage": q.frage, "beantwortbar": q.beantwortbar,
           "rang_quelle": right.index(True) + 1 if any(right) else None, "rang_stelle": spot.index(True) + 1 if any(spot) else None}
    if llm:
        a = cached_answer(q.frage, collection, hybrid, [h["id"] for h in hits if h["similarity"] >= MIN_SIMILARITY])
        row.update(status=a["status"], tokens=a["tokens"], antwort=a["answer"],
                   richtig=(a["status"] == "beantwortet" and has(q.stichwort, a["answer"])) if q.beantwortbar == "ja"
                   else a["status"] != "beantwortet")
    return row


def main(llm: bool) -> None:
    jobs = [(q, label, v) for label, file in SETS.items()
            for q in pd.read_csv(HERE / file, sep=";", dtype=str).fillna("").itertuples() for v in VARIANTS]
    embed_texts([q.frage for q, _, _ in jobs])          # vorab und gesammelt, danach nur noch Zwischenspeicher
    for collection, hybrid in VARIANTS.values():
        search("Probelauf Ausbildung", 1, collection, hybrid)
    df = pd.DataFrame([evaluate(*j, llm) for j in jobs])
    df.to_csv(HERE / "results.csv", sep=";", index=False, encoding="utf-8-sig")
    summary = {}
    for (label, v), d in df.groupby(["fragen", "variante"], sort=False):
        yes, no = d[d.beantwortbar == "ja"], d[d.beantwortbar == "nein"]
        s = {"beantwortbar": len(yes), "nicht_beantwortbar": len(no), "quelle_top5": int(yes.rang_quelle.notna().sum()),
             "stelle_top5": int(yes.rang_stelle.notna().sum()), "stelle_platz1": int((yes.rang_stelle == 1).sum())}
        if llm:
            s.update(antwort_richtig=int(yes.richtig.sum()), abgelehnt=int(no.richtig.sum()), tokens=int(d.tokens.sum()))
        summary.setdefault(label, {})[v] = s
    (HERE / ("summary.json" if llm else "summary_search.json")).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    for label, s in summary.items():
        print(f"\n== {label} ==\n{pd.DataFrame(s).to_string()}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--llm", action="store_true")
    main(p.parse_args().llm)
