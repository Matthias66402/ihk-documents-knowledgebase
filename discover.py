"""Schritt 0 - Kandidaten suchen: Sitemap + Sammelseite + PDF-Links -> data/candidates.csv

    python discover.py

Schlägt je Dokument "ja/nein" mit Grund vor. Verbindlich ist erst die kuratierte Liste in sources.yaml.
"""
import csv
import re
import time
from urllib.parse import unquote

import requests
from bs4 import BeautifulSoup

from src.config import BASE_URL, CANDIDATES, DELAY_SECONDS, HEADERS
from src.ingest import doc_number

SITEMAP = f"{BASE_URL}/oldenburg/sitemap_content"
TOCLIST = (f"{BASE_URL}/oldenburg/geschaeftsfelder/ausbildungweiterbildung/ausbildung/"
           "informationen-fuer-ausbildungsbetriebe/tipps-zur-ausbildung/tipps-zur-ausbildung-1-toclist-3320652")
SCOPE = re.compile(r"/oldenburg/(geschaeftsfelder/ausbildungweiterbildung|weiterbildung)/|/pruefungsordnung-")

# Reihenfolge zählt: die erste passende Regel gewinnt. (Muster, Grund) - Muster auf den Pfad
EXCLUDE = [
    (r"toclist", "Sammelseite, wiederholt die Einzelseiten"),
    (r"fachkraefteberatung|fluechtlinge|willkommenslots|valikom|welcome-center|anerkennung-ausl", "Fachkräfteberatung, nicht Ausbildung"),
    (r"stipendi|foerderprogramme|social-media-sbb", "Weiterbildungsstipendium/Förderung"),
    (r"berufe-von-a-z/", "Profil eines einzelnen Berufs, außerhalb des Umfangs"),
    (r"verguetung-von-a-z/", "Vergütung einer einzelnen Branche, außerhalb des Umfangs"),
    (r"karrierewege|grimme-|open-knowledge|gastrofilm|durchstarter|projekt-karriere|azubis-gewinnen", "Werbung/Projektbericht"),
    (r"/formular-|-formular-|bestellformular|kontaktformular|termin-ausbildungsberechtigung|widerruf", "Online-Formular ohne Fachinhalt"),
    (r"erfahrungsbericht|podcast|kampagne|parent-s-day|ausgezeichnete-betrieb|lehrstellenboerse|ausbildungslauf", "Werbung/Aktion"),
    (r"pruefer-gesucht|/pruefer$", "Prüferwerbung"),
    (r"ausbildereignung", ""),
    (r"fortbildungspruefungen/|welche-weiterbildung|seminare-und-lehrgaenge|beratung-und-service|/weiterbildung/|/weiterbildung$", "Weiterbildung, außerhalb des Umfangs"),
]


def get(url: str) -> requests.Response:
    time.sleep(DELAY_SECONDS)
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return r


def suggest(url: str) -> tuple[str, str]:
    for pattern, reason in EXCLUDE:
        if re.search(pattern, url):
            return ("nein", reason) if reason else ("ja", "")
    return "ja", ""


def normalize(href: str) -> str:
    href = href.split("#")[0].split("?")[0]
    return BASE_URL + href if href.startswith("/") else href


def main() -> None:
    urls = re.findall(r"<loc>\s*([^<\s]+)", get(SITEMAP).text)
    n_sitemap = len(urls)
    soup = BeautifulSoup(get(TOCLIST).content, "html.parser")
    urls += [normalize(a["href"]) for a in soup.find_all("a", href=True)]

    pages, aliases = {}, {}
    for u in urls:
        if not SCOPE.search(u) or "/blob/" in u:
            continue
        key = doc_number(u) or u
        aliases.setdefault(key, set()).add(u)
        pages.setdefault(key, u)
    print(f"Sitemap: {n_sitemap} Einträge; im Themenbereich {sum(map(len, aliases.values()))} Adressen, "
          f"{len(pages)} verschiedene Seiten")

    rows, pdfs = [], {}
    for key, url in pages.items():
        use, reason = suggest(url)
        row = {"art": "seite", "nummer": doc_number(url), "vorschlag": use, "grund": reason, "titel": "",
               "textlaenge": "", "adressen": len(aliases[key]), "gefunden_auf": "", "url": url}
        if use == "ja":
            try:
                page = BeautifulSoup(get(url).content, "html.parser")
            except requests.RequestException as e:
                row.update(vorschlag="nein", grund=f"nicht abrufbar: {e}"[:120])
                rows.append(row)
                continue
            main_el = page.find("main") or page
            for frame in page.find_all(["header", "footer", "nav"]):
                frame.decompose()
            h1 = main_el.find("h1")
            row["titel"] = h1.get_text(" ", strip=True) if h1 else ""
            row["textlaenge"] = len(main_el.get_text(" ", strip=True))
            # ganze Seite statt nur <main>: viele Downloads stehen in der Seitenleiste
            for a in page.find_all("a", href=True):
                href = normalize(a["href"])
                if "/resource/blob/" in href and href.endswith(".pdf"):
                    pdfs.setdefault(doc_number(href) or href, {"url": href, "von": url, "links": set(),
                                                               "titel": a.get_text(" ", strip=True)})["links"].add(href)
        rows.append(row)
    for num, p in pdfs.items():
        rows.append({"art": "pdf", "nummer": num if num.isdigit() else "", "vorschlag": "ja", "grund": "",
                     "titel": p["titel"][:120], "textlaenge": "", "adressen": len(p["links"]),
                     "gefunden_auf": p["von"], "url": unquote(p["url"])})

    CANDIDATES.parent.mkdir(parents=True, exist_ok=True)
    with open(CANDIDATES, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    ja = [r for r in rows if r["vorschlag"] == "ja"]
    print(f"{len(rows)} Kandidaten, Vorschlag ja: {sum(r['art'] == 'seite' for r in ja)} Seiten, "
          f"{sum(r['art'] == 'pdf' for r in ja)} PDFs -> {CANDIDATES}")


if __name__ == "__main__":
    main()
