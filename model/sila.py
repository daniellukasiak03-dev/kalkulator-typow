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


def _mnoznik_remisow(p: np.ndarray, remis: np.ndarray, w: np.ndarray, prior: float = 100.0,
                     p00: np.ndarray | float = 0.0, prior_f: float = 1.0) -> float:
    """Mnożnik f dla przekątnej macierzy wyników tak, by średnia szansa remisu zgadzała się z danymi.

    Po przemnożeniu przekątnej szansa remisu to f*p / (1 - p + f*p). Przy małej liczbie
    meczów f jest ściągane do `prior_f` (1 = brak poprawki) wagą `prior` meczów. `p00`: szansa wyniku 0:0, gdy mnożnik ma go nie obejmować
    (wtedy mnożona jest tylko reszta przekątnej: 1:1, 2:2, ...).
    """
    if w.sum() <= 0:
        return float(prior_f)
    cel = float((w * remis).sum())
    q = p - p00           # część przekątnej objęta mnożnikiem
    lo, hi = 0.5, 2.0
    for _ in range(40):
        f = 0.5 * (lo + hi)
        if (w * (p00 + f * q) / (1 - q + f * q)).sum() < cel:
            lo = f
        else:
            hi = f
    n = float(w.sum())
    return (n * f + prior * prior_f) / (n + prior)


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


def _wsp_poprawek(F: np.ndarray, r: np.ndarray, kara: float) -> np.ndarray:
    """Ile reszty różnicy tłumaczą cechy (regresja ze ściąganiem do zera).

    `kara` = liczba „meczów bez efektu" dopisanych do danych: przy małej historii poprawka jest mała.
    """
    if len(r) < 50 or F.shape[1] == 0:
        return np.zeros(F.shape[1])
    A = F.T @ F + kara * np.diag(F.var(axis=0) + 1e-9)
    return np.linalg.solve(A, F.T @ r)


def _ucz_poprawki(sila, m, r, poprawki, kara):
    """Dopasowuje współczynniki poprawek terminarza (na razie tylko "b2b") i zapisuje je w `sila`."""
    for nazwa in poprawki:
        if nazwa != "b2b":
            raise ValueError(f"Nieznana poprawka: {nazwa}")
    if "b2b" in poprawki:
        wsp = _wsp_poprawek(np.nan_to_num(m["b2b_r"].to_numpy(dtype=float))[:, None], r, kara)
        sila.wsp_poprawek = {"b2b": float(wsp[0])}


def _skladniki(sila, b2b: float) -> dict:
    """Poprawki różnicy (w golach / punktach, na korzyść gospodarza) dla jednego meczu."""
    if "b2b" in sila.wsp_poprawek and b2b:
        return {"b2b": sila.wsp_poprawek["b2b"] * b2b}
    return {}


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
    poprawki: dict = field(default_factory=dict)   # już wliczone w lam_g / lam_a; tu do pokazania
    remis_bez_00: bool = False       # mnożnik remisów nie obejmuje wyniku 0:0
    sciagniecie_sumy: float = 0.0    # o ile goli ściąganie do średniej ligi zmieniło sumę (do pokazania)
    pusta_bramka: float = 0.0        # hokej: część wygranych jednym golem, która kończy się dwoma (gol do pustej bramki)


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
    wsp_poprawek: dict = field(default_factory=dict)
    sciaganie_sumy: float = 1.0      # 1 = bez zmian; 0,7 = odchylenie sumy goli od średniej ligi liczy się w 70%
    remis_bez_00: bool = False
    skala_niepewnosci: float = 1.0   # mnożnik rozrzutu oceny drużyn w mieszaniu wyników (0 = czysty Poisson)
    pusta_bramka: float = 0.0        # hokej: patrz PrognozaPoisson.pusta_bramka
    mnoznik_poziomu: float = 1.0     # dogonienie poziomu ligi: już wliczone w mu_g / mu_a
    reszty_poziomu: tuple | None = None

    def ustaw_poziom(self, przesuniecie: float) -> None:
        """Dogonienie poziomu ligi: średnie goli obu stron mnożone tak, by suma meczu przesunęła się o `przesuniecie` goli."""
        mu_g, mu_a = self.mu_g / self.mnoznik_poziomu, self.mu_a / self.mnoznik_poziomu
        self.mnoznik_poziomu = float(np.clip(1.0 + przesuniecie / (mu_g + mu_a), 0.7, 1.4))
        self.mu_g, self.mu_a = mu_g * self.mnoznik_poziomu, mu_a * self.mnoznik_poziomu

    def prognoza(self, gosp: str, gosc: str, neutralny: bool = False, b2b: float = 0.0) -> PrognozaPoisson:
        """`b2b`: +1 gdy tylko gość grał wczoraj, -1 gdy tylko gospodarz, 0 w pozostałych przypadkach."""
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
        sciagniecie = 0.0
        if self.sciaganie_sumy != 1.0:
            # suma goli meczu odstaje od średniej ligi mniej, niż wynika z iloczynu ocen; proporcja między drużynami zostaje
            s, s0 = lam_g + lam_a, mu_g + mu_a
            s1 = s0 + self.sciaganie_sumy * (s - s0)
            lam_g, lam_a, sciagniecie = lam_g * s1 / s, lam_a * s1 / s, s1 - s
        skl = _skladniki(self, b2b)
        d = sum(skl.values())    # przesuwa różnicę, sumy nie rusza (wpływu na sumę w danych nie widać)
        lam_g, lam_a = max(lam_g + d / 2, 0.2), max(lam_a - d / 2, 0.2)
        prog = PrognozaPoisson(
            lam_g=float(lam_g), lam_a=float(lam_a),
            sd_log_g=float(self.skala_niepewnosci * np.sqrt(1 / (zg + self.k) + 1 / (pa + self.k))),
            sd_log_a=float(self.skala_niepewnosci * np.sqrt(1 / (za + self.k) + 1 / (pg + self.k))),
            mecze_g=float(ng), mecze_a=float(na), mnoznik_remisow=self.mnoznik_remisow,
            udzialy_okresow=self.udzialy_okresow, poprawki=skl,
            remis_bez_00=self.remis_bez_00, sciagniecie_sumy=float(sciagniecie),
            pusta_bramka=self.pusta_bramka)
        if self.dogr_b or self.dogr_c:
            x = np.log(lam_g / lam_a)
            prog.dogr_gosp = float(1 / (1 + np.exp(-(self.dogr_c + self.dogr_b * x))))
        return prog


def dopasuj_poisson(mecze: pd.DataFrame, dzien: str, polowiczny: float, k: float,
                    dogrywki: bool = False, iteracje: int = 40, waga_strzalow: float = 0.0,
                    poprawki: tuple = (), kara_poprawek: float = 300.0,
                    start: pd.DataFrame | None = None, start_dzien: str | None = None,
                    sciaganie_sumy: float = 1.0, remis_bez_00: bool = False, remisy_z: str | None = None,
                    remis_prior_n: float = 100.0, remis_prior_f: float = 1.0,
                    skala_niepewnosci: float = 1.0,
                    poziom_dni: float = 0.0, poziom_k: float = 100.0, pusta_bramka: float = 0.0) -> SilaPoisson:
    """Dopasowuje siłę drużyn z meczów rozegranych PRZED dniem `dzien`.

    `remisy_z`: nazwa kolumny (prawda / fałsz) wskazującej mecze, z których liczona jest poprawka na remisy.
    Europejskie puchary: siła drużyn z pucharów i lig krajowych razem, ale remisów w pucharach jest wyraźnie mniej
    niż w ligach (drużyny są mniej wyrównane, a model i tak ich nie doszacowuje), więc poprawka tylko z pucharów.

    `sciaganie_sumy` < 1: prognozowana suma goli meczu jest ściągana do średniej ligi (patrz `SilaPoisson.prognoza`).
    `remis_bez_00`: poprawka na remisy nie podnosi wyniku 0:0 (w danych nadwyżka remisów to 1:1, 2:2, nie 0:0).

    `start`: tabela ligi na dzień `start_dzien` (kolumny druzyna, m_dom, gz_dom, gs_dom, m_wyj, gz_wyj, gs_wyj),
    gdy nie mamy listy meczów. Z tabeli znamy gole i liczbę meczów, ale nie rywali, więc każdy mecz z tabeli
    liczymy jak mecz z przeciętną resztą ligi. Mecze z listy do dnia `start_dzien` są wtedy pomijane
    (są już w tabeli); późniejsze liczą się normalnie.

    `waga_strzalow` > 0: siła liczona z mieszanki goli i strzałów (kolumny strz_g / strz_a) przeliczonych
    na gole średnią skutecznością ligi. Strzały są mniej losowe niż gole, więc szybciej pokazują formę.
    """
    m = mecze[mecze["data"] < dzien]
    if start is not None and len(start) and start_dzien < dzien:
        m = m[m["data"] > start_dzien]
    else:
        start = None
    druzyny = sorted(set(m["gospodarz"]) | set(m["gosc"]) | (set(start["druzyna"]) if start is not None else set()))
    idx = {d: i for i, d in enumerate(druzyny)}
    n = len(druzyny)
    if len(m) == 0 and start is None:
        return SilaPoisson(druzyny, np.ones(0), np.ones(0), 1.4, 1.2, np.zeros(0), np.zeros(0),
                           np.zeros(0), k, indeks=idx)
    w = wagi_czasu(m["data"], dzien, polowiczny)
    ig = m["gospodarz"].map(idx).to_numpy(dtype=int)
    ia = m["gosc"].map(idx).to_numpy(dtype=int)
    gg = m["reg_g"].to_numpy(dtype=float)
    ga = m["reg_a"].to_numpy(dtype=float)
    t_dom = t_wyj = np.zeros(n)        # tabela startowa: ważone liczby meczów u siebie i na wyjeździe
    t_za = t_przeciw = np.zeros(n)
    w_m, gole_g, gole_a = float(w.sum()), float((w * gg).sum()), float((w * ga).sum())
    if start is not None:
        ws = float(wagi_czasu(pd.Series([start_dzien]), dzien, polowiczny)[0])
        it = start["druzyna"].map(idx).to_numpy()
        kol = {c: np.bincount(it, ws * start[c].to_numpy(dtype=float), n) for c in
               ("m_dom", "gz_dom", "gs_dom", "m_wyj", "gz_wyj", "gs_wyj")}
        t_dom, t_wyj = kol["m_dom"], kol["m_wyj"]
        t_za, t_przeciw = kol["gz_dom"] + kol["gz_wyj"], kol["gs_dom"] + kol["gs_wyj"]
        w_m += float(t_dom.sum())
        gole_g += float(kol["gz_dom"].sum())
        gole_a += float(kol["gs_dom"].sum())
        w_tab = t_dom + t_wyj > 0
        start_remisy = (it, ws * start["m_dom"].to_numpy(dtype=float),
                        start["r_dom"].to_numpy(dtype=float) / np.maximum(start["m_dom"].to_numpy(dtype=float), 1.0)) \
            if "r_dom" in start and start["r_dom"].notna().all() else None
    mu_g, mu_a = gole_g / w_m, gole_a / w_m
    rozciagnij = False
    sg, sa = gg, ga       # sygnał do oceny siły: gole albo mieszanka goli i strzałów
    if waga_strzalow > 0 and "strz_g" in m and m["strz_g"].notna().any():
        ma = (m["strz_g"].notna() & m["strz_a"].notna()).to_numpy()
        xg, xa = m["strz_g"].to_numpy(dtype=float), m["strz_a"].to_numpy(dtype=float)
        konw = (w[ma] * (gg[ma] + ga[ma])).sum() / max((w[ma] * (xg[ma] + xa[ma])).sum(), 1e-9)
        sg = np.where(ma, (1 - waga_strzalow) * gg + waga_strzalow * konw * np.nan_to_num(xg), gg)
        sa = np.where(ma, (1 - waga_strzalow) * ga + waga_strzalow * konw * np.nan_to_num(xa), ga)
        rozciagnij = True
    za = np.bincount(ig, w * sg, n) + np.bincount(ia, w * sa, n) + t_za
    przeciw = np.bincount(ig, w * sa, n) + np.bincount(ia, w * sg, n) + t_przeciw

    def reszta_ligi(x):       # średnia wartość x u pozostałych drużyn z tabeli (rywale z tabeli nie są znani)
        ile = int(w_tab.sum())
        return (x[w_tab].sum() - np.where(w_tab, x, 0.0)) / max(ile - 1, 1) if ile > 1 else np.ones(n)

    atak, obrona = np.ones(n), np.ones(n)
    for _ in range(iteracje):
        mian = np.bincount(ig, w * mu_g * obrona[ia], n) + np.bincount(ia, w * mu_a * obrona[ig], n)
        if start is not None:
            mian = mian + (t_dom * mu_g + t_wyj * mu_a) * reszta_ligi(obrona)
        atak = (za + k) / (mian + k)
        mian = np.bincount(ig, w * mu_a * atak[ia], n) + np.bincount(ia, w * mu_g * atak[ig], n)
        if start is not None:
            mian = mian + (t_dom * mu_a + t_wyj * mu_g) * reszta_ligi(atak)
        obrona = (przeciw + k) / (mian + k)
    if rozciagnij and len(m) >= 50:
        # Strzały przeliczane średnią skutecznością ligi spłaszczają różnice między drużynami
        # (dobre drużyny mają też lepszą skuteczność). Wykładnik dobrany na prawdziwych golach to koryguje.
        xg_, xa_ = np.log(atak[ig] * obrona[ia]), np.log(atak[ia] * obrona[ig])
        gam = 1.0
        for _ in range(20):
            eg, ea = mu_g * np.exp(gam * xg_), mu_a * np.exp(gam * xa_)
            poch = (w * (gg - eg) * xg_).sum() + (w * (ga - ea) * xa_).sum()
            hes = (w * eg * xg_ ** 2).sum() + (w * ea * xa_ ** 2).sum()
            gam += poch / max(hes, 1e-9)
        gam = float(np.clip(gam, 0.8, 1.6))
        atak, obrona = atak ** gam, obrona ** gam
    sila = SilaPoisson(druzyny, atak, obrona, mu_g, mu_a, za, przeciw,
                       np.bincount(ig, w, n) + np.bincount(ia, w, n) + t_dom + t_wyj, k, indeks=idx)
    lg, la = mu_g * atak[ig] * obrona[ia], mu_a * atak[ia] * obrona[ig]
    if poprawki and len(m):
        _ucz_poprawki(sila, m, (gg - ga) - (lg - la), tuple(poprawki), kara_poprawek)
    sila.sciaganie_sumy, sila.remis_bez_00 = float(sciaganie_sumy), bool(remis_bez_00)
    sila.skala_niepewnosci, sila.pusta_bramka = float(skala_niepewnosci), float(pusta_bramka)
    if sciaganie_sumy != 1.0 and len(m):
        s1 = (mu_g + mu_a) + sciaganie_sumy * (lg + la - mu_g - mu_a)
        lg, la = lg * s1 / (lg + la), la * s1 / (lg + la)
    # Poziom ligi (suma goli): reszty mecz po meczu; `poziom_dni` > 0 dogania je szybciej niż oceny drużyn (jak w koszykówce).
    wiek = (pd.Timestamp(dzien) - pd.to_datetime(m["data"])).dt.days.to_numpy(dtype=float)
    sila.reszty_poziomu = (wiek, (gg + ga) - (lg + la))
    if poziom_dni > 0 and len(m):
        sila.ustaw_poziom(przesuniecie_poziomu(wiek, sila.reszty_poziomu[1], poziom_dni, poziom_k))
        lg, la = lg * sila.mnoznik_poziomu, la * sila.mnoznik_poziomu
    lg_r, la_r, remis_r, w_r = lg, la, (gg == ga).astype(float), w
    if remisy_z and remisy_z in m:
        wyb = m[remisy_z].to_numpy(dtype=bool)
        lg_r, la_r, remis_r, w_r = lg[wyb], la[wyb], remis_r[wyb], w[wyb]
    if start is not None and start_remisy is not None:
        # remisy z tabeli startowej: mecze u siebie każdej drużyny liczone jak mecze z przeciętnym rywalem
        it, wt, udzial = start_remisy
        lt_g, lt_a = mu_g * atak[it], mu_a * obrona[it]
        if sciaganie_sumy != 1.0:
            s1 = (mu_g + mu_a) + sciaganie_sumy * (lt_g + lt_a - mu_g - mu_a)
            lt_g, lt_a = lt_g * s1 / (lt_g + lt_a), lt_a * s1 / (lt_g + lt_a)
        lg_r, la_r = np.concatenate([lg, lt_g]), np.concatenate([la, lt_a])
        remis_r, w_r = np.concatenate([remis_r, udzial]), np.concatenate([w, wt])
    sila.mnoznik_remisow = _mnoznik_remisow(szansa_remisu_poisson(lg_r, la_r), remis_r, w_r,
                                            p00=np.exp(-lg_r - la_r) if remis_bez_00 else 0.0,
                                            prior=remis_prior_n, prior_f=remis_prior_f)
    # udział goli w okresach (połowy / tercje)
    if "okresy_g" in m:
        ma = m["okresy_g"].notna().to_numpy()
        if ma.sum() >= 30:      # z kilku meczów podział goli na części gry byłby przypadkowy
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
    """(posiadania w całym meczu, tempo przeliczone na czas regulaminowy) ze statystyk meczu.

    Czas regulaminowy to 48 minut (NBA), chyba że statystyki podają inaczej (`minuty`, np. 40 w Eurolidze).
    """
    try:
        p = 0.5 * sum(st[f"fga_{s}"] + 0.44 * st[f"fta_{s}"] - st[f"oreb_{s}"] + st[f"straty_{s}"]
                      for s in "ga")
    except (KeyError, TypeError):
        return None
    minuty = float(st.get("minuty", 48))
    return p, p * minuty / (minuty + 5.0 * dogrywki)


def wariancja_posiadania(eff: float, q3: float, q1: float) -> float:
    """Wariancja punktów z jednego posiadania przy wynikach 3 / 2 / 1 / 0."""
    q2 = max((eff - 3 * q3 - q1) / 2.0, 0.02)
    return 9 * q3 + 4 * q2 + q1 - (3 * q3 + 2 * q2 + q1) ** 2


@dataclass
class PrognozaKosz:
    eff_g: float           # punkty na posiadanie
    eff_a: float
    tempo: float           # posiadania na 48 minut
    se_eff_g: float        # niepewność oceny drużyn
    se_eff_a: float
    se_tempo: float
    sigma_tempo: float     # rozrzut tempa w meczu (wspólny dla obu drużyn i wszystkich kwart)
    skala_rozrzutu: float  # mnożnik wariancji punktów względem prostego losowania posiadań (z danych)
    trojki_g: tuple[float, float]   # (trafione trójki na posiadanie, punkty z wolnych na posiadanie)
    trojki_a: tuple[float, float]
    mecze_g: float
    mecze_a: float
    profil_kwart: np.ndarray = field(default_factory=lambda: np.full(4, 0.25))   # udział punktów w kwartach
    oddawanie: np.ndarray = field(default_factory=lambda: np.zeros(3))  # ile przewagi wraca w kwartach 2-4
    mnoznik_remisow: float = 1.0
    poprawki: dict = field(default_factory=dict)   # w punktach różnicy; już wliczone w eff_g / eff_a
    minuty: float = 48.0                           # czas regulaminowy (dogrywka zawsze 5 minut)
    kwarty: bool = True                            # False: liga bez wyników kwart, liczymy tylko cały mecz

    def roznica(self) -> float:
        """Oczekiwana różnica punktów (gospodarz minus gość) w czasie regulaminowym."""
        return (self.eff_g - self.eff_a) * self.tempo

    def przesun(self, nazwa: str, punkty: float) -> None:
        """Przesuwa różnicę o `punkty` na korzyść gospodarza, nie ruszając sumy."""
        d = punkty / (2 * self.tempo)
        self.eff_g, self.eff_a = self.eff_g + d, self.eff_a - d
        self.poprawki = {**self.poprawki, nazwa: punkty}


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
    sigma_eff: float       # rozrzut skuteczności drużyny w meczu (reszty modelu)
    q3: np.ndarray         # trafione trójki na posiadanie
    q1: np.ndarray         # punkty z wolnych na posiadanie
    mecze: np.ndarray
    indeks: dict
    war_kwarty: float = 35.0          # wariancja punktów drużyny w kwarcie
    war_wspolna: float = 0.6          # część wspólna dla obu drużyn i całego meczu (tempo)
    profil_kwart: np.ndarray = field(default_factory=lambda: np.full(4, 0.25))
    oddawanie: np.ndarray = field(default_factory=lambda: np.zeros(3))
    mnoznik_remisow: float = 1.0
    wsp_poprawek: dict = field(default_factory=dict)
    minuty: float = 48.0
    kwarty: bool = True
    poziom: tuple = (0.0, 0.0)        # dogonienie poziomu ligi: (skuteczność na posiadanie drużyny, tempo); już wliczone
    reszty_poziomu: tuple | None = None

    def _skala(self) -> float:
        q3 = float(self.q3.mean()) if len(self.q3) else 0.13
        q1 = float(self.q1.mean()) if len(self.q1) else 0.17
        los = wariancja_posiadania(self.mu_eff, q3, q1) * self.mu_tempo / 4.0
        return float(np.clip((self.war_kwarty - self.war_wspolna) / los, 0.5, 2.0))

    def prognoza(self, gosp: str, gosc: str, neutralny: bool = False, b2b: float = 0.0) -> PrognozaKosz:
        """`b2b`: +1 gdy tylko gość grał wczoraj, -1 gdy tylko gospodarz, 0 w pozostałych przypadkach."""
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
        xt = np.zeros(1 + n)
        xt[0] = 1.0
        for t in (i, j):
            if t is not None:
                xt[1 + t] = 1.0
        brak = (i is None) + (j is None)       # nieznana drużyna: dodatkowa niepewność
        dod = brak * 0.04 ** 2
        sr3 = float(self.q3.mean()) if n else 0.13
        sr1 = float(self.q1.mean()) if n else 0.17
        tempo = self.mu_tempo + wart(self.tempo, i) + wart(self.tempo, j)
        skl = _skladniki(self, b2b)
        d = sum(skl.values()) / (2 * tempo)     # punkty różnicy przeliczone na skuteczność obu drużyn
        return PrognozaKosz(
            eff_g=self.mu_eff + dom + wart(self.atak, i) + wart(self.obrona, j) + d,
            eff_a=self.mu_eff - dom + wart(self.atak, j) + wart(self.obrona, i) - d,
            tempo=tempo, poprawki=skl, minuty=self.minuty, kwarty=self.kwarty,
            se_eff_g=float(np.sqrt(xg @ self.kow @ xg + dod)),
            se_eff_a=float(np.sqrt(xa @ self.kow @ xa + dod)),
            se_tempo=float(np.sqrt(xt @ self.kow_tempo @ xt + brak * 4.0)),
            sigma_tempo=float(np.sqrt(self.war_wspolna) * 4.0 / self.mu_eff),
            skala_rozrzutu=self._skala(),
            trojki_g=(wart(self.q3, i, sr3), wart(self.q1, i, sr1)),
            trojki_a=(wart(self.q3, j, sr3), wart(self.q1, j, sr1)),
            mecze_g=wart(self.mecze, i), mecze_a=wart(self.mecze, j),
            profil_kwart=self.profil_kwart, oddawanie=self.oddawanie,
            mnoznik_remisow=self.mnoznik_remisow)


def _grzbiet(X, y, w, kara):
    A = X.T @ (w[:, None] * X) + np.diag(kara)
    beta = np.linalg.solve(A, X.T @ (w * y))
    reszty = y - X @ beta
    sigma2 = float((w * reszty ** 2).sum() / max(w.sum(), 1e-9))
    return beta, np.linalg.inv(A) * sigma2, sigma2


def przesuniecie_poziomu(wiek_dni: np.ndarray, reszty: np.ndarray, polowiczny: float, k: float) -> float:
    """Średnia reszt ligi z wagą malejącą o połowę co `polowiczny` dni, ściągnięta do zera wagą `k` meczów."""
    w = np.power(0.5, np.maximum(wiek_dni, 0.0) / polowiczny)
    return float((w * reszty).sum() / (w.sum() + k))


def dopasuj_kosz(mecze: pd.DataFrame, dzien: str, polowiczny: float, grzbiet: float,
                 poprawki: tuple = (), kara_poprawek: float = 300.0,
                 poziom_dni: float = 0.0, poziom_k: float = 100.0) -> SilaKosz:
    """Wymaga kolumn: pos (posiadania), tempo48, pkt_g, pkt_a, t3m_g/a, ftm_g/a (mecze bez statystyk pomija).

    `poziom_dni` > 0: poziom ligi (skuteczność i tempo wszystkich drużyn razem) jest doganiany szybciej niż siła
    drużyn: do średnich ligi dodawana jest średnia reszt z ostatnich meczów ważona z połowicznym czasem `poziom_dni`
    i ściągnięta do zera wagą `poziom_k` meczów. Zmienia sumę punktów; różnica zmienia się tylko o tyle, o ile zmienia się tempo.

    Opcjonalnie kw_g / kw_a (listy punktów w kwartach) i zakonczenie: z nich liczony jest profil kwart,
    rozrzut w kwarcie, oddawanie przewagi i poprawka na dogrywki.
    """
    m = mecze[(mecze["data"] < dzien) & mecze["pos"].notna()]
    druzyny = sorted(set(m["gospodarz"]) | set(m["gosc"]))
    idx = {d: i for i, d in enumerate(druzyny)}
    n, G = len(druzyny), len(m)
    if G == 0:
        return SilaKosz(druzyny, np.zeros(0), np.zeros(0), np.zeros(0), 1.14, 0.012, 99.0,
                        np.zeros((2, 2)), np.zeros((1, 1)), 0.11, np.zeros(0), np.zeros(0),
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
    Xt = np.zeros((G, 1 + n))
    Xt[:, 0] = 1.0
    Xt[wiersz, 1 + ig] += 1.0
    Xt[wiersz, 1 + ia] += 1.0
    bt, kow_t, _ = _grzbiet(Xt, m["tempo48"].to_numpy(dtype=float), w,
                            np.concatenate([[1e-6], np.full(n, grzbiet)]))

    def stawka(kol):   # na posiadanie, ściągnięte do średniej ligi
        licz = np.bincount(ig, w * m[f"{kol}_g"].to_numpy(dtype=float), n) + \
               np.bincount(ia, w * m[f"{kol}_a"].to_numpy(dtype=float), n)
        mian = np.bincount(ig, w * pos, n) + np.bincount(ia, w * pos, n)
        sr = licz.sum() / mian.sum()
        return (licz + sr * 300.0) / (mian + 300.0)

    sila = SilaKosz(druzyny, beta[2:2 + n], beta[2 + n:], bt[1:], float(beta[0]), float(beta[1]),
                    float(bt[0]), kow, kow_t, float(np.sqrt(sigma2)), stawka("t3m"), stawka("ftm"),
                    np.bincount(ig, w, n) + np.bincount(ia, w, n), idx)
    if "minuty" in m:
        sila.minuty = float(m["minuty"].iloc[-1])
    wiek = (pd.Timestamp(dzien) - pd.to_datetime(m["data"])).dt.days.to_numpy(dtype=float)
    # reszty poziomu ligi: skuteczność obu drużyn razem (na posiadanie) i tempo, mecz po meczu
    sila.reszty_poziomu = (wiek, (y[:G] + y[G:]) - (X[:G] @ beta + X[G:] @ beta), m["tempo48"].to_numpy(dtype=float) - Xt @ bt)
    if poziom_dni > 0:
        sila.poziom = (przesuniecie_poziomu(wiek, sila.reszty_poziomu[1], poziom_dni, poziom_k) / 2.0,
                       przesuniecie_poziomu(wiek, sila.reszty_poziomu[2], poziom_dni, poziom_k))
        sila.mu_eff += sila.poziom[0]
        sila.mu_tempo += sila.poziom[1]
    if poprawki and len(m):
        reszta = (m["pkt_g"].to_numpy(dtype=float) - m["pkt_a"].to_numpy(dtype=float)) - (X[:G] @ beta - X[G:] @ beta) * pos
        _ucz_poprawki(sila, m, reszta, tuple(poprawki), kara_poprawek)
    if "kw_g" in m and m["kw_g"].notna().sum() >= 100:
        ma = m["kw_g"].notna().to_numpy()
        Qg = np.array(m["kw_g"][ma].tolist(), dtype=float)
        Qa = np.array(m["kw_a"][ma].tolist(), dtype=float)
        ww = w[ma]
        profil = (ww[:, None] * (Qg + Qa)).sum(axis=0)
        profil = profil / profil.sum()
        tempo_fit = (Xt @ bt)[ma]
        Eg = Qg - ((X[:G] @ beta)[ma] * tempo_fit)[:, None] * profil
        Ea = Qa - ((X[G:] @ beta)[ma] * tempo_fit)[:, None] * profil
        sr = lambda x: float((ww * x).sum() / ww.sum())
        sila.profil_kwart = profil
        sila.war_kwarty = float(np.mean([sr(0.5 * (Eg[:, k] ** 2 + Ea[:, k] ** 2)) for k in range(4)]))
        S, M = Eg + Ea, Eg - Ea
        kow_sum = np.mean([sr(S[:, k] * S[:, l]) for k in range(4) for l in range(k + 1, 4)])
        sila.war_wspolna = float(np.clip(kow_sum / 4.0, 0.05, 0.5 * sila.war_kwarty))
        odd = []
        for k in range(1, 4):   # ile wcześniejszej przewagi (ponad oczekiwaną) wraca w kwarcie k+1
            D = M[:, :k].sum(axis=1)
            odd.append(float(np.clip(-(ww * D * M[:, k]).sum() / (ww * D * D).sum(), 0.0, 0.4)))
        sila.oddawanie = np.array(odd)
        if "zakonczenie" in m:
            sigma_m = np.sqrt(sr(M.sum(axis=1) ** 2))
            m_fit = ((X[:G] @ beta)[ma] - (X[G:] @ beta)[ma]) * tempo_fit
            p_remis = np.exp(-0.5 * (m_fit / sigma_m) ** 2) / (sigma_m * np.sqrt(2 * np.pi))
            dogr = (m["zakonczenie"] != "REG").to_numpy(dtype=float)[ma]
            nn = float(ww.sum())
            f = (ww * dogr).sum() / (ww * p_remis).sum()
            sila.mnoznik_remisow = float(np.clip((nn * f + 100.0) / (nn + 100.0), 1.0, 3.0))
    else:
        # Liga bez wyników kwart: rozrzut bierzemy z całych meczów. Punkty drużyny w meczu mają wariancję
        # 4 * war_kwarty + 12 * war_wspolna, a kowariancja punktów obu drużyn to 16 * war_wspolna.
        sila.kwarty = False
        reg = (m["zakonczenie"] == "REG").to_numpy() if "zakonczenie" in m else np.ones(G, dtype=bool)
        if reg.sum() >= 100:
            wr = w[reg]
            Eg = (m["pkt_g"].to_numpy(dtype=float) - X[:G] @ beta * pos)[reg]
            Ea = (m["pkt_a"].to_numpy(dtype=float) - X[G:] @ beta * pos)[reg]
            sr = lambda x: float((wr * x).sum() / wr.sum())
            war = sr(0.5 * (Eg ** 2 + Ea ** 2))
            wspolna = float(np.clip(sr(Eg * Ea) / 16.0, 0.05, war / 8.0))
            sila.war_wspolna, sila.war_kwarty = wspolna, (war - 12.0 * wspolna) / 4.0
            sigma_m = np.sqrt(sr((Eg - Ea) ** 2))
            m_fit = (X[:G] @ beta - X[G:] @ beta) * pos
            p_remis = np.exp(-0.5 * (m_fit / sigma_m) ** 2) / (sigma_m * np.sqrt(2 * np.pi))
            nn = float(w.sum())
            f = (w * (~reg)).sum() / (w * p_remis).sum()
            sila.mnoznik_remisow = float(np.clip((nn * f + 100.0) / (nn + 100.0), 1.0, 3.0))
        else:   # za mało meczów: wartości typowe, przeskalowane z 12-minutowej kwarty
            sila.war_kwarty, sila.war_wspolna = 35.0 * sila.minuty / 48.0, 0.6 * sila.minuty / 48.0
    return sila
