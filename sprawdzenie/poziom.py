"""Doganianie poziomu ligi w koszykówce (`poziom_dni`): czy zmniejsza błąd sumy punktów w danej lidze.

    python -m sprawdzenie.poziom NCAA "NCAA kobiet" "G League"

Dla każdej ligi test kroczący bez doganiania i z doganianiem (poziom_dni = 10 i 20, poziom_k = 50). Miara: błąd
bezwzględny sumy punktów mecz po meczu; t = średnia różnicy błędów / (odchylenie / sqrt(n)), dodatnie = doganianie
pomaga. Dobór na pierwszym sezonie testowym (2024/25), ocena na późniejszych. Próg: |t| >= 2,5 w obu.
"""
from __future__ import annotations

import sys

import numpy as np

from dane import baza
from sprawdzenie.test_kroczacy import test_ligi

WARIANTY = (10.0, 20.0)


def _t(x: np.ndarray) -> float:
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 1 and x.std() > 0 else 0.0


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja()
    pierwszy = cfg["ogolne"]["pierwszy_sezon"] + 1
    for liga in argv:
        _, m0 = test_ligi(liga, cfg, n_sym=300, parametry=dict(poziom_dni=0.0), postep=False)
        if m0.empty:
            print(f"{liga}: brak meczów")
            continue
        m0 = m0.set_index("id")
        b0 = (m0.prog_g + m0.prog_a - m0.real_g - m0.real_a)
        dobor, ocena = (m0.sezon == pierwszy).values, (m0.sezon > pierwszy).values
        print(f"{liga}: bez doganiania przesunięcie sumy dobór {b0[dobor].mean():+.2f}, ocena {b0[ocena].mean():+.2f}; "
              f"błąd {b0[dobor].abs().mean():.2f} / {b0[ocena].abs().mean():.2f}; meczów {dobor.sum()} / {ocena.sum()}", flush=True)
        for dni in WARIANTY:
            _, m1 = test_ligi(liga, cfg, n_sym=300, parametry=dict(poziom_dni=dni, poziom_k=50.0), postep=False)
            m1 = m1.set_index("id").loc[m0.index]
            b1 = (m1.prog_g + m1.prog_a - m1.real_g - m1.real_a)
            zysk = (b0.abs() - b1.abs()).values
            print(f"  poziom_dni={dni:g}: dobór zysk {zysk[dobor].mean():+.3f} pkt, t = {_t(zysk[dobor]):+.2f}; "
                  f"ocena zysk {zysk[ocena].mean():+.3f} pkt, t = {_t(zysk[ocena]):+.2f}; "
                  f"przesunięcie sumy {b1[dobor].mean():+.2f} / {b1[ocena].mean():+.2f}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
