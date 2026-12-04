"""Hokej NHL: publiczne (nieudokumentowane) API api-web.nhle.com, jedno zapytanie na dzień."""
from __future__ import annotations

import time
from datetime import date, timedelta

from dane import baza
from zrodla.wspolne import BladZrodla, dni, pobierz

ZRODLO = "api-web.nhle.com"


def parsuj_dzien(j: dict, dzien: str) -> list[dict]:
    wynik = []
    for g in j.get("games", []):
        if g.get("gameType") not in (2, 3) or g.get("gameState") not in ("OFF", "FINAL"):
            continue
        if g.get("gameDate", dzien) != dzien:
            continue
        dom, wyj = g["homeTeam"], g["awayTeam"]
        okr_g, okr_a = [0, 0, 0], [0, 0, 0]
        gole = []
        for b in g.get("goals", []):
            strona = "g" if b.get("teamAbbrev") == dom["abbrev"] else "a"
            typ = b.get("periodDescriptor", {}).get("periodType", "REG")
            gole.append([b.get("period"), b.get("timeInPeriod"), strona, b.get("strength"),
                         b.get("goalModifier"), typ])
            if typ == "REG" and 1 <= b.get("period", 0) <= 3:
                (okr_g if strona == "g" else okr_a)[b["period"] - 1] += 1
        koniec = g.get("gameOutcome", {}).get("lastPeriodType", "REG")
        reg_g, reg_a = sum(okr_g), sum(okr_a)
        if koniec == "REG" and (reg_g, reg_a) != (dom["score"], wyj["score"]):
            continue  # niespójny zapis bramek: nie zgadujemy
        if koniec != "REG" and reg_g != reg_a:
            continue
        sezon = int(str(g["season"])[:4])
        wynik.append(dict(
            id=f"nhl:{g['id']}", dyscyplina="hokej", liga="NHL", sezon=sezon, data=dzien,
            start_utc=g.get("startTimeUTC"), gospodarz=dom["abbrev"], gosc=wyj["abbrev"],
            pkt_g=dom["score"], pkt_a=wyj["score"], reg_g=reg_g, reg_a=reg_a,
            okresy_g=okr_g, okresy_a=okr_a, zakonczenie=koniec,
            typ="zasadniczy" if g["gameType"] == 2 else "playoff",
            neutralny=int(bool(g.get("neutralSite"))),
            staty={"strzaly_g": dom.get("sog"), "strzaly_a": wyj.get("sog"), "gole": gole,
                   "strefa": g.get("venueTimezone")},
            zrodlo=ZRODLO))
    return wynik


def odswiez(con=None, dzis: date | None = None, przerwa: float = 0.12) -> dict:
    cfg = baza.konfiguracja()
    con = con or baza.polacz()
    dzis = dzis or date.today()
    gotowe = baza.pobrane_klucze(con, ZRODLO)
    n, bledy = 0, []
    for d in dni(date(cfg["ogolne"]["pierwszy_sezon"], 10, 1), dzis):
        klucz = d.isoformat()
        if d.month in (7, 8, 9) or (klucz in gotowe and d < dzis - timedelta(days=3)):
            continue
        try:
            j = pobierz(f"https://api-web.nhle.com/v1/score/{klucz}").json()
            n += baza.zapisz_mecze(con, parsuj_dzien(j, klucz))
            baza.oznacz_pobranie(con, ZRODLO, klucz)
        except (BladZrodla, ValueError, KeyError) as e:
            bledy.append(f"{klucz}: {e}")
            if len(bledy) >= 5:
                break  # źródło leży: przerywamy, stare dane zostają
        time.sleep(przerwa)
    return {"NHL": n, "bledy": bledy}


def parsuj_terminarz(j: dict, od_dnia: str) -> list[dict]:
    wynik = []
    for d in j.get("gameWeek", []):
        for g in d.get("games", []):
            if g.get("gameType") not in (2, 3) or g.get("gameState") not in ("FUT", "PRE"):
                continue
            if g.get("gameScheduleState", "OK") != "OK" or d["date"] < od_dnia:
                continue      # przełożone / odwołane: nie udajemy, że się odbędą
            wynik.append(dict(
                id=f"nhl:{g['id']}", dyscyplina="hokej", liga="NHL", sezon=int(str(g["season"])[:4]),
                data=d["date"], start_utc=g.get("startTimeUTC"), gospodarz=g["homeTeam"]["abbrev"],
                gosc=g["awayTeam"]["abbrev"], neutralny=int(bool(g.get("neutralSite"))), zrodlo=ZRODLO))
    return wynik


def odswiez_terminarz(con=None, dzis: date | None = None, tygodnie: int = 2) -> dict:
    """Terminarz na najbliższe tygodnie (jedno zapytanie = tydzień)."""
    con = con or baza.polacz()
    dzis = dzis or date.today()
    mecze, start = [], dzis.isoformat()
    for _ in range(tygodnie):
        j = pobierz(f"https://api-web.nhle.com/v1/schedule/{start}").json()
        mecze += parsuj_terminarz(j, dzis.isoformat())
        start = j.get("nextStartDate")
        if not start:
            break
    return {"NHL terminarz": baza.zapisz_terminarz(con, "NHL", mecze, dzis.isoformat())}


if __name__ == "__main__":
    print(odswiez())
