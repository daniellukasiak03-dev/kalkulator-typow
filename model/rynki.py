"""Rynki liczone z symulacji: każdy typ to maska przebiegów, w których wchodzi.

Kombinacja typów z jednego meczu to iloczyn masek, a nie iloczyn szans.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from model.symulacja import Symulacja

PODATEK = 0.12
OKRESY = {"pilka": {"1p": [0], "2p": [1]},
          "hokej": {"t1": [0], "t2": [1], "t3": [2]},
          "koszykowka": {"k1": [0], "k2": [1], "k3": [2], "k4": [3], "1p": [0, 1], "2p": [2, 3]}}
NAZWY_OKRESOW = {"mecz": "mecz", "reg": "czas regulaminowy", "1p": "1. połowa", "2p": "2. połowa",
                 "t1": "1. tercja", "t2": "2. tercja", "t3": "3. tercja",
                 "k1": "1. kwarta", "k2": "2. kwarta", "k3": "3. kwarta", "k4": "4. kwarta"}


@dataclass
class Typ:
    kod: str
    grupa: str
    nazwa: str
    wygrana: np.ndarray
    zwrot: np.ndarray | None = None


def punkty(sym: Symulacja, okres: str = "mecz") -> tuple[np.ndarray, np.ndarray]:
    """Punkty obu drużyn: 'mecz' (z dogrywką), 'reg' (czas regulaminowy) albo okres gry."""
    if okres == "mecz":
        return sym.kon_g, sym.kon_a
    if okres == "reg":
        return sym.reg_g, sym.reg_a
    kol = OKRESY[sym.dyscyplina][okres]
    return sym.okresy_g[:, kol].sum(axis=1), sym.okresy_a[:, kol].sum(axis=1)


def ma_okres(sym: Symulacja, okres: str) -> bool:
    """Czy symulacja ma ten okres gry (liga bez wyników połów w danych ma tylko cały mecz)."""
    pelny_podzial = 1 + max(k for kol in OKRESY[sym.dyscyplina].values() for k in kol)
    return okres in ("mecz", "reg") or sym.okresy_g.shape[1] >= pelny_podzial


def _linia(x: float) -> str:
    return f"{x:+g}".replace(".", ",")


def wynik_1x2(sym, okres="reg") -> list[Typ]:
    g, a = punkty(sym, okres)
    o = NAZWY_OKRESOW[okres]
    return [Typ(f"{okres}:1", "1X2", f"1 ({o})", g > a), Typ(f"{okres}:X", "1X2", f"X ({o})", g == a),
            Typ(f"{okres}:2", "1X2", f"2 ({o})", g < a),
            Typ(f"{okres}:1X", "podwójna szansa", f"1X ({o})", g >= a),
            Typ(f"{okres}:12", "podwójna szansa", f"12 ({o})", g != a),
            Typ(f"{okres}:X2", "podwójna szansa", f"X2 ({o})", g <= a),
            Typ(f"{okres}:dnb1", "remis bez zakładu", f"1, remis = zwrot ({o})", g > a, g == a),
            Typ(f"{okres}:dnb2", "remis bez zakładu", f"2, remis = zwrot ({o})", g < a, g == a)]


def zwyciezca(sym) -> list[Typ]:
    g, a = punkty(sym, "mecz")
    return [Typ("mecz:zw1", "zwycięzca", "Zwycięzca: gospodarz (z dogrywką)", g > a),
            Typ("mecz:zw2", "zwycięzca", "Zwycięzca: gość (z dogrywką)", a > g)]


def handicap(sym, linia: float, strona: int = 1, okres="mecz") -> Typ:
    g, a = punkty(sym, okres)
    r = (g - a if strona == 1 else a - g) + linia
    return Typ(f"{okres}:hcp{strona}({linia:+g})", "handicap",
               f"Handicap {strona} ({_linia(linia)}), {NAZWY_OKRESOW[okres]}", r > 0, r == 0)


def suma(sym, linia: float, powyzej: bool = True, okres="mecz") -> Typ:
    g, a = punkty(sym, okres)
    s = g + a
    return Typ(f"{okres}:suma{'>' if powyzej else '<'}{linia:g}", "suma",
               f"{'Powyżej' if powyzej else 'Poniżej'} {linia:g}".replace(".", ",") + f", {NAZWY_OKRESOW[okres]}",
               s > linia if powyzej else s < linia, s == linia)


def suma_druzyny(sym, linia: float, strona: int, powyzej: bool = True, okres="mecz") -> Typ:
    x = punkty(sym, okres)[strona - 1]
    return Typ(f"{okres}:suma{strona}{'>' if powyzej else '<'}{linia:g}", "suma drużyny",
               f"Drużyna {strona} {'powyżej' if powyzej else 'poniżej'} {linia:g}".replace(".", ",") + f", {NAZWY_OKRESOW[okres]}",
               x > linia if powyzej else x < linia, x == linia)


def obie_strzela(sym, okres="reg") -> list[Typ]:
    g, a = punkty(sym, okres)
    tak = (g > 0) & (a > 0)
    return [Typ(f"{okres}:obie_tak", "obie strzelą", "Obie strzelą: tak", tak),
            Typ(f"{okres}:obie_nie", "obie strzelą", "Obie strzelą: nie", ~tak)]


def przedzialy_roznicy(sym, granice: list[int], okres="mecz") -> list[Typ]:
    g, a = punkty(sym, okres)
    r = g - a
    typy = []
    for strona, x in ((1, r), (2, -r)):
        for lo, hi in zip(granice, granice[1:] + [None]):
            maska = (x >= lo) & ((x < hi) if hi is not None else True)
            opis = f"{lo}-{hi - 1}" if hi is not None and hi - 1 > lo else (f"{lo}" if hi is not None else f"{lo}+")
            typy.append(Typ(f"{okres}:roznica{strona}[{opis}]", "przedział różnicy",
                            f"Wygrana {strona} różnicą {opis}", maska))
    return typy


def _srodek(x: np.ndarray) -> float:
    return float(np.floor(np.median(x))) + 0.5


def wszystkie_rynki(sym: Symulacja) -> list[Typ]:
    """Pełna lista typów dla dyscypliny, z drabinkami linii wokół prognozy."""
    d = sym.dyscyplina
    t: list[Typ] = []
    if d == "pilka":
        t += wynik_1x2(sym, "reg") + obie_strzela(sym)
        for l in np.arange(-2.5, 3.0, 1.0):
            t += [handicap(sym, l, 1, "reg"), handicap(sym, -l, 2, "reg")]
        for l in np.arange(0.5, 6.0, 1.0):
            t += [suma(sym, l, True, "reg"), suma(sym, l, False, "reg")]
        for s in (1, 2):
            for l in (0.5, 1.5, 2.5):
                t += [suma_druzyny(sym, l, s, True, "reg"), suma_druzyny(sym, l, s, False, "reg")]
        for o in ("1p", "2p"):
            if not ma_okres(sym, o):
                continue
            t += wynik_1x2(sym, o)
            for l in (0.5, 1.5, 2.5):
                t += [suma(sym, l, True, o), suma(sym, l, False, o)]
        t += przedzialy_roznicy(sym, [1, 2, 3], "reg")
    elif d == "hokej":
        t += wynik_1x2(sym, "reg") + zwyciezca(sym)
        for l in (-2.5, -1.5, 1.5, 2.5):
            t += [handicap(sym, l, 1, "reg"), handicap(sym, -l, 2, "reg")]
        for l in np.arange(3.5, 8.0, 1.0):
            t += [suma(sym, l, True, "reg"), suma(sym, l, False, "reg"),
                  suma(sym, l, True, "mecz"), suma(sym, l, False, "mecz")]
        for s in (1, 2):
            for l in (1.5, 2.5, 3.5):
                t += [suma_druzyny(sym, l, s, True, "reg"), suma_druzyny(sym, l, s, False, "reg")]
        for o in ("t1", "t2", "t3"):
            if not ma_okres(sym, o):
                continue
            t += wynik_1x2(sym, o)
            for l in (0.5, 1.5, 2.5):
                t += [suma(sym, l, True, o), suma(sym, l, False, o)]
        t += przedzialy_roznicy(sym, [1, 2, 3], "reg")
    else:
        t += zwyciezca(sym) + wynik_1x2(sym, "reg")[:3]
        for o, zh, zs, ks in (("mecz", 15, 24, 2.0), ("1p", 10, 16, 2.0), ("k1", 6, 10, 1.0),
                              ("k2", 6, 10, 1.0), ("k3", 6, 10, 1.0), ("k4", 6, 10, 1.0)):
            if not ma_okres(sym, o):      # liga bez wyników kwart (np. NCAA): tylko cały mecz
                continue
            g, a = punkty(sym, o)
            sr_r, sr_s = _srodek(a - g), _srodek(g + a)
            for dl in np.arange(-zh, zh + 0.1, 1.0):
                t += [handicap(sym, sr_r + dl, 1, o), handicap(sym, -(sr_r + dl), 2, o)]
            for dl in np.arange(-zs, zs + 0.1, ks):
                t += [suma(sym, sr_s + dl, True, o), suma(sym, sr_s + dl, False, o)]
        for s in (1, 2):
            sr = _srodek(punkty(sym, "mecz")[s - 1])
            for dl in np.arange(-8, 8.1, 2.0):
                t += [suma_druzyny(sym, sr + dl, s, True), suma_druzyny(sym, sr + dl, s, False)]
        t += przedzialy_roznicy(sym, [1, 6, 11, 16, 21], "mecz")
    return t


def szansa(sym: Symulacja, typ: Typ | list[Typ]) -> dict:
    """Szansa typu albo kombinacji typów z tego samego meczu (lista), z przedziałem niepewności 80%.

    Przy typach ze zwrotem `p` to szansa wygranej wśród zakładów rozstrzygniętych.
    """
    typy = typ if isinstance(typ, list) else [typ]
    wygrana = np.logical_and.reduce([x.wygrana for x in typy])
    zwrot = None
    if len(typy) == 1 and typy[0].zwrot is not None and typy[0].zwrot.any():
        zwrot = typy[0].zwrot
    licz = ~zwrot if zwrot is not None else np.ones(sym.n, dtype=bool)
    p = float(wygrana[licz].mean()) if licz.any() else float("nan")
    wynik = {"p": p, "p_zwrot": float(zwrot.mean()) if zwrot is not None else 0.0, "dol": p, "gora": p}
    if sym.wagi is not None and licz.any():
        w = sym.wagi[:, licz]
        ps = (w * wygrana[licz]).sum(axis=1) / w.sum(axis=1)
        blad_mc = 1.28 * np.sqrt(max(p * (1 - p), 1e-9) / licz.sum())
        wynik["dol"] = float(max(0.0, min(np.quantile(ps, 0.1), p - blad_mc)))
        wynik["gora"] = float(min(1.0, max(np.quantile(ps, 0.9), p + blad_mc)))
    return wynik


def tabela(sym: Symulacja) -> list[dict]:
    """Wszystkie typy od najwyższej szansy. Niczego nie odsiewa."""
    wiersze = []
    for t in wszystkie_rynki(sym):
        s = szansa(sym, t)
        wiersze.append({"kod": t.kod, "grupa": t.grupa, "nazwa": t.nazwa, **s})
    return sorted(wiersze, key=lambda w: -w["p"])


def wygrana_po_podatku(stawka: float, kurs: float) -> float:
    """Wypłata przy trafieniu: 12% podatku pobierane od stawki."""
    return stawka * (1 - PODATEK) * kurs


def szansa_z_kursu(kurs: float) -> float:
    return 0.94 / kurs


def kurs_bez_zysku() -> float:
    """Poniżej tego kursu trafiony typ i tak daje stratę."""
    return 1 / (1 - PODATEK)


_WZORY_KODU = (
    (re.compile(r"hcp([12])\(([+-][\d.]+)\)$"), lambda sym, o, m: handicap(sym, float(m[2]), int(m[1]), o)),
    (re.compile(r"suma([<>])([\d.]+)$"), lambda sym, o, m: suma(sym, float(m[2]), m[1] == ">", o)),
    (re.compile(r"suma([12])([<>])([\d.]+)$"), lambda sym, o, m: suma_druzyny(sym, float(m[3]), int(m[1]), m[2] == ">", o)),
    (re.compile(r"roznica([12])\[(\d+)(?:-(\d+)|(\+))?\]$"),
     lambda sym, o, m: przedzialy_roznicy(sym, [int(m[2])] + ([] if m[4] else [int(m[3] or m[2]) + 1]), o)[
         0 if m[1] == "1" else (1 if m[4] else 2)]),
)


def typ_z_kodu(sym: Symulacja, kod: str) -> Typ:
    """Odtwarza typ z jego kodu (np. 'reg:suma>2.5'). ValueError, gdy kodu nie znamy albo okresu nie ma w danych."""
    okres, _, reszta = kod.partition(":")
    if okres not in ("mecz", "reg") and okres not in OKRESY[sym.dyscyplina]:
        raise ValueError(f"nieznany okres gry w typie: {kod}")
    if not ma_okres(sym, okres):
        raise ValueError(f"w danych nie ma wyniku okresu „{NAZWY_OKRESOW[okres]}”")
    stale = wynik_1x2(sym, okres) + obie_strzela(sym, okres) + (zwyciezca(sym) if okres == "mecz" else [])
    for t in stale:
        if t.kod == kod:
            return t
    for wzor, buduj in _WZORY_KODU:
        m = wzor.match(reszta)
        if m:
            t = buduj(sym, okres, m)
            if t.kod != kod:
                raise ValueError(f"niepoprawny zapis typu: {kod}")
            return t
    raise ValueError(f"nieznany typ: {kod}")


def symulacja_z_wyniku(dyscyplina: str, pkt_g: int, pkt_a: int, reg_g: int, reg_a: int,
                       okresy_g: list | None, okresy_a: list | None) -> Symulacja:
    """Prawdziwy wynik zapisany jak jeden przebieg symulacji: ten sam kod rozlicza typ, który liczy jego szansę.

    Mecz z dogrywką bez znanego wyniku po czasie regulaminowym (liga bez kwart, np. ACB): wiadomo tylko, że był remis.
    Typy na wynik końcowy i na remis po 4 kwartach rozliczają się wtedy poprawnie; innych typów na czas regulaminowy
    koszykówka nie ma.
    """
    if reg_g is None or reg_a is None:
        reg_g = reg_a = min(pkt_g, pkt_a)
    og = np.array([okresy_g if okresy_g else [reg_g]], dtype=int)
    oa = np.array([okresy_a if okresy_a else [reg_a]], dtype=int)
    if og.sum() != reg_g or oa.sum() != reg_a:
        raise ValueError("okresy gry nie sumują się do wyniku czasu regulaminowego")
    return Symulacja(dyscyplina, og, oa, np.array([pkt_g - reg_g]), np.array([pkt_a - reg_a]), np.array([False]))


def rozstrzygnij(sym_wyniku: Symulacja, kod: str) -> str:
    """'wygrany', 'przegrany' albo 'zwrot' dla typu przy prawdziwym wyniku."""
    t = typ_z_kodu(sym_wyniku, kod)
    if t.zwrot is not None and bool(t.zwrot[0]):
        return "zwrot"
    return "wygrany" if bool(t.wygrana[0]) else "przegrany"
