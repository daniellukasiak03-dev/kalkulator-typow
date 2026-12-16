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
from model import online
from model.sila import dopasuj_kosz, dopasuj_poisson
from model.symulacja import symuluj_kosz, symuluj_poisson
from model.terminarz import gral_wczoraj
from sprawdzenie.dane_testowe import tabela_startowa, wczytaj

NAZWY_POPRAWEK = {"b2b": "mecz dzień po dniu", "forma": "forma z 5 meczów", "braki": "braki zawodników"}
_stany: dict = {}      # (liga, ustawienia, stan danych) -> stan poprawek uczonych na bieżąco


def znajdz_druzyne(nazwa: str, druzyny: list[str]) -> str:
    for d in druzyny:
        if d.lower() == nazwa.lower():
            return d
    pasuje = [d for d in druzyny if nazwa.lower() in d.lower()]
    if len(pasuje) == 1:
        return pasuje[0]
    raise SystemExit(f"Nie znam drużyny „{nazwa}\". Dostępne: {', '.join(druzyny)}")


def _stan_na_dzis(liga: str, df, par: dict, od_sezonu: int, con):
    """Forma, składy i współczynniki z prognoz robionych przed każdym meczem.
    Pierwsze liczenie trwa kilka minut, potem tylko nowe dni; wynik jest pamiętany do następnej zmiany danych."""
    klucz = (liga, repr(sorted(par.items(), key=str)), len(df), df["pobrano"].max())
    if klucz in _stany:
        return _stany[klucz]
    b2b = tuple(x for x in par.get("poprawki", ()) if x not in online.CECHY)

    def prognoza_dnia(dzien):
        sila = dopasuj_kosz(df, dzien, par["polowiczny_czas_dni"], par["grzbiet"], poprawki=b2b,
                            kara_poprawek=par.get("kara_poprawek", 300.0))
        return {w.id: sila.prognoza(w.gospodarz, w.gosc, bool(w.neutralny), b2b=float(w.b2b_r)).roznica()
                for w in df[df["data"] == dzien].itertuples()}

    def postep(nr, ile):
        print(f"  liczę formę z historii: dzień {nr + 1} z {ile}", file=sys.stderr, flush=True)

    sklady = online.sklady_meczow(con, liga) if "braki" in par.get("poprawki", ()) else {}
    stan = online.odtworz(df, {k: par[k] for k in sorted(par)}, od_sezonu, prognoza_dnia, con, sklady, postep)
    _stany.clear()
    _stany[klucz] = stan
    return stan


def _nie_graja(sklady, druzyna: str, sezon, lista: list[dict]) -> set:
    """Zawodnicy rotacji ze statusem „nie gra". Ręczny wpis ma tylko nazwisko: szukamy go w składzie drużyny."""
    rot = sklady.rotacja(druzyna, sezon) or {}
    po_nazwisku = {sklady.nazwiska.get(z, "").strip().lower(): z for z in rot}
    zbior = set()
    for b in lista:
        zid = str(b["zawodnik_id"]) if b.get("zawodnik_id") is not None and str(b["zawodnik_id"]) in rot else \
            po_nazwisku.get(b["zawodnik"].strip().lower())
        b["id_w_skladzie"] = zid
        if zid and b["status"] == "nie gra":
            zbior.add(zid)
    return zbior


def policz(liga: str, gosp: str, gosc: str, neutralny: bool = False, n: int | None = None, ziarno: int | None = None,
           data_meczu: str | None = None):
    """Zwraca (symulacja, prognoza, ostrzeżenia, data ostatniego meczu w danych, gospodarz, gość, informacje o meczu)."""
    cfg = baza.konfiguracja()
    wszystkie = wczytaj(liga, tylko_zasadniczy=False)
    df = wszystkie[wszystkie["typ"] == "zasadniczy"].reset_index(drop=True)
    start = tabela_startowa(liga)
    if df.empty and start is None:
        raise SystemExit(f"Brak ligi „{liga}\" w bazie. Najpierw pobierz dane (skrypty/odswiez.ps1).")
    dysc = df["dyscyplina"].iloc[0] if len(df) else start[2]
    par = baza.parametry_modelu(cfg, dysc, liga)
    jutro = (date.today() + timedelta(days=1)).isoformat()
    poprawki = tuple(par.get("poprawki", ()))
    popr = dict(poprawki=tuple(x for x in poprawki if x not in online.CECHY), kara_poprawek=par.get("kara_poprawek", 300.0))
    wlasne_mecze = df[df["zrodlo"] == "espn-puchar"] if "w_lidze" in df else df    # puchar: drużyny grające w pucharach
    ostatni_sezon = wlasne_mecze[wlasne_mecze["sezon"] == wlasne_mecze["sezon"].max()]
    druzyny = sorted(set(ostatni_sezon["gospodarz"]) | set(ostatni_sezon["gosc"]) | (set(start[0]["druzyna"]) if start else set()))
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
        sila = dopasuj_kosz(df, jutro, par["polowiczny_czas_dni"], par["grzbiet"], **popr,
                            poziom_dni=par.get("poziom_dni", 0.0), poziom_k=par.get("poziom_k", 100.0))
    else:
        sila = dopasuj_poisson(df, jutro, par["polowiczny_czas_dni"], par["k_prior"], dogrywki=dysc == "hokej",
                               waga_strzalow=par.get("waga_strzalow", 0.0), **popr,
                               sciaganie_sumy=par.get("sciaganie_sumy", 1.0), remis_bez_00=par.get("remis_bez_00", False),
                               remis_prior_n=par.get("remis_prior_n", 100.0), remis_prior_f=par.get("remis_prior_f", 1.0),
                               skala_niepewnosci=par.get("skala_niepewnosci", 1.0), pusta_bramka=par.get("pusta_bramka", 0.0),
                                   poziom_dni=par.get("poziom_dni", 0.0), poziom_k=par.get("poziom_k", 100.0),
                               remisy_z="puchar" if "puchar" in df else None,
                               **(dict(start=start[0], start_dzien=start[1]) if start else {}))
    ostrz = []
    ostatnia = max([d for d in (wszystkie["data"].max() if len(wszystkie) else None, start[1] if start else None) if d])
    if start:
        po = int((df["data"] > start[1]).sum())
        ostrz.append(f"Liga startuje z tabeli z dnia {start[1]} (potem wpisano {po} wyników). Z tabeli model zna gole u siebie "
                     "i na wyjeździe, ale nie zna rywali ani kolejności meczów, więc nie widzi formy. "
                     "Kalibracji tej ligi nie da się sprawdzić na jej historii.")
    if "puchar" in df:
        ostrz.append("Europejski puchar: siła drużyn liczona z lig krajowych i meczów pucharowych razem, poprawka na remisy "
                     "z samych pucharów. Podział goli na połowy pochodzi z lig krajowych (wyników połów w pucharach nie mam).")
        for d in (gosp, gosc):
            if not ((df["gospodarz"] == d) | (df["gosc"] == d))[~df["puchar"]].any():
                ostrz.append(f"{d}: ligi krajowej tej drużyny nie ma w bazie, więc jej siła to szacunek z samych meczów "
                             "pucharowych (kilka-kilkanaście w sezonie). Procenty tego meczu są mniej pewne.")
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
    if dysc == "koszykowka" and any(sila.poziom):
        pkt = 2 * sila.poziom[0] * p.tempo + sila.poziom[1] * (p.eff_g + p.eff_a)
        if abs(pkt) >= 0.05:                          # mniejsze pokazałoby się jako „-0,0 pkt"
            ostrz.append(f"Poziom ligi: suma punktów jest przesunięta o {pkt:+.1f} pkt".replace(".", ",") +
                         f", bo w ostatnich tygodniach liga zdobywa {'mniej' if pkt < 0 else 'więcej'} punktów, niż wynika "
                         "z ocen drużyn. To już jest wliczone w procenty; różnicy punktów nie zmienia.")
    if dysc != "koszykowka" and abs(p.sciagniecie_sumy) >= 0.15:
        ostrz.append(f"Suma goli: prognoza jest ściągnięta do średniej ligi o {p.sciagniecie_sumy:+.2f} gola".replace(".", ",") +
                     ", bo mecze drużyn z bardzo wysoką lub bardzo niską sumą goli kończą się zwykle bliżej średniej, "
                     "niż wynika z samych ocen. To już jest wliczone w procenty; proporcji sił nie zmienia.")
    info["braki"] ={d: reczne.braki_druzyny(con, liga, d) for d in (gosp, gosc)}
    info["braki_wliczone"] = False
    if dysc == "koszykowka" and set(poprawki) & set(online.CECHY):
        sezon = df["sezon"].max()
        stan = _stan_na_dzis(liga, df, par, cfg["ogolne"]["pierwszy_sezon"] + 1, con)
        nie_graja = None
        if stan.sklady is not None:
            nie_graja = tuple(_nie_graja(stan.sklady, d, sezon, info["braki"][d][0]) for d in (gosp, gosc))
            info["zawodnicy"] = {"sklady": stan.sklady, "sezon": sezon, "nie_graja": dict(zip((gosp, gosc), nie_graja))}
        c = stan.cechy(gosp, gosc, sezon, nie_graja=nie_graja)
        if "forma" in c and c["forma"] is None:
            ostrz.append("Forma pominięta: któraś drużyna ma mniej niż 3 mecze w tym sezonie.")
        if "braki" in c and c["braki"] is None:
            ostrz.append("Braki zawodników pominięte: któraś drużyna ma mniej niż 5 meczów w tym sezonie.")
        info["braki_wliczone"] = c.get("braki") is not None
        for nazwa, ile in stan.poprawki(c).items():
            p.przesun(nazwa, ile)
        if info["braki_wliczone"]:
            wsp = stan.wsp.wspolczynniki()["braki"]
            for d, zbior in zip((gosp, gosc), nie_graja):
                zgloszeni = {b["id_w_skladzie"] for b in info["braki"][d][0] if b.get("id_w_skladzie")}
                wplyw = {x["id"]: x for x in stan.sklady.opis(d, sezon, zgloszeni)}
                for b in info["braki"][d][0]:
                    x = wplyw.get(b.get("id_w_skladzie"))
                    b["wliczony"] = x is not None
                    if x:      # o ile punktów różnicy gorzej wypada drużyna przez ten brak, względem tego, co model już zna
                        b.update(srednio_pkt=x["srednio"], gral_w=x["gral_w"], punkty_roznicy=-wsp * x["ubywa"])
    rng = np.random.default_rng(ziarno)
    n = n or cfg["ogolne"]["liczba_symulacji"]
    sym = symuluj_kosz(p, n, rng) if dysc == "koszykowka" else symuluj_poisson(p, dysc, n, rng)
    wiek = (date.today() - date.fromisoformat(ostatnia)).days
    if wiek > 3:
        ostrz.append(f"Dane są stare: ostatni mecz w bazie z {ostatnia} ({wiek} dni temu).")
    for nazwa, ile in ((gosp, p.mecze_g), (gosc, p.mecze_a)):
        if ile < 8:
            ostrz.append(f"Mało danych o drużynie {nazwa} (ważona liczba meczów {ile:.1f}): "
                         + ("siła tej drużyny to szacunek z bardzo małej próby (jeden wysoki wynik mocno go przesuwa), "
                            "więc procenty tego meczu są niepewne." if dysc == "koszykowka" else
                            "prognoza opiera się głównie na średniej ligi."))
    if sym.dyscyplina != "koszykowka" and not rynki.ma_okres(sym, "1p" if dysc == "pilka" else "t1"):
        ostrz.append("W danych tej ligi nie ma wyników części gry (albo jest ich mniej niż 30): typów na połowy lub tercje nie liczę.")
    if info["braki_wliczone"]:
        ostrz.append("Wliczone są tylko braki ze statusem „nie gra”. Status „niepewny” i kursy nie zmieniają procentów.")
    else:
        ostrz.append("Braki zawodników i kursy są pokazane niżej, ale w tej lidze nie zmieniają procentów.")
    info["kursy"] = reczne.kursy_meczu(con, info["mecz_id"]) if info["mecz_id"] else []
    return sym, p, ostrz, ostatnia, gosp, gosc, info


def _opis_braku(b: dict) -> str:
    czesci = [b["status"] + (", ręcznie" if b["reczne"] else "")]
    if b.get("uraz"):
        czesci.append(b["uraz"])
    if b.get("wliczony") and b["status"] == "nie gra":
        czesci.append(f"{b['punkty_roznicy']:+.1f} pkt")
    return f"{b['zawodnik']} ({', '.join(czesci)})"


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
    print("\nBraki" + (" (wliczone: status „nie gra” u zawodników rotacji):" if info["braki_wliczone"] else " (informacja, w tej lidze nie zmieniają procentów):"))
    for d, (lista, dzien) in info["braki"].items():
        if dzien is None and not lista:
            print(f"  {d}: brak danych o kontuzjach dla tej ligi")
            continue
        opis = "; ".join(_opis_braku(b) for b in lista) or "nikt nie jest zgłoszony"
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
