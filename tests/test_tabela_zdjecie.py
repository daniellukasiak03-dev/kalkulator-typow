"""Tabela ze zdjęcia: wyłuskiwanie wierszy z tekstu (OCR jest podmieniony). Bez internetu i bez Tesseracta."""
import pytest
from fastapi.testclient import TestClient

from aplikacja import serwer, tabela_zdjecie, zrzut


def test_typowe_uklady_tabeli():
    t = tabela_zdjecie.parsuj(
        "Poz Drużyna M Z R P Bramki Pkt\n"
        "1. Unia Tarnów 8 5 2 1 14:6 17\n"
        "2 | Orzeł Biały II | 8 | 4 | 1 | 3 | 12 : 10 | +2 | 13\n"
        "3) KS 1920 Mosina 7 3 1 3 9-10 10\n"
        "4. Sokół 8 10 3 1 4 11 12 -1\n"            # M, Pkt, Z, R, P, gole osobno, różnica
        "5. Wisła 8 2 2 4 7 13 8\n"                 # gole osobno, punkty na końcu
        "strona 1 z 2\n")
    assert t["nieodczytane"] == []
    assert t["wiersze"] == [
        {"druzyna": "Unia Tarnów", "m": 8, "z": 5, "r": 2, "p": 1, "gz": 14, "gs": 6},
        {"druzyna": "Orzeł Biały II", "m": 8, "z": 4, "r": 1, "p": 3, "gz": 12, "gs": 10},
        {"druzyna": "KS 1920 Mosina", "m": 7, "z": 3, "r": 1, "p": 3, "gz": 9, "gs": 10},
        {"druzyna": "Sokół", "m": 8, "z": 3, "r": 1, "p": 4, "gz": 11, "gs": 12},
        {"druzyna": "Wisła", "m": 8, "z": 2, "r": 2, "p": 4, "gz": 7, "gs": 13},
    ]


def test_wiersz_ktory_sie_nie_sumuje_wraca_jako_nieodczytany():
    t = tabela_zdjecie.parsuj("1. Unia 8 5 2 1 14:6 17\n2. Orzel 8 4 7 3 12:10 13\n3. Sokol B 3 1 4 9:12 10\n")
    assert [w["druzyna"] for w in t["wiersze"]] == ["Unia"]
    assert len(t["nieodczytane"]) == 2 and "Orzel" in t["nieodczytane"][0]


def test_endpoint_obraz_tekst_i_brak_tesseracta(monkeypatch):
    klient = TestClient(serwer.app)
    monkeypatch.setattr(zrzut, "odczytaj", lambda obraz, cfg=None: "1. Unia 8 5 2 1 14:6 17\nreklama 2026\n")
    odp = klient.post("/api/tabela-ze-zdjecia", content=b"\x89PNG....", headers={"Content-Type": "image/png"})
    assert odp.status_code == 200 and odp.json()["wiersze"][0]["druzyna"] == "Unia" and "Unia" in odp.json()["tekst"]
    odp = klient.post("/api/tabela-ze-zdjecia", json={"tekst": "Orzel 8 4 1 3 12:10 13"})
    assert odp.json()["wiersze"] == [{"druzyna": "Orzel", "m": 8, "z": 4, "r": 1, "p": 3, "gz": 12, "gs": 10}]
    assert klient.post("/api/tabela-ze-zdjecia", json={"tekst": "  "}).status_code == 400

    def brak(obraz, cfg=None):
        raise zrzut.BrakTesseracta("Na tym komputerze nie ma programu Tesseract.")
    monkeypatch.setattr(zrzut, "odczytaj", brak)
    odp = klient.post("/api/tabela-ze-zdjecia", content=b"x", headers={"Content-Type": "image/png"})
    assert odp.status_code == 400 and "Tesseract" in odp.json()["blad"]
