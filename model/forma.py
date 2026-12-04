"""Forma: czy drużyna w ostatnich meczach grała lepiej lub gorzej, niż model przewidywał PRZED meczem.

Forma drużyny = średnia z 5 ostatnich meczów sezonu (min. 3) z: wynik różnicy minus prognoza zrobiona przed meczem.
Ile takiej formy przenosi się na następny mecz, uczy się z danych (ze ściąganiem do zera).
Obroniła się tylko w NBA. Uwaga: forma w dużej mierze zastępuje brakujące informacje o kontuzjach,
więc po dodaniu braków zawodników trzeba ją zmierzyć jeszcze raz (żeby nie liczyć tego samego dwa razy).
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict

OKNO, MINIMUM = 5, 3


class Forma:
    def __init__(self, kara: float = 300.0):
        self.kara = kara
        self.historia: dict = defaultdict(list)     # drużyna -> [(sezon, reszta z perspektywy drużyny)]
        self.n, self.sxx, self.sxy = 0, 0.0, 0.0

    def druzyny(self, druzyna: str, sezon) -> float | None:
        ost = [r for s, r in self.historia[druzyna][-OKNO:] if s == sezon]
        return sum(ost) / len(ost) if len(ost) >= MINIMUM else None

    def roznica(self, gosp: str, gosc: str, sezon) -> float | None:
        """Forma gospodarza minus forma gościa; None, gdy któraś drużyna ma za mało meczów w sezonie."""
        fg, fa = self.druzyny(gosp, sezon), self.druzyny(gosc, sezon)
        return None if fg is None or fa is None else fg - fa

    def wspolczynnik(self) -> float:
        if self.n < 50 or self.sxx <= 0:
            return 0.0
        return self.sxy / (self.sxx + self.kara * self.sxx / self.n)

    def poprawka(self, gosp: str, gosc: str, sezon) -> float | None:
        r = self.roznica(gosp, gosc, sezon)
        return None if r is None else self.wspolczynnik() * r

    def dodaj(self, gosp: str, gosc: str, sezon, reszta: float) -> None:
        """Po meczu. `reszta` = prawdziwa różnica minus prognoza sprzed meczu (bez poprawki na formę)."""
        x = self.roznica(gosp, gosc, sezon)
        if x is not None:
            self.n, self.sxx, self.sxy = self.n + 1, self.sxx + x * x, self.sxy + x * reszta
        self.historia[gosp].append((sezon, reszta))
        self.historia[gosc].append((sezon, -reszta))


def odtworz(mecze, par: dict, od_sezonu: int, prognoza_dnia, con, postep=None) -> Forma:
    """Odtwarza formę na dziś z prognoz „sprzed meczu" dla całej historii.

    Prognozy bazowe są zapamiętywane w bazie (tabela prognozy_bazowe), więc liczy się tylko nowe dni.
    `prognoza_dnia(dzien)` -> {id meczu: prognozowana różnica bez poprawki na formę}.
    """
    klucz = hashlib.sha1(json.dumps(par, sort_keys=True, default=str).encode()).hexdigest()[:12]
    con.execute("CREATE TABLE IF NOT EXISTS prognozy_bazowe (id TEXT, klucz TEXT, roznica REAL, "
                "PRIMARY KEY (id, klucz))")
    znane = dict(con.execute("SELECT id, roznica FROM prognozy_bazowe WHERE klucz=?", (klucz,)))
    m = mecze[mecze["sezon"] >= od_sezonu]
    braki = sorted(m.loc[~m["id"].isin(list(znane)), "data"].unique())
    for nr, dzien in enumerate(braki):
        nowe = prognoza_dnia(dzien)
        con.executemany("INSERT OR REPLACE INTO prognozy_bazowe VALUES (?,?,?)",
                        [(i, klucz, float(r)) for i, r in nowe.items()])
        znane.update(nowe)
        if nr % 25 == 0:
            con.commit()
            if postep:
                postep(nr, len(braki))
    con.commit()
    forma = Forma(par.get("kara_poprawek", 300.0))
    for w in m.itertuples():
        if w.id in znane:
            forma.dodaj(w.gospodarz, w.gosc, w.sezon, float(w.pkt_g - w.pkt_a) - znane[w.id])
    return forma
