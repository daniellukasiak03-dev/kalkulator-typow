"""Starsze sezony (sprzed `pierwszy_sezon`) do zakładki „Ostatnie mecze i H2H". Pobierane raz, na żądanie:

    python -m zrodla.archiwum                 (wszystko)
    python -m zrodla.archiwum pilka nhl       (wybrane: pilka / nhl / nba / euroliga / liiga)

Mecze trafiają do osobnej tabeli `mecze_dawne`. Model ich NIE czyta: siła drużyn, strojenie i test kroczący
zostają na sezonach od `pierwszy_sezon`, więc dopisanie archiwum nie zmienia żadnego procentu.
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from dane import baza
from zrodla import euroliga, hokej_ligi, nba_espn, nhl, pilka_csv
from zrodla.wspolne import BladZrodla, dni, pobierz

ZRODLO = "archiwum"
TABELA = "mecze_dawne"


def _zapisz(con, mecze: list[dict], pierwszy: int) -> int:
    """Tylko sezony sprzed `pierwszy_sezon` (nowsze są w tabeli `mecze`); bez kursów i statystyk, bo służą tylko do wyników."""
    stare = [dict(m, kursy=None, staty=None) for m in mecze if m["sezon"] < pierwszy]
    return baza.zapisz_mecze(con, stare, TABELA)


def pilka(con, od: int, pierwszy: int) -> dict:
    cfg, gotowe, raport = baza.konfiguracja(), baza.pobrane_klucze(con, ZRODLO), {}
    for kod, liga in cfg["pilka"]["ligi"].items():
        n = 0
        for sezon in range(od, pierwszy):
            klucz = f"{kod}:{sezon}"
            if klucz in gotowe:
                continue
            try:
                r = pobierz(f"https://www.football-data.co.uk/mmz4281/{sezon % 100:02d}{(sezon + 1) % 100:02d}/{kod}.csv")
                n += _zapisz(con, pilka_csv.parsuj_glowna(r.content, kod, liga, sezon), pierwszy)
                baza.oznacz_pobranie(con, ZRODLO, klucz)
            except (BladZrodla, ValueError, KeyError) as e:
                raport[f"{liga} {sezon}"] = f"BŁĄD: {e}"
        raport[liga] = n
    for kod, liga in cfg["pilka"].get("dodatkowe", {}).items():     # jeden plik ze wszystkimi sezonami ligi
        try:
            r = pobierz(f"https://www.football-data.co.uk/new/{kod}.csv")
            raport[liga] = _zapisz(con, pilka_csv.parsuj_dodatkowa(r.content, kod, liga, od), pierwszy)
        except (BladZrodla, ValueError, KeyError) as e:
            raport[liga] = f"BŁĄD: {e}"
    return raport


def _dniami(con, liga: str, od: int, pierwszy: int, miesiace, adres, parsuj, watki: int = 4) -> dict:
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    lista = [d.isoformat() for d in dni(date(od, 9, 1), date(pierwszy, 8, 31)) if d.month in miesiace and f"{liga}:{d}" not in gotowe]

    def dzien(klucz):
        try:
            return klucz, pobierz(adres(klucz)).json(), None
        except (BladZrodla, ValueError) as e:
            return klucz, None, str(e)

    n, bledy = 0, []
    with ThreadPoolExecutor(watki) as pula:
        for klucz, j, blad in pula.map(dzien, lista):
            if blad:
                bledy.append(f"{klucz}: {blad}")
                continue
            try:
                n += _zapisz(con, parsuj(j, klucz), pierwszy)
                baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{klucz}")
            except (ValueError, KeyError, TypeError) as e:
                bledy.append(f"{klucz}: {e}")
    return {liga: n, f"{liga} dni z błędem": len(bledy), f"{liga} pierwsze błędy": bledy[:3]}


def liga_nhl(con, od: int, pierwszy: int) -> dict:
    return _dniami(con, "NHL", od, pierwszy, (10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9),
                   lambda d: f"https://api-web.nhle.com/v1/score/{d}", nhl.parsuj_dzien)


def liga_nba(con, od: int, pierwszy: int) -> dict:
    u = nba_espn.ustawienia("NBA")
    return _dniami(con, "NBA", od, pierwszy, (10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9),
                   lambda d: nba_espn._adres_dnia(u, d), lambda j, d: nba_espn.parsuj_dzien(j, d, u))


def liga_euroliga(con, od: int, pierwszy: int) -> dict:
    cfg, gotowe, raport = baza.konfiguracja(), baza.pobrane_klucze(con, ZRODLO), {}
    rozgrywki = cfg.get("euroliga", {}).get("ligi") or {cfg.get("euroliga", {}).get("kod", "E"): euroliga.LIGA}
    for kod, liga in rozgrywki.items():
        n = 0
        for sezon in range(od, pierwszy):
            if f"{liga}:{sezon}" in gotowe:
                continue
            try:
                j = pobierz(f"https://api-live.euroleague.net/v2/competitions/{kod}/seasons/{kod}{sezon}/games?limit=1000").json()
                n += _zapisz(con, euroliga.parsuj_sezon(j, date.today().isoformat(), liga)[0], pierwszy)
                baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{sezon}")
            except (BladZrodla, ValueError, KeyError) as e:
                raport[f"{liga} {sezon}"] = f"BŁĄD: {e}"
            time.sleep(1.0)
        raport[liga] = n
    return raport


def liga_liiga(con, od: int, pierwszy: int) -> dict:
    gotowe, n, raport = baza.pobrane_klucze(con, ZRODLO), 0, {}
    for rok in range(od, pierwszy):
        if f"Liiga:{rok}" in gotowe:
            continue
        try:
            j = pobierz(f"https://liiga.fi/api/v2/games?tournament=runkosarja&season={rok + 1}").json()
            n += _zapisz(con, hokej_ligi.parsuj_liiga(j, "Liiga", rok, date.today().isoformat())[0], pierwszy)
            baza.oznacz_pobranie(con, ZRODLO, f"Liiga:{rok}")
        except (BladZrodla, ValueError, KeyError, TypeError) as e:
            raport[f"Liiga {rok}"] = f"BŁĄD: {e}"
    raport["Liiga"] = n
    return raport


CZESCI = {"pilka": pilka, "nhl": liga_nhl, "nba": liga_nba, "euroliga": liga_euroliga, "liiga": liga_liiga}


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = baza.konfiguracja()
    pierwszy, od = cfg["ogolne"]["pierwszy_sezon"], cfg["ogolne"].get("archiwum_od", {})
    con = baza.polacz()
    for nazwa in argv or list(CZESCI):
        if nazwa not in CZESCI:
            print(f"Nieznana część „{nazwa}”. Dostępne: {', '.join(CZESCI)}")
            return 1
        try:
            print(f"[{nazwa}]", CZESCI[nazwa](con, od.get(nazwa, 2015), pierwszy), flush=True)
        except Exception as e:      # jedna część nie zatrzymuje pozostałych
            print(f"[{nazwa}] BŁĄD: {e}", flush=True)
    for r in con.execute(f"SELECT liga, COUNT(*), MIN(data), MAX(data) FROM {TABELA} GROUP BY liga ORDER BY liga"):
        print(f"  {r[0]}: {r[1]} meczów, {r[2]} – {r[3]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
