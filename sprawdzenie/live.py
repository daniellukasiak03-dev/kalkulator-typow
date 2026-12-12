"""Sprawdzian trybu live na historii: stan po każdej zakończonej części gry (w NHL także w połowie tercji,
bo znamy minuty goli) i szanse liczone tak, jak liczy je aplikacja w trakcie meczu.

Uruchomienie:  python -m sprawdzenie.live            (wszystkie ligi; trwa kilkanaście minut)
               python -m sprawdzenie.live NBA NHL
Wynik: sprawdzenie/live.md, dane/live_typy.csv, dane/live_reszty.csv
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from dane import baza
from model import rynki
from model.live import StanMeczu, pozostalo, symuluj_live

N_LIVE = 4000
NAZWY_CZESCI = {"pilka": "połowie", "hokej": "tercji", "koszykowka": "kwarcie"}


def _stany(dysc: str, w) -> list[tuple[str, StanMeczu]]:
    og, oa = json.loads(w.okresy_g), json.loads(w.okresy_a)
    stany = []
    for k in range(1, len(og)):
        wynik = (int(sum(og[:k])), int(sum(oa[:k])))
        stany.append((f"po {k}. {NAZWY_CZESCI[dysc]}", StanMeczu(k, 0.0, wynik, wynik)))
    gole = w.staty_d.get("gole") if dysc == "hokej" else None
    if gole:
        for k in range(3):
            g = [sum(1 for x in gole if x[5] == "REG" and x[2] == s and (x[0] < k + 1 or (x[0] == k + 1 and x[1] < "10:00")))
                 for s in "ga"]
            przed = (int(sum(og[:k])), int(sum(oa[:k])))
            if g[0] >= przed[0] and g[1] >= przed[1]:
                stany.append((f"w połowie {k + 1}. tercji", StanMeczu(k, 0.5, (g[0], g[1]), przed)))
    return stany


def live_mecz(zbior: dict, liga: str, dysc: str, w, p, sym, rng, przeniesienie) -> None:
    """Dopisuje do `zbior` typy live (szansa, czy weszły) i reszty (ile padło po danym momencie ponad symulację)."""
    real_g, real_a = int(w.reg_g), int(w.reg_a)
    real = rynki.symulacja_z_wyniku(dysc, int(w.pkt_g), int(w.pkt_a), real_g, real_a,
                                    json.loads(w.okresy_g), json.loads(w.okresy_a))
    okres = "mecz" if dysc == "koszykowka" else "reg"
    g0, a0 = rynki.punkty(sym, okres)
    linia_s, linia_h = rynki._srodek(g0 + a0), rynki._srodek(a0 - g0)
    for moment, stan in _stany(dysc, w):
        s = symuluj_live(p, dysc, stan, N_LIVE, rng, przeniesienie)
        typy = []
        if dysc == "koszykowka":
            gl, al = rynki.punkty(s, "mecz")
            ls, lh = rynki._srodek(gl + al), rynki._srodek(al - gl)
            typy += [("zwycięzca", lambda x: rynki.zwyciezca(x)[0]), ("zwycięzca", lambda x: rynki.zwyciezca(x)[1])]
            typy += [("suma: linia sprzed meczu", lambda x, pow_=pow_: rynki.suma(x, linia_s, pow_, "mecz")) for pow_ in (True, False)]
            typy += [("handicap: linia sprzed meczu", lambda x, st=st: rynki.handicap(x, linia_h if st == 1 else -linia_h, st, "mecz"))
                     for st in (1, 2)]
            for d in (-6, 0, 6):
                typy += [("suma: linia z chwili live", lambda x, d=d, pow_=pow_: rynki.suma(x, ls + d, pow_, "mecz")) for pow_ in (True, False)]
            for d in (-5, 0, 5):
                typy += [("handicap: linia z chwili live", lambda x, d=d, st=st: rynki.handicap(x, (lh + d) * (1 if st == 1 else -1), st, "mecz"))
                         for st in (1, 2)]
        else:
            typy += [("1X2", lambda x, i=i: rynki.wynik_1x2(x, "reg")[i]) for i in range(3)]
            teraz = sum(stan.wynik)
            for l in (teraz + 0.5, teraz + 1.5, teraz + 2.5, teraz + 3.5):
                typy += [("suma: linie nad obecnym wynikiem", lambda x, l=l, pow_=pow_: rynki.suma(x, l, pow_, "reg")) for pow_ in (True, False)]
            typy += [("suma: linia sprzed meczu", lambda x, pow_=pow_: rynki.suma(x, linia_s, pow_, "reg")) for pow_ in (True, False)]
            if dysc == "hokej":
                typy += [("zwycięzca", lambda x: rynki.zwyciezca(x)[0]), ("zwycięzca", lambda x: rynki.zwyciezca(x)[1])]
            else:
                typy += [("obie strzelą", lambda x, i=i: rynki.obie_strzela(x)[i]) for i in range(2)]
        for grupa, buduj in typy:
            r = buduj(real)
            if r.zwrot is not None and r.zwrot[0]:
                continue
            zbior["typy"].append((liga, dysc, w.sezon, w.id, moment, grupa, rynki.szansa(s, buduj(s))["p"], int(r.wygrana[0])))
        # reszty: co padło po tym momencie minus średnia z symulacji; obok dotychczasowa niespodzianka na cały mecz
        if dysc == "koszykowka":
            prof = np.asarray(p.profil_kwart, dtype=float)
            minelo = float(prof[:stan.czesc].sum() + prof[stan.czesc] * stan.uplynelo)
            og, oa = (p.eff_g * p.tempo, p.eff_a * p.tempo)
        else:
            minelo = 1.0 - float(pozostalo(p.udzialy_okresow, dysc, stan).sum())
            og, oa = p.lam_g, p.lam_a
        zbior["reszty"].append(dict(
            liga=liga, dyscyplina=dysc, sezon=w.sezon, id=w.id, moment=moment, minelo=minelo,
            nadw_r=((stan.wynik[0] - stan.wynik[1]) - (og - oa) * minelo) / minelo,
            nadw_s=((stan.wynik[0] + stan.wynik[1]) - (og + oa) * minelo) / minelo,
            reszta_r=((real_g - real_a) - float((s.reg_g - s.reg_a).mean())) / (1 - minelo),
            reszta_s=((real_g + real_a) - float((s.reg_g + s.reg_a).mean())) / (1 - minelo)))


def _nachylenie(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    x = x - x.mean()
    b = float((x * y).sum() / (x * x).sum())
    e = y - y.mean() - b * x
    return b, float(np.sqrt((e * e).sum() / (len(x) - 2) / (x * x).sum()))


def raport(t: pd.DataFrame, r: pd.DataFrame, pierwszy_sezon: int) -> str:
    from sprawdzenie.raport import blad_kalibracji, kalibracja, _tab
    tekst = ["# Sprawdzian trybu live na historii", "",
             "Stan meczu brany jest z prawdziwych wyników części gry (w NHL także z minut goli), a szanse liczone są tak, "
             "jak w aplikacji w trakcie meczu. Prognoza sprzed meczu pochodzi z testu kroczącego (bez podglądania przyszłości).",
             "", f"Sezon {pierwszy_sezon}/{(pierwszy_sezon + 1) % 100:02d} służył do decyzji, późniejsze sezony do oceny.", ""]
    for dysc in sorted(t["dyscyplina"].unique()):
        td = t[t["dyscyplina"] == dysc]
        tekst += [f"## {dysc}", "", "Błąd kalibracji (średnia różnica między szansą a częstością, w pp) według momentu i rynku:", ""]
        w = []
        for (moment, grupa), x in td.groupby(["moment", "grupa"], sort=True):
            dec, oc = x[x["sezon"] == pierwszy_sezon], x[x["sezon"] > pierwszy_sezon]
            w.append({"Moment": moment, "Rynek": grupa, "Meczów": x["id"].nunique(),
                      "Błąd (sezon decyzji)": blad_kalibracji(dec) if len(dec) else np.nan,
                      "Błąd (późniejsze)": blad_kalibracji(oc) if len(oc) else np.nan})
        tekst += [_tab(pd.DataFrame(w).set_index("Moment")), "", "Wszystkie momenty razem, późniejsze sezony:", ""]
        oc = td[td["sezon"] > pierwszy_sezon]
        if len(oc):
            tekst += [_tab(kalibracja(oc), {"prognoza": ".3f", "weszlo": ".3f", "roznica_pp": "+.1f"}), ""]
        rd = r[r["dyscyplina"] == dysc]
        tekst += ["Czy dotychczasowa niespodzianka (wynik ponad prognozę) utrzymuje się w reszcie meczu ponad to, co już liczy "
                  "symulacja: nachylenie 0 = nic nie zostało do poprawy, plus = model za mało ufa temu, co widać na boisku.", ""]
        w = []
        for moment, x in rd.groupby("moment", sort=True):
            for nazwa, kol in (("różnica", "r"), ("suma", "s")):
                for opis, y in (("sezon decyzji", x[x["sezon"] == pierwszy_sezon]), ("późniejsze", x[x["sezon"] > pierwszy_sezon])):
                    if len(y) > 30:
                        b, se = _nachylenie(y[f"nadw_{kol}"].to_numpy(), y[f"reszta_{kol}"].to_numpy())
                        w.append({"Moment": moment, "Co": nazwa, "Sezony": opis, "Nachylenie": f"{b:+.3f} ± {se:.3f}".replace(".", ","),
                                  "Meczów": len(y)})
        tekst += [_tab(pd.DataFrame(w).set_index("Moment")), ""]
    return "\n".join(tekst)


def main(argv: list[str]) -> None:
    from sprawdzenie.test_kroczacy import ligi_w_bazie, test_ligi
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja()
    ligi = argv or ligi_w_bazie()
    plik_t, plik_r = baza.KATALOG / "dane" / "live_typy.csv", baza.KATALOG / "dane" / "live_reszty.csv"
    zbior = {"typy": [], "reszty": []}
    for liga in ligi:
        print(f"Live: {liga}", flush=True)
        test_ligi(liga, cfg, n_sym=4000, live=zbior)
    t = pd.DataFrame(zbior["typy"], columns=["liga", "dyscyplina", "sezon", "id", "moment", "grupa", "p", "trafiony"])
    r = pd.DataFrame(zbior["reszty"])
    if argv and plik_t.exists():
        st, sr = pd.read_csv(plik_t), pd.read_csv(plik_r)
        t, r = pd.concat([st[~st["liga"].isin(ligi)], t]), pd.concat([sr[~sr["liga"].isin(ligi)], r])
    t.to_csv(plik_t, index=False)
    r.to_csv(plik_r, index=False)
    tekst = raport(t, r, cfg["ogolne"]["pierwszy_sezon"] + 1)
    (baza.KATALOG / "sprawdzenie" / "live.md").write_text(tekst, encoding="utf-8")
    print(tekst)


if __name__ == "__main__":
    main(sys.argv[1:])
