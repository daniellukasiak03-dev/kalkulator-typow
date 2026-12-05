"""Mecz w trakcie: szanse typów przy podanym wyniku i czasie gry.

To, co już się stało, jest stałe; losowana jest tylko reszta meczu, z tej samej prognozy co przed meczem.
Wynik to zwykła `Symulacja`, więc wszystkie typy (i ich kombinacje) liczy ten sam kod co przed meczem.

Czego tu NIE ma (aplikacja o tym mówi): czerwonych kartek, gry bez bramkarza, fauli taktycznych w końcówce,
doliczonego czasu, dogrywki w toku. Sprawdzian na historii: python -m sprawdzenie.live
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from model.sila import MAKS_GOLI, PrognozaKosz, PrognozaPoisson, _pmf
from model.symulacja import _WAGI_WEZLOW, _WEZLY, Symulacja, _punkty

CZESCI = {"pilka": 2, "hokej": 3, "koszykowka": 4}
MINUTY_CZESCI = {"pilka": 45.0, "hokej": 20.0}      # koszykówka: z prognozy (NBA 12, Euroliga 10)


@dataclass
class StanMeczu:
    czesc: int                          # część gry w toku, liczona od 0 (przerwa = początek następnej części)
    uplynelo: float                     # jaka część tej części gry już minęła (0-1)
    wynik: tuple[int, int]              # wynik teraz (gospodarz, gość)
    przed_czescia: tuple[int, int] | None = None   # wynik na początku tej części gry; None = nie podano

    def sprawdz(self, dyscyplina: str) -> None:
        if not 0 <= self.czesc < CZESCI[dyscyplina]:
            raise ValueError("nie ma takiej części gry (dogrywki w toku nie liczę)")
        if not 0 <= self.uplynelo < 1:
            raise ValueError("czas gry poza zakresem tej części meczu")
        if min(self.wynik) < 0:
            raise ValueError("wynik nie może być ujemny")
        if self.czesc == 0 or self.uplynelo == 0 and self.przed_czescia is None:
            self.przed_czescia = (0, 0) if self.czesc == 0 else self.wynik
        if self.przed_czescia is not None and (self.przed_czescia[0] > self.wynik[0] or self.przed_czescia[1] > self.wynik[1]
                                               or min(self.przed_czescia) < 0):
            raise ValueError("wynik na początku części gry nie może być wyższy niż obecny")

    def dotychczas(self, kolumn: int) -> tuple[np.ndarray, np.ndarray]:
        """Punkty już zdobyte, rozłożone na kolumny części gry. Gdy nie znamy podziału, wszystko trafia do pierwszej
        kolumny: sumy za połowę i mecz są wtedy dobre, a typy na samą bieżącą część są pomijane (`nieznane_czesci`)."""
        g, a = np.zeros(kolumn, dtype=int), np.zeros(kolumn, dtype=int)
        if kolumn == 1 or self.przed_czescia is None:
            g[0], a[0] = self.wynik
        else:
            g[0], a[0] = self.przed_czescia
            g[self.czesc] += self.wynik[0] - self.przed_czescia[0]
            a[self.czesc] += self.wynik[1] - self.przed_czescia[1]
        return g, a


def pozostalo(udzialy: np.ndarray, dyscyplina: str, stan: StanMeczu) -> np.ndarray:
    """Jaka część oczekiwanych punktów całego meczu przypada jeszcze na każdą kolumnę symulacji."""
    udz = np.asarray(udzialy, dtype=float)
    udz = udz / udz.sum()
    if len(udz) == 1:        # liga bez wyników części gry: zostaje sam upływ czasu
        return np.array([1.0 - (stan.czesc + stan.uplynelo) / CZESCI[dyscyplina]])
    r = udz.copy()
    r[:stan.czesc] = 0.0
    r[stan.czesc] *= 1.0 - stan.uplynelo
    return r


def symuluj_poisson_live(p: PrognozaPoisson, dyscyplina: str, stan: StanMeczu, n: int = 20000,
                         rng: np.random.Generator | None = None) -> Symulacja:
    rng = rng or np.random.default_rng()
    stan.sprawdz(dyscyplina)
    reszta = pozostalo(p.udzialy_okresow, dyscyplina, stan)
    r = float(reszta.sum())
    m = np.zeros((MAKS_GOLI + 1, MAKS_GOLI + 1))
    for zg, wg in zip(_WEZLY, _WAGI_WEZLOW):
        for za, wa in zip(_WEZLY, _WAGI_WEZLOW):
            lg = max(p.lam_g * r * np.exp(zg * p.sd_log_g - 0.5 * p.sd_log_g ** 2), 1e-9)
            la = max(p.lam_a * r * np.exp(za * p.sd_log_a - 0.5 * p.sd_log_a ** 2), 1e-9)
            m += wg * wa * np.outer(_pmf(lg)[0], _pmf(la)[0])
    # poprawka na remisy sprzed meczu słabnie z upływem czasu (na starcie jest taka sama jak przed meczem)
    i, j = np.indices(m.shape)
    remis = stan.wynik[0] + i == stan.wynik[1] + j
    if p.remis_bez_00:
        remis &= (stan.wynik[0] + i) > 0
    m[remis] *= p.mnoznik_remisow ** r
    m /= m.sum()
    los = np.minimum(np.searchsorted(np.cumsum(m.ravel()), rng.random(n)), m.size - 1)
    g, a = np.divmod(los, MAKS_GOLI + 1)
    kolumn = len(reszta)
    jak = reszta / r if r > 0 else np.full(kolumn, 1.0 / kolumn)
    bylo_g, bylo_a = stan.dotychczas(kolumn)
    okr_g, okr_a = bylo_g + rng.multinomial(g, jak), bylo_a + rng.multinomial(a, jak)
    dogr_g, dogr_a = np.zeros(n, dtype=int), np.zeros(n, dtype=int)
    karne = np.zeros(n, dtype=bool)
    if dyscyplina == "hokej":
        remis = okr_g.sum(axis=1) == okr_a.sum(axis=1)
        gosp = rng.random(n) < (p.dogr_gosp if p.dogr_gosp is not None else 0.5)
        dogr_g[remis & gosp] = 1
        dogr_a[remis & ~gosp] = 1
        karne = remis & (rng.random(n) < (p.udzial_karnych or 0.3))
    return Symulacja(dyscyplina, okr_g, okr_a, dogr_g, dogr_a, karne, None)


def symuluj_kosz_live(p: PrognozaKosz, stan: StanMeczu, n: int = 20000, rng: np.random.Generator | None = None,
                      przeniesienie: tuple[float, float] = (0.0, 0.0)) -> Symulacja:
    """`przeniesienie` = (dla różnicy, dla sumy): jaka część dotychczasowej niespodzianki (wynik ponad prognozę,
    w przeliczeniu na cały mecz) utrzymuje się w reszcie meczu. Współczynnik mnożony jest przez kwadrat części meczu,
    która już minęła: po jednej kwarcie tempo niewiele mówi, po trzech sporo. Zmierzone w sprawdzenie/live.py."""
    rng = rng or np.random.default_rng()
    stan.sprawdz("koszykowka")
    k0, f = stan.czesc, stan.uplynelo
    profil = np.asarray(p.profil_kwart, dtype=float)
    minelo = float(profil[:k0].sum() + profil[k0] * f)        # część oczekiwanych punktów meczu, która już padła
    pos = np.maximum(np.rint(p.tempo + rng.standard_normal(n) * p.sigma_tempo), 60).astype(int)
    eff_g = p.eff_g + rng.standard_normal(n) * p.se_eff_g
    eff_a = p.eff_a + rng.standard_normal(n) * p.se_eff_a
    nadw_r = (stan.wynik[0] - stan.wynik[1]) - (p.eff_g - p.eff_a) * p.tempo * minelo
    nadw_s = (stan.wynik[0] + stan.wynik[1]) - (p.eff_g + p.eff_a) * p.tempo * minelo
    if minelo > 0:
        # niespodzianka w przeliczeniu na cały mecz, na posiadanie; część z niej zostaje do końca
        dr = przeniesienie[0] * minelo ** 2 * nadw_r / minelo / p.tempo
        ds = przeniesienie[1] * minelo ** 2 * nadw_s / minelo / p.tempo
        eff_g, eff_a = eff_g + (ds + dr) / 2.0, eff_a + (ds - dr) / 2.0
    sk = p.skala_rozrzutu
    reszta_pos = np.argsort(rng.random((n, 4)), axis=1) < (pos % 4)[:, None]
    pos_kw = (pos // 4)[:, None] + reszta_pos.astype(int)
    bylo_g, bylo_a = stan.dotychczas(4)
    okr_g = np.tile(bylo_g, (n, 1))
    okr_a = np.tile(bylo_a, (n, 1))
    nadwyzka = np.full(n, float(nadw_r))
    for k in range(k0, 4):
        ile = pos_kw[:, k] if k > k0 else np.maximum(np.rint(pos_kw[:, k] * (1.0 - f)), 0).astype(int)
        mn = 4.0 * profil[k]
        korekta = (p.oddawanie[k - 1] * nadwyzka / (2.0 * pos_kw[:, k])) if k else 0.0
        g = _punkty(rng, ile, np.maximum(eff_g * mn - korekta, 0.5), *p.trojki_g, sk)
        a = _punkty(rng, ile, np.maximum(eff_a * mn + korekta, 0.5), *p.trojki_a, sk)
        okr_g[:, k] += g
        okr_a[:, k] += a
        nadwyzka += (g - a) - (eff_g - eff_a) * mn * ile
    roznica = okr_g.sum(axis=1) - okr_a.sum(axis=1)
    p_remis = float((roznica == 0).mean())
    blisko = (np.abs(roznica) >= 1) & (np.abs(roznica) <= 3)
    if p.mnoznik_remisow > 1.0 and blisko.any():
        szansa = min((p.mnoznik_remisow - 1.0) * p_remis / blisko.mean(), 1.0)
        zmiana = blisko & (rng.random(n) < szansa)
        goni_gosp, goni_gosc = zmiana & (roznica < 0), zmiana & (roznica > 0)
        okr_g[goni_gosp, 3] += -roznica[goni_gosp]
        okr_a[goni_gosc, 3] += roznica[goni_gosc]
    dogr_g, dogr_a = np.zeros(n, dtype=int), np.zeros(n, dtype=int)
    remis = okr_g.sum(axis=1) == okr_a.sum(axis=1)
    for _ in range(6):
        if not remis.any():
            break
        pd_ = np.maximum(np.rint(pos[remis] * 5.0 / p.minuty), 6).astype(int)
        dogr_g[remis] += _punkty(rng, pd_, eff_g[remis], *p.trojki_g, sk)
        dogr_a[remis] += _punkty(rng, pd_, eff_a[remis], *p.trojki_a, sk)
        remis = (okr_g.sum(axis=1) + dogr_g) == (okr_a.sum(axis=1) + dogr_a)
    if remis.any():
        gosp = rng.random(int(remis.sum())) < 0.5
        dogr_g[remis] += np.where(gosp, 2, 0)
        dogr_a[remis] += np.where(gosp, 0, 2)
    return Symulacja("koszykowka", okr_g, okr_a, dogr_g, dogr_a, np.zeros(n, dtype=bool), None)


def symuluj_live(p, dyscyplina: str, stan: StanMeczu, n: int = 20000, rng=None,
                 przeniesienie: tuple[float, float] = (0.0, 0.0)) -> Symulacja:
    if dyscyplina == "koszykowka":
        return symuluj_kosz_live(p, stan, n, rng, przeniesienie)
    return symuluj_poisson_live(p, dyscyplina, stan, n, rng)


def typ_otwarty(sym: Symulacja, stan: StanMeczu, okres: str) -> bool:
    """Czy typ na dany okres ma jeszcze sens: okres nie jest zakończony i znamy jego dotychczasowy wynik."""
    from model.rynki import OKRESY
    if okres in ("mecz", "reg"):
        return True
    kol = OKRESY[sym.dyscyplina][okres]
    if max(kol) < stan.czesc:
        return False                                  # ta część gry już się skończyła
    if stan.przed_czescia is None and min(kol) > 0 and min(kol) <= stan.czesc:
        return False                                  # nie wiemy, ile padło w tej części, a ile wcześniej
    return True
