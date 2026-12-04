"""Symulacja meczu. Z jednego zestawu przebiegów wychodzą wszystkie typy i ich kombinacje."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from model.sila import MAKS_GOLI, PrognozaKosz, PrognozaPoisson, _pmf

LICZBA_WARIANTOW = 40   # warianty parametrów do przedziału niepewności


@dataclass
class Symulacja:
    dyscyplina: str
    okresy_g: np.ndarray        # (N, liczba okresów) punkty w czasie regulaminowym
    okresy_a: np.ndarray
    dogr_g: np.ndarray          # punkty z dogrywki (hokej: 1 dla zwycięzcy, także po karnych)
    dogr_a: np.ndarray
    karne: np.ndarray           # hokej: mecz rozstrzygnięty w karnych
    wagi: np.ndarray | None = None   # (warianty, N): wagi do przedziału niepewności

    @property
    def n(self) -> int:
        return len(self.dogr_g)

    @property
    def reg_g(self):
        return self.okresy_g.sum(axis=1)

    @property
    def reg_a(self):
        return self.okresy_a.sum(axis=1)

    @property
    def kon_g(self):
        return self.reg_g + self.dogr_g

    @property
    def kon_a(self):
        return self.reg_a + self.dogr_a


def macierz_wynikow(lam_g: float, lam_a: float, mnoznik_remisow: float = 1.0) -> np.ndarray:
    m = np.outer(_pmf(lam_g)[0], _pmf(lam_a)[0])
    m[np.diag_indices_from(m)] *= mnoznik_remisow
    return m / m.sum()


_WEZLY, _WAGI_WEZLOW = np.polynomial.hermite_e.hermegauss(5)
_WAGI_WEZLOW = _WAGI_WEZLOW / _WAGI_WEZLOW.sum()
MIESZAJ_PARAMETRY = True


def macierz_z_niepewnoscia(p: PrognozaPoisson) -> np.ndarray:
    """Macierz wyników uśredniona po niepewności oceny drużyn (szersza przy małej liczbie danych)."""
    if not MIESZAJ_PARAMETRY:
        return macierz_wynikow(p.lam_g, p.lam_a, p.mnoznik_remisow)
    m = np.zeros((MAKS_GOLI + 1, MAKS_GOLI + 1))
    for zg, wg in zip(_WEZLY, _WAGI_WEZLOW):
        for za, wa in zip(_WEZLY, _WAGI_WEZLOW):
            # exp(z*sd - sd^2/2): średnia lambdy zostaje bez zmian
            lg = p.lam_g * np.exp(zg * p.sd_log_g - 0.5 * p.sd_log_g ** 2)
            la = p.lam_a * np.exp(za * p.sd_log_a - 0.5 * p.sd_log_a ** 2)
            m += wg * wa * macierz_wynikow(lg, la, p.mnoznik_remisow)
    return m


def symuluj_poisson(p: PrognozaPoisson, dyscyplina: str, n: int = 20000,
                    rng: np.random.Generator | None = None, niepewnosc: bool = True) -> Symulacja:
    rng = rng or np.random.default_rng()
    m = macierz_z_niepewnoscia(p)
    los = np.searchsorted(np.cumsum(m.ravel()), rng.random(n))
    los = np.minimum(los, m.size - 1)
    g, a = np.divmod(los, MAKS_GOLI + 1)
    udz = np.asarray(p.udzialy_okresow, dtype=float)
    udz = udz / udz.sum()
    okr_g, okr_a = rng.multinomial(g, udz), rng.multinomial(a, udz)
    dogr_g = np.zeros(n, dtype=int)
    dogr_a = np.zeros(n, dtype=int)
    karne = np.zeros(n, dtype=bool)
    if dyscyplina == "hokej":
        remis = g == a
        gosp = rng.random(n) < (p.dogr_gosp if p.dogr_gosp is not None else 0.5)
        dogr_g[remis & gosp] = 1
        dogr_a[remis & ~gosp] = 1
        karne = remis & (rng.random(n) < (p.udzial_karnych or 0.3))
    wagi = None
    if niepewnosc:
        wagi = np.empty((LICZBA_WARIANTOW, n))
        zg = rng.standard_normal(LICZBA_WARIANTOW) * p.sd_log_g
        za = rng.standard_normal(LICZBA_WARIANTOW) * p.sd_log_a
        baza = m[g, a]
        for j in range(LICZBA_WARIANTOW):
            mj = macierz_wynikow(p.lam_g * np.exp(zg[j]), p.lam_a * np.exp(za[j]), p.mnoznik_remisow)
            wagi[j] = mj[g, a] / baza
    return Symulacja(dyscyplina, okr_g, okr_a, dogr_g, dogr_a, karne, wagi)


def _punkty(rng, pos: np.ndarray, eff: np.ndarray, q3: float, q1: float, skala: float = 1.0) -> np.ndarray:
    """Punkty z `pos` posiadań: każde kończy się 3, 2, 1 lub 0 punktami.

    Więcej trójek (q3) przy tej samej skuteczności daje większy rozrzut wyniku.
    """
    q3 = np.minimum(q3, eff / 3.0 * 0.6)
    q2 = np.clip((eff - 3 * q3 - q1) / 2.0, 0.02, 0.9)
    n3 = rng.binomial(pos, q3)
    n2 = rng.binomial(pos - n3, np.clip(q2 / (1 - q3), 0, 1))
    n1 = rng.binomial(pos - n3 - n2, np.clip(q1 / np.maximum(1 - q3 - q2, 1e-6), 0, 1))
    pkt = 3 * n3 + 2 * n2 + n1
    if skala != 1.0:   # rozrzut dociągnięty do danych: odchylenie od średniej mnożone przez sqrt(skala)
        sr = pos * (3 * q3 + 2 * q2 + q1)
        pkt = np.maximum(np.rint(sr + np.sqrt(skala) * (pkt - sr)), 0).astype(int)
    return pkt


def symuluj_kosz(p: PrognozaKosz, n: int = 20000, rng: np.random.Generator | None = None,
                 niepewnosc: bool = True, profil_kwart: np.ndarray | None = None) -> Symulacja:
    rng = rng or np.random.default_rng()
    pos = np.maximum(np.rint(p.tempo + rng.standard_normal(n) * p.sigma_tempo), 60).astype(int)
    wspolny = rng.standard_normal(n) * p.sigma_wspolna
    # niepewność oceny drużyn wchodzi do symulacji: przy małej liczbie danych rozkład jest szerszy
    eff_g = p.eff_g + wspolny + rng.standard_normal(n) * p.se_eff_g
    eff_a = p.eff_a + wspolny + rng.standard_normal(n) * p.se_eff_a
    sk = p.skala_rozrzutu
    # posiadania na kwarty: równo, reszta losowo
    reszta = np.argsort(rng.random((n, 4)), axis=1) < (pos % 4)[:, None]
    pos_kw = (pos // 4)[:, None] + reszta.astype(int)
    okr_g = np.empty((n, 4), dtype=int)
    okr_a = np.empty((n, 4), dtype=int)
    for k in range(4):
        okr_g[:, k] = _punkty(rng, pos_kw[:, k], eff_g, *p.trojki_g, sk)
        okr_a[:, k] = _punkty(rng, pos_kw[:, k], eff_a, *p.trojki_a, sk)
    dogr_g = np.zeros(n, dtype=int)
    dogr_a = np.zeros(n, dtype=int)
    remis = okr_g.sum(axis=1) == okr_a.sum(axis=1)
    for _ in range(6):   # kolejne dogrywki po 5 minut
        ile = int(remis.sum())
        if ile == 0:
            break
        pd_ = np.maximum(np.rint(pos[remis] * 5.0 / 48.0), 6).astype(int)
        dogr_g[remis] += _punkty(rng, pd_, eff_g[remis], *p.trojki_g, sk)
        dogr_a[remis] += _punkty(rng, pd_, eff_a[remis], *p.trojki_a, sk)
        remis = (okr_g.sum(axis=1) + dogr_g) == (okr_a.sum(axis=1) + dogr_a)
    if remis.any():   # skrajnie rzadkie: rozstrzygamy rzutem monetą
        dogr_g[remis] += rng.integers(0, 2, int(remis.sum())) * 2 + 1
        remis2 = (okr_g.sum(axis=1) + dogr_g) == (okr_a.sum(axis=1) + dogr_a)
        dogr_g[remis2] += 1
    wagi = None
    if niepewnosc:
        # przybliżenie: różnica i suma w czasie regulaminowym mają rozkład zbliżony do normalnego
        x = np.stack([okr_g.sum(axis=1) - okr_a.sum(axis=1), okr_g.sum(axis=1) + okr_a.sum(axis=1)], axis=1).astype(float)
        sr = x.mean(axis=0)
        odw = np.linalg.inv(np.cov(x.T))
        wagi = np.empty((LICZBA_WARIANTOW, n))
        z = rng.standard_normal((LICZBA_WARIANTOW, 3))
        for j in range(LICZBA_WARIANTOW):
            dg, da, dt = z[j, 0] * p.se_eff_g, z[j, 1] * p.se_eff_a, z[j, 2] * p.se_tempo
            pg = p.tempo * dg + p.eff_g * dt
            pa = p.tempo * da + p.eff_a * dt
            d = np.array([pg - pa, pg + pa])
            # iloraz gęstości N(sr + d) / N(sr)
            wagi[j] = np.exp((x - sr) @ odw @ d - 0.5 * d @ odw @ d)
    return Symulacja("koszykowka", okr_g, okr_a, dogr_g, dogr_a, np.zeros(n, dtype=bool), wagi)
