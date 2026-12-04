"""Braki zawodników: miara ze składów i współczynniki liczone razem z formą."""
import numpy as np
import pytest

from model.braki import Sklady, minuty
from model.online import PoprawkiOnline, Stan


def _sezon(sk, mecze):
    for grali in mecze:
        sk.dodaj("A", 2026, grali, {k: k.upper() for k in grali})


def test_miara_liczy_tylko_odchylenie_od_tego_co_model_juz_zna():
    sk = Sklady(miara="punkty")
    staly = {"gwiazda": (35, 30.0), "drugi": (30, 15.0), "lawka": (5, 2.0)}
    _sezon(sk, [staly] * 4)
    assert sk.wartosc("A", 2026, graja=set(staly)) is None            # za mało meczów w sezonie
    _sezon(sk, [staly] * 4 + [{"drugi": (30, 15.0), "lawka": (5, 2.0)}] * 2)   # gwiazda grała w 8 z 10 meczów
    assert sk.wartosc("A", 2026, graja={"gwiazda", "drugi"}) == pytest.approx(30 * 0.2)     # gra: +m*(1-a)
    assert sk.wartosc("A", 2026, nie_graja={"gwiazda"}) == pytest.approx(-30 * 0.8)         # nie gra: -m*a
    assert sk.wartosc("A", 2026, nie_graja={"lawka", "ktoś obcy"}) == pytest.approx(30 * 0.2)  # spoza rotacji: bez wpływu
    assert sk.wartosc("B", 2026, nie_graja=set()) is None
    opis = sk.opis("A", 2026, {"gwiazda", "lawka"})
    assert [(x["zawodnik"], x["srednio"], x["gral_w"]) for x in opis] == [("GWIAZDA", 30.0, 0.8)]


def test_dlugo_nieobecny_nie_jest_liczony_drugi_raz_a_nowy_liczy_sie_od_pierwszego_wystepu():
    sk = Sklady(miara="minuty")
    _sezon(sk, [{"kontuzjowany": (30, 20.0), "x": (30, 10.0)}] * 2 + [{"x": (30, 10.0)}] * 25)
    assert sk.rotacja("A", 2026).keys() == {"x"}                     # nie grał w ostatnich 20 meczach: poza składem
    _sezon(sk, [{"x": (30, 10.0), "nowy": (28, 12.0)}] * 3)
    m, a = sk.rotacja("A", 2026)["nowy"]
    assert (m, a) == (28.0, 1.0)                                      # sprowadzony w trakcie sezonu: liczony od debiutu


def test_minuty_z_roznych_zapisow():
    assert [minuty(x) for x in ("28", 22.6, "31:40", "", None, "DNP")] == [28.0, 22.6, 31.0, 0.0, 0.0, 0.0]


def test_wspolczynniki_liczone_razem_nie_dubluja_wspolnej_informacji():
    rng = np.random.default_rng(3)
    razem, osobno = PoprawkiOnline(("forma", "braki"), 50.0), PoprawkiOnline(("forma",), 50.0)
    assert razem.poprawki({"forma": 2.0, "braki": 10.0}) == {"forma": 0.0, "braki": 0.0}     # przed 50 meczami: zero
    for _ in range(4000):
        braki = rng.normal(0, 20)
        forma = 0.05 * braki + rng.normal(0, 2)         # forma częściowo powtarza informację o brakach
        reszta = 0.1 * braki + rng.normal(0, 10)        # a prawdziwy wpływ mają tylko braki
        razem.dodaj({"forma": forma, "braki": braki}, reszta)
        osobno.dodaj({"forma": forma}, reszta)
    w = razem.wspolczynniki()
    assert w["braki"] == pytest.approx(0.1, abs=0.02) and abs(w["forma"]) < 0.15
    assert osobno.wspolczynniki()["forma"] > 0.25       # sama forma „kradnie" efekt braków
    assert razem.poprawki({"forma": None, "braki": 10.0}).keys() == {"braki"}


def test_stan_braki_przed_meczem_i_po_meczu():
    stan = Stan(("b2b", "braki"), 300.0)
    assert stan.wlaczone == ("braki",) and stan.forma is None
    g = {"g1": (30, 20.0), "g2": (30, 10.0)}
    a = {"a1": (30, 25.0), "a2": (30, 5.0)}
    for _ in range(6):
        stan.dodaj("G", "A", 2026, None, None, {"g": g, "a": a, "nazwiska": {}})
    assert stan.cechy("G", "A", 2026)["braki"] == 0.0                                  # wszyscy grają jak zwykle
    assert stan.cechy("G", "A", 2026, nie_graja=({"g1"}, set()))["braki"] == -20.0     # brak u gospodarza
    assert stan.cechy("G", "A", 2026, graja=({"g1", "g2"}, {"a2"}))["braki"] == 25.0   # po meczu: nie zagrał a1
    assert stan.cechy("G", "Nowa", 2026)["braki"] is None
