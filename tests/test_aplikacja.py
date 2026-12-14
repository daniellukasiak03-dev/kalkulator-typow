"""Etap 3: serwer strony na małej sztucznej lidze w tymczasowej bazie. Bez internetu."""
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pytest
from fastapi.testclient import TestClient

from aplikacja import obliczenia, serwer
from dane import baza

DRUZYNY = ["Alfa", "Beta", "Gama", "Delta", "Omega", "Sigma"]


def _liga(con, liga, polowy=True, ziarno=1):
    rng = np.random.default_rng(ziarno)
    sila = dict(zip(DRUZYNY, [1.9, 1.6, 1.4, 1.2, 1.0, 0.8]))
    mecze, dzien = [], date.today() - timedelta(days=200)
    for kolejka in range(8):
        for g in DRUZYNY:
            for a in DRUZYNY:
                if g == a or (DRUZYNY.index(g) + DRUZYNY.index(a) + kolejka) % 3:
                    continue
                dzien += timedelta(days=1)
                pg = rng.poisson([sila[g] * 0.5, sila[g] * 0.6]).tolist()
                pa = rng.poisson([sila[a] * 0.4, sila[a] * 0.5]).tolist()
                mecze.append(dict(id=f"t:{liga}:{len(mecze)}", dyscyplina="pilka", liga=liga, sezon=dzien.year,
                                  data=min(dzien, date.today() - timedelta(days=1)).isoformat(), gospodarz=g, gosc=a,
                                  pkt_g=sum(pg), pkt_a=sum(pa), reg_g=sum(pg), reg_a=sum(pa),
                                  okresy_g=pg if polowy else [sum(pg)], okresy_a=pa if polowy else [sum(pa)],
                                  zakonczenie="REG", typ="zasadniczy", staty={}, zrodlo="test"))
    for m in mecze:
        m["sezon"] = date.today().year
    baza.zapisz_mecze(con, mecze)


@pytest.fixture
def klient(tmp_path, monkeypatch):
    sciezka = tmp_path / "test.sqlite"
    prawdziwe = baza.polacz
    monkeypatch.setattr(baza, "polacz", lambda s=None: prawdziwe(s or sciezka))
    obliczenia._pamiec.clear()
    con = baza.polacz()
    _liga(con, "Liga testowa")
    _liga(con, "Liga bez połów", polowy=False, ziarno=2)
    jutro = datetime.now(timezone.utc) + timedelta(days=1)
    dawno = datetime.now(timezone.utc) - timedelta(hours=5)
    plan = [dict(id="t:plan:1", dyscyplina="pilka", liga="Liga testowa", sezon=jutro.year, data=jutro.date().isoformat(),
                 start_utc=jutro.strftime("%Y-%m-%dT%H:%M:%SZ"), gospodarz="Alfa", gosc="Sigma", zrodlo="test"),
            dict(id="t:plan:2", dyscyplina="pilka", liga="Liga testowa", sezon=dawno.year, data=dawno.date().isoformat(),
                 start_utc=dawno.strftime("%Y-%m-%dT%H:%M:%SZ"), gospodarz="Beta", gosc="Gama", zrodlo="test")]
    baza.zapisz_terminarz(con, "Liga testowa", plan, "2000-01-01")
    return TestClient(serwer.app)


Q = {"liga": "Liga testowa", "gosp": "Alfa", "gosc": "Sigma"}


def test_mecz_oddaje_wszystkie_typy_od_najwyzszej_szansy(klient):
    m = klient.get("/api/mecz", params=Q).json()
    p = [t["p"] for t in m["typy"]]
    assert len(p) == 80 and p == sorted(p, reverse=True)          # nic nie odsiane, kolejność od najwyższej szansy
    t = {x["kod"]: x for x in m["typy"]}
    assert t["reg:1"]["p"] + t["reg:X"]["p"] + t["reg:2"]["p"] == pytest.approx(1.0)
    assert t["reg:1"]["p"] > t["reg:2"]["p"]                       # Alfa jest w tej lidze najmocniejsza
    assert all(x["dol"] <= x["p"] <= x["gora"] for x in m["typy"])
    assert m["z_terminarza"] and m["mecz_id"] == "t:plan:1"
    assert [o["kod"] for o in m["okresy"]] == ["reg", "1p", "2p"]


def test_ten_sam_mecz_to_te_same_procenty(klient):
    a = klient.get("/api/mecz", params=Q).json()
    obliczenia._pamiec.clear()                                     # liczone od nowa, a nie z pamięci
    b = klient.get("/api/mecz", params=Q).json()
    assert a["typy"] == b["typy"]


def test_lista_meczow_pomija_dawno_zaczete(klient):
    mecze = klient.get("/api/mecze").json()["mecze"]
    assert [m["id"] for m in mecze] == ["t:plan:1"]
    assert mecze[0]["kursy"] is False


def test_reczny_kurs_i_brak(klient):
    assert klient.post("/api/reczne/kurs", json=dict(mecz_id="t:plan:1", rynek="suma", strona="powyzej", linia=2.5,
                                                    kurs=1.85)).status_code == 200
    assert klient.post("/api/reczne/brak", json=dict(liga="Liga testowa", druzyna="Alfa", zawodnik="Jan Testowy",
                                                    status="nie gra")).status_code == 200
    m = klient.get("/api/mecz", params=Q).json()
    k = m["kursy"][0]
    assert (k["bukmacher"], k["kurs"], k["typ"]["kod"]) == ("ręcznie", 1.85, "reg:suma>2.5")
    assert k["typ"]["p"] == next(t["p"] for t in m["typy"] if t["kod"] == "reg:suma>2.5")
    assert [b["zawodnik"] for b in m["braki"]["gospodarz"]["lista"]] == ["Jan Testowy"]
    assert m["braki"]["gospodarz"]["dzien"] is None               # dla tej ligi nie ma pobieranej listy braków
    assert klient.get("/api/mecze").json()["mecze"][0]["kursy"] is True
    for r in m["reczne"]:
        assert klient.post("/api/reczne/usun", json=dict(rodzaj=r["rodzaj"], klucz=r["klucz"])).json()["usunieto"] == 1
    m = klient.get("/api/mecz", params=Q).json()
    assert m["kursy"] == [] and m["braki"]["gospodarz"]["lista"] == [] and m["reczne"] == []


def test_zle_wpisy_sa_odrzucane(klient):
    zle = [("/api/reczne/kurs", dict(mecz_id="t:plan:1", rynek="suma", strona="powyzej", linia=2.5, kurs=1.0)),
           ("/api/reczne/kurs", dict(mecz_id="t:plan:1", rynek="suma", strona="powyzej", kurs=1.9)),
           ("/api/reczne/kurs", dict(mecz_id="nie ma", rynek="1x2", strona="1", kurs=1.9)),
           ("/api/reczne/brak", dict(liga="Liga testowa", druzyna="Alfa", zawodnik="X", status="może")),
           ("/api/reczne/usun", dict(rodzaj="nazwa", klucz="x"))]
    for adres, dane in zle:
        odp = klient.post(adres, json=dane)
        assert odp.status_code == 400 and odp.json()["blad"]
    assert klient.get("/api/mecz", params={**Q, "gosp": "Nieznana"}).status_code == 400
    assert klient.get("/api/mecz", params={**Q, "data": "jutro"}).status_code == 400


def test_wlasna_linia(klient):
    typy = klient.get("/api/linia", params={**Q, "rynek": "suma", "linia": 3.5, "okres": "reg"}).json()["typy"]
    assert typy[0]["p"] + typy[1]["p"] == pytest.approx(1.0)
    typy = klient.get("/api/linia", params={**Q, "rynek": "handicap", "linia": -1, "okres": "reg"}).json()["typy"]
    assert typy[0]["p_zwrot"] > 0 and typy[0]["p_zwrot"] == pytest.approx(typy[1]["p_zwrot"])   # wygrana jednym golem = zwrot
    assert klient.get("/api/linia", params={**Q, "rynek": "suma", "linia": 2.25, "okres": "reg"}).status_code == 400
    assert klient.get("/api/linia", params={**Q, "rynek": "suma", "linia": 2.5, "okres": "k1"}).status_code == 400


def test_liga_bez_polow_nie_dostaje_typow_na_polowy(klient):
    m = klient.get("/api/mecz", params={**Q, "liga": "Liga bez połów"}).json()
    assert {t["okres"] for t in m["typy"]} == {"reg"}
    assert any("części gry" in o for o in m["ostrzezenia"])
    assert klient.get("/api/linia", params={**Q, "liga": "Liga bez połów", "rynek": "suma", "linia": 0.5,
                                            "okres": "1p"}).status_code == 400


def test_stan_i_strona(klient):
    s = klient.get("/api/stan").json()
    liga = next(l for l in s["ligi"] if l["liga"] == "Liga testowa")
    assert liga["druzyny"] == sorted(DRUZYNY) and liga["terminarz"] == 2 and liga["braki_dzien"] is None
    assert s["odswiezanie"]["w_toku"] is False
    assert "Kalkulator typów" in klient.get("/").text
    assert klient.get("/api/nie-ma").status_code == 404


def test_historia_ostatnie_mecze_h2h_i_tabela(klient):
    h = klient.get("/api/historia", params=dict(liga="Liga testowa", gosp="Alfa", gosc="Beta")).json()
    assert h["gospodarz"] == "Alfa" and h["dyscyplina"] == "pilka" and h["mecze_gospodarz"] and h["mecze_gosc"]
    for x in h["mecze_gospodarz"]:
        assert "Alfa" == (x["gospodarz"] if x["u_siebie"] else x["gosc"])
        assert (x["za"], x["przeciw"]) == ((x["g"], x["a"]) if x["u_siebie"] else (x["a"], x["g"]))
        assert x["wynik"] == ("Z" if x["za"] > x["przeciw"] else "R" if x["za"] == x["przeciw"] else "P") and len(x["polowa"]) == 2
    daty = [x["data"] for x in h["mecze_gospodarz"]]
    assert daty == sorted(daty, reverse=True)
    assert h["h2h"] and all({x["gospodarz"], x["gosc"]} == {"Alfa", "Beta"} for x in h["h2h"])
    assert all(("Alfa" == x["gospodarz"]) == x["u_siebie"] for x in h["h2h"])       # H2H z punktu widzenia dzisiejszego gospodarza
    assert sorted(d["druzyna"] for d in h["tabela"]["druzyny"]) == sorted(DRUZYNY)
    assert klient.get("/api/historia", params=dict(liga="Nie ma takiej", gosp="A", gosc="B")).status_code == 400


def test_historia_siega_do_starszych_sezonow_a_model_ich_nie_widzi(klient):
    przed = klient.get("/api/mecz", params=dict(liga="Liga testowa", gosp="Alfa", gosc="Beta")).json()["prognoza"]
    con = baza.polacz()
    baza.zapisz_mecze(con, [dict(id="stary:1", dyscyplina="pilka", liga="Liga testowa", sezon=2015, data="2015-09-01", gospodarz="Beta",
                                 gosc="Alfa", pkt_g=9, pkt_a=0, reg_g=9, reg_a=0, zakonczenie="REG", typ="zasadniczy", zrodlo="test")], "mecze_dawne")
    h = klient.get("/api/historia", params=dict(liga="Liga testowa", gosp="Alfa", gosc="Beta")).json()
    ostatni = h["h2h"][-1]
    assert (ostatni["data"], ostatni["g"], ostatni["a"], ostatni["u_siebie"], ostatni["wynik"]) == ("2015-09-01", 9, 0, False, "P")
    assert h["najstarszy_mecz"] == "2015-09-01"
    assert con.execute("SELECT COUNT(*) FROM mecze WHERE id='stary:1'").fetchone()[0] == 0
    assert klient.get("/api/mecz", params=dict(liga="Liga testowa", gosp="Alfa", gosc="Beta")).json()["prognoza"] == przed


def test_eksport_wersji_bez_komputera(klient, tmp_path):
    """Gotowe prognozy w plikach: każdy mecz z listy ma plik o nazwie, którą strona wyliczy tym samym skrótem."""
    import json
    from aplikacja import eksport
    assert len(eksport.skrot("a|b")) == 16
    assert eksport.skrot("Łódź|1") != eksport.skrot("Lodz|1")
    kat = tmp_path / "strona"
    w = eksport.eksportuj(kat, dni=3, postep=lambda *a, **k: None)
    mecze = json.loads((kat / "dane" / "mecze.json").read_text(encoding="utf-8"))["mecze"]
    assert w["mecze"] == len(mecze) >= 1 and not w["bledy"]
    m = mecze[0]
    plik = kat / "dane" / "mecz" / (eksport.skrot(f"{m['liga']}|{m['gospodarz']}|{m['gosc']}|{m['data']}|{int(m['neutralny'])}") + ".json")
    wzor = klient.get("/api/mecz", params=dict(liga=m["liga"], gosp=m["gospodarz"], gosc=m["gosc"], data=m["data"])).json()
    zapisany = json.loads(plik.read_text(encoding="utf-8"), parse_constant=lambda x: pytest.fail("NaN w pliku"))
    assert zapisany["prognoza"] == wzor["prognoza"] and len(zapisany["typy"]) == len(wzor["typy"])
    assert "window.STATYCZNA" in (kat / "tryb.js").read_text(encoding="utf-8")
    assert (kat / "index.html").exists() and (kat / "dane" / "stan.json").exists()
