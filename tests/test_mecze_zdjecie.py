"""Wyniki i terminarz ze zdjęcia: rozbiór tekstu (OCR jest podmieniony). Bez internetu i bez Tesseracta."""
from datetime import date

from fastapi.testclient import TestClient

from aplikacja import mecze_zdjecie, obliczenia, serwer, zrzut
from tests.test_kosz_wyniki import con  # noqa: F401

DZIS = date(2026, 12, 5)


def test_wyniki_pilkarskie_rozne_zapisy():
    w = mecze_zdjecie.parsuj(
        "Kolejka 14\n"
        "28.11.2026 Unia Tarnów - Orzeł Biały II 2:1 (1:0)\n"
        "2026-11-28 18:00 KS 1920 Mosina — Sokół 0-0\n"
        "sobota, 29 listopada 2026\n"
        "Wisła 3:2 Łysica (2:2)\n"
        "1. Sokół 1 : 4 Unia Tarnów\n"
        "Orzeł Biały II - Wisła\n"                     # jeszcze nierozegrany
        "Unia Tarnow 2:0 Wisła\n"                      # literówka odczytu: łączona z częstszą nazwą
        "reklama: bilety od 20 zł\n", "wyniki", "pilka", DZIS)
    assert w["csv"].splitlines() == [
        "data;gospodarz;gosc;wynik;polowa",
        "2026-11-28;Unia Tarnów;Orzeł Biały II;2:1;1:0",
        "2026-11-28;KS 1920 Mosina;Sokół;0:0;",
        "2026-11-29;Wisła;Łysica;3:2;",                # (2:2) nie może być wynikiem do przerwy przy 3:2? może: 2<=3, 2<=2
    ][:3] + ["2026-11-29;Wisła;Łysica;3:2;2:2", "2026-11-29;Sokół;Unia Tarnów;1:4;", "2026-11-29;Unia Tarnów;Wisła;2:0;"]
    assert w["nieodczytane"] == [] and w["druzyny"]["Unia Tarnów"] == 3 and "Unia Tarnow" not in w["druzyny"]
    assert any("Unia Tarnow → Unia Tarnów" in u for u in w["uwagi"]) and any("bez wyniku pominięte: 1" in u for u in w["uwagi"])


def test_daty_bez_roku_i_brak_daty():
    w = mecze_zdjecie.parsuj("Unia - Orzeł 2:1\n28.11 Unia - Sokół 1:1\n3 sty Sokół - Orzeł 0:2\n", "wyniki", "pilka", DZIS)
    assert w["csv"].splitlines()[1:] == ["2026-11-28;Unia;Sokół;1:1;", "2027-01-03;Sokół;Orzeł;0:2;"]
    assert w["nieodczytane"] == ["Unia - Orzeł 2:1   (brak daty)"] and any("bez roku" in u for u in w["uwagi"])


def test_hokej_i_koszykowka():
    h = mecze_zdjecie.parsuj("28.11.2026\nOrły - Rysie 3:2 pd.\nRysie - Wilki 2:3 k.\nWilki - Orły 4:1 (1:0, 2:1, 1:0)\n", "wyniki", "hokej", DZIS)
    assert h["csv"].splitlines() == ["data;gospodarz;gosc;wynik;zakonczenie", "2026-11-28;Orły;Rysie;3:2;OT",
                                     "2026-11-28;Rysie;Wilki;2:3;SO", "2026-11-28;Wilki;Orły;4:1;REG"]
    k = mecze_zdjecie.parsuj("28.11.2026 Astoria - Enea 88:81 (20:18, 25:22, 19:24, 24:17)\n"
                             "29.11.2026 Bryza - Dziki 95:90 po dogr.\n29.11.2026 Enea 70:75 Bryza (20:18 25:22)\n", "wyniki", "koszykowka", DZIS)
    assert k["csv"].splitlines() == ["data;gospodarz;gosc;wynik;kwarty;po4;zakonczenie",
                                     "2026-11-28;Astoria;Enea;88:81;20:18 25:22 19:24 24:17;;",
                                     "2026-11-29;Bryza;Dziki;95:90;;;OT", "2026-11-29;Enea;Bryza;70:75;;;"]
    assert any("po4" in u for u in k["uwagi"])


def test_terminarz():
    w = mecze_zdjecie.parsuj("Kolejka 15 - 12.12.2026\n18:30 Orzeł - Unia\nSokół - Wisła 15.00\n13.12 Wisła vs Unia\n"
                             "14.12.2026 Unia - Sokół 2:1\nstrona 2\n", "terminarz", "pilka", DZIS)
    assert w["csv"].splitlines() == ["data;godzina;gospodarz;gosc", "2026-12-12;18:30;Orzeł;Unia", "2026-12-12;15:00;Sokół;Wisła",
                                     "2026-12-13;;Wisła;Unia"]
    assert w["nieodczytane"] == ["14.12.2026 Unia - Sokół 2:1"] and w["druzyny"] == {"Orzeł": 1, "Sokół": 1, "Unia": 2, "Wisła": 2}


def test_odczyt_przechodzi_przez_zakladanie_ligi(con, monkeypatch):  # noqa: F811
    klient = TestClient(serwer.app)
    monkeypatch.setattr(zrzut, "odczytaj", lambda obraz, cfg=None: "28.11.2026 Unia - Orzel 2:1 (1:0)\n29.11.2026 Orzel - Sokol 0:0\n")
    odp = klient.post("/api/mecze-ze-zdjecia", params={"rodzaj": "wyniki", "dyscyplina": "pilka"}, content=b"\x89PNG",
                      headers={"Content-Type": "image/png"})
    assert odp.status_code == 200 and odp.json()["wiersze"] == 2 and "Unia" in odp.json()["tekst"]
    term = klient.post("/api/mecze-ze-zdjecia", params={"rodzaj": "terminarz", "dyscyplina": "pilka"},
                       json={"tekst": "12.12.2026 18:30 Sokol - Unia"}).json()
    w = obliczenia.zaloz_lige("Liga ze zdjecia", "pilka", 40, "", "", odp.json()["csv"], term["csv"])
    assert (w["druzyny"], w["wyniki"], w["terminarz"]) == (3, 2, 1)
    assert klient.post("/api/mecze-ze-zdjecia", params={"rodzaj": "cos", "dyscyplina": "pilka"}, json={"tekst": "x"}).status_code == 400
    assert klient.post("/api/mecze-ze-zdjecia", params={"rodzaj": "wyniki", "dyscyplina": "pilka"}, json={"tekst": " "}).status_code == 400


def test_bledy_prawdziwego_odczytu():
    w = mecze_zdjecie.parsuj("Kolejka 14 - 28.11.2026\nUnia - Orzeł Biały Il 21 (1:0)\nKS Mosina 1:3. Wisła\n"
                             "— Łysica 1:2 KS Mosina\nOrzeł Biały II - Łysica 2:0\nSok6t Kleczew - Unia 1:0\nSokół Kleczew - Wisła 1:1\n"
                             "Legia - Legia II 3:0\n", "wyniki", "pilka", DZIS)
    assert w["nieodczytane"] == ["Unia - Orzeł Biały Il 21 (1:0)"]                 # zgubiony dwukropek: nie „mecz bez wyniku"
    assert w["csv"].splitlines()[1:] == ["2026-11-28;KS Mosina;Wisła;1:3;", "2026-11-28;Łysica;KS Mosina;1:2;",
                                         "2026-11-28;Orzeł Biały II;Łysica;2:0;", "2026-11-28;Sok6t Kleczew;Unia;1:0;",
                                         "2026-11-28;Sokół Kleczew;Wisła;1:1;", "2026-11-28;Legia;Legia II;3:0;"]
    assert not any("pominięte" in u for u in w["uwagi"])
    podobne = [u for u in w["uwagi"] if "podobne nazwy" in u][0]
    assert "Sok6t" in podobne and "Legia" not in podobne
    assert mecze_zdjecie._nazwa("Orzeł Biały Il") == "Orzeł Biały II" and mecze_zdjecie._nazwa("Unia lll") == "Unia III"
    assert mecze_zdjecie._nazwa("Sokół 11") == "Sokół 11" and mecze_zdjecie._nazwa("Il") == "Il"


def test_uklad_druzyna_pod_druzyna_wyniki():
    w = mecze_zdjecie.parsuj(
        "Kolejka 14\n"
        "28.11.2026 18:00\nUnia Tarnów 2 (1)\nOrzeł Biały Il 1 (0)\n"
        "20:30\nKS 1920 Mosina 0\nSokół 0\n"
        "29.11. Wisła 3 (2)\n15:00 Łysica 2 2)\n"                 # data i godzina w lewej kolumnie obok drużyn
        "Koniec\nSchalke 04 1\nSokół 4\n", "wyniki", "pilka", DZIS, "dwa")
    assert w["nieodczytane"] == []
    assert w["csv"].splitlines() == [
        "data;gospodarz;gosc;wynik;polowa",
        "2026-11-28;Unia Tarnów;Orzeł Biały II;2:1;1:0", "2026-11-28;KS 1920 Mosina;Sokół;0:0;",
        "2026-11-29;Wisła;Łysica;3:2;2:2", "2026-11-29;Schalke 04;Sokół;1:4;"]
    assert any("drużyna pod drużyną" in u for u in w["uwagi"]) and any("bez roku" in u for u in w["uwagi"])


def test_uklad_druzyna_pod_druzyna_hokej_koszykowka_terminarz():
    h = mecze_zdjecie.parsuj("28.11.2026\nOrły 3 1 1 0\nRysie 2 0 1 1\nPo dogrywce\nRysie 2\nWilki 3 po karnych\nWilki 4\nOrły 1\n",
                             "wyniki", "hokej", DZIS, "dwa")
    assert h["csv"].splitlines()[1:] == ["2026-11-28;Orły;Rysie;3:2;OT", "2026-11-28;Rysie;Wilki;2:3;SO", "2026-11-28;Wilki;Orły;4:1;REG"]
    k = mecze_zdjecie.parsuj("28.11.2026 19:00\nAstoria 88 20 25 19 24\nEnea 81 18 22 24 17\n", "wyniki", "koszykowka", DZIS, "dwa")
    assert k["csv"].splitlines()[1:] == ["2026-11-28;Astoria;Enea;88:81;20:18 25:22 19:24 24:17;;"]
    t = mecze_zdjecie.parsuj("Kolejka 15\n12.12.2026 18:30\nOrzeł Biały II\nUnia Tarnów\n15:00\nSokół\nKS 1920 Mosina\n13.12.2026\nWisła\n",
                             "terminarz", "pilka", DZIS, "dwa")
    assert t["csv"].splitlines()[1:] == ["2026-12-12;18:30;Orzeł Biały II;Unia Tarnów", "2026-12-12;15:00;Sokół;KS 1920 Mosina"]
    assert t["nieodczytane"] == ["Wisła   (brak drugiej drużyny)"]


def test_uklad_dwa_zgubiony_wiersz_nie_przesuwa_par_za_godzine():
    w = mecze_zdjecie.parsuj("28.11.2026 15:00\nUnia 2\nOrzeł\n18:00\nSokół 1\nWisła 1\nŁysica 0\n", "wyniki", "pilka", DZIS, "dwa")
    assert w["csv"].splitlines()[1:] == ["2026-11-28;Sokół;Wisła;1:1;"]
    assert w["nieodczytane"] == ["Unia 2   (brak drugiej drużyny)", "Orzeł   (brak wyniku po nazwie)", "Łysica 0   (brak drugiej drużyny)"]


def test_uklad_data_miedzy_druzynami():
    tekst = ("sę = BOLIWIA: Division Profesional <> Tabela live\nKOLEJKA 29\n"
             "Always Ready =\nSt 06.12. 21:00 YJ AlE) (os) uve>\nY GV San Jose .\n"
             "@ Bolivar -\ns 06.12. 21:00 |=) ==\n© Aurora -\n"
             "f3 Nacional Potosi -\nSy 08.12.00:00 * =\n= SA Bulo Bulo -\n"
             "KOLEJKA 30\nBH Oriente Petrolero z\nsę 12.12.01:30 ~\n% Real Oruro =\n"
             "$ Real Potosi =\n13.12. 21:00\nWY Always Ready .\n")
    w = mecze_zdjecie.parsuj(tekst, "terminarz", "pilka", DZIS, "srodek")
    assert w["csv"].splitlines()[1:] == [
        "2026-12-06;21:00;Always Ready;GV San Jose", "2026-12-06;21:00;Bolivar;Aurora",
        "2026-12-08;00:00;f3 Nacional Potosi;SA Bulo Bulo", "2026-12-12;01:30;BH Oriente Petrolero;Real Oruro",
        "2026-12-13;21:00;Real Potosi;WY Always Ready"]
    assert w["nieodczytane"] == ["sę = BOLIWIA: Division Profesional <> Tabela live   (brak drugiej drużyny)"]
    assert any("Always Ready" in u and "podobne" in u for u in w["uwagi"]) and any("bez roku" in u for u in w["uwagi"])
    wyn = mecze_zdjecie.parsuj("@ Unia 2 (1)\n28.11.2026 18:00 x\nOrzeł Biały II 1 (0) -\n", "wyniki", "pilka", DZIS, "srodek")
    assert wyn["csv"].splitlines()[1:] == ["2026-11-28;Unia;Orzeł Biały II;2:1;1:0"]
    klient = TestClient(serwer.app)
    odp = klient.post("/api/mecze-ze-zdjecia", params={"rodzaj": "terminarz", "dyscyplina": "pilka", "uklad": "srodek"},
                      json={"tekst": "Unia\n12.12.2026 18:30\nOrzeł\n"})
    assert odp.status_code == 200 and odp.json()["csv"].splitlines()[1:] == ["2026-12-12;18:30;Unia;Orzeł"]


def test_ocena_odczytu_woli_czyste_nazwy_od_liczby_wierszy():
    dobry = mecze_zdjecie.parsuj("12.12.2026 Unia - Orzeł\n12.12.2026 Sokół - Wisła\n", "terminarz", "pilka", DZIS)
    smieci = mecze_zdjecie.parsuj("12.12.2026 ge 1212010 - Eee\n12.12.2026 8 Gusbira - EM\n12.12.2026 te 12 W - cam\n", "terminarz", "pilka", DZIS)
    assert mecze_zdjecie.ocena(dobry) == (2, 2) and mecze_zdjecie.ocena(smieci)[1] == 3
    assert mecze_zdjecie.ocena(dobry) > mecze_zdjecie.ocena(smieci)
    assert mecze_zdjecie.ocena(mecze_zdjecie.parsuj("28.11.2026 Unia - Orzeł 2:1\n", "wyniki", "pilka", DZIS)) == (1, 1)
