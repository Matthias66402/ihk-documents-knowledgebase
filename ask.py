"""Fragen an den RAG-Assistenten stellen.

    python ask.py "Wie lange dauert die Probezeit?"   eine Frage
    python ask.py                                     Eingabemodus, Ende mit leerer Eingabe
"""
import argparse
import re
import sys

from chromadb.errors import NotFoundError
from openai import OpenAIError

from src.rag import answer


def cited_sources(result: dict) -> list[tuple[int, dict]]:
    """Nur die im Text belegten Auszüge, mit ihrer Nummer; nennt der Text keine, dann alle."""
    numbers = {int(n) for group in re.findall(r"\[([\d,\s]+)\]", result["answer"]) for n in re.findall(r"\d+", group)}
    sources = list(enumerate(result["used"], 1))
    return [(i, h) for i, h in sources if i in numbers] or sources


def ask(question: str) -> bool:
    try:
        result = answer(question)
    except NotFoundError:
        print("Der Vector Store fehlt. Bitte zuerst ausführen: python pipeline.py prepare, dann python pipeline.py embed",
              file=sys.stderr)
        return False
    except OpenAIError as e:
        print(f"Anfrage an OpenAI fehlgeschlagen (Schlüssel in .env und Verbindung prüfen): {e}", file=sys.stderr)
        return False
    print(f"\n{result['answer']}")
    if result["status"] == "beantwortet":
        print("\nQuellen:")
        for i, h in cited_sources(result):
            print(f"[{i}] {h['title']}" + (f" > {h['heading']}" if h["heading"] else "") + f"\n    {h['url']}")
    return True


def main() -> int:
    p = argparse.ArgumentParser(description="Fragen zur Ausbildung bei der Oldenburgischen IHK")
    p.add_argument("frage", nargs="*", help="ohne Frage startet der Eingabemodus")
    question = " ".join(p.parse_args().frage).strip()
    sys.stdout.reconfigure(errors="replace")   # umgeleitete Ausgabe bricht sonst an seltenen Zeichen ab
    if question:
        return 0 if ask(question) else 1
    print("Frage eingeben, Ende mit leerer Eingabe. Jede Frage steht für sich, es gibt keinen Gesprächsverlauf.")
    while True:
        try:
            question = input("\nFrage: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not question:
            return 0
        ask(question)


if __name__ == "__main__":
    sys.exit(main())
