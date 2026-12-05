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
    w = tabela_zdjecie.parsuj("Wisła Sandomierz 8 2 2 4 812\nUnia Tarnów 8 6 1 1 19:7 19\nSokół 8 2 2 4 812 7\n")
    assert [x["druzyna"] for x in w["wiersze"]] == ["Unia Tarnów"]
    assert w["nieodczytane"] == ["Wisła Sandomierz 8 2 2 4 812", "Sokół 8 2 2 4 812 7"]
    z = tabela_zdjecie.parsuj("Wisła Sandomierz 8 2 2 4 812 4\n")["wiersze"]      # jest różnica bramek (8 - 12 = -4)
    assert (z[0]["gz"], z[0]["gs"]) == (8, 12)


def test_tabela_zlepione_gole_odzyskane_z_roznicy_bramek():
    w = tabela_zdjecie.parsuj(
        "1. W AlwaysReady 14 11 2 1 419 32 35\n"          # 41:9, bo 41 - 9 = 32 (4:19 nie pasuje)
        "3. |B] The Strongest 14 9 4 1 3517 18 31\n"
        "7. & Real Potosi 14 7 4 3 208 12 25\n"
        "5. ($ Aurora 14 4 6 4 1517 2 18\n"                # zgubiony minus: 15:17
        "15. @ Real Oruro 14 4 2 8 2034 -14 14\n"
        "1. @ Bolivar 14 9 2 3 2714 13 «29\n"
        "8. [&% Blooming 14 6 7 1 23:7 16 26\n"
        "9. Unia 8 5 2 1 21 1 17\n"                        # gole w osobnych kolumnach: 21:1, a nie 2:1 (5 zwycięstw)
        "10. Orzeł 8 5 2 1 14 6 8 17\n"
        "11. Sokół 14 4 4 6 2225 9 16\n")                  # różnica nie pasuje do żadnego podziału
    assert [";".join(str(v) for v in x.values()) for x in w["wiersze"]] == [
        "AlwaysReady;14;11;2;1;41;9", "The Strongest;14;9;4;1;35;17", "Real Potosi;14;7;4;3;20;8", "Aurora;14;4;6;4;15;17",
        "Real Oruro;14;4;2;8;20;34", "Bolivar;14;9;2;3;27;14", "Blooming;14;6;7;1;23;7", "Unia;8;5;2;1;21;1", "Orzeł;8;5;2;1;14;6"]
    assert w["nieodczytane"] == ["11. Sokół 14 4 4 6 2225 9 16"]


def test_dwa_odczyty_zostaje_lepszy(monkeypatch):
    from aplikacja import zrzut
    monkeypatch.setattr(zrzut, "powieksz", lambda obraz, razy=3: b"duzy")
    monkeypatch.setattr(zrzut, "odczytaj", lambda obraz, cfg=None: "a\nb\nc" if obraz == b"duzy" else "a\nb")
    assert zrzut.odczytaj_najlepiej(b"maly", None, lambda t: len(t.splitlines())) == "a\nb\nc"
    assert zrzut.odczytaj_najlepiej(b"maly", None, lambda t: 1) == "a\nb"                  # remis: oryginalny
    monkeypatch.setattr(zrzut, "powieksz", lambda obraz, razy=3: None)                      # nie da się powiększyć
    assert zrzut.odczytaj_najlepiej(b"maly", None, lambda t: len(t)) == "a\nb"
    assert zrzut.powieksz(b"to nie jest obraz") is None
