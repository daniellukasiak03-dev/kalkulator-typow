"""Czynniki zmieniające procenty: mecz dzień po dniu i forma."""
import numpy as np
import pandas as pd

from model.forma import Forma
from model.sila import dopasuj_poisson
from model.terminarz import dzien_po_dniu, gral_wczoraj
from tests.test_model import prog_kosz, sztuczna_liga


def test_dzien_po_dniu():
    m = pd.DataFrame([
        dict(id="a", data="2025-01-01", gospodarz="A", gosc="B"),
        dict(id="b", data="2025-01-02", gospodarz="C", gosc="A"),     # A gra drugi dzień z rzędu
        dict(id="c", data="2025-01-04", gospodarz="A", gosc="C"),     # dwa dni przerwy: już nie
    ])
    b = dzien_po_dniu(m).set_index("id")
    assert (b.loc["a", "b2b_g"], b.loc["a", "b2b_a"]) == (0, 0)
    assert (b.loc["b", "b2b_g"], b.loc["b", "b2b_a"]) == (0, 1)
    assert (b.loc["c", "b2b_g"], b.loc["c", "b2b_a"]) == (0, 0)
    assert gral_wczoraj(m, "A", "2025-01-02") and not gral_wczoraj(m, "B", "2025-01-03")


def test_poprawka_b2b_uczy_sie_z_danych_i_przesuwa_tylko_roznice():
    rng = np.random.default_rng(3)
    df, _, _ = sztuczna_liga(rng, kolejki=8)
    df["b2b_r"] = rng.choice([-1.0, 0.0, 1.0], len(df), p=[0.15, 0.7, 0.15])
    df["reg_g"] = df["reg_g"] + (df["b2b_r"] == 1) * rng.binomial(1, 0.5, len(df))     # zmęczony gość traci więcej
    df["reg_a"] = df["reg_a"] + (df["b2b_r"] == -1) * rng.binomial(1, 0.5, len(df))
    bez = dopasuj_poisson(df, "2026-01-01", 300, 8.0)
    z = dopasuj_poisson(df, "2026-01-01", 300, 8.0, poprawki=("b2b",), kara_poprawek=50)
    assert 0.25 < z.wsp_poprawek["b2b"] < 0.75          # prawdziwy efekt to 0,5 gola
    p0, p1, p2 = bez.prognoza("D1", "D2"), z.prognoza("D1", "D2", b2b=1.0), z.prognoza("D1", "D2", b2b=0.0)
    assert p1.lam_g - p1.lam_a > p2.lam_g - p2.lam_a
    assert abs((p1.lam_g + p1.lam_a) - (p2.lam_g + p2.lam_a)) < 1e-9      # suma bez zmian
    assert p2.poprawki == {} and "b2b" in p1.poprawki
    assert bez.wsp_poprawek == {} and p0.poprawki == {}


def test_poprawka_sciagana_do_zera_gdy_efektu_nie_ma():
    rng = np.random.default_rng(4)
    df, _, _ = sztuczna_liga(rng, kolejki=3)
    df["b2b_r"] = rng.choice([-1.0, 0.0, 1.0], len(df))
    s = dopasuj_poisson(df, "2026-01-01", 300, 8.0, poprawki=("b2b",), kara_poprawek=300)
    assert abs(s.wsp_poprawek["b2b"]) < 0.15


def test_forma_uczy_sie_tylko_z_przeszlosci():
    rng = np.random.default_rng(5)
    f = Forma(kara=50)
    assert f.poprawka("A", "B", 2025) is None and f.wspolczynnik() == 0.0
    ukryte = {d: rng.normal(0, 4) for d in "ABCDEFGH"}       # chwilowa dyspozycja, której model nie widzi
    for _ in range(400):
        g, a = rng.choice(list(ukryte), 2, replace=False)
        f.dodaj(g, a, 2025, ukryte[g] - ukryte[a] + rng.normal(0, 5))
    assert 0.4 < f.wspolczynnik() < 1.1
    lepsza, gorsza = max(ukryte, key=ukryte.get), min(ukryte, key=ukryte.get)
    assert f.poprawka(lepsza, gorsza, 2025) > 0
    assert f.poprawka(lepsza, gorsza, 2026) is None          # nowy sezon: formy jeszcze nie ma


def test_przesuniecie_koszykowki_nie_rusza_sumy():
    p = prog_kosz()
    suma, roznica = (p.eff_g + p.eff_a) * p.tempo, p.roznica()
    p.przesun("forma", 2.0)
    assert abs(p.roznica() - roznica - 2.0) < 1e-9
    assert abs((p.eff_g + p.eff_a) * p.tempo - suma) < 1e-9
    assert p.poprawki == {"forma": 2.0}
