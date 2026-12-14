"""Prüft die Aufbereitung an Stellen, an denen einfaches Auslesen nachweislich scheitert."""
import re

import pytest

from src.chunk import chunk_document, deduplicate
from src.clean import join_words, price_lines
from src.config import CHUNKS, read_jsonl

chunks = read_jsonl(CHUNKS)


def text_of(doc_part: str) -> str:
    return "\n".join(c["text"] for c in chunks if doc_part in c["doc_id"])


def test_aevo_gebuehr_steht_in_der_richtigen_zeile():
    line = next(ln for ln in text_of("gebuehren__").splitlines() if "9.1 Ausbildereignungsprüfung" in ln)
    assert line.endswith("170,00 €")


def test_mehrzeilige_position_und_unterpunkte():
    rows = [["2.", "Prüfungsgebühren", ""], ["2.1", "Kaufmännische Berufe", ""], ["", "Zwischenprüfung", "90,00 €"],
            ["", "Abschlussprüfung", "135,00 €"], ["4.1", "Für gastgewerbli-", "30,00 €"], ["", "che Berufe", ""]]
    assert price_lines(rows) == ["#### 2. Prüfungsgebühren", "Prüfungsgebühren - 2.1 Kaufmännische Berufe - Zwischenprüfung: 90,00 €",
                                 "Prüfungsgebühren - 2.1 Kaufmännische Berufe - Abschlussprüfung: 135,00 €",
                                 "4.1 Für gastgewerbliche Berufe: 30,00 €"]


def test_gebuehren_stehen_unter_der_richtigen_ueberschrift():
    c = next(c for c in chunks if "mündlicher Prüfung - Abschlussprüfung: 135,00 €" in c["text"])
    assert c["heading"] == "A. Berufsbildung > I. Ausbildungs- und Umschulungsverhältnisse > 2. Prüfungsgebühren"


def test_gebuehrentarif_nur_einmal_vorhanden():
    assert len({c["doc_id"] for c in chunks if "3284514" in c["doc_id"]}) == 1


@pytest.mark.parametrize("paragraf", [f"§ {n}" for n in range(1, 34)])
def test_pruefungsordnung_vollstaendig(paragraf):
    assert any("abschluss-umschulung" in c["doc_id"] and c["clause"] == paragraf for c in chunks)


def test_faq_hat_lesbare_reihenfolge():
    assert "Loggen Sie sich als Ausbildungsbetrieb im IHK-Online-Portal (Tibros) ein." in text_of("faq-pruefungsanmeldung")


def test_kein_seitenrahmen_und_keine_personen():
    for c in chunks:
        assert not re.search(r"Cookie-Einwilligung|teilen\s+drucken|Kontakt speichern|PDF-Datei ·", c["text"]), c["id"]
        assert not re.search(r"\b[\w-]+\.[\w-]+@oldenburg\.ihk\.de", c["text"]), c["id"]


def test_silbentrennung():
    assert join_words("gastgewerbli-", "chen Berufen") == "gastgewerblichen Berufen"
    assert join_words("IHK-Online-", "Portal") == "IHK-Online-Portal"
    assert join_words("Aus-", "und Weiterbildung") == "Aus- und Weiterbildung"


def test_gleiche_paragrafen_verschiedener_ordnungen_bleiben():
    text = "Die Prüfung ist nicht öffentlich. Vertreter der obersten Landesbehörde können anwesend sein."
    a, b = ({"id": d, "doc_id": d, "source": "rechtstexte", "text": text, "chars": len(text)} for d in ("ap", "fp"))
    assert len(deduplicate([a, b])[0]) == 2


def test_abschnitte_verlieren_keinen_text():
    text = "## A\nKurz.\n## B\n" + "Ein ganzer Satz mit Inhalt. " * 80
    joined = " ".join(b for _, b in chunk_document(text))
    assert "Kurz." in joined and joined.count("Ein ganzer Satz") == 80
