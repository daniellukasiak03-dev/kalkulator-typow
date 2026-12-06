"""Koszykówka z samych wyników i nowe ligi piłkarskie (sezon z kolumny Season). Bez internetu."""
from datetime import date, timedelta

import numpy as np
import pytest

import licz
from aplikacja import obliczenia
from dane import baza
from model import rynki
from model.sila import dopasuj_kosz
from model.symulacja import symuluj_kosz
from sprawdzenie import dane_testowe
from zrodla import pilka_csv, wlasne


def _csv(n=260, kwarty=False, ziarno=5):
    rng = np.random.default_rng(ziarno)
    sila = {"Astoria": 8.0, "Bryza": 3.0, "Czarni": 0.0, "Dziki": -3.0, "Enea": -8.0}
    wiersze, dzien = ["data;gospodarz;gosc;wynik;kwarty;po4"], date.today() - timedelta(days=n + 5)
    for i in range(n):
        g, a = rng.choice(list(sila), 2, replace=False)
        kg = rng.poisson(20 + (sila[g] + 3) / 8, 4)
        ka = rng.poisson(20 + sila[a] / 8, 4)
        kg[0] += kg.sum() == ka.sum()                       # bez remisów po 4 kwartach
        wiersze.append(f"{dzien + timedelta(days=i)};{g};{a};{kg.sum()}:{ka.sum()};"
                       f"{' '.join(f'{x}:{y}' for x, y in zip(kg, ka)) if kwarty else ''};")
    return "\n".join(wiersze)


@pytest.fixture
def con(tmp_path, monkeypatch):
    sciezka = tmp_path / "test.sqlite"
    prawdziwe = baza.polacz
    monkeypatch.setattr(baza, "polacz", lambda s=None: prawdziwe(s or sciezka))
    obliczenia._pamiec.clear()
    return baza.polacz()


def test_wiersz_koszykarski_kwarty_dogrywka_i_bledy():
    n = "data;gospodarz;gosc;wynik;kwarty;po4;zakonczenie\n"
    mecze, bledy = wlasne.parsuj(
        n + "2026-11-01;A;B;88:81;20:18 25:22 19:24 24:17;;\n"
            "2026-11-02;A;B;95:90;20:20 20:20 20:20 22:22 13:8;;\n"
            "2026-11-03;B;A;90:86;;80:80;OT\n"
            "2026-11-04;A;B;80:80;;;\n"                           # remis
            "2026-11-05;A;B;88:81;20:18 25:22 19:24 20:17;;\n"    # kwarty nie sumują się do wyniku
            "2026-11-06;A;B;90:86;;;OT\n",                        # dogrywka bez wyniku po 4 kwartach
        "Liga K", "koszykowka", 40)
    assert len(mecze) == 3 and len(bledy) == 3
    a, b, c = mecze
    assert (a["reg_g"], a["reg_a"], a["zakonczenie"], a["okresy_g"], a["staty"]) == (88, 81, "REG", [20, 25, 19, 24], {"dogrywki": 0, "minuty": 40})
    assert (b["reg_g"], b["reg_a"], b["pkt_g"], b["zakonczenie"], b["staty"]["dogrywki"]) == (82, 82, 95, "OT", 1)
    assert (c["reg_g"], c["reg_a"], c["okresy_g"], c["zakonczenie"]) == (80, 80, None, "OT")


def test_liga_z_samych_wynikow_liczy_caly_mecz_bez_kwart(con):
    mecze, bledy = wlasne.parsuj(_csv(), "Liga K", "koszykowka", 40)
    assert not bledy
    baza.zapisz_mecze(con, mecze)
    df = dane_testowe.wczytaj("Liga K")
    assert df["pos"].notna().all() and df["tempo48"].nunique() == 1 and df["minuty"].iloc[0] == 40
    sila = dopasuj_kosz(df, date.today().isoformat(), 120, 3.0)
    assert not sila.kwarty
    assert sila.atak[sila.indeks["Astoria"]] - sila.obrona[sila.indeks["Astoria"]] > \
        sila.atak[sila.indeks["Enea"]] - sila.obrona[sila.indeks["Enea"]]
    p = sila.prognoza("Astoria", "Enea")
    sym = symuluj_kosz(p, 4000, np.random.default_rng(1))
    assert sym.okresy_g.shape == (4000, 1) and not rynki.ma_okres(sym, "k1") and rynki.ma_okres(sym, "mecz")
    assert 150 < (sym.okresy_g + sym.okresy_a).mean() < 175 and (sym.okresy_g > sym.okresy_a).mean() > 0.6
    wynik = licz.policz("Liga K", "Astoria", "Enea", n=3000, ziarno=1)
    assert wynik[0].okresy_g.shape[1] == 1 and wynik[1].poprawki == {}


def test_liga_z_kwartami_ma_rynki_kwart(con):
    baza.zapisz_mecze(con, wlasne.parsuj(_csv(kwarty=True), "Liga K", "koszykowka", 40)[0])
    sila = dopasuj_kosz(dane_testowe.wczytaj("Liga K"), date.today().isoformat(), 120, 3.0)
    assert sila.kwarty and abs(sila.profil_kwart.sum() - 1) < 1e-9
    sym = symuluj_kosz(sila.prognoza("Bryza", "Dziki"), 2000, np.random.default_rng(1))
    assert sym.okresy_g.shape == (2000, 4) and rynki.ma_okres(sym, "k1")


def test_czynniki_tylko_w_nba_i_nhl_chyba_ze_liga_wlaczy_je_sama():
    cfg = {"model": {"koszykowka": {"poprawki": ["b2b", "forma"], "grzbiet": 3.0},
                     "liga": {"Liga Z": {"poprawki": ["b2b"]}}}}
    assert baza.parametry_modelu(cfg, "koszykowka", "NBA")["poprawki"] == ["b2b", "forma"]
    assert baza.parametry_modelu(cfg, "koszykowka", "Liga K")["poprawki"] == []
    assert baza.parametry_modelu(cfg, "koszykowka", "Liga Z")["poprawki"] == ["b2b"]


def test_nowa_liga_pilkarska_sezon_z_kolumny_season():
    tresc = ("Country,League,Season,Date,Time,Home,Away,HG,AG,Res\n"
             "Norway,Eliteserien,2026,14/03/2026,17:00,Brann,Molde,2,1,H\n"
             "Norway,Eliteserien,2026,30/11/2026,17:00,Molde,Brann,0,0,D\n"
             "Poland,Ekstraklasa,2025/2026,10/03/2026,18:00,Lech,Legia,1,1,D\n"
             "Norway,Eliteserien,2022,10/04/2022,17:00,Brann,Molde,1,0,H\n").encode()
    mecze = pilka_csv.parsuj_dodatkowa(tresc, "NOR", "Norwegia Eliteserien", 2023)
    assert [(m["data"], m["sezon"]) for m in mecze] == [("2026-03-14", 2026), ("2026-11-30", 2026), ("2026-03-10", 2025)]
    cfg = {"pilka": {"kalendarzowe": ["Norwegia Eliteserien"]}}
    assert pilka_csv.sezon_meczu("Norwegia Eliteserien", "2027-04-01", cfg) == 2027
    assert pilka_csv.sezon_meczu("Ekstraklasa", "2027-04-01", cfg) == 2026


def test_wynik_koszykarski_ze_strony_tabela_i_cofniecie(con):
    baza.zapisz_mecze(con, wlasne.parsuj(_csv(n=40), "Liga K", "koszykowka", 48)[0])
    dzis = date.today().isoformat()
    term, bledy = wlasne.parsuj_terminarz(
        f"data;gospodarz;gosc\n{dzis};Astoria;Enea\n{dzis};Bryza;Dziki\n{dzis};Czarni;Enea\n", "Liga K", "koszykowka")
    assert not bledy and wlasne.zapisz_terminarz(con, "Liga K", term) == 3
    t = obliczenia.tabela("Liga K")
    assert t["wlasna"] and t["minuty"] == 48 and len(t["do_wpisania"]) == 3 and t["z_kwartami"] == 0
    assert [l for l in obliczenia.ligi() if l["liga"] == "Liga K"][0]["wlasna"]
    przed = {d["druzyna"]: d["razem"] for d in t["druzyny"]}
    a, b, c = (m["id"] for m in t["do_wpisania"])

    obliczenia.wpisz_wynik(a, "88:81", None, "20:18 25:22 19:24 24:17", None)
    obliczenia.wpisz_wynik(b, " 95-90 ", None, None, "82:82")
    for zly in (("80:80", None, None), ("88:81", "20:18 25:22 19:24 20:17", None), ("abc", None, None), ("90:86", None, "80:79")):
        with pytest.raises(obliczenia.Blad):
            obliczenia.wpisz_wynik(c, zly[0], None, zly[1], zly[2])
    t = obliczenia.tabela("Liga K")
    po = {d["druzyna"]: d["razem"] for d in t["druzyny"]}
    assert len(t["do_wpisania"]) == 1 and t["z_kwartami"] == 1
    assert po["Astoria"]["z"] == przed["Astoria"]["z"] + 1 and po["Astoria"]["gz"] == przed["Astoria"]["gz"] + 88
    assert po["Bryza"]["z"] == przed["Bryza"]["z"] + 1 and po["Bryza"]["gz"] == przed["Bryza"]["gz"] + 95   # z dogrywką
    assert po["Dziki"]["p"] == przed["Dziki"]["p"] + 1 and all(x["r"] == 0 for x in po.values())
    proc = [x["z"] / x["m"] for x in (d["razem"] for d in t["druzyny"])]
    assert proc == sorted(proc, reverse=True)
    m = con.execute("SELECT * FROM mecze WHERE id=?", (b,)).fetchone()
    assert (m["pkt_g"], m["reg_g"], m["reg_a"], m["zakonczenie"]) == (95, 82, 82, "OT") and '"minuty": 48' in m["staty"]

    obliczenia.wpisz_wynik(a, "70:75", None, None, None)          # poprawka wpisanego wyniku
    assert con.execute("SELECT pkt_g, okresy_g FROM mecze WHERE id=?", (a,)).fetchone()[:] == (70, None)
    obliczenia.cofnij_wynik(a)
    assert len(obliczenia.tabela("Liga K")["do_wpisania"]) == 2


def test_wlasna_liga_koszykarska_z_samym_terminarzem(con):
    dzis = date.today().isoformat()
    term, _ = wlasne.parsuj_terminarz(f"data;gospodarz;gosc\n{dzis};Astoria;Enea\n", "Liga N", "koszykowka")
    wlasne.zapisz_terminarz(con, "Liga N", term)
    liga = [l for l in obliczenia.ligi() if l["liga"] == "Liga N"][0]
    assert liga["wlasna"] and liga["dyscyplina"] == "koszykowka" and liga["mecze"] == 0
    t = obliczenia.tabela("Liga N")
    assert t["druzyny"] == [] and t["minuty"] == 40 and len(t["do_wpisania"]) == 1
    obliczenia.wpisz_wynik(t["do_wpisania"][0]["id"], "77:70", None, None, None)
    assert [d["druzyna"] for d in obliczenia.tabela("Liga N")["druzyny"]] == ["Astoria", "Enea"]


def test_wynik_hokejowy_ze_strony_tabela_i_punktacja(con, monkeypatch):
    dzis = date.today().isoformat()
    historia = "data;gospodarz;gosc;wynik;zakonczenie\n2026-10-01;Orly;Rysie;4:1;REG\n2026-10-02;Rysie;Wilki;2:3;SO\n"
    mecze, bledy = wlasne.parsuj(historia, "Liga H", "hokej")
    assert not bledy and baza.zapisz_mecze(con, mecze) == 2
    term, bledy = wlasne.parsuj_terminarz(f"data;gospodarz;gosc\n{dzis};Orly;Wilki\n{dzis};Wilki;Rysie\n", "Liga H", "hokej")
    assert not bledy and wlasne.zapisz_terminarz(con, "Liga H", term) == 2
    t = obliczenia.tabela("Liga H")
    assert t["wlasna"] and t["pkt_zwyciestwo"] == 3 and len(t["do_wpisania"]) == 2
    a, b = (m["id"] for m in t["do_wpisania"])
    for zly in (("2:2", "REG"), ("5:2", "OT"), ("3:2", "XX"), ("trzy", "REG")):
        with pytest.raises(obliczenia.Blad):
            obliczenia.wpisz_wynik(a, zly[0], None, None, None, zly[1])
    obliczenia.wpisz_wynik(a, "3:2", None, None, None, "OT")
    obliczenia.wpisz_wynik(b, "1:5", None, None, None, None)
    m = con.execute("SELECT * FROM mecze WHERE id=?", (a,)).fetchone()
    assert (m["pkt_g"], m["pkt_a"], m["reg_g"], m["reg_a"], m["zakonczenie"]) == (3, 2, 2, 2, "OT")
    t = obliczenia.tabela("Liga H")
    r = {d["druzyna"]: d["razem"] for d in t["druzyny"]}
    # Orły: 4:1 i 3:2 po dogrywce; Wilki: 3:2 po karnych, 2:3 po dogrywce, 1:5; Rysie: 1:4, 2:3 po karnych, 5:1
    assert (r["Orly"]["z"], r["Orly"]["zd"], r["Orly"]["pkt"], r["Orly"]["gz"], r["Orly"]["gs"]) == (1, 1, 5, 7, 3)
    assert (r["Wilki"]["zd"], r["Wilki"]["pd"], r["Wilki"]["p"], r["Wilki"]["pkt"]) == (1, 1, 1, 3)
    assert (r["Rysie"]["z"], r["Rysie"]["pd"], r["Rysie"]["p"], r["Rysie"]["pkt"]) == (1, 1, 1, 4)
    assert [d["druzyna"] for d in t["druzyny"]] == ["Orly", "Rysie", "Wilki"] and all(x["r"] == 0 for x in r.values())
    assert t["wpisane"][0]["zakonczenie"] in ("OT", "REG") and not t["do_wpisania"]

    prawdziwa = baza.konfiguracja
    monkeypatch.setattr(baza, "konfiguracja", lambda: {**prawdziwa(), "tabele": {"hokej_2pkt": ["Liga H"]}})
    r = {d["druzyna"]: d["razem"]["pkt"] for d in obliczenia.tabela("Liga H")["druzyny"]}
    assert r == {"Orly": 4, "Wilki": 3, "Rysie": 3}
    obliczenia.cofnij_wynik(a)
    assert len(obliczenia.tabela("Liga H")["do_wpisania"]) == 1


def test_dopisanie_i_usuniecie_meczu_spoza_terminarza(con):
    dzis, jutro = date.today().isoformat(), (date.today() + timedelta(days=1)).isoformat()
    mecze, _ = wlasne.parsuj("data;gospodarz;gosc;wynik\n2026-10-01;Orly;Rysie;4:1\n2026-10-02;Rysie;Wilki;2:1\n", "Liga H", "hokej")
    baza.zapisz_mecze(con, mecze)
    a = obliczenia.dodaj_mecz("Liga H", dzis, "Orly", "Wilki", None)["id"]
    b = obliczenia.dodaj_mecz("Liga H", date.today().strftime("%d.%m.%Y"), "Wilki", "Rysie", "18:30")["id"]
    c = obliczenia.dodaj_mecz("Liga H", jutro, "Rysie", "Orly", None)["id"]
    t = obliczenia.tabela("Liga H")
    assert [m["id"] for m in t["do_wpisania"]] == [a, b] and [m["id"] for m in t["przyszle"]] == [c]
    assert t["druzyny_ligi"] == ["Orly", "Rysie", "Wilki"] and t["do_wpisania"][1]["start_utc"].endswith("Z")
    for zly in ((dzis, "Orly", "Wilki"),              # już jest w terminarzu
                ("2026-10-01", "Orly", "Rysie"),      # ma już wynik
                (dzis, "Orly", "Orly"), (dzis, "Orly", "Sokoly"), ("kiedys", "Orly", "Rysie")):
        with pytest.raises(obliczenia.Blad):
            obliczenia.dodaj_mecz("Liga H", *zly, None)
    with pytest.raises(obliczenia.Blad):
        obliczenia.dodaj_mecz("Liga H", dzis, "Rysie", "Wilki", "25:99")
    with pytest.raises(obliczenia.Blad):
        obliczenia.dodaj_mecz("Nie ma takiej", dzis, "Orly", "Rysie", None)
    obliczenia.wpisz_wynik(a, "3:2", None, None, None, "SO")
    obliczenia.usun_mecz(c)
    t = obliczenia.tabela("Liga H")
    assert [m["id"] for m in t["do_wpisania"]] == [b] and t["przyszle"] == [] and t["wpisane"][0]["id"] == a
    for zly in (a, c, "nie-ma"):                       # mecz z wynikiem, już usunięty, nieistniejący
        with pytest.raises(obliczenia.Blad):
            obliczenia.usun_mecz(zly)


def test_meczu_nie_dopisze_sie_do_ligi_ze_zrodla(con):
    baza.zapisz_mecze(con, [dict(id="x1", dyscyplina="hokej", liga="NHL", sezon=2026, data="2026-10-01", gospodarz="A", gosc="B",
                                 pkt_g=3, pkt_a=1, reg_g=3, reg_a=1, zakonczenie="REG", typ="zasadniczy", neutralny=0, zrodlo="nhl")])
    with pytest.raises(obliczenia.Blad):
        obliczenia.dodaj_mecz("NHL", date.today().isoformat(), "A", "B", None)


def test_nowa_druzyna_dodawana_razem_z_meczem(con):
    dzis = date.today().isoformat()
    mecze, _ = wlasne.parsuj("data;gospodarz;gosc;wynik\n2026-10-01;Orly;Rysie;4:1\n2026-10-02;Rysie;Wilki;2:1\n", "Liga H", "hokej")
    baza.zapisz_mecze(con, mecze)
    for zly in (("Orly", "Sokoly", []),                 # nowa nazwa bez wyraźnej zgody
                ("Orly", "sokoly ", ["Sokoly"]),        # zgoda dotyczy innej nazwy
                ("Orly", "wilki", ["wilki"]), ("Orly", "Rysie", ["Rysie"]), ("Orly", "Sokoly", [""])):
        with pytest.raises(obliczenia.Blad):
            obliczenia.dodaj_mecz("Liga H", dzis, zly[0], zly[1], None, zly[2])
    a = obliczenia.dodaj_mecz("Liga H", dzis, "Orly", " Sokoly ", None, [" Sokoly "])["id"]
    t = obliczenia.tabela("Liga H")
    assert t["druzyny_ligi"] == ["Orly", "Rysie", "Sokoly", "Wilki"] and t["do_wpisania"][0]["gosc"] == "Sokoly"
    obliczenia.dodaj_mecz("Liga H", dzis, "Sokoly", "Wilki", None)          # druga raz już jako znana
    obliczenia.wpisz_wynik(a, "2:5", None, None, None, None)
    assert "Sokoly" in [d["druzyna"] for d in obliczenia.tabela("Liga H")["druzyny"]]


TABELA = ("druzyna;m_dom;z_dom;r_dom;p_dom;gz_dom;gs_dom;m_wyj;z_wyj;r_wyj;p_wyj;gz_wyj;gs_wyj\n"
          "Unia;1;1;0;0;2;0;1;0;1;0;1;1\nOrzel;1;0;1;0;1;1;1;0;0;1;0;2\n")


def test_zalozenie_ligi_pilkarskiej_z_tabeli_wynikow_i_terminarza(con):
    w = obliczenia.zaloz_lige("  IV   liga ", "pilka", 40, TABELA, "2026-11-20", "data;gospodarz;gosc;wynik\n2026-11-27;Unia;Orzel;3:1\n",
                              "data;godzina;gospodarz;gosc\n2026-12-01;18:30;Orzel;Unia\n2027-03-01;;Unia;Orzel\n")
    assert (w["liga"], w["druzyny"], w["tabela"], w["wyniki"], w["terminarz"]) == ("IV liga", 2, 2, 1, 2)
    t = obliczenia.tabela("IV liga")
    assert t["wlasna"] and t["stan_tabeli_startowej"] == "2026-11-20" and t["druzyny"][0]["razem"]["pkt"] == 7
    assert len(t["do_wpisania"]) == 1 and len(t["przyszle"]) == 1
    assert [l for l in obliczenia.ligi() if l["liga"] == "IV liga"][0]["wlasna"]
    with pytest.raises(obliczenia.Blad, match="już istnieje"):
        obliczenia.zaloz_lige("iv liga", "pilka", 40, TABELA, "2026-11-20", "", "")
    assert obliczenia.usun_lige("IV liga")["mecze"] == 1
    with pytest.raises(obliczenia.Blad):
        obliczenia.tabela("IV liga")
    with pytest.raises(obliczenia.Blad):
        obliczenia.usun_lige("IV liga")


def test_zalozenie_ligi_wszystko_albo_nic(con):
    zle = [
        ("pilka", TABELA, "", "", "", "na który tabela jest aktualna"),
        ("pilka", TABELA.replace("Unia;1;1;0;0;2;0", "Unia;1;1;0;0;3;0"), "2026-11-20", "", "", "tabela się nie zgadza"),
        ("pilka", "", "", "", "", "wklej przynajmniej jedno"),
        ("koszykowka", TABELA, "2026-11-20", "", "", "tylko w piłce i hokeju"),
        ("hokej", "", "", "data;gospodarz;gosc;wynik\n2026-11-27;Unia;Orzel;3:3\n2026-11-28;Orzel;Unia;2:1\n", "", "wyniki: wiersz 2"),
        ("pilka", "", "", "data;gospodarz;gosc;wynik\n2026-11-27;Unia;Orzel;3:1\n", "data;gospodarz;gosc\n2026-12-12;Unia;Orzeł\n", "nieznana drużyna"),
        ("pilka", "", "", "data;gospodarz;gosc;wynik\n2026-11-27;Unia;Orzel;3:1\n", "data;gospodarz;gosc\n2026-11-27;Unia;Orzel\n", "jest też w wynikach"),
        ("pilka", TABELA, "2026-11-20", "", "data;gospodarz;gosc\n2026-11-15;Unia;Orzel\n", "stan tabeli"),
        ("pilka", "", "", "", "data;gospodarz;gosc\n2026-12-12;Unia;Orzel\n2026-12-13;unia;Orzel\n", "wielkością liter"),
        ("koszykowka", "", "", "data;gospodarz;gosc;wynik\n2026-11-27;Unia;Orzel;80:80\n", "", "remisu"),
        ("pilka", "", "", "gospodarz;gosc\nUnia;Orzel\n", "", "brak kolumny"),
    ]
    for dysc, tab, stan, wyn, term, czego in zle:
        with pytest.raises(obliczenia.Blad, match=czego):
            obliczenia.zaloz_lige("Liga X", dysc, 40, tab, stan, wyn, term)
        assert con.execute("SELECT (SELECT COUNT(*) FROM mecze) + (SELECT COUNT(*) FROM terminarz) + (SELECT COUNT(*) FROM tabele_startowe)").fetchone()[0] == 0
    with pytest.raises(obliczenia.Blad, match="nazwę ligi"):
        obliczenia.zaloz_lige("  ", "pilka", 40, "", "", "data;gospodarz;gosc;wynik\n2026-11-27;Unia;Orzel;3:1\n", "")


def test_zalozenie_ligi_koszykarskiej_48_minut_z_samym_terminarzem(con):
    dzis = date.today().isoformat()
    obliczenia.zaloz_lige("Liga 48", "koszykowka", 48, "", "", "", f"data;gospodarz;gosc\n{dzis};Unia;Orzel\n")
    t = obliczenia.tabela("Liga 48")
    assert t["minuty"] == 48 and len(t["do_wpisania"]) == 1
    obliczenia.wpisz_wynik(t["do_wpisania"][0]["id"], "101:99", None, None, None)
    assert '"minuty": 48' in con.execute("SELECT staty FROM mecze WHERE liga='Liga 48'").fetchone()[0]
    obliczenia.usun_lige("Liga 48")
    obliczenia.zaloz_lige("Liga 48", "koszykowka", 40, "", "", "", f"data;gospodarz;gosc\n{dzis};Unia;Orzel\n")
    assert obliczenia.tabela("Liga 48")["minuty"] == 40


def test_ligi_ze_zrodla_nie_da_sie_usunac(con):
    baza.zapisz_mecze(con, [dict(id="x1", dyscyplina="hokej", liga="NHL", sezon=2026, data="2026-10-01", gospodarz="A", gosc="B",
                                 pkt_g=3, pkt_a=1, reg_g=3, reg_a=1, zakonczenie="REG", typ="zasadniczy", neutralny=0, zrodlo="nhl")])
    with pytest.raises(obliczenia.Blad):
        obliczenia.usun_lige("NHL")
    with pytest.raises(obliczenia.Blad, match="już istnieje"):
        obliczenia.zaloz_lige("nhl", "hokej", 40, "", "", "data;gospodarz;gosc;wynik\n2026-11-27;Unia;Orzel;3:1\n", "")
    assert con.execute("SELECT COUNT(*) FROM mecze").fetchone()[0] == 1
