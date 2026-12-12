"""Odświeża wszystkie źródła po kolei. Gdy któreś padnie, pokazuje komunikat i zostawia stare dane.

    python -m zrodla.odswiez            (wszystko)
    python -m zrodla.odswiez nhl        (wybrane: pilka / puchary / pilka-espn / nhl / hokej / nba / koszykowka / euroliga / acb / portugalia / japonia / azja / europa / terminarz / braki / pogoda / prognozy)
"""
from __future__ import annotations

import sys

from dane import baza
from dziennik import archiwum
from zrodla import acb, azja, bleague, euroliga, europa, fpb, hokej_ligi, kontuzje_espn, kontuzje_pilka, nba_espn, nhl, pilka_csv, pilka_espn, pilka_puchary, pogoda


def _terminarz() -> dict:
    """Przyszłe mecze i kursy. Każda część osobno: błąd jednej nie zatrzymuje pozostałych."""
    raport = {}
    for nazwa, f in (("NHL", nhl.odswiez_terminarz), ("NBA", nba_espn.odswiez_terminarz),
                     ("piłka (ESPN)", pilka_espn.odswiez), ("piłka (football-data)", pilka_csv.odswiez_terminarz)):
        try:
            raport.update(f())
        except Exception as e:
            raport[f"{nazwa} terminarz"] = f"BŁĄD: {e}"
    return raport


def _braki() -> dict:
    """Kontuzje i zawieszenia: NBA i NHL z ESPN, piłka ze stron sportsgambler.com. Błąd jednego nie zatrzymuje drugiego."""
    raport = {}
    for nazwa, f in (("NBA / NHL", kontuzje_espn.odswiez), ("piłka", kontuzje_pilka.odswiez)):
        try:
            raport.update(f())
        except Exception as e:
            raport[f"{nazwa} braki"] = f"BŁĄD: {e}"
    return raport


# kolejność ma znaczenie: najpierw wyniki, potem terminarz (uczy się nazw drużyn z wyników) i braki
ZRODLA = {"pilka": pilka_csv.odswiez, "puchary": pilka_puchary.odswiez, "pilka-espn": pilka_puchary.odswiez_ligi, "nhl": nhl.odswiez, "hokej": hokej_ligi.odswiez, "nba": nba_espn.odswiez, "koszykowka": nba_espn.odswiez_inne, "euroliga": euroliga.odswiez,
          "acb": acb.odswiez, "portugalia": fpb.odswiez, "japonia": bleague.odswiez, "azja": azja.odswiez, "europa": europa.odswiez,
          "terminarz": _terminarz, "braki": _braki,
          "pogoda": pogoda.odswiez,         # po terminarzu: miejsca meczów, archiwum i prognoza dla najbliższych
          "prognozy": archiwum.odswiez}     # na końcu: rozlicza dziennik i zapisuje prognozy najbliższych meczów


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    kod = 0
    for nazwa in (argv or ZRODLA):
        if nazwa not in ZRODLA:
            print(f"Nieznane źródło „{nazwa}\". Dostępne: {', '.join(ZRODLA)}")
            return 1
        try:
            wynik = ZRODLA[nazwa]()
            print(f"[{nazwa}] {wynik}")
            if wynik.get("bledy") or any(isinstance(v, str) and v.startswith("BŁĄD") for v in wynik.values()):
                kod = 1
        except Exception as e:   # źródło padło w nieprzewidziany sposób: stare dane zostają
            print(f"[{nazwa}] NIE UDAŁO SIĘ: {e}. Zostają dane z poprzedniego pobrania.")
            kod = 1
    con = baza.polacz()
    print("\nStan bazy (liga: mecze, ostatni mecz, ostatnie pobranie | mecze w terminarzu):")
    term = dict(con.execute("SELECT liga, COUNT(*) FROM terminarz GROUP BY liga").fetchall())
    for r in con.execute("SELECT liga, COUNT(*), MAX(data), MAX(pobrano) FROM mecze GROUP BY liga ORDER BY liga"):
        print(f"  {r[0]}: {r[1]}, {r[2]}, {r[3]} | {term.get(r[0], 0)}")
    for r in con.execute("SELECT liga, MAX(dzien), COUNT(*) FROM braki b WHERE dzien=(SELECT MAX(dzien) FROM braki "
                         "WHERE liga=b.liga) GROUP BY liga"):
        print(f"  braki {r[0]}: {r[2]} zawodników, stan z {r[1]}")
    return kod


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
