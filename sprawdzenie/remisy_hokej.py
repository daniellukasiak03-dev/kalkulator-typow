"""Remisy po 60 minutach w hokeju: do czego i jak mocno ściągać mnożnik remisów (`remis_prior_n`, `remis_prior_f`).

    python -m sprawdzenie.remisy_hokej NHL AHL ...        (bez nazw: wszystkie ligi hokejowe)

Siła drużyn liczona raz na dzień (jeden proces, najniższy priorytet); surowy mnożnik z danych i liczba meczów są
przechwytywane, a dla każdego wariantu szansa remisu czytana wprost z macierzy wyników (bez losowania).
Miara: strata logarytmiczna typu „remis po 60 minutach" mecz po meczu; t = średni zysk / (odchylenie / sqrt(n)),
dodatnie = wariant lepszy od obecnego (100 meczów, do 1,0). Dobór na 2024/25, ocena na późniejszych sezonach.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from dane import baza
from model import sila as modul_sily
from model import symulacja
from sprawdzenie.dane_testowe import wczytaj

WARIANTY = ((100.0, 1.0), (30.0, 1.0), (100.0, 1.1), (100.0, 1.2), (100.0, 1.3), (300.0, 1.1), (300.0, 1.2), (300.0, 1.3), (300.0, 1.4), (300.0, 1.5), (600.0, 1.3), (600.0, 1.4), (1000.0, 1.3))
_surowy = {}
_oryginal = modul_sily._mnoznik_remisow


def _podsluch(p, remis, w, prior=100.0, p00=0.0, prior_f=1.0):
    _surowy["n"] = float(np.sum(w))
    _surowy["f"] = _oryginal(p, remis, w, prior=0.0, p00=p00, prior_f=prior_f) if _surowy["n"] > 0 else 1.0
    return _oryginal(p, remis, w, prior=prior, p00=p00, prior_f=prior_f)


def liga(nazwa: str, cfg: dict) -> pd.DataFrame:
    df = wczytaj(nazwa)
    if df.empty:
        return pd.DataFrame()
    par = baza.parametry_modelu(cfg, "hokej", nazwa)
    w_tescie = df["sezon"] >= cfg["ogolne"]["pierwszy_sezon"] + 1
    wiersze = []
    for dzien in sorted(df.loc[w_tescie, "data"].unique()):
        _surowy.clear()
        s = modul_sily.dopasuj_poisson(df, dzien, par["polowiczny_czas_dni"], par["k_prior"], dogrywki=True,
                                       waga_strzalow=par.get("waga_strzalow", 0.0), poprawki=tuple(par.get("poprawki", ())),
                                       kara_poprawek=par.get("kara_poprawek", 300.0),
                                       sciaganie_sumy=par.get("sciaganie_sumy", 1.0),
                                       remis_bez_00=par.get("remis_bez_00", False),
                                       skala_niepewnosci=par.get("skala_niepewnosci", 1.0))
        n, f = _surowy.pop("n", 0.0), _surowy.pop("f", 1.0)   # brak = dopasowanie bez meczów (początek danych)
        for w in df[(df["data"] == dzien) & w_tescie].itertuples():
            for pn, pf in WARIANTY:
                s.mnoznik_remisow = (n * f + pn * pf) / (n + pn)
                m = symulacja.macierz_z_niepewnoscia(s.prognoza(w.gospodarz, w.gosc, bool(w.neutralny), b2b=float(w.b2b_r)))
                wiersze.append((nazwa, w.sezon, w.id, f"n={pn:g} f={pf:g}", float(np.trace(m)), int(w.reg_g == w.reg_a)))
    return pd.DataFrame(wiersze, columns=["liga", "sezon", "id", "wariant", "px", "remis"])


def main(argv: list[str]) -> int:
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x40)   # najniższy priorytet
    sys.stdout.reconfigure(encoding="utf-8")
    modul_sily._mnoznik_remisow = _podsluch
    cfg = baza.konfiguracja()
    pierwszy = cfg["ogolne"]["pierwszy_sezon"] + 1
    ligi = argv or [r[0] for r in baza.polacz().execute("SELECT DISTINCT liga FROM mecze WHERE dyscyplina='hokej' ORDER BY 1")]
    czesci = []
    for nazwa in ligi:
        czesci.append(liga(nazwa, cfg))
        print(f"{nazwa}: {len(czesci[-1]) // len(WARIANTY)} meczów", flush=True)
    w = pd.concat(czesci)
    w.to_csv(baza.KATALOG / "dane" / "remisy_hokej.csv", index=False)
    p = w.px.clip(0.01, 0.99)
    w["ll"] = -np.log(np.where(w.remis == 1, p, 1 - p))
    w["okres"] = np.where(w.sezon == pierwszy, "dobór", "ocena")
    w["zysk"] = w[w.wariant == "n=100 f=1"].set_index("id").ll.reindex(w.id).values - w.ll
    t = lambda x: x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if x.std() > 0 else 0.0
    pd.set_option("display.width", 250)
    print(w.groupby(["wariant", "okres"]).agg(meczow=("px", "size"), prognoza=("px", "mean"), fakt=("remis", "mean"),
                                              zysk=("zysk", "mean"), t=("zysk", t)).round(4).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
