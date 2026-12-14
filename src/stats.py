"""Einfache Auswertung des Textbestands -> docs/auswertung.md (python pipeline.py report)."""
import json
import re
from collections import Counter

import pandas as pd

from .config import (CANDIDATES, CHUNK_MAX_CHARS, CHUNKS, CLEAN_MANIFEST, REJECTED_CHUNK, REJECTED_CLEAN, ROOT, STEPS,
                     read_jsonl)

STOPWORDS = set("""der die das und oder in im an am auf aus bei mit von vom zu zum zur für ist sind wird werden wurde kann können
muss müssen soll sollen nicht nur auch als wie wenn dann dass ein eine einer eines einem einen es sie er wir ihr ihre ihren ihrem
ihnen sich so bis über unter nach vor durch diese dieser dieses diesem diesen hier dort noch bereits sowie des den dem aber da mehr
kein keine alle allen jeder jede jedes haben hat sein seine seiner was wer wo welche welcher um ab pro sowie gemäß abs bzw satz
sofern ohne ihnen uns unsere unserer ihres gilt beim einem deren ggf ihrer sind beispiel www https de""".split())


def de(n) -> str:
    return f"{int(n):,}".replace(",", ".")


def table(df: pd.DataFrame) -> str:
    rows = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * len(df.columns)]
    return "\n".join(rows + ["| " + " | ".join(de(v) if isinstance(v, (int, float)) else str(v).replace("|", "/") for v in r) + " |"
                             for r in df.itertuples(index=False)])


def report() -> None:
    st = json.loads(STEPS.read_text(encoding="utf-8"))
    cand = pd.read_csv(CANDIDATES, sep=";", encoding="utf-8-sig")
    docs, ch = pd.DataFrame(read_jsonl(CLEAN_MANIFEST)), pd.DataFrame(read_jsonl(CHUNKS))
    rc, rk = pd.DataFrame(read_jsonl(REJECTED_CLEAN)), pd.DataFrame(read_jsonl(REJECTED_CHUNK))
    e, b, z, d = st["einlesen"], st["bereinigen"], st["zuschneiden"], st["doppeltes"]

    steps = pd.DataFrame([
        ["Auswählen", "Thema prüfen, gleiche Seiten unter mehreren Adressen zusammenfassen", f"{len(cand)} Kandidaten", f"{e['dokumente']} Dokumente"],
        ["Einlesen", "Text aus HTML und PDF holen", f"{e['dokumente']} Dateien ({(docs.format == 'html').sum()} HTML, {(docs.format == 'pdf').sum()} PDF mit {e['pdf_seiten']} Seiten)", f"{de(e['zeichen'])} Zeichen"],
        ["Bereinigen", "Seitenrahmen, Kopf-/Fußzeilen, Füllzeichen, Personenkontakte entfernen; Tabellen und Lesereihenfolge reparieren", f"{de(b['zeichen_davor'])} Zeichen", f"{de(b['zeichen_danach'])} Zeichen (-{1 - b['zeichen_danach'] / b['zeichen_davor']:.0%})"],
        ["Zuschneiden", f"An Überschriften und Paragrafen trennen, rund {CHUNK_MAX_CHARS} Zeichen; kurze Abschnitte verbinden", f"{de(z['dokumente'])} Dokumente", f"{de(z['abschnitte'])} Abschnitte"],
        ["Doppeltes entfernen", "Gleiche oder fast gleiche Abschnitte", f"{de(d['davor'])} Abschnitte", f"{de(d['danach'])} Abschnitte"],
    ], columns=["Schritt", "Was passiert", "Davor", "Danach"])

    rc["grund"] = rc.reason.str.replace(r"\s*\((wie|wiederholt|auf fast|zurück|ohne).*$", "", regex=True)
    reasons = rc.groupby("grund").agg(Teile=("chars", "size"), Zeichen=("chars", "sum")).sort_values("Zeichen", ascending=False).reset_index().rename(columns={"grund": "Grund"})
    reasons["Beispiel"] = ["(nicht gezeigt)" if "Personen" in g else re.sub(r"\s+", " ", rc[rc.grund == g].text.iloc[0])[:70]
                           for g in reasons.Grund]
    dup = rk.assign(Grund=rk.reason.str.replace(r" \(wie.*", "", regex=True)).groupby("Grund").size().reset_index(name="Abschnitte")

    by_src = docs.groupby("source").agg(Dokumente=("doc_id", "size"), roh=("raw_chars", "sum"), bereinigt=("clean_chars", "sum")).join(
        ch.groupby("source").agg(Abschnitte=("id", "size"), mittel=("chars", "mean")).round(0)).reset_index()
    by_src.columns = ["Quelle", "Dokumente", "Zeichen roh", "Zeichen bereinigt", "Abschnitte", "Ø Zeichen je Abschnitt"]

    bins = pd.cut(ch.chars, [0, 150, 300, 500, 700, 900, 10_000], labels=["bis 150", "151-300", "301-500", "501-700", "701-900", "über 900"])
    lengths = bins.value_counts().sort_index().reset_index()
    lengths.columns = ["Zeichen je Abschnitt", "Abschnitte"]
    words = Counter(w for t in ch.text for w in re.findall(r"[a-zäöüß]{4,}", t.lower()) if w not in STOPWORDS).most_common(20)
    years = docs.version.str.extract(r"(\d{4})$")[0].fillna("kein Stand im Dokument").value_counts().sort_index().reset_index()
    years.columns = ["Stand laut Dokument", "Dokumente"]
    no = cand[cand.vorschlag == "nein"].grund.str.replace(r"^nicht abrufbar.*", "nicht mehr abrufbar (404)", regex=True).value_counts().reset_index()
    no.columns = ["Grund", "Kandidaten"]

    md = f"""# Auswertung des Textbestands

Erzeugt mit `python pipeline.py report`. Alle Zahlen stammen aus `data/`.

## Von den Rohdaten zum Datensatz

{table(steps)}

## Bei der Auswahl verworfen

{table(no)}

Danach von Hand geprüft: Begründungen stehen oben in `sources.yaml`.

## Beim Bereinigen verworfen

{table(reasons)}

Vollständig in `data/rejected_clean.jsonl`.

## Doppelte Abschnitte

{table(dup)}

Vollständig in `data/rejected_chunk.jsonl`.

## Bestand je Quelle

{table(by_src)}

## Länge der Abschnitte

{table(lengths)}

## Aktualität

{table(years)}

## Häufigste Begriffe

{", ".join(f"{w} ({n})" for w, n in words)}
"""
    out = ROOT / "docs" / "auswertung.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"Bericht geschrieben: {out}")
