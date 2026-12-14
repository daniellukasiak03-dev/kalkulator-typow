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


def macierz_wynikow(lam_g: float, lam_a: float, mnoznik_remisow: float = 1.0, bez_00: bool = False) -> np.ndarray:
    """`bez_00`: mnożnik remisów obejmuje 1:1, 2:2 itd., ale nie 0:0."""
    m = np.outer(_pmf(lam_g)[0], _pmf(lam_a)[0])
    p00 = m[0, 0]
    m[np.diag_indices_from(m)] *= mnoznik_remisow
    if bez_00:
        m[0, 0] = p00
    return m / m.sum()


def pusta_bramka(m: np.ndarray, e: float) -> np.ndarray:
    """Hokej: część `e` wyników z przewagą jednego gola zamienia się w przewagę dwóch goli (gol do pustej bramki).

    Prowadzący dostaje jednego gola więcej; remisy i wyższe przewagi bez zmian. Suma szans zostaje 1.
    """
    if e <= 0:
        return m
    m = m.copy()
    n = m.shape[0]
    g = np.arange(n - 2)                 # wyniki (g+1):g przechodzą w (g+2):g; ostatnie pole macierzy zostaje
    ruch_g, ruch_a = e * m[g + 1, g], e * m[g, g + 1]
    m[g + 1, g] -= ruch_g
    m[g + 2, g] += ruch_g
    m[g, g + 1] -= ruch_a
    m[g, g + 2] += ruch_a
    return m


def _lambdy(p: PrognozaPoisson) -> tuple[float, float]:
    """Średnie goli do macierzy: przy poprawce na pustą bramkę niższe o tyle, ile goli ona dokłada (suma meczu bez zmian)."""
    if p.pusta_bramka <= 0:
        return p.lam_g, p.lam_a
    m = macierz_wynikow(p.lam_g, p.lam_a, p.mnoznik_remisow, p.remis_bez_00)
    g, a = np.indices(m.shape)
    f = 1.0 - p.pusta_bramka * float(m[np.abs(g - a) == 1].sum()) / (p.lam_g + p.lam_a)
    return p.lam_g * f, p.lam_a * f


_WEZLY, _WAGI_WEZLOW = np.polynomial.hermite_e.hermegauss(5)
_WAGI_WEZLOW = _WAGI_WEZLOW / _WAGI_WEZLOW.sum()
MIESZAJ_PARAMETRY = True


def macierz_z_niepewnoscia(p: PrognozaPoisson) -> np.ndarray:
    """Macierz wyników uśredniona po niepewności oceny drużyn (szersza przy małej liczbie danych)."""
    lam_g, lam_a = _lambdy(p)
    if not MIESZAJ_PARAMETRY:
        return pusta_bramka(macierz_wynikow(lam_g, lam_a, p.mnoznik_remisow, p.remis_bez_00), p.pusta_bramka)
    m = np.zeros((MAKS_GOLI + 1, MAKS_GOLI + 1))
    for zg, wg in zip(_WEZLY, _WAGI_WEZLOW):
        for za, wa in zip(_WEZLY, _WAGI_WEZLOW):
            # exp(z*sd - sd^2/2): średnia lambdy zostaje bez zmian
            lg = lam_g * np.exp(zg * p.sd_log_g - 0.5 * p.sd_log_g ** 2)
            la = lam_a * np.exp(za * p.sd_log_a - 0.5 * p.sd_log_a ** 2)
            m += wg * wa * macierz_wynikow(lg, la, p.mnoznik_remisow, p.remis_bez_00)
    return pusta_bramka(m, p.pusta_bramka)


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
        lam_g, lam_a = _lambdy(p)
        for j in range(LICZBA_WARIANTOW):
            mj = pusta_bramka(macierz_wynikow(lam_g * np.exp(zg[j]), lam_a * np.exp(za[j]), p.mnoznik_remisow,
                                              p.remis_bez_00), p.pusta_bramka)
            wagi[j] = mj[g, a] / baza
    return Symulacja(dyscyplina, okr_g, okr_a, dogr_g, dogr_a, karne, wagi)


def _punkty(rng, pos: np.ndarray, eff: np.ndarray, q3: float, q1: float, skala: float = 1.0) -> np.ndarray:
    """Punkty z `pos` posiadań: każde kończy się 3, 2, 1 lub 0 punktami.

    Więcej trójek (q3) przy tej samej skuteczności daje większy rozrzut wyniku.
    `skala` dociąga rozrzut do zmierzonego w danych.
    """
    eff = np.maximum(eff, 0.05)      # skrajnie słaba drużyna z wylosowaną ujemną skutecznością (dogrywka): bez tego błąd losowania
    q3 = np.minimum(q3, eff / 3.0 * 0.6)
    q2 = np.clip((eff - 3 * q3 - q1) / 2.0, 0.02, 0.9)
    n3 = rng.binomial(pos, q3)
    n2 = rng.binomial(pos - n3, np.clip(q2 / (1 - q3), 0, 1))
    n1 = rng.binomial(pos - n3 - n2, np.clip(q1 / np.maximum(1 - q3 - q2, 1e-6), 0, 1))
    pkt = 3 * n3 + 2 * n2 + n1
    if skala != 1.0:
        sr = pos * (3 * q3 + 2 * q2 + q1)
        pkt = np.maximum(np.rint(sr + np.sqrt(skala) * (pkt - sr)), 0).astype(int)
    return pkt


def symuluj_kosz(p: PrognozaKosz, n: int = 20000, rng: np.random.Generator | None = None,
                 niepewnosc: bool = True) -> Symulacja:
    rng = rng or np.random.default_rng()
    # Dolna granica liczby posiadań: 60 (NBA, Euroliga). W lidze z małą liczbą punktów, liczonej z samych wyników,
    # umowne tempo bywa niższe (np. 52 w 2. lidze portugalskiej kobiet) i sztywne 60 zawyżało tam każdą prognozę o 15%.
    dol = 60.0 if p.tempo >= 62.0 else 0.8 * p.tempo
    pos = np.maximum(np.rint(p.tempo + rng.standard_normal(n) * p.sigma_tempo), dol).astype(int)
    # niepewność oceny drużyn wchodzi do symulacji: przy małej liczbie danych rozkład jest szerszy
    eff_g = p.eff_g + rng.standard_normal(n) * p.se_eff_g
    eff_a = p.eff_a + rng.standard_normal(n) * p.se_eff_a
    sk = p.skala_rozrzutu
    reszta = np.argsort(rng.random((n, 4)), axis=1) < (pos % 4)[:, None]   # posiadania na kwarty
    pos_kw = (pos // 4)[:, None] + reszta.astype(int)
    okr_g = np.empty((n, 4), dtype=int)
    okr_a = np.empty((n, 4), dtype=int)
    nadwyzka = np.zeros(n)      # przewaga gospodarza ponad oczekiwaną po dotychczasowych kwartach
    for k in range(4):
        mn = 4.0 * p.profil_kwart[k]
        # prowadzący ponad oczekiwania oddaje część przewagi (rezerwy, luz); gonieni odrabiają
        korekta = (p.oddawanie[k - 1] * nadwyzka / (2.0 * pos_kw[:, k])) if k else 0.0
        okr_g[:, k] = _punkty(rng, pos_kw[:, k], np.maximum(eff_g * mn - korekta, 0.5), *p.trojki_g, sk)
        okr_a[:, k] = _punkty(rng, pos_kw[:, k], np.maximum(eff_a * mn + korekta, 0.5), *p.trojki_a, sk)
        nadwyzka += (okr_g[:, k] - okr_a[:, k]) - (eff_g - eff_a) * mn * pos_kw[:, k]
    # dogrywki zdarzają się częściej, niż wynika z samego rozrzutu (gra na remis w końcówce)
    roznica = okr_g.sum(axis=1) - okr_a.sum(axis=1)
    p_remis = float((roznica == 0).mean())
    blisko = (np.abs(roznica) >= 1) & (np.abs(roznica) <= 3)
    if p.mnoznik_remisow > 1.0 and blisko.any():
        szansa = min((p.mnoznik_remisow - 1.0) * p_remis / blisko.mean(), 1.0)
        zmiana = blisko & (rng.random(n) < szansa)
        goni_gosp = zmiana & (roznica < 0)
        goni_gosc = zmiana & (roznica > 0)
        okr_g[goni_gosp, 3] += -roznica[goni_gosp]
        okr_a[goni_gosc, 3] += roznica[goni_gosc]
    dogr_g = np.zeros(n, dtype=int)
    dogr_a = np.zeros(n, dtype=int)
    remis = okr_g.sum(axis=1) == okr_a.sum(axis=1)
    for _ in range(6):   # kolejne dogrywki po 5 minut
        if not remis.any():
            break
        pd_ = np.maximum(np.rint(pos[remis] * 5.0 / p.minuty), 6).astype(int)
        dogr_g[remis] += _punkty(rng, pd_, eff_g[remis], *p.trojki_g, sk)
        dogr_a[remis] += _punkty(rng, pd_, eff_a[remis], *p.trojki_a, sk)
        remis = (okr_g.sum(axis=1) + dogr_g) == (okr_a.sum(axis=1) + dogr_a)
    if remis.any():   # skrajnie rzadkie: rozstrzygamy losowo
        gosp = rng.random(int(remis.sum())) < 0.5
        dogr_g[remis] += np.where(gosp, 2, 0)
        dogr_a[remis] += np.where(gosp, 0, 2)
    wagi = None
    if niepewnosc:
        # przybliżenie: różnica i suma w czasie regulaminowym mają rozkład zbliżony do normalnego
        x = np.stack([okr_g.sum(axis=1) - okr_a.sum(axis=1),
                      okr_g.sum(axis=1) + okr_a.sum(axis=1)], axis=1).astype(float)
        sr = x.mean(axis=0)
        odw = np.linalg.inv(np.cov(x.T))
        wagi = np.empty((LICZBA_WARIANTOW, n))
        z = rng.standard_normal((LICZBA_WARIANTOW, 3))
        for j in range(LICZBA_WARIANTOW):
            dg, da, dt = z[j, 0] * p.se_eff_g, z[j, 1] * p.se_eff_a, z[j, 2] * p.se_tempo
            pg = p.tempo * dg + p.eff_g * dt
            pa = p.tempo * da + p.eff_a * dt
            d = np.array([pg - pa, pg + pa])
            wagi[j] = np.exp((x - sr) @ odw @ d - 0.5 * d @ odw @ d)   # iloraz gęstości
    if not p.kwarty:    # liga bez wyników kwart: podział na kwarty nie był mierzony, zostaje sam cały mecz
        okr_g, okr_a = okr_g.sum(axis=1, keepdims=True), okr_a.sum(axis=1, keepdims=True)
    return Symulacja("koszykowka", okr_g, okr_a, dogr_g, dogr_a, np.zeros(n, dtype=bool), wagi)
