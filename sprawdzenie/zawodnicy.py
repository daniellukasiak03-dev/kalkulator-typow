"""Sprawdzian rynków zawodników na historii: prognoza przed każdym meczem tylko z meczów wcześniejszych.

Uruchomienie:  python -m sprawdzenie.zawodnicy         (wynik: sprawdzenie/zawodnicy.md)
               python -m sprawdzenie.zawodnicy dobierz (dobór ustawień na sezonie 2024/25)
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from dane import baza
from model import zawodnicy as mz
from model.braki import Sklady
from sprawdzenie.dane_testowe import wczytaj

LINIE = {"pkt": (-6, -3, 0, 3, 6), "zb": (-2, -1, 0, 1, 2), "as": (-2, -1, 0, 1, 2), "3pt": (-1, 0, 1), "pza": (-8, -4, 0, 4, 8)}


def zbierz(liga: str, polowiczny: float = mz.POLOWICZNY, poprawki: bool = True) -> pd.DataFrame:
    """Jeden wiersz na występ zawodnika: oczekiwane wartości sprzed meczu, prawdziwe wyniki i okoliczności."""
    con = baza.polacz()
    df = wczytaj(liga, tylko_zasadniczy=False)
    boxy = {r[0]: json.loads(r[1]) for r in con.execute(
        "SELECT b.mecz_id, b.json FROM boxy b JOIN mecze m ON m.id=b.mecz_id WHERE m.liga=?", (liga,))}
    prog = {}
    plik = baza.KATALOG / "dane" / "prognozy_mecze.csv"
    if plik.exists():
        p = pd.read_csv(plik)
        prog = {r.id: (r.prog_g, r.prog_a) for r in p[p["liga"] == liga].itertuples()}
    zaw, rot = mz.Zawodnicy(polowiczny), Sklady(miara="punkty")
    punkty_druzyny: dict = {}
    wiersze = []
    for w in df.itertuples():
        box = boxy.get(w.id)
        if not box:
            continue
        for strona, dr, rywal, b2b in ((0, w.gospodarz, w.gosc, w.b2b_g), (1, w.gosc, w.gospodarz, w.b2b_a)):
            grali = {str(z["id"]): mz.staty_z_boxu(z) for z in box if z.get("druzyna") == dr and z.get("id") is not None}
            grali = {k: v for k, v in grali.items() if v}
            if len(grali) < 5:
                continue
            rotacja = rot.rotacja(dr, w.sezon) or {}
            hist = punkty_druzyny.setdefault((dr, w.sezon), [])
            for zid, st in grali.items():
                o = zaw.oczekiwane(zid, w.sezon)
                if o is None:
                    continue
                # w teście „nieobecni" to ci, którzy naprawdę nie zagrali; aplikacja zna tylko zgłoszone braki
                brak = mz.brak_kolegow(rotacja, zid, set(rotacja) - set(grali)) if rotacja else np.nan
                tempo = prog[w.id][strona] / np.mean(hist[-20:]) if w.id in prog and len(hist) >= 10 else np.nan
                po = mz.popraw(o, brak, tempo) if poprawki else o
                wiersze.append({"liga": liga, "sezon": w.sezon, "id": w.id, "zawodnik": zid, "dom": 1 - strona, "b2b": b2b,
                                "min_ocz": o["min"], "min": st["min"], "brak_kolegow": brak, "tempo_meczu": tempo,
                                **{f"sur_{k}": o[k] for k in mz.STATY},
                                **{f"ocz_{k}": po[k] for k in mz.STATY}, **{k: st[k] for k in mz.STATY}})
            hist.append(w.reg_g if strona == 0 else w.reg_a)
            zaw.dodaj_mecz(w.sezon, dr, grali)
            rot.dodaj(dr, w.sezon, {k: (v["min"], v["pkt"]) for k, v in grali.items()})
    return pd.DataFrame(wiersze)


def _logwiar(x: np.ndarray, mu: np.ndarray, r: float) -> float:
    from math import lgamma
    lg = np.vectorize(lgamma)
    return float((lg(x + r) - lg(r) - lg(x + 1) + r * np.log(r / (r + mu)) + x * np.log(mu / (r + mu))).mean())


def dobierz(liga: str = "NBA") -> None:
    print("Połowiczny czas (w meczach): błąd średniokwadratowy prognozy na sezonie 2024/25")
    for h in (4, 8, 12, 20, 40, 1000):
        d = zbierz(liga, h, poprawki=False)
        d = d[d["sezon"] == 2024]
        print(f"  {h:5}: " + "  ".join(f"{k} {np.sqrt(((d[k] - d['ocz_' + k]) ** 2).mean()):.3f}" for k in mz.STATY), f"(n={len(d)})")
    d = zbierz(liga, poprawki=False)
    d = d[d["sezon"] == 2024].dropna(subset=["brak_kolegow", "tempo_meczu"])
    print("Okoliczności liczone razem (wynik - oczekiwane = oczekiwane * (stała + b * brak/10 + t * (tempo - 1))):")
    for k in mz.STATY:
        o = d["ocz_" + k].to_numpy()
        X = np.column_stack([o, o * d["brak_kolegow"] / 10, o * (d["tempo_meczu"] - 1)])
        wsp = np.linalg.lstsq(X, (d[k] - o).to_numpy(), rcond=None)[0]
        d["ocz_" + k] = np.maximum(o + X @ wsp, 0.05)
        print(f"  {k}: {np.round(wsp, 4).tolist()}")
    print("Rozrzut po uwzględnieniu okoliczności: wariancja = c * oczekiwana^alfa, z 8 grup zawodników")
    for k in mz.STATY:
        mu, e2 = d["ocz_" + k], (d[k] - d["ocz_" + k]) ** 2
        g = pd.DataFrame({"mu": mu, "e2": e2}).groupby(pd.qcut(mu, 8, duplicates="drop"), observed=True).mean()
        alfa, lc = np.polyfit(np.log(g["mu"]), np.log(g["e2"]), 1)
        print(f"  {k}: c = {np.exp(lc):.3f}, alfa = {alfa:.3f}")
    print("Okoliczności: nachylenie (wynik / oczekiwane - 1) dla punktów, sezon 2024/25")
    y = (d["pkt"] / d["ocz_pkt"] - 1).to_numpy()
    for nazwa, x in (("dom", d["dom"]), ("dzień po dniu", d["b2b"]), ("brak kolegów (na 10 pkt)", d["brak_kolegow"] / 10),
                     ("prognoza punktów drużyny / jej średnia - 1", d["tempo_meczu"] - 1)):
        ok = x.notna().to_numpy()
        xx = x.to_numpy(dtype=float)[ok] - x[ok].mean()
        b = (xx * y[ok]).sum() / (xx ** 2).sum()
        e = y[ok] - y[ok].mean() - b * xx
        print(f"  {nazwa}: {b:+.4f} ± {np.sqrt((e ** 2).sum() / (len(xx) - 2) / (xx ** 2).sum()):.4f} (n={ok.sum()})")


def typy(d: pd.DataFrame) -> pd.DataFrame:
    """Typy „powyżej / poniżej" wokół oczekiwanej wartości: szansa modelu i czy weszły."""
    w = []
    for r in d.to_dict("records"):
        for k, przes in LINIE.items():
            mu = r["ocz_" + k]
            for dl in przes:
                linia = np.floor(mu) + 0.5 + dl
                if linia < 0.5:
                    continue
                s = mz.szansa(mu, k, linia)
                x = r[k]
                w.append((r["sezon"], r["id"], k, "powyżej", s["powyzej"], int(x > linia)))
                w.append((r["sezon"], r["id"], k, "poniżej", s["ponizej"], int(x < linia)))
    return pd.DataFrame(w, columns=["sezon", "id", "stat", "strona", "p", "trafiony"])


def main(argv: list[str]) -> None:
    from sprawdzenie.raport import _tab, blad_kalibracji, kalibracja
    sys.stdout.reconfigure(encoding="utf-8")
    if argv[:1] == ["dobierz"]:
        return dobierz()
    d = zbierz("NBA")
    t = typy(d)
    pozniej, decyzja = t[t["sezon"] > 2024], t[t["sezon"] == 2024]
    dd0 = d[d["sezon"] > 2024]
    tekst = ["# Rynki zawodników NBA: sprawdzian na historii", "",
             "Prognoza przed każdym meczem tylko z wcześniejszych meczów sezonu. Liczą się zawodnicy, którzy ZAGRALI "
             f"(co najmniej {mz.MIN_MECZOW} meczów w sezonie i średnio {mz.MIN_MINUT:g} minut): szansa jest warunkowa, "
             "zakłada występ w zwykłym wymiarze. Ustawienia dobrane na sezonie 2024/25, ocena na późniejszych.", "",
             f"Występów zawodników: {len(d)} (sezon decyzji {int((d['sezon'] == 2024).sum())}, późniejsze {int((d['sezon'] > 2024).sum())}).", "",
             "## Błąd kalibracji według statystyki (pp)", ""]
    w = [{"Statystyka": mz.STATY[k], "Typów (późniejsze)": int((pozniej["stat"] == k).sum()),
          "Błąd (sezon decyzji)": blad_kalibracji(decyzja[decyzja["stat"] == k]),
          "Błąd (późniejsze)": blad_kalibracji(pozniej[pozniej["stat"] == k]),
          "Średni błąd bez okoliczności": float((dd0[k] - dd0["sur_" + k]).abs().mean()),
          "Średni błąd z okolicznościami": float((dd0[k] - dd0["ocz_" + k]).abs().mean())} for k in mz.STATY]
    tekst += [_tab(pd.DataFrame(w).set_index("Statystyka")), "", "## Kalibracja, późniejsze sezony, wszystkie statystyki", "",
              _tab(kalibracja(pozniej), {"prognoza": ".3f", "weszlo": ".3f", "roznica_pp": "+.1f"}), "",
              "## Gdy minuty odbiegają od zwykłych (późniejsze sezony, punkty)", "",
              "To pokazuje, ile szansa jest warta, gdy zawodnik gra krócej lub dłużej niż zwykle (kontuzja w meczu, "
              "faule, wysokie prowadzenie). Tego przed meczem nie wiadomo.", ""]
    dd = d[d["sezon"] > 2024]
    grupy = pd.cut(dd["min"] - dd["min_ocz"], [-99, -8, -3, 3, 8, 99], labels=["8+ minut mniej", "3-8 mniej", "jak zwykle (±3)", "3-8 więcej", "8+ więcej"])
    g = dd.assign(roznica=dd["pkt"] - dd["ocz_pkt"]).groupby(grupy, observed=True)["roznica"].agg(["size", "mean"])
    g.columns = ["Występów", "Punkty ponad oczekiwane"]
    tekst += [_tab(g), ""]
    (baza.KATALOG / "sprawdzenie" / "zawodnicy.md").write_text("\n".join(tekst), encoding="utf-8")
    print("\n".join(tekst))


if __name__ == "__main__":
    main(sys.argv[1:])
