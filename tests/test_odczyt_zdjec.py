"""Sprawdzian odczytu ze zdjęć: samo porównanie odczytu z wzorcem (bez Tesseracta i bez obrazów)."""
from aplikacja import tabela_zdjecie
from sprawdzenie import odczyt_zdjec


def test_wzorzec_i_porownanie(tmp_path):
    plik = tmp_path / "a.txt"
    plik.write_text("# komentarz\nWyniki; Pilka ;jeden\n\n2026-11-28;Unia;Orzeł;2:1;1:0\n2026-11-28;Sokół;Wisła;0:0;\n"
                    "2026-11-29;Łysica;Unia;1:3;\n", encoding="utf-8")
    opis, wzorzec = odczyt_zdjec._wzorzec(plik)
    assert opis == ["wyniki", "pilka", "jeden"] and len(wzorzec) == 3
    odczyt = odczyt_zdjec.odczytaj_wiersze("28.11.2026 Unia - Orzeł 2:1 (1:0)\n28.11.2026 Sokot - Wisła 0:0\n"
                                           "29.11.2026 Łysica - Unia 1:8\n", opis)
    w = odczyt_zdjec.porownaj(odczyt, wzorzec, opis)
    assert (w["wzorzec"], w["dobre"], w["nazwy"], w["zle"], w["nadmiar"]) == (3, 1, 1, 1, 1)
    assert w["zle_wiersze"] == ["2026-11-29;Łysica;Unia;1:3;"] and w["nadmiarowe_wiersze"] == ["2026-11-29;Łysica;Unia;1:8;"]


def test_porownanie_tabeli_i_terminarza():
    t = odczyt_zdjec.porownaj(["Unia;8;6;1;1;19;7", "Orzet;8;5;2;1;15;8"], ["Unia;8;6;1;1;19;7", "Orzeł;8;5;2;1;15;8", "Sokół;8;3;2;3;11;11"], ["tabela"])
    assert (t["dobre"], t["nazwy"], t["zle"], t["nadmiar"]) == (1, 1, 1, 0)
    k = odczyt_zdjec.porownaj(["2026-12-12;18:30;Orzet;Unia"], ["2026-12-12;18:30;Orzeł;Unia"], ["terminarz", "pilka", "jeden"])
    assert (k["dobre"], k["nazwy"], k["zle"]) == (0, 1, 0)
    assert "| **razem** | | 3 | 1 | 1 | 1 | 0 |" in odczyt_zdjec.raport([("x", [{"plik": "a.png", "opis": "tabela", **t}, {"plik": "b.png", "blad": "brak pliku wzorca .txt"}])])


def test_tabela_zlepione_gole_wracaja_jako_nieodczytane():
    w = tabela_zdjecie.parsuj("Wisła Sandomierz 8 2 2 4 812 4\nUnia Tarnów 8 6 1 1 19:7 19\n")
    assert [x["druzyna"] for x in w["wiersze"]] == ["Unia Tarnów"] and w["nieodczytane"] == ["Wisła Sandomierz 8 2 2 4 812 4"]
