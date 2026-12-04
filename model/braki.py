"""Braki zawodników: o ile skład na ten mecz odbiega od składu, na którym model nauczył się siły drużyny.

Siła drużyny pochodzi z meczów, w których zawodnik grał przez część `a` spotkań po `m` minut. Jeśli dziś nie gra,
drużynie ubywa m*a minut względem tego, co model już zna; jeśli gra, przybywa m*(1-a). Dzięki temu zawodnik
nieobecny od dawna (a bliskie 0) nie jest liczony drugi raz, a powrót ważnego gracza działa na plus.

Wartość drużyny = suma po zawodnikach rotacji: m * (gra - a). Ile punktów różnicy daje jedna taka minuta,
uczy się z danych (model/poprawki_online.py). Miara potrzebuje składów z historii, dlatego działa tylko w ligach
z pobieranymi statystykami zawodników (NBA, Euroliga).
"""
from __future__ import annotations

from collections import defaultdict

OKNO_SKLADU = 20       # zawodnik należy do drużyny, jeśli grał w którymś z jej ostatnich 20 meczów sezonu
MIN_MECZE = 5          # po tylu meczach drużyny w sezonie miara zaczyna działać
MIN_MINUT = 12.0       # rotacja: średnio co najmniej tyle minut, gdy gra (rezerwowi z końca ławki pominięci)


def minuty(x) -> float:
    try:
        return float(str(x).split(":")[0]) if x not in (None, "") else 0.0
    except ValueError:
        return 0.0


class Sklady:
    def __init__(self, okno: int = OKNO_SKLADU, min_minut: float = MIN_MINUT, miara: str = "minuty"):
        self.okno, self.min_minut, self.miara = okno, min_minut, miara
        self.mecze: dict = defaultdict(list)       # (drużyna, sezon) -> [{id zawodnika: (minuty, punkty)}]
        self.nazwiska: dict = {}

    def dodaj(self, druzyna: str, sezon, grali: dict, nazwiska: dict | None = None) -> None:
        """Po meczu: kto grał, {id: (minuty, punkty)}."""
        self.mecze[(druzyna, sezon)].append({str(k): (float(v[0]), float(v[1])) for k, v in grali.items() if v[0] > 0})
        if nazwiska:
            self.nazwiska.update({str(k): v for k, v in nazwiska.items()})

    def rotacja(self, druzyna: str, sezon) -> dict | None:
        """{id: (średnia miara, gdy gra; część meczów, w których grał od pierwszego występu)}; None = za mało meczów."""
        m = self.mecze.get((druzyna, sezon), [])
        if len(m) < MIN_MECZE:
            return None
        wynik = {}
        for zid in set().union(*m[-self.okno:]):
            pierwszy = next(i for i, g in enumerate(m) if zid in g)
            zagrane = [g[zid] for g in m[pierwszy:] if zid in g]
            if sum(z[0] for z in zagrane) / len(zagrane) >= self.min_minut:
                kol = 0 if self.miara == "minuty" else 1
                wynik[zid] = (sum(z[kol] for z in zagrane) / len(zagrane), len(zagrane) / (len(m) - pierwszy))
        return wynik

    def wartosc(self, druzyna: str, sezon, nie_graja: set | None = None, graja: set | None = None) -> float | None:
        """Suma m*(gra - a). Podaj `graja` (po meczu: kto zagrał) albo `nie_graja` (przed meczem: zgłoszone braki)."""
        rot = self.rotacja(druzyna, sezon)
        if rot is None:
            return None
        suma = 0.0
        for zid, (m, a) in rot.items():
            gra = (zid in graja) if graja is not None else (zid not in (nie_graja or ()))
            suma += m * ((1.0 if gra else 0.0) - a)
        return suma

    def opis(self, druzyna: str, sezon, nie_graja: set) -> list[dict]:
        """Zawodnicy rotacji z listy braków: ile minut ubywa względem tego, co model już zna."""
        rot = self.rotacja(druzyna, sezon) or {}
        return [{"id": z, "zawodnik": self.nazwiska.get(z, z), "srednio": rot[z][0], "gral_w": rot[z][1],
                 "ubywa": rot[z][0] * rot[z][1]} for z in nie_graja if z in rot]
