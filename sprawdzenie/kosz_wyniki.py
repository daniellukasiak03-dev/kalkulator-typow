"""Sprawdzian: ile koszykówka traci, gdy liga ma same wyniki (bez statystyk meczowych, potem także bez kwart).

    python -m sprawdzenie.kosz_wyniki            (NBA i Euroliga; wynik w sprawdzenie/kosz_wyniki.md)

Te same mecze liczone trzy razy testem kroczącym: z pełnymi statystykami (posiadania, trójki, wolne), z samych
wyników z kwartami i z samych wyników końcowych. Czynniki (b2b, forma, braki) wyłączone we wszystkich wariantach,
żeby porównanie dotyczyło tylko danych wejściowych. Kalibracja liczona na rynkach całego meczu, wspólnych dla wariantów.
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from dane import baza
from sprawdzenie import dane_testowe
from sprawdzenie.raport import blad_kalibracji
from sprawdzenie.test_kroczacy import test_ligi

WARIANTY = [("pełne statystyki", None), ("same wyniki z kwartami", "SAME_WYNIKI"), ("same wyniki końcowe", "BEZ_KWART")]


def wiersz(liga: str, nazwa: str, t: pd.DataFrame, m: pd.DataFrame) -> dict:
    t = t[~t["grupa"].str.contains(":")]             # tylko rynki całego meczu
    w = {"liga": liga, "wariant": nazwa, "meczów": len(m),
         "trafność zwycięzcy": f"{((m['p_zw1'] > 0.5) == (m['zw1'] == 1)).mean():.1%}",
         "logloss zwycięzcy": f"{-np.log(np.where(m['zw1'] == 1, m['p_zw1'], 1 - m['p_zw1']).clip(1e-9)).mean():.4f}",
         "błąd sumy": f"{((m['prog_g'] + m['prog_a']) - (m['real_g'] + m['real_a'])).abs().mean():.2f}",
         "błąd różnicy": f"{((m['prog_g'] - m['prog_a']) - (m['real_g'] - m['real_a'])).abs().mean():.2f}"}
    for sezon, ts in t.groupby("sezon"):
        w[f"kalibracja {sezon} (pp)"] = f"{blad_kalibracji(ts):.1f}"
    for grupa in ("zwycięzca", "handicap", "suma"):
        w[f"kalibracja: {grupa} (pp)"] = f"{blad_kalibracji(t[t['grupa'] == grupa]):.1f}"
    return w


def main(ligi: list[str]) -> None:
    cfg = baza.konfiguracja()
    wiersze = []
    for liga in ligi:
        for nazwa, zbior in WARIANTY:
            dane_testowe.SAME_WYNIKI.discard(liga)
            dane_testowe.BEZ_KWART.discard(liga)
            if zbior:
                getattr(dane_testowe, zbior).add(liga)
            print(f"{liga}: {nazwa}", flush=True)
            t, m = test_ligi(liga, cfg, parametry={"poprawki": []}, postep=False)
            wiersze.append(wiersz(liga, nazwa, t, m))
        dane_testowe.SAME_WYNIKI.discard(liga)
        dane_testowe.BEZ_KWART.discard(liga)
    df = pd.DataFrame(wiersze).fillna("")
    tekst = "# Koszykówka z samych wyników: porównanie z pełnymi statystykami\n\n" + \
            "| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns) + "\n" + \
            "\n".join("| " + " | ".join(map(str, r)) + " |" for r in df.to_numpy()) + "\n"
    (baza.KATALOG / "sprawdzenie" / "kosz_wyniki.md").write_text(tekst, encoding="utf-8")
    print(tekst)


if __name__ == "__main__":
    main(sys.argv[1:] or ["NBA", "Euroliga"])
