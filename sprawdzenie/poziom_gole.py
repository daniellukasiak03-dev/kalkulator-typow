"""Doganianie poziomu ligi w piłce i hokeju (suma goli): `poziom_dni`, `poziom_k`.

    python -m sprawdzenie.poziom_gole pilka          (albo: hokej; albo nazwy lig)

Powód: w sezonie 2026/27 model zaniża gole w piłce średnio o 0,12 na mecz. Siła drużyn liczona raz na dzień (jeden
proces, najniższy priorytet); dla każdego wariantu przesunięcie poziomu liczone z zapisanych reszt, a szanse czytane
wprost z macierzy wyników. Miara: strata logarytmiczna typów bramkowych i 1X2 razem, zysk względem „bez doganiania";
t = średnia / (odchylenie / sqrt(n)). Dobór na pierwszym sezonie testowym (2024/25), ocena na późniejszych.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from dane import baza
from model import symulacja
from model.sila import dopasuj_poisson, przesuniecie_poziomu
from sprawdzenie.dane_testowe import wczytaj
from sprawdzenie.rozrzut import _fakt, _typy

WARIANTY = ((0.0, 0.0), (20.0, 50.0), (20.0, 150.0), (40.0, 50.0), (40.0, 150.0), (80.0, 50.0), (80.0, 150.0))


def liga(nazwa: str, cfg: dict) -> pd.DataFrame:
    df = wczytaj(nazwa)
    if df.empty:
        return pd.DataFrame()
    dysc = df["dyscyplina"].iloc[0]
    linia = 2.5 if dysc == "pilka" else 5.5
    par = baza.parametry_modelu(cfg, dysc, nazwa)
    w_tescie = df["sezon"] >= cfg["ogolne"]["pierwszy_sezon"] + 1
    if "w_lidze" in df:
        w_tescie &= df["w_lidze"]
    wiersze = []
    for dzien in sorted(df.loc[w_tescie, "data"].unique()):
        s = dopasuj_poisson(df, dzien, par["polowiczny_czas_dni"], par["k_prior"], dogrywki=dysc == "hokej",
                            waga_strzalow=par.get("waga_strzalow", 0.0), poprawki=tuple(par.get("poprawki", ())),
                            kara_poprawek=par.get("kara_poprawek", 300.0), sciaganie_sumy=par.get("sciaganie_sumy", 1.0),
                            remis_bez_00=par.get("remis_bez_00", False), remisy_z="puchar" if "puchar" in df else None,
                            remis_prior_n=par.get("remis_prior_n", 100.0), remis_prior_f=par.get("remis_prior_f", 1.0),
                            skala_niepewnosci=par.get("skala_niepewnosci", 1.0))
        if s.reszty_poziomu is None:
            continue
        wiek, reszty = s.reszty_poziomu
        przes = [przesuniecie_poziomu(wiek, reszty, d, k) if d > 0 else 0.0 for d, k in WARIANTY]
        for w in df[(df["data"] == dzien) & w_tescie].itertuples():
            fakt = _fakt(int(w.reg_g), int(w.reg_a), linia)
            for (d, k), x in zip(WARIANTY, przes):
                s.ustaw_poziom(x)
                p = s.prognoza(w.gospodarz, w.gosc, bool(w.neutralny), b2b=float(w.b2b_r))
                blad = p.lam_g + p.lam_a - w.reg_g - w.reg_a
                for typ, szansa in _typy(symulacja.macierz_z_niepewnoscia(p), linia).items():
                    wiersze.append((nazwa, dysc, w.sezon, w.id, f"{d:g}/{k:g}", typ, float(szansa), int(fakt[typ]), blad))
    return pd.DataFrame(wiersze, columns=["liga", "dyscyplina", "sezon", "id", "wariant", "typ", "p", "trafiony", "blad"])


def main(argv: list[str]) -> int:
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)   # najniższy priorytet
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja()
    pierwszy = cfg["ogolne"]["pierwszy_sezon"] + 1
    if argv and argv[0] in ("pilka", "hokej"):
        ligi = [r[0] for r in baza.polacz().execute("SELECT DISTINCT liga FROM mecze WHERE dyscyplina=? ORDER BY 1", (argv[0],))]
    else:
        ligi = argv
    czesci = []
    for nazwa in ligi:
        czesci.append(liga(nazwa, cfg))
        print(f"{nazwa}: gotowe", flush=True)
    w = pd.concat([c for c in czesci if len(c)]).astype(dict(p=float, trafiony=int, blad=float))
    w.to_csv(baza.KATALOG / "dane" / f"poziom_gole_{argv[0] if argv else 'x'}.csv", index=False)
    w["ll"] = -np.log(np.where(w.trafiony == 1, w.p, 1 - w.p).clip(1e-6))
    w["okres"] = np.where(w.sezon == pierwszy, "dobór", "ocena")
    baza_ll = w[w.wariant == "0/0"].set_index(["id", "typ"]).ll
    w["zysk"] = baza_ll.reindex(pd.MultiIndex.from_frame(w[["id", "typ"]])).values - w.ll
    t = lambda x: x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if x.std() > 0 else 0.0
    pd.set_option("display.width", 250)
    wyb = w[w.typ.isin(["powyzej", "obie"])]
    print(wyb.groupby(["typ", "wariant", "okres"]).agg(n=("p", "size"), zapow=("p", "mean"), weszlo=("trafiony", "mean"),
                                                        zysk=("zysk", "mean"), t=("zysk", t)).round(4).to_string())
    razem = w.groupby(["wariant", "okres", "id"]).agg(zysk=("zysk", "sum"), blad=("blad", "first")).reset_index()
    print(razem.groupby(["wariant", "okres"]).agg(n=("zysk", "size"), zysk=("zysk", "mean"), t=("zysk", t),
                                                  przesuniecie_sumy=("blad", "mean")).round(4).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
