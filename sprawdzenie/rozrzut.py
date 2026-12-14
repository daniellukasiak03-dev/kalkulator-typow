"""Rozrzut wyniku w piłce i hokeju: ile niepewności oceny drużyn mieszać do macierzy wyników (`skala_niepewnosci`).

    python -m sprawdzenie.rozrzut pilka          (albo: hokej; albo nazwy lig)

Powód: w teście kroczącym piłki „powyżej 2,5", „obie strzelą" i „drużyna strzeli" wchodzą częściej, niż zapowiada model,
a zwycięstwa dwiema bramkami rzadziej, przy trafionej średniej goli. Czyli rozkład wyniku jest za szeroki.
Siła drużyn liczona raz na dzień; dla każdego wariantu szanse czytane wprost z macierzy wyników (bez losowania).
Miara: strata logarytmiczna typu mecz po meczu, zysk względem skali 1 (obecnej); t = średnia / (odchylenie / sqrt(n)).
Dobór na pierwszym sezonie testowym (2024/25), ocena na późniejszych.
"""
from __future__ import annotations

import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from dane import baza
from model import symulacja
from model.sila import dopasuj_poisson
from sprawdzenie.dane_testowe import wczytaj

SKALE = (1.0, 0.75, 0.5, 0.25, 0.0)


def _typy(m: np.ndarray, linia: float) -> dict:
    n = m.shape[0]
    g, a = np.indices((n, n))
    return {"1": m[g > a].sum(), "X": m[g == a].sum(), "2": m[g < a].sum(), "powyzej": m[g + a > linia].sum(),
            "obie": m[(g > 0) & (a > 0)].sum(), "gosp_strzeli": m[g > 0].sum(), "gosc_strzeli": m[a > 0].sum(),
            "gosp_2+": m[g - a >= 2].sum(), "gosc_2+": m[a - g >= 2].sum()}


def _fakt(g: int, a: int, linia: float) -> dict:
    return {"1": g > a, "X": g == a, "2": g < a, "powyzej": g + a > linia, "obie": g > 0 and a > 0, "gosp_strzeli": g > 0,
            "gosc_strzeli": a > 0, "gosp_2+": g - a >= 2, "gosc_2+": a - g >= 2}


def liga(nazwa: str) -> pd.DataFrame:
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    cfg = baza.konfiguracja()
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
        sila = dopasuj_poisson(df, dzien, par["polowiczny_czas_dni"], par["k_prior"], dogrywki=dysc == "hokej",
                               waga_strzalow=par.get("waga_strzalow", 0.0), poprawki=tuple(par.get("poprawki", ())),
                               kara_poprawek=par.get("kara_poprawek", 300.0), sciaganie_sumy=par.get("sciaganie_sumy", 1.0),
                               remis_bez_00=par.get("remis_bez_00", False), remisy_z="puchar" if "puchar" in df else None,
                               remis_prior_n=par.get("remis_prior_n", 100.0), remis_prior_f=par.get("remis_prior_f", 1.0))
        for w in df[(df["data"] == dzien) & w_tescie].itertuples():
            fakt = _fakt(int(w.reg_g), int(w.reg_a), linia)
            for skala in SKALE:
                sila.skala_niepewnosci = skala
                p = sila.prognoza(w.gospodarz, w.gosc, bool(w.neutralny), b2b=float(w.b2b_r))
                for typ, szansa in _typy(symulacja.macierz_z_niepewnoscia(p), linia).items():
                    wiersze.append((nazwa, dysc, w.sezon, w.id, skala, typ, float(szansa), int(fakt[typ])))
    print(f"{nazwa}: gotowe", flush=True)
    return pd.DataFrame(wiersze, columns=["liga", "dyscyplina", "sezon", "id", "skala", "typ", "p", "trafiony"])


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja()
    pierwszy = cfg["ogolne"]["pierwszy_sezon"] + 1
    if argv and argv[0] in ("pilka", "hokej"):
        ligi = [r[0] for r in baza.polacz().execute("SELECT DISTINCT liga FROM mecze WHERE dyscyplina=? ORDER BY 1", (argv[0],))]
    else:
        ligi = argv
    with Pool(3) as pula:
        w = pd.concat(pula.map(liga, ligi, chunksize=1))
    w.to_csv(baza.KATALOG / "dane" / f"rozrzut_{argv[0] if argv else 'x'}.csv", index=False)
    w["ll"] = -np.log(np.where(w.trafiony == 1, w.p, 1 - w.p).clip(1e-6))
    w["okres"] = np.where(w.sezon == pierwszy, "dobór", "ocena")
    baza_ll = w[w.skala == 1.0].set_index(["id", "typ"]).ll
    w["zysk"] = baza_ll.reindex(pd.MultiIndex.from_frame(w[["id", "typ"]])).values - w.ll
    t = lambda x: x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if x.std() > 0 else 0.0
    pd.set_option("display.width", 250)
    print(w.groupby(["typ", "skala", "okres"]).agg(n=("p", "size"), zapow=("p", "mean"), weszlo=("trafiony", "mean"),
                                                    zysk=("zysk", "mean"), t=("zysk", t)).round(4).to_string())
    razem = w.groupby(["skala", "okres", "id"]).zysk.sum().reset_index()
    print(razem.groupby(["skala", "okres"]).zysk.agg(n="size", zysk="mean", t=t).round(4).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
