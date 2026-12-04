"""Etap 5: tryb live, kupon i cash-out. Bez internetu."""
import numpy as np
import pytest

from model import rynki
from model.live import StanMeczu, symuluj_live, typ_otwarty
from model.symulacja import symuluj_kosz, symuluj_poisson
from tests.test_aplikacja import Q, klient  # noqa: F401  (sztuczna liga w tymczasowej bazie)
from tests.test_model import prog_kosz, prog_pilka


def test_live_na_starcie_to_prognoza_sprzed_meczu():
    for dysc, p in (("pilka", prog_pilka()), ("hokej", prog_pilka(3.1, 2.9, udzialy_okresow=np.array([0.3, 0.35, 0.35]))),
                    ("koszykowka", prog_kosz())):
        przed = symuluj_kosz(p, 60000, np.random.default_rng(1)) if dysc == "koszykowka" else \
            symuluj_poisson(p, dysc, 60000, np.random.default_rng(1))
        live = symuluj_live(p, dysc, StanMeczu(0, 0.0, (0, 0)), 60000, np.random.default_rng(2))
        assert (live.reg_g > live.reg_a).mean() == pytest.approx((przed.reg_g > przed.reg_a).mean(), abs=0.012)
        assert (live.reg_g == live.reg_a).mean() == pytest.approx((przed.reg_g == przed.reg_a).mean(), abs=0.01)
        assert live.reg_g.mean() == pytest.approx(przed.reg_g.mean(), rel=0.01)
        assert live.reg_g.std() == pytest.approx(przed.reg_g.std(), rel=0.03)


def test_live_nie_cofa_wyniku_i_liczy_tylko_reszte():
    p = prog_pilka(1.6, 1.1)
    s = symuluj_live(p, "pilka", StanMeczu(1, 0.5, (2, 1), (1, 1)), 40000, np.random.default_rng(3))
    assert s.reg_g.min() == 2 and s.reg_a.min() == 1                       # goli nie ubywa
    assert (s.okresy_g[:, 0] == 1).all() and (s.okresy_a[:, 0] == 1).all()   # pierwsza połowa jest zamknięta
    udz = p.udzialy_okresow / p.udzialy_okresow.sum()
    assert (s.reg_g - 2).mean() == pytest.approx(1.6 * udz[1] * 0.5, rel=0.05)   # zostało pół drugiej połowy
    koniec = symuluj_live(p, "pilka", StanMeczu(1, 0.98, (2, 1), (1, 1)), 40000, np.random.default_rng(3))
    assert (koniec.reg_g > koniec.reg_a).mean() > (s.reg_g > s.reg_a).mean() > 0.6   # im bliżej końca, tym pewniej
    with pytest.raises(ValueError):
        symuluj_live(p, "pilka", StanMeczu(1, 0.5, (0, 1), (1, 1)))        # wynik niższy niż na początku połowy
    with pytest.raises(ValueError):
        symuluj_live(p, "pilka", StanMeczu(2, 0.1, (0, 0)))                # trzeciej połowy nie ma


def test_live_koszykowka_prowadzenie_i_typy_na_czesci_gry():
    p = prog_kosz()
    rowno = symuluj_live(p, "koszykowka", StanMeczu(2, 0.0, (55, 55), (55, 55)), 30000, np.random.default_rng(4))
    prowadzi = symuluj_live(p, "koszykowka", StanMeczu(2, 0.0, (65, 50), (65, 50)), 30000, np.random.default_rng(4))
    assert (prowadzi.kon_g > prowadzi.kon_a).mean() > 0.85 > (rowno.kon_g > rowno.kon_a).mean()
    assert (prowadzi.okresy_g[:, :2].sum(axis=1) == 65).all()
    stan = StanMeczu(2, 0.5, (70, 60))                                     # bez wyniku z początku 3. kwarty
    s = symuluj_live(p, "koszykowka", stan, 5000, np.random.default_rng(5))
    assert [o for o in ("mecz", "1p", "2p", "k3", "k4") if typ_otwarty(s, stan, o)] == ["mecz", "k4"]
    stan = StanMeczu(2, 0.5, (70, 60), (55, 50))
    s = symuluj_live(p, "koszykowka", stan, 5000, np.random.default_rng(5))
    assert [o for o in ("mecz", "1p", "2p", "k3", "k4") if typ_otwarty(s, stan, o)] == ["mecz", "2p", "k3", "k4"]
    g, a = rynki.punkty(s, "k3")
    assert g.min() >= 15 and a.min() >= 10                                 # w 3. kwarcie padło już 15:10


def test_strona_live_i_dziennik(klient):
    przed = klient.get("/api/mecz", params=Q).json()
    m = klient.get("/api/mecz", params={**Q, "live": "2,20,0,1,0,0"}).json()
    assert m["live"]["opis"] == "2. połowa, 20. minuta, wynik 0:1" and przed["live"] is None
    t = {x["kod"]: x for x in m["typy"]}
    p0 = {x["kod"]: x["p"] for x in przed["typy"]}
    assert t["reg:2"]["p"] > p0["reg:2"] and t["reg:1"]["p"] < p0["reg:1"]
    assert "reg:suma>0.5" not in t                                         # typ już rozstrzygnięty nie jest pokazywany
    assert not any(k.startswith("1p:") for k in t) and any(k.startswith("2p:") for k in t)
    assert m["prognoza"]["gosc"] >= 1.0
    bez = klient.get("/api/mecz", params={**Q, "live": "2,20,0,1"}).json()
    assert bez["live"]["bez_podzialu"] and not any(x["kod"].startswith("2p:") for x in bez["typy"])
    assert klient.get("/api/mecz", params={**Q, "live": "3,5,0,0"}).status_code == 400
    assert klient.get("/api/mecz", params={**Q, "live": "bzdura"}).status_code == 400
    assert klient.get("/api/linia", params={**Q, "rynek": "suma", "linia": 0.5, "okres": "1p", "live": "2,20,0,1,0,0"}).status_code == 400
    wpis = klient.post("/api/dziennik", json={**Q, "kod": "reg:2", "kurs": 1.5, "stawka": 10, "live": "2,20,0,1,0,0"})
    assert wpis.status_code == 200
    w = klient.get("/api/dziennik").json()["wpisy"][0]
    assert w["p"] == t["reg:2"]["p"] and w["notatka"].startswith("live: 2. połowa")


def test_kupon_i_cash_out(klient):
    typy = {x["kod"]: x["p"] for x in klient.get("/api/mecz", params=Q).json()["typy"]}
    inny = {"liga": "Liga testowa", "gosp": "Beta", "gosc": "Delta"}
    p_inny = {x["kod"]: x["p"] for x in klient.get("/api/mecz", params=inny).json()["typy"]}["reg:1"]
    k = klient.post("/api/kupon", json={"pozycje": [{**Q, "kod": "reg:1", "kurs": 1.5}, {**Q, "kod": "reg:suma>2.5", "kurs": 1.8},
                                                    {**inny, "kod": "reg:1", "kurs": 2.0}],
                                        "stawka": 10, "oferta": 12}).json()
    razem = k["mecze"][0]["p_razem"]
    assert razem > typy["reg:1"] * typy["reg:suma>2.5"]                    # wygrana faworyta i dużo goli idą w parze
    assert k["p"] == pytest.approx(razem * p_inny)                         # różne mecze: mnożenie
    assert k["kurs"] == pytest.approx(5.4) and k["wyplata"] == pytest.approx(10 * 0.88 * 5.4)
    assert k["wartosc"] == pytest.approx(k["wyplata"] * k["p"])
    assert k["oferta_do_wartosci"] == pytest.approx(12 / k["wartosc"])
    # typ rozstrzygnięty ręcznie i kurs łączny wpisany z kuponu
    k2 = klient.post("/api/kupon", json={"pozycje": [{**Q, "kod": "reg:1", "kurs": 1.5, "stan": "weszlo"},
                                                     {**inny, "kod": "reg:1", "kurs": 2.0}],
                                         "stawka": 10, "kurs_laczny": 2.8}).json()
    assert k2["p"] == pytest.approx(p_inny) and k2["kurs"] == 2.8 and k2["kurs_wpisany"]
    k3 = klient.post("/api/kupon", json={"pozycje": [{**Q, "kod": "reg:1", "stan": "nie_weszlo"}]}).json()
    assert k3["p"] == 0 and k3["wyplata"] is None
    # zwrot: kupon gra dalej z kursem 1,00 za ten typ
    k4 = klient.post("/api/kupon", json={"pozycje": [{**Q, "kod": "reg:dnb1", "kurs": 1.2}, {**inny, "kod": "reg:1", "kurs": 2.0}],
                                         "stawka": 10}).json()
    assert k4["p_nieprzegrany"] > k4["p"] and k4["wartosc"] > 10 * 0.88 * 2.4 * k4["p"]
    # kupon w trakcie meczu: gospodarz prowadzi, więc szansa rośnie
    k5 = klient.post("/api/kupon", json={"pozycje": [{**Q, "kod": "reg:1", "live": "2,30,2,0"}]}).json()
    assert k5["p"] > typy["reg:1"] and k5["pozycje"][0]["live"].startswith("2. połowa")
    for zle in ({"pozycje": []}, {"pozycje": [{**Q, "kod": "reg:1", "kurs": 0.9}]}, {"pozycje": [{**Q, "kod": "bzdura"}]},
                {"pozycje": [{**Q, "kod": "1p:1", "live": "2,30,2,0"}]}):
        assert klient.post("/api/kupon", json=zle).status_code == 400
