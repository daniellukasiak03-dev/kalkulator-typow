"""Liczy szanse wszystkich typów dla jednego meczu z danych w bazie.

    python licz.py NBA BOS LAL
    python licz.py "Premier League" Arsenal Chelsea --ile 60
    python licz.py NHL TOR MTL --grupa suma
    python licz.py NBA BOS LAL --data 2026-12-06      (data meczu: od niej zależy „dzień po dniu")
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta

import numpy as np

from dane import baza
from model import rynki
from model.forma import odtworz
from model.sila import dopasuj_kosz, dopasuj_poisson
from model.symulacja import symuluj_kosz, symuluj_poisson
from model.terminarz import gral_wczoraj
from sprawdzenie.dane_testowe import wczytaj

NAZWY_POPRAWEK = {"b2b": "mecz dzień po dniu", "forma": "forma z 5 meczów"}


def znajdz_druzyne(nazwa: str, druzyny: list[str]) -> str:
    for d in druzyny:
        if d.lower() == nazwa.lower():
            return d
    pasuje = [d for d in druzyny if nazwa.lower() in d.lower()]
    if len(pasuje) == 1:
        return pasuje[0]
    raise SystemExit(f"Nie znam drużyny „{nazwa}\". Dostępne: {', '.join(druzyny)}")


def _forma_na_dzis(df, par: dict, od_sezonu: int):
    """Forma drużyn z prognoz robionych przed każdym meczem. Pierwsze liczenie trwa kilka minut, potem tylko nowe dni."""
    b2b = tuple(x for x in par.get("poprawki", ()) if x != "forma")

    def prognoza_dnia(dzien):
        sila = dopasuj_kosz(df, dzien, par["polowiczny_czas_dni"], par["grzbiet"], poprawki=b2b,
                            kara_poprawek=par.get("kara_poprawek", 300.0))
        return {w.id: sila.prognoza(w.gospodarz, w.gosc, bool(w.neutralny), b2b=float(w.b2b_r)).roznica()
                for w in df[df["data"] == dzien].itertuples()}

    def postep(nr, ile):
        print(f"  liczę formę z historii: dzień {nr + 1} z {ile}", file=sys.stderr, flush=True)

    return odtworz(df, {k: par[k] for k in sorted(par)}, od_sezonu, prognoza_dnia, baza.polacz(), postep)


def policz(liga: str, gosp: str, gosc: str, neutralny: bool = False, n: int | None = None, ziarno: int | None = None,
           data_meczu: str | None = None):
    """Zwraca (symulacja, prognoza, ostrzeżenia, data ostatniego meczu w danych, gospodarz, gość)."""
    cfg = baza.konfiguracja()
    wszystkie = wczytaj(liga, tylko_zasadniczy=False)
    df = wszystkie[wszystkie["typ"] == "zasadniczy"].reset_index(drop=True)
    if df.empty:
        raise SystemExit(f"Brak ligi „{liga}\" w bazie. Najpierw pobierz dane (skrypty/odswiez.ps1).")
    dysc = df["dyscyplina"].iloc[0]
    par = cfg["model"][dysc]
    jutro = (date.today() + timedelta(days=1)).isoformat()
    data_meczu = data_meczu or date.today().isoformat()
    poprawki = tuple(par.get("poprawki", ()))
    popr = dict(poprawki=tuple(x for x in poprawki if x != "forma"), kara_poprawek=par.get("kara_poprawek", 300.0))
    ostatni_sezon = df[df["sezon"] == df["sezon"].max()]
    druzyny = sorted(set(ostatni_sezon["gospodarz"]) | set(ostatni_sezon["gosc"]))
    gosp, gosc = znajdz_druzyne(gosp, druzyny), znajdz_druzyne(gosc, druzyny)
    if dysc == "koszykowka":
        sila = dopasuj_kosz(df, jutro, par["polowiczny_czas_dni"], par["grzbiet"], **popr)
    else:
        sila = dopasuj_poisson(df, jutro, par["polowiczny_czas_dni"], par["k_prior"], dogrywki=dysc == "hokej",
                               waga_strzalow=par.get("waga_strzalow", 0.0), **popr)
    ostrz = []
    ostatnia = wszystkie["data"].max()
    b2b = 0.0
    if "b2b" in poprawki:
        wczoraj = (date.fromisoformat(data_meczu) - timedelta(days=1)).isoformat()
        if ostatnia < wczoraj:
            ostrz.append(f"Nie wiem, czy któraś drużyna grała {wczoraj}: dane kończą się na {ostatnia}. "
                         "Poprawka „dzień po dniu\" pominięta.")
        else:
            b2b = float(gral_wczoraj(wszystkie, gosc, data_meczu)) - float(gral_wczoraj(wszystkie, gosp, data_meczu))
    p = sila.prognoza(gosp, gosc, neutralny, b2b=b2b)
    if "forma" in poprawki and dysc == "koszykowka":
        forma = _forma_na_dzis(df, par, cfg["ogolne"]["pierwszy_sezon"] + 1)
        f = forma.poprawka(gosp, gosc, df["sezon"].max())
        if f is None:
            ostrz.append("Forma pominięta: któraś drużyna ma mniej niż 3 mecze w tym sezonie.")
        else:
            p.przesun("forma", f)
    rng = np.random.default_rng(ziarno)
    n = n or cfg["ogolne"]["liczba_symulacji"]
    sym = symuluj_kosz(p, n, rng) if dysc == "koszykowka" else symuluj_poisson(p, dysc, n, rng)
    wiek = (date.today() - date.fromisoformat(ostatnia)).days
    if wiek > 3:
        ostrz.append(f"Dane są stare: ostatni mecz w bazie z {ostatnia} ({wiek} dni temu).")
    for nazwa, ile in ((gosp, p.mecze_g), (gosc, p.mecze_a)):
        if ile < 8:
            ostrz.append(f"Mało danych o drużynie {nazwa} (ważona liczba meczów {ile:.1f}): "
                         "prognoza opiera się głównie na średniej ligi.")
    ostrz.append("Model nie zna jeszcze składów, kontuzji ani kursów.")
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
    ap.add_argument("--data", help="data meczu RRRR-MM-DD (domyślnie dziś)")
    a = ap.parse_args()
    sym, p, ostrz, ostatnia, gosp, gosc = policz(a.liga, a.gospodarz, a.gosc, a.neutralny, data_meczu=a.data)
    g, w = rynki.punkty(sym, "mecz")
    print(f"\n{gosp} (1) - {gosc} (2)   [{a.liga}, dane do {ostatnia}, {sym.n} symulacji]")
    print(f"Prognoza: {g.mean():.1f} : {w.mean():.1f}   suma {np.mean(g + w):.1f}   różnica {np.mean(g - w):+.1f}")
    for nazwa, ile in p.poprawki.items():
        print(f"  Wliczone: {NAZWY_POPRAWEK.get(nazwa, nazwa)} {ile:+.2f} do różnicy (plus = na korzyść gospodarza)")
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
