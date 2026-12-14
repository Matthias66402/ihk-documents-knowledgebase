"""Schritt 2 - Bereinigung: Originale -> sauberer Text mit Überschriften ('## ' / '### ').

Alles Verworfene wird mit Grund protokolliert (data/rejected_clean.jsonl).
"""
import hashlib
import re
from collections import Counter

import pymupdf
from bs4 import BeautifulSoup, NavigableString

from .config import CLEAN, CLEAN_MANIFEST, RAW_MANIFEST, REJECTED_CLEAN, ROOT, load_sources, read_jsonl, save_step, write_jsonl

GENDER_NOTE = re.compile(r"^\*?\s*Für eine bessere Lesbarkeit verwenden wir|^selbstverständlich gleichwertig für alle Geschlechter", re.I)
NOISE_LINE = re.compile(r"^(zurück|nach oben|teilen|drucken|mehr|weiterlesen)$", re.I)
NO_LETTERS = re.compile(r"^[^A-Za-zÄÖÜäöüß0-9]*$")
PAGE_NUMBER = re.compile(r"^(Seite\s*)?\d{1,3}(\s*(von|/)\s*\d{1,3})?$", re.I)
DATE = r"(\d{1,2}\.\s?\d{1,2}\.\s?\d{4}|\d{1,2}\.\s*[A-ZÄÖÜ][a-zäöü]+\s+\d{4}|[A-ZÄÖÜ][a-zäöü]+\s+\d{4})"
VERSION = re.compile(r"(?:Fassung vom|Fassung des Beschlusses[^.]{0,60}? vom|Stand:?)\s*" + DATE)
PERSONAL_MAIL = re.compile(r"\b[\w-]+\.[\w-]+@oldenburg\.ihk\.de\b", re.I)
AMOUNT = re.compile(r"^\d{1,3}(\.\d{3})*,\d{2} ?€$")


# Füllzeichen in Vordrucken ('Name: ........') und Dateiangaben hinter Links ('(PDF-Datei · 627 KB)')
FILLER = re.compile(r"[._…]{4,}|…{2,}|\s*\((?:nicht barrierefrei, )?PDF-Datei · [\d.,]+ [KM]B\)")


class Rejects:
    def __init__(self):
        self.rows = []

    def add(self, doc, reason, text):
        if text.strip():
            self.rows.append({"doc_id": doc["doc_id"], "source": doc["source"], "reason": reason,
                              "chars": len(text), "text": text[:500]})


def squeeze(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("­", "").replace("​", "")).strip()


def version_of(text: str) -> str:
    m = VERSION.search(text)
    return re.sub(r"\s+", " ", m.group(1)) if m else ""


def join_words(a: str, b: str) -> str:
    """Zeilen verbinden und Silbentrennung aufheben ('gastgewerbli-' + 'chen'); 'E-' + 'Mail' bleibt."""
    if not a:
        return b
    if re.search(r"[a-zäöüß]-$", a) and b[:1].islower() and not re.match(r"(und|oder|bzw)\b", b):
        return a[:-1] + b
    if a.endswith("-") and b[:1].isupper():
        return a + b
    return f"{a} {b}"


# ---------------------------------------------------------------- HTML
BLOCKS = ["p", "div", "li", "ul", "ol", "dt", "dd", "section", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"]


def visible_text(raw: bytes) -> str:
    """Was man ohne jede Aufbereitung bekäme: gesamter Text der Seite, nur ohne Programmcode."""
    soup = BeautifulSoup(raw, "html.parser")
    for t in soup(["script", "style", "noscript", "svg"]):
        t.decompose()
    return "\n".join(ln for ln in (squeeze(x) for x in soup.get_text("\n").splitlines()) if ln)


def table_grid(table) -> list[list[tuple[str, bool]]]:
    """Tabelle als Raster (Text, fett?); verbundene Zellen werden in alle betroffenen Felder übernommen."""
    grid, carry = [], {}
    for tr in table.find_all("tr"):
        row, col = [], 0
        cells = tr.find_all(["td", "th"], recursive=False)
        while cells or col in carry:
            if col in carry:
                value, left = carry[col]
                row.append(value)
                if left > 1:
                    carry[col] = (value, left - 1)
                else:
                    del carry[col]
                col += 1
                continue
            c = cells.pop(0)
            text = squeeze(c.get_text(" "))
            bold = c.name == "th" or (bool(text) and len(squeeze(" ".join(b.get_text(" ") for b in c.find_all(["strong", "b"])))) >= 0.9 * len(text))
            for _ in range(int(re.sub(r"\D", "", c.get("colspan") or "1") or 1)):
                row.append((text, bold))
                rows = int(re.sub(r"\D", "", c.get("rowspan") or "1") or 1)
                if rows > 1:
                    carry[col] = ((text, bold), rows - 1)
                col += 1
        if any(t for t, _ in row):
            grid.append(row)
    return grid


def table_lines(table) -> list[str]:
    """Je Tabellenzeile eine Textzeile 'Spalte: Wert; Spalte: Wert', damit Zusammengehöriges zusammenbleibt."""
    grid = table_grid(table)
    head = [t for t, _ in grid[0]] if grid else []
    half = len(head) // 2
    if len(head) >= 4 and len(head) % 2 == 0 and head[:half] == head[half:]:   # zwei Tabellen nebeneinander
        grid = [row[:half] for row in grid] + [row[half:] for row in grid[1:] if any(t for t, _ in row[half:])]
        head = head[:half]
    if len(grid) > 20 and len(head) >= 3 and all(b for _, b in grid[0]):
        return grouped_lines(head, [[t for t, _ in row] for row in grid[1:]])
    out, header = [], None
    for row in grid:
        texts = [t for t, _ in row]
        filled = [(t, b) for t, b in row if t]
        if len(set(texts)) == 1:          # Zwischenüberschrift über die ganze Breite
            out.append(texts[0])
            header = None
        elif header is None and len(filled) > 1 and all(b for _, b in filled):
            header = texts
        elif header and len(header) == len(row):
            parts = []
            for h, t in zip(header, texts):
                part = f"{h}: {t}" if h else t
                if t and t != h and part not in parts:
                    parts.append(part)
            out.append("; ".join(parts))
        else:
            out.append(" ".join(dict.fromkeys(t for t in texts if t)))
    return [ln for ln in out if ln]


def grouped_lines(head: list[str], rows: list[list[str]]) -> list[str]:
    """Lange Tabellen (Notenschlüssel): Zeilen mit gleichen hinteren Spalten zu einer Zeile zusammenfassen."""
    groups = {}
    for row in rows:
        if len(row) == len(head):
            groups.setdefault(tuple(row[2:]), []).append(f"{row[0]} = {row[1]}")
    return ["; ".join(f"{h}: {v}" for h, v in zip(head[2:], tail) if v) + f"; {head[0]} = {head[1]}: " + ", ".join(pairs)
            for tail, pairs in groups.items()]


def clean_html(raw: bytes, doc: dict, rej: Rejects) -> tuple[str, str]:
    soup = BeautifulSoup(raw, "html.parser")
    for t in soup(["script", "style", "noscript", "svg"]):
        t.decompose()
    main = soup.find("main").extract()
    rej.add(doc, "Seitenrahmen außerhalb des Artikels (Menü, Cookie-Hinweis, Kontakt, Fußzeile)", squeeze(soup.get_text(" ")))

    h1 = main.find("h1")
    title = squeeze(h1.get_text(" ")) if h1 else doc["url"]
    if h1:
        h1.decompose()
    for selector, reason in [(".print-share", "Teilen/Drucken-Leiste"), (".anchor-links", "Sprungmarken (wiederholen die Überschriften)"),
                             (".kicker", "Rubrikzeile"), (".image-description", "Bildunterschrift"),
                             (".a-z", "Buchstabenleiste"), (".input-wrapper, .calc-wrapper", "Online-Rechner (ohne JavaScript leer)")]:
        for t in main.select(selector):
            if not t.decomposed:
                rej.add(doc, reason, squeeze(t.get_text(" ")))
                t.decompose()

    # innere Tabellen zuerst, damit verschachtelte Tabellen nicht doppelt auftauchen
    for table in reversed(main.find_all("table")):
        table.replace_with(NavigableString("\x00" + "\x00".join(table_lines(table)) + "\x00"))
    for s in main.find_all(string=True):      # Zeilenumbrüche im Quelltext sind keine Absätze
        s.replace_with(NavigableString(re.sub(r"[ \t\r\n\xa0]+", " ", s)))
    for br in main.find_all("br"):
        br.replace_with("\x00")
    for t in main.find_all(BLOCKS):
        if t.parent is None:                  # steckte in einer schon umgewandelten Überschrift
            continue
        level = {"h2": "## ", "h3": "### ", "h4": "### ", "h5": "### ", "h6": "### "}.get(t.name, "")
        if not level and any(c.startswith("like-h") for c in t.get("class") or []):
            level = "### "
        if level:
            text = squeeze(t.get_text(" ").replace("\x00", " "))
            t.clear()
            t.append(level + text if text else "")
        elif t.name == "li":
            t.insert(0, "- ")
        t.insert_before("\x00")
        t.insert_after("\x00")

    lines = []
    for ln in (squeeze(x) for x in main.get_text("").split("\x00")):
        if not ln or ln in ("-", "##", "###"):
            continue
        if lines and lines[-1] == "-":        # Aufzählungspunkt und Text wieder verbinden
            lines[-1] = "- " + ln
        elif GENDER_NOTE.search(ln):
            rej.add(doc, "Gender-Hinweis (auf fast jeder Seite)", ln)
        elif NOISE_LINE.match(ln.lstrip("-# ")) or NO_LETTERS.match(ln):
            rej.add(doc, "Zeile ohne Information (zurück, Trennzeichen ...)", ln)
        elif PERSONAL_MAIL.search(ln):
            rej.add(doc, "Kontaktdaten einzelner Personen", ln)
        else:
            lines.append(ln)
    return title, "\n".join(lines)


# ---------------------------------------------------------------- PDF
def page_lines(page) -> list[dict]:
    """Zeilen aus den Koordinaten neu zusammensetzen.

    In Word-PDFs liegen Textstücke oft in falscher Reihenfolge in der Datei. Alle Stücke mit gleicher
    Grundlinie gehören in eine Zeile und werden von links nach rechts sortiert.
    """
    spans = [s for b in page.get_text("dict")["blocks"] for ln in b.get("lines", []) for s in ln["spans"] if s["text"].strip()]
    rows = []
    for s in sorted(spans, key=lambda s: s["origin"][1]):
        if rows and abs(rows[-1][0]["origin"][1] - s["origin"][1]) <= 2.5:
            rows[-1].append(s)
        else:
            rows.append([s])
    out = []
    for row in rows:
        row.sort(key=lambda s: s["bbox"][0])
        text, right = "", None
        for s in row:
            if right is not None and s["bbox"][0] - right > 1.0 and not text.endswith(" "):
                text += " "
            text += s["text"]
            right = s["bbox"][2]
        n = sum(len(s["text"]) for s in row)
        out.append({"text": squeeze(text), "y": row[0]["origin"][1], "size": max(s["size"] for s in row),
                    "bold": sum(len(s["text"]) for s in row if s["flags"] & 16 or "Bold" in s["font"]) >= 0.9 * n})
    return out


def price_lines(rows: list[list[str]]) -> list[str]:
    """Gebührentabelle -> je Betrag eine vollständige Zeile samt Oberpunkt.

    Eine Position kann über mehrere Zeilen laufen; der Betrag steht mal in der ersten, mal in der letzten.
    Mehrere Beträge ohne eigene Nummer sind Unterpunkte (Zwischenprüfung / Abschlussprüfung).
    """
    items = []
    for nr, text, amount in rows:
        nr, text, amount = squeeze(nr or ""), squeeze(text or ""), squeeze(amount or "")
        if not nr and re.match(r"^([A-Z]|[IVX]+)\. [A-ZÄÖÜ]", text) and not amount:
            items.append({"heading": text})
        elif nr or not items or "heading" in items[-1]:
            items.append({"nr": nr.rstrip("."), "rows": [(text, amount)]})
        else:
            items[-1]["rows"].append((text, amount))

    out, parents = [], {}
    for it in items:
        if "heading" in it:
            out.append(("### " if re.match(r"^[IVX]+\.", it["heading"]) else "## ") + it["heading"])
            parents = {}
            continue
        nr, rows_ = it["nr"], it["rows"]
        amounts = [a for _, a in rows_ if a]
        parent = parents.get(nr.rsplit(".", 1)[0], "") if "." in nr else ""
        prefix = f"{parent} - " if parent else ""
        label = f"{nr} " if nr else ""
        if len(amounts) >= 2 and not rows_[0][1]:
            base, sub = rows_[0][0], ""
            for text, amount in rows_[1:]:
                sub = join_words(sub, text)
                if amount:
                    out.append(f"{prefix}{label}{base} - {sub}: {amount}")
                    sub = ""
            continue
        text = ""
        for t, _ in rows_:
            text = join_words(text, t)
        if amounts:
            out.append(f"{prefix}{label}{text}: {amounts[0]}")
        else:
            if "." not in nr:
                parents[nr] = text
                out.append(f"#### {nr}. {text}")      # Oberpunkt, wird unten zur Überschrift
            else:
                out.append(f"{prefix}{label}{text}")
    return out


def fee_headings(lines: list[str]) -> list[str]:
    """Gliederung des Gebührentarifs: Teil (A.) > Abschnitt (I.) > Position (2.), jede Überschrift mit vollem Pfad."""
    out, part, roman = [], "", ""
    for ln in lines:
        text = ln.lstrip("# ")
        if not ln.startswith("#") or text.startswith("§"):
            out.append(ln)
            continue
        if re.match(r"^[IVX]+\. ", text):
            roman, item = text, ""
        elif re.match(r"^[A-Z]\. ", text):
            part, roman, item = text, "", ""
        else:
            item = text
        out.append("## " + " > ".join(x for x in (part, roman, item) if x))
    return out


def clean_pdf(path, doc: dict, rej: Rejects) -> tuple[str, str]:
    pdf = pymupdf.open(path)
    pages = [page_lines(p) for p in pdf]
    sizes = Counter()
    for p in pages:
        for ln in p:
            sizes[round(ln["size"])] += len(ln["text"])
    body = sizes.most_common(1)[0][0]

    # Kopf-/Fußzeilen: Randzeilen, die (Ziffern ignoriert) auf mindestens der Hälfte der Seiten stehen
    key = lambda ln: re.sub(r"\d+", "#", ln["text"].lower())
    edge = lambda p: p[:3] + p[-5:]
    counts = Counter(k for p in pages for k in {key(ln) for ln in edge(p)})
    repeated = {k for k, c in counts.items() if len(pages) >= 2 and c >= max(2, len(pages) / 2)}

    stream = []
    for page, lines in zip(pdf, pages):
        tables = []
        if doc["source"] == "gebuehren" and "€" in page.get_text():   # Tabellensuche ist langsam
            tables = [(t.bbox, t.extract()) for t in page.find_tables().tables if t.col_count == 3]
        at_edge = {id(ln) for ln in edge(lines)}
        done = set()
        for ln in lines:
            hit = next((i for i, (bb, _) in enumerate(tables) if bb[1] <= ln["y"] <= bb[3] + 1), None)
            if hit is not None:
                if hit not in done:
                    done.add(hit)
                    stream += [{"text": t, "fixed": True} for t in price_lines(tables[hit][1])]
                continue
            t = ln["text"]
            if GENDER_NOTE.search(t):
                rej.add(doc, "Gender-Hinweis (auf fast jeder Seite)", t)
            elif id(ln) in at_edge and key(ln) in repeated:
                rej.add(doc, "Kopf-/Fußzeile (wiederholt sich auf den Seiten)", t)
            elif PAGE_NUMBER.match(t):
                rej.add(doc, "Seitenzahl", t)
            elif NO_LETTERS.match(t):
                rej.add(doc, "Zeile ohne Information (zurück, Trennzeichen ...)", t)
            elif re.search(r"\.{5,}\s*\d+$", t):
                rej.add(doc, "Inhaltsverzeichnis", t)
            elif PERSONAL_MAIL.search(t):
                rej.add(doc, "Kontaktdaten einzelner Personen", t)
            else:
                stream.append(ln)
        stream.append({"page_break": True})

    first = [ln for ln in pages[0] if not GENDER_NOTE.search(ln["text"]) and not NO_LETTERS.match(ln["text"])]
    big = max(round(ln["size"]) for ln in first)
    title = squeeze(" ".join(ln["text"] for ln in first if round(ln["size"]) == big))[:150]

    out, prev = [], None
    for ln in stream:
        if "page_break" in ln:
            if prev:
                prev = {**prev, "y": None}
            continue
        t = ln["text"]
        if ln.get("fixed"):
            out.append(t)
            prev = None
            continue
        gap = ln["y"] - prev["y"] if prev and prev["y"] is not None else None
        clause = re.match(r"^§ ?\d+ ?[a-z]?$|^§ ?\d+ ?[a-z]? [A-ZÄÖÜ]", t) and len(t) < 100
        part = doc["source"] == "gebuehren" and re.match(r"^([A-Z]|[IVX]+)\. [A-ZÄÖÜ]", t) and len(t) < 100
        big_line = ln["size"] >= body + 1.5 or (ln["bold"] and len(t) < 90 and not re.search(r"[.,;]$", t) and (gap is None or gap > 1.5 * ln["size"]))
        if clause or part or (big_line and not re.match(r"^[▪•o-] ", t)):
            level = "### " if part and re.match(r"^[IVX]+\.", t) else "## "
            follows = out and out[-1].startswith("#") and prev and prev.get("head") and gap is not None and gap < 2 * ln["size"]
            if follows and not clause and not part:
                out[-1] = join_words(out[-1], t)
            else:
                out.append(level + t)
            prev = {**ln, "head": True}
            continue
        # "§ 3" steht allein, der Name folgt in der nächsten Zeile
        if out and re.match(r"^## § ?\d+ ?[a-z]?$", out[-1]) and len(t) < 90 and not t.startswith("("):
            out[-1] += " " + t
            prev = ln
            continue
        starts_new = (re.match(r"^([▪•☐☒–-] |\(\d+\)|\d{1,2}\. |\d\.\d [a-zA-ZÄÖÜ]|[a-z]\) )", t) or not out or out[-1].startswith("#")
                      or prev is None or prev.get("head") or (gap is not None and gap > 1.7 * ln["size"])
                      or (gap is None and re.search(r"[.!?:]$", out[-1])))
        if starts_new:
            out.append(re.sub(r"^[▪•] ?", "- ", t))
        else:
            out[-1] = join_words(out[-1], t)
        prev = ln

    if doc["source"] == "gebuehren":          # ab Teil E: Gefahrgut, Verkehr, Versicherungsvermittler ...
        cut = next((i for i, t in enumerate(out) if re.match(r"^## E\. ", t)), None)
        if cut is not None:
            rej.add(doc, "Gebührentarif ab Teil E: kein Bezug zur Ausbildung", "\n".join(out[cut:]))
            out = out[:cut]
        out = fee_headings(out)
    return title, "\n".join(out)


def raw_text(doc: dict) -> tuple[str, int]:
    """Unbereinigter Text und Seitenzahl (nur PDF)."""
    path = ROOT / doc["path"]
    if doc["format"] == "pdf":
        pdf = pymupdf.open(path)
        return "\n".join(p.get_text() for p in pdf), len(pdf)
    return visible_text(path.read_bytes()), 0


def run() -> list[dict]:
    rej, manifest, seen = Rejects(), [], {}
    docs = [d for d in read_jsonl(RAW_MANIFEST) if d["ok"]]
    titles = load_sources().get("titel") or {}
    raw_chars = pdf_pages = 0
    for old in CLEAN.glob("*.txt"):
        old.unlink()
    CLEAN.mkdir(parents=True, exist_ok=True)
    for doc in docs:
        raw, n_pages = raw_text(doc)
        raw_chars += len(raw)
        pdf_pages += n_pages
        path = ROOT / doc["path"]
        title, text = clean_pdf(path, doc, rej) if doc["format"] == "pdf" else clean_html(path.read_bytes(), doc, rej)
        title = titles.get(doc["number"]) or title
        h = hashlib.sha1(re.sub(r"\W+", "", text.lower()).encode()).hexdigest()
        if h in seen:
            rej.add(doc, f"Doppeltes Dokument (wie {seen[h]})", text)
            continue
        seen[h] = doc["doc_id"]
        fillers = [m.group(0) for m in FILLER.finditer(text)]
        if fillers:
            rej.add(doc, "Füllpunkte und Dateigrößen-Angaben", "".join(fillers))
            lines = (re.sub(r" +", " ", FILLER.sub(" ", ln)).strip() for ln in text.splitlines())
            text = "\n".join(re.sub(r" ([.,;:])(?=\s|$)", r"\1", ln) for ln in lines if not NO_LETTERS.match(ln))
        out = CLEAN / f"{doc['doc_id']}.txt"
        out.write_text(text, encoding="utf-8")
        manifest.append({**doc, "title": title, "clean_path": out.relative_to(ROOT).as_posix(), "pages": n_pages,
                         "raw_chars": len(raw), "clean_chars": len(text), "version": version_of(raw)})
    write_jsonl(CLEAN_MANIFEST, manifest)
    write_jsonl(REJECTED_CLEAN, rej.rows)
    clean_chars = sum(d["clean_chars"] for d in manifest)
    save_step("einlesen", dokumente=len(docs), pdf_seiten=pdf_pages, zeichen=raw_chars)
    save_step("bereinigen", dokumente_davor=len(docs), dokumente_danach=len(manifest), zeichen_davor=raw_chars,
              zeichen_danach=clean_chars, verworfene_teile=len(rej.rows))
    print(f"{len(manifest)}/{len(docs)} Dokumente, {raw_chars} -> {clean_chars} Zeichen, {len(rej.rows)} Teile verworfen")
    return manifest
