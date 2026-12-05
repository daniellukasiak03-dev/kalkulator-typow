"""Wynik modelu w wybranym okresie na tle wcześniejszych: czy ostatni miesiąc odstaje, czy to zwykły rozrzut.

    python -m sprawdzenie.okres NBA NHL                    (ostatnie 30 dni z danych testu kroczącego)
    python -m sprawdzenie.okres NBA NHL --od 2026-11-05 --do 2026-12-05
    python -m sprawdzenie.okres pilka --od 2026-11-05 --do 2026-12-05     (wszystkie ligi piłkarskie razem; wynik: okres_pilka.md)

Czyta dane/prognozy_mecze.csv i dane/prognozy_typy.csv, czyli wynik `python -m sprawdzenie.test_kroczacy`
(każdy mecz policzony wyłącznie z meczów sprzed jego dnia). Najpierw uruchom tamten test dla tych lig.
Wynik: sprawdzenie/okres.md.

Odchylenie „z" mówi, o ile błędów standardowych wynik okresu różni się od tego, co zapowiadał model:
dla typów (weszło - prognoza) / sqrt(suma p(1-p)) / liczba; dla sumy i różnicy średni błąd / (odchylenie / sqrt(n)).
Typy z jednego meczu nie są niezależne, więc „z" dla grup typów jest zawyżone; próg uwagi to |z| >= 2,5.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

from dane import baza
from sprawdzenie.raport import _tab

PROG = 2.5


def _mecze(m: pd.DataFrame) -> dict:
    """Miary na meczach: zwycięzca, suma, różnica."""
    p = m["p_zw1"].clip(1e-6, 1 - 1e-6)
    faw = np.where(p >= 0.5, p, 1 - p)
    traf = np.where(p >= 0.5, m["zw1"], 1 - m["zw1"])
    bs = (m["prog_g"] + m["prog_a"]) - (m["real_g"] + m["real_a"])
    br = (m["prog_g"] - m["prog_a"]) - (m["real_g"] - m["real_a"])
    n = len(m)
    return {"mecze": n,
            "faworyt wygrał": traf.mean(), "model zapowiadał": faw.mean(),
            "z zwycięzcy": (traf.sum() - faw.sum()) / np.sqrt((faw * (1 - faw)).sum()),
            "strata log.": float(-(m["zw1"] * np.log(p) + (1 - m["zw1"]) * np.log(1 - p)).mean()),
            "suma: prognoza - wynik": bs.mean(), "z sumy": bs.mean() / (bs.std(ddof=1) / np.sqrt(n)),
            "suma: błąd bezwzgl.": bs.abs().mean(),
            "różnica: prognoza - wynik": br.mean(), "z różnicy": br.mean() / (br.std(ddof=1) / np.sqrt(n)),
            "różnica: błąd bezwzgl.": br.abs().mean()}


def _grupy(t: pd.DataFrame) -> pd.DataFrame:
    """Kalibracja według grup typów: ile miało wejść, ile weszło. Tylko typy, którym model dawał co najmniej 50%
    (obie strony tego samego zakładu razem zawsze dają 50% i nic nie pokazują)."""
    g = t[t["p"] >= 0.5].groupby("grupa").agg(typow=("p", "size"), prognoza=("p", "mean"), weszlo=("trafiony", "mean"),
                               war=("p", lambda p: float((p * (1 - p)).sum())))
    g["roznica_pp"] = (g["weszlo"] - g["prognoza"]) * 100
    g["z"] = (g["weszlo"] - g["prognoza"]) * g["typow"] / np.sqrt(g["war"])
    return g.drop(columns="war")


def _pewnosc(t: pd.DataFrame) -> pd.DataFrame:
    """Kalibracja według pewności typu (wszystkie grupy razem)."""
    kosze = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0001]
    t = t[t["p"] >= 0.5]
    kosz = pd.cut(t["p"], kosze, right=False, labels=[f"{int(a * 100)}-{min(int(b * 100), 100)}%" for a, b in zip(kosze, kosze[1:])])
    g = t.groupby(kosz, observed=True).agg(typow=("p", "size"), prognoza=("p", "mean"), weszlo=("trafiony", "mean"),
                                           war=("p", lambda p: float((p * (1 - p)).sum())))
    g["roznica_pp"] = (g["weszlo"] - g["prognoza"]) * 100
    g["z"] = (g["weszlo"] - g["prognoza"]) * g["typow"] / np.sqrt(g["war"])
    g.index.name = "szansa wg modelu"
    return g.drop(columns="war")


def _najwieksze(m: pd.DataFrame, ile: int = 8) -> pd.DataFrame:
    m = m.copy()
    m["mecz"] = m["gospodarz"] + " – " + m["gosc"]
    m["wynik"] = m["real_g"].astype(int).astype(str) + ":" + m["real_a"].astype(int).astype(str)
    m["prognoza"] = m["prog_g"].round(1).astype(str) + ":" + m["prog_a"].round(1).astype(str)
    m["szansa zwycięzcy"] = np.where(m["zw1"] == 1, m["p_zw1"], 1 - m["p_zw1"])
    return m.sort_values("szansa zwycięzcy").head(ile)[["data", "mecz", "prognoza", "wynik", "szansa zwycięzcy"]].set_index("data")


def raport_ligi(liga: str, m: pd.DataFrame, t: pd.DataFrame, od: str, do: str) -> str:
    m, t = m[m["liga"] == liga], t[t["liga"] == liga]
    if m.empty:
        return f"## {liga}\n\nBrak tej ligi w danych testu kroczącego.\n"
    w = (m["data"] >= od) & (m["data"] <= do)
    sezon = int(m.loc[w, "sezon"].max()) if w.any() else int(m["sezon"].max())
    okresy = {f"okres {od} – {do}": w,
              "ten sezon wcześniej": (m["sezon"] == sezon) & (m["data"] < od),
              "poprzedni sezon": m["sezon"] == sezon - 1,
              "poprzedni sezon, te same dni": (m["data"] >= f"{int(od[:4]) - 1}{od[4:]}") & (m["data"] <= f"{int(do[:4]) - 1}{do[4:]}")}
    kol = pd.DataFrame({k: _mecze(m[v]) for k, v in okresy.items() if v.sum() >= 5}).T
    kol["mecze"] = kol["mecze"].astype(int)
    fmt = {"faworyt wygrał": ".1%", "model zapowiadał": ".1%", "z zwycięzcy": "+.2f", "strata log.": ".4f",
           "suma: prognoza - wynik": "+.2f", "z sumy": "+.2f", "różnica: prognoza - wynik": "+.2f", "z różnicy": "+.2f"}
    linie = [f"## {liga}", "", "### Mecze: zwycięzca, suma, różnica", "",
             _tab(kol[["mecze", "faworyt wygrał", "model zapowiadał", "z zwycięzcy", "strata log."]], fmt), "",
             _tab(kol[["suma: prognoza - wynik", "z sumy", "suma: błąd bezwzgl.", "różnica: prognoza - wynik", "z różnicy",
                       "różnica: błąd bezwzgl."]], fmt), ""]
    if not w.any():
        return "\n".join(linie + ["W tym okresie nie ma meczów.", ""])
    tw = t[(t["data"] >= od) & (t["data"] <= do)]
    fk = {"prognoza": ".1%", "weszlo": ".1%", "roznica_pp": "+.1f", "z": "+.2f"}
    linie += [f"### Typy z szansą co najmniej 50% w okresie, według grup (uwaga przy |z| >= {PROG:.1f}".replace(".", ",") + ")", "", _tab(_grupy(tw), fk), "",
              "### Te same typy według pewności", "", _tab(_pewnosc(tw), fk), ""]
    for nazwa in ("popr_b2b", "popr_forma", "popr_braki"):
        if nazwa in m and m.loc[w, nazwa].abs().sum() > 0:
            x = m[w & (m[nazwa].abs() > 0)]
            # czy poprawka pomogła: błąd różnicy z poprawką i bez niej na meczach, w których działała
            z = (x["prog_g"] - x["prog_a"]) - (x["real_g"] - x["real_a"])
            bez = z - x[nazwa]
            linie.append(f"- poprawka `{nazwa[5:]}`: {len(x)} meczów, średnia wielkość {x[nazwa].abs().mean():.2f}; "
                         f"błąd różnicy z poprawką {z.abs().mean():.2f}, bez niej {bez.abs().mean():.2f}".replace(".", ","))
    linie += ["", "### Największe niespodzianki okresu (zwycięzca, któremu model dawał najmniej)", "",
              _tab(_najwieksze(m[w]), {"szansa zwycięzcy": ".1%"}), ""]
    return "\n".join(linie)


def _pilka_mecze(m: pd.DataFrame) -> dict:
    """Miary 1X2 i goli dla piłki. „Typ modelu" to najbardziej prawdopodobny z trzech wyników."""
    P = m[["p1", "px", "p2"]].to_numpy(dtype=float)
    P = P / P.sum(axis=1, keepdims=True)
    wynik = np.where(m["real_g"] > m["real_a"], 0, np.where(m["real_g"] == m["real_a"], 1, 2))
    n = len(m)
    naj = P.max(axis=1)
    traf = (P.argmax(axis=1) == wynik).astype(float)
    bs = (m["prog_g"] + m["prog_a"]) - (m["real_g"] + m["real_a"])
    br = (m["prog_g"] - m["prog_a"]) - (m["real_g"] - m["real_a"])
    w = {"mecze": n, "typ modelu wszedł": traf.mean(), "model zapowiadał": naj.mean(),
         "z typu": (traf.sum() - naj.sum()) / np.sqrt((naj * (1 - naj)).sum()),
         "strata log. 1X2": float(-np.log(np.clip(P[np.arange(n), wynik], 1e-9, 1)).mean())}
    for i, nazwa in enumerate(("1", "X", "2")):
        p = P[:, i]
        w[f"{nazwa}: zapowiadane"], w[f"{nazwa}: było"] = p.mean(), (wynik == i).mean()
        w[f"z {nazwa}"] = ((wynik == i).sum() - p.sum()) / np.sqrt((p * (1 - p)).sum())
    w.update({"gole: prognoza - wynik": bs.mean(), "z goli": bs.mean() / (bs.std(ddof=1) / np.sqrt(n)), "gole: błąd bezwzgl.": bs.abs().mean(),
              "różnica: prognoza - wynik": br.mean(), "z różnicy": br.mean() / (br.std(ddof=1) / np.sqrt(n))})
    return w


def _kody(t: pd.DataFrame, kody: tuple) -> pd.DataFrame:
    """Kalibracja wybranych typów: średnia szansa wg modelu i częstość wejścia."""
    g = t[t["kod"].isin(kody)].groupby("kod").agg(typow=("p", "size"), prognoza=("p", "mean"), weszlo=("trafiony", "mean"),
                                                  war=("p", lambda p: float((p * (1 - p)).sum())))
    g["roznica_pp"] = (g["weszlo"] - g["prognoza"]) * 100
    g["z"] = (g["weszlo"] - g["prognoza"]) * g["typow"] / np.sqrt(g["war"])
    return g.drop(columns="war").reindex([k for k in kody if k in g.index])


KODY_PILKI = ("reg:1", "reg:X", "reg:2", "reg:suma>1.5", "reg:suma>2.5", "reg:suma>3.5", "reg:obie_tak", "reg:hcp1(-1.5)", "reg:hcp2(-1.5)",
              "reg:suma1>1.5", "reg:suma2>1.5", "1p:suma>0.5", "1p:suma>1.5", "2p:suma>1.5", "1p:1", "1p:X", "1p:2", "2p:1", "2p:X", "2p:2")


def raport_pilki(m: pd.DataFrame, t: pd.DataFrame, od: str, do: str) -> str:
    from sprawdzenie.raport import _kursy_1x2
    w = (m["data"] >= od) & (m["data"] <= do)
    rok = lambda d, ile: f"{int(d[:4]) - ile}{d[4:]}"
    okresy = {f"okres {od} – {do}": w,
              "90 dni przed okresem": (m["data"] < od) & (m["data"] >= str(date.fromisoformat(od) - timedelta(days=90))),
              "rok przed okresem": (m["data"] < od) & (m["data"] >= rok(od, 1)),
              "te same dni rok wcześniej": (m["data"] >= rok(od, 1)) & (m["data"] <= rok(do, 1))}
    kol = pd.DataFrame({k: _pilka_mecze(m[v]) for k, v in okresy.items() if v.sum() >= 20}).T
    kol["mecze"] = kol["mecze"].astype(int)
    proc = {c: ".1%" for c in kol.columns if "zapowiad" in c or "było" in c or "wszedł" in c}
    fmt = {**proc, **{c: "+.2f" for c in kol.columns if c.startswith("z ") or "prognoza - wynik" in c}, "strata log. 1X2": ".4f"}
    linie = [f"## Piłka nożna: {m['liga'].nunique()} lig razem", "", "### 1X2", "",
             _tab(kol[["mecze", "typ modelu wszedł", "model zapowiadał", "z typu", "strata log. 1X2"]], fmt), "",
             _tab(kol[["1: zapowiadane", "1: było", "z 1", "X: zapowiadane", "X: było", "z X", "2: zapowiadane", "2: było", "z 2"]], fmt), "",
             "### Gole", "", _tab(kol[["gole: prognoza - wynik", "z goli", "gole: błąd bezwzgl.", "różnica: prognoza - wynik", "z różnicy"]], fmt), ""]
    tw = t[(t["data"] >= od) & (t["data"] <= do)]
    fk = {"prognoza": ".1%", "weszlo": ".1%", "roznica_pp": "+.1f", "z": "+.2f"}
    linie += ["### Wybrane typy w okresie: szansa według modelu i ile weszło", "", _tab(_kody(tw, KODY_PILKI), fk), "",
              "### Te same typy w roku przed okresem (tło)", "", _tab(_kody(t[(t["data"] < od) & (t["data"] >= rok(od, 1))], KODY_PILKI), fk), "",
              "### Typy z szansą co najmniej 50% w okresie, według grup", "", _tab(_grupy(tw), fk), "",
              "### Te same typy według pewności", "", _tab(_pewnosc(tw), fk), ""]
    linie += ["### Model kontra kursy zamknięcia (1X2, marża usunięta)", ""]
    for nazwa, maska in list(okresy.items())[:3]:
        k = _kursy_1x2(m[maska])
        if k is not None:
            n = k["meczow"].sum()
            sr = lambda c: float((k[c] * k["meczow"]).sum() / n)
            linie.append(f"- {nazwa}: {n} meczów z kursami; strata log. modelu {sr('logloss_model'):.4f}, rynku {sr('logloss_rynek'):.4f}; "
                         f"trafność modelu {sr('trafnosc_model'):.1%}, rynku {sr('trafnosc_rynek'):.1%}".replace(".", ","))
    linie += ["", "### Ligi w okresie (uwaga przy |z| >= 2,5)", ""]
    ligi = pd.DataFrame({l: _pilka_mecze(g) for l, g in m[w].groupby("liga") if len(g) >= 15}).T
    ligi["mecze"] = ligi["mecze"].astype(int)
    ligi["uwaga"] = np.where(ligi[["z typu", "z 1", "z X", "z 2", "z goli", "z różnicy"]].abs().max(axis=1) >= PROG, "tak", "")
    linie += [_tab(ligi.sort_values("z goli")[["mecze", "typ modelu wszedł", "model zapowiadał", "z typu", "strata log. 1X2", "z 1", "z X", "z 2",
                                                "gole: prognoza - wynik", "z goli", "z różnicy", "uwaga"]], fmt), ""]
    return "\n".join(linie)


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    arg = {a: argv[i + 1] for i, a in enumerate(argv[:-1]) if a.startswith("--")}
    ligi = [a for i, a in enumerate(argv) if not a.startswith("--") and (i == 0 or not argv[i - 1].startswith("--"))]
    m = pd.read_csv(baza.KATALOG / "dane" / "prognozy_mecze.csv", low_memory=False)
    ligi = ligi or ["NBA", "NHL"]
    pilka = ligi == ["pilka"]
    m = m[(m["dyscyplina"] == "pilka") if pilka else m["liga"].isin(ligi)]
    wybor = (lambda c: c["dyscyplina"] == "pilka") if pilka else (lambda c: c["liga"].isin(ligi))
    t = pd.concat(c[wybor(c)] for c in pd.read_csv(baza.KATALOG / "dane" / "prognozy_typy.csv", chunksize=500_000))
    do = arg.get("--do") or str(m["data"].max())
    od = arg.get("--od") or str(date.fromisoformat(do) - timedelta(days=30))
    tekst = "\n".join([f"# Model w okresie {od} – {do} na tle wcześniejszych", "",
                       "Każdy mecz policzony wyłącznie z meczów sprzed jego dnia (test kroczący). „z\" to odchylenie w błędach "
                       f"standardowych; uwagi wymaga |z| >= {PROG:.1f}. Typy z jednego meczu są zależne, więc „z\" grup typów jest zawyżone.".replace("2.5", "2,5"),
                       "", *([raport_pilki(m, t, od, do)] if pilka else [raport_ligi(l, m, t, od, do) for l in ligi])])
    (baza.KATALOG / "sprawdzenie" / ("okres_pilka.md" if pilka else "okres.md")).write_text(tekst + "\n", encoding="utf-8", newline="\n")
    print(tekst)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
