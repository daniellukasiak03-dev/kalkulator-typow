"""Liga startująca z tabeli: model, zapis tabeli i terminarza, wpisywanie wyników, tabela w aplikacji. Bez internetu."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from aplikacja import obliczenia, serwer
from dane import baza
from model.sila import dopasuj_poisson
from sprawdzenie.tabela_start import tabela_z_meczow
from zrodla import wlasne

NAGLOWEK = "druzyna;m_dom;z_dom;r_dom;p_dom;gz_dom;gs_dom;m_wyj;z_wyj;r_wyj;p_wyj;gz_wyj;gs_wyj"
TABELA = NAGLOWEK + """
Orzeł;3;3;0;0;9;1;3;2;1;0;6;3
Sokół;3;2;0;1;5;4;3;1;1;1;4;4
Jastrząb;3;1;1;1;4;4;3;1;0;2;3;6
Kruk;3;0;1;2;2;6;3;0;0;3;2;7
"""


def _mecze(n=600, ziarno=3):
    rng = np.random.default_rng(ziarno)
    dr = ["A", "B", "C", "D", "E", "F"]
    sila = dict(zip(dr, [1.6, 1.3, 1.1, 0.9, 0.8, 0.6]))
    w, dzien = [], date(2025, 8, 1)
    for i in range(n):
        g, a = rng.choice(dr, 2, replace=False)
        w.append(dict(id=f"m{i}", data=(dzien + timedelta(days=i // 3)).isoformat(), gospodarz=g, gosc=a,
                      reg_g=int(rng.poisson(1.5 * sila[g] / sila[a] ** 0.5)), reg_a=int(rng.poisson(1.2 * sila[a] / sila[g] ** 0.5))))
    df = pd.DataFrame(w)
    return df.assign(pkt_g=df.reg_g, pkt_a=df.reg_a, zakonczenie="REG")


def test_sila_z_tabeli_jest_bliska_sile_z_listy_meczow():
    m = _mecze()
    dzien = "2026-06-01"
    z_meczow = dopasuj_poisson(m, dzien, 300, 8.0)
    z_tabeli = dopasuj_poisson(m.iloc[:0], dzien, 300, 8.0, start=tabela_z_meczow(m), start_dzien=m["data"].max())
    assert z_tabeli.druzyny == z_meczow.druzyny
    assert np.corrcoef(np.log(z_tabeli.atak), np.log(z_meczow.atak))[0, 1] > 0.95
    assert np.corrcoef(np.log(z_tabeli.obrona), np.log(z_meczow.obrona))[0, 1] > 0.95
    assert abs(z_tabeli.mu_g - m.reg_g.mean()) < 0.05
    p = z_tabeli.prognoza("A", "F")
    assert p.lam_g > p.lam_a and p.mecze_g > 50


def test_mecze_sprzed_dnia_tabeli_nie_licza_sie_drugi_raz():
    m = _mecze()
    stan = m["data"].iloc[300]
    tab = tabela_z_meczow(m[m["data"] <= stan])
    razem = dopasuj_poisson(m, "2026-06-01", 300, 8.0, start=tab, start_dzien=stan)
    tylko_pozniejsze = dopasuj_poisson(m[m["data"] > stan], "2026-06-01", 300, 8.0, start=tab, start_dzien=stan)
    assert np.allclose(razem.atak, tylko_pozniejsze.atak) and np.allclose(razem.mecze, tylko_pozniejsze.mecze)


def test_tabela_z_pomylka_jest_odrzucana():
    wiersze, bledy = wlasne.parsuj_tabele(TABELA)
    assert len(wiersze) == 4 and not bledy
    _, bledy = wlasne.parsuj_tabele(TABELA.replace("Orzeł;3;3;0;0;9;1", "Orzeł;3;3;0;0;8;1"))     # jeden gol mniej
    assert any("gole gospodarzy" in b for b in bledy)
    _, bledy = wlasne.parsuj_tabele(TABELA.replace("Kruk;3;0;1;2", "Kruk;3;0;1;1"))
    assert any("suma zwycięstw" in b for b in bledy)


@pytest.fixture
def klient(tmp_path, monkeypatch):
    sciezka = tmp_path / "test.sqlite"
    prawdziwe = baza.polacz
    monkeypatch.setattr(baza, "polacz", lambda s=None: prawdziwe(s or sciezka))
    obliczenia._pamiec.clear()
    con = baza.polacz()
    wczoraj, jutro = (date.today() - timedelta(days=1)).isoformat(), (date.today() + timedelta(days=1)).isoformat()
    wlasne.zapisz_tabele(con, "Liga ptaków", "pilka", (date.today() - timedelta(days=3)).isoformat(), wlasne.parsuj_tabele(TABELA)[0])
    plan, bledy = wlasne.parsuj_terminarz(f"data;godzina;gospodarz;gosc\n{wczoraj};18:00;Orzeł;Kruk\n{jutro};15:30;Sokół;Jastrząb\n",
                                          "Liga ptaków", "pilka", wlasne.druzyny_ligi(con, "Liga ptaków"))
    assert not bledy
    wlasne.zapisz_terminarz(con, "Liga ptaków", plan)
    return TestClient(serwer.app)


def test_terminarz_odrzuca_nieznana_druzyne(klient):
    _, bledy = wlasne.parsuj_terminarz("data;gospodarz;gosc\n2027-01-10;Orzel;Kruk\n", "Liga ptaków", "pilka",
                                       wlasne.druzyny_ligi(baza.polacz(), "Liga ptaków"))
    assert bledy and "nieznana drużyna" in bledy[0]


def test_liga_z_samej_tabeli_liczy_mecz_i_ostrzega(klient):
    ligi = {l["liga"]: l for l in klient.get("/api/stan").json()["ligi"]}
    assert ligi["Liga ptaków"]["wlasna"] and ligi["Liga ptaków"]["druzyny"] == ["Jastrząb", "Kruk", "Orzeł", "Sokół"]
    m = klient.get("/api/mecz", params={"liga": "Liga ptaków", "gosp": "Orzeł", "gosc": "Kruk"}).json()
    assert m["prognoza"]["gospodarz"] > m["prognoza"]["gosc"]
    assert any("startuje z tabeli" in o for o in m["ostrzezenia"])
    assert any(o["kod"] == "reg" for o in m["okresy"]) and not any(o["kod"] == "1p" for o in m["okresy"])   # brak połów w danych
    jutro = [x for x in klient.get("/api/mecze").json()["mecze"] if x["liga"] == "Liga ptaków"]
    assert [(x["gospodarz"], x["gosc"]) for x in jutro] == [("Sokół", "Jastrząb")]


def test_wpisany_wynik_zmienia_tabele_i_da_sie_cofnac(klient):
    t = klient.get("/api/tabela", params={"liga": "Liga ptaków"}).json()
    assert [d["druzyna"] for d in t["druzyny"]] == ["Orzeł", "Sokół", "Jastrząb", "Kruk"]
    assert t["druzyny"][0]["razem"] == {"m": 6, "z": 5, "r": 1, "p": 0, "gz": 15, "gs": 4, "pkt": 16}
    assert [m["gospodarz"] for m in t["do_wpisania"]] == ["Orzeł"] and t["nadchodzace"] == 1
    mid = t["do_wpisania"][0]["id"]
    assert klient.post("/api/wynik", json={"mecz_id": mid, "wynik": "0:2", "polowa": "0:3"}).status_code == 400
    assert klient.post("/api/wynik", json={"mecz_id": mid, "wynik": "0:2", "polowa": "0:1"}).status_code == 200
    t = klient.get("/api/tabela", params={"liga": "Liga ptaków"}).json()
    kruk = next(d for d in t["druzyny"] if d["druzyna"] == "Kruk")
    assert kruk["wyj"] == {"m": 4, "z": 1, "r": 0, "p": 3, "gz": 4, "gs": 7, "pkt": 3}
    assert not t["do_wpisania"] and t["wynikow_po_starcie"] == 1 and t["wpisane"][0]["reg_a"] == 2
    przed = klient.get("/api/mecz", params={"liga": "Liga ptaków", "gosp": "Sokół", "gosc": "Kruk"}).json()["prognoza"]["gosc"]
    assert klient.post("/api/wynik", json={"mecz_id": mid, "cofnij": True}).status_code == 200
    t = klient.get("/api/tabela", params={"liga": "Liga ptaków"}).json()
    assert len(t["do_wpisania"]) == 1 and t["druzyny"][0]["razem"]["m"] == 6
    po = klient.get("/api/mecz", params={"liga": "Liga ptaków", "gosp": "Sokół", "gosc": "Kruk"}).json()["prognoza"]["gosc"]
    assert przed > po          # wygrana 2:0 na wyjeździe podniosła ocenę Kruka; po cofnięciu wraca


def test_wyniku_ligi_pobieranej_nie_da_sie_wpisac_recznie(klient):
    con = baza.polacz()
    baza.zapisz_terminarz(con, "Inna", [dict(id="x:1", dyscyplina="pilka", liga="Inna", sezon=2026, data="2026-01-01",
                                             gospodarz="A", gosc="B", zrodlo="espn-pilka")], "2000-01-01")
    assert klient.post("/api/wynik", json={"mecz_id": "x:1", "wynik": "1:0"}).status_code == 400
