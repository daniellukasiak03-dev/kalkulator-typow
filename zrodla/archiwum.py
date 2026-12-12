"""Starsze sezony (sprzed `pierwszy_sezon`) do zakładki „Ostatnie mecze i H2H". Pobierane raz, na żądanie:

    python -m zrodla.archiwum                 (wszystko)
    python -m zrodla.archiwum pilka nhl       (wybrane: pilka / puchary / nhl / hokej / nba / ncaa / wnba / euroliga / liiga / acb / nbl)

Mecze trafiają do osobnej tabeli `mecze_dawne`. Model ich NIE czyta: siła drużyn, strojenie i test kroczący
zostają na sezonach od `pierwszy_sezon`, więc dopisanie archiwum nie zmienia żadnego procentu.
"""
from __future__ import annotations

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from dane import baza
from zrodla import acb, euroliga, hokej_ligi, nba_espn, nhl, pilka_csv, pilka_espn, pilka_puchary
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


def _dniami(con, liga: str, od: int, pierwszy: int, miesiace, adres, parsuj, watki: int = 4, czy_dzien=None) -> dict:
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    lista = [d.isoformat() for d in dni(date(od, 9, 1), date(pierwszy, 8, 31))
             if d.month in miesiace and f"{liga}:{d}" not in gotowe and (czy_dzien is None or czy_dzien(d))]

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


def _dzien_pucharowy(d: date) -> bool:
    """Puchary grają we wtorki, środy i czwartki; finały bywają w soboty (koniec maja, początek czerwca),
    a sezon 2019/20 kończył się turniejem w sierpniu 2020. Eliminacje (lipiec, sierpień) pomijamy, jak w nowszych sezonach."""
    if (d.year, d.month) == (2020, 8) or (d.month == 5 and d.day >= 15) or (d.month == 6 and d.day <= 10):
        return True
    return d.month not in (6, 7, 8) and d.weekday() in (1, 2, 3)


def _mecze_pucharu(j: dict, dzien: str, liga: str) -> list[dict]:
    """Jak w nowszych sezonach, ale mecz rozstrzygnięty w dogrywce lub karnych zostaje (z oznaczeniem): tu chodzi
    o historię spotkań, nie o dane dla modelu. Jego wynik zawiera gole z dogrywki."""
    lista = pilka_espn.parsuj_dzien(j)
    mecze = pilka_puchary.mecze_dnia(lista, liga, dzien)[0]
    for m in lista:
        if m["stan"] in pilka_puchary.PO_DOGRYWCE and "wynik_po_dogrywce" in m:
            g, a = m["wynik_po_dogrywce"]
            mecze.append(dict(id=f"{pilka_puchary.ZRODLO}:{m['espn_id']}", dyscyplina="pilka", liga=liga, sezon=pilka_puchary._sezon(dzien),
                              data=dzien, start_utc=m["start_utc"], gospodarz=m["gospodarz"], gosc=m["gosc"], neutralny=m["neutralny"],
                              pkt_g=g, pkt_a=a, reg_g=g, reg_a=a, typ="zasadniczy", zrodlo=pilka_puchary.ZRODLO,
                              zakonczenie="SO" if m["stan"] == "STATUS_FINAL_PEN" else "OT"))
    return mecze


def puchary(con, od: int, pierwszy: int) -> dict:
    raport = {}
    for liga, slug in pilka_puchary.puchary().items():
        start = max(od, 2021) if slug.endswith(".conf") else od       # Liga Konferencji istnieje od 2021/22
        raport.update(_dniami(con, liga, start, pierwszy, (9, 10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8),
                              lambda d, s=slug: f"{pilka_espn.ADRES}/{s}/scoreboard?dates={d.replace('-', '')}",
                              lambda j, d, l=liga: _mecze_pucharu(j, d, l), czy_dzien=_dzien_pucharowy))
    return raport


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


def liga_ncaa(con, od: int, pierwszy: int) -> dict:
    u = nba_espn.ustawienia("NCAA")
    return _dniami(con, "NCAA", od, pierwszy, tuple(u["miesiace"]), lambda d: nba_espn._adres_dnia(u, d),
                   lambda j, d: nba_espn.parsuj_dzien(j, d, u), watki=6)


def liga_wnba(con, od: int, pierwszy: int) -> dict:
    """WNBA gra od maja do października, sezon = rok kalendarzowy, stąd dni liczone od roku wcześniej."""
    u = nba_espn.ustawienia("WNBA")
    return _dniami(con, "WNBA", od - 1, pierwszy, tuple(u["miesiace"]), lambda d: nba_espn._adres_dnia(u, d),
                   lambda j, d: [m for m in nba_espn.parsuj_dzien(j, d, u) if m["sezon"] >= od])


def liga_nbl(con, od: int, pierwszy: int) -> dict:
    """NBL: ESPN ma wyniki od sezonu 2022/23, więc archiwum to jeden sezon."""
    liga = "Australia NBL"
    u = nba_espn.ustawienia(liga)
    return _dniami(con, liga, od, pierwszy, tuple(u["miesiace"]), lambda d: nba_espn._adres_dnia(u, d),
                   lambda j, d: nba_espn.parsuj_dzien(j, d, u))


def hokej(con, od: int, pierwszy: int) -> dict:
    """AHL, ECHL, OHL, WHL, QMJHL (HockeyTech) i SHL: jedno zapytanie na sezon. PWHL gra dopiero od 2023/24."""
    gotowe, raport, dzis = baza.pobrane_klucze(con, ZRODLO), {}, date.today().isoformat()
    for liga, ust in baza.konfiguracja().get("hokej", {}).get("ligi", {}).items():
        n = 0
        try:
            if ust["rodzaj"] == "hockeytech":
                adres = "https://lscluster.hockeytech.com/feed/"
                wspolne = {"feed": "modulekit", "key": ust["klucz"], "client_code": ust["kod"], "fmt": "json"}
                sezony = hokej_ligi.sezony_hockeytech(pobierz(adres, params={**wspolne, "view": "seasons"}).json(), od)
                for sid, rok in sezony:
                    if rok >= pierwszy or f"{liga}:{rok}" in gotowe:
                        continue
                    j = pobierz(adres, params={**wspolne, "view": "schedule", "season_id": sid}).json()
                    n += _zapisz(con, hokej_ligi.parsuj_hockeytech(j, liga, ust["kod"], rok, dzis)[0], pierwszy)
                    baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{rok}")
            elif ust["rodzaj"] == "shl":
                adres = "https://www.shl.se/api/sports-v2"
                filtr = pobierz(f"{adres}/season-series-game-types-filter").json()
                seria = next(s["uuid"] for s in filtr["series"] if s["code"] == ust.get("seria", "SHL"))
                rodzaj = next(g["uuid"] for g in filtr["gameType"] if g["code"] == "regular")
                for s in filtr["season"]:
                    if not s["code"].isdigit() or not od <= int(s["code"]) < pierwszy or f"{liga}:{s['code']}" in gotowe:
                        continue
                    j = pobierz(f"{adres}/game-schedule", params={"seasonUuid": s["uuid"], "seriesUuid": seria, "gameTypeUuid": rodzaj,
                                                                   "gamePlace": "all", "played": "all"}).json()
                    n += _zapisz(con, hokej_ligi.parsuj_shl(j, liga, int(s["code"]), dzis)[0], pierwszy)
                    baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{s['code']}")
            else:
                continue        # Liiga ma własną część
        except (BladZrodla, ValueError, KeyError, TypeError, StopIteration) as e:
            raport[f"{liga} błąd"] = str(e)
        raport[liga] = n
    return raport


def liga_acb(con, od: int, pierwszy: int) -> dict:
    """ACB: jedna strona kalendarza na sezon. Numer klubu zostaje w meczu, żeby drużyna miała jedną nazwę mimo zmian sponsora."""
    liga, gotowe, n, raport = acb.nazwa_ligi(), baza.pobrane_klucze(con, ZRODLO), 0, {}
    if not liga:
        return raport
    for sezon in range(od, pierwszy):
        if f"{liga}:{sezon}" in gotowe:
            continue
        try:
            mecze = acb.parsuj_sezon(pobierz(acb.ADRES.format(acb.id_sezonu(sezon))).text, sezon, liga, date.today().isoformat())[0]
            n += baza.zapisz_mecze(con, [dict(m, kursy=None) for m in mecze if m["sezon"] < pierwszy], TABELA)
            baza.oznacz_pobranie(con, ZRODLO, f"{liga}:{sezon}")
        except (BladZrodla, ValueError, KeyError) as e:
            raport[f"{liga} {sezon}"] = f"BŁĄD: {e}"
        time.sleep(1.0)
    acb.ujednolic_nazwy(con, liga)
    raport[liga] = n
    return raport


CZESCI = {"acb": liga_acb, "nbl": liga_nbl, "pilka": pilka, "puchary": puchary, "hokej": hokej, "ncaa": liga_ncaa, "wnba": liga_wnba, "nhl": liga_nhl, "nba": liga_nba, "euroliga": liga_euroliga, "liiga": liga_liiga}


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
