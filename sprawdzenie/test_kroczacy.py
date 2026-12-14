"""Test na prawdziwych wynikach: dla każdego dnia model widzi tylko mecze sprzed tego dnia.

Uruchomienie:  python -m sprawdzenie.test_kroczacy            (wszystkie ligi)
               python -m sprawdzenie.test_kroczacy NHL NBA    (wybrane)
Wyniki: dane/prognozy_typy.csv, dane/prognozy_mecze.csv, sprawdzenie/raport.md
"""
from __future__ import annotations

import json
import sys
import zlib

import numpy as np
import pandas as pd

from dane import baza
from model import rynki
from model.sila import dopasuj_kosz, dopasuj_poisson
from model import online
from model.symulacja import Symulacja, symuluj_kosz, symuluj_poisson
from sprawdzenie.dane_testowe import wczytaj

N_SYM = 10000


def specyfikacje(sym: Symulacja, sa_okresy: bool) -> list[tuple]:
    """Lista (grupa, funkcja, argumenty) typów sprawdzanych w teście. Linie koszykówki wokół prognozy."""
    d = sym.dyscyplina
    s: list[tuple] = []
    if d in ("pilka", "hokej"):
        for i, nazwa in enumerate(("1", "X", "2", "1X", "12", "X2")):
            s.append(("1X2" if i < 3 else "podwójna szansa", "1x2", ("reg", i)))
    if d == "pilka":
        s += [("obie strzelą", "obie", (0,)), ("obie strzelą", "obie", (1,))]
        for l in (-1.5, -0.5 + 1, 1.5):   # -1.5, +0.5, +1.5 (hcp -0.5 to typ „1")
            s += [("handicap", "hcp", (l, 1, "reg")), ("handicap", "hcp", (-l, 2, "reg"))]
        for l in (1.5, 2.5, 3.5):
            s += [("suma", "suma", (l, True, "reg")), ("suma", "suma", (l, False, "reg"))]
        for st in (1, 2):
            for l in (0.5, 1.5):
                s += [("suma drużyny", "sumad", (l, st, True, "reg")), ("suma drużyny", "sumad", (l, st, False, "reg"))]
        if sa_okresy and rynki.ma_okres(sym, "1p"):
            for o in ("1p", "2p"):
                for l in (0.5, 1.5):
                    s += [("połowy: suma", "suma", (l, True, o)), ("połowy: suma", "suma", (l, False, o))]
                s += [("połowy: 1X2", "1x2", (o, i)) for i in range(3)]
    elif d == "hokej":
        s += [("zwycięzca", "zw", (0,)), ("zwycięzca", "zw", (1,))]
        for l in (-1.5, 1.5):
            s += [("handicap", "hcp", (l, 1, "reg")), ("handicap", "hcp", (-l, 2, "reg"))]
        for l in (4.5, 5.5, 6.5):
            s += [("suma", "suma", (l, True, "reg")), ("suma", "suma", (l, False, "reg")),
                  ("suma z dogrywką", "suma", (l, True, "mecz")), ("suma z dogrywką", "suma", (l, False, "mecz"))]
        for st in (1, 2):
            for l in (1.5, 2.5, 3.5):
                s += [("suma drużyny", "sumad", (l, st, True, "reg")), ("suma drużyny", "sumad", (l, st, False, "reg"))]
        for o in ("t1", "t2", "t3") if sa_okresy and rynki.ma_okres(sym, "t1") else ():
            for l in (0.5, 1.5, 2.5):
                s += [("tercje: suma", "suma", (l, True, o)), ("tercje: suma", "suma", (l, False, o))]
            s += [("tercje: 1X2", "1x2", (o, i)) for i in range(3)]
    else:
        s += [("zwycięzca", "zw", (0,)), ("zwycięzca", "zw", (1,)), ("remis po 4 kwartach", "1x2", ("reg", 1))]
        for o, przes_h, przes_s, gr in (("mecz", (-12, -8, -4, 0, 4, 8, 12), (-20, -14, -8, 0, 8, 14, 20), ""),
                                        ("1p", (-8, -4, 0, 4, 8), (-12, -6, 0, 6, 12), "połowa: "),
                                        ("k1", (-5, 0, 5), (-8, 0, 8), "kwarty: "),
                                        ("k3", (-5, 0, 5), (-8, 0, 8), "kwarty: ")):
            if not rynki.ma_okres(sym, o) or (o != "mecz" and not sa_okresy):     # mecz bez kwart w lidze, która zwykle je ma
                continue
            g, a = rynki.punkty(sym, o)
            sr_r, sr_s = rynki._srodek(a - g), rynki._srodek(g + a)
            for dl in przes_h:
                s += [(gr + "handicap", "hcp", (sr_r + dl, 1, o)), (gr + "handicap", "hcp", (-(sr_r + dl), 2, o))]
            for dl in przes_s:
                s += [(gr + "suma", "suma", (sr_s + dl, True, o)), (gr + "suma", "suma", (sr_s + dl, False, o))]
        for st in (1, 2):
            sr = rynki._srodek(rynki.punkty(sym, "mecz")[st - 1])
            for dl in (-10, -5, 0, 5, 10):
                s += [("suma drużyny", "sumad", (sr + dl, st, True, "mecz")), ("suma drużyny", "sumad", (sr + dl, st, False, "mecz"))]
    return s


def typ_ze_specyfikacji(sym: Symulacja, funkcja: str, arg: tuple) -> rynki.Typ:
    if funkcja == "1x2":
        return rynki.wynik_1x2(sym, arg[0])[arg[1]]
    if funkcja == "zw":
        return rynki.zwyciezca(sym)[arg[0]]
    if funkcja == "obie":
        return rynki.obie_strzela(sym)[arg[0]]
    if funkcja == "hcp":
        return rynki.handicap(sym, *arg)
    if funkcja == "suma":
        return rynki.suma(sym, *arg)
    return rynki.suma_druzyny(sym, *arg)


def wynik_jako_symulacja(w, dyscyplina: str) -> Symulacja | None:
    """Prawdziwy wynik w tej samej postaci co symulacja: typy rozlicza ten sam kod."""
    if isinstance(w.okresy_g, str):
        og, oa = np.array([json.loads(w.okresy_g)]), np.array([json.loads(w.okresy_a)])
    else:
        rg, ra = w.reg_g, w.reg_a
        if pd.isna(rg) or pd.isna(ra):      # dogrywka w lidze bez kwart: wiadomo tylko, że po 4 kwartach był remis
            rg = ra = min(w.pkt_g, w.pkt_a)
        og, oa = np.array([[rg, 0]]), np.array([[ra, 0]])
        return Symulacja(dyscyplina, og, oa, np.array([w.pkt_g - rg]), np.array([w.pkt_a - ra]), np.array([w.zakonczenie == "SO"]))
    return Symulacja(dyscyplina, og, oa, np.array([w.pkt_g - w.reg_g]), np.array([w.pkt_a - w.reg_a]),
                     np.array([w.zakonczenie == "SO"]))


def test_ligi(liga: str, cfg: dict, n_sym: int = N_SYM, parametry: dict | None = None,
              od_sezonu: int | None = None, postep: bool = True, do_sezonu: int | None = None, live: dict | None = None):
    df = wczytaj(liga)
    if df.empty:
        return pd.DataFrame(), pd.DataFrame()
    dysc = df["dyscyplina"].iloc[0]
    par = baza.parametry_modelu(cfg, dysc, liga)
    par.update(parametry or {})
    od_sezonu = od_sezonu or cfg["ogolne"]["pierwszy_sezon"] + 1
    wlaczone = tuple(par.get("poprawki", ()))
    kara = par.get("kara_poprawek", 300.0)
    popr = dict(poprawki=tuple(x for x in wlaczone if x not in online.CECHY), kara_poprawek=kara)
    stan = online.Stan(wlaczone, kara) if dysc == "koszykowka" and set(wlaczone) & set(online.CECHY) else None
    sklady = online.sklady_meczow(baza.polacz(), liga) if stan is not None and stan.sklady is not None else {}
    typy, mecze = [], []
    w_tescie = (df["sezon"] >= od_sezonu) & (df["sezon"] <= (do_sezonu or 9999))
    if "w_lidze" in df:      # europejski puchar: ligi krajowe służą tylko do oceny siły, sprawdzane są mecze pucharu
        w_tescie &= df["w_lidze"]
    dni = sorted(df.loc[w_tescie, "data"].unique())
    for nr, dzien in enumerate(dni):
        if dysc == "koszykowka":
            sila = dopasuj_kosz(df, dzien, par["polowiczny_czas_dni"], par["grzbiet"], **popr,
                                poziom_dni=par.get("poziom_dni", 0.0), poziom_k=par.get("poziom_k", 100.0))
        else:
            sila = dopasuj_poisson(df, dzien, par["polowiczny_czas_dni"], par["k_prior"], dogrywki=dysc == "hokej",
                                   waga_strzalow=par.get("waga_strzalow", 0.0), **popr,
                                   sciaganie_sumy=par.get("sciaganie_sumy", 1.0), remis_bez_00=par.get("remis_bez_00", False),
                                   remis_prior_n=par.get("remis_prior_n", 100.0), remis_prior_f=par.get("remis_prior_f", 1.0),
                               skala_niepewnosci=par.get("skala_niepewnosci", 1.0), pusta_bramka=par.get("pusta_bramka", 0.0),
                                   poziom_dni=par.get("poziom_dni", 0.0), poziom_k=par.get("poziom_k", 100.0),
                                   remisy_z="puchar" if "puchar" in df else None)
        po_dniu = []
        for w in df[(df["data"] == dzien) & w_tescie].itertuples():
            rng = np.random.default_rng(zlib.crc32(w.id.encode()))
            p = sila.prognoza(w.gospodarz, w.gosc, bool(w.neutralny), b2b=float(w.b2b_r))
            if stan is not None:
                s = sklady.get(w.id)
                if stan.sklady is None or s:
                    # w teście „braki" to zawodnicy, którzy naprawdę nie zagrali (w dniu meczu znamy tylko zgłoszone braki)
                    c = stan.cechy(w.gospodarz, w.gosc, w.sezon, graja=(set(s["g"]), set(s["a"])) if s else None)
                    po_dniu.append((w.gospodarz, w.gosc, w.sezon, c, float(w.pkt_g - w.pkt_a) - p.roznica(), s))
                    for nazwa, ile in stan.poprawki(c).items():
                        p.przesun(nazwa, ile)
                else:
                    po_dniu.append((w.gospodarz, w.gosc, w.sezon, None, None, s))
            sym = symuluj_kosz(p, n_sym, rng, niepewnosc=False) if dysc == "koszykowka" else \
                symuluj_poisson(p, dysc, n_sym, rng, niepewnosc=False)
            real = wynik_jako_symulacja(w, dysc)
            sa_okresy = isinstance(w.okresy_g, str)
            if live is not None and sa_okresy:      # sprawdzian trybu live (sprawdzenie/live.py)
                from sprawdzenie.live import live_mecz
                live_mecz(live, liga, dysc, w, p, sym, rng, tuple(par.get("live_przeniesienie", (0.0, 0.0))))
            for grupa, funkcja, arg in specyfikacje(sym, sa_okresy):
                t = typ_ze_specyfikacji(sym, funkcja, arg)
                r = typ_ze_specyfikacji(real, funkcja, arg)
                if r.zwrot is not None and r.zwrot[0]:
                    continue
                typy.append((liga, dysc, w.sezon, dzien, w.id, grupa, t.kod, rynki.szansa(sym, t)["p"], int(r.wygrana[0])))
            g, a = (sym.kon_g, sym.kon_a) if dysc == "koszykowka" else (sym.reg_g, sym.reg_a)
            rg, ra = (w.pkt_g, w.pkt_a) if dysc == "koszykowka" else (w.reg_g, w.reg_a)
            mecze.append(dict(
                liga=liga, dyscyplina=dysc, sezon=w.sezon, data=dzien, id=w.id, gospodarz=w.gospodarz, gosc=w.gosc,
                prog_g=g.mean(), prog_a=a.mean(), real_g=rg, real_a=ra,
                p1=(sym.reg_g > sym.reg_a).mean(), px=(sym.reg_g == sym.reg_a).mean(), p2=(sym.reg_g < sym.reg_a).mean(),
                p_zw1=(sym.kon_g > sym.kon_a).mean(), zw1=int(w.pkt_g > w.pkt_a),
                remis_reg=int(w.reg_g == w.reg_a or (pd.isna(w.reg_g) and w.zakonczenie != "REG")), mecze_g=p.mecze_g, mecze_a=p.mecze_a,
                popr_b2b=p.poprawki.get("b2b", 0.0), popr_forma=p.poprawki.get("forma", 0.0),
                popr_braki=p.poprawki.get("braki", 0.0),
                kursy=json.dumps(w.kursy_d) if w.kursy_d else None))
        for wpis in po_dniu:     # forma, składy i współczynniki uczą się dopiero po zakończeniu dnia
            stan.dodaj(*wpis)
        if postep and nr % 50 == 0:
            print(f"  {liga}: {dzien} ({nr + 1}/{len(dni)})", flush=True)
    kol = ["liga", "dyscyplina", "sezon", "data", "id", "grupa", "kod", "p", "trafiony"]
    return pd.DataFrame(typy, columns=kol), pd.DataFrame(mecze)


def ligi_w_bazie() -> list[str]:
    return [r[0] for r in baza.polacz().execute("SELECT DISTINCT liga FROM mecze ORDER BY dyscyplina, liga")]


def main(argv: list[str]) -> None:
    from sprawdzenie.raport import zbuduj_raport
    cfg = baza.konfiguracja()
    ligi = argv or ligi_w_bazie()
    plik_t, plik_m = baza.KATALOG / "dane" / "prognozy_typy.csv", baza.KATALOG / "dane" / "prognozy_mecze.csv"
    stare_t = pd.read_csv(plik_t) if plik_t.exists() and argv else pd.DataFrame()
    stare_m = pd.read_csv(plik_m) if plik_m.exists() and argv else pd.DataFrame()
    wszystkie_t, wszystkie_m = [], []
    for liga in ligi:
        print(f"Test: {liga}", flush=True)
        t, m = test_ligi(liga, cfg)
        wszystkie_t.append(t)
        wszystkie_m.append(m)
    t, m = pd.concat(wszystkie_t), pd.concat(wszystkie_m)
    if len(stare_t):
        t = pd.concat([stare_t[~stare_t["liga"].isin(ligi)], t])
        m = pd.concat([stare_m[~stare_m["liga"].isin(ligi)], m])
    t.to_csv(plik_t, index=False)
    m.to_csv(plik_m, index=False)
    tekst = zbuduj_raport(t, m)
    (baza.KATALOG / "sprawdzenie" / "raport.md").write_text(tekst, encoding="utf-8")
    print(tekst)


if __name__ == "__main__":
    main(sys.argv[1:])
