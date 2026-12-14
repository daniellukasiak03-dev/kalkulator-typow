import numpy as np
import pandas as pd
import pytest

from model import rynki
from model.sila import (PrognozaKosz, PrognozaPoisson, dopasuj_kosz, dopasuj_poisson,
                        szansa_remisu_poisson)
from model.symulacja import macierz_wynikow, symuluj_kosz, symuluj_poisson


def prog_pilka(lg=1.6, la=1.1, **kw):
    d = dict(lam_g=lg, lam_a=la, sd_log_g=0.1, sd_log_a=0.1, mecze_g=20, mecze_a=20,
             mnoznik_remisow=1.0, udzialy_okresow=np.array([0.45, 0.55]))
    d.update(kw)
    return PrognozaPoisson(**d)


def prog_kosz(**kw):
    d = dict(eff_g=1.16, eff_a=1.12, tempo=99.0, se_eff_g=0.02, se_eff_a=0.02, se_tempo=1.0,
             sigma_tempo=2.8, skala_rozrzutu=1.15, trojki_g=(0.135, 0.18), trojki_a=(0.135, 0.18),
             mecze_g=30, mecze_a=30)
    d.update(kw)
    return PrognozaKosz(**d)


def sztuczna_liga(rng, n_druzyn=12, kolejki=6):
    atak = np.exp(rng.normal(0, 0.25, n_druzyn))
    obrona = np.exp(rng.normal(0, 0.2, n_druzyn))
    wiersze, dzien = [], pd.Timestamp("2025-01-01")
    for _ in range(kolejki):
        for i in range(n_druzyn):
            for j in range(n_druzyn):
                if i != j:
                    wiersze.append(dict(data=dzien.date().isoformat(), gospodarz=f"D{i}", gosc=f"D{j}",
                                        reg_g=rng.poisson(1.5 * atak[i] * obrona[j]),
                                        reg_a=rng.poisson(1.2 * atak[j] * obrona[i])))
            dzien += pd.Timedelta(days=3)
    return pd.DataFrame(wiersze), atak, obrona


def test_sila_odtwarza_parametry():
    rng = np.random.default_rng(1)
    df, atak, obrona = sztuczna_liga(rng)
    s = dopasuj_poisson(df, "2026-01-01", polowiczny=5000, k=1.0)
    kol = [s.indeks[f"D{i}"] for i in range(len(atak))]
    assert np.corrcoef(np.log(s.atak[kol]), np.log(atak))[0, 1] > 0.9
    assert np.corrcoef(np.log(s.obrona[kol]), np.log(obrona))[0, 1] > 0.85
    assert s.mu_g > s.mu_a


def test_sila_nie_widzi_przyszlosci():
    rng = np.random.default_rng(2)
    df, _, _ = sztuczna_liga(rng, kolejki=2)
    dzien = df["data"].iloc[len(df) // 2]
    a = dopasuj_poisson(df, dzien, 200, 3.0)
    b = dopasuj_poisson(df[df["data"] < dzien], dzien, 200, 3.0)
    assert np.allclose(a.atak, b.atak)


def test_nieznana_druzyna_to_srednia_ligi_i_wieksza_niepewnosc():
    rng = np.random.default_rng(3)
    df, _, _ = sztuczna_liga(rng, kolejki=2)
    s = dopasuj_poisson(df, "2026-01-01", 200, 3.0)
    p = s.prognoza("NOWA", "D1")
    znana = s.prognoza("D0", "D1")
    assert p.mecze_g == 0 and p.sd_log_g > znana.sd_log_g


def test_macierz_sumuje_sie_do_1_i_mnoznik_podnosi_remisy():
    m1, m2 = macierz_wynikow(2.9, 2.7, 1.0), macierz_wynikow(2.9, 2.7, 1.15)
    assert m1.sum() == pytest.approx(1) and m2.sum() == pytest.approx(1)
    assert np.trace(m1) == pytest.approx(szansa_remisu_poisson(2.9, 2.7)[0], abs=1e-6)
    assert np.trace(m2) > np.trace(m1)


def test_symulacja_zgadza_sie_z_wzorem():
    p = prog_pilka()
    sym = symuluj_poisson(p, "pilka", 200000, np.random.default_rng(4))
    m = macierz_wynikow(p.lam_g, p.lam_a)
    assert (sym.reg_g > sym.reg_a).mean() == pytest.approx(np.tril(m, -1).sum(), abs=0.005)
    assert sym.reg_g.mean() == pytest.approx(1.6, abs=0.01)
    assert sym.okresy_g[:, 0].sum() / sym.reg_g.sum() == pytest.approx(0.45, abs=0.01)


def test_rynki_sa_spojne():
    sym = symuluj_poisson(prog_pilka(), "pilka", 50000, np.random.default_rng(5))
    t = {x.kod: rynki.szansa(sym, x)["p"] for x in rynki.wszystkie_rynki(sym)}
    assert t["reg:1"] + t["reg:X"] + t["reg:2"] == pytest.approx(1)
    assert t["reg:1X"] == pytest.approx(t["reg:1"] + t["reg:X"])
    assert t["reg:suma>2.5"] + t["reg:suma<2.5"] == pytest.approx(1)
    assert t["reg:hcp1(-0.5)"] == pytest.approx(t["reg:1"])
    assert t["reg:suma>1.5"] > t["reg:suma>2.5"] > t["reg:suma>3.5"]
    assert t["reg:obie_tak"] + t["reg:obie_nie"] == pytest.approx(1)


def test_kombinacja_z_symulacji_a_nie_z_mnozenia():
    sym = symuluj_poisson(prog_pilka(), "pilka", 100000, np.random.default_rng(6))
    wygr = rynki.wynik_1x2(sym)[0]
    over = rynki.suma(sym, 2.5, True, "reg")
    razem = rynki.szansa(sym, [wygr, over])["p"]
    iloczyn = rynki.szansa(sym, wygr)["p"] * rynki.szansa(sym, over)["p"]
    assert razem > iloczyn + 0.02          # wygrana faworyta i dużo goli idą w parze
    sprzeczne = rynki.szansa(sym, [rynki.suma(sym, 0.5, False, "reg"), rynki.obie_strzela(sym)[0]])["p"]
    assert sprzeczne == 0


def test_zwrot_przy_linii_calkowitej():
    sym = symuluj_poisson(prog_pilka(), "pilka", 50000, np.random.default_rng(7))
    s = rynki.szansa(sym, rynki.handicap(sym, -1.0, 1, "reg"))
    assert s["p_zwrot"] > 0.1
    dnb = rynki.szansa(sym, rynki.wynik_1x2(sym)[6])
    p1, px = (sym.reg_g > sym.reg_a).mean(), (sym.reg_g == sym.reg_a).mean()
    assert dnb["p"] == pytest.approx(p1 / (1 - px))


def test_przedzial_szerszy_przy_malej_liczbie_danych():
    rng = np.random.default_rng(8)
    waski = symuluj_poisson(prog_pilka(sd_log_g=0.05, sd_log_a=0.05), "pilka", 20000, rng)
    szeroki = symuluj_poisson(prog_pilka(sd_log_g=0.3, sd_log_a=0.3), "pilka", 20000, rng)
    a = rynki.szansa(waski, rynki.wynik_1x2(waski)[0])
    b = rynki.szansa(szeroki, rynki.wynik_1x2(szeroki)[0])
    assert a["dol"] <= a["p"] <= a["gora"]
    assert (b["gora"] - b["dol"]) > 2 * (a["gora"] - a["dol"])


def test_hokej_dogrywka():
    p = prog_pilka(lg=3.0, la=2.8, mnoznik_remisow=1.1, udzialy_okresow=np.array([0.31, 0.35, 0.34]),
                   dogr_gosp=0.52, udzial_karnych=0.3)
    sym = symuluj_poisson(p, "hokej", 100000, np.random.default_rng(9))
    remis = sym.reg_g == sym.reg_a
    assert 0.17 < remis.mean() < 0.26
    assert (sym.kon_g != sym.kon_a).all()                       # po dogrywce zawsze jest zwycięzca
    assert ((sym.dogr_g + sym.dogr_a)[remis] == 1).all()        # dokładnie jeden gol więcej
    assert ((sym.dogr_g + sym.dogr_a)[~remis] == 0).all()
    assert sym.dogr_g[remis].mean() == pytest.approx(0.52, abs=0.02)
    assert sym.karne[remis].mean() == pytest.approx(0.3, abs=0.02)
    zw = rynki.zwyciezca(sym)
    assert rynki.szansa(sym, zw[0])["p"] + rynki.szansa(sym, zw[1])["p"] == pytest.approx(1)


def test_koszykowka_srednie_i_dogrywka():
    p = prog_kosz()
    sym = symuluj_kosz(p, 60000, np.random.default_rng(10))
    assert sym.reg_g.mean() == pytest.approx(1.16 * 99, abs=0.6)
    assert sym.reg_a.mean() == pytest.approx(1.12 * 99, abs=0.6)
    assert (sym.kon_g != sym.kon_a).all()
    remis = sym.reg_g == sym.reg_a
    assert 0.015 < remis.mean() < 0.09
    assert ((sym.dogr_g + sym.dogr_a)[~remis] == 0).all()
    assert 12 < (sym.reg_g - sym.reg_a).std() < 18
    assert 14 < (sym.reg_g + sym.reg_a).std() < 22
    # kwarty sumują się do meczu
    assert (sym.okresy_g.sum(axis=1) == sym.reg_g).all()


def test_wiecej_trojek_to_wiekszy_rozrzut():
    rng = np.random.default_rng(11)
    malo = symuluj_kosz(prog_kosz(trojki_g=(0.08, 0.18), skala_rozrzutu=1.0, se_eff_g=0.0, sigma_tempo=0.0), 60000, rng)
    duzo = symuluj_kosz(prog_kosz(trojki_g=(0.20, 0.18), skala_rozrzutu=1.0, se_eff_g=0.0, sigma_tempo=0.0), 60000, rng)
    assert malo.reg_g.mean() == pytest.approx(duzo.reg_g.mean(), abs=0.5)
    assert duzo.reg_g.std() > malo.reg_g.std() * 1.04


def test_drabinka_koszykowki_jest_wokol_prognozy():
    sym = symuluj_kosz(prog_kosz(), 20000, np.random.default_rng(12))
    tab = rynki.tabela(sym)
    assert tab[0]["p"] >= tab[-1]["p"]
    sumy = [w for w in tab if w["kod"].startswith("mecz:suma>")]
    assert any(0.45 < w["p"] < 0.55 for w in sumy) and any(w["p"] > 0.7 for w in sumy)


def test_dopasowanie_koszykowki():
    rng = np.random.default_rng(13)
    n = 10
    o, d, t = rng.normal(0, 0.04, n), rng.normal(0, 0.03, n), rng.normal(0, 1.5, n)
    wiersze, dzien = [], pd.Timestamp("2025-01-01")
    for _ in range(4):
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                pos = 99 + t[i] + t[j] + rng.normal(0, 3)
                wiersze.append(dict(data=dzien.date().isoformat(), gospodarz=f"D{i}", gosc=f"D{j}",
                                    neutralny=0, pos=pos, tempo48=pos,
                                    pkt_g=pos * (1.14 + 0.015 + o[i] + d[j] + rng.normal(0, 0.11)),
                                    pkt_a=pos * (1.14 - 0.015 + o[j] + d[i] + rng.normal(0, 0.11)),
                                    t3m_g=13, t3m_a=13, ftm_g=18, ftm_a=18))
            dzien += pd.Timedelta(days=2)
    s = dopasuj_kosz(pd.DataFrame(wiersze), "2026-01-01", 5000, 1.0)
    assert np.corrcoef(s.atak, o)[0, 1] > 0.85
    assert np.corrcoef(s.tempo, t)[0, 1] > 0.85
    assert s.dom == pytest.approx(0.015, abs=0.01)
    p = s.prognoza("D0", "D1")
    assert p.se_eff_g > 0 and s.prognoza("NOWA", "D1").se_eff_g > p.se_eff_g


def test_podatek():
    assert rynki.wygrana_po_podatku(100, 2.0) == pytest.approx(176)
    assert rynki.wygrana_po_podatku(100, 1.13) < 100 < rynki.wygrana_po_podatku(100, 1.14)
    assert rynki.szansa_z_kursu(1.88) == pytest.approx(0.5)


def test_koszykowka_oddawanie_przewagi_i_dogrywki():
    rng = np.random.default_rng(14)
    bez = symuluj_kosz(prog_kosz(), 60000, rng)
    z = symuluj_kosz(prog_kosz(oddawanie=np.array([0.1, 0.1, 0.15]), mnoznik_remisow=1.8), 60000, rng)
    r1 = bez.okresy_g[:, 0] - bez.okresy_a[:, 0]
    r1z = z.okresy_g[:, 0] - z.okresy_a[:, 0]
    r2z = z.okresy_g[:, 1] - z.okresy_a[:, 1]
    assert np.corrcoef(r1z, r2z)[0, 1] < -0.05                 # po dobrej kwarcie następna jest słabsza
    assert (z.reg_g - z.reg_a).std() < (bez.reg_g - bez.reg_a).std()
    p_bez, p_z = (bez.reg_g == bez.reg_a).mean(), (z.reg_g == z.reg_a).mean()
    assert p_z == pytest.approx(1.8 * p_bez, rel=0.2)
    assert (z.kon_g != z.kon_a).all()
    assert r1.std() == pytest.approx(r1z.std(), rel=0.05)


def test_profil_kwart():
    sym = symuluj_kosz(prog_kosz(profil_kwart=np.array([0.26, 0.25, 0.25, 0.24])), 40000, np.random.default_rng(15))
    udz = (sym.okresy_g + sym.okresy_a).sum(axis=0) / (sym.reg_g + sym.reg_a).sum()
    assert udz[0] == pytest.approx(0.26, abs=0.004) and udz[3] == pytest.approx(0.24, abs=0.004)


def test_strzaly_poprawiaja_ocene_sily():
    """Gdy strzały niosą informację o sile, mieszanka goli i strzałów odtwarza ją lepiej niż same gole."""
    rng = np.random.default_rng(16)
    df, atak, _ = sztuczna_liga(rng, kolejki=1)
    idx = {f"D{i}": i for i in range(len(atak))}
    df["strz_g"] = [rng.poisson(5 * atak[idx[g]]) for g in df["gospodarz"]]
    df["strz_a"] = [rng.poisson(4 * atak[idx[a]]) for a in df["gosc"]]
    bez = dopasuj_poisson(df, "2026-01-01", 5000, 3.0)
    ze = dopasuj_poisson(df, "2026-01-01", 5000, 3.0, waga_strzalow=0.6)
    kol = [bez.indeks[f"D{i}"] for i in range(len(atak))]
    assert np.corrcoef(np.log(ze.atak[kol]), np.log(atak))[0, 1] > np.corrcoef(np.log(bez.atak[kol]), np.log(atak))[0, 1]
    assert ze.mu_g == pytest.approx(bez.mu_g)       # średnia goli ligi bez zmian


def test_poziom_ligi_dogania_sume_i_nie_rusza_roznicy():
    """Liga, w której od miesiąca pada mniej punktów: z doganianiem poziomu prognoza sumy spada, różnica zostaje."""
    from datetime import date, timedelta
    rng = np.random.default_rng(3)
    druzyny, wiersze, start = ["A", "B", "C", "D"], [], date(2025, 1, 1)
    for nr in range(240):
        dzien = start + timedelta(days=nr)
        g, a = rng.choice(4, 2, replace=False)
        eff = 1.15 if nr < 200 else 1.05                       # ostatnie 40 dni: skuteczność całej ligi spada
        pg, pa = round(100 * (eff + 0.02 + 0.03 * (g - a) / 3)), round(100 * (eff - 0.02 - 0.03 * (g - a) / 3))
        wiersze.append(dict(data=dzien.isoformat(), gospodarz=druzyny[g], gosc=druzyny[a], pos=100.0, tempo48=100.0, pkt_g=pg, pkt_a=pa,
                            t3m_g=12, t3m_a=12, ftm_g=17, ftm_a=17, neutralny=0))
    df, dzien = pd.DataFrame(wiersze), (start + timedelta(days=240)).isoformat()
    bez, z = dopasuj_kosz(df, dzien, 120, 3.0), dopasuj_kosz(df, dzien, 120, 3.0, poziom_dni=10, poziom_k=5)
    pb, pz = bez.prognoza("A", "B"), z.prognoza("A", "B")
    suma = lambda p: (p.eff_g + p.eff_a) * p.tempo
    assert bez.poziom == (0.0, 0.0) and z.poziom[0] < -0.02
    assert 210 < suma(pz) < suma(pb) - 4 and abs(suma(pz) - 210) < abs(suma(pb) - 210)
    assert abs(pz.roznica() - pb.roznica()) < 1e-3


def test_mnoznik_remisow_bez_00_nie_podnosi_wyniku_0_0():
    m0, m1, m2 = macierz_wynikow(1.5, 1.2), macierz_wynikow(1.5, 1.2, 1.15), macierz_wynikow(1.5, 1.2, 1.15, bez_00=True)
    assert m2.sum() == pytest.approx(1)
    # 0:0 zachowuje proporcję do wyniku nieremisowego (1:0), 1:1 jest podniesione; zwykły mnożnik podnosi też 0:0
    assert m2[0, 0] / m2[1, 0] == pytest.approx(m0[0, 0] / m0[1, 0])
    assert m2[1, 1] / m2[1, 0] == pytest.approx(1.15 * m0[1, 1] / m0[1, 0])
    assert m1[0, 0] / m1[1, 0] == pytest.approx(1.15 * m0[0, 0] / m0[1, 0])
    # szansa „obie strzelą" rośnie względem zwykłego mnożnika
    assert m2[1:, 1:].sum() > m1[1:, 1:].sum()


def test_sciaganie_sumy_zmienia_sume_a_nie_proporcje():
    df, _, _ = sztuczna_liga(np.random.default_rng(5))
    a = dopasuj_poisson(df, "2026-01-01", 5000, 1.0)
    b = dopasuj_poisson(df, "2026-01-01", 5000, 1.0, sciaganie_sumy=0.7, remis_bez_00=True)
    for g, h in (("D0", "D1"), ("D3", "D7"), ("D10", "D2")):
        p, q = a.prognoza(g, h), b.prognoza(g, h)
        s0 = a.mu_g + a.mu_a
        assert q.lam_g + q.lam_a == pytest.approx(s0 + 0.7 * (p.lam_g + p.lam_a - s0))
        assert q.lam_g / q.lam_a == pytest.approx(p.lam_g / p.lam_a)
        assert q.sciagniecie_sumy == pytest.approx(q.lam_g + q.lam_a - p.lam_g - p.lam_a)
        assert q.remis_bez_00 and not p.remis_bez_00


def test_skala_niepewnosci_zweza_rozrzut_a_nie_rusza_sredniej():
    rng = np.random.default_rng(5)
    df, _, _ = sztuczna_liga(rng, kolejki=2)
    a = dopasuj_poisson(df, "2026-01-01", 200, 3.0).prognoza("D0", "D1")
    b = dopasuj_poisson(df, "2026-01-01", 200, 3.0, skala_niepewnosci=0.5).prognoza("D0", "D1")
    assert b.sd_log_g == pytest.approx(0.5 * a.sd_log_g) and b.sd_log_a == pytest.approx(0.5 * a.sd_log_a)
    assert (b.lam_g, b.lam_a) == pytest.approx((a.lam_g, a.lam_a))


def test_mnoznik_remisow_jest_sciagany_do_podanej_wartosci():
    from model.sila import _mnoznik_remisow
    p, remis, w = np.full(50, 0.25), np.r_[np.ones(15), np.zeros(35)], np.ones(50)   # 30% remisów przy zapowiadanych 25%
    surowy = _mnoznik_remisow(p, remis, w, prior=0.0)
    assert surowy == pytest.approx((0.30 / 0.70) / (0.25 / 0.75), rel=1e-3)
    assert _mnoznik_remisow(p, remis, w, prior=100.0) == pytest.approx((50 * surowy + 100) / 150)
    assert _mnoznik_remisow(p, remis, w, prior=300.0, prior_f=1.3) == pytest.approx((50 * surowy + 300 * 1.3) / 350)
    assert _mnoznik_remisow(p, remis, np.zeros(50), prior=300.0, prior_f=1.3) == 1.3   # bez danych: sama wartość domyślna


def test_pusta_bramka_przenosi_wygrane_jednym_golem_i_nie_rusza_sumy():
    import dataclasses
    from model.symulacja import macierz_z_niepewnoscia
    p0 = PrognozaPoisson(lam_g=3.2, lam_a=2.8, sd_log_g=0.1, sd_log_a=0.1, mecze_g=30, mecze_a=30, mnoznik_remisow=1.2,
                         udzialy_okresow=np.array([1.0, 1.0, 1.0]))
    m0, m1 = macierz_z_niepewnoscia(p0), macierz_z_niepewnoscia(dataclasses.replace(p0, pusta_bramka=0.2))
    g, a = np.indices(m0.shape)
    assert m1.sum() == pytest.approx(1)
    assert m1[g - a >= 2].sum() > m0[g - a >= 2].sum() + 0.02 and m1[a - g >= 2].sum() > m0[a - g >= 2].sum() + 0.02
    assert m1[g - a == 1].sum() < m0[g - a == 1].sum()
    assert (m1 * (g + a)).sum() == pytest.approx((m0 * (g + a)).sum(), abs=0.01)        # średnia suma goli zostaje
    assert m1[g > a].sum() == pytest.approx(m0[g > a].sum(), abs=0.005)                  # zwycięzca prawie bez zmian


def test_poziom_goli_przesuwa_sume_a_nie_proporcje():
    rng = np.random.default_rng(7)
    df, _, _ = sztuczna_liga(rng, kolejki=2)
    a = dopasuj_poisson(df, "2025-04-01", 200, 3.0)
    wiek, reszty = a.reszty_poziomu
    assert len(wiek) == len(df) and abs(reszty.mean()) < 0.2
    pa = a.prognoza("D0", "D1")
    a.ustaw_poziom(0.3)
    pb = a.prognoza("D0", "D1")
    assert pb.lam_g / pb.lam_a == pytest.approx(pa.lam_g / pa.lam_a)
    assert pb.lam_g + pb.lam_a > pa.lam_g + pa.lam_a
    a.ustaw_poziom(0.0)
    assert a.prognoza("D0", "D1").lam_g == pytest.approx(pa.lam_g)
