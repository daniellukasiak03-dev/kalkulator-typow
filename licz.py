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
import pandas as pd

from dane import baza, reczne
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
    """Zwraca (symulacja, prognoza, ostrzeżenia, data ostatniego meczu w danych, gospodarz, gość, informacje o meczu)."""
    cfg = baza.konfiguracja()
    wszystkie = wczytaj(liga, tylko_zasadniczy=False)
    df = wszystkie[wszystkie["typ"] == "zasadniczy"].reset_index(drop=True)
    if df.empty:
        raise SystemExit(f"Brak ligi „{liga}\" w bazie. Najpierw pobierz dane (skrypty/odswiez.ps1).")
    dysc = df["dyscyplina"].iloc[0]
    par = baza.parametry_modelu(cfg, dysc, liga)
    jutro = (date.today() + timedelta(days=1)).isoformat()
    poprawki = tuple(par.get("poprawki", ()))
    popr = dict(poprawki=tuple(x for x in poprawki if x != "forma"), kara_poprawek=par.get("kara_poprawek", 300.0))
    ostatni_sezon = df[df["sezon"] == df["sezon"].max()]
    druzyny = sorted(set(ostatni_sezon["gospodarz"]) | set(ostatni_sezon["gosc"]))
    gosp, gosc = znajdz_druzyne(gosp, druzyny), znajdz_druzyne(gosc, druzyny)
    con = baza.polacz()
    info = {"mecz_id": None, "start_utc": None}
    plan = con.execute("SELECT id, data, start_utc FROM terminarz WHERE liga=? AND gospodarz=? AND gosc=? AND data>=? "
                       "ORDER BY data LIMIT 1", (liga, gosp, gosc, data_meczu or date.today().isoformat())).fetchone()
    if plan and (data_meczu is None or plan["data"] == data_meczu):
        data_meczu = plan["data"]
        info.update(mecz_id=plan["id"], start_utc=plan["start_utc"])
    info["z_terminarza"] = info["mecz_id"] is not None
    data_meczu = data_meczu or date.today().isoformat()
    info["data"] = data_meczu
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
        plan = pd.read_sql_query("SELECT data, gospodarz, gosc, pobrano FROM terminarz WHERE liga=?", con, params=(liga,))
        # wyniki mówią, kto grał do dnia `ostatnia`; terminarz mówi, kto gra od dnia jego pobrania
        wiadomo = ostatnia >= wczoraj or (len(plan) and wczoraj >= plan["pobrano"].max()[:10])
        if not wiadomo:
            ostrz.append(f"Nie wiem, czy któraś drużyna grała {wczoraj}: dane kończą się na {ostatnia}. "
                         "Poprawka „dzień po dniu” pominięta.")
        else:
            grane = pd.concat([wszystkie[["data", "gospodarz", "gosc"]], plan[["data", "gospodarz", "gosc"]]])
            b2b = float(gral_wczoraj(grane, gosc, data_meczu)) - float(gral_wczoraj(grane, gosp, data_meczu))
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
    if sym.dyscyplina != "koszykowka" and not rynki.ma_okres(sym, "1p" if dysc == "pilka" else "t1"):
        ostrz.append("W danych tej ligi nie ma wyników części gry: typów na połowy lub tercje nie liczę.")
    ostrz.append("Braki zawodników i kursy są pokazane niżej, ale nie zmieniają jeszcze procentów.")
    info["braki"] = {d: reczne.braki_druzyny(con, liga, d) for d in (gosp, gosc)}
    info["kursy"] = reczne.kursy_meczu(con, info["mecz_id"]) if info["mecz_id"] else []
    return sym, p, ostrz, ostatnia, gosp, gosc, info


def typ_z_kursu(sym, k: dict):
    """Typ z silnika odpowiadający kursowi z bazy (ten sam rynek i ta sama linia); None, gdy nie umiemy."""
    okres = "mecz" if sym.dyscyplina == "koszykowka" else "reg"
    try:
        if k["rynek"] == "1x2":
            return rynki.wynik_1x2(sym, "reg")[("1", "X", "2").index(k["strona"])]
        if k["rynek"] == "zwyciezca":
            return rynki.zwyciezca(sym)[("1", "2").index(k["strona"])]
        if k["linia"] is not None and float(k["linia"]) * 2 != int(float(k["linia"]) * 2):
            return None      # linie ćwiartkowe (np. -0,25) dzielą stawkę na dwa typy: jeszcze nieobsługiwane
        if k["rynek"] == "handicap":
            return rynki.handicap(sym, float(k["linia"]), int(k["strona"]), okres)
        if k["rynek"] == "suma":
            return rynki.suma(sym, float(k["linia"]), k["strona"] == "powyzej", okres)
    except (ValueError, TypeError, IndexError):
        return None
    return None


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
    sym, p, ostrz, ostatnia, gosp, gosc, info = policz(a.liga, a.gospodarz, a.gosc, a.neutralny, data_meczu=a.data)
    g, w = rynki.punkty(sym, "mecz")
    print(f"\n{gosp} (1) - {gosc} (2)   [{a.liga}, dane do {ostatnia}, {sym.n} symulacji]")
    skad = f"z terminarza, początek {info['start_utc']}" if info["z_terminarza"] else "nie ma go w pobranym terminarzu"
    print(f"Mecz: {info['data']} ({skad})")
    print(f"Prognoza: {g.mean():.1f} : {w.mean():.1f}   suma {np.mean(g + w):.1f}   różnica {np.mean(g - w):+.1f}")
    for nazwa, ile in p.poprawki.items():
        print(f"  Wliczone: {NAZWY_POPRAWEK.get(nazwa, nazwa)} {ile:+.2f} do różnicy (plus = na korzyść gospodarza)")
    for o in ostrz:
        print(f"  ! {o}")
    print("\nBraki (informacja, nie zmieniają jeszcze procentów):")
    for d, (lista, dzien) in info["braki"].items():
        if dzien is None and not lista:
            print(f"  {d}: brak danych o kontuzjach dla tej ligi")
            continue
        opis = "; ".join(f"{b['zawodnik']} ({b['status']}{', ręcznie' if b['reczne'] else ''}"
                         f"{', ' + b['uraz'] if b.get('uraz') else ''})" for b in lista) or "nikt nie jest zgłoszony"
        print(f"  {d} [stan z {dzien or 'ręcznych wpisów'}]: {opis}")
    if info["kursy"]:
        print("\nKursy (obok szansa modelu dla dokładnie tego typu):")
        for k in sorted(info["kursy"], key=lambda k: (k["rynek"], str(k["linia"]), k["strona"])):
            t = typ_z_kursu(sym, k)
            szansa = f"{rynki.szansa(sym, t)['p']:6.1%}" if t is not None else "   ?  "
            linia = "" if k["linia"] is None else f" {k['linia']:+g}" if k["rynek"] == "handicap" else f" {k['linia']:g}"
            print(f"  {szansa}  kurs {k['kurs']:.2f}  {k['rynek']} {k['strona']}{linia}  [{k['bukmacher']}, {k['pobrano']}]")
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
