"""Liczy szanse wszystkich typów dla jednego meczu z danych w bazie.

    python licz.py NBA BOS LAL
    python licz.py "Premier League" Arsenal Chelsea --ile 60
    python licz.py NHL TOR MTL --grupa suma
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta

import numpy as np

from dane import baza
from model import rynki
from model.sila import dopasuj_kosz, dopasuj_poisson
from model.symulacja import symuluj_kosz, symuluj_poisson
from sprawdzenie.dane_testowe import wczytaj


def znajdz_druzyne(nazwa: str, druzyny: list[str]) -> str:
    for d in druzyny:
        if d.lower() == nazwa.lower():
            return d
    pasuje = [d for d in druzyny if nazwa.lower() in d.lower()]
    if len(pasuje) == 1:
        return pasuje[0]
    raise SystemExit(f"Nie znam drużyny „{nazwa}\". Dostępne: {', '.join(druzyny)}")


def policz(liga: str, gosp: str, gosc: str, neutralny: bool = False, n: int | None = None, ziarno: int | None = None):
    """Zwraca (symulacja, prognoza, ostrzeżenia, data ostatniego meczu w danych)."""
    cfg = baza.konfiguracja()
    df = wczytaj(liga)
    if df.empty:
        raise SystemExit(f"Brak ligi „{liga}\" w bazie. Najpierw pobierz dane (skrypty/odswiez.ps1).")
    dysc = df["dyscyplina"].iloc[0]
    par = cfg["model"][dysc]
    jutro = (date.today() + timedelta(days=1)).isoformat()
    ostatni_sezon = df[df["sezon"] == df["sezon"].max()]
    druzyny = sorted(set(ostatni_sezon["gospodarz"]) | set(ostatni_sezon["gosc"]))
    gosp, gosc = znajdz_druzyne(gosp, druzyny), znajdz_druzyne(gosc, druzyny)
    if dysc == "koszykowka":
        sila = dopasuj_kosz(df, jutro, par["polowiczny_czas_dni"], par["grzbiet"])
    else:
        sila = dopasuj_poisson(df, jutro, par["polowiczny_czas_dni"], par["k_prior"], dogrywki=dysc == "hokej",
                               waga_strzalow=par.get("waga_strzalow", 0.0))
    p = sila.prognoza(gosp, gosc, neutralny)
    rng = np.random.default_rng(ziarno)
    n = n or cfg["ogolne"]["liczba_symulacji"]
    sym = symuluj_kosz(p, n, rng) if dysc == "koszykowka" else symuluj_poisson(p, dysc, n, rng)
    ostrz = []
    ostatnia = df["data"].max()
    wiek = (date.today() - date.fromisoformat(ostatnia)).days
    if wiek > 3:
        ostrz.append(f"Dane są stare: ostatni mecz w bazie z {ostatnia} ({wiek} dni temu).")
    for nazwa, ile in ((gosp, p.mecze_g), (gosc, p.mecze_a)):
        if ile < 8:
            ostrz.append(f"Mało danych o drużynie {nazwa} (ważona liczba meczów {ile:.1f}): "
                         "prognoza opiera się głównie na średniej ligi.")
    ostrz.append("Etap 1: model nie zna jeszcze składów, kontuzji ani kursów.")
    return sym, p, ostrz, ostatnia, gosp, gosc


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Szanse wszystkich typów dla meczu")
    ap.add_argument("liga")
    ap.add_argument("gospodarz")
    ap.add_argument("gosc")
    ap.add_argument("--neutralny", action="store_true")
    ap.add_argument("--ile", type=int, default=40, help="ile typów pokazać (0 = wszystkie)")
    ap.add_argument("--grupa", help="pokaż tylko rynek, np. suma, handicap, 1X2")
    a = ap.parse_args()
    sym, p, ostrz, ostatnia, gosp, gosc = policz(a.liga, a.gospodarz, a.gosc, a.neutralny)
    g, w = rynki.punkty(sym, "mecz")
    print(f"\n{gosp} (1) - {gosc} (2)   [{a.liga}, dane do {ostatnia}, {sym.n} symulacji]")
    print(f"Prognoza: {g.mean():.1f} : {w.mean():.1f}   suma {np.mean(g + w):.1f}   różnica {np.mean(g - w):+.1f}")
    for o in ostrz:
        print(f"  ! {o}")
    tab = rynki.tabela(sym)
    if a.grupa:
        tab = [t for t in tab if t["grupa"] == a.grupa]
    print(f"\n{'szansa':>7}  {'przedział 80%':>13}  typ")
    for t in (tab[:a.ile] if a.ile else tab):
        zwrot = f"  (zwrot {t['p_zwrot']:.0%})" if t["p_zwrot"] > 0.005 else ""
        print(f"{t['p']:7.1%}  {t['dol']:5.1%}-{t['gora']:5.1%}  {t['nazwa']}{zwrot}")
    print(f"\nTypów razem: {len(tab)}.")


if __name__ == "__main__":
    main()
