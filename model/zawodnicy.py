"""Rynki zawodników (NBA): punkty, zbiórki, asysty, trafione trójki i ich suma.

Oczekiwana wartość = średnia zawodnika z tego sezonu, w której nowsze mecze ważą więcej. Rozkład wokół niej jest
ujemny dwumianowy: rozrzut większy niż w rzucie monetą, bo zmieniają się minuty i forma dnia. Szansa jest liczona
PRZY ZAŁOŻENIU, ŻE ZAWODNIK ZAGRA w zwykłym dla siebie wymiarze. Ustawienia dobrane na sezonie 2024/25
(python -m sprawdzenie.zawodnicy), kalibracja sprawdzona na późniejszych.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from model.braki import minuty

STATY = {"pkt": "punkty", "zb": "zbiórki", "as": "asysty", "3pt": "trafione trójki", "pza": "punkty + zbiórki + asysty"}
MIN_MECZOW = 8          # tyle meczów w sezonie, zanim liczymy rynki zawodnika
MIN_MINUT = 15.0        # i średnio tyle minut: rezerwowi z końca ławki są zbyt nieprzewidywalni
# Dobrane na sezonie 2024/25: po ilu meczach wstecz waga spada o połowę oraz rozrzut każdej statystyki.
POLOWICZNY = 10.0
# Wariancja wyniku wokół oczekiwanej wartości = c * oczekiwana^alfa (zmierzone w 8 grupach zawodników).
# Przy punktach rozrzut rośnie wolniej niż średnia: zawodnik z 25 pkt jest względnie stabilniejszy niż ten z 8.
WARIANCJA = {"pkt": (5.777, 0.770), "zb": (1.439, 1.003), "as": (1.405, 0.931), "3pt": (1.266, 0.989), "pza": (9.491, 0.643)}
# Okoliczności meczu (sezon 2024/25): oczekiwana wartość jest mnożona przez 1 + stała + b * (brak kolegów / 10) + t * (tempo - 1).
#   brak kolegów = punkty zawodników rotacji, których dziś nie ma, ponad to, co już siedzi w średniej zawodnika
#   tempo        = prognoza punktów drużyny w tym meczu / średnia jej punktów z ostatnich 20 meczów
# Gra u siebie i mecz dzień po dniu nie obroniły się, gdy liczyć je razem z powyższymi.
OKOLICZNOSCI = {"pkt": (-0.0446, 0.0513, 0.509), "zb": (-0.0381, 0.0327, 0.1601), "as": (-0.0399, 0.0387, 0.9343),
                "3pt": (-0.0616, 0.0453, 0.7935), "pza": (-0.0382, 0.0461, 0.4901)}


def _liczba(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def staty_z_boxu(z: dict) -> dict | None:
    """Statystyki jednego zawodnika z zapisu meczu; None, gdy nie grał albo w zapisie brakuje zbiórek i asyst."""
    m = minuty(z.get("MIN"))
    if m <= 0 or "REB" not in z or "AST" not in z:
        return None
    pkt, zb, asy = _liczba(z.get("PTS")), _liczba(z.get("REB")), _liczba(z.get("AST"))
    return {"min": m, "pkt": pkt, "zb": zb, "as": asy, "3pt": _liczba(str(z.get("3PT", "0")).split("-")[0]), "pza": pkt + zb + asy}


class Zawodnicy:
    def __init__(self, polowiczny: float = POLOWICZNY):
        self.polowiczny = polowiczny
        self.mecze: dict = defaultdict(list)       # (id zawodnika, sezon) -> [statystyki kolejnych meczów]
        self.druzyna: dict = {}                    # id zawodnika -> (drużyna, nazwisko) z ostatniego meczu
        self.nr_meczu: dict = defaultdict(int)     # (drużyna, sezon) -> liczba meczów drużyny
        self.ostatni: dict = {}                    # id zawodnika -> numer meczu drużyny, w którym ostatnio grał

    def dodaj_mecz(self, sezon, druzyna: str, zawodnicy: dict, nazwiska: dict | None = None) -> None:
        """Po meczu: {id: statystyki} zawodników drużyny, którzy zagrali."""
        self.nr_meczu[(druzyna, sezon)] += 1
        for zid, st in zawodnicy.items():
            self.mecze[(str(zid), sezon)].append(st)
            stare = self.druzyna.get(str(zid), (None, str(zid)))[1]
            self.druzyna[str(zid)] = (druzyna, (nazwiska or {}).get(zid, stare))
            self.ostatni[str(zid)] = self.nr_meczu[(druzyna, sezon)]

    def oczekiwane(self, zid: str, sezon) -> dict | None:
        """Średnie ważone (nowsze mecze ważą więcej) albo None, gdy zawodnik ma za mało meczów lub minut."""
        m = self.mecze.get((str(zid), sezon), [])
        if len(m) < MIN_MECZOW:
            return None
        w = np.power(0.5, np.arange(len(m) - 1, -1, -1) / self.polowiczny)
        sr = {k: float((w * np.array([x[k] for x in m])).sum() / w.sum()) for k in ("min", *STATY)}
        if sr["min"] < MIN_MINUT:
            return None
        return {"mecze": len(m), **sr}

    def sklad(self, druzyna: str, sezon, okno: int = 10) -> list[dict]:
        """Zawodnicy drużyny z rynkami: grali w którymś z jej ostatnich `okno` meczów."""
        teraz = self.nr_meczu.get((druzyna, sezon), 0)
        wynik = []
        for zid, (dr, nazwisko) in self.druzyna.items():
            if dr != druzyna or teraz - self.ostatni.get(zid, -99) >= okno:
                continue
            o = self.oczekiwane(zid, sezon)
            if o:
                wynik.append({"id": zid, "zawodnik": nazwisko, **o})
        return sorted(wynik, key=lambda x: -x["pkt"])


def brak_kolegow(rotacja: dict, zid: str, nieobecni: set) -> float:
    """Punkty kolegów z rotacji, których nie ma, minus punkty tych, którzy są, a zwykle ich brakowało.
    `rotacja` z model.braki.Sklady (miara punktowa): {id: (średnia punktów, część meczów, w których grał)}."""
    brak = sum(m * a for k, (m, a) in rotacja.items() if k != zid and k in nieobecni)
    wraca = sum(m * (1 - a) for k, (m, a) in rotacja.items() if k != zid and k not in nieobecni)
    return brak - wraca


def popraw(ocz: dict, brak: float | None, tempo: float | None) -> dict:
    """Oczekiwane wartości po uwzględnieniu okoliczności meczu. Gdy którejś nie znamy, zostają średnie zawodnika."""
    if brak is None or tempo is None or brak != brak or tempo != tempo:
        return dict(ocz)
    wynik = dict(ocz)
    for k, (stala, b, t) in OKOLICZNOSCI.items():
        wynik[k] = max(ocz[k] * (1 + stala + b * brak / 10.0 + t * (tempo - 1.0)), 0.05)
    return wynik


def rozklad(srednia: float, stat: str, maks: int | None = None) -> np.ndarray:
    """Rozkład ujemny dwumianowy o danej średniej i wariancji zmierzonej dla tej statystyki: P(0), P(1), ..."""
    srednia = max(float(srednia), 1e-6)
    c, alfa = WARIANCJA[stat]
    wariancja = max(c * srednia ** alfa, srednia * 1.02)       # nigdy mniej niż w rzucie monetą
    r = srednia ** 2 / (wariancja - srednia)
    maks = maks or int(srednia + 12 * np.sqrt(wariancja) + 10)
    p = np.empty(maks + 1)
    p[0] = (r / (r + srednia)) ** r
    q = srednia / (r + srednia)
    for k in range(maks):
        p[k + 1] = p[k] * (k + r) / (k + 1) * q
    return p / p.sum()


def szansa(srednia: float, stat: str, linia: float) -> dict:
    """Szansa „powyżej" i „poniżej" linii; przy linii całkowitej trafienie dokładnie w linię to zwrot."""
    p = rozklad(srednia, stat)
    k = np.arange(len(p))
    zwrot = float(p[k == linia].sum())
    pow_, pon = float(p[k > linia].sum()), float(p[k < linia].sum())
    return {"powyzej": pow_ / (1 - zwrot) if zwrot < 1 else None, "ponizej": pon / (1 - zwrot) if zwrot < 1 else None,
            "p_zwrot": zwrot}
