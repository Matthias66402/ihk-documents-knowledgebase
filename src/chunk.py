"""Schritt 3 - Zuschnitt: bereinigte Texte -> Abschnitte für die Suche, dann Doppeltes entfernen."""
import re

from .config import (BASELINE_CHUNKS, CHUNK_MAX_CHARS, CHUNK_MIN_CHARS, CHUNKS, CLEAN_MANIFEST, NEAR_DUPLICATE,
                     REJECTED_CHUNK, ROOT, SOURCE_RANK, read_jsonl, save_step, write_jsonl)


def sections(text: str) -> list[tuple[str, list[str]]]:
    """An '## ' und '### ' teilen. Die Überschrift enthält den Pfad: 'Prüfungstermine > Mündliche Prüfungen'."""
    out, h2, h3, paras = [], "", "", []

    def flush():
        if paras:
            out.append((" > ".join(x for x in (h2, h3) if x), paras.copy()))
            paras.clear()

    for ln in text.splitlines():
        if ln.startswith("### "):
            flush()
            h3 = ln[4:].strip()
        elif ln.startswith("## "):
            flush()
            h2, h3 = ln[3:].strip(), ""
        else:
            paras.append(ln)
    flush()
    return out


def split_long(para: str) -> list[str]:
    """Zu lange Absätze an Satzgrenzen teilen, notfalls an Wortgrenzen."""
    if len(para) <= CHUNK_MAX_CHARS:
        return [para]
    # kein Schnitt nach Abkürzungen und Ziffern ('Abs. 1', 'Nr. 2', '1. Januar')
    units = re.split(r"(?<![\d ][A-Za-z]\.)(?<!Abs\.)(?<!Nr\.)(?<!bzw\.)(?<!\d\.)(?<=[.!?;])\s+", para)
    units = [w for u in units for w in (re.findall(rf".{{1,{CHUNK_MAX_CHARS}}}(?:\s|$)", u) if len(u) > CHUNK_MAX_CHARS else [u])]
    parts, cur = [], ""
    for u in units:
        if cur and len(cur) + len(u) + 1 > CHUNK_MAX_CHARS:
            parts.append(cur)
            cur = ""
        cur = f"{cur} {u}".strip()
    return parts + [cur] if cur else parts


def chunk_document(text: str, legal: bool = False) -> list[tuple[str, str]]:
    packed = []
    for heading, paras in sections(text):
        cur = ""
        for para in (p for raw in paras for p in split_long(raw)):
            if cur and len(cur) + len(para) + 1 > CHUNK_MAX_CHARS:
                packed.append((heading, cur))
                cur = ""
            cur = f"{cur}\n{para}".strip()
        if cur:
            packed.append((heading, cur))
    # Kurze Abschnitte nicht wegwerfen, sondern mit dem nächsten verbinden. In Rechtstexten bleibt
    # jeder Paragraf für sich, damit die Fundstelle eindeutig ist.
    out, i = [], 0
    while i < len(packed):
        heading, body = packed[i]
        while not legal and i + 1 < len(packed) and len(body) < CHUNK_MIN_CHARS:
            nh, nb = packed[i + 1]
            joined = f"{body}\n{nb}" if nh == heading else f"{body}\n{nh}:\n{nb}"
            if len(joined) > CHUNK_MAX_CHARS * 1.2:
                break
            body, i = joined, i + 1
        if not legal and len(body) < CHUNK_MIN_CHARS and out:
            ph, pb = out[-1]
            extra = body if ph == heading else f"{heading}:\n{body}"
            if len(pb) + len(extra) < CHUNK_MAX_CHARS * 1.2:
                out[-1] = (ph, f"{pb}\n{extra}")
                i += 1
                continue
        out.append((heading, body))
        i += 1
    return out


def shingles(text: str, n: int = 5) -> set:
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i:i + n]) for i in range(max(1, len(words) - n + 1))}


def deduplicate(chunks: list[dict]) -> tuple[list[dict], list[dict]]:
    """Gleiche und fast gleiche Abschnitte entfernen; die verbindlichere Quelle bleibt."""
    order = sorted(range(len(chunks)), key=lambda i: (SOURCE_RANK.index(chunks[i]["source"]), i))
    kept, drop, index = [], {}, {}
    sh = [shingles(c["text"]) for c in chunks]
    nums = [sorted(re.findall(r"\d+", c["text"])) for c in chunks]
    for i in order:
        c, best = chunks[i], None
        for j in {j for s in sh[i] for j in index.get(s, ())}:
            k = chunks[j]
            # Zwei Rechtstexte dürfen gleich lauten: sie gelten für verschiedene Prüfungen
            if c["source"] == k["source"] == "rechtstexte" and c["doc_id"] != k["doc_id"]:
                continue
            # Vordrucke unterscheiden sich oft nur im Beruf, und der steht im Titel
            if c["source"] == k["source"] == "formulare" and c["doc_id"] != k["doc_id"]:
                continue
            sim = len(sh[i] & sh[j]) / len(sh[i] | sh[j])
            if sim >= NEAR_DUPLICATE and nums[i] == nums[j] and (best is None or sim > best[0]):
                best = (sim, j)
        if best:
            kind = "Gleicher Abschnitt" if best[0] == 1 else "Fast gleicher Abschnitt"
            drop[i] = {"doc_id": c["doc_id"], "source": c["source"], "chars": c["chars"], "text": c["text"][:500],
                       "reason": f"{kind} (wie {chunks[best[1]]['id']})"}
            continue
        kept.append(i)
        for s in sh[i]:
            index.setdefault(s, []).append(i)
    return [chunks[i] for i in sorted(kept)], [drop[i] for i in sorted(drop)]


def run() -> list[dict]:
    docs = read_jsonl(CLEAN_MANIFEST)
    chunks, rejected = [], []
    n_sections = 0
    for doc in docs:
        text = (ROOT / doc["clean_path"]).read_text(encoding="utf-8")
        n_sections += len(sections(text))
        for i, (heading, body) in enumerate(chunk_document(text, legal=doc["source"] == "rechtstexte")):
            clause = re.search(r"§ ?\d+ ?[a-z]?\b", heading)
            chunks.append({"id": f"{doc['doc_id']}#{i}", "doc_id": doc["doc_id"], "source": doc["source"], "url": doc["url"],
                           "title": doc["title"], "heading": heading, "clause": clause.group(0).strip() if clause and doc["source"] in ("rechtstexte", "gebuehren") else "",
                           "version": doc["version"], "chars": len(body), "text": body})
    before = len(chunks)
    chunks, rejected = deduplicate(chunks)
    write_jsonl(CHUNKS, chunks)
    write_jsonl(REJECTED_CHUNK, rejected)
    save_step("zuschneiden", dokumente=len(docs), textabschnitte=n_sections, abschnitte=before)
    save_step("doppeltes", davor=before, danach=len(chunks))
    print(f"{len(docs)} Dokumente -> {before} Abschnitte, {len(rejected)} doppelte entfernt -> {len(chunks)}")
    baseline()
    return chunks


def baseline() -> None:
    """Vergleichsbestand ohne Aufbereitung: Rohtext, stur alle 1000 Zeichen geschnitten."""
    from .clean import raw_text
    from .config import RAW_MANIFEST
    rows = []
    for doc in read_jsonl(RAW_MANIFEST):
        raw, _ = raw_text(doc)
        for i in range(0, len(raw), CHUNK_MAX_CHARS):
            body = raw[i:i + CHUNK_MAX_CHARS].strip()
            if body:
                rows.append({"id": f"{doc['doc_id']}#{i}", "doc_id": doc["doc_id"], "source": doc["source"], "url": doc["url"],
                             "title": "", "heading": "", "clause": "", "version": "", "chars": len(body), "text": body})
    write_jsonl(BASELINE_CHUNKS, rows)
    print(f"Vergleichsbestand ohne Aufbereitung: {len(rows)} Stücke")


def embedding_text(chunk: dict) -> str:
    """Eingebetteter Text: Titel und Überschrift geben dem Abschnitt Kontext."""
    head = " > ".join(x for x in (chunk["title"], chunk["heading"]) if x)
    return f"{head}\n{chunk['text']}" if head else chunk["text"]
