"""Stichwortsuche (BM25) als Ergänzung zur Bedeutungssuche.

Findet Abschnitte, in denen die Wörter der Frage tatsächlich vorkommen; seltene Wörter zählen mehr.
"""
import math
import re
from collections import Counter

K1, B = 1.5, 0.75   # übliche Standardwerte

STOP = set("""aber als am an auch auf aus bei bin bis da dann darf das dass dein dem den der des die dies diese dieser doch du ein eine
einem einen einer eines er es etwas für gibt hab habe haben hat ich ihr im in ist ja kann kein keine können man mein meine meinem
meinen meiner mich mir mit muss müssen nach nicht noch nun ob oder ohne sein sich sie sind so soll um und uns unter vom von vor war
was weil welche welchem welchen welcher welches wenn wer werden wie wieder wird wo zu zum zur viel viele""".split())


def stem(word: str) -> str:
    """Sehr einfache Grundform: häufige Endungen abschneiden ('Gebühren' -> 'gebühr')."""
    for ending in ("en", "er", "es", "em", "e", "n", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 4:
            return word[:-len(ending)]
    return word


def tokens(text: str) -> list[str]:
    out = []
    for w in re.findall(r"\d+(?:[.,]\d+)*|[a-zäöüß]+(?:-[a-zäöüß]+)*", text.lower()):
        # 'Ausbilder-Eignungsprüfung' auch als 'ausbildereignungsprüfung' finden
        parts = [w.replace("-", "")] + (w.split("-") if "-" in w else [])
        out += [stem(p) for p in parts if p and p not in STOP]
    return out


class BM25:
    def __init__(self, ids: list[str], texts: list[str]):
        self.ids = ids
        docs = [Counter(tokens(t)) for t in texts]
        self.length = [sum(d.values()) for d in docs]
        self.mean = sum(self.length) / len(docs)
        self.index = {}
        for i, d in enumerate(docs):
            for t, n in d.items():
                self.index.setdefault(t, []).append((i, n))

    def rank(self, query: str, n: int) -> list[str]:
        scores = Counter()
        for t in set(tokens(query)):
            found = self.index.get(t, [])
            idf = math.log(1 + (len(self.ids) - len(found) + 0.5) / (len(found) + 0.5))
            for i, f in found:
                scores[i] += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * self.length[i] / self.mean))
        return [self.ids[i] for i, _ in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:n]]
