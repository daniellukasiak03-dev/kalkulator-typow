"""Hokej: gole do pustej bramki (`pusta_bramka`) - jaka część wygranych jednym golem kończy się dwoma.

    python -m sprawdzenie.pusta_bramka [ligi]         (bez nazw: wszystkie ligi hokejowe)

Powód: handicap -1,5 wchodzi o ok. 3,5 pp częściej, niż mówi procent, a +1,5 o tyle rzadziej, we wszystkich sezonach.
Siła drużyn liczona raz na dzień (jeden proces, najniższy priorytet), szanse czytane wprost z macierzy wyników.
Dwa sposoby: sam ruch w macierzy albo ruch z obniżeniem średnich goli tak, by suma goli meczu została bez zmian
(warianty z literą „w"). Miara: strata logarytmiczna typów razem, zysk względem „bez poprawki"; dobór 2024/25, ocena później.
"""
from __future__ import annotations

import dataclasses
import sys

import numpy as np
import pandas as pd

from dane import baza
from model import symulacja
from model.sila import dopasuj_poisson
from sprawdzenie.dane_testowe import wczytaj

WARIANTY = (0.0, 0.10, 0.15, 0.20, 0.25)
SKALE = (1.0, 0.5, 0.0)        # rozrzut oceny drużyn mieszany do macierzy (jak `skala_niepewnosci`)
LINIE = (4.5, 5.5, 6.5)


def _typy(m: np.ndarray) -> dict:
    g, a = np.indices(m.shape)
    d = {"1": m[g > a].sum(), "X": m[g == a].sum(), "gosp_2+": m[g - a >= 2].sum(), "gosc_2+": m[a - g >= 2].sum()}
    d.update({f"powyzej{x}": m[g + a > x].sum() for x in LINIE})
    return d


def _fakt(g: int, a: int) -> dict:
    d = {"1": g > a, "X": g == a, "gosp_2+": g - a >= 2, "gosc_2+": a - g >= 2}
    d.update({f"powyzej{x}": g + a > x for x in LINIE})
    return d


def liga(nazwa: str, cfg: dict) -> pd.DataFrame:
    df = wczytaj(nazwa)
    if df.empty:
        return pd.DataFrame()
    par = baza.parametry_modelu(cfg, "hokej", nazwa)
    w_tescie = df["sezon"] >= cfg["ogolne"]["pierwszy_sezon"] + 1
    wiersze = []
    for dzien in sorted(df.loc[w_tescie, "data"].unique()):
        s = dopasuj_poisson(df, dzien, par["polowiczny_czas_dni"], par["k_prior"], dogrywki=True,
                            waga_strzalow=par.get("waga_strzalow", 0.0), poprawki=tuple(par.get("poprawki", ())),
                            kara_poprawek=par.get("kara_poprawek", 300.0), sciaganie_sumy=par.get("sciaganie_sumy", 1.0),
                            remis_bez_00=par.get("remis_bez_00", False),
                            remis_prior_n=par.get("remis_prior_n", 100.0), remis_prior_f=par.get("remis_prior_f", 1.0),
                            skala_niepewnosci=par.get("skala_niepewnosci", 1.0))
        stara_sk = None
        for w in df[(df["data"] == dzien) & w_tescie].itertuples():
            fakt = _fakt(int(w.reg_g), int(w.reg_a))
            p1 = dataclasses.replace(s.prognoza(w.gospodarz, w.gosc, bool(w.neutralny), b2b=float(w.b2b_r)), pusta_bramka=0.0)
            for sk, e in ((sk, e) for sk in SKALE for e in WARIANTY):
                p = dataclasses.replace(p1, sd_log_g=p1.sd_log_g * sk, sd_log_a=p1.sd_log_a * sk)
                if e == 0 or sk != stara_sk:
                    m0, stara_sk = symulacja.macierz_z_niepewnoscia(p), sk
                    g, a = np.indices(m0.shape)
                    jeden = float(m0[np.abs(g - a) == 1].sum())
                for wyr in (False, True):
                    if wyr and e == 0:
                        continue
                    if wyr:     # średnie goli niżej o tyle, ile dokłada ruch w macierzy
                        f = 1.0 - e * jeden / (p.lam_g + p.lam_a)
                        q = dataclasses.replace(p, lam_g=p.lam_g * f, lam_a=p.lam_a * f)
                        m = symulacja.pusta_bramka(symulacja.macierz_z_niepewnoscia(q), e)
                    else:
                        m = symulacja.pusta_bramka(m0, e)
                    for typ, szansa in _typy(m).items():
                        wiersze.append((nazwa, w.sezon, w.id, f"{e:.2f}{'w' if wyr else ''}/s{sk:g}", typ, float(szansa), int(fakt[typ])))
    return pd.DataFrame(wiersze, columns=["liga", "sezon", "id", "wariant", "typ", "p", "trafiony"])


def main(argv: list[str]) -> int:
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)   # najniższy priorytet
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja()
    pierwszy = cfg["ogolne"]["pierwszy_sezon"] + 1
    ligi = argv or [r[0] for r in baza.polacz().execute("SELECT DISTINCT liga FROM mecze WHERE dyscyplina='hokej' ORDER BY 1")]
    czesci = []
    for nazwa in ligi:
        czesci.append(liga(nazwa, cfg))
        print(f"{nazwa}: gotowe", flush=True)
    w = pd.concat([c for c in czesci if len(c)]).astype(dict(p=float, trafiony=int))
    w.to_csv(baza.KATALOG / "dane" / "pusta_bramka.csv", index=False)
    w["ll"] = -np.log(np.where(w.trafiony == 1, w.p, 1 - w.p).clip(1e-6))
    w["okres"] = np.where(w.sezon == pierwszy, "dobór", "ocena")
    baza_ll = w[w.wariant == "0.00/s1"].set_index(["id", "typ"]).ll
    w["zysk"] = baza_ll.reindex(pd.MultiIndex.from_frame(w[["id", "typ"]])).values - w.ll
    t = lambda x: x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if x.std() > 0 else 0.0
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    print(w.groupby(["typ", "wariant", "okres"]).agg(zapow=("p", "mean"), weszlo=("trafiony", "mean"),
                                                      zysk=("zysk", "mean"), t=("zysk", t)).round(4).to_string())
    razem = w.groupby(["wariant", "okres", "id"]).zysk.sum().reset_index()
    print(razem.groupby(["wariant", "okres"]).zysk.agg(n="size", zysk="mean", t=t).round(4).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
