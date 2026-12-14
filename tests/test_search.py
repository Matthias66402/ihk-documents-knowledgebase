from src.keyword import BM25, tokens


def test_schreibweisen_mit_und_ohne_bindestrich():
    assert tokens("Ausbildereignungsprüfung")[0] in tokens("Ausbilder-Eignungsprüfung")


def test_seltenes_wort_entscheidet():
    index = BM25(["a", "b", "c"], ["Prüfung Gebühr Euro", "Ausbildereignungsprüfung 170,00 Euro", "Prüfung Termin"])
    assert index.rank("Was kostet die Ausbildereignungsprüfung?", 3)[0] == "b"


def test_ohne_gemeinsames_wort_kein_treffer():
    assert BM25(["a"], ["Prüfung"]).rank("Wetter morgen", 5) == []
