"""Raport z testu kroczącego: kalibracja, błędy sumy i różnicy, zwycięzcy, porównanie z kursami."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

PRZEDZIALY = np.arange(0.0, 1.01, 0.1)


def kalibracja(t: pd.DataFrame) -> pd.DataFrame:
    kosz = pd.cut(t["p"], PRZEDZIALY, include_lowest=True, right=False,
                  labels=[f"{int(a * 100)}-{int(b * 100)}%" for a, b in zip(PRZEDZIALY, PRZEDZIALY[1:])])
    g = t.groupby(kosz, observed=True).agg(typow=("p", "size"), prognoza=("p", "mean"), weszlo=("trafiony", "mean"))
    g["roznica_pp"] = (g["weszlo"] - g["prognoza"]) * 100
    return g


def blad_kalibracji(t: pd.DataFrame) -> float:
    """Średnia ważona |weszło - prognoza| w przedziałach, w punktach procentowych."""
    k = kalibracja(t)
    return float((k["typow"] * k["roznica_pp"].abs()).sum() / k["typow"].sum())


def _tab(df: pd.DataFrame, formaty: dict | None = None) -> str:
    formaty = formaty or {}
    df = df.reset_index()
    wiersze = ["| " + " | ".join(str(c) for c in df.columns) + " |", "|" + "---|" * len(df.columns)]
    for r in df.itertuples(index=False):
        kom = []
        for c, v in zip(df.columns, r):
            if isinstance(v, (float, np.floating)):
                kom.append(format(v, formaty.get(c, ".2f")).replace(".", ","))
            else:
                kom.append(str(v))
        wiersze.append("| " + " | ".join(kom) + " |")
    return "\n".join(wiersze)


FMT_KAL = {"prognoza": ".1%", "weszlo": ".1%", "roznica_pp": "+.1f"}


def _kursy_1x2(m: pd.DataFrame) -> pd.DataFrame | None:
    """Model kontra kurs zamknięcia (średnia rynku, marża usunięta proporcjonalnie)."""
    wiersze = []
    for r in m.itertuples():
        if not isinstance(r.kursy, str):
            continue
        k = json.loads(r.kursy)
        kh, kd, ka = (k.get("AvgCH") or k.get("AvgH"), k.get("AvgCD") or k.get("AvgD"), k.get("AvgCA") or k.get("AvgA"))
        if not (kh and kd and ka):
            continue
        odw = np.array([1 / kh, 1 / kd, 1 / ka])
        rynek = odw / odw.sum()
        model = np.array([r.p1, r.px, r.p2])
        model = model / model.sum()
        wynik = 0 if r.real_g > r.real_a else (1 if r.real_g == r.real_a else 2)
        wiersze.append((r.liga, -np.log(model[wynik]), -np.log(rynek[wynik]),
                        int(np.argmax(model) == wynik), int(np.argmax(rynek) == wynik),
                        abs(model[0] - rynek[0]) * 100))
    if not wiersze:
        return None
    d = pd.DataFrame(wiersze, columns=["liga", "ll_model", "ll_rynek", "traf_model", "traf_rynek", "roznica_pp"])
    return d.groupby("liga").agg(meczow=("ll_model", "size"), logloss_model=("ll_model", "mean"),
                                 logloss_rynek=("ll_rynek", "mean"), trafnosc_model=("traf_model", "mean"),
                                 trafnosc_rynek=("traf_rynek", "mean"), sr_roznica_pp=("roznica_pp", "mean"))


def zbuduj_raport(t: pd.DataFrame, m: pd.DataFrame) -> str:
    cz = ["# Raport z testu na prawdziwych wynikach",
          "",
          "Każdy mecz liczony wyłącznie z meczów rozegranych przed jego dniem. Bez kursów, braków i składów:",
          "to test samego silnika (siła drużyn + symulacja).",
          f"Okres: {m['data'].min()} do {m['data'].max()}. Meczów: {len(m)}, typów: {len(t)}.", ""]
    m = m.copy()
    m["suma_blad"] = (m["prog_g"] + m["prog_a"]) - (m["real_g"] + m["real_a"])
    m["roznica_blad"] = (m["prog_g"] - m["prog_a"]) - (m["real_g"] - m["real_a"])
    hokej_kosz = m["dyscyplina"].isin(["hokej", "koszykowka"])
    fav = np.where(hokej_kosz, (m["p_zw1"] > 0.5) == (m["zw1"] == 1),
                   np.where(m[["p1", "px", "p2"]].to_numpy().argmax(axis=1) == 0, m["real_g"] > m["real_a"],
                            np.where(m[["p1", "px", "p2"]].to_numpy().argmax(axis=1) == 2, m["real_g"] < m["real_a"],
                                     m["real_g"] == m["real_a"])))
    m["traf"] = fav.astype(float)
    cz += ["## Ligi: skuteczność zwycięzców, błąd sumy i różnicy", "",
           "Piłka: najbardziej prawdopodobny wynik 1X2. Hokej i koszykówka: zwycięzca z dogrywką.",
           "Błąd = średni błąd bezwzględny (MAE); przesunięcie = prognoza minus wynik (0 = brak stałego błędu).", ""]
    g = m.groupby(["dyscyplina", "liga"]).agg(
        meczow=("traf", "size"), trafnosc=("traf", "mean"),
        blad_sumy=("suma_blad", lambda x: x.abs().mean()), przes_sumy=("suma_blad", "mean"),
        blad_roznicy=("roznica_blad", lambda x: x.abs().mean()), przes_roznicy=("roznica_blad", "mean"),
        remisy_prognoza=("px", "mean"), remisy_fakt=("remis_reg", "mean"))
    cz += [_tab(g, {"trafnosc": ".1%", "przes_sumy": "+.2f", "przes_roznicy": "+.2f",
                    "remisy_prognoza": ".1%", "remisy_fakt": ".1%"}), ""]
    cz += ["## Kalibracja: czy typy pokazane jako X% wchodzą w X%", ""]
    for dysc, td in t.groupby("dyscyplina"):
        cz += [f"### {dysc} (wszystkie rynki, błąd kalibracji {blad_kalibracji(td):.1f} pp)".replace(".", ","), "",
               _tab(kalibracja(td), FMT_KAL), ""]
        wg = td.groupby("grupa").apply(lambda x: pd.Series({
            "typow": len(x), "blad_kalibracji_pp": blad_kalibracji(x),
            "typy_80plus": int((x["p"] >= 0.8).sum()),
            "prognoza_80plus": x.loc[x["p"] >= 0.8, "p"].mean(),
            "weszlo_80plus": x.loc[x["p"] >= 0.8, "trafiony"].mean()}), include_groups=False)
        wg["typow"] = wg["typow"].astype(int)
        wg["typy_80plus"] = wg["typy_80plus"].astype(int)
        cz += ["Według rynku (ostatnie kolumny: typy z szansą 80% i więcej):", "",
               _tab(wg, {"blad_kalibracji_pp": ".1f", "prognoza_80plus": ".1%", "weszlo_80plus": ".1%"}), ""]
        wl = td.groupby(["liga", "sezon"]).apply(lambda x: pd.Series({
            "typow": len(x), "blad_kalibracji_pp": blad_kalibracji(x)}), include_groups=False)
        wl["typow"] = wl["typow"].astype(int)
        cz += ["Według ligi i sezonu:", "", _tab(wl, {"blad_kalibracji_pp": ".1f"}), ""]
    k = _kursy_1x2(m)
    if k is not None:
        cz += ["## Porównanie z kursami zamknięcia (piłka, 1X2)", "",
               "Logloss: mniej = lepiej. Rynek zna składy i kontuzje, model na tym etapie nie.", "",
               _tab(k, {"logloss_model": ".4f", "logloss_rynek": ".4f", "trafnosc_model": ".1%",
                        "trafnosc_rynek": ".1%", "sr_roznica_pp": ".1f"}), ""]
    return "\n".join(cz)
