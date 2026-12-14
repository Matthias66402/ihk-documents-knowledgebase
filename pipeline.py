"""Aufbereitung von der Quelle bis zum Vector Store.

    python pipeline.py ingest [--refresh]   Originale laden (vorhandene bleiben liegen)
    python pipeline.py clean|chunk|report   einzelne Schritte
    python pipeline.py prepare              ingest + clean + chunk + report, ohne API-Kosten
    python pipeline.py embed                Embeddings berechnen und in ChromaDB speichern
"""
import argparse


def main():
    p = argparse.ArgumentParser()
    p.add_argument("step", choices=["ingest", "clean", "chunk", "report", "prepare", "embed"])
    p.add_argument("--refresh", action="store_true", help="vorhandene Originale neu laden")
    args = p.parse_args()
    steps = ["ingest", "clean", "chunk", "report"] if args.step == "prepare" else [args.step]
    for s in steps:
        print(f"== {s} ==")
        if s == "ingest":
            from src import ingest
            ingest.run(refresh=args.refresh)
        elif s == "clean":
            from src import clean
            clean.run()
        elif s == "chunk":
            from src import chunk
            chunk.run()
        elif s == "report":
            from src import stats
            stats.report()
        else:
            from src import embed
            embed.run()


if __name__ == "__main__":
    main()
