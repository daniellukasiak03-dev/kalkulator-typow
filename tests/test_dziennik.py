"""Etap 4: dziennik typów, rozliczanie z wyniku, bilans po podatku, kalibracja, archiwum prognoz. Bez internetu."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from dane import baza
from dziennik import archiwum, wpisy
from model import rynki
from model.symulacja import symuluj_kosz, symuluj_poisson
from tests.test_aplikacja import Q, klient  # noqa: F401  (ta sama sztuczna liga i serwer)
from tests.test_model import prog_kosz, prog_pilka


def test_kazdy_typ_da_sie_odtworzyc_z_kodu():
    hokej = prog_pilka(lg=3.0, la=2.8, udzialy_okresow=np.array([0.31, 0.35, 0.34]), dogr_gosp=0.52, udzial_karnych=0.3)
    for sym in (symuluj_poisson(prog_pilka(), "pilka", 4000, np.random.default_rng(1)),
                symuluj_poisson(hokej, "hokej", 4000, np.random.default_rng(1)),
                symuluj_kosz(prog_kosz(), 4000, np.random.default_rng(1))):
        for t in rynki.wszystkie_rynki(sym):
            u = rynki.typ_z_kodu(sym, t.kod)
            assert u.nazwa == t.nazwa and (u.wygrana == t.wygrana).all()
    for zly in ("reg:cos", "t1:1", "reg:suma>abc", "reg:hcp1(2.5)", "bzdura"):
        with pytest.raises(ValueError):
            rynki.typ_z_kodu(sym, zly)


def test_rozliczenie_z_prawdziwego_wyniku():
    hokej = rynki.symulacja_z_wyniku("hokej", 6, 5, 5, 5, [2, 2, 1], [1, 2, 2])       # 5:5, wygrana po karnych
    oczekiwane = {"reg:X": "wygrany", "reg:1": "przegrany", "mecz:zw1": "wygrany", "mecz:zw2": "przegrany",
                  "reg:suma>9.5": "wygrany", "reg:suma<10.5": "wygrany", "mecz:suma>10.5": "wygrany",
                  "reg:hcp1(+0)": "zwrot", "reg:hcp2(+1.5)": "wygrany", "t1:1": "wygrany", "t3:2": "wygrany",
                  "reg:dnb1": "zwrot", "reg:roznica1[1]": "przegrany"}
    assert {k: rynki.rozstrzygnij(hokej, k) for k in oczekiwane} == oczekiwane
    kosz = rynki.symulacja_z_wyniku("koszykowka", 119, 123, 109, 109, [35, 19, 29, 26], [31, 25, 23, 30])   # dogrywka
    oczekiwane = {"mecz:zw2": "wygrany", "reg:X": "wygrany", "mecz:hcp1(+4)": "zwrot", "mecz:hcp1(+4.5)": "wygrany",
                  "mecz:suma>241.5": "wygrany", "1p:suma<110.5": "wygrany", "k1:hcp1(-3.5)": "wygrany",
                  "mecz:roznica2[1-5]": "wygrany", "mecz:roznica2[6-10]": "przegrany"}
    assert {k: rynki.rozstrzygnij(kosz, k) for k in oczekiwane} == oczekiwane
    bez_polow = rynki.symulacja_z_wyniku("pilka", 2, 1, 2, 1, None, None)
    assert rynki.rozstrzygnij(bez_polow, "reg:obie_tak") == "wygrany"
    with pytest.raises(ValueError):
        rynki.rozstrzygnij(bez_polow, "1p:1")                    # połowy nie ma w danych: nie zgadujemy
    with pytest.raises(ValueError):
        rynki.symulacja_z_wyniku("pilka", 2, 1, 2, 1, [1, 0], [0, 1])


def _wynik(con, pg=(1, 1), pa=(0, 1)):
    """Mecz z terminarza (Alfa-Sigma) kończy się 2:1, do przerwy 1:0."""
    plan = con.execute("SELECT * FROM terminarz WHERE id='t:plan:1'").fetchone()
    baza.zapisz_mecze(con, [dict(id="t:plan:1", dyscyplina="pilka", liga=plan["liga"], sezon=plan["sezon"], data=plan["data"],
                                 gospodarz="Alfa", gosc="Sigma", pkt_g=sum(pg), pkt_a=sum(pa), reg_g=sum(pg), reg_a=sum(pa),
                                 okresy_g=list(pg), okresy_a=list(pa), zakonczenie="REG", typ="zasadniczy", staty={},
                                 zrodlo="test")])


def test_dziennik_zapis_rozliczenie_i_bilans(klient):
    typy = [("reg:1", 2.0, 100), ("reg:suma>3.5", 1.9, 50), ("reg:hcp1(-1)", 2.5, 40), ("1p:suma<1.5", None, None)]
    for kod, kurs, stawka in typy:
        assert klient.post("/api/dziennik", json={**Q, "kod": kod, "kurs": kurs, "stawka": stawka,
                                                  "bukmacher": "Testowy"}).status_code == 200
    d = klient.get("/api/dziennik").json()
    p_modelu = {w["kod"]: w["p"] for w in d["wpisy"]}
    tabela = {t["kod"]: t["p"] for t in klient.get("/api/mecz", params=Q).json()["typy"]}
    assert p_modelu["reg:1"] == tabela["reg:1"] and p_modelu["1p:suma<1.5"] == tabela["1p:suma<1.5"]
    assert d["podsumowanie"]["otwarte"] == 4 and d["podsumowanie"]["bilans"] == 0 and d["kalibracja"] == []

    _wynik(baza.polacz())
    d = klient.get("/api/dziennik").json()
    w = {x["kod"]: x for x in d["wpisy"]}
    assert {k: x["wynik"] for k, x in w.items()} == {"reg:1": "wygrany", "reg:suma>3.5": "przegrany",
                                                     "reg:hcp1(-1)": "zwrot", "1p:suma<1.5": "wygrany"}
    assert w["reg:1"]["zysk"] == pytest.approx(100 * 0.88 * 2.0 - 100)          # 12% podatku od stawki
    assert w["reg:suma>3.5"]["zysk"] == -50 and w["reg:hcp1(-1)"]["zysk"] == 0 and w["1p:suma<1.5"]["zysk"] is None
    assert w["reg:1"]["wynik_meczu"] == "2:1" and w["reg:1"]["p"] == p_modelu["reg:1"]   # szansa z chwili zapisu zostaje
    s = d["podsumowanie"]
    assert (s["rozstrzygniete"], s["trafione"], s["zwroty"], s["otwarte"]) == (3, 2, 1, 0)
    assert s["bilans"] == pytest.approx(76 - 50) and s["obrot"] == 190
    assert s["oczekiwane_trafienia"] == pytest.approx(p_modelu["reg:1"] + p_modelu["reg:suma>3.5"] + p_modelu["1p:suma<1.5"])
    assert sum(k["n"] for k in d["kalibracja"]) == 3 and sum(k["trafione"] for k in d["kalibracja"]) == 2

    # ręczny wynik wygrywa z automatycznym i zostaje po kolejnym rozliczeniu; cofnięcie wraca do wyniku meczu
    nr = w["reg:1"]["id"]
    klient.post(f"/api/dziennik/{nr}/wynik", json={"wynik": "przegrany"})
    x = next(x for x in klient.get("/api/dziennik").json()["wpisy"] if x["id"] == nr)
    assert (x["wynik"], x["wynik_reczny"], x["zysk"]) == ("przegrany", 1, -100)
    klient.post(f"/api/dziennik/{nr}/wynik", json={"wynik": None})
    x = next(x for x in klient.get("/api/dziennik").json()["wpisy"] if x["id"] == nr)
    assert (x["wynik"], x["wynik_reczny"]) == ("wygrany", 0)
    klient.post(f"/api/dziennik/{nr}/zmien", json={"kurs": 3.0, "stawka": 10, "bukmacher": "Inny", "notatka": "n"})
    x = next(x for x in klient.get("/api/dziennik").json()["wpisy"] if x["id"] == nr)
    assert x["zysk"] == pytest.approx(10 * 0.88 * 3 - 10) and x["p"] == p_modelu["reg:1"]
    assert klient.post(f"/api/dziennik/{nr}/usun", json={}).json()["usunieto"] == 1


def test_dziennik_odrzuca_zle_wpisy_i_typy_po_fakcie(klient):
    for zle in ({"kod": "reg:1", "kurs": 1.0}, {"kod": "reg:1", "stawka": -5}, {"kod": "reg:bzdura"}, {"kod": "k1:1"}):
        odp = klient.post("/api/dziennik", json={**Q, **zle})
        assert odp.status_code == 400 and odp.json()["blad"]
    assert klient.post("/api/dziennik/1/wynik", json={"wynik": "może"}).status_code == 400
    _wynik(baza.polacz())
    odp = klient.post("/api/dziennik", json={**Q, "kod": "reg:1"})
    assert odp.status_code == 400 and "po fakcie" in odp.json()["blad"]
    assert klient.get("/api/dziennik").json()["wpisy"] == []


def test_typ_bez_wyniku_czesci_gry_czeka_na_reczne_rozliczenie(klient):
    klient.post("/api/dziennik", json={**Q, "kod": "1p:1"})
    con = baza.polacz()
    plan = con.execute("SELECT * FROM terminarz WHERE id='t:plan:1'").fetchone()
    baza.zapisz_mecze(con, [dict(id="t:plan:1", dyscyplina="pilka", liga=plan["liga"], sezon=plan["sezon"], data=plan["data"],
                                 gospodarz="Alfa", gosc="Sigma", pkt_g=2, pkt_a=1, reg_g=2, reg_a=1, zakonczenie="REG",
                                 typ="zasadniczy", staty={}, zrodlo="test")])          # źródło nie podało połów
    w = klient.get("/api/dziennik").json()["wpisy"][0]
    assert w["wynik"] is None and w["wynik_meczu"] == "2:1"


def test_kalibracja_koszyki():
    k = wpisy.kalibracja([(0.75, True), (0.72, False), (0.78, True), (0.91, True), (1.0, True)])
    assert [(x["od"], x["n"], x["trafione"]) for x in k] == [(0.7, 3, 2), (0.9, 2, 2)]
    assert k[0]["model"] == pytest.approx(0.75) and k[0]["weszlo"] == pytest.approx(2 / 3)


def test_archiwum_zapisuje_przed_meczem_i_rozlicza_po(klient):
    con = archiwum.polacz()
    r = archiwum.zapisz_prognozy(con)
    assert r == {"prognozy zapisane": 1, "prognozy pominięte": []}       # mecz, który zaczął się 5 godzin temu, pominięty
    assert archiwum.rozlicz_prognozy(con) == {"prognozy rozliczone": 0}
    k = archiwum.kalibracja(con)
    assert (k["zapisane"], k["rozliczone"], k["tabele"]) == (1, 0, [])
    _wynik(con)
    assert archiwum.rozlicz_prognozy(con) == {"prognozy rozliczone": 1}
    assert archiwum.rozlicz_prognozy(con) == {"prognozy rozliczone": 0}
    k = archiwum.kalibracja(con)
    razem = k["tabele"][0]
    assert [t["nazwa"] for t in k["tabele"]] == ["razem", "pilka"] and razem["mecze"] == 1
    n = sum(x["n"] for x in razem["kosze"])
    assert 60 <= n <= 80                                                # 80 typów bez tych, które dały zwrot
    sym = wpisy.symulacja_meczu(con.execute("SELECT * FROM mecze WHERE id='t:plan:1'").fetchone())
    import json
    import zlib
    kody = json.loads(zlib.decompress(con.execute("SELECT typy FROM prognozy").fetchone()[0]))
    wyniki = [rynki.rozstrzygnij(sym, kod) for kod in kody]
    assert len(kody) == 80 and n == sum(w != "zwrot" for w in wyniki)
    assert sum(x["trafione"] for x in razem["kosze"]) == wyniki.count("wygrany")
    assert sum(x["model"] * x["n"] for x in razem["kosze"]) == pytest.approx(
        sum(p for (kod, p), w in zip(kody.items(), wyniki) if w != "zwrot"), abs=1e-6)
    assert archiwum.zapisz_prognozy(con, teraz=datetime.now(timezone.utc) + timedelta(days=30))["prognozy zapisane"] == 0
