"""Poprawki uczone „na bieżąco" z prognoz robionych przed meczem: forma i braki zawodników (koszykówka).

Obie cechy tłumaczą tę samą resztę (wynik minus prognoza sprzed meczu), a forma częściowo zastępuje informację
o kontuzjach. Dlatego współczynniki liczone są RAZEM, jedną regresją ze ściąganiem do zera: to, co wyjaśniają braki,
nie jest doliczane drugi raz przez formę.
"""
from __future__ import annotations

import json

import numpy as np

from model.braki import Sklady, minuty
from model.forma import Forma, prognozy_sprzed_meczu

MIN_MECZOW = 50        # zanim współczynniki zaczną działać
CECHY = ("forma", "braki")


class PoprawkiOnline:
    def __init__(self, nazwy: tuple, kara: float = 300.0):
        self.nazwy, self.kara = tuple(nazwy), kara
        k = len(self.nazwy)
        self.A, self.b, self.n = np.zeros((k, k)), np.zeros(k), 0

    def _wektor(self, cechy: dict) -> np.ndarray:
        return np.array([cechy.get(n) or 0.0 for n in self.nazwy])       # brak cechy = brak poprawki

    def wspolczynniki(self) -> dict:
        if self.n < MIN_MECZOW or not self.nazwy:
            return {n: 0.0 for n in self.nazwy}
        d = np.diag(np.diag(self.A))
        w = np.linalg.solve(self.A + d * self.kara / self.n + 1e-9 * np.eye(len(self.nazwy)), self.b)
        return dict(zip(self.nazwy, (float(x) for x in w)))

    def poprawki(self, cechy: dict) -> dict:
        """Punkty różnicy (plus = gospodarz) dla każdej cechy, którą znamy."""
        w = self.wspolczynniki()
        return {n: w[n] * cechy[n] for n in self.nazwy if cechy.get(n) is not None}

    def dodaj(self, cechy: dict, reszta: float) -> None:
        x = self._wektor(cechy)
        self.A += np.outer(x, x)
        self.b += x * reszta
        self.n += 1


class Stan:
    """Wszystko, co trzeba pamiętać między meczami: forma drużyn, składy z ostatnich meczów, współczynniki."""

    def __init__(self, wlaczone: tuple, kara: float = 300.0):
        self.wlaczone = tuple(n for n in CECHY if n in wlaczone)
        self.forma = Forma(kara) if "forma" in self.wlaczone else None
        self.sklady = Sklady(miara="punkty") if "braki" in self.wlaczone else None
        self.wsp = PoprawkiOnline(self.wlaczone, kara)

    def cechy(self, gosp: str, gosc: str, sezon, graja: tuple | None = None, nie_graja: tuple | None = None) -> dict:
        """Cechy meczu z perspektywy gospodarza. `graja` = (zbiór gospodarza, zbiór gościa) po meczu (test na historii);
        `nie_graja` = zgłoszone braki przed meczem. Bez żadnego z nich: wszyscy z rotacji grają."""
        c = {}
        if self.forma is not None:
            c["forma"] = self.forma.roznica(gosp, gosc, sezon)
        if self.sklady is not None:
            if graja is not None:
                g, a = (self.sklady.wartosc(d, sezon, graja=s) for d, s in ((gosp, graja[0]), (gosc, graja[1])))
            else:
                ng = nie_graja or (set(), set())
                g, a = (self.sklady.wartosc(d, sezon, nie_graja=s) for d, s in ((gosp, ng[0]), (gosc, ng[1])))
            c["braki"] = None if g is None or a is None else g - a
        return c

    def poprawki(self, cechy: dict) -> dict:
        return self.wsp.poprawki(cechy)

    def dodaj(self, gosp: str, gosc: str, sezon, cechy: dict | None, reszta: float | None, sklad: dict | None) -> None:
        """Po meczu. `reszta` = prawdziwa różnica minus prognoza sprzed meczu bez tych poprawek (None = nie znamy)."""
        if reszta is not None and cechy is not None:
            self.wsp.dodaj(cechy, reszta)
            if self.forma is not None:
                self.forma.dodaj(gosp, gosc, sezon, reszta)
        if self.sklady is not None and sklad:
            self.sklady.dodaj(gosp, sezon, sklad["g"], sklad["nazwiska"])
            self.sklady.dodaj(gosc, sezon, sklad["a"], sklad["nazwiska"])


def sklady_meczow(con, liga: str) -> dict:
    """{id meczu: {"g": {id zawodnika: (minuty, punkty)}, "a": {...}, "nazwiska": {id: nazwisko}}} ze statystyk w bazie."""
    wynik = {}
    for r in con.execute("SELECT b.mecz_id, b.json, m.gospodarz, m.gosc FROM boxy b JOIN mecze m ON m.id=b.mecz_id "
                         "WHERE m.liga=?", (liga,)):
        s = {"g": {}, "a": {}, "nazwiska": {}}
        for z in json.loads(r["json"]):
            strona = "g" if z.get("druzyna") == r["gospodarz"] else "a" if z.get("druzyna") == r["gosc"] else None
            m = minuty(z.get("MIN"))
            if strona and m > 0 and z.get("id") is not None:
                try:
                    pkt = float(z.get("PTS") or 0)
                except ValueError:
                    pkt = 0.0
                s[strona][str(z["id"])] = (m, pkt)
                s["nazwiska"][str(z["id"])] = z.get("nazwisko", "?")
        if len(s["g"]) >= 5 and len(s["a"]) >= 5:       # niepełny zapis meczu nie udaje, że pół drużyny nie grało
            wynik[r["mecz_id"]] = s
    return wynik


def odtworz(mecze, par: dict, od_sezonu: int, prognoza_dnia, con, sklady: dict, postep=None) -> Stan:
    """Stan na dziś z całej historii: prognozy sprzed meczu są zapamiętane w bazie, liczy się tylko nowe dni."""
    wlaczone = tuple(par.get("poprawki", ()))
    znane = prognozy_sprzed_meczu(mecze, par, od_sezonu, prognoza_dnia, con, postep)
    stan = Stan(wlaczone, par.get("kara_poprawek", 300.0))
    for w in mecze.itertuples():
        s = sklady.get(w.id)
        if w.id in znane and w.sezon >= od_sezonu and (stan.sklady is None or s):
            c = stan.cechy(w.gospodarz, w.gosc, w.sezon, graja=(set(s["g"]), set(s["a"])) if s else None)
            stan.dodaj(w.gospodarz, w.gosc, w.sezon, c, float(w.pkt_g - w.pkt_a) - znane[w.id], s)
        else:
            stan.dodaj(w.gospodarz, w.gosc, w.sezon, None, None, s)
    return stan
