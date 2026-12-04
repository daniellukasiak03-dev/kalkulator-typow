"""Dobór ustawień modelu na JEDNYM sezonie (pierwszym testowym). Kolejne sezony zostają do uczciwej oceny.

Uruchomienie:  python -m sprawdzenie.strojenie NBA polowiczny_czas_dni=40,60,90 grzbiet=2,4,8
"""
from __future__ import annotations

import itertools
import sys

import numpy as np

from dane import baza
from sprawdzenie.raport import blad_kalibracji
from sprawdzenie.test_kroczacy import test_ligi


def logloss(t) -> float:
    return float(-np.mean(np.log(np.where(t["trafiony"] == 1, t["p"], 1 - t["p"]).clip(1e-6))))


def main(argv: list[str]) -> None:
    cfg = baza.konfiguracja()
    ligi = [a for a in argv if "=" not in a]
    def wartosc(x: str):   # liczba albo zestaw poprawek: brak, b2b, b2b+forma
        try:
            return float(x)
        except ValueError:
            return () if x == "brak" else tuple(x.split("+"))

    siatka = {a.split("=")[0]: [wartosc(x) for x in a.split("=")[1].split(",")] for a in argv if "=" in a}
    sezon = cfg["ogolne"]["pierwszy_sezon"] + 1
    for kombinacja in itertools.product(*siatka.values()):
        par = dict(zip(siatka.keys(), kombinacja))
        ll, kal, n = 0.0, 0.0, 0
        for liga in ligi:
            t, _ = test_ligi(liga, cfg, n_sym=3000, parametry=par, od_sezonu=sezon, do_sezonu=sezon, postep=False)
            ll += logloss(t) * len(t)
            kal += blad_kalibracji(t) * len(t)
            n += len(t)
        print(f"{par}  logloss={ll / n:.5f}  kalibracja={kal / n:.2f} pp  typow={n}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
