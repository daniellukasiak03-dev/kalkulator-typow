"""Sprawdzian: ile tracimy, gdy liga startuje z TABELI (u siebie / na wyjeździe) zamiast z listy meczów.

Na ligach, które mamy w całości, udajemy ligę niszową: w wybranym dniu sezonu budujemy tabelę z meczów tego
sezonu, zapominamy o wszystkim innym i prognozujemy resztę sezonu, dopisując kolejne wyniki tak, jak robiłby to
użytkownik. Porównanie: ten sam model z pełną historią meczów (tak liczy aplikacja w dużych ligach).

    python -m sprawdzenie.tabela_start            (wynik w sprawdzenie/tabela_start.md)
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from dane import baza
from model.sila import dopasuj_poisson
from model.symulacja import macierz_z_niepewnoscia
from sprawdzenie.dane_testowe import wczytaj

KOLUMNY = ["m_dom", "gz_dom", "gs_dom", "m_wyj", "gz_wyj", "gs_wyj"]


def tabela_z_meczow(m: pd.DataFrame) -> pd.DataFrame:
    """Tabela u siebie / na wyjeździe z listy meczów (to, co użytkownik przepisałby ze strony ligi)."""
    dom = m.groupby("gospodarz").agg(m_dom=("id", "size"), gz_dom=("reg_g", "sum"), gs_dom=("reg_a", "sum"))
    wyj = m.groupby("gosc").agg(m_wyj=("id", "size"), gz_wyj=("reg_a", "sum"), gs_wyj=("reg_g", "sum"))
    t = dom.join(wyj, how="outer").fillna(0).rename_axis("druzyna").reset_index()
    return t[["druzyna"] + KOLUMNY]


def _szanse(p) -> dict:
    mac = macierz_z_niepewnoscia(p)
    i, j = np.indices(mac.shape)
    return {"1": float(mac[i > j].sum()), "X": float(mac[i == j].sum()), "2": float(mac[i < j].sum()),
            "pow25": float(mac[i + j >= 3].sum()), "obie": float(mac[(i >= 1) & (j >= 1)].sum()),
            "suma": float((mac * (i + j)).sum())}


def sprawdz_lige(liga: str, sezon: int, udzial: float, par: dict) -> list[dict]:
    df = wczytaj(liga)
    s = df[df["sezon"] == sezon]
    if len(s) < 200:
        return []
    dni = sorted(s["data"].unique())
    stan = dni[int(len(dni) * udzial)]                 # dzień, z którego jest tabela
    tab = tabela_z_meczow(s[s["data"] <= stan])
    tylko_sezon = s[["id", "data", "gospodarz", "gosc", "reg_g", "reg_a", "pkt_g", "pkt_a", "zakonczenie"]]
    wiersze = []
    for dzien in [d for d in dni if d > stan]:
        modele = {
            "pelna": dopasuj_poisson(df, dzien, par["polowiczny_czas_dni"], par["k_prior"],
                                     waga_strzalow=par.get("waga_strzalow", 0.0)),
            "tabela": dopasuj_poisson(tylko_sezon, dzien, par["polowiczny_czas_dni"], par["k_prior"],
                                      start=tab, start_dzien=stan),
            "srednia": None,
        }
        for r in s[s["data"] == dzien].itertuples():
            for nazwa, sila in modele.items():
                if sila is None:      # punkt odniesienia: każda drużyna to średnia ligi z tabeli
                    sila = modele["tabela"]
                    p = sila.prognoza("?", "??")
                else:
                    p = sila.prognoza(r.gospodarz, r.gosc)
                sz = _szanse(p)
                wynik = "1" if r.reg_g > r.reg_a else "X" if r.reg_g == r.reg_a else "2"
                wiersze.append(dict(liga=liga, sezon=sezon, udzial=udzial, model=nazwa, logloss=-np.log(max(sz[wynik], 1e-9)),
                                    faworyt=max("1X2", key=lambda k: sz[k]) == wynik,
                                    p_pow=sz["pow25"], pow=float(r.reg_g + r.reg_a >= 3),
                                    p_obie=sz["obie"], obie=float(r.reg_g >= 1 and r.reg_a >= 1),
                                    p_1=sz["1"], jeden=float(wynik == "1"), p_x=sz["X"], iks=float(wynik == "X"),
                                    p_2=sz["2"], dwa=float(wynik == "2"),
                                    blad_sumy=abs(sz["suma"] - (r.reg_g + r.reg_a))))
    return wiersze


def blad_kalibracji(p: np.ndarray, y: np.ndarray) -> float:
    kosze = np.minimum((p * 10).astype(int), 9)
    return float(sum(abs(y[kosze == k].mean() - p[kosze == k].mean()) * (kosze == k).sum() for k in set(kosze)) / len(p) * 100)


def podsumuj(w: pd.DataFrame) -> pd.DataFrame:
    def jedno(g):
        p = np.concatenate([g.p_1, g.p_x, g.p_2, g.p_pow, 1 - g.p_pow, g.p_obie, 1 - g.p_obie])
        y = np.concatenate([g.jeden, g.iks, g.dwa, g["pow"], 1 - g["pow"], g.obie, 1 - g.obie])
        return pd.Series({"meczow": len(g), "logloss_1x2": g.logloss.mean(), "trafnosc_faworyta": g.faworyt.mean() * 100,
                          "blad_kalibracji_pp": blad_kalibracji(p, y), "sredni_blad_sumy": g.blad_sumy.mean()})
    return w.groupby(["udzial", "model"]).apply(jedno, include_groups=False).reset_index()


def main(argv: list[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja()
    ligi = argv or list(cfg["pilka"]["ligi"].values())
    wiersze = []
    for liga in ligi:
        par = baza.parametry_modelu(cfg, "pilka", liga)
        for sezon in (2024, 2025):
            for udzial in (0.25, 0.5):
                wiersze += sprawdz_lige(liga, sezon, udzial, par)
        print(f"{liga}: gotowe", flush=True)
    w = pd.DataFrame(wiersze)
    w.to_csv(baza.KATALOG / "dane" / "tabela_start.csv", index=False)
    t = podsumuj(w)
    nazwy = {"pelna": "pełna historia meczów (jak w dużych ligach)", "tabela": "sama tabela + późniejsze wyniki",
             "srednia": "bez wiedzy o drużynach (średnia ligi)"}
    linie = ["# Liga z tabeli zamiast z listy meczów", "",
             "Sezony 2024/25 i 2025/26, ligi z pełnymi danymi. Tabela z dnia po 1/4 albo po 1/2 sezonu, prognozowana reszta sezonu.",
             "Błąd kalibracji liczony razem dla 1, X, 2, powyżej / poniżej 2,5 gola i „obie strzelą” (tak / nie).", "",
             "| Tabela z | Model | Meczów | Logloss 1X2 | Trafność faworyta | Błąd kalibracji | Średni błąd sumy goli |", "|---|---|---|---|---|---|---|"]
    for r in t.itertuples():
        linie.append(f"| {'1/4' if r.udzial == 0.25 else '1/2'} sezonu | {nazwy[r.model]} | {int(r.meczow)} | {r.logloss_1x2:.4f} | "
                     f"{r.trafnosc_faworyta:.1f}% | {r.blad_kalibracji_pp:.1f} pp | {r.sredni_blad_sumy:.3f} |".replace(".", ","))
    tekst = "\n".join(linie) + "\n"
    (baza.KATALOG / "sprawdzenie" / "tabela_start.md").write_text(tekst, encoding="utf-8")
    print(tekst)


if __name__ == "__main__":
    main(sys.argv[1:])
