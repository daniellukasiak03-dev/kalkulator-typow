"""Etap 5: rynki zawodników."""
import numpy as np
import pytest

from model import zawodnicy as mz


def test_rozklad_ma_zadana_srednia_i_wariancje():
    for stat, mu in (("pkt", 8.0), ("pkt", 25.0), ("zb", 4.0), ("3pt", 1.2), ("pza", 30.0)):
        p = mz.rozklad(mu, stat)
        k = np.arange(len(p))
        c, alfa = mz.WARIANCJA[stat]
        assert p.sum() == pytest.approx(1.0) and (p * k).sum() == pytest.approx(mu, rel=1e-3)
        assert (p * (k - mu) ** 2).sum() == pytest.approx(max(c * mu ** alfa, 1.02 * mu), rel=0.01)


def test_szansa_linia_polowkowa_i_calkowita():
    s = mz.szansa(22.9, "pkt", 22.5)
    assert s["powyzej"] + s["ponizej"] == pytest.approx(1.0) and s["p_zwrot"] == 0
    c = mz.szansa(22.9, "pkt", 23)
    assert c["p_zwrot"] > 0.03 and c["powyzej"] + c["ponizej"] == pytest.approx(1.0)
    assert mz.szansa(22.9, "pkt", 30.5)["powyzej"] < s["powyzej"] < mz.szansa(22.9, "pkt", 15.5)["powyzej"]


def _mecz(pkt, minuty=30.0):
    return {"min": minuty, "pkt": pkt, "zb": 5.0, "as": 3.0, "3pt": 1.0, "pza": pkt + 8.0}


def test_nowsze_mecze_waza_wiecej_i_progi():
    z = mz.Zawodnicy()
    for i in range(7):
        z.dodaj_mecz(2026, "AAA", {"1": _mecz(10.0), "2": _mecz(4.0, minuty=8.0)}, {"1": "Jan Pierwszy", "2": "Rezerwowy"})
    assert z.oczekiwane("1", 2026) is None                       # za mało meczów
    for i in range(8):
        z.dodaj_mecz(2026, "AAA", {"1": _mecz(20.0), "2": _mecz(4.0, minuty=8.0)})
    o = z.oczekiwane("1", 2026)
    assert 15.0 < o["pkt"] < 20.0 and o["pkt"] > (7 * 10 + 8 * 20) / 15   # bliżej ostatnich meczów niż zwykła średnia
    assert z.oczekiwane("2", 2026) is None                       # za mało minut
    assert [x["zawodnik"] for x in z.sklad("AAA", 2026)] == ["Jan Pierwszy"]
    assert z.oczekiwane("1", 2027) is None                       # nowy sezon liczony od zera


def test_okolicznosci_meczu():
    ocz = {"min": 30.0, "pkt": 20.0, "zb": 5.0, "as": 4.0, "3pt": 2.0, "pza": 29.0}
    rot = {"1": (20.0, 0.9), "2": (24.0, 0.75), "3": (10.0, 1.0)}
    wszyscy, bez_gwiazdy = mz.brak_kolegow(rot, "1", set()), mz.brak_kolegow(rot, "1", {"2"})
    assert wszyscy == pytest.approx(-24.0 * 0.25) and bez_gwiazdy == pytest.approx(24.0 * 0.75)
    a, b = mz.popraw(ocz, wszyscy, 1.0), mz.popraw(ocz, bez_gwiazdy, 1.0)
    assert b["pkt"] > a["pkt"] and b["as"] > a["as"]              # bez kolegi zawodnik bierze na siebie więcej
    assert mz.popraw(ocz, bez_gwiazdy, 1.05)["pkt"] > b["pkt"]    # mecz z większą liczbą punktów
    assert mz.popraw(ocz, None, 1.0) == ocz and mz.popraw(ocz, float("nan"), 1.0) == ocz


def test_staty_z_boxu():
    z = {"id": "1", "MIN": "31", "PTS": "22", "REB": "7", "AST": "4", "3PT": "3-8"}
    assert mz.staty_z_boxu(z) == {"min": 31.0, "pkt": 22.0, "zb": 7.0, "as": 4.0, "3pt": 3.0, "pza": 33.0}
    assert mz.staty_z_boxu({**z, "MIN": "0"}) is None
    assert mz.staty_z_boxu({"id": "1", "MIN": 22.6, "PTS": 8}) is None      # zapis bez zbiórek i asyst (Euroliga)
