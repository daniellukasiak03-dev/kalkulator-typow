"""Etap 5: kursy z tekstu (zrzut ekranu po odczycie albo tekst wklejony ze strony bukmachera)."""
from aplikacja import zrzut
from tests.test_aplikacja import Q, klient  # noqa: F401


def _k(lista):
    return [(x["rynek"], x["strona"], x["linia"], x["kurs"]) for x in lista]


def test_pilka_1x2_sumy_handicap():
    tekst = """Arsenal - Chelsea
    Sobota 18:30
    1X2
    1 1,65 X 4,10 2 5,25
    Liczba goli
    Powyżej 2.5 1,80   Poniżej 2.5 2,00
    Powyżej 3.5 2,95
    Poniżej 3.5 1,38
    Handicap
    1 (-1.5) 2,60
    2 (+1.5) 1,48
    Oba zespoły strzelą  Tak 1,70 Nie 2,05"""
    assert _k(zrzut.rozpoznaj(tekst, "pilka")) == [
        ("1x2", "1", None, 1.65), ("1x2", "X", None, 4.10), ("1x2", "2", None, 5.25),
        ("suma", "powyzej", 2.5, 1.80), ("suma", "ponizej", 2.5, 2.00), ("suma", "powyzej", 3.5, 2.95),
        ("suma", "ponizej", 3.5, 1.38), ("handicap", "1", -1.5, 2.60), ("handicap", "2", 1.5, 1.48)]


def test_koszykowka_i_smieci():
    tekst = "Zwycięzca meczu\n1,45 2,80\nPunkty: powyżej 221,5 1,87 poniżej 221,5 1,87\n22:15 3 kwarta 78:71\nBonus 100,00 zł"
    assert _k(zrzut.rozpoznaj(tekst, "koszykowka")) == [("zwyciezca", "1", None, 1.45), ("zwyciezca", "2", None, 2.80),
                                                        ("suma", "powyzej", 221.5, 1.87), ("suma", "ponizej", 221.5, 1.87)]
    assert zrzut.rozpoznaj("Lorem ipsum 12 34\nSaldo 15,00", "pilka") == []
    assert zrzut.rozpoznaj("1,65 4,10 5,25", "koszykowka") == []           # trzy kursy to nie jest rynek koszykówki
    assert zrzut.rozpoznaj("Powyżej 2.25 1,90", "pilka") == []             # linie ćwiartkowe nie są obsługiwane


def test_sklejony_wiersz_to_propozycja_niepewna():
    w = zrzut.rozpoznaj("1X2" + chr(10) + "1165 X 410 2 5,25", "pilka")              # tak Tesseract odczytał „1 1,65 X 4,10 2 5,25"
    assert _k(w) == [("1x2", "1", None, 1.65), ("1x2", "X", None, 4.10), ("1x2", "2", None, 5.25)]
    assert all(x["niepewny"] for x in w)
    assert not any(x["niepewny"] for x in zrzut.rozpoznaj("1 1,65 X 4,10 2 5,25", "pilka"))


def test_strona_tekst_i_brak_tesseracta(klient, monkeypatch):
    odp = klient.post("/api/zrzut", params=Q, json={"tekst": "1 1,65 X 4,10 2 5,25\nPowyżej 2.5 1,80"})
    j = odp.json()
    assert odp.status_code == 200 and len(j["propozycje"]) == 4
    p = j["propozycje"][3]
    assert p["typ"]["kod"] == "reg:suma>2.5" and 0 < p["typ"]["p"] < 1      # obok kursu szansa modelu dla tego typu
    assert klient.get("/api/mecz", params=Q).json()["kursy"] == []          # nic nie zapisało się samo
    monkeypatch.setattr(zrzut, "znajdz_tesseract", lambda cfg=None: None)
    odp = klient.post("/api/zrzut", params=Q, content=b"\x89PNG....", headers={"Content-Type": "image/png"})
    assert odp.status_code == 400 and "Tesseract" in odp.json()["blad"]
    assert klient.post("/api/zrzut", params=Q, json={"tekst": "  "}).status_code == 400


def test_wlasny_katalog_jezykow_tylko_gdy_ma_angielski(tmp_path, monkeypatch):
    monkeypatch.setattr(zrzut, "WLASNE_JEZYKI", tmp_path / "brak")
    assert zrzut.katalog_jezykow({}) is None
    (tmp_path / "pol.traineddata").write_bytes(b"x")
    assert zrzut.katalog_jezykow({"ocr": {"tessdata": str(tmp_path)}}) is None
    (tmp_path / "eng.traineddata").write_bytes(b"x")
    assert zrzut.katalog_jezykow({"ocr": {"tessdata": str(tmp_path)}}) == str(tmp_path)
    monkeypatch.setattr(zrzut, "WLASNE_JEZYKI", tmp_path)
    assert zrzut.katalog_jezykow({"ocr": {"tessdata": ""}}) == str(tmp_path)
