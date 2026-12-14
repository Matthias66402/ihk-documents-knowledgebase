"""Schritt 1 - Quelle: Originale laden und unverändert ablegen (mit Herkunft, Hash und Zeitstempel).

Vorhandene Dateien bleiben liegen, damit die Zahlen im Bericht stabil sind; --refresh lädt alles neu.
"""
import hashlib
import re
import time
from datetime import datetime, timezone

import requests

from .config import DELAY_SECONDS, HEADERS, RAW, RAW_MANIFEST, ROOT, load_sources, read_jsonl, write_jsonl


def doc_number(url: str) -> str:
    """Stabile Nummer: Blob-ID bei PDFs, sonst die Zahl am Ende des Seitenpfads."""
    m = re.search(r"/blob/(\d+)/", url) or re.search(r"-(\d{6,8})/?$", url)
    return m.group(1) if m else ""


def _doc_id(source: str, url: str) -> str:
    name = re.sub(r"(-data)?\.pdf$", "", url.rstrip("/").split("/")[-1].lower())
    num = doc_number(url)
    slug = re.sub(r"[^a-z0-9]+", "-", name.removesuffix(num)).strip("-")[:50].strip("-")
    return f"{source}__{slug}__{num or hashlib.sha1(url.encode()).hexdigest()[:8]}"


def fetch(url: str, source: str) -> dict:
    doc_id = _doc_id(source, url)
    entry = {"doc_id": doc_id, "source": source, "url": url, "number": doc_number(url),
             "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        r = requests.get(url, headers=HEADERS, timeout=60)
        entry["status"] = r.status_code
        r.raise_for_status()
    except requests.RequestException as e:
        return {**entry, "ok": False, "error": str(e)}
    is_pdf = r.content.startswith(b"%PDF")
    if url.lower().endswith(".pdf") and not is_pdf:
        return {**entry, "ok": False, "error": "Antwort ist kein PDF"}
    fmt = "pdf" if is_pdf else "html"
    path = RAW / source / f"{doc_id}.{fmt}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return {**entry, "ok": True, "path": path.relative_to(ROOT).as_posix(), "format": fmt,
            "bytes": len(r.content), "sha256": hashlib.sha256(r.content).hexdigest(),
            "http_last_modified": r.headers.get("last-modified", "")}


def run(refresh: bool = False) -> list[dict]:
    known = {} if refresh else {
        e["url"]: e for e in read_jsonl(RAW_MANIFEST) if e.get("ok") and (ROOT / e["path"]).exists()}
    manifest, new = [], 0
    for src in load_sources()["sources"]:
        for url in src["urls"]:
            e = known.get(url)
            if e is None or e["source"] != src["name"]:
                e = fetch(url, src["name"])
                new += 1
                print(("OK     " if e["ok"] else "FEHLER ") + url.split("/")[-1] + (f"  ({e['error']})" if not e["ok"] else ""))
                time.sleep(DELAY_SECONDS)
            manifest.append(e)
    write_jsonl(RAW_MANIFEST, manifest)
    print(f"{sum(e['ok'] for e in manifest)}/{len(manifest)} Dokumente vorhanden, davon {new} jetzt abgerufen")
    return manifest
