"""Siła drużyn z wyników: poprawka na rywali, większa waga nowszych meczów, ściąganie do średniej ligi.

Dwa modele:
- Poissona (piłka, hokej): atak i obrona każdej drużyny jako mnożniki średniej ligi,
- koszykarski: skuteczność na posiadanie w ataku i obronie oraz tempo (regresja grzbietowa).

Wszystko liczone z czasu regulaminowego, więc dogrywki nie są doliczane drugi raz.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MAKS_GOLI = 15


def wagi_czasu(daty: pd.Series, dzien: str, polowiczny: float) -> np.ndarray:
    wiek = (pd.Timestamp(dzien) - pd.to_datetime(daty)).dt.days.to_numpy(dtype=float)
    return np.power(0.5, np.maximum(wiek, 0.0) / polowiczny)


def _pmf(lam: np.ndarray, maks: int = MAKS_GOLI) -> np.ndarray:
    """Rozkład Poissona dla wektora lambd: tablica (len(lam), maks+1)."""
    lam = np.atleast_1d(np.asarray(lam, dtype=float))
    k = np.arange(maks + 1)
    logfakt = np.concatenate([[0.0], np.cumsum(np.log(np.arange(1, maks + 1)))])
    return np.exp(k[None, :] * np.log(lam[:, None]) - lam[:, None] - logfakt[None, :])


def szansa_remisu_poisson(lh, la) -> np.ndarray:
    return (_pmf(lh) * _pmf(la)).sum(axis=1)


def _mnoznik_remisow(p: np.ndarray, remis: np.ndarray, w: np.ndarray, prior: float = 100.0) -> float:
    """Mnożnik f dla przekątnej macierzy wyników tak, by średnia szansa remisu zgadzała się z danymi.

    Po przemnożeniu przekątnej szansa remisu to f*p / (1 - p + f*p). Przy małej liczbie
    meczów f jest ściągane do 1 (brak poprawki).
    """
    if w.sum() <= 0:
        return 1.0
    cel = float((w * remis).sum())
    lo, hi = 0.5, 2.0
    for _ in range(40):
        f = 0.5 * (lo + hi)
        if (w * f * p / (1 - p + f * p)).sum() < cel:
            lo = f
        else:
            hi = f
    n = float(w.sum())
    return (n * f + prior * 1.0) / (n + prior)


def _logistyczna(x: np.ndarray, y: np.ndarray, w: np.ndarray, grzbiet: float = 25.0) -> tuple[float, float]:
    """P(y=1) = 1/(1+exp(-(c + b*x))), z karą ściągającą b i c do zera."""
    b = c = 0.0
    for _ in range(25):
        p = 1 / (1 + np.exp(-(c + b * x)))
        g = np.array([(w * (y - p)).sum() - grzbiet * c, (w * (y - p) * x).sum() - grzbiet * b])
        v = w * p * (1 - p)
        h = np.array([[v.sum() + grzbiet, (v * x).sum()], [(v * x).sum(), (v * x * x).sum() + grzbiet]])
        krok = np.linalg.solve(h, g)
        c, b = c + krok[0], b + krok[1]
    return float(c), float(b)


@dataclass
class PrognozaPoisson:
    lam_g: float
    lam_a: float
    sd_log_g: float      # niepewność parametrów (odchylenie logarytmu lambdy)
    sd_log_a: float
    mecze_g: float       # ważona liczba meczów gospodarza i gościa w danych
    mecze_a: float
    mnoznik_remisow: float
    udzialy_okresow: np.ndarray
    dogr_gosp: float | None = None   # hokej: szansa gospodarza w dogrywce / karnych
    udzial_karnych: float | None = None


@dataclass
class SilaPoisson:
    druzyny: list[str]
    atak: np.ndarray
    obrona: np.ndarray
    mu_g: float
    mu_a: float
    gole_za: np.ndarray       # ważone gole strzelone i stracone (do niepewności)
    gole_przeciw: np.ndarray
    mecze: np.ndarray         # ważona liczba meczów
    k: float
    mnoznik_remisow: float = 1.0
    udzialy_okresow: np.ndarray = field(default_factory=lambda: np.array([1.0]))
    dogr_c: float = 0.0
    dogr_b: float = 0.0
    udzial_karnych: float = 0.3
    indeks: dict = field(default_factory=dict)

    def prognoza(self, gosp: str, gosc: str, neutralny: bool = False) -> PrognozaPoisson:
        def par(d):
            i = self.indeks.get(d)
            if i is None:   # nieznana drużyna: średnia ligi, zerowa liczba danych
                return 1.0, 1.0, 0.0, 0.0, 0.0
            return self.atak[i], self.obrona[i], self.gole_za[i], self.gole_przeciw[i], self.mecze[i]

        ag, og, zg, pg, ng = par(gosp)
        aa, oa, za, pa, na = par(gosc)
        mu_g, mu_a = self.mu_g, self.mu_a
        if neutralny:
            mu_g = mu_a = float(np.sqrt(mu_g * mu_a))
        lam_g, lam_a = mu_g * ag * oa, mu_a * aa * og
        prog = PrognozaPoisson(
            lam_g=float(lam_g), lam_a=float(lam_a),
            sd_log_g=float(np.sqrt(1 / (zg + self.k) + 1 / (pa + self.k))),
            sd_log_a=float(np.sqrt(1 / (za + self.k) + 1 / (pg + self.k))),
            mecze_g=float(ng), mecze_a=float(na), mnoznik_remisow=self.mnoznik_remisow,
            udzialy_okresow=self.udzialy_okresow)
        if self.dogr_b or self.dogr_c:
            x = np.log(lam_g / lam_a)
            prog.dogr_gosp = float(1 / (1 + np.exp(-(self.dogr_c + self.dogr_b * x))))
        return prog


def dopasuj_poisson(mecze: pd.DataFrame, dzien: str, polowiczny: float, k: float,
                    dogrywki: bool = False, iteracje: int = 40) -> SilaPoisson:
    """Dopasowuje siłę drużyn z meczów rozegranych PRZED dniem `dzien`."""
    m = mecze[mecze["data"] < dzien]
    druzyny = sorted(set(m["gospodarz"]) | set(m["gosc"]))
    idx = {d: i for i, d in enumerate(druzyny)}
    n = len(druzyny)
    if len(m) == 0:
        return SilaPoisson(druzyny, np.ones(0), np.ones(0), 1.4, 1.2, np.zeros(0), np.zeros(0),
                           np.zeros(0), k, indeks=idx)
    w = wagi_czasu(m["data"], dzien, polowiczny)
    ig = m["gospodarz"].map(idx).to_numpy()
    ia = m["gosc"].map(idx).to_numpy()
    gg = m["reg_g"].to_numpy(dtype=float)
    ga = m["reg_a"].to_numpy(dtype=float)
    mu_g, mu_a = float((w * gg).sum() / w.sum()), float((w * ga).sum() / w.sum())
    za = np.bincount(ig, w * gg, n) + np.bincount(ia, w * ga, n)
    przeciw = np.bincount(ig, w * ga, n) + np.bincount(ia, w * gg, n)
    atak, obrona = np.ones(n), np.ones(n)
    for _ in range(iteracje):
        mian = np.bincount(ig, w * mu_g * obrona[ia], n) + np.bincount(ia, w * mu_a * obrona[ig], n)
        atak = (za + k) / (mian + k)
        mian = np.bincount(ig, w * mu_a * atak[ia], n) + np.bincount(ia, w * mu_g * atak[ig], n)
        obrona = (przeciw + k) / (mian + k)
    sila = SilaPoisson(druzyny, atak, obrona, mu_g, mu_a, za, przeciw,
                       np.bincount(ig, w, n) + np.bincount(ia, w, n), k, indeks=idx)
    lg, la = mu_g * atak[ig] * obrona[ia], mu_a * atak[ia] * obrona[ig]
    sila.mnoznik_remisow = _mnoznik_remisow(szansa_remisu_poisson(lg, la), (gg == ga).astype(float), w)
    # udział goli w okresach (połowy / tercje)
    if "okresy_g" in m:
        ma = m["okresy_g"].notna().to_numpy()
        if ma.any():
            okr = np.array([np.add(json.loads(a), json.loads(b)) for a, b in
                            zip(m["okresy_g"][ma], m["okresy_a"][ma])], dtype=float)
            sumy = (w[ma][:, None] * okr).sum(axis=0)
            if sumy.sum() > 0:
                sila.udzialy_okresow = sumy / sumy.sum()
    if dogrywki:
        po = (m["zakonczenie"] != "REG").to_numpy()
        if po.sum() >= 20:
            y = (m["pkt_g"] > m["pkt_a"]).to_numpy(dtype=float)[po]
            sila.dogr_c, sila.dogr_b = _logistyczna(np.log(lg[po] / la[po]), y, w[po])
            sila.udzial_karnych = float((w[po] * (m["zakonczenie"] == "SO").to_numpy()[po]).sum() / w[po].sum())
        if sila.dogr_c == 0 and sila.dogr_b == 0:
            sila.dogr_c = 1e-9
    return sila


# ---------------------------------------------------------------- koszykówka

def posiadania(st: dict, dogrywki: int = 0) -> tuple[float, float] | None:
    """(posiadania w całym meczu, tempo przeliczone na 48 minut) ze statystyk meczu."""
    try:
        p = 0.5 * sum(st[f"fga_{s}"] + 0.44 * st[f"fta_{s}"] - st[f"oreb_{s}"] + st[f"straty_{s}"]
                      for s in "ga")
    except (KeyError, TypeError):
        return None
    return p, p * 48.0 / (48.0 + 5.0 * dogrywki)


@dataclass
class PrognozaKosz:
    eff_g: float           # punkty na posiadanie
    eff_a: float
    tempo: float           # posiadania na 48 minut
    se_eff_g: float        # niepewność parametrów
    se_eff_a: float
    se_tempo: float
    sigma_wspolna: float   # wspólny dla obu drużyn rozrzut skuteczności w meczu
    skala_rozrzutu: float  # mnożnik wariancji punktów względem losowania posiadań (z danych)
    sigma_tempo: float
    trojki_g: tuple[float, float]   # (trafione trójki na posiadanie, punkty z wolnych na posiadanie)
    trojki_a: tuple[float, float]
    mecze_g: float
    mecze_a: float


@dataclass
class SilaKosz:
    druzyny: list[str]
    atak: np.ndarray       # punkty na posiadanie ponad średnią
    obrona: np.ndarray     # punkty tracone na posiadanie ponad średnią
    tempo: np.ndarray
    mu_eff: float
    dom: float
    mu_tempo: float
    kow: np.ndarray        # macierz kowariancji parametrów skuteczności
    kow_tempo: np.ndarray
    sigma_eff: float       # całkowity rozrzut skuteczności drużyny w meczu (reszty modelu)
    rho: float             # korelacja reszt skuteczności obu drużyn w tym samym meczu
    sigma_tempo: float
    q3: np.ndarray         # trafione trójki na posiadanie
    q1: np.ndarray         # punkty z wolnych na posiadanie
    mecze: np.ndarray
    indeks: dict

    def _skala(self) -> float:
        """Ile wariancji „własnej" drużyny wynika z danych względem prostego losowania posiadań."""
        if len(self.q3) == 0:
            return 1.0
        los = wariancja_posiadania(self.mu_eff, float(self.q3.mean()), float(self.q1.mean())) / self.mu_tempo
        wlasna = self.sigma_eff ** 2 * (1 - max(self.rho, 0.0))
        return float(np.clip(wlasna / los, 0.5, 1.6))

    def prognoza(self, gosp: str, gosc: str, neutralny: bool = False) -> PrognozaKosz:
        n = len(self.druzyny)
        i, j = self.indeks.get(gosp), self.indeks.get(gosc)
        dom = 0.0 if neutralny else self.dom

        def wektor(atak, obr, znak):
            x = np.zeros(2 + 2 * n)
            x[0], x[1] = 1.0, znak * (0.0 if neutralny else 1.0)
            if atak is not None:
                x[2 + atak] = 1.0
            if obr is not None:
                x[2 + n + obr] = 1.0
            return x

        def wart(tab, i, domyslna=0.0):
            return float(tab[i]) if i is not None else domyslna

        xg, xa = wektor(i, j, 1), wektor(j, i, -1)
        eff_g = self.mu_eff + dom + wart(self.atak, i) + wart(self.obrona, j)
        eff_a = self.mu_eff - dom + wart(self.atak, j) + wart(self.obrona, i)
        xt = np.zeros(1 + n)
        xt[0] = 1.0
        for t in (i, j):
            if t is not None:
                xt[1 + t] = 1.0
        # nieznana drużyna: niepewność jak przy samym priorze
        brak = (i is None) + (j is None)
        dod = brak * self.sigma_eff ** 2
        sr3, sr1 = float(self.q3.mean()) if n else 0.13, float(self.q1.mean()) if n else 0.18
        return PrognozaKosz(
            eff_g=eff_g, eff_a=eff_a, tempo=self.mu_tempo + wart(self.tempo, i) + wart(self.tempo, j),
            se_eff_g=float(np.sqrt(xg @ self.kow @ xg + dod)),
            se_eff_a=float(np.sqrt(xa @ self.kow @ xa + dod)),
            se_tempo=float(np.sqrt(xt @ self.kow_tempo @ xt + brak * 4.0)),
            sigma_wspolna=self.sigma_eff * float(np.sqrt(max(self.rho, 0.0))),
            skala_rozrzutu=self._skala(), sigma_tempo=self.sigma_tempo,
            trojki_g=(wart(self.q3, i, sr3), wart(self.q1, i, sr1)),
            trojki_a=(wart(self.q3, j, sr3), wart(self.q1, j, sr1)),
            mecze_g=wart(self.mecze, i), mecze_a=wart(self.mecze, j))


def wariancja_posiadania(eff: float, q3: float, q1: float) -> float:
    """Wariancja punktów z jednego posiadania przy wynikach 3 / 2 / 1 / 0."""
    q2 = max((eff - 3 * q3 - q1) / 2.0, 0.02)
    return 9 * q3 + 4 * q2 + q1 - (3 * q3 + 2 * q2 + q1) ** 2


def _grzbiet(X, y, w, kara):
    A = X.T @ (w[:, None] * X) + np.diag(kara)
    beta = np.linalg.solve(A, X.T @ (w * y))
    reszty = y - X @ beta
    sigma2 = float((w * reszty ** 2).sum() / max(w.sum(), 1e-9))
    return beta, np.linalg.inv(A) * sigma2, sigma2


def dopasuj_kosz(mecze: pd.DataFrame, dzien: str, polowiczny: float, grzbiet: float) -> SilaKosz:
    """Wymaga kolumn: pos (posiadania), tempo48, pkt_g, pkt_a, t3m_g/a, ftm_g/a (mecze bez statystyk pomija)."""
    m = mecze[(mecze["data"] < dzien) & mecze["pos"].notna()]
    druzyny = sorted(set(m["gospodarz"]) | set(m["gosc"]))
    idx = {d: i for i, d in enumerate(druzyny)}
    n, G = len(druzyny), len(m)
    if G == 0:
        return SilaKosz(druzyny, np.zeros(0), np.zeros(0), np.zeros(0), 1.14, 0.012, 99.0,
                        np.zeros((2, 2)), np.zeros((1, 1)), 0.11, 0.1, 4.5, np.zeros(0), np.zeros(0),
                        np.zeros(0), idx)
    w = wagi_czasu(m["data"], dzien, polowiczny)
    ig, ia = m["gospodarz"].map(idx).to_numpy(), m["gosc"].map(idx).to_numpy()
    pos = m["pos"].to_numpy(dtype=float)
    nie_neutr = 1.0 - m["neutralny"].to_numpy(dtype=float)
    wiersz = np.arange(G)
    X = np.zeros((2 * G, 2 + 2 * n))
    X[:, 0] = 1.0
    X[:G, 1], X[G:, 1] = nie_neutr, -nie_neutr
    X[wiersz, 2 + ig] = 1.0
    X[wiersz, 2 + n + ia] = 1.0
    X[G + wiersz, 2 + ia] = 1.0
    X[G + wiersz, 2 + n + ig] = 1.0
    y = np.concatenate([m["pkt_g"].to_numpy() / pos, m["pkt_a"].to_numpy() / pos])
    kara = np.concatenate([[1e-6, 1e-6], np.full(2 * n, grzbiet)])
    beta, kow, sigma2 = _grzbiet(X, y, np.concatenate([w, w]), kara)
    sigma_eff = float(np.sqrt(sigma2))
    reszty = y - X @ beta
    rho = float((w * reszty[:G] * reszty[G:]).sum() / max((w * 0.5 * (reszty[:G] ** 2 + reszty[G:] ** 2)).sum(), 1e-9))
    Xt = np.zeros((G, 1 + n))
    Xt[:, 0] = 1.0
    Xt[wiersz, 1 + ig] += 1.0
    Xt[wiersz, 1 + ia] += 1.0
    bt, kow_t, s2t = _grzbiet(Xt, m["tempo48"].to_numpy(dtype=float), w,
                              np.concatenate([[1e-6], np.full(n, grzbiet)]))
    # trójki i wolne na posiadanie, ściągnięte do średniej ligi
    def stawka(kol):
        licz = np.bincount(ig, w * m[f"{kol}_g"].to_numpy(dtype=float), n) + \
               np.bincount(ia, w * m[f"{kol}_a"].to_numpy(dtype=float), n)
        mian = np.bincount(ig, w * pos, n) + np.bincount(ia, w * pos, n)
        sr = licz.sum() / mian.sum()
        return (licz + sr * 300.0) / (mian + 300.0)

    return SilaKosz(druzyny, beta[2:2 + n], beta[2 + n:], bt[1:], float(beta[0]), float(beta[1]),
                    float(bt[0]), kow, kow_t, sigma_eff, rho, float(np.sqrt(s2t)), stawka("t3m"),
                    stawka("ftm"), np.bincount(ig, w, n) + np.bincount(ia, w, n), idx)
