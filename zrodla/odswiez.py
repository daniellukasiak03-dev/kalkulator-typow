"""Odświeża wszystkie źródła po kolei. Gdy któreś padnie, pokazuje komunikat i zostawia stare dane.

    python -m zrodla.odswiez            (wszystko)
    python -m zrodla.odswiez nhl        (jedno źródło: pilka / nhl / nba)
"""
from __future__ import annotations

import sys

from dane import baza
from zrodla import nba_espn, nhl, pilka_csv

ZRODLA = {"pilka": pilka_csv.odswiez, "nhl": nhl.odswiez, "nba": nba_espn.odswiez}


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    kod = 0
    for nazwa in (argv or ZRODLA):
        try:
            wynik = ZRODLA[nazwa]()
            print(f"[{nazwa}] {wynik}")
            if wynik.get("bledy") or any(isinstance(v, str) and v.startswith("BŁĄD") for v in wynik.values()):
                kod = 1
        except Exception as e:   # źródło padło w nieprzewidziany sposób: stare dane zostają
            print(f"[{nazwa}] NIE UDAŁO SIĘ: {e}. Zostają dane z poprzedniego pobrania.")
            kod = 1
    con = baza.polacz()
    print("\nStan bazy (liga: mecze, ostatni mecz, ostatnie pobranie):")
    for r in con.execute("SELECT liga, COUNT(*), MAX(data), MAX(pobrano) FROM mecze GROUP BY liga ORDER BY liga"):
        print(f"  {r[0]}: {r[1]}, {r[2]}, {r[3]}")
    return kod


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
