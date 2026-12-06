import numpy as np
import pandas as pd

from model.sila import dopasuj_poisson
from zrodla import wlasne

# dwa mecze: A - B 3:2 po dogrywce (w tabeli A ma 3:2, po 60 minutach było 2:2), B - A 1:4
TABELA = ("druzyna;m_dom;z_dom;zd_dom;pd_dom;p_dom;gz_dom;gs_dom;m_wyj;z_wyj;zd_wyj;pd_wyj;p_wyj;gz_wyj;gs_wyj\n"
          "A;1;0;1;0;0;3;2;1;1;0;0;0;4;1\n"
          "B;1;0;0;0;1;1;4;1;0;0;1;0;2;3\n")


def test_tabela_hokejowa_odejmuje_gole_z_dogrywek():
    wiersze, bledy = wlasne.parsuj_tabele(TABELA, "hokej")
    assert not bledy
    a = next(r for r in wiersze if r["druzyna"] == "A")
    assert (a["gz_dom"], a["gs_dom"], a["r_dom"], a["zd_dom"]) == (2, 2, 1, 1)     # 60 minut: remis 2:2
    assert (a["gz_wyj"], a["gs_wyj"], a["r_wyj"]) == (4, 1, 0)


def test_tabela_hokejowa_wylapuje_niezgodnosc():
    _, bledy = wlasne.parsuj_tabele(TABELA.replace("B;1;0;0;0;1;1;4;1;0;0;1;0;2;3", "B;1;0;0;0;1;1;4;1;0;0;1;0;2;4"), "hokej")
    assert any("nie zgadza" in b for b in bledy)


def test_remisy_z_tabeli_startowej_podnosza_mnoznik():
    # 10 drużyn, każda 10 meczów u siebie i 10 na wyjeździe, po 2,5 gola; raz 4 remisy na 10 meczów, raz 1
    def tab(r):
        return pd.DataFrame([dict(druzyna=f"D{i}", m_dom=10, r_dom=r, gz_dom=25, gs_dom=25, m_wyj=10, r_wyj=r, gz_wyj=25, gs_wyj=25)
                             for i in range(10)])
    pusta = pd.DataFrame(columns=["data", "gospodarz", "gosc", "reg_g", "reg_a", "pkt_g", "pkt_a", "zakonczenie"])
    duzo = dopasuj_poisson(pusta, "2026-12-06", 200, 30.0, dogrywki=True, start=tab(4), start_dzien="2026-12-05")
    malo = dopasuj_poisson(pusta, "2026-12-06", 200, 30.0, dogrywki=True, start=tab(1), start_dzien="2026-12-05")
    assert duzo.mnoznik_remisow > 1.2 > 1.0 > malo.mnoznik_remisow
    p = duzo.prognoza("D0", "D1")
    assert np.isclose(p.lam_g, 2.5, atol=0.05) and p.dogr_gosp is not None


def test_odczyt_wiersza_tabeli_hokejowej():
    from aplikacja import tabela_zdjecie
    t = tabela_zdjecie.parsuj("# DRUŻYNA M Z ZPD PPD P B P\n1. Pardubice 25 17 2 1 5 97:58 56\n4. @ Pilzno 25 7 10 1 7 65 : 57 42\n"
                              "13. Vitkovice 25 5 3 3 15 55:81 24\n", "hokej")
    assert [w["druzyna"] for w in t["wiersze"]] == ["Pardubice", "Pilzno"]
    assert t["wiersze"][1] == {"druzyna": "Pilzno", "m": 25, "z": 7, "zd": 10, "pd": 1, "p": 7, "gz": 65, "gs": 57}
    assert t["nieodczytane"] == ["13. Vitkovice 25 5 3 3 15 55:81 24"]      # mecze to nie suma: wiersz do ręcznej poprawki
